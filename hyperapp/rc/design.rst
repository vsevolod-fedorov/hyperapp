Resource compiler design
------------------------

Compiler (``compile.dyn.py``) makes ``.resources.yaml`` files for dyn modules of workspace projects.
Work is a graph of targets; jobs of runnable targets are run by subprocess workers, results update the graph.
Worker count is given to it (``--workers`` of ``main``, 2 by default); it decides which jobs share a worker.
It returns ``CompileResult``: generated files, target states, errors for direct failures and cycle
members, dependency cycles, and accepted constructor payloads by provider.
RC builds the ``all`` target by default. ``CompileResult.succeeded`` is true only when ``all`` resolves.
The CLI writes the available resource tree before returning exit status 0 for success
or 1 for failure. A failed consumer test therefore fails the build without discarding the provider's
files (``test/test_cli.py``).
Tests in ``test/test_rc.py`` check these for each rule below, on a workspace in ``test/resources/``;
workspaces named below are there.

Modules
+++++++

* Manual: has a ``.resources.yaml`` without the auto-generated line. Not compiled.
  One having a ``<name>.module`` resource gets a ``module/manual/<project>/<path>`` target, resolved from the start
  to that loaded resource; code imports of it resolve to it, as written (``manual_module_import``).
  A manual module can have tests in its own project or in another. They run and report failures,
  but never generate or modify its hand-written resources (``manual_module_tested``).
* Compiled: other dyn modules. Resources are generated for them.
  A generated ``.resources.yaml`` without its matching ``.dyn.py`` is an orphan. RC names both
  files and exits before starting workers or writing output (``test_generated_resources_without_source``).
* Test: a dyn module having ``tested.code`` imports. Gives no resources; its ``test_*`` functions are run.
  Name, like ``.tests`` suffix, does not matter (``test_module_by_imports``).
* Fixtures (planned): a dyn module imported by a test or another fixtures module through ``fixtures``, for example
  ``from .fixtures.my_fixtures import something``. Fixtures modules give no generated resources.
  Their role comes from incoming imports, not their name or their own source alone. A module cannot be used
  both as fixtures and as ordinary code (including tested code); that is an error.

Currently RC and its dependencies (``rc`` and ``base``) use only hand-written
``.resources.yaml`` files. RC must be able to boot before it can generate any resources.
The ordinary runtime loader reads these projects at startup. They can also be part of the
workspace being compiled: their tests run without producing resources. The planned
`Type module compilation`_ changes this for type modules only.

During workspace compilation, generated ``.resources.yaml`` files are outputs only.
The entire first line must be ``# Automatically generated file. Do not edit.`` (LF, CRLF or
end of file). A file with a longer comment is manual. RC excludes generated files from
the tree given to the resource loader. Their bodies need not even be valid YAML. Only manual
resources, type modules and builtins supply loaded names.

For now, manual resources cannot refer to generated resources, even as types or file data.
RC tracks the expected output paths of all dynamic modules before classification, whether or not a
previous output exists. A forbidden reference fails before workers start, naming the referrer
and the resource or file using the referrer's project alias. Allowing such references would
require resolving them against the current compilation.

The ``.t`` suffix of a resource location is reserved for type modules: ``palette.types``
defines ``palette.t``. RC currently rejects ``*.t.dyn.py`` and ``*.t.resources.yaml`` during module
discovery, before filtering previous output or starting workers. The ordinary resource loader
also rejects ``*.t.resources.yaml`` before reading definitions. This applies to hand-written
and generated files, even without a corresponding ``.types`` file. Only the final suffix
matters: ``palette.t.preview.dyn.py`` is valid (``type_import_projects``).
`Type module compilation`_ will admit marked type output at this location.

Each project decides the roles of its own modules. Only its own tests can contribute to its compiled
resources; another project's tests consume the result (see `Tested modules`_).
Dyn modules start as neutral ``Module`` records with type ``DYNAMIC`` and import targets only.
Classification waits for all first imports in that project:
another local module's first attempt may identify an otherwise ordinary-looking module as fixtures.
The fixtures stage will propagate roles from local tests through local fixture-to-fixture imports.
An import from another project cannot turn a provider into a fixture or change its role.
Only after the project's barrier resolves can the appropriate module targets be created.
Tests and fixtures never have a ``CompiledModuleTarget``, even provisionally (``test/test_module_targets.py``).
The barrier is implemented now; fixture imports, role propagation and mixed-use diagnostics belong to the
later fixtures stage.

Imports
+++++++

``Workspace`` validates project names and aliases at construction, before reading any project files.
The colon separates fields in ``project:path:name``. Boot uses a global project name in this
position, so neither project keys nor provider names in ``imports`` may contain ``:``.
Resource files use aliases instead, so the same restriction applies to ``local_name`` and
every import alias. RC may write the first alias for a provider even when Python uses another
(``boot/resource/test/test_workspace.py``).

The empty prefix and the project's ``local_name`` refer to the project itself. ``builtin``
is reserved for builtins and cannot be a project name or ``local_name``. An explicit import
may repeat an implicit alias only for the same provider. Several aliases may name one provider.
These rules ensure that a generated reference selects the same provider on reload. The
``equal_roots`` tests check the piece behind each import, including two aliases for one provider.

``load_resources()`` returns ``LoadedResources(resources, sources, definitions)``.
``resources`` maps qualified names (global project, module path tuple, local key) to resolved
pieces, including builtins and type modules. ``sources`` maps pieces to source information.
Equal pieces can have different names, so their source information cannot identify which
name a reference selected.

``definitions`` maps the qualified name of every YAML definition to a ``LoadedDefinition``,
even if the value contains no references. Builtins and ``.types`` entries have no YAML
definition. ``value`` is the decoded value before reference resolution.
``references`` maps each original reference spelling in that value to the qualified name
selected in the defining module. Repeated spellings share one entry; different aliases keep
separate entries even when they name the same resource. The YAML ``type`` header and source
file names are not value references (``boot/resource/test/test_resource_module_loader.py``).

Module is imported by a job through an import recorder: imports not resolved yet are recorded,
and give requirements (``code_req.dyn.py``, ``type_req.dyn.py``, ``boot_service_req.dyn.py``). Requirement prefix
(``code``, ``tested.code``, ``htypes``, ``services``) is passed by registration, in ``job/worker_config.resources.yaml``.

One importing module must use only one prefix for a given provider: either ``code`` or ``tested.code``.
RC compares resolved module paths, so renaming a Python binding, importing another attribute, or using
another alias for the same project does not avoid the check. This applies to local, foreign and manual
subjects, across import attempts and test runs. A different module may import that provider as ordinary
code even when the test declares it as a subject (``test_collection``).

Using a recorded, not resolved object at import time makes import incomplete; next import attempt is run
with the required modules resolved (``code_import_incomplete``). Attempt without new imports fails.
An ordinary module's retry keeps previously forced imports and resolves the requirement that stopped
this attempt. Merely importing another provider does not wait for that provider's tests: the two may
share a test module. Using its value at import time still needs the completed provider. All observed
requirements are validated, and the successful import supplies the final module's dependencies
(``probe_import_retries``).
For a local dynamic ``tested.code`` subject this supplies an active recorded provider, with its own imports
resolved as for a test job. The retry waits for its import alias and dependencies. Waiting for its
completed module would cycle through these tests (``probes``, ``constructor_import_cache``).
Import of a module not found, or of a manual one having no module resource, fails the importing target
(``code_import_missing``, ``manual_module_no_resource``).
Importing a test module as ordinary or tested code fails with an explicit diagnostic naming it
(``test_module_imports``, with one and four workers). Dependencies check this after classification too,
so the diagnostic does not depend on which first import finishes first.
Tests and test-module import retries also check the import dependencies of recorded providers. An alias must not
bypass an invalid code import rejected by the completed module target. Only the importer owns the
diagnostic. For example, ``code_import`` imports the test module ``checks`` as code; ``code_import.tests``
tests ``code_import`` and fails by dependency, without reporting a second import error.
The collecting first attempt remains complete; it never executed those resolved providers.

