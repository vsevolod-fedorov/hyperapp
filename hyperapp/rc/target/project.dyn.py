import logging
import traceback

from .code.target.state import TargetState

log = logging.getLogger(__name__)


class _AggregateTarget:

    error = None
    result = None

    def __init__(self, targets):
        self._targets = targets

    def __repr__(self):
        return f"<Target:{self.name}>"

    @property
    def state(self):
        if self.error:
            return TargetState.FAILED
        return self._targets.deps_state(self.deps)


class AllTarget(_AggregateTarget):

    name = 'all'

    @property
    def deps(self):
        return self._targets.project_tgts


class ProjectTarget(_AggregateTarget):

    def __init__(self, targets, project_name):
        super().__init__(targets)
        self.project_name = project_name
        self.name = f'project/{project_name}'
        self.deps = set()
        self.resource_targets = {}

    def add_resource_tgt(self, path, tgt):
        self.resource_targets[path.location] = tgt

    def output_failed(self, error):
        self.error = ''.join(traceback.format_exception_only(error)).strip()
        log.error("%s: %s", self, self.error)

    @property
    def resource_roots(self):
        if self.state == TargetState.RESOLVED:
            try:
                return {loc: tgt.resource_roots for loc, tgt in self.resource_targets.items()}
            except Exception as x:
                self.output_failed(x)
        # A completed module can be imported even if another target fails its project.
        # Reserve its location: copying the module to the importer would look for its
        # source there, and reusing a previous generation could bind stale code.
        return {
            location: (tgt.result,)
            for location, tgt in self.resource_targets.items()
            if tgt.state == TargetState.RESOLVED
            }
