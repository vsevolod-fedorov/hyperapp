from ..htypes import TList, TOptional, tString
from ..htypes.nominal import NominalType, ref_t


# Project animated types locally: private YAML helpers must never enter
# the declaration registry or acquire their own wire descriptions.
def resource_definition_type(source):
    projected = {}

    def project(t):
        if t == ref_t:
            return tString
        if isinstance(t, TList):
            return TList(project(t.element_t))
        if isinstance(t, TOptional):
            return TOptional(project(t.base_t))
        if not isinstance(t, NominalType) or t.is_reserved:
            return t
        if t not in projected:
            base = project(t.base) if t.base is not None else None
            fields = {name: project(field) for name, field in t.declared_fields.items()}
            projected[t] = type(t)(f'resource_def:{t.identity}', f'{t.name}_def', fields, base)
        return projected[t]

    return project(source)
