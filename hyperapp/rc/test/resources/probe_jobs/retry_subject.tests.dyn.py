from .tested.code import subject


# Keep the probe itself: a replacement could return the same value.
imported_probe = subject.value
assert imported_probe() == 42
assert subject.value.state['calls'] == 1


def test_ok():
    assert subject.value is imported_probe
    assert subject.value() == 42
    # Re-importing this module would call value twice in this job.
    assert subject.value.state['calls'] == 1
