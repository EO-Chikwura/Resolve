"""Registry of background task handlers.

Task handlers are plain functions registered with the @register decorator.
The queue stores only the task *name* and a JSON payload; the function is
looked up by name when the worker command processes the queue.
"""
from __future__ import annotations

from typing import Callable

_REGISTRY: dict[str, Callable] = {}


def register(name: str):
    """Register a function as the handler for a background task name."""

    def decorator(fn: Callable) -> Callable:
        if name in _REGISTRY and _REGISTRY[name] is not fn:
            raise RuntimeError(f"Duplicate background task name: {name}")
        _REGISTRY[name] = fn
        return fn

    return decorator


def get_handler(name: str) -> Callable:
    try:
        return _REGISTRY[name]
    except KeyError:
        raise KeyError(f"No handler registered for background task: {name}") from None


def registered_names() -> list[str]:
    return sorted(_REGISTRY)
