"""Enqueue and process background tasks."""
from __future__ import annotations

import logging
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .models import QueuedTask
from .registry import get_handler

logger = logging.getLogger(__name__)


def enqueue(name: str, payload: dict | None = None, *, run_at=None, max_attempts: int = 3) -> QueuedTask:
    """Persist a task for a worker to pick up. Safe to call in a request."""
    return QueuedTask.objects.create(
        name=name,
        payload=payload or {},
        run_at=run_at or timezone.now(),
        max_attempts=max_attempts,
    )


def process_batch(batch_size: int = 20) -> tuple[int, int]:
    """Claim and execute up to ``batch_size`` due tasks.

    Returns (processed, failed). Uses row locking so several workers can run
    concurrently without double-processing a task.
    """
    with transaction.atomic():
        try:
            due = (
                QueuedTask.objects.select_for_update(skip_locked=True)
                .filter(status=QueuedTask.Status.PENDING, run_at__lte=timezone.now())
                .order_by("run_at")[:batch_size]
            )
            # Materialize inside the lock window before updating to RUNNING.
            claimed = list(due)
        except NotImplementedError:
            # SQLite does not support SELECT ... FOR UPDATE SKIP LOCKED.
            claimed = list(
                QueuedTask.objects.select_for_update()
                .filter(status=QueuedTask.Status.PENDING, run_at__lte=timezone.now())
                .order_by("run_at")[:batch_size]
            )
        if not claimed:
            return 0, 0
        QueuedTask.objects.filter(pk__in=[t.pk for t in claimed]).update(
            status=QueuedTask.Status.RUNNING
        )

    processed = 0
    failed = 0
    for task in claimed:
        try:
            handler = get_handler(task.name)
            handler(**(task.payload or {}))
        except Exception as exc:  # noqa: BLE001 - the queue must survive any handler bug
            task.attempts += 1
            task.error = f"{type(exc).__name__}: {exc}"[:2000]
            if task.attempts >= task.max_attempts:
                task.status = QueuedTask.Status.FAILED
                failed += 1
            else:
                # Exponential backoff: 30s, 2m, 8m, ...
                delay = timedelta(seconds=30 * (4 ** (task.attempts - 1)))
                task.run_at = timezone.now() + delay
                task.status = QueuedTask.Status.PENDING
            task.save(update_fields=["attempts", "error", "status", "run_at", "updated_at"])
            logger.exception("Background task %s failed: %s", task.name, task.pk)
        else:
            task.status = QueuedTask.Status.DONE
            task.save(update_fields=["status", "updated_at"])
            processed += 1
    return processed, failed
