import time

from django.core.management.base import BaseCommand

from tasks import services


class Command(BaseCommand):
    help = "Process queued background tasks (run once, or continuously with --loop)."

    def add_arguments(self, parser):
        parser.add_argument("--batch", type=int, default=20, help="Tasks per run")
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

    def handle(self, *args, **options):
        batch = options["batch"]
        if options["loop"]:
            self.stdout.write("Worker started (Ctrl+C to stop).")
            try:
                while True:
                    processed, failed = services.process_batch(batch)
                    if processed or failed:
                        self.stdout.write(f"processed={processed} failed={failed}")
                    time.sleep(options["interval"])
            except KeyboardInterrupt:
                self.stdout.write("Worker stopped.")
        else:
            processed, failed = services.process_batch(batch)
            self.stdout.write(
                self.style.SUCCESS(f"processed={processed} failed={failed}")
            )
