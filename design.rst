Hyperapp design
---------------

The `requirements <requirements.rst>`_ record the user's decisions. This
document explains how boot, base and the resource compiler (RC) work
together. The contracts here guide
changes across components; implementation choices can be revised without
changing the requirements. The `RC migration plan <hyperapp/rc/migration.rst>`_ tracks
what works today, open questions and verification.

RC: work and ownership
++++++++++++++++++++++

The master builds a graph of targets. Workers run import and test jobs;
only the master applies their results to the graph. The graph and its
accepted constructors belong to one compilation. A worker can cache a
Python module across jobs, but a successful target says nothing about
which worker has already imported it.

Targets have two kinds of dependencies:

* **Readiness.** A module waits for its imports and contributing tests.
  An import or test alias follows the current attempt, so a caller need
  not change its dependency when another attempt is scheduled.
* **Membership.** Project targets collect the status of their own work,
  including tests without output. ``all`` collects the projects. A module
  does not wait for its entire project, much less its importers.

This distinction lets an independent library finish when a consumer fails.
RC continues scheduling other work after a failure. A dependency cycle
fails its members. ``CompileResult`` reports target states, direct errors,
cycles, accepted constructor payloads and available files. An error belongs
to the observing target, not every target blocked by it. The CLI writes
available output before returning failure if ``all`` did not resolve.

Classification
~~~~~~~~~~~~~~

A manual file supplies resources as written. If it defines a module
resource, that module is ready immediately. A dyn source without a manual
file starts with an import target and no assigned role.

The first import attempts in a project collectively establish roles.
An outgoing ``tested.code`` import identifies a test module, regardless
of filename. Another module's incoming fixture import can identify a
fixture module even if its own source looks like ordinary code. Remaining
dyn modules are compiled.

An incomplete attempt can still report first imports. A failed one can
hide a role, so its project cannot classify from the remaining results.
Hold first results until classification; create all the module targets
before applying dependencies, tests, retries and constructors. A later
application error belongs to the original attempt, not whichever job
happened to finish last.

Forward dependencies identify a module by its logical Path. They wait
for project classification, then for the appropriate target. The Path
stays the same when the target changes. No requirement points backwards
from a project to the projects that consume it.

Imports and tests
~~~~~~~~~~~~~~~~~

An import recorder turns a lookup into a requirement. Importing an
unresolved name need not force its value. Using the value can interrupt
the attempt; retry with the blocking requirement and what was already
forced. An incomplete attempt that makes no progress fails. Waiting for
every observed name on retry would deadlock modules sharing a test.

Validate all observed imports, including unused bindings and attempts
that returned normally. The successful import determines final code
dependencies. Resolve aliases before testing for mixed ``code`` and
``tested.code`` imports. Missing modules, manual files without a module
resource and code imports of test modules fail the importer.

A test can exercise three kinds of module:

* A local compiled module is **recorded**. Its import alias and dependencies
  must be ready, but its final output depends on this very test. Waiting
  for that output would create a cycle.
* A foreign module is **complete**, as it would be for any other consumer.
* A manual module is **loaded**, even for a test in its own project.

These rules apply per tested module during every import attempt and test
execution. Direct imports between modules tested together use the same
recorded versions. An intervening untested module needs completed imports.
If that leads back to a recorded module, report the dependency cycle;
direct cycles also cannot be represented by content-addressed references.

Types and boot services are **preloaded**. They never block a job, but
only lookups actually observed at import or in successful local tests
become module imports. Clear usage between jobs even on a cached recorder.
Keep import-time observations: a later test on the same worker may never
execute the module body again.

``htypes.builtin`` names protocol types. Type imports search the nearest
module first, then project aliases from the imported project's root. A
nearer module shadows a farther one even if the requested type is absent.
``.services`` names boot services, not application service registrations.
Recording a service lookup does not depend on calling it.

Boot and RC: resource names and references
++++++++++++++++++++++++++++++++++++++++++

