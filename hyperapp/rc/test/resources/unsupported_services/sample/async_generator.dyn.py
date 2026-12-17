from .code.base.mark import mark


@mark.service
async def async_generator():
    yield 1