Types
+++++

Type is imported as ``htypes.<type module>.<type>``, usually by ``from . import htypes``.
Type module ``<name>.types`` is found by its name nearest to the importing module, like a code one;
``htypes.builtin.<type>`` is a builtin type.
Nearest type module is used even if it lacks the type. Types are loaded resources, resolved from the start.
Type of an imported project is imported as ``htypes.<project local name>.<type module path>.<type>``, path from
its root, as code is; local type module named like the project shadows it (``type_import_projects``).

All types seen by a module are given to its import recorders up front, so using a type never makes an import attempt
or a test run incomplete. Types used are still recorded, and only these get to module resources.
Type not found is not given, and fails the importing target (``type_import_missing``).

Types used only in functions are found when the owner's tests call them (``type_import``).
A module with no local tests gets only the types it uses at import time.

Persistent type identity
++++++++++++++++++++++++

**I3b.1 integration tree:** handwritten declarations have inline UUIDs and ``.types``
modules have matching identity sidecars. The first type YAML is staged in
``bootstrap/`` at the repository root. Boot services use UUID wire descriptions,
typed Mosaic entries and exact expected-type checks. The resource codecs,
``.types`` reader and compiler still produce module-based descriptions and
cannot yet supply these boot services with project declarations.

`The UUID constructors <../boot/htypes/nominal.py>`_ accept a string identity:
a declaration ID,
``builtin:<symbol>`` or ``definition:<source ID>``. Generate UUIDs by default,
but accept any nonempty string without a colon in the ``uuid`` field. Colons
are reserved for internal identities. I3b.1 still compares only kind and ID;
I3b.2 adds the rest of the declaration to runtime equality. Python protocol
declarations use ``builtin_record`` or the specialized ``ref_t`` directly.

Two teams can independently declare the same empty ``widget`` record and register different
actors for it. Both actors must work in one system, in either layer order. Conversely, a type
can move between directories or be copied to another project and still match the original.
Neither the current location nor the contents of the declaration distinguish these cases.

**RC requires one immutable declaration per UUID.** This includes the kind (record or
exception), declared type name, base, and ordered field names and types.
Developers must keep these intact. No type rename, field edit or change of ancestry is
permitted under an existing UUID. Declare a new type with a new UUID instead.
Services follow the same rule. A module locates a declaration; it is not part of
the type. Moving a type to a differently named file with its identity entry is
valid. Keep project, directory, module and alias names in resource lookup and
diagnostics only. No pre-UUID wire compatibility is required.

RC rejects a mismatch even if neither type is used or registered.
RC must identify a detected rename as an error, never silently allocate a replacement.
Report the UUID, the original and conflicting names and locations when known, and
what differs. Identical copies are valid. A different definition with that UUID is
a compilation error. At runtime the two descriptions denote different types.
This lets a receiver handle independently compiled inputs without coordinating
a global UUID registry or letting one description replace another.

Why the runtime must change
~~~~~~~~~~~~~~~~~~~~~~~~~~~

``ServiceConstructor.service_type`` currently uses the last module component and function
name. Two projects' ``widget.dyn.py`` files can therefore produce the **same** empty
``record_mt``. ``TypedDictConfigCtl`` in ``base/system/config.dyn.py`` assigns by animated
type; the later actor wins. The service cache also sees equal instances. The original
``a43955d5b`` test ``test_service_identity`` demonstrates this in a fresh interpreter:
left then right gives right for both requests, and reversing the layers gives left for
both. Use that test as a counterexample. An RC diagnostic cannot make both actors usable.

Qualifying by project and full path would break moves. Deriving an ID from the fields
would merge independent definitions and change identity on edits. A project-wide name
table would need extra disambiguation even within one project. Neither a globally unique
name nor a central allocation service should be necessary.

Runtime types and values
~~~~~~~~~~~~~~~~~~~~~~~~

* Two records or exceptions are equal **only when both UUID and declaration
  match**. Compare kind, declared name, resolved base and ordered pairs of
  declared field names and resolved types. Apply the same rule recursively
  through bases, fields, lists and options. Two empty bases can give different
  ancestry despite identical flattened fields. A rename alone changes the
  serialized description and must distinguish reverse-cache keys.
* Neither part suffices alone. ``job/import.types`` and ``job/test.types``
  have identical ``internal_error_result`` declarations except for UUID and
  must dispatch separately. Conversely, two versions of ``item`` with one
  UUID but different fields must coexist, even inside otherwise identical
  ``box`` types. Equal types must hash alike. A hash can use just kind and
  UUID: a collision still requires comparison of the declaration.
* Boot checks the format of each ID but does not check uniqueness across
  declarations. Keep normal lazy animation and process capsules in order.
  The bundler supplies all dependencies before an instance, though a type
  description can precede its base or field descriptions. Fail at an
  instance with a missing type; do not reorder or buffer instances.
* Keep the UUID consistency check in RC. Runtime caches distinguish changed
  descriptions by equality, so a failed compile needs no cache rollback or
  boot-wide reservation of UUIDs. A subsequent compile checks its own inputs
  and persistent sidecars, not the history of types animated by the boot.
* Treat field dictionaries passed to or returned by types as read-only after
  construction. The runtime relies on this convention rather than enforcing it.
  Derived records and exceptions do not redeclare inherited fields, so excluding the
  base's field names recovers the declared fields in order. Keep
  sorting independent of Python type objects. Python hashes are never persistent IDs.
* The constructors compare each ancestor by type equality. Keep
  exact-type tests (``is_record`` and expected capsule types)
  distinct from accepting subclasses. Record tuples include ``_t`` and exception values
  compare their ``_t`` and fields, so equal values of unchanged copies can be dictionary
  keys without making two independent zero-field values equal.
* Keep primitives and the built-in protocol vocabulary fixed. ``TList`` and ``TOptional``
  are structural over their operand, even when given a local alias. No ID for an import,
  alias, field, instance or container expression. A fresh copy of an outer type need
  not fork its referenced types.
* Give Python-defined boot records (including ``TRef``, meta types and private definition
  helpers) explicit reserved identities, distinct from user IDs. A tagged builtin key
  with a fixed protocol symbol suffices; no UUID file or lookup by user-supplied module
  name. Keep ``builtin_mt(name)`` and its pre-seeded phony self-reference: ``boot_services``
  needs refs, meta types and coders before it can load any projects. Direct test-only
  construction may use an explicit ephemeral identity, never an implicit name-based
  fallback for a persistent type.
* ``TypeToDefinitionMapper`` currently builds a second description for decoding
  YAML. At the switch use `definition_type <../boot/resource/definition_type.py>`_
  on the animated type instead. It replaces refs with strings, appends ``_def``
  and keys each projection by ``definition:<source UUID>``, even for empty
  records. Repeated nested types and bases share a projection within that walk.
  Keep the mapping local to the resource codec: these helpers are neither
  additional declarations nor wire types.

Python class names
~~~~~~~~~~~~~~~~~~

``TRecord`` and ``TException`` carry the declared name and UUID instead of a
module name and type name. A value's ``_t`` identifies the type. The Python
class implementing that value has a different lifetime: two boots in the same
interpreter can construct separate classes for the same UUID.

Give both classes the same stable ``__name__``. Append the first
four lowercase hex digits of SHA-256 over the UTF-8 identity string to the declared
name. For example, ``widget`` with UUID ``8fae8637-15f8-4c7a-9532-6404f3af928b``
becomes ``widget_28b5``. Use the same short label in ordinary instance
representations, preserving special formats such as ``TRef``. Builtins supply
their protocol symbols as explicit labels, bypassing hashing. YAML projections
use the default rule, including the ``definition:`` prefix in the input.

A short label can collide. Give ``__qualname__`` the full identity string after
the declared name to distinguish different IDs even when short labels collide.
Different schemas with the same name and UUID can share both Python labels.
Never change a label based on which type loaded first. Show the full
UUID in conflict diagnostics. Neither Python name participates in equality,
dispatch, fingerprints, serialization, resource naming or output ordering.
Create the value class when constructing the UUID type so concurrent users
share one class without a lock or cross-boot cache. Validate field names
before generating Python code. Exceptions reserve ``args`` (coerced to a
tuple by Python) and ``self`` (the initializer receiver).