A qualified resource name is the global project, module path and local
key. Resource references are relative to the defining module. The empty
project prefix and ``local_name`` mean the current project; ``builtin``
is reserved. Only direct project imports are visible. A colon separates
name components, so a project name or alias containing it cannot round trip.

A content ref identifies a value, **not which name was used**. Two imports
can select equal modules from different projects. Preserve the resolved
Path for each Python binding. For YAML, use the decoded definition and
its reference map, not a reverse search through pieces or an assumed
traversal order. The same spelling in two definitions can select different
resources. Register names before resolving headers and values: alphabetical
output may put a service before its own type.

Track expected generated paths even on clean builds. Otherwise the same
forbidden manual reference could look like a missing resource on one build
and resolve to stale data on the next. Include file and text lookups in
this rule and diagnose the reference in the referrer's own namespace.

`Equal roots <hyperapp/rc/test/resources/equal_roots/>`_ illustrates why even a
successful reload is insufficient evidence of correct provider selection.

Boot and RC: persistent type identity
+++++++++++++++++++++++++++++++++++++

The `identity requirements <requirements.rst#boot-and-rc-persistent-type-identity>`_
separate runtime equality from compilation policy. A location cannot
identify a type after a move. Shape alone merges independent declarations;
UUID alone merges incompatible descriptions, potentially redirecting an
actor's reverse lookup to another wire description.

Compare resolved declarations recursively, not flattened fields or
resource spellings. Two empty bases can give different ancestry. Lists
and options are structural over their operand. Aliases, fields, instances
and wrappers introduce no new identity. An unchanged copy compares equal
across boots even though each boot constructs its own Python value class.
Ancestry accepts a matching ancestor; an expected capsule type is exact.

The runtime can therefore cache different descriptions of one UUID
without a boot-wide declaration table. A repaired build in the same boot
uses the current workspace and sidecars, not the history of animated types.
RC still checks each referenced declaration independently: a signature
containing a field type's UUID cannot detect a change behind that UUID.

Boot and base: wire and runtime
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``record_mt`` and ``exception_mt`` carry ``uuid``, ``name``, ``base``
and ordered ``fields``. Instances refer to the description instead of
repeating the ID. An unchanged description keeps its content ref for the
same encoding. Python class labels affect neither dispatch nor wire bytes.
Even the full name and ID need not distinguish different schemas.

Boot starts with a fixed vocabulary of builtin types, including the meta
types needed to describe other types. The pre-seeded ``builtin_mt`` ref
breaks the dependency on its own encoding. For unresolved YAML resources,
Boot derives a temporary type with identity ``resource_def:<source ID>``
and strings in place of refs. It has no wire description and does not
declare another user type.

Mosaic needs both the Python value class and the wire type: ``True`` and
``1`` compare equal, and the same empty tuple can represent lists of
different types. Decoders construct the receiver's actual classes, not
equal classes from a different boot. A description can precede its own
dependencies in a bundle. Resolve them before decoding an instance;
fail at a missing dependency rather than reordering instances.

RC: source identities
~~~~~~~~~~~~~~~~~~~~~

``widget.types`` and ``widget.dyn.py`` own separate resource locations.
Their sidecars are ``widget.t.identities.yaml`` and
``widget.identities.yaml`` respectively. Keys locate declarations locally;
they are not part of equality. For example::

  widget.service.t:
    name: widget
    uuid: 8fae8637-15f8-4c7a-9532-6404f3af928b
    signature: "..."

Allocate static IDs before resolving references. Resolve handwritten and
compiled definitions together, preserving the names selected through
imports and re-exports. Validate declarations and signatures before
starting workers or writing files. Preserve the original name for rename
diagnostics. Report the UUID, differing declarations and both locations
when known. Never refresh a signature just because the declaration changed.

The persisted signature is lowercase SHA-256 hex of compact UTF-8 JSON
without ASCII escaping::

  [kind, name, base, [[field, type], ...]]

