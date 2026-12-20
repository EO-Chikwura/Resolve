import threading
import time
from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core import mail
from django.core.management import call_command
from django.db import close_old_connections, connections
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from tasks import services
from tasks.models import QueuedTask
from tasks.registry import register, get_handler, registered_names


@register("tests.succeed", retry_on_stale=True)
def _succeed(value="ok"):
    _succeed.calls.append(value)


_succeed.calls = []


@register("tests.fail", retry_on_stale=True)
def _fail():
    raise ValueError("boom")


_concurrent_lock = threading.Lock()
_concurrent_calls: list[str] = []


@register("tests.concurrent", retry_on_stale=True)
def _concurrent(value="x"):
    # Hold the claim briefly so two workers genuinely overlap.
    time.sleep(0.02)
    with _concurrent_lock:
        _concurrent_calls.append(value)


def _reset_email_task(**overrides):
    payload = {
        "email": "reset@example.com",
        "reset_url": "https://app.example/reset-password/1/abc",
    }
    payload.update(overrides)
    return services.enqueue("accounts.send_password_reset_email", payload)


def _mark_running(
    task,
    *,
    age_seconds=1000,
    delivery_attempted=False,
    attempts=0,
    worker="dead-worker",
):
    """Put a task into the state a crashed worker would leave behind."""
    now = timezone.now()
    QueuedTask.objects.filter(pk=task.pk).update(
        status=QueuedTask.Status.RUNNING,
        attempts=attempts,
        locked_at=now - timedelta(seconds=age_seconds),
        locked_by=worker,
        delivery_attempted_at=now - timedelta(seconds=age_seconds)
        if delivery_attempted
        else None,
    )
    task.refresh_from_db()
    return task


class RegistryTests(TestCase):
    def test_registered_handlers_include_builtin_and_tests(self):
        names = registered_names()
        self.assertIn("tests.succeed", names)
        self.assertIn("accounts.send_password_reset_email", names)

    def test_get_handler_raises_for_unknown_task(self):
        with self.assertRaises(KeyError):
            get_handler("does.not.exist")

    def test_email_handler_is_not_retry_safe(self):
        from tasks.registry import is_retry_safe

        self.assertFalse(is_retry_safe("accounts.send_password_reset_email"))
        self.assertTrue(is_retry_safe("tests.succeed"))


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
        self.assertIsNone(task.locked_at)
        self.assertEqual(task.locked_by, "")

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
        self.assertIsNone(task.locked_at)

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


