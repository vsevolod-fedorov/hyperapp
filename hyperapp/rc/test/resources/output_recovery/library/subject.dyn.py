from .code.base.mark import mark


@mark.test.root
def common():
    return ''


common()
