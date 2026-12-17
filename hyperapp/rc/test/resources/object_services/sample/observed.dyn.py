from . import htypes
from .code.base.mark import mark


@mark.service()
def observed():
    return htypes.settings.defaults('observed')
