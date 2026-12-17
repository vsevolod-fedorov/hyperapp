from collections import defaultdict
from dataclasses import dataclass

from . import htypes
from .services import pyobj_creg
from .code.path import Path
from .code.service_constructor import ServiceConstructor
from .code.target.state import TargetState
from .data import service_creg_service


@dataclass(frozen=True)
class ServiceProvider:
    path: Path
    key: str
    service_t: object
    actor: object

    @property
    def identity(self):
        return self.path, self.key

    def __str__(self):
        return f'{self.path}:{self.key}'


def _manual_providers(project, loaded):
    layer = (project, ('config',), 'config')
    resources = loaded.resources
    if not isinstance(resources.get(layer), htypes.system.system_config):
        return
    config = loaded.definitions[layer]
    seen = set()
    for entry in config.value.services:
        if resources[config.references[entry.service]] != service_creg_service:
            continue
        registry = config.references[entry.config]
        if not isinstance(resources[registry], htypes.system.typed_item_list):
            raise ValueError(f"{project}:config: Expected a typed_item_list for service_creg")
        # A registry can live in another module, with its own relative names and project aliases.
        registrations = loaded.definitions[registry]
        for item in registrations.value.items:
            definition = registrations.references[item.t]
            owner, path, key = definition
            service_type = resources[definition]
            # Do not animate an arbitrary module or attribute on the master
            # just because it was placed in the type column of a registration.
            if not isinstance(service_type, htypes.builtin.record_mt):
                raise ValueError(f"{project}:config: Expected a record service type: {Path(owner, path)}:{key}")
            actor = resources[registrations.references[item.value]]
            provider = ServiceProvider(Path(owner, path), key, pyobj_creg.animate(service_type), actor)
            if not isinstance(provider.actor, htypes.system.service_actor):
                raise ValueError(f"{project}:config: Expected a service_actor for {provider}")
            if provider.identity in seen:
                raise ValueError(f"{project}:config: Duplicate service registration for {provider}")
            seen.add(provider.identity)
            yield provider


def _compiled_providers(project):
    for module in project.compiled_modules:
        for ctr in module.constructors:
            if isinstance(ctr, ServiceConstructor):
                _, actor = ctr.implementation(module.result)
                yield ServiceProvider(ctr.path, ctr.key, pyobj_creg.animate(ctr.service_type), actor)


def _registrations(providers):
    by_type = {}
    for provider in providers:
        # TypedDictConfigCtl merges by the animated type, not its ref.
        previous = by_type.setdefault(provider.service_t, provider)
        if previous.identity != provider.identity:
            names = sorted((str(previous), str(provider)))
            raise ValueError(f"Conflicting runtime service key {provider.service_t}: {names[0]} and {names[1]}")
    return by_type


@dataclass
class ServiceProviders:
    # Consumer project -> visible name -> effective providers in layer order.
    by_project: dict

    def lookup(self, project, name):
        providers = self.by_project[project].get(name)
        if not providers:
            raise LookupError(f"{project}: Missing service {name!r}")
        if len(providers) > 1:
            _registrations(providers)
            names = ', '.join(sorted(map(str, providers)))
            raise LookupError(f"{project}: Ambiguous service {name!r}: {names}")
        return providers[0]

    def registrations(self, project):
        return _registrations(
            provider for group in self.by_project[project].values() for provider in group)


def collect_service_layers(loaded, project_tgts):
    layers = {}  # Project -> (manual registrations, candidate compiled registrations).
    for project in project_tgts:
        name = project.project_name
        try:
            manual = tuple(_manual_providers(name, loaded))
            compiled = tuple(_compiled_providers(project)) if project.state == TargetState.RESOLVED else ()
            _registrations((*manual, *compiled))
            layers[name] = manual, compiled
        except Exception as x:
            project.output_failed(x)
    return layers


def index_services(projects, layers, resource_tree):
    by_project = {}
    for name, project in projects.items():
        # Aliases do not add layers. A local registration naming the very
        # same manual type explicitly replaces the imported implementation.
        imports = dict.fromkeys(project.imports.values())
        imports.pop(name, None)
        effective = {}
        for owner in (*imports, name):
            manual, compiled = layers.get(owner, ((), ()))
            for provider in manual:
                effective[provider.identity] = provider
            # A project may still have failed during naming or output propagation.
            if owner in resource_tree:
                for provider in compiled:
                    effective[provider.identity] = provider
        visible = defaultdict(list)
        for provider in effective.values():
            visible[provider.service_t.name].append(provider)
        by_project[name] = {key: tuple(group) for key, group in visible.items()}
    return ServiceProviders(by_project)