Serialization and caches
~~~~~~~~~~~~~~~~~~~~~~~~

``record_mt`` and ``exception_mt`` contain ``uuid``, ``name``, ``base`` and
``fields`` in that order. The required UUID uses the existing string coders.
Animation calls ``validate_declared_identity`` before resolving base or field refs
and passes the string unchanged to the constructor. Source declarations use
the same validation, independent of schema conflict checks. The ID
travels in the type description, once per description, not in every instance. CDR encodes
the fields in order; ``make_capsule`` includes the type ref, and ``make_ref`` hashes the
whole capsule. The bundler must send the descriptions needed to decode a value in a
fresh boot, without access to sidecars. Keep the existing ref algorithm.

Keep the declared type name in the serialized description. An unchanged copy,
directory move or module rename preserves the description and its ref, given
the same encoding. A type rename changes the description and ref. RC rejects
the rename under the original UUID; boot can still read both descriptions.
This removes the need to transport display names separately.

* Dispatch and service instance reuse use semantic equality. ``setup_system`` must still
  isolate each subsystem. Do not change the generic service cache to Python identity.
* ``CachedCodeRegistry`` indexes hashable actors by equality. For wire types,
  equal actors now have one wire description. Test that ``PyObjRegistry`` reverses
  them to that description, including list and optional wrappers. Keep forward reuse
  of an identical meta piece. Keep CDR decoders tied to the actual type they construct,
  even when another boot has an equal type.
* ``Mosaic`` selects the explicit or deduced wire type before lookup. Local puts,
  incoming capsules and the phony bootstrap entry use ``(piece, type(piece), t)``.
  The Python class separates ``True`` from ``1``; the wire type distinguishes
  empty tuples sent as lists of different element types. Using the type itself
  avoids looking up the ref of ``builtin_mt`` while finding its own entry.
  ``base/test/test_bundler.py`` checks both orders through a fresh receiver.
* ``Mosaic.resolve_ref`` checks the cached type. On a miss ``Web.summon_with_t``
  pulls from its sources and uses ``decode_capsule``, which checks the type
  before decoding. Both paths require exact type equality when an expectation
  is supplied and raise ``UnexpectedTypeError`` on mismatch. The receiving
  registry's type is used even when the caller supplied an equal object from
  another boot (``boot/test/test_expected_type.py``).
* Ref traversal can reuse a picker for equal structures; equality alone
  cannot choose the spelling or origin of a resource reference.

Source identities
~~~~~~~~~~~~~~~~~

**UUID-aware compilation.** Assigning an ID needs only a local declaration
key and its sidecar. Computing a signature needs the resolved base and field
types. Keep these operations separate:

1. Parse each ``.types`` once with ``parse_type_module_source``. Collect local
   record and exception generators, check for ambiguous additions and assign
   missing UUIDs in memory before resolving references. Imports, aliases and
   structural wrappers introduce no new identities.
2. Register the UUID-bearing definitions and handwritten resources together.
   Use the existing resource resolver for imports, aliases, bases and fields.
   Read manual UUIDs through the record and exception codecs, including for
   indirect type headers. Neither a ``.t`` suffix nor a reverse lookup by
   piece identifies a declaration.
3. Validate and fingerprint the resolved descriptions before workers or writes.
   Group declarations by UUID for this compilation, not by runtime type.
   Compare each resolved declaration with the first for its UUID, including
   handwritten inputs and otherwise unused types. Check referenced declarations
   independently: a field's UUID in a signature cannot reveal changes to its
   target. Apply the same check to newly generated types against static inputs
   and each other before accepting them on the master. Identical copies pass.
   Use the same definitions for the target graph and for emission. Keep the
   selected resource keys for references: even identical copies of one UUID
   may need different paths in different modules.

Preserve import precedence: search manual exports before type exports, nearest
directory first within each search, then imported projects. Cover re-exports,
forward bases and the two ``sample_2`` modules in ``resolve_mixed_imports``.
Fields still use names known to the parser.

For workspace and resource YAML, keep PyYAML's standard ``SafeLoader``. A
repeated literal mapping key takes its last value, including in ``imports``,
``definitions``, ``aliases`` and field mappings. Detecting repetitions would require
custom loading for little benefit. Validate the resulting mappings: an alias
and a definition with the same name still collide, and distinct keys cannot
hide conflicting declarations of one UUID or duplicate registrations in a layer.

Keep a version-controlled sidecar per compiled module declaring types, keyed by local type resource
key. Comparing declarations for a UUID detects conflicts across inputs but cannot
detect an in-place edit after the original disappears. RC must also record a
fingerprint of the declaration. Keep the original type name for explicit
rename diagnostics. For example, ``widget.identities.yaml`` could contain
(fingerprint abbreviated)::

  widget.service.t:
    name: widget
    uuid: 8fae8637-15f8-4c7a-9532-6404f3af928b
    signature: "..."

Fingerprint the kind, type name, base and ordered fields using resolved type IDs and structural
wrappers. Use a fixed canonical encoding independent of source spelling, formatting,
paths, module names and Python hashes. Compare type names directly for rename
diagnostics. Never update this baseline to match an edited declaration. No local
check can recover history if both the declaration and its baseline are replaced.
The UUID contract remains
the developer's responsibility.

Fingerprint format: lowercase SHA-256 hex of compact UTF-8 JSON
``[kind, name, base, [[field, type], ...]]`` without ASCII escaping. Use
``record`` or ``exception`` for the kind, null for no base and tagged pairs
``["uuid", id]``, ``["builtin", symbol]``, ``["list", type]`` or
``["optional", type]`` for resolved types. Field order matters.

The keys locate the entries, not the types' runtime identities. RC uses this sidecar for
``widget.dyn.py``. ``widget.types`` defines a separate module ``widget.t``, so its
sidecar is ``widget.t.identities.yaml``, keyed by local declaration name. Imports and aliases
reuse the original type. Instances and actors do not get type IDs.

RC tooling assigns IDs for compiled declarations. Developers do not write them
in decorators or ``.types`` files.
Move or copy the sidecar with the unchanged module to preserve identity. A YAML key
may change independently of the declared name. Allocate a fresh ID for an independent
copy. Sidecars are source inputs: deleting generated resources must never delete or regenerate
them. A missing entry alone cannot distinguish a new declaration from a forgotten move.

For **handwritten resources**, authors supply the UUID directly. RC neither
allocates it nor maintains a sidecar for that file. Manual and generated YAML
use the same declaration format, for example::

  definitions:
    widget.service.t:
      type: builtin:type:record_mt
      value:
        uuid: 8fae8637-15f8-4c7a-9532-6404f3af928b
        name: widget
        base: null
        fields: {}

The UUID-aware record and exception resource codecs read and write the UUID. Reject
missing and malformed IDs. Preserve forward resolution and each definition's
reference map. RC checks conflicting declarations across all inputs. Without a
historical baseline a lone edited manual definition cannot be distinguished
from its original; preserving the contract there is the author's responsibility.

Allocation during compilation:

* By default a missing sidecar, entry or UUID means a new compiled declaration.
  Allocate a fresh random UUID once, before fingerprinting references between
  new types. Reject malformed IDs, repeated keys and malformed mappings. Check
  any recorded name and signature even if the UUID is missing. Never refresh
  a fingerprint to accept a changed declaration.
* Check for ambiguous additions **within one sidecar**. Retain unused entries.
  If a new key is absent and an old key is unused, report both and stop before
  allocation: removing ``foo`` and adding ``bar`` looks just like renaming
  ``foo``. To confirm an independent addition, add ``bar: {}`` to the sidecar;
  RC supplies its UUID, name and signature. To preserve an unchanged declaration
  under a different resource key, move its complete entry. Changing the declared
  name under that UUID is still an error.
