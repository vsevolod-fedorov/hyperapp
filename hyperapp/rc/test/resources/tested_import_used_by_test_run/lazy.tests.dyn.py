from . import code
from .tested.code import lazy


def test_fn():
    assert lazy.fn() == 111


def test_unforced_dependency():
    assert lazy.dependency() is not None


def test_forced_import():
    assert code.module_1.fn_1() == 111


def test_unforced_import():
    # The import itself must fail validation even if nothing reads the binding.
    from .code import module_1


def test_dotted_import():
    from .code.module_1 import fn_1


def test_missing_import():
    from .code import nonexistent


def test_import_before_failure():
    from .code import module_1
    # A later exception must not hide the late-import diagnostic.
    raise ValueError('later error')


def test_declared_import():
    assert lazy is not None
