# Ballerina Code-Writing Tips

Use this as a deeper checklist after `SKILL.md` routes you to the right surface.
Verify against current Ballerina docs and local compiling packages before
writing or changing code.

## Data

- Prefer records for shaped payloads, unions for meaningful alternatives,
  optional fields for absence, tables for keyed tabular data, and query
  expressions for readable structured transforms.
- Use closed records for owned contracts when extra fields are not part of the
  contract.
- Use open records or narrow structural types only when flexible incoming shape
  is deliberate.
- Prefer `readonly & record {| ... |}` for edge records that should not mutate
  after boundary binding.
- Prefer typed binding such as `cloneWithType` or current `lang.value`
  conversion helpers over manual field walks.

## Services And Clients

- Let HTTP resources return typed records, arrays, or typed HTTP error/status
  responses where possible.
- Search Ballerina Central for connectors, confirm the org prefix, then copy
  imports, configuration records, and client/producer/consumer/listener
  construction from the module quickstart.
- Keep `ballerinax/*` clients in adapter/connection code, not in flow or policy.
- Use `configurable` values for ports, URLs, secrets, and tenant-specific values.
- Put shared module-level `final` clients or listeners in `connections.bal` once
  a package has earned that boundary.

## Errors And Control Flow

- Start from typed errors, `check`, and `do` blocks with `on fail` clauses in
  official docs or nearby package code.
- Avoid `checkpanic` in production integration code.
- Make union returns explicit when inference is fragile: assign a typed local
  before returning, return `()` for nil branches, and return typed errors or
  failure records for failure branches.
- Treat compiler hints about isolation, transactions, workers, and mutable state
  as design feedback.

## Tests

- Use `http:Client` against the running service for public contract tests.
- Use `dependsOn` only when lifecycle ordering is the behavior under test.
- Use `tests/Config.toml` for test overrides of `configurable` values.
- Wrap final client construction in a small initialization function when tests
  need to `@test:Mock` that construction.