* An unused entry in another module cannot block an addition. A move without
  its sidecar therefore gets a new identity. A retained entry still constrains
  an explicitly reused UUID. Never match by shape or silently prune unused entries.
* Resolve static declarations before workers. Discover generated declarations
  on the master from accepted constructors, including shared children. A failed
  or incomplete job contributes none. An unmatched key may still be discovered
  by another job: defer any addition that depends on deciding whether that key
  is unused. If discovery stays incomplete, leave the undecidable addition
  unwritten. Reuse validated allocations across retries.
* Sidecars are source, so a later test or output failure does not discard an
  already validated, unambiguous identity. Never write a conflicting sidecar
  or publish generated resources for a failed project. Return only changed
  files in ``CompileResult.sidecar_tree``, keyed like ``resource_tree``, even on
  partial failure. For an in-memory rebuild, overlay both trees on the inputs.
  The CLI replaces each changed sidecar atomically before publishing dependent
  YAML. A failed replacement stops publication without rolling back earlier
  replacements. Rebuilding with those sidecars changes no IDs or bytes.

Generated identities
~~~~~~~~~~~~~~~~~~~~

Supply real IDs to all generated type constructors before activating the new
wire format. Reuse the static compiler's allocation and signature checks.

The worker still declares ``service:<name>``. The master looks up ``<name>.service.t``
at the provider Path **before** building the type, its instance or any refs. Derive
the key once, shared by discovery and naming. Waiting for the dumper is too late:
the instance already needs an animated type. Pass a per-compilation lookup to the
constructor's resource construction, not a mutable allocator to markers. A shared
child such as ``common.service.t`` in ``multiple_roots`` needs an entry even when no
constructor returns it as an explicit root. Group declarations by provider Path
and local key before allocating IDs. Equal requests share an entry. Incompatible
requests for one key are a naming collision in the owning project: report both
declarations without assigning them a common UUID. A conflict between declarations
that already carry the same UUID remains fatal.

RC writes the UUID directly into each generated type definition, including child
types. The runtime reads only that declaration, never the sidecar. A failed
rebuild cannot change the UUID in a retained file. YAML remains inspectable;
bundles still carry values and types between processes.

Type module compilation
~~~~~~~~~~~~~~~~~~~~~~~

I1 reserves the IDs in ``*.t.identities.yaml``. The I2 ``bootstrap/`` tree
mirrors paths relative to ``hyperapp/`` so I3 can overlay the prepared files
on the corresponding projects in tests. It lies outside all live resource
roots until I4c. The following contract applies after the switch.

**Only RC compiles types.** The user explicitly runs RC for ``base`` and ``rc``
just as for application projects. Runtime boot, including RC's own startup, loads
resource YAML. It never parses ``.types``, consults identity sidecars or invokes
compilation, even when output is missing or stale. Python modules still reference
their Python source files.
Filter out ``.types`` and identity sidecars before reading file contents for
runtime boot. RC collects these inputs separately for the workspace it compiles,
even when the two trees share a directory.

``palette.types`` plus ``palette.t.identities.yaml`` produces
``palette.t.resources.yaml``. Keep ``palette.t:color`` references. The loader
reads the UUID from the definition and never derives a type attribute from the file stem. Admit
generated type YAML at this reserved location; keep rejecting manual ``*.t.resources.yaml``
and all ``*.t.dyn.py``. A sibling ``palette.dyn.py`` still owns ``palette.resources.yaml``.

Use the same first line and blank separator as for generated dyn resources::

  # Automatically generated file. Do not edit.

  definitions:

The exact first line marks compiler ownership, not freshness. On an explicit
build RC creates missing output and regenerates marked output from current
sources and sidecars, without parsing its old body. An unmarked file at the
reserved path is an error; never overwrite it. A marked ``palette.t.resources.yaml``
without ``palette.types`` is an orphan in the workspace. Runtime loading requires
no corresponding source file and never triggers regeneration.

RC excludes previous type and dyn outputs from workspace inputs. Before worker
jobs it resolves current type sources together with manual definitions, including
forward and mixed imports. Manual references to compiled type modules use these
current definitions. This does not allow references to generated dyn resources.
Preserve nearest-module resolution, aliases and re-exported names. An optional
top-level ``aliases`` mapping exports local names without copying declarations
or assigning IDs. For example, ``job/import.t.resources.yaml`` exposes
``job/import.t:path`` and ``job/import.t:test_function``::

  aliases:
    path: :path.t:path
    test_function: test.t:test_function

Resolve each target by ordinary resource reference rules in the exporting
module. Register aliases alongside definitions before resolving either; reject
collisions. Fields and bases can then use the local names. For an import
``as`` another name, the alias key is the new name and the target retains
the provider's key. Keep the target reference for publication checks.
Lists and options use ordinary ``list_mt`` and ``optional_mt`` definitions
with ``element`` and ``base`` references respectively. The prepared files
share repeated wrappers within a module under local keys such as
``ref_list.t``. These helpers have no UUID. For records and exceptions,
preserve declared field order and keep inherited fields on the base.
Include type-only projects in publication checks against the references
actually emitted.

Allow the user to select just the type modules in RC, without running dyn
tests. This permits explicit regeneration even while a bootstrap project's tests
depend on features still under development. The normal full build still checks
the whole project.

**Bootstrap:** prepare the first ``*.t.resources.yaml`` by hand for every
``.types`` module in ``base`` and ``rc`` before starting the UUID-aware compiler.
Use the generated header so RC owns subsequent regeneration. Supply matching
sidecars up front: otherwise the first compile would allocate different UUIDs.
Supply inline UUIDs for handwritten definitions before fingerprinting compiled
types that refer to them. Implement and test the UUID-aware runtime loader
against the prepared YAML first. It needs no compiler or source identities
outside the YAML. Then build RC's source reader on the same resolver. Check in
the marked bootstrap YAML, including test boot resources, when switching the
wire format and all producers together. RC must then be able to emit type YAML
for a clean workspace without reading any previous output.
Verify that RC reproduces the initial types from source without reading the
seed YAML as workspace input. When changing these type sources,
explicitly regenerate and commit the matching output with them. Boot reads
the checked-in resources; compiling the workspace ignores those same files and
rebuilds them from source. If the running compiler's resources are missing or
broken, use a working checkout to rebuild them. Boot never invokes compilation.

Boot services
+++++++++++++

Boot service is imported as ``services.<service name>``, usually by ``from .services import (...)``.
Boot services are the builtin ones, loaded resources ``builtin:service:<name>``, resolved from the start;
they are the same for all modules. Like types, all are given to import recorders up front, so using one never
makes an import attempt or a test run incomplete. RC records the lookup, not the call:
``from .services import web`` at module scope records ``web`` even if only a function
calls ``web.summon`` (``boot_service_import``).
Boot service not found fails the importing target (``boot_service_import_missing``).

Markers
+++++++

``code.mark`` supports arbitrary attribute chains and bare and parameterized decorators. Outside active
modules it does not look up marker names: it is a no-op and returns the original callable unchanged
(``base/test/test_mark.py``). String and type arguments are decorator parameters, not bare callables.

Worker service ``marker_registry`` (``job/marker_registry.dyn.py``) maps a marker name tuple to a system actor.
The actor names its template function or class and the services to inject. A class template is instantiated
for each marker resolution, with the provider path as its first argument. A function template is bound with
``path=``; both forms get configured services by keyword. The provider path is ``rc.path.Path``: project name
and logical module path, never the dynamic Python name. An unknown name in an active module fails its import
with both names in the diagnostic (``marker_unknown``).

Activation maps exact dynamic Python module names to these provider paths. The name includes ``ROOT_PACKAGE``
and the content hash of the complete recorded ``python_module`` piece, so same-named modules in different
paths and projects are distinct (``markers``). Only modules in this map get real markers; every other module
animated by the same job keeps no-op behavior. Marker templates are worker-side; probe registrations and their
injected test services live in test-only worker config layers, not in generated module resources.

