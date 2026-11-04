def test_cycle():
    pass


def wrapper():
    pass


test_cycle.__wrapped__ = wrapper
wrapper.__wrapped__ = test_cycle
