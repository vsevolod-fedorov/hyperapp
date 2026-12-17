import inspect

from .tested.code.observed import observed


def test_observed():
    assert inspect.isfunction(observed)
    assert observed().label == 'observed'
