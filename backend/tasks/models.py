from django.db import models
from django.utils import timezone


class QueuedTask(models.Model):
    """A durable, database-backed background task row."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        DONE = "done", "Done"
        FAILED = "failed", "Failed"

    name = models.CharField(max_length=200)
    payload = models.JSONField(default=dict)
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    attempts = models.PositiveIntegerField(default=0)
    max_attempts = models.PositiveIntegerField(default=3)
    run_at = models.DateTimeField(default=timezone.now, db_index=True)
    error = models.TextField(blank=True)
    # Lease/lock bookkeeping. ``locked_at`` is refreshed when a worker starts
    # executing a task; a RUNNING row older than the lease is considered
    # abandoned and can be recovered.
    locked_at = models.DateTimeField(null=True, blank=True, db_index=True)
    locked_by = models.CharField(max_length=255, blank=True, default="")
    # Set immediately before the handler runs. If a worker dies after this is
    # set, recovery cannot know whether the side effect (e.g. an email) was
    # delivered, so non-idempotent tasks are failed instead of retried.
    delivery_attempted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["status", "run_at"]),
            models.Index(fields=["status", "locked_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.name} [{self.status}] (attempt {self.attempts})"
