# Hyperapp instructions

## Simplicity

- Prefer the simplest implementation correct under reasonable assumptions.
- When adding or implementing requirements or reviewing code, check
  whether relaxing a requirement would significantly simplify the code.
  If so, propose the specific change to the user and explain what would
  become simpler and what behavior would be lost. Never relax a
  requirement without the user's explicit confirmation.
- Trust internal callers. Document non-obvious API contracts in comments
  above the narrowest applicable class, property, or method rather than
  enforcing them defensively. Validate at meaningful boundaries.
- Design for actual usage. Inspect callers before adding flexibility,
  configuration flags, or abstractions.
- Preserve cheap operations. Before broadening a contract at a runtime
  cost, identify a caller or explicit design requirement that needs it.
  Otherwise, keep the narrower contract and document its assumptions.
- Test required behavior. Avoid turning hypothetical use cases into
  requirements just because the implementation supports them.
- Require evidence of meaningful benefit before complicating code
  for performance or memory optimization.
- If a potentially important feature or safeguard has a sound rationale
  but materially complicates the design, explain the trade-off, recommend
  an option, and ask the user before adding or omitting it.
- Before finishing, review the changes for unnecessary complexity.

## Planning

- Be precise about required behavior, but leave implementation
  freedom wherever the design permits it.
- Specify objectives, constraints, dependencies and acceptance
  criteria. Defer implementation details until the relevant stage
  approaches.
- Distinguish requirements from illustrative examples. Preserve
  non-obvious regression cases and the rationale behind constraints.

## Documentation

- Before architectural changes, read `requirements.rst` and `design.rst`.
  For RC work, also read `hyperapp/rc/migration.rst`.
- Record only explicit user requirements and decisions the user has
  accepted in `requirements.rst`. Existing code or documentation alone
  does not make an implementation choice a requirement.
- Give each independent requirement its own bullet. Keep its exceptions
  and consequences together. When editing, check nearby bullets for
  unrelated topics.
- Keep architectural contracts, invariants and non-obvious rationale
  in `design.rst`.
- Use `hyperapp/rc/migration.rst` for RC stages, progress, remaining
  work, dependencies and acceptance criteria.
- Document implementation assumptions in comments next to the code
  that relies on them.
- Capture regression scenarios in tests.

## Commits

- Split completed work into dependency-ordered local commits, one
  coherent change per commit. Keep its code, resources and tests together.
- Verify each commit before review.
