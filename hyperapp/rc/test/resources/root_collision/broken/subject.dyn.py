from .code.base.mark import mark


class A:

    @mark.test.root
    def same(self):
        return ''


class B:

    @mark.test.root
    def same(self):
        return 'other'


A().same()
B().same()
