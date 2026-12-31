import logging
from collections import defaultdict
from dataclasses import dataclass

from hyperapp.boot.resource.loader import MissingResourceInput
from hyperapp.boot.resource.resource_module import RESOURCES_EXT, resource_module_path

from . import htypes
from .services import (
    load_resources,
    mosaic,
    )
from .code.transport import LocalEndpoint
from .code.path import Path
from .code.module import GeneratedResourceReference, ModuleType, Module
from .code.resource_output import build_resource_tree, is_generated, resource_file
from .code.target_set import TargetSet
from .code.target.import_target import ImportAliasTarget, ImportTarget, ProjectImportsTarget
from .code.target.module import ManualModuleTarget
from .code.target.project import AllTarget
from .code.target.state import TargetState
from .code.target.test import TestModuleTarget
from .data.worker import config as worker_config

log = logging.getLogger(__name__)


DYN_EXT = '.dyn.py'

RESULT_TIMEOUT_SEC = 10


@dataclass
class CompileResult:
    resource_tree: dict  # Generated files: project name -> file path tuple -> bytes.
    removed_resources: set  # (project name, file path tuple) to remove after writing output.
    target_states: dict  # Target name -> TargetState.
    errors: dict  # Target name -> own error and any cycle diagnostics, separated by newlines.
    cycles: list  # Dependency cycles, as (target name list, first one repeated last; hint or None) tuples.
    constructors: dict  # Provider Path -> concrete constructor pieces accepted by successful results.

    @property
    def succeeded(self):
        return self.target_states[AllTarget.name] == TargetState.RESOLVED


# Compile resources of workspace projects.
# project_to_tree: project name -> file path tuple -> bytes, the sources.
# worker_count: subprocess workers running jobs. It decides which jobs share a worker, and so its caches.
# Returns CompileResult.
def compile_resources(
        generate_rsa_identity,
        subprocess_workers_running,
        transport,
        message_creg,
        selectors,
        job_pool,
        resource_namer,
        dump_resource_module,
        projects,
        project_to_tree,
        worker_count,
        additional_worker_configs=(),
        ):
    modules, orphans = _collect_modules(project_to_tree)
    resources = _load_inputs(projects, project_to_tree, modules, orphans)
    effective_worker_config = worker_config
    if additional_worker_configs:
        # Later pieces override earlier ones through the same service config controllers as worker boot uses.
        effective_worker_config = htypes.system.system_config(
            services=tuple(
                rec
                for config in (worker_config, *additional_worker_configs)
                for rec in config.services
                ),
            )
    master_identity = generate_rsa_identity(fast=True)
    transport.add_endpoint(master_identity.peer, LocalEndpoint(message_creg, master_identity))
    log.info("master identity: %s", master_identity)
    with subprocess_workers_running(
            master_identity, effective_worker_config, 'sample',
            count=worker_count, timeout_sec=5, start_timeout_sec=5) as workers:
        log.info("workers are running: %s", workers.peers)
        result = _compile(
            transport, selectors, job_pool, resource_namer, dump_resource_module,
            master_identity, workers, projects, modules, resources, orphans)
    log.info("workers are finished")
    return result


def _collect_modules(project_to_tree):
    modules = []
    orphans = set()
    for project, tree in project_to_tree.items():
        module_paths = set()
        for path in sorted(tree):
            for ext in (DYN_EXT, RESOURCES_EXT):
                if path[-1].endswith(ext):
                    module_paths.add(resource_module_path(project, path, ext))
        for path in sorted(module_paths):
            resources_path = resource_file(path)
            resources = tree.get(resources_path)
            if resources is not None and not is_generated(resources):
                modules.append(Module(ModuleType.MANUAL, Path(project, path)))
                continue
            dyn_path = (*path[:-1], path[-1] + DYN_EXT)
            if dyn_path not in tree:
                orphans.add((project, resources_path))
                continue
            modules.append(Module(ModuleType.DYNAMIC, Path(project, path), tree[dyn_path].decode()))
    return modules, orphans


def _load_inputs(projects, project_to_tree, modules, orphans):
    # Track expected outputs even on a clean build. Removing previous outputs
    # before loading also keeps their bytes out of file and text resources.
    outputs = {
        (module.path.project, resource_file(module.path.path))
        for module in modules if module.type == ModuleType.DYNAMIC
        }
    inputs = {project: tree.copy() for project, tree in project_to_tree.items()}
    for project, path in outputs | orphans:
        inputs[project].pop(path, None)
    try:
        loaded = load_resources(projects, inputs)
    except MissingResourceInput as x:
        path = resource_file(x.path) if x.name is not None else x.path
        if (x.project, path) not in outputs:
            raise
        raise GeneratedResourceReference(
            f"{x.referrer}: Manual resources cannot reference generated resources: {x.reference}") from x
    log.info("loaded %d resources, %d sources", len(loaded.resources), len(loaded.sources))
    return loaded.resources


