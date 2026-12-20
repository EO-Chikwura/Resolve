"""Enqueue and process background tasks.

Delivery semantics are **at-least-once**. A task is only marked ``DONE`` after
its handler returns successfully. If a worker crashes mid-handler, recovery
cannot tell whether the side effect happened, so non-idempotent handlers (such
as sending email) are failed closed rather than retried automatically. See
``recover_stale_tasks`` and README "Background tasks".
"""
from __future__ import annotations

import logging
import os
import socket
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import QueuedTask
from .registry import get_handler, is_retry_safe

logger = logging.getLogger(__name__)

DEFAULT_BATCH_SIZE = 20
DEFAULT_LEASE_SECONDS = 15 * 60


def enqueue(name: str, payload: dict | None = None, *, run_at=None, max_attempts: int = 3) -> QueuedTask:
    """Persist a task for a worker to pick up. Safe to call in a request."""
    return QueuedTask.objects.create(
        name=name,
        payload=payload or {},
        run_at=run_at or timezone.now(),
        max_attempts=max_attempts,
    )


def _lease_seconds(value=None) -> int:
    if value is not None:
        return int(value)
    return int(getattr(settings, "TASK_LEASE_SECONDS", DEFAULT_LEASE_SECONDS))


def _worker_id(value=None) -> str:
    if value:
        return value
    configured = getattr(settings, "TASK_WORKER_ID", "") or ""
    if configured:
        return configured
    return f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}"


def _claim_due_tasks(batch_size: int, worker_id: str) -> list[QueuedTask]:
    """Atomically move up to ``batch_size`` due tasks to RUNNING.

    ``skip_locked`` lets several workers run concurrently without claiming the
    same row. The lock timestamp is written in the same transaction so a
    concurrent recovery run can distinguish an active task from an abandoned
    one.
    """
    now = timezone.now()
    with transaction.atomic():
        try:
            due = (
                QueuedTask.objects.select_for_update(skip_locked=True)
                .filter(status=QueuedTask.Status.PENDING, run_at__lte=now)
                .order_by("run_at")[:batch_size]
            )
            claimed = list(due)
        except NotImplementedError:
            # SQLite does not support SELECT ... FOR UPDATE SKIP LOCKED.
            claimed = list(
                QueuedTask.objects.select_for_update()
                .filter(status=QueuedTask.Status.PENDING, run_at__lte=now)
                .order_by("run_at")[:batch_size]
            )
        if not claimed:
            return []
        QueuedTask.objects.filter(pk__in=[t.pk for t in claimed]).update(
            status=QueuedTask.Status.RUNNING,
            locked_at=now,
            locked_by=worker_id,
        )
        for task in claimed:
            task.status = QueuedTask.Status.RUNNING
            task.locked_at = now
            task.locked_by = worker_id
        return claimed


