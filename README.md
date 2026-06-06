# Ballerina Integration Harness

Executable harness for designing enterprise integrations in Ballerina. The
center of each integration package is runnable Ballerina code: typed services,
integration flows, mapping, policy, adapter boundaries, state, and tests.

The harness loop is:

```text
integration intent -> business concept model -> typed Ballerina integration -> risk-focused tests -> executable evidence
```

This repo deliberately leaves platform deployment manifests out of scope.
Deployment targets can be added by consumers after the integration contract and
behavior are proven in Ballerina.

## Start here

- **Agents:** read [`AGENTS.md`](AGENTS.md) first — it is the source of truth for
  repo shape, conventions, and the build loop. The executable workflow skills
  live in `.agents/skills/`, with a public index in [`skills/README.md`](skills/README.md):
  `modeling-ballerina-concepts` -> `testing-ballerina-integrations` ->
  `verifying-ballerina-language`.
- **Architecture:** [`ARCHITECTURE.md`](ARCHITECTURE.md) explains why the package
  is shaped this way.

## Why this exists

The harness makes integration design concrete enough for agents and engineers to
change safely:

- external payloads bind to typed edge records early
- flow code uses named canonical records instead of raw `json`
- policy decisions are testable functions
- connector and raw HTTP behavior stay behind owned adapters
- public services return typed success or typed HTTP status records
- state, idempotency, side effects, and safe evidence are named in code

## Agentic harness engineering fit

This repo treats the repository as the agent's working environment, not just a
place to store code.

- **Feed-forward context:** [`AGENTS.md`](AGENTS.md), the `.agents/skills/` workflow,
  concept docs, integration rules, and package READMEs say what good work looks
  like before code changes.
- **Code as conceptual model:** Ballerina records, services, policies,
  adapters, and state files name the integration concepts directly.
- **Feedback sensors:** `tools/check.py` runs package format/build/test, strict
  `bal scan`, the architectural guardrails, harness-native lint, and a hermetic
  tracked-file mutation check; Ballerina tests and scenario proof tables show
  what the agent actually produced.
- **Durable learning:** Rules that prevent repeated mistakes live in docs and
  checks instead of chat history.
- **Small repair loop:** A package can be changed, built, tested, and checked
  without a deployment platform.

## Repository shape

Key paths (curated, not exhaustive — only skill/fixture directories are shown,
and `<slug>` is a placeholder; the `integrations/` and `examples/` package files
appear once a package is added):

```text
AGENTS.md            # agent source of truth: shape, conventions, loop
ARCHITECTURE.md      # why the package is shaped this way
CLAUDE.md            # imports AGENTS.md for Claude Code

integrations/<slug>/   # package shape once added; currently only .gitkeep
  Ballerina.toml
  types.bal
  service.bal
  flow.bal
  mapping.bal
  policy.bal
  *_adapter.bal
  state.bal
  tests/
  README.md          # gated sections: Concept Model / Validate / Scenario Proof (+ Risk Review when risk-bearing)

examples/<slug>/        # currently only .gitkeep
  # optional executable examples once the template grows them

.agents/skills/                  # standard in-repo agent skill discovery path
  modeling-ballerina-concepts/   # name contexts, edges, canonical, policies
  testing-ballerina-integrations/ # one risk-focused test -> smallest typed slice
  verifying-ballerina-language/  # verify APIs against bal help / official docs

skills/
  README.md                      # public index pointing to .agents/skills/

docs/
  concept-model.md
  integration-rules.md
  validation.md
  anti-patterns.md
  patterns/
    adapter-boundary.md
    idempotent-state.md
    mapping-policy-flow.md
    service-boundary.md

tools/
  check.py                      # orchestrating gate
  check.sh                      # gate entry point
  check-harness.py              # README / scenario-proof / risk-review checks
  harness_lint.py               # secret-literal, platform-dep, suppression rules
  harness_text.py               # comment/string stripping shared by checks
  ballerina_lint_compat.py      # advisory ballerina-lint-style scanner (not gated)
  scan.py                       # bal scan-all entrypoint (cross-platform)
  scan.sh                       # Unix wrapper delegating to scan.py
  test-harness.py               # self-tests for check.py sensors
  test-harness-lint.py          # self-tests for harness_lint.py
  test-ballerina-lint-compat.py # self-tests for the compat scanner
  fixtures/                     # good/bad fixtures for the sensor self-tests
```

This is currently a blank strict template. An integration package earns each
file. A small package may not need durable state, generated clients, custom
observability, or a separate config file. Optional packages under `examples/`
must pass the same package and harness checks as real integrations once added.

The gate allows the blank template state. Once packages exist under
`integrations/` or `examples/`, the gate is non-vacuous and runs the full sensor
suite: harness self-tests, package format/build/test, strict `bal scan` static
analysis, the architectural guardrails, harness-native lint, package README /
scenario-proof / risk-review and committed-TOML secret-hygiene checks,
shell-wrapper syntax when Bash is available, and a hermetic tracked-file
mutation check. `./tools/check.sh` prints the authoritative sensor list as a
bill of health on macOS/Linux.

## Validate

Run the repo gate on macOS/Linux:

```sh
./tools/check.sh
```

Run the same Python gate directly on Windows:

```powershell
py -3 tools/check.py
```

PowerShell is not required by the harness logic; it is only one shell that can
launch Python. Native Windows validation requires Python, Git, Ballerina, and
any required `bal scan` tooling on `PATH`.

Run one package directly after creating an integration:

```sh
cd integrations/<integration-slug>
bal format -d
bal build
bal test
```

Use the same package commands under `examples/<example-slug>` for optional
example packages. Run `bal scan --target-dir <temp-dir>`, `python3 tools/scan.py`,
or `./tools/scan.sh` to scan every package on macOS/Linux. On Windows, use
`py -3 tools/scan.py`. All `bal scan` findings block unless their rule id is
added to `DEMOTED_SCAN_RULES` in `tools/check.py` (by convention, with a comment
giving the reason).

## Documentation map

- [`docs/concept-model.md`](docs/concept-model.md) — concept vocabulary and EIP placement
- [`docs/integration-rules.md`](docs/integration-rules.md) — package design rulebook
- [`docs/validation.md`](docs/validation.md) — validation matrix and handoff format
- [`docs/anti-patterns.md`](docs/anti-patterns.md) — patterns to reject
- [`docs/patterns/`](docs/patterns) — service, adapter, mapping/policy/flow, idempotent-state notes

## Design point

The repo keeps the integration package shape, design rules, and validation
sensors, while leaving platform deployment outside the repo so each Ballerina
model can be evaluated directly.

## License

Apache-2.0. See `LICENSE`.
