from .tested.code import left, right


# Force the import to retry so the cycle is exercised before any test runs.
assert left
