from django.core.management.base import BaseCommand
from django.utils import timezone

from tasks.models import QueuedTask


class Command(BaseCommand):
    help = "Requeue permanently failed background tasks for another round of attempts."

    def add_arguments(self, parser):
        parser.add_argument(
            "--id",
            dest="ids",
            type=int,
            action="append",
            help="Requeue only this task id (repeatable).",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=None,
            help="Requeue at most this many of the oldest failed tasks.",
        )

    def handle(self, *args, **options):
        qs = QueuedTask.objects.filter(status=QueuedTask.Status.FAILED)
        if options["ids"]:
            qs = qs.filter(pk__in=options["ids"])
        qs = qs.order_by("created_at")
        if options["limit"] is not None:
            qs = qs.filter(pk__in=list(qs.values_list("pk", flat=True)[: options["limit"]]))
        updated = qs.update(
            status=QueuedTask.Status.PENDING,
            attempts=0,
            error="",
            run_at=timezone.now(),
            updated_at=timezone.now(),
        )
        self.stdout.write(
            self.style.SUCCESS(f"Requeued {updated} failed task(s).")
        )
