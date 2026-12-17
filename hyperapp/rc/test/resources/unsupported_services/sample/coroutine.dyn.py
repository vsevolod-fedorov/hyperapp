from .code.base.mark import mark


@mark.service
async def coroutine():
    return 1
