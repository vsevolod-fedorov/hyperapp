from .tested.code import subject


def test_second():
    assert subject.Group().second() == 'common'
