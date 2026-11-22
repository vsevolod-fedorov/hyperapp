import weakref

from .code.base.mark import mark
from .code import missing


previous_services = []


@mark.test.wrapper
def exercise():
    exercise.exercise_job_services()


def first_job():
    exercise()
    resolver = exercise.resolver
    previous_services.extend(weakref.ref(obj) for obj in (
        exercise.context, resolver, resolver.state, resolver.registry))


def test_succeeded():
    first_job()


def test_failed():
    first_job()
    raise RuntimeError('expected failure')


def test_incomplete():
    first_job()
    missing.fn()


def test_next():
    # If this module wasn't cached, this would pass vacuously without the first assertion.
    assert previous_services
    assert all(ref() is None for ref in previous_services)
    exercise()
