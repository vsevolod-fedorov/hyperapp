import pytest

from hyperapp.boot.resource.workspace import Project, Workspace, WorkspaceError


@pytest.mark.parametrize('alias, provider', [
    ('', 'consumer'),
    ('local', 'consumer'),
    ('builtin', 'builtin'),
    ])
def test_import_cannot_redirect_implicit_alias(alias, provider):
    projects = {
        'library': Project('lib', 'lib'),
        'consumer': Project('app', 'local', {alias: 'library'}),
        }
    with pytest.raises(WorkspaceError) as error:
        Workspace(projects)
    assert str(error.value) == f"Project 'consumer': Ambiguous project alias {alias!r}: {provider!r} and 'library'"


@pytest.mark.parametrize('name, local_name', [('builtin', 'local'), ('consumer', 'builtin')])
def test_builtin_project_name_is_reserved(name, local_name):
    with pytest.raises(WorkspaceError) as error:
        Workspace({name: Project('app', local_name)})
    assert str(error.value) == f"Project {name!r}: 'builtin' is reserved for builtin resources"


def test_import_can_repeat_implicit_alias_for_same_provider():
    imports = {'': 'consumer', 'local': 'consumer', 'builtin': 'builtin'}
    workspace = Workspace({'consumer': Project('app', 'local', imports)})
    assert workspace.projects['consumer'].imports == imports
