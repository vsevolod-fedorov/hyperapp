import pytest

from hyperapp.boot.boot import boot_services
from hyperapp.boot.htypes import TList, tInt, tString
from hyperapp.boot.ref import UnexpectedTypeError, decode_capsule


def test_cached_expected_type():
    svc = boot_services()
    web = svc.builtin_name_to_service['web']
    ref = svc.mosaic.put((5,))
    capsule = svc.mosaic.get(ref)
    actual = svc.pyobj_creg.invite(capsule.type_ref)
    expected = TList(tInt)
    assert actual == expected and actual is not expected

    assert decode_capsule(svc.pyobj_creg, capsule, expected).t is actual
    assert svc.mosaic.resolve_ref(ref, expected).t is actual
    value, t = web.summon_with_t(ref, expected)
    assert value == (5,)
    assert t is actual

    wrong = TList(tString)
    with pytest.raises(UnexpectedTypeError):
        decode_capsule(svc.pyobj_creg, capsule, wrong)
    with pytest.raises(UnexpectedTypeError):
        svc.mosaic.resolve_ref(ref, wrong)
    with pytest.raises(UnexpectedTypeError):
        web.summon_with_t(ref, wrong)
    with pytest.raises(UnexpectedTypeError):
        web.summon(svc.mosaic.put(5), tString)


def test_expected_type_from_another_source():
    source = boot_services()
    ref = source.mosaic.put((5,))
    capsule = source.mosaic.get(ref)
    expected = source.mosaic.resolve_ref(ref).t
    receiver = boot_services()
    web = receiver.builtin_name_to_service['web']
    web.add_source(source.mosaic)

    with pytest.raises(KeyError, match='Unknown ref'):
        receiver.mosaic.resolve_ref(ref, expected)
    with pytest.raises(UnexpectedTypeError):
        web.summon_with_t(ref, TList(tString))
    with pytest.raises(UnexpectedTypeError):
        decode_capsule(receiver.pyobj_creg, capsule, TList(tString))
    decoded = decode_capsule(receiver.pyobj_creg, capsule, expected)
    assert decoded.t == expected and decoded.t is not expected
    value, t = web.summon_with_t(ref, expected)
    assert value == (5,)
    assert t is decoded.t
    assert receiver.mosaic.get(ref) is None
