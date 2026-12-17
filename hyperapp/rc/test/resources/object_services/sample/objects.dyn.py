from . import htypes
from .code.base.mark import mark


Defaults = htypes.settings.defaults
calls = []


@mark.service
def primary():
    calls.append('primary')
    return Defaults('primary')


@mark.service()
def secondary():
    calls.append('secondary')
    return Defaults('secondary')


assert not calls
