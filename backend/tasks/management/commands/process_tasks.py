import time

from django.core.management.base import BaseCommand

from tasks import services


class Command(BaseCommand):
    help = "Process queued background tasks (run once, or continuously with --loop)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--batch",
            type=int,
            default=services.DEFAULT_BATCH_SIZE,
            help="Tasks per run",
        )
        parser.add_argument(
            "--loop",
            action="store_true",
            help="Keep polling forever instead of exiting after one batch",
        )
        parser.add_argument(
            "--interval",
            type=float,
            default=5.0,
            help="Seconds to sleep between polls in --loop mode",
        )
        parser.add_argument(
            "--lease-seconds",
            type=int,
            default=None,
            help=(
                "Age after which a RUNNING task is considered abandoned "
                "(default: TASK_LEASE_SECONDS, 900s)"
            ),
        )
        parser.add_argument(
            "--worker-id",
            default=None,
            help="Identifier recorded on claimed tasks (default: hostname/pid)",
        )
        parser.add_argument(
            "--no-recover",
            action="store_true",
            help="Skip stale RUNNING-task recovery before processing",
        )

    def _run_once(self, options):
        if not options["no_recover"]:
            result = services.recover_stale_tasks(
                lease_seconds=options["lease_seconds"]
            )
            if result["recovered"] or result["failed"]:
                self.stdout.write(
                    f"recovered={result['recovered']} "
                    f"failed_uncertain={result['failed']}"
                )
        return services.process_batch(
            options["batch"],
            lease_seconds=options["lease_seconds"],
            worker_id=options["worker_id"],
            recover=False,
        )

    def handle(self, *args, **options):
        if options["loop"]:
            self.stdout.write("Worker started (Ctrl+C to stop).")
            try:
                while True:
                    processed, failed = self._run_once(options)
                    if processed or failed:
                        self.stdout.write(f"processed={processed} failed={failed}")
                    time.sleep(options["interval"])
            except KeyboardInterrupt:
                self.stdout.write("Worker stopped.")
        else:
            processed, failed = self._run_once(options)
            self.stdout.write(
                self.style.SUCCESS(f"processed={processed} failed={failed}")
            )