# resources: loaded ones, name tuple -> piece. Manual modules are imported by them.
def _create_targets(modules, targets, resources):
    for module in modules:
        if module.type == ModuleType.MANUAL:
            _create_manual_target(module, targets, resources)
            continue
        module.import_tgt = ImportTarget.ensure(targets, module)
        module.import_alias_tgt = ImportAliasTarget.ensure(targets, module.path)
        module.project_imports_tgt = ProjectImportsTarget.ensure(targets, module.path.project)
        module.project_imports_tgt.add_module(module)


# Manual module without module resource, like a lone config one, gets no target: it can not be imported.
def _create_manual_target(module, targets, resources):
    path = module.path
    try:
        piece = resources[path.module_resource_name]
    except KeyError:
        return
    module.module_tgt = ManualModuleTarget(path, piece)
    targets.add(path.project, module.module_tgt)


def _run(transport, selectors, job_pool, master_identity, workers, targets, goal):
    with job_pool.running(master_identity, workers):
        while True:
            for tgt in targets.enum_runnable(goal):
                job_pool.start_job(tgt)
            if not job_pool.pending:
                break
            if not selectors.run_once(RESULT_TIMEOUT_SEC):
                log.warning("Timed out waiting for job results")
                break
        log.info("%d import jobs are finished", len(job_pool.completed))


def _target_state(tgt):
    return tgt.state.name.lower()


def _log_targets(targets):
    log.info(
        "%d/%d targets resolved, %d failed",
        sum(1 for t in targets if t.state == TargetState.RESOLVED),
        len(targets),
        sum(1 for t in targets if t.state == TargetState.FAILED),
        )
    for tgt in sorted(targets, key=lambda t: t.name):
        log.info("Target %s: %s", tgt.name, _target_state(tgt))
        if tgt.state == TargetState.RESOLVED and tgt.result:
            log.info("  result: %s %s", mosaic.put(tgt.result), tgt.result)
        for dep in sorted(tgt.deps, key=lambda t: t.name):
            log.info("  dep %s: %s", dep.name, _target_state(dep))


# Test modules know why tests got into a cycle.
def _cycle_hint(cycle):
    for tgt in cycle[:-1]:
        if isinstance(tgt, TestModuleTarget):
            if hint := tgt.cycle_hint(cycle):
                return hint
    return None


# A cycle is one diagnostic, but each member needs it when inspected on its own.
def _target_errors(targets, cycles):
    messages = defaultdict(list)
    for tgt in targets:
        if error := tgt.error:
            messages[tgt.name].append(error)
    for names, hint in cycles:
        message = f"Dependency cycle: {' -> '.join(names)}"
        if hint:
            message += f". {hint}"
        log.error("%s", message)
        for name in names[:-1]:  # The repeated first name closes the path.
            messages[name].append(message)
    return {name: '\n'.join(lines) for name, lines in messages.items()}


def _compile(
        transport, selectors, job_pool, resource_namer, dump_resource_module,
        master_identity, workers, projects, modules, resources, orphans):
    targets = TargetSet(projects, modules, resources)
    _create_targets(modules, targets, resources)
    dynamic_count = sum(1 for m in modules if m.type == ModuleType.DYNAMIC)
    log.info("%d modules, %d dynamic", len(modules), dynamic_count)
    log.info("%d targets", len(targets))
    _run(transport, selectors, job_pool, master_identity, workers, targets, targets.all_tgt)
    resource_tree = build_resource_tree(resource_namer, dump_resource_module, projects, resources, targets.project_tgts)
    # A project that lost its last module has no new files, just like a
    # failed project. Only the final project state distinguishes them.
    resolved = {tgt.project_name for tgt in targets.project_tgts if tgt.state == TargetState.RESOLVED}
    _log_targets(targets)
    target_states = {tgt.name: tgt.state for tgt in targets}
    cycles = [([tgt.name for tgt in cycle], _cycle_hint(cycle)) for cycle in targets.cycles]
    errors = _target_errors(targets, cycles)
    return CompileResult(
        resource_tree=resource_tree,
        removed_resources={(project, path) for project, path in orphans if project in resolved},
        target_states=target_states,
        errors=errors,
        cycles=cycles,
        constructors=targets.constructors.pieces,
        )