An import job activates its own recorded module and the exact recorded tested modules found in its config
items. A test job activates those tested modules, but not the test module itself: that module's import job
already did its discoveries.
A cached test module may keep objects decorated by that import job, but its markers are not called again by
the test job. Recorded local subjects are active both while the test module is imported and while its function runs
(``markers``).

Import retries and test jobs use the same recorded providers, including direct imports of another recorded
provider. Foreign subjects and other completed modules keep their ordinary marker behavior. A fresh worker
must activate recorded providers while importing the test module: its top-level calls need probes
immediately, and cached objects must stay instrumented for later test jobs (``probes``,
``constructor_import_cache``).
The job's activation map keeps each module's provider Path and full ref together as ``ActiveModule``;
the marker layer uses its paths and declaration replay checks its refs.
``test/test_probe_jobs.py`` checks a fresh worker importing an active provider and reusing the exact
cached probe in a test. ``probe_import_retries`` checks a second import retry and import-only service
uses through another tested provider, with one and four workers.

Activation is a non-nested job scope, cleaned by ``finally`` after success, failure and incomplete execution.
Its module map and provider paths are dropped, and the registry keeps no per-job template objects or service
resolver. Consecutive attempts and jobs, including failed and incomplete test runs, therefore start with fresh
activation state (``marker_incomplete``, ``marker_test_isolation``). There is no
constructor publication from a failed or incomplete job. Successful jobs carry a serialized constructor
snapshot, described below; marker execution itself does not change master targets.

``marker_utils.dyn.py`` exposes function validation and ``check_method_decorator_order``. Generic
recursive ``real_fn`` unwrapping and the shared order check live in ``probe.dyn.py``. Unbound
``classmethod`` and ``staticmethod`` descriptors stay visible to the order check; a bound method
preserves its receiver. Both method decorators must be outside marker and probe decorators, so Python
controls receiver binding. Probes reject the wrong order at construction, including wrapped descriptors.

Probes
++++++

``ProbeBase(path, fn)`` keeps the provider as ``rc.path.Path`` and the wrapped callable; Python module
names are not provider identities. Its ``path`` and immediate ``__wrapped__`` callable are available
outside jobs too. ``real_fn(value)`` is the single recursive, binding-aware unwrapping API; probes have
no separate ``real_fn`` property, which would lose the receiver when accessed on a bound method.
The default call delegates to the wrapped callable. Descriptors preserve instance and class binding,
including nested probes and ordinary wrappers around them; outer ``staticmethod`` keeps calls unbound.

``real_fn(value)`` follows interleaved ``real_fn`` and standard ``__wrapped__`` protocols in one traversal.
It preserves a bound receiver, rejects wrapper cycles including self-links, and does not ask proxy
``__getattr__`` for wrapper attributes. Visited wrappers stay alive during traversal so temporary bound
methods cannot reuse their identities. Test discovery uses the real function's module, signature and
sync/async/generator flags; execution still calls the outer wrapper. Discovery errors fail the import job.
``probes`` checks nested wrappers and bound methods; ``probe_isolation`` also checks parameter rejection
and generator exhaustion.

Each import or test job enters ``job_active`` from ``job/context.dyn.py`` around module animation,
discovery or test execution. It creates a fresh ``ProbeContext`` and a job subsystem. The active context is
worker-local and non-nested: a worker executes one job at a time, including its async test runner.
``probe.context`` looks up this active slot on every use.
Cached probes therefore bind to the current job even if their module is not animated again, and retain no
context of their own. Access outside a job raises.

``probe.state`` is a mutable dictionary owned by that context, distinct for every probe and job. Concrete
probes put job-local cached values and callbacks here, rather than on the cached wrapper. Context state is
keyed by identity, without invoking proxy equality or hash. ``context.discoveries.add(entry)`` stores an
opaque in-memory discovery; ``entries`` returns its current tuple. The foundation does not resolve values
or interpret discoveries. The small ``test/test_probes.dyn.py`` probe uses an injected test resolver to
exercise caching and recording, with no service-signature or object/factory inference.

Worker ``marker_registry`` owns definitions and exact marker-path lookup. It has no worker service resolver.
``marker_registry.bound(context.invite)`` binds all template dependencies to the job subsystem by resource
reference, including dependencies reached through service adapters and registry actors. The current context
is seeded as ``probe:probe_context.service`` before subsystem setup resolves any dependencies, so direct and
indirect injection use the same object. Parameter names do not select services. There is no fallback to the
worker's instantiated services or mutable registry configuration.

``base/system/system.dyn.py`` supplies ``subsystem_factory.service`` from ``setup_system``. The factory
replays the immutable configuration pieces used to build its parent; each call gets fresh service, adapter
and service-config registries, configs and lazily constructed service instances. Optional instance bindings
belong only to that subsystem and are not inherited by its children. This uses the existing subsystem
implementation and configuration controllers. Marker/test registrations from worker config layers are
therefore available to jobs without sharing their mutable instances. Transport and job dispatch continue to
use the worker subsystem. Boot services such as ``pyobj_creg``, ``mosaic`` and ``web`` retain worker lifetime.

``context.invite(service_ref)`` resolves a declared service reference through the job subsystem. Cached
probes retain resource references and resolve them on use; they must not capture injected instances or bound
resolvers in wrapper attributes. The test probe exercises a mutable service and a configured registry,
including transitive injection of the context and shared dependencies within a job.

Context exit detaches all probes by clearing the active slot and service resolver, clears every state
dictionary in place, drops the state's probe references, and clears and closes the discovery sink. The bound
marker registry also drops its resolver. A retained context or marker binding cannot resolve services after
exit, and cached probes do not keep the finished subsystem alive. A closed context cannot be reused;
a closed sink rejects new entries. Cleanup happens before result transmission, on success, failure and
incomplete execution. Discovery entries are discarded on exit; the constructor collector must already have
serialized successful entries into a candidate snapshot before that cleanup.
The sink stays generic: unrelated entries are never inspected or serialized by the constructor collector.
``test/test_probe_jobs.py`` checks these boundaries using the real worker config and job entry points,
including mutation isolation after success, failure and incomplete jobs, and release of job subsystems;
``probes`` and ``probe_isolation`` run with one and four subprocess workers.

Constructors
++++++++++++

``constructor.dyn.py:Constructor(path, key)`` is the minimal concrete constructor protocol. ``path``
is the provider's ``rc.path.Path``, and ``key`` is a nonempty, provider-local semantic identity, including
the constructor kind where necessary. It is not a generated resource name. ``piece`` returns the concrete
serializable payload; its type is registered with ``rc_constructor_creg`` to a pure ``from_piece`` actor.
The actor reconstructs a ``Constructor`` with the same path, key and payload. Its
``resource_roots(module)`` hook contributes zero or more pieces or named roots to the completed provider's file.

The wire envelope ``constructor.constructor`` contains ``path``, ``key`` and the payload ref. Successful
import and test result pieces carry ``constructors: ref list`` of these envelopes. Other result types have
no constructor field. The worker serializes pieces, not live constructors, probes, services or callbacks.

``ctr_collector`` is a job service seeded alongside ``probe_context`` before subsystem setup. It uses that
context's state and discovery sink, with no separate context or discovery lifetime. Markers receive it by
service reference; cached probes resolve ``COLLECTOR_REF`` through their current ``context.invite``.
``add_constructor(ctr, fn)`` adds a typed invocation discovery; ``declare(ctr, fn)`` records a stable
import-time declaration. Both use ``real_fn(fn).__module__`` to verify the exact active module and its
provider Path. A cached probe from an inactive module, including the test module itself, adds neither.
Generic entries stay opaque; only ``ConstructorDiscovery`` and ``ConstructorDeclaration`` entries belong
to this channel.

Publication is a success barrier, not part of scope exit. An import job finishes module animation and test
function discovery; a test job finishes the entire sync/async/generator execution. While still inside
``job_active``, it captures and serializes a candidate snapshot. Only after scope cleanup and requirement
collection both succeed does it construct a successful result. Any execution, discovery, serialization,
requirement or cleanup failure discards the candidate. Constructor collection/serialization failures,
including declaration failures wrapped by the Python importer, use the internal-error result channel.
Execution failures retain the failed/incomplete channels. Transmission is outside the scope in every case.

