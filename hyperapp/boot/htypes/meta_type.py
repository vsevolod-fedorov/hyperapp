# meta type is type for storing types themselves as data

from .htypes import tString, TOptional, TList
from .declared import TRecord, TException, builtin_record, ref_t, validate_declared_identity
from .phony_ref import phony_ref


builtin_mt = builtin_record('builtin_mt', {
    'name': tString,
    })


# Produced by type module parsed, removed by loader.
name_mt = builtin_record('name_mt', {
    'name': tString,
    })


optional_mt = builtin_record('optional_mt', {
    'base': ref_t,
    })


def optional_from_piece(piece, pyobj_creg):
    base_t = pyobj_creg.invite(piece.base)
    return TOptional(base_t)


list_mt = builtin_record('list_mt', {
    'element': ref_t,
    })


def list_from_piece(piece, pyobj_creg):
    element_t = pyobj_creg.invite(piece.element)
    return TList(element_t)


field_mt = builtin_record('field_mt', {
    'name': tString,
    'type': ref_t,
    })

record_mt = builtin_record('record_mt', {
    'uuid': tString,
    'name': tString,
    'base': TOptional(ref_t),
    'fields': TList(field_mt),
    })

exception_mt = builtin_record('exception_mt', {
    'uuid': tString,
    'name': tString,
    'base': TOptional(ref_t),
    'fields': TList(field_mt),
    })


def _declared_from_piece(kind, piece, pyobj_creg):
    identity = validate_declared_identity(piece.uuid)
    base = pyobj_creg.invite(piece.base) if piece.base is not None else None
    fields = {field.name: pyobj_creg.invite(field.type) for field in piece.fields}
    return kind(identity, piece.name, fields, base=base)


def record_from_piece(piece, pyobj_creg):
    return _declared_from_piece(TRecord, piece, pyobj_creg)


def exception_from_piece(piece, pyobj_creg):
    return _declared_from_piece(TException, piece, pyobj_creg)


_meta_type_list = [
    builtin_mt,
    name_mt,
    optional_mt,
    list_mt,
    field_mt,
    record_mt,
    exception_mt,
    ]


def make_meta_type_name_to_type():
    return {
        t.name: t
        for t in _meta_type_list
        }


def add_types_to_pyobj_creg_cache(pyobj_creg, name_to_type):
    for name, t in name_to_type.items():
        piece = builtin_mt(name)
        pyobj_creg.add_to_cache(piece, t)


# piece: builtin_mt
def resolve_builtin_mt(name_to_type, piece):
    return name_to_type[piece.name]


# Register builtin_mt with phony piece - can not be registered as usual because of dependency loop.
def register_builtin_mt(mosaic, pyobj_creg):
    builtin_ref = phony_ref(builtin_mt.name)
    builtin_mt_piece = builtin_mt(builtin_mt.name)
    mosaic.add_to_cache(builtin_mt_piece, builtin_mt, builtin_ref)
    pyobj_creg.add_to_cache(builtin_mt_piece, builtin_mt)
    pyobj_creg.register_actor(builtin_mt, resolve_builtin_mt)


def register_pyobj_creg_mt_actors(pyobj_creg):
    # name_mt does not produce a type, it is removed by type module loader.
    pyobj_creg.register_actor(optional_mt, optional_from_piece, pyobj_creg=pyobj_creg)
    pyobj_creg.register_actor(list_mt, list_from_piece, pyobj_creg=pyobj_creg)
    pyobj_creg.register_actor(record_mt, record_from_piece, pyobj_creg=pyobj_creg)
    pyobj_creg.register_actor(exception_mt, exception_from_piece, pyobj_creg=pyobj_creg)
