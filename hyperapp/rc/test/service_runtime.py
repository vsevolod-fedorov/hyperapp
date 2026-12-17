from hyperapp.boot.boot import boot_services, parse_path


# Runs in a new interpreter with only workspace resources, never RC's worker configuration.
class Runtime:

    def __init__(self, projects, tree):
        svc = boot_services()
        self.pyobj = svc.pyobj_creg.animate
        self.put = svc.mosaic.put
        self.resources = svc.builtin_name_to_service['load_resources'](projects, tree).resources
        self.setup_system = self.pyobj(self.piece('base:system/system:system.module')).setup_system
        self.base = self.piece('base:config:config')

    def piece(self, path):
        return self.resources[parse_path(path)]

    # S5a has no generated system_config yet. Bind only the reloaded type and actor.
    def layer(self, *services):
        item = self.pyobj(self.piece('base:system/system.t:typed_item'))
        items = self.pyobj(self.piece('base:system/system.t:typed_item_list'))
        config = self.pyobj(self.piece('base:system/system.t:service_config'))
        system = self.pyobj(self.piece('base:system/system.t:system_config'))
        entries = items(tuple(
            item(self.put(self.piece(f'{name}.service.t')), self.put(self.piece(f'{name}.service-actor')))
            for name in services))
        return system((config(self.put(self.piece('base:system/system:service_creg.service')), self.put(entries)),))


def check_objects(projects, tree):
    runtime = Runtime(projects, tree)
    layer = runtime.layer('sample:objects:primary', 'sample:objects:secondary', 'sample:observed:observed')
    registry = runtime.setup_system([runtime.base, layer])
    module = runtime.pyobj(runtime.piece('sample:objects:objects.module'))
    assert module.calls == []
    primary = runtime.piece('sample:objects:primary.service')
    secondary = runtime.piece('sample:objects:secondary.service')
    obj = registry.animate(primary)
    assert obj.label == 'primary'
    assert registry.animate(primary) is obj
    assert registry.animate(secondary).label == 'secondary'
    assert registry.animate(runtime.piece('sample:observed:observed.service')).label == 'observed'
    factory = registry.animate(runtime.piece('base:system/system:subsystem_factory.service'))
    other = factory()
    assert other.animate(primary) == obj
    assert other.animate(primary) is not obj
    assert module.calls == ['primary', 'secondary', 'primary']
