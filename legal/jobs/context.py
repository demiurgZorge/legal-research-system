from contextlib import contextmanager
from contextvars import ContextVar

from .limits import DEFAULTS

_active = ContextVar("research_job", default=None)


class Cancelled(Exception):
    pass


@contextmanager
def running(control):
    token = _active.set(control)
    try:
        yield
    finally:
        _active.reset(token)


_limits = ContextVar("generation_limits", default=None)


@contextmanager
def with_limits(values):
    token = _limits.set(values)
    try:
        yield
    finally:
        _limits.reset(token)


def limit(name, default=None):
    control = _active.get()
    if control:
        return control.limits[name]
    if _limits.get() is not None and name in _limits.get():
        return _limits.get()[name]
    return DEFAULTS[name] if default is None else default


def checkpoint(stage=None, **details):
    control = _active.get()
    if control:
        control.check(stage, details)


def committing():
    control = _active.get()
    if control:
        control.commit()


def current_job():
    return _active.get()
