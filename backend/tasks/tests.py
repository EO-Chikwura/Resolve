from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from tasks import services
from tasks.models import QueuedTask
from tasks.registry import register, get_handler, registered_names


@register("tests.succeed")
def _succeed(value="ok"):
    _succeed.calls.append(value)


_succeed.calls = []


@register("tests.fail")
def _fail():
    raise ValueError("boom")


class RegistryTests(TestCase):
    def test_registered_handlers_include_builtin_and_tests(self):
        names = registered_names()
        self.assertIn("tests.succeed", names)
        self.assertIn("accounts.send_password_reset_email", names)

    def test_get_handler_raises_for_unknown_task(self):
        with self.assertRaises(KeyError):
            get_handler("does.not.exist")


class ProcessBatchTests(TestCase):
    def setUp(self):
        _succeed.calls.clear()

    def test_processes_due_task_and_marks_done(self):
        services.enqueue("tests.succeed", {"value": "hello"})

        processed, failed = services.process_batch()

        self.assertEqual((processed, failed), (1, 0))
        self.assertEqual(_succeed.calls, ["hello"])
        task = QueuedTask.objects.get()
        self.assertEqual(task.status, QueuedTask.Status.DONE)

    def test_future_tasks_are_not_processed(self):
        services.enqueue("tests.succeed", run_at=timezone.now() + timedelta(hours=1))

        processed, failed = services.process_batch()

        self.assertEqual((processed, failed), (0, 0))
        self.assertEqual(QueuedTask.objects.get().status, QueuedTask.Status.PENDING)

    def test_failing_task_retries_then_fails_permanently(self):
        task = services.enqueue("tests.fail", max_attempts=2)

        # First attempt: fails and is rescheduled with backoff.
        processed, failed = services.process_batch()
        self.assertEqual((processed, failed), (0, 0))
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.PENDING)
        self.assertEqual(task.attempts, 1)
        self.assertIn("boom", task.error)

        # Make it due again; second attempt exhausts max_attempts.
        QueuedTask.objects.filter(pk=task.pk).update(run_at=timezone.now())
        processed, failed = services.process_batch()
        self.assertEqual((processed, failed), (0, 1))
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.FAILED)
        self.assertEqual(task.attempts, 2)

    def test_unknown_task_name_fails_permanently(self):
        task = services.enqueue("nope.missing", max_attempts=1)

        processed, failed = services.process_batch()

        self.assertEqual((processed, failed), (0, 1))
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.FAILED)
        self.assertIn("No handler", task.error)

    def test_process_tasks_command_reports_counts(self):
        services.enqueue("tests.succeed")
        out = StringIO()
        call_command("process_tasks", stdout=out)
        self.assertIn("processed=1 failed=0", out.getvalue())

    def test_email_delivery_failure_is_recorded_and_retried(self):
        task = services.enqueue(
            "accounts.send_password_reset_email",
            {"email": "x@example.com", "reset_url": "https://app/reset/1/abc"},
            max_attempts=2,
        )
        with patch("accounts.tasks.send_mail", side_effect=RuntimeError("smtp down")) as mocked:
            processed, failed = services.process_batch()
            self.assertEqual((processed, failed), (0, 0))
            self.assertFalse(mocked.call_args.kwargs["fail_silently"])
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.PENDING)
        self.assertEqual(task.attempts, 1)
        self.assertIn("smtp down", task.error)

        # Next run succeeds and clears the retry path.
        QueuedTask.objects.filter(pk=task.pk).update(run_at=timezone.now())
        with patch("accounts.tasks.send_mail") as mocked:
            processed, failed = services.process_batch()
            self.assertEqual((processed, failed), (1, 0))
            mocked.assert_called_once()
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.DONE)

    def test_retry_failed_tasks_requeues_for_another_attempt(self):
        task = services.enqueue("tests.succeed", {"value": "again"}, max_attempts=1)
        QueuedTask.objects.filter(pk=task.pk).update(
            status=QueuedTask.Status.FAILED, attempts=1, error="previous error"
        )
        out = StringIO()
        call_command("retry_failed_tasks", stdout=out)
        self.assertIn("Requeued 1 failed task(s).", out.getvalue())
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.PENDING)
        self.assertEqual(task.attempts, 0)
        self.assertEqual(task.error, "")

        _succeed.calls.clear()
        processed, failed = services.process_batch()
        self.assertEqual((processed, failed), (1, 0))
        self.assertEqual(_succeed.calls, ["again"])


class PasswordResetQueueTests(TestCase):
    def test_reset_request_enqueues_email_instead_of_sending(self):
        User.objects.create_user(
            email="resetme@demo.resolve.local", password="DemoPass123!"
        )

        res = self.client.post(
            reverse("auth-password-reset-request"),
            {"email": "resetme@demo.resolve.local"},
        )

        self.assertEqual(res.status_code, 200)
        # No email sent synchronously — it waits in the queue.
        self.assertEqual(len(mail.outbox), 0)
        task = QueuedTask.objects.get(name="accounts.send_password_reset_email")
        self.assertEqual(task.status, QueuedTask.Status.PENDING)
        self.assertEqual(task.payload["email"], "resetme@demo.resolve.local")
        self.assertIn("/reset-password/", task.payload["reset_url"])

        # Running the worker delivers the email.
        services.process_batch()
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Reset your Resolve password", mail.outbox[0].subject)
        self.assertIn(task.payload["reset_url"], mail.outbox[0].body)
