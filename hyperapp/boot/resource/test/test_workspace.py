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


def test_invalid_alias_rejected_even_with_another_alias_for_the_same_provider():
    projects = {
        'library': Project('lib', 'lib'),
        'consumer': Project('app', 'local', {'bad:alias': 'library', 'lib': 'library'}),
        }
    with pytest.raises(WorkspaceError) as error:
        Workspace(projects)
    assert str(error.value) == "Project 'consumer': Project alias 'bad:alias' cannot contain ':'"


def test_local_name_cannot_contain_colon():
    with pytest.raises(WorkspaceError) as error:
        Workspace({'consumer': Project('app', 'bad:local')})
    assert str(error.value) == "Project 'consumer': Project alias 'bad:local' cannot contain ':'"


@pytest.mark.parametrize('name, imports', [
    ('bad:name', {}),
    ('consumer', {'lib': 'bad:name'}),
    ])
def test_project_name_cannot_contain_colon(name, imports):
    with pytest.raises(WorkspaceError) as error:
        Workspace({name: Project('app', 'local', imports)})
    assert str(error.value) == f"Project {name!r}: Project name 'bad:name' cannot contain ':'"


def test_import_can_repeat_implicit_alias_for_same_provider():
    imports = {'': 'consumer', 'local': 'consumer', 'builtin': 'builtin'}
    workspace = Workspace({'consumer': Project('app', 'local', imports)})
    assert workspace.projects['consumer'].imports == imports