Cached declarations
~~~~~~~~~~~~~~~~~~~

Cached animation does not repeat decorators. ``declare`` therefore serializes immediately during module
import and stores an immutable ``ModuleDeclarations`` record on that exact Python module: the full
recorded module ref, provider Path piece and declaration refs. The module must still be initializing.
The record contains no job-bound objects, and lives only as long as that cached module. If module animation
fails, the Python importer drops the module and its metadata. A completely imported module may remain
cached even if its containing test later fails; its import-time declarations are still valid for replay.

Snapshot collection reads declaration metadata only for the job's exact active recorded modules and checks
both the full module ref and provider Path. A changed source or recorder configuration produces a different
identity, so cannot reuse old declarations. Declarations go through the same sink when first made and are
deduplicated with replayed refs. Invocation discoveries are never written to module metadata: a failed test
followed by a successful one recovers declarations without recovering failed-test observations. Test modules'
own declarations are validated but not attached on the master, and their cached probes remain excluded
when tests run. They produce no final resources.

Master acceptance
~~~~~~~~~~~~~~~~~

The decoding service ``rc_constructor_creg`` maps payload types to reconstruction actors. Accepted data
lives in ``TargetSet.constructors``, a fresh ``ConstructorRegistry`` per compilation. Before finalizing a
successful target or attaching its outputs, the handler prepares the whole constructor batch: it decodes
every envelope and payload, checks ownership, key and exact piece round trip, and checks all conflicts.
First import results keep this validated candidate pending on the master until project classification.
Their attempt is complete, but module outputs are not attached yet. The pending result retains requirements,
test function descriptors and prepared constructor data, never a worker context or decoding service.
After classification, results are applied to their proper module targets; test-module constructors are excluded.
An error applying a pending result fails its original import target and discards its candidate, even when a
different module's last first result opened the barrier (``test/test_constructor_jobs.py``).
Import results may name their own provider and, for test-module retries, its recorded local subjects.
Test results may name only those local subjects. A foreign test cannot publish constructors for the
provider, even from a successful retry or a test that also records a local subject (``constructor_projects``).
The test module's own entries are validated and excluded; its import-time observations of local subjects
are accepted. This preserves calls made only at module level even if a test reuses the cached test
module without executing that code again. Decode actors and payload properties must be side-effect free.

Identity is ``(Path, key)``. Rediscovering the same serialized envelope is idempotent; another payload for
that identity is an explicit conflicting-constructor error. Conflicts with prior jobs and conflicts within
one result follow the same rule. Each ``ConstructorEntry`` keeps the envelope ref, validated payload,
reconstructed constructor and originating target name. Equivalent rediscovery preserves the first entry,
including its origin; conflict diagnostics name both the original and rejecting targets. Entries are indexed
by provider Path and then key, so retrieving a provider's constructors does not scan other providers.

Preparation does not mutate accepted data. A malformed or contradictory later entry rejects the entire batch,
leaves prior accepted data intact and fails the responsible import or test target, rather than aborting
compilation. Decoder errors include the provider, key and originating target. Result-processing errors preserve
the exception type and notes, so an exception with no message still appears in compilation diagnostics.
Once accepted, compiled providers expose reconstructed objects through ``CompiledModuleTarget.constructors``;
``CompileResult.constructors`` exposes the validated payload snapshots by provider Path, without calling
constructor hooks again. Later changes to reconstructed objects do not alter these snapshots.

``test/test_constructors.dyn.py`` supplies a minimal test-only constructor and marker, with an import-time
declaration and call-time observation. ``test/test_constructor_jobs.py`` uses the real job entry points and
piece round trips to check attribution, opaque entries, cache reuse, changed identities and subsystem release.
``test/test_constructor_failures.py`` checks publication boundaries; ``test/test_constructor_results.py``
checks registry validation, accepted snapshot stability and atomic rejection by the configured master handlers,
including empty decoder exceptions, round-trip mismatches and conflicting successful jobs after rediscovery.
Their complete source programs are in ``test/resources/constructor_jobs``. ``constructors``,
``constructor_conflict`` and ``constructor_import_cache`` check observable accepted pieces/diagnostics
with one and four workers, both on a clean build and with the first build's output present.

Output consumes ``CompiledModuleTarget.constructors`` only after import and local test dependencies
resolve (see `Resource output`_). Production payloads and decoding registrations belong with their
concrete providers.

Targets
+++++++

Each target's class owns its name; only its own ``ensure`` method or constructor formats a name. That owner may
construct the name to find or reuse its target. Other code may index or forward the supplied name, including
for job/result routing, but must not reconstruct another target's name from a copied format. Changing the
owner's format must not require changes elsewhere in production code. Names also serve logs, UI and future
command-line target selection.

* ``import/<project>/<path>/<idx>``: import attempt. Next one is added while the import is incomplete.
* ``import/<project>/<path>``: import alias, follows the last attempt. Resolved when module is imported completely,
  to the module as recorded by that attempt.
* ``imports/<project>``: first import attempts determining the roles of the project's modules.
* ``module/compiled/<project>/<path>``: complete module, with all its imports resolved; its result is the resource.
  Created and added to its project only after the project imports barrier classifies it as compiled.
* ``module/manual/<project>/<path>``: manual module having a module resource; its result is that resource.
* ``type/<project>/<type module path>/<type>``: loaded type, resolved from the start; its result is the type.
* ``boot_service/<name>``: boot service, resolved from the start; its result is the loaded service resource.
* ``module/test/<project>/<path>``: test module imports. Added after classification of the first attempts;
  holds the test configuration and readiness dependencies for its test jobs.
* ``test/<project>/<path>/<function>/0``: the single test run.
* ``test/<project>/<path>/<function>``: test alias. Resolved when the test is passed.
* ``project/<project>``: all targets owned by that project, including manual modules, types, and
  tests that produce no resources. Every workspace project gets a target, even an empty one.
  Used builtin types and boot services belong to the implicit ``project/builtin``.
* ``all``: the workspace build. Its direct dependencies are the project targets; through them it
  reaches every target, including import attempts superseded by a retry.

Each new target joins its owning project when registered. These membership edges propagate status
upward; a module does not wait for its entire project to finish. For example, a failed consumer
test fails the consumer's project and ``all``, but the library's project can still resolve and emit
its resources. RC writes the resource tree of each resolved project. An aggregate failed by dependency
has no error of its own. RC continues scheduling its other dependencies so independent projects can finish.

States are got from deps, by target set (``target/set.dyn.py``). A dependency cycle fails all its members.
RC logs the cycle once and includes the same message, with its hint if any, in each member's
``CompileResult.errors`` entry. A target's own error comes first, followed by its cycles in
``CompileResult.cycles`` order, separated by newlines. A target that only depends on a failure gets no entry.
Target failed by itself keeps its error; wrong import requirements fail the import attempt finding them.

First imports decide
++++++++++++++++++++

The first import attempts in a single project collectively decide:

* which of its modules are tests, fixtures or compiled modules;
* which subjects each of its test modules declares, including modules in imported projects.

Project imports target waits for first attempts only, so when it is complete, roles and tested sets are known.
No individual first result can establish that its module is compiled: incoming fixture imports may still
arrive from the same project. Compiled modules also wait for local test modules testing them and
their test aliases.

Classification requires every first attempt of the project to resolve, whether its job succeeded or was
incomplete. A failed first attempt may hide incoming fixture imports or test registrations, so none of the
project's modules can be classified from the remaining results. The failed barrier leaves them neutral:
pending results create no module targets, tests or retries, and publish no constructors. This holds regardless
of result order, including when other first jobs are still running (``test/test_module_targets.py``).
All classified module targets are created before their pending results add import dependencies, test
registrations, test functions or retries. Errors applying results after this successful classification still
fail their original import targets; they are not failures to collect the first-attempt requirements.
Classification runs on result receipt, not as a side effect of reading target state.

