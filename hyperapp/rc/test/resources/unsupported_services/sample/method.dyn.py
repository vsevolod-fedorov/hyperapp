from .code.base.mark import mark


class Example:

    @staticmethod
    @mark.service
    def method():
        return 1
