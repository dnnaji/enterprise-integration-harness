# Validation

Use vertical TDD:

```text
scenario -> one public failing test -> smallest Ballerina code -> green -> next scenario
```

For enterprise integrations, write scenarios in business language but keep
Ballerina tests as the executable source of truth. A README scenario proof can
use Given/When/Then wording when it clarifies the flow, but `.feature`/Gherkin
files are optional contracts for human reviewers, not the default harness layer.

The repo gate on macOS/Linux is:

```sh
./tools/check.sh
```

The same authoritative Python gate can be run directly, which is the native
Windows path:

```powershell
py -3 tools/check.py
```

PowerShell is not required by the harness logic; it is only one way to launch
Python on Windows. The gate requires Python, Git, Ballerina, and any required
`bal scan` tooling on `PATH`. Unix shell wrapper syntax is checked when `bash`
is available; on native Windows without Bash, that wrapper-only check is skipped
with an explicit message.

`tools/check.py` enforces the mechanical rules where practical, including public
contract tests for services, adapter tests for HTTP clients and connectors,
cache tests, state tests, core raw-JSON boundary checks, committed TOML secret
hygiene, README `Concept Model`/`Validate`/`Scenario Proof`/`Risk Review`
checks, Risk Review required-label checks, Scenario Proof test-name checks,
production `checkpanic` rejection, configurable listener port checks, adapter
header and depth checks, connector leakage checks, public contract seam checks,
state lifecycle checks, GET side-effect checks, strict `bal scan` static
analysis, harness-native lint checks, shell wrapper syntax when Bash is
available, and tracked-file mutation detection.

The blank template is allowed to pass with no packages. Once at least one
runnable Ballerina package exists under `integrations/` or `examples/`, the gate
is non-vacuous for package format/build/test, strict `bal scan`, and package
guardrails. Optional packages under `examples/` pass the same package build/test
and guardrail checks as real integrations.

Run the harness sensor self-tests directly when changing the checkers:

```sh
python3 tools/test-harness.py
python3 tools/test-harness-lint.py
```

On Windows, substitute `py -3` for `python3`.

Run harness-native lint directly when changing one package. Direct runs print
findings without failing; `./tools/check.sh` runs the same lint with `--gate`
and fails on hard-error findings:

```sh
python3 tools/harness_lint.py integrations/<integration-slug>
```

On Windows:

```powershell
py -3 tools/harness_lint.py integrations/<integration-slug>
```

Run static analysis separately when useful:

```sh
python3 tools/scan.py
```

On Windows, use `py -3 tools/scan.py`. The `./tools/scan.sh` wrapper remains for
macOS/Linux users and delegates to the Python scan entrypoint.

`bal scan` is a strict blocking sensor in the repo gate: all scan rules block
by default. Rule demotion is allowed only by adding the rule id to
`DEMOTED_SCAN_RULES` in `tools/check.py` with a comment explaining the noisy
rule and the follow-up criteria.

## Test Matrix

- `service.bal` requires `tests/public_contract_test.bal`.
- Public contract tests must use the service-owned HTTP mapping seam and must not define test-local `to*Http*` helpers.
- HTTP client, connector, adapter, or intake behavior in `adapters.bal`, `*_adapter.bal`, `*_adapters.bal`, or `*_intake.bal` requires `tests/adapter_test.bal`.
- Adapter tests must cover happy path, malformed payload, empty result, and timeout scenarios.
- Adapter tests for provider-facing HTTP dependencies must also cover rate limit, 5xx, or equivalent transient status behavior.
- Cache behavior requires `tests/cache_test.bal`.
- Durable state behavior requires `tests/state_test.bal`.
- Core flow, policy, and mapping files cannot pass raw `json`, `map<json>`, or `anydata`.
- Core flow, policy, and mapping files cannot import connector/client modules such as `ballerina/http`, `ballerina/sql`, or `ballerinax/*`; those belong behind adapter, intake, connection, or state boundaries.
- Secret-looking Ballerina `configurable` values such as passwords, tokens,
  credentials, or API keys cannot have live-looking literal defaults. Use `?`
  or a documented placeholder value.
- Path-based `[[platform.java*.dependency]]` entries must use package-relative,
  non-escaping paths and a non-empty `modules` scope so Java dependencies stay
  reproducible and attached to the package surface that needs them.
- Harness lint suppressions must use
  `// harness-lint-disable-next-line HARNESS-LINT-...: reason` in Ballerina
  files or `# harness-lint-disable-next-line HARNESS-LINT-...: reason` in TOML;
  suppressions without a specific rule and reason fail the gate.
- Service listeners must be constructed from configurable `int` port values, not literal numeric ports.
- Adapter/intake files must declare target, idempotency/dedupe key, failure classification, cleanup behavior, timeout/retry stance, and safe evidence.
- State lifecycle code must not close shared database, broker, or connector clients from per-message functions.
- Schema DDL must live in explicit ensure, migrate, or schema setup functions, not hot-path state calls.
- GET resources must not publish, submit, acknowledge, persist, enqueue, produce, send, or mutate target systems.
- Public contract tests should assert typed HTTP status records when resources define them, not just a numeric status code.
- Public contract tests for side-effecting resources should prove the side-effecting method or trigger. GET contract tests should prove evaluation behavior and must not require target publication, acknowledgement, or submit work.
- Package READMEs must include `## Concept Model`, `## Validate`, and `## Scenario Proof`.
- Package README `## Scenario Proof` tables should identify the business scenarios required to call the integration shipped. For enterprise flows, prefer columns such as Scenario, Source event/object, Target effect, Evidence, and Test over implementation-only requirement wording.
- Scenario Proof rows must terminate in Ballerina test functions. Gherkin or prose examples can clarify intent, but they must not become a second source of truth.
- Package README `## Risk Review` sections must use these exact labels when the
  package includes adapters, state, workers, or other risk-bearing boundaries:
  `Side effects`, `Idempotency`, `Adapter cleanup`, and
  `Fixture/live truthfulness`. Agents populate the rows; reviewers use them as
  a compact risk surface.
- Packages with `service.bal` must also include the exact `Public contract
  drift` Risk Review label.
- If syntax, typing, concurrency, transactions, isolation, or error behavior is uncertain, check official Ballerina docs before claiming behavior.

## When A Failure Teaches The Harness

When a failure is likely to happen again, encode the lesson where the next agent
will hit it:

- For a package behavior failure, update the Scenario Proof row and add the
  focused Ballerina test that proves the behavior.
- For a payload, mapping, policy, adapter, state, fixture/live, or public
  contract failure, add a fixture or package test first.
- For a failure that should be blocked across packages, add a harness checker
  only after adding one bad fixture that fails and one good fixture that passes.
- For design judgment that cannot be checked cheaply, update the relevant rule
  or pattern doc.

Do not leave recurring failures only in chat, memory, or handoff notes. Keep the
lesson tied to the boundary, risk, and proof command that exposed it. Do not turn
one package's local concept into a universal model.

## Handoff Format

End implementation handoffs with:

```text
Scenario proof:
- Scenario -> test -> evidence

Validation:
- command passed

Deferred:
- none, or named risk
```

If validation cannot run, report the exact command, exact blocker, and residual risk.