Kind is ``record`` or ``exception``. An absent base is null. Resolved
types are tagged pairs ``["uuid", id]``, ``["builtin", symbol]``,
``["list", type]`` or ``["optional", type]``. Preserve field order.
The format excludes paths, aliases and Python hashes so moves and process
restarts do not invalidate existing sidecars.

Retain unused entries. Removing one declaration and adding another can
look exactly like a rename. Resolve that ambiguity within its own file;
unrelated unused entries elsewhere cannot block an addition. A retained
entry still constrains explicit reuse of its UUID. Reject duplicate
sidecar keys and malformed entries, unlike ordinary resource mappings.
No historical check is possible for a lone handwritten edit or a move
that lost both the original and its sidecar.

Generated identities
~~~~~~~~~~~~~~~~~~~~

The master derives local keys from accepted constructors, including
shared children that no constructor returns as roots. Allocate before
constructing instances or refs: naming at dump time is too late.
Equal requests for a provider Path and key share one entry. Different
requests for that key are a local naming collision. Check assigned UUIDs
against static declarations and other generated declarations.

A later job may still claim an apparently unused entry. Defer ambiguous
additions until discovery settles and leave undecidable ones unwritten.
Reuse unambiguous allocations across retries. A later test failure can
prevent publishing output without invalidating an independent source ID.

Return changed sidecars separately in ``CompileResult.sidecar_tree``,
including on partial failure. Replace each file atomically before
publishing dependent YAML. Stop publication on replacement failure;
earlier successful replacements remain valid inputs to the next build.

Type module compilation
~~~~~~~~~~~~~~~~~~~~~~~

``palette.types`` produces ``palette.t.resources.yaml`` and exports names
such as ``palette.t:color``. A sibling ``palette.dyn.py`` owns
``palette.resources.yaml``. Only the final suffix is reserved.
The generated header marks ownership, not freshness. Boot can load
marked type YAML without source files; RC rebuilding that workspace
needs the source but not the previous YAML.

Resolve manual exports before type exports, nearest directory first
within each search, then imported projects. An ``aliases`` mapping
re-exports names without copying declarations. For example::

  aliases:
    path: :path.t:path
    test_function: test.t:test_function

Register aliases alongside definitions, reject collisions and resolve
targets in the exporting module's context. Preserve the target reference
for publication checks. Emit list and optional wrappers as ordinary
definitions; keep inherited fields on the base.

RC itself starts from checked-in resources. Regenerate and commit matching
type output when changing bootstrap sources. A type-only build can do this
without running unrelated dyn tests. If the running compiler's resources
are broken, rebuild them from a working checkout.

Base and RC: job isolation
++++++++++++++++++++++++++

The worker reuses marker registrations across jobs. It looks up templates
by marker path, but resolves their dependencies in a fresh job subsystem
built from the parent's configuration pieces, not its mutable service
instances. Boot services and transport stay in the worker. Bind the
probe context and collector before resolving marker dependencies so
direct and indirect requests see the same job.

An import job activates its own recorded module and the local tested
modules it loads. A test job activates those tested modules, **not** the
test module itself. Its declarations were observed at import. On a
different worker the first test can execute module-level calls again;
the tested modules must already be instrumented then.

Cached wrappers keep the callable, provider Path and service references.
They ask the active context for state and services on use. A single
non-nested context suffices because a worker runs one job at a time.
Closing it detaches resolvers and clears discoveries even if a wrapper
or a service retained a reference. Discovery inspects the underlying
function; execution goes through the decorated callable so binding and
wrappers still work.

Constructors
~~~~~~~~~~~~

The wire envelope identifies a constructor by provider Path and a
nonempty semantic key, and references a concrete payload. The key is
not an output name. The collector shares the probe discovery sink;
only constructor entries go into the snapshot.

An import-time declaration belongs to the exact recorded Python module.
Keep its serialized metadata there: cached animation does not repeat
decorators. A completed import may survive a later test failure, but
observations made by calling the module belong only to that attempt.
An inactive module cannot contribute through a cached wrapper.