def recover_stale_tasks(*, lease_seconds=None) -> dict[str, int]:
    """Recover tasks left ``RUNNING`` by a crashed worker.

    A task is stale only when ``locked_at`` is older than the lease. Active
    tasks keep a fresh ``locked_at``, so they are never reclaimed while the
    lease is valid. The scheduled workflow also serialises runs, which makes
    premature reclamation even less likely.

    Recovery is conservative for non-idempotent handlers: if the worker
    crashed *after* it began executing the handler (``delivery_attempted_at``
    is set), the outcome is unknown. Such tasks are marked ``FAILED`` instead
    of being retried, to avoid duplicate side effects (e.g. a second email).
    Requeue them explicitly with ``manage.py retry_failed_tasks`` after review.
    """
    lease = _lease_seconds(lease_seconds)
    cutoff = timezone.now() - timedelta(seconds=lease)
    recovered = 0
    failed = 0

    with transaction.atomic():
        try:
            stale = list(
                QueuedTask.objects.select_for_update(skip_locked=True).filter(
                    status=QueuedTask.Status.RUNNING, locked_at__lt=cutoff
                )
            )
        except NotImplementedError:
            stale = list(
                QueuedTask.objects.select_for_update().filter(
                    status=QueuedTask.Status.RUNNING, locked_at__lt=cutoff
                )
            )
        # Rows that were RUNNING before the lease columns existed have no
        # timestamp; treat them as abandoned.
        try:
            legacy = list(
                QueuedTask.objects.select_for_update(skip_locked=True).filter(
                    status=QueuedTask.Status.RUNNING, locked_at__isnull=True
                )
            )
        except NotImplementedError:
            legacy = list(
                QueuedTask.objects.select_for_update().filter(
                    status=QueuedTask.Status.RUNNING, locked_at__isnull=True
                )
            )
        stale.extend(legacy)

        for task in stale:
            task.attempts += 1
            task.locked_at = None
            task.locked_by = ""
            if task.delivery_attempted_at is not None and not is_retry_safe(task.name):
                task.status = QueuedTask.Status.FAILED
                task.error = (
                    "Worker lease expired after a delivery attempt; outcome is "
                    "unknown. Not retried automatically to avoid duplicate "
                    "delivery. Review and requeue with retry_failed_tasks."
                )
                failed += 1
            elif task.attempts >= task.max_attempts:
                task.status = QueuedTask.Status.FAILED
                task.error = (
                    "Worker lease expired; maximum attempts reached."
                )
                failed += 1
            else:
                task.status = QueuedTask.Status.PENDING
                task.run_at = timezone.now()
                task.error = "Recovered from an expired worker lease."
                recovered += 1
            task.save(
                update_fields=[
                    "attempts",
                    "error",
                    "status",
                    "run_at",
                    "locked_at",
                    "locked_by",
                    "updated_at",
                ]
            )

    if stale:
        logger.warning(
            "Recovered %s stale background task(s); %s marked failed.",
            recovered,
            failed,
        )
    return {"recovered": recovered, "failed": failed}


def process_batch(
    batch_size: int = DEFAULT_BATCH_SIZE,
    *,
    lease_seconds=None,
    worker_id=None,
    recover: bool = True,
) -> tuple[int, int]:
    """Claim and execute up to ``batch_size`` due tasks.

    Returns (processed, failed). Uses row locking so several workers can run
    concurrently without double-processing a task.
    """
    if recover:
        recover_stale_tasks(lease_seconds=lease_seconds)
    worker = _worker_id(worker_id)
    claimed = _claim_due_tasks(batch_size, worker)

    processed = 0
    failed = 0
    for task in claimed:
        # Refresh the lease and record that execution is about to start. If
        # this process dies mid-handler, recovery can tell "never started"
        # (safe to retry) from "outcome unknown" (fail closed).
        attempted_at = timezone.now()
        QueuedTask.objects.filter(pk=task.pk).update(
            locked_at=attempted_at,
            delivery_attempted_at=attempted_at,
        )
        try:
            handler = get_handler(task.name)
            handler(**(task.payload or {}))
        except Exception as exc:  # noqa: BLE001 - the queue must survive any handler bug
            task.attempts += 1
            task.error = f"{type(exc).__name__}: {exc}"[:2000]
            task.locked_at = None
            task.locked_by = ""
            if task.attempts >= task.max_attempts:
                task.status = QueuedTask.Status.FAILED
                failed += 1
            else:
                # Exponential backoff: 30s, 2m, 8m, ...
                delay = timedelta(seconds=30 * (4 ** (task.attempts - 1)))
                task.run_at = timezone.now() + delay
                task.status = QueuedTask.Status.PENDING
            task.save(
                update_fields=[
                    "attempts",
                    "error",
                    "status",
                    "run_at",
                    "locked_at",
                    "locked_by",
                    "updated_at",
                ]
            )
            logger.exception("Background task %s failed: %s", task.name, task.pk)
        else:
            task.status = QueuedTask.Status.DONE
            task.locked_at = None
            task.locked_by = ""
            task.save(
                update_fields=["status", "locked_at", "locked_by", "updated_at"]
            )
            processed += 1
    return processed, failed