Forward code dependencies hold the neutral module record. While unclassified, their target is its project
imports barrier; afterwards it is the classified module target. Dependency equality/hash stay tied to the
module identity rather than the changing target, including when requirements are resolved again by a retry.
A local tested-code dependency uses the recorded import alias. The alias also waits for classification:
its own first attempt completing does not make the provider ready while its project still has first jobs running.
There is no reverse dependency on importing projects. A consumer's unfinished or failed first import
cannot hold up the library's classification or resource output (``classification_failed_importer``).
``test/test_module_targets.py`` controls result order to check both sides of this boundary.

The first attempt declares subjects by module identity, including manual and foreign modules. A later
attempt discovering a new ``tested.code`` subject fails: import subjects before anything making the
import incomplete (``tested_imported_late``, ``tested_used_by_test_run``).

Tested modules
++++++++++++++

The boundary is per subject, even when one test declares subjects in several projects:

* A dynamic subject in the test's own project is recorded. Its local tests determine what goes into
  its generated resources.
* A subject from another project is tested as a consumer sees it: the completed module, after its own
  project's contributing tests. The foreign test runs and can fail the build, but can neither add
  resources to the subject nor prevent its resources from being written. In ``classification_projects``
  the library's test contributes ``mosaic``; the consumer test that expects ``web`` fails, and the
  library still emits its module with only ``mosaic``.
* A manual subject always uses its loaded module resource as written, regardless of project.

Tested module gets its own imports, found by its import job, resolved before tests run or a test-module
import retry loads it:

* untested module: complete one, compiled before tests (``test_collection/module_4.dyn.py``);
* other local module tested by the same test module, imported directly: the same recorded one the test gets.

Direct imports between recorded subjects must also be acyclic: a resource ref cannot refer back to
the piece being built. The compiled modules report the dependency cycle; their tests fail by dependency
before RC tries to construct a job with those pieces (``tested_import_cycle``).

If one recorded subject imports another through an untested module, the untested module needs the
completed subject, which waits for its tests. It is a dependency cycle (``tested_imported_indirectly``);
test module target in it gives a hint naming the three modules.

Test runs
+++++++++

Test job (``job/test.dyn.py``) imports the test module and calls the function: async ones by ``asyncio.run``,
generators are run to their end. Tests with parameters fail: fixtures are not supported yet.
Recorders are cached by worker, so used imports are cleared for each test job: they are reported
as of that test only (``tested_import_used_by_test_run``, run by one worker, and by a worker per test).

Test run can not change which modules are tested, or what they import. This is checked even when the
test returns normally: reading an unresolved import does not necessarily force its value. These fail, saying why:

* test uses a subject not declared at module level: the diagnostic names the subject module, not the
  attribute accessed, and shows the ``tested.code`` import to add (``tested_used_by_test_run``);
* tested module uses an import when the test runs, but not when it is imported (``tested_import_used_by_test_run``).

Types and boot services are the exception: a tested module takes ones its passed local test runs use, and gives them
in its resources. Being resolved from the start, they do not change what it waits for (``type_import``,
``boot_service_import``).
``from . import htypes`` belongs in the module header. During test execution,
``htypes.<module>.<type>`` may be looked up for the first time, but importing the
namespace again is an error even if Python has cached it.
Test-module import retries report tested requirements separately too. They enforce the same restriction on
new code imports and add preloaded requirements from successful attempts, so import-time uses are retained
even if the cached module is not executed again by a test (``probes``, ``constructor_import_cache``).

Code module dependencies must be discovered by import jobs. A test that first imports an ordinary
code module while it runs fails with a diagnostic to move the import to the importing module's header;
it never gets a retry with an expanded configuration (``tested_import_used_by_test_run``).
If a test accesses a declared subject through ordinary ``code``, it fails with a mixed-import
diagnostic. A successful run that merely reads the second import fails the same check
(``mixed_module_imports``).

Resource output
+++++++++++++++

``CompiledModuleTarget.result`` remains the Python module used for imports. After jobs finish,
``build_resource_tree`` in ``resource_output.dyn.py`` collects explicit roots by ``(project, path)``
before naming any file. For each resolved project it calls ``CompiledModuleTarget.build_resource_roots``.
The module supplies itself and passes that final piece to its accepted constructors in key order.
Every returned root is emitted, even if unreferenced. The hooks run on the master and do not
change the accepted payloads or the module's imports.

If a hook raises, RC fails the project and discards all its constructor contributions. Even in
a failed project, completed modules retain their locations: an importer must not copy a module
into its own file, where the source would be missing. ``test_constructor_failure_discards_partial_roots``
in ``test/test_rc.py`` checks that a partially yielded type cannot claim a placement in the failed
project when another project needs the same type.

Naming and dumping finish before RC reports final target states. A name clash fails the owning
project and ``all``, giving the full name and both pieces. RC withholds the entire project's files,
then removes outputs referring to unavailable generated files until all remaining references are
satisfied. Each round reports the missing providers together, independent of project order.

Code imports keep their resolved provider Path per Python binding until the file is dumped.
Two imports of identical modules can therefore name different providers in the same file
(`equal_roots <test/resources/equal_roots/>`_). A manual import uses the provider's loaded module
name; a generated import gets its name at the provider's location. The dumper uses the referrer's
project aliases.
Only references actually written to generated files propagate output failures. In
`classification_projects <test/resources/classification_projects/>`_, ``downstream`` imports
``sample``'s helper and cannot publish after ``sample`` fails a test. ``independent`` sees the
same two projects but imports the identical helper from ``tools``, so it still publishes.

``ResourceNamer`` in ``base/resource/name.dyn.py`` indexes explicit placements before following
references. ``name_location`` returns just the local definitions; the dumper looks up references
and their types on demand. Equal pieces can be explicit roots in several files, but are defined
only once per file. A local root wins even over a loaded name. References without a specific
provider search the current project, builtins and directly imported projects in sorted order.
Within a project a loaded name wins, then an explicit root, with ties broken by path and name.

An otherwise unnamed child is defined in each file needing it. Sharing one arbitrary placement
would make visibility depend on traversal order and could introduce new project dependencies.
Derive names through ``resource_name_creg`` in the defining file's context, including for nested
attributes. Follow every reference, even if the naming actor doesn't use it
(``base/test/test_resource_name.py``).

``NamedRoot(name, piece)`` supplies the local name directly. The namer still places the piece,
visits its children and checks collisions. Two names for the same piece in one file are an
error; other files can name it independently. This lets a constructor name an instance of a
newly generated type without installing a type-specific actor in a shared naming registry.

RC's generated ``record_mt`` roots currently represent service types, named ``<name>.service.t``
by ``service_constructor.dyn.py``. Today the loader supplies ``module_name`` from the
file stem, so constructors use the provider's module name. `Generated identities`_
will replace that convention with the UUID from the sidecar. Base and field type references
round-trip through the normal resolver (``boot/resource/test/test_record_mt_resource_type.py``).
The loader registers definitions before resolving their types, so alphabetical output can put
a service before its own type (``boot/resource/test/test_resource_module_loader.py``).
The test-only ``mark.test.root`` probe exercises import and test contributions and shared
children in `multiple_roots <test/resources/multiple_roots/>`_.
`root_collision <test/resources/root_collision/>`_ checks that different records deriving the same
name block the provider, its consumer and a downstream importer, while an independent project publishes.

Tests compare exact output bytes and compile again with the files present. Separately, they
load the output with the normal runtime resource loader, which resolves every definition.
``multiple_roots`` also compares a clean build with a rebuild over deliberately malformed YAML.
In `output_recovery <test/resources/output_recovery/>`_ a failed consumer retains a reference
to a root its provider no longer emits. The runtime loader rejects that combination, but RC
can rebuild the repaired consumer and the resulting files load together.

Object services
+++++++++++++++