The master reconstructs the batch through ``rc_constructor_creg``. Import
results may name their own module and recorded local tested modules;
test results may name only the latter. Validate test-module declarations
but exclude them from output. Verify the envelope and payload round trip
and compare against both accepted and pending entries. On conflict report
the original and rejecting targets. Keep the first accepted snapshot
independently of subsequent use of the reconstructed object.

RC: resource output
+++++++++++++++++++

Importers use ``CompiledModuleTarget.result`` directly as a
``python_module`` piece. For output, ``build_resource_roots()`` combines
that piece with the roots supplied by the module's accepted constructors.

RC reuses ``resource_namer`` to assign names and ``dump_resource_module``
to serialize each output file.

Collect explicit placements before following any references. A failing
hook discards partial contributions. Reserve completed module locations
even in a failed project: otherwise an importer might copy a module to
a file where its source does not exist.

Explicit roots win locally and appear once per file. A constructor can
supply a local name for a generated instance whose type has no naming
actor. Two local names for one piece are an error. For references without
a selected provider, search the current project, builtins and sorted
direct imports. Prefer a loaded name within each project, then an explicit
root, breaking ties by path and name. Define otherwise unnamed children
in each file needing them; a single arbitrary placement could introduce
an undeclared project dependency.

Publish only files of successful projects. Propagate failures through
references actually emitted, not every piece encountered while naming.
Repeat until remaining references are satisfied. This keeps independent
output available even when equal pieces occur in several projects.
Ignoring old output lets a repaired consumer rebuild even when a retained
file refers to a provider's obsolete root.

Exclude orphaned generated files from inputs just like other old output.
``CompileResult.removed_resources`` lists their project and relative path
only for projects that succeeded, including projects with no modules left.
Apply removals after writing the new files. A failed consumer does not
prevent cleanup in a successful project.

Base and RC: object services
++++++++++++++++++++++++++++

``@mark.service`` and ``@mark.service()`` on a synchronous zero-argument
free function declare an object service at import. The function remains
callable. Its constructor supplies the function attribute, empty record
``<name>.service.t``, instance ``<name>.service`` and
``<name>.service-actor`` using the object adapter. The base system and
adapter resources must be visible. Runtime setup constructs the object
lazily and caches it once per subsystem.

Service provider targets (planned)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Discover providers while building the graph. A post-build scan cannot
give a dependent job a readiness dependency. A manual registration
selects a qualified type definition; a compiled one comes from an
accepted constructor's Path and key. Keep the registering layer separate
from the declaration it selected.

For each consumer, visit direct imports once in first-alias order, then
the local project. Within a project apply generated registrations before
the manual root ``config:config``. Loading a worker configuration does not
activate it as an application layer. Manual overrides of generated services
can use identical type copies without reading generated dyn output.

Apply layer precedence by runtime type **before** grouping candidates by
visible name. An override has its own target; the original must remain
available to other consumers. Preserve qualified names for diagnostics.
Distinguish a missing name from a failed provider. Lookup stays pending
while unfinished discovery could add a provider or make the name ambiguous.

Job configuration and runtime output use the same completed contributions.
Local probes must not wait on their own tests. A configuration-only file
owned by RC belongs to the project, so lack of a matching module source
does not make it an orphan.

Bindings and lifetimes (planned)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Concrete service probes infer object or factory bindings. Equivalent
calls must agree regardless of argument spelling. Merge configuration
by controller and actual key. Missing data is not a request for a typed
actor. Test parameters can request services by name.

Fixture declarations travel separately from published constructors
because a test can run on a different worker. Resolve the function in
that worker. ``@mark.fixture.obj`` supplies the object even if callable;
``@mark.fixture`` uses binding inference. Share instances only within
one attempt. Finalize generator objects in reverse construction order
while dependencies are live, before reporting success. Generator
factories remain caller-owned.

An untyped actor learns its type from a call. A typed declaration makes
the provider known earlier but still needs a final binding. Resolve by
registry identity and type against the actual registry instance. Emit
``system.actor`` resources with service references and typed registrations.
For inherited methods retain the actual subclass's attribute path.
