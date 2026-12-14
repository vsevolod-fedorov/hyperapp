from . import services
from .code.base.mark import mark


class Group:

    @mark.test.root
    def first(self):
        return 'common'

    @mark.test.root
    def second(self):
        # First access mosaic during the test to verify that constructors receive the completed
        # module piece, including boot-service imports recorded during test execution.
        assert services.mosaic is not None
        return 'common'


assert Group().first() == 'common'