The worker's production marker registry binds ``service`` to ``service_marker`` in
``service_constructor.dyn.py``. Both ``@mark.service`` and ``@mark.service()`` declare a
synchronous zero-argument free function at import time and return it unchanged. Calling it from
Python is an ordinary function call. Options, methods, parameters (even optional ones), coroutines
and generators are unsupported (``unsupported_services``). As at ``commands-1``, a declaration
with no parameters needs no test to establish its binding. It needs no configuration controller.

The collector serializes the provider Path and function name. ``ServiceConstructor.from_piece``
restores the key ``service:<name>``. Given the completed module, the constructor emits:

* the function attribute, named by the ordinary attribute naming actor;
* the empty record ``<name>.service.t`` and its instance ``<name>.service``;
* ``<name>.service-actor``, a ``system.service_actor`` with that attribute and the loaded
  ``system/adapter:service_object.adapter``. The actor and instance are named roots.

The workspace project must make the base system and adapter resources visible. Declaration
does not run the body or infer imports from source. In ``object_services``, ``objects`` binds
``htypes.settings.defaults`` at module scope and emits two services without tests. The same
lookup inside ``observed`` is recorded when its local test calls the function. ``unseen`` has
only the namespace import and no test: its YAML lacks the type, and calling it would require
that missing import. Move such lookups to module scope or exercise them in a local test.

``test/service_runtime.py`` starts from a fresh interpreter, loads the ordinary base and workspace
resources and builds an in-memory ``system_config`` from the reloaded service types and actors.
``setup_system`` invokes the selected implementation lazily and caches the result once per subsystem.
The tests check implementation selection, repeated lookup and a child subsystem with a fresh cache,
after exact YAML comparison and a second compilation with one and four workers. Generating the
registration layer itself is S5b.

Planned service configuration, fixtures and actors
++++++++++++++++++++++++++++++++++++++++++++++++++

The following contracts apply to the remaining migration stages. The behavioral reference for services,
fixtures and actors is ``132c95d88``; they will use this compiler's targets, job subsystem and runtime resource
formats. Project ownership applies to these stages too: consumers can use a published provider, but
discoveries in their tests cannot change what it publishes.

A compiler-owned configuration may have no source file; this does not make arbitrary orphaned generated
files valid.

Service provider targets (planned)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

After persistent type identity, discover application services while constructing the
target graph. A post-build scan cannot give a job a dependency. S5a needs only a
resolved manual target and a compiled target depending on the completed module.
S5b consumes these targets for registrations. Job requirements, partial readiness
and retry decisions belong to S6b.

Keep the following questions separate:

* **Where is the service declared?** For a manual registration use the qualified
  type definition selected by the registration; for a compiled one use the accepted
  constructor's Path and key. Neither a content ref nor a display name identifies
  the declaration. Preserve the layer choosing the implementation as well.
* **Which implementation is visible here?** Visit direct imports once each in
  first alias order, then the local project. In each project apply its generated
  registrations first, then its manual root ``config:config`` if present. This
  lets an explicit override win locally without overriding a later project.
  To override a generated service from manual YAML, use an identical copy of
  its type with the same UUID; the generated dyn file is not a workspace input.
  Loading a worker or subprocess config does not activate it. A local replacement
  needs its own registration target in the replacing project; the imported target
  must still serve other consumers.
* **What can a caller request by name?** Map each visible service type name to
  candidate targets after overrides. Two unrelated ``widget`` declarations are
  ambiguous by name but usable together by type. Aliases for the same provider
  do not add candidates. No match is different from a known failed target.
* **What will the runtime merge?** Compare the validated animated types. UUID
  conflicts have already failed before provider selection. Retain the selected
  qualified names for diagnostics even when the runtime keys compare equal.

**Registration precedence follows the validated service type.** Within one
configuration layer, reject a second registration for the same type, even through
another alias or an identical copy. Report both registrations. Across layers,
the last registration for that type wins, as in ``TypedDictConfigCtl``. Apply
layer order before grouping by visible name; discovery order has no effect.

For example, ``base`` registers filesystem storage and ``custom`` registers
database storage. If ``custom`` references the original type or defines an
identical copy with the same UUID, applying ``base`` then ``custom`` selects
the database for both. Reversing the layers selects the filesystem for both.
If ``custom`` uses a fresh UUID, both implementations remain available by type
in either order and the bare name ``storage`` is ambiguous. A conflicting
declaration under the original UUID is always an error, never an override.

Services and configuration
~~~~~~~~~~~~~~~~~~~~~~~~~~

* Emit project registrations for `Object services`_. Provider lookup, job configuration
  and runtime setup use the same order from `Service provider targets (planned)`_.
* Service parameter binding, object versus factory inference, name lookup and retry policy belong to
  concrete services, not generic probes. Keep application configuration dependencies separate from
  Python imports: ``services.*`` continues to mean boot services. Attribute discoveries to the provider
  across retries. Distinguish known-but-not-ready providers from missing ones. A lookup stays
  pending while an unfinished import or retry could supply a missing provider or make the
  match ambiguous. Services needing no tests can still complete. Equivalent call bindings,
  including different call syntax, agree;
  contradictory final bindings fail. Check default and keyword behavior against the reference.
* Dependent jobs can use a completed provider before the project writes any files. The master
  builds its resources and registrations in memory from the final module and accepted constructors.
  Job configuration and generated output use the same construction logic. Only complete contributions
  may reach dependent jobs. A local test can still use a probe for its own tested module without
  waiting for that module to complete.
* Deliver job-specific configuration through the existing isolated subsystem before resolving
  dependencies. Use job-local probe state for cached instances and partials. Tests can request
  services by parameter name before fixture support is available.
* Compose configuration by controller and actual key. Document how the reference default dictionary
  controller and explicit controllers map to record, typed-dict and data-dict configurations. Config-only
  declarations can be collected at import; bind configuration before service arguments. A missing
  ordinary data key is not a typed actor requirement. The exact default-controller mapping is still open.
* A synchronous generator object service supplies its cached instance at the first yield. Its owner
  finalizes it exactly once, in reverse construction order, on success, failure or incomplete execution.
  Run finalizers while required job services still exist and before publishing success. Diagnose zero
  or multiple yields and teardown failures without losing a primary execution error. Generator
  factories remain caller-owned. Async factories can return awaitables; async object-service and
  generator lifecycles need an explicit compatibility decision.

Test fixtures
~~~~~~~~~~~~~

Tests can request fixtures defined in the test module or imported through ``fixtures``
(see `Modules`_). ``@mark.fixture.obj`` supplies the object itself, even when it is
callable. ``@mark.fixture`` uses object or factory inference. Fixtures can depend on
other fixtures and services in the same job subsystem.

Successful imports send serialized fixture declarations to the master for inclusion
in test jobs. A test may run on another worker or reuse a cached module without
rerunning decorators. Resolve each declared function in the test worker. Keep the
declarations separate from published constructors: neither test nor fixture modules
contribute resources of their own. Each test attempt gets fresh fixture state.
Share each fixture object within that attempt and finalize generator fixtures
alongside services in reverse construction order, including on failure or retry.

Configuration fixtures supply test-specific service configuration in the job subsystem.
Their interface and merge rules are open. The ``commands-1`` distinction between
``@mark.config_fixture`` and ``@mark.config_template_fixture`` is not a compatibility
requirement.

Actors and runtime checks
~~~~~~~~~~~~~~~~~~~~~~~~~

Dispatch ``mark.actor.<registry>`` by the full marker path. An untyped actor registers a type only
after a call discovers it. A typed declaration makes the provider known earlier, but still needs a
final binding. Resolve requirements by registry identity and type against the actual registry instance;
report a missing typed entry in that context. Emit a runtime ``system.actor`` with service references
and registrations in the registry's configuration. Multiple discovered types must coexist.

Method actors must preserve descriptor order, bound receivers and the actual subclass's attribute path
for inherited methods. Check declared types against the reference actor behavior. Initialization
hooks (``@mark.init_hook``), ``ctx_actor``, UI markers and the legacy ``System``/``SystemJob``
are outside this migration.

Verify generated services and actors by loading and invoking them in a fresh runtime without
probes, as well as by comparing second-pass output and running stateful cases with one and
several workers.