class StaleTaskRecoveryTests(TestCase):
    def setUp(self):
        _succeed.calls.clear()

    def test_recovers_task_that_never_started(self):
        task = _mark_running(
            services.enqueue("tests.succeed", {"value": "recovered"}),
            delivery_attempted=False,
        )

        result = services.recover_stale_tasks()

        self.assertEqual(result, {"recovered": 1, "failed": 0})
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.PENDING)
        self.assertEqual(task.attempts, 1)
        self.assertIsNone(task.locked_at)
        self.assertEqual(task.locked_by, "")
        self.assertIn("expired worker lease", task.error)

        processed, failed = services.process_batch(recover=False)
        self.assertEqual((processed, failed), (1, 0))
        self.assertEqual(_succeed.calls, ["recovered"])

    def test_fails_non_idempotent_task_after_delivery_attempt(self):
        task = _mark_running(_reset_email_task(), delivery_attempted=True)

        result = services.recover_stale_tasks()

        self.assertEqual(result, {"recovered": 0, "failed": 1})
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.FAILED)
        self.assertEqual(task.attempts, 1)
        self.assertIn("outcome is unknown", task.error)
        self.assertIn("duplicate", task.error)

        # The handler must not run again: no duplicate email.
        services.process_batch(recover=False)
        self.assertEqual(len(mail.outbox), 0)

    def test_retries_idempotent_task_after_delivery_attempt(self):
        task = _mark_running(
            services.enqueue("tests.succeed", {"value": "idempotent"}),
            delivery_attempted=True,
        )

        result = services.recover_stale_tasks()

        self.assertEqual(result, {"recovered": 1, "failed": 0})
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.PENDING)
        self.assertEqual(task.attempts, 1)

        processed, failed = services.process_batch(recover=False)
        self.assertEqual((processed, failed), (1, 0))
        self.assertEqual(_succeed.calls, ["idempotent"])

    def test_repeated_stale_crashes_respect_max_attempts(self):
        task = services.enqueue(
            "tests.succeed", {"value": "bounded"}, max_attempts=3
        )

        # The first two stale crashes after delivery each consume one attempt.
        for expected_attempts in (1, 2):
            _mark_running(
                task,
                delivery_attempted=True,
                attempts=task.attempts,
            )
            result = services.recover_stale_tasks()

            self.assertEqual(result, {"recovered": 1, "failed": 0})
            task.refresh_from_db()
            self.assertEqual(task.status, QueuedTask.Status.PENDING)
            self.assertEqual(task.attempts, expected_attempts)

        # The third stale crash exhausts max_attempts and stops all retries.
        _mark_running(task, delivery_attempted=True, attempts=task.attempts)
        result = services.recover_stale_tasks()

        self.assertEqual(result, {"recovered": 0, "failed": 1})
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.FAILED)
        self.assertEqual(task.attempts, 3)
        self.assertIn("maximum attempts", task.error)

        processed, failed = services.process_batch(recover=False)
        self.assertEqual((processed, failed), (0, 0))
        self.assertEqual(_succeed.calls, [])

    def test_non_idempotent_task_that_never_started_is_requeued(self):
        task = _mark_running(_reset_email_task(), delivery_attempted=False)

        result = services.recover_stale_tasks()

        self.assertEqual(result, {"recovered": 1, "failed": 0})
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.PENDING)
        self.assertEqual(task.attempts, 1)
        self.assertIsNone(task.delivery_attempted_at)

        # The handler never started, so retrying it once is safe.
        with patch("accounts.tasks.send_mail") as mocked:
            processed, failed = services.process_batch(recover=False)

        self.assertEqual((processed, failed), (1, 0))
        mocked.assert_called_once()
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.DONE)

    def test_active_task_is_not_reclaimed(self):
        task = _mark_running(_reset_email_task(), age_seconds=0, delivery_attempted=True)

        result = services.recover_stale_tasks()

        self.assertEqual(result, {"recovered": 0, "failed": 0})
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.RUNNING)
        self.assertEqual(task.attempts, 0)
        self.assertEqual(task.locked_by, "dead-worker")

    def test_lease_boundary_is_respected(self):
        task = _mark_running(
            services.enqueue("tests.succeed", {"value": "lease"}),
            age_seconds=120,
            delivery_attempted=False,
        )

        # A lease longer than the task's age must leave it RUNNING.
        self.assertEqual(
            services.recover_stale_tasks(lease_seconds=300),
            {"recovered": 0, "failed": 0},
        )
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.RUNNING)

        # A shorter lease makes the same row stale.
        self.assertEqual(
            services.recover_stale_tasks(lease_seconds=60),
            {"recovered": 1, "failed": 0},
        )
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.PENDING)

    def test_recovery_respects_max_attempts(self):
        task = _mark_running(
            services.enqueue("tests.succeed", max_attempts=3),
            attempts=2,
            delivery_attempted=False,
        )

        result = services.recover_stale_tasks()

        self.assertEqual(result, {"recovered": 0, "failed": 1})
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.FAILED)
        self.assertEqual(task.attempts, 3)
        self.assertIn("maximum attempts", task.error)

    def test_legacy_running_row_without_lock_timestamp_is_recovered(self):
        task = services.enqueue("tests.succeed", {"value": "legacy"})
        QueuedTask.objects.filter(pk=task.pk).update(
            status=QueuedTask.Status.RUNNING, locked_at=None, locked_by=""
        )

        result = services.recover_stale_tasks()

        self.assertEqual(result, {"recovered": 1, "failed": 0})
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.PENDING)

    def test_unknown_handler_with_delivery_attempt_fails_closed(self):
        task = _mark_running(
            services.enqueue("missing.handler", max_attempts=3),
            delivery_attempted=True,
        )

        result = services.recover_stale_tasks()

        self.assertEqual(result, {"recovered": 0, "failed": 1})
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.FAILED)

    def test_process_tasks_command_recovers_stale_task(self):
        task = _mark_running(
            services.enqueue("tests.succeed", {"value": "via-command"}),
            delivery_attempted=False,
        )
        out = StringIO()

        call_command("process_tasks", stdout=out)

        self.assertIn("recovered=1", out.getvalue())
        self.assertIn("processed=1 failed=0", out.getvalue())
        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.DONE)

    def test_no_recover_flag_leaves_stale_task_running(self):
        task = _mark_running(_reset_email_task(), delivery_attempted=False)

        call_command("process_tasks", "--no-recover", stdout=StringIO())

        task.refresh_from_db()
        self.assertEqual(task.status, QueuedTask.Status.RUNNING)
        self.assertEqual(len(mail.outbox), 0)


class ConcurrentProcessingTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        with _concurrent_lock:
            _concurrent_calls.clear()

    def _run_worker(self, results):
        close_old_connections()
        try:
            results.append(services.process_batch(batch_size=5, recover=False))
        finally:
            # Close this thread's DB connection so test DB teardown can drop it.
            connections.close_all()

    def test_two_workers_never_process_the_same_task(self):
        for i in range(10):
            services.enqueue("tests.concurrent", {"value": str(i)})

        results: list[tuple[int, int]] = []
        threads = [
            threading.Thread(target=self._run_worker, args=(results,))
            for _ in range(2)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        with _concurrent_lock:
            calls = list(_concurrent_calls)

        self.assertEqual(sorted(calls), sorted(str(i) for i in range(10)))
        self.assertEqual(len(calls), 10)
        self.assertEqual(sum(p for p, _ in results), 10)
        self.assertEqual(
            QueuedTask.objects.filter(status=QueuedTask.Status.DONE).count(), 10
        )
        self.assertFalse(
            QueuedTask.objects.filter(status=QueuedTask.Status.RUNNING).exists()
        )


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
