from . import htypes
from .code.base.mark import mark


@mark.service
def unseen():
    return htypes.settings.defaults('unseen')
