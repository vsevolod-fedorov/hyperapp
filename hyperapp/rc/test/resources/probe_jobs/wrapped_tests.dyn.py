from functools import wraps
from inspect import isfunction as test_imported
from builtins import len as test_builtin

from .code.base.mark import mark
from .code import missing
from .code import unresolved as test_unresolved


# A normal decorator can hide whether a test is async or a generator.
# RC must follow __wrapped__ even when this decorator sits between two probes.
def ordinary(fn):
    @wraps(fn)
    def wrapped(*args, **kw):
        return fn(*args, **kw)
    return wrapped


# The probe increments 'calls' before entering the test body. Even on the
# second run of the cached test, the count must be 1: probe state is per job.
@mark.test.wrapper
@ordinary
@mark.test.wrapper
def test_sync():
    assert test_sync.state['calls'] == 1


@ordinary
@mark.test.wrapper
async def test_async():
    assert test_async.__wrapped__.state['calls'] == 1


@mark.test.wrapper
@ordinary
def test_generator():
    assert test_generator.state['calls'] == 1
    yield
    raise RuntimeError('generator exhausted')


@ordinary
@mark.test.wrapper
async def test_async_generator():
    assert test_async_generator.__wrapped__.state['calls'] == 1
    yield
    raise RuntimeError('async generator exhausted')


@mark.test.wrapper
def test_incomplete():
    assert test_incomplete.state['calls'] == 1
    missing.fn()


@mark.test.wrapper
def test_signature(first, /, second=1, *, third=2):
    pass
