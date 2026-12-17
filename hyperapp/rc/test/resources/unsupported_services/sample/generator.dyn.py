from .code.base.mark import mark


@mark.service()
def generator():
    yield 1
