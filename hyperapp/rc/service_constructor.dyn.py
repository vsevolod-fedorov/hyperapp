# RC generates record definitions for service types. Loaded types keep their own names.
def service_type_resource_name(piece, name_of):
    return f'{piece.name}.service.t'
