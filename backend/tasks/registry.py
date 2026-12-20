"""Registry of background task handlers.

Task handlers are plain functions registered with the @register decorator.
The queue stores only the task *name* and a JSON payload; the function is
looked up by name when the worker command processes the queue.

``retry_on_stale`` declares whether a handler may be retried when a worker
crashed *after* starting it. Handlers with external side effects (email,
payments, ...) must leave it ``False`` so recovery fails closed instead of
duplicating the side effect.
"""
from __future__ import annotations

from typing import Callable

_REGISTRY: dict[str, Callable] = {}
_RETRY_ON_STALE: dict[str, bool] = {}


def register(name: str, *, retry_on_stale: bool = False):
    """Register a function as the handler for a background task name."""

    def decorator(fn: Callable) -> Callable:
        if name in _REGISTRY and _REGISTRY[name] is not fn:
            raise RuntimeError(f"Duplicate background task name: {name}")
        _REGISTRY[name] = fn
        _RETRY_ON_STALE[name] = retry_on_stale
        return fn

    return decorator


def get_handler(name: str) -> Callable:
    try:
        return _REGISTRY[name]
    except KeyError:
        raise KeyError(f"No handler registered for background task: {name}") from None


def is_retry_safe(name: str) -> bool:
    """Whether a stale task may be retried after a mid-flight worker crash."""
    return _RETRY_ON_STALE.get(name, False)


def registered_names() -> list[str]:
    return sorted(_REGISTRY)
