class _AggregateTarget:

    error = None
    result = None

    def __init__(self, targets):
        self._targets = targets

    def __repr__(self):
        return f"<Target:{self.name}>"

    @property
    def state(self):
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

    @property
    def resource_roots(self):
        return {loc: tgt.resource_roots for loc, tgt in self.resource_targets.items()}
