# Ballerina Integration Harness Architecture

## Summary

The harness turns an integration idea into executable Ballerina evidence. The
repo is small on purpose: one package shape, a blank starting template, a few
design rules, and validation sensors that catch drift.

```text
intent -> concept model -> typed package -> tests -> executable evidence
```

## Core decision

The source of truth is the integration package, not deployment YAML or prose.
Documentation explains why the package is shaped this way; tests and harness
checks prove the shape still holds.

The architecture follows the agentic harness model: docs and rules provide
feed-forward context, Ballerina code carries the conceptual model, and tests plus
`tools/check.py` act as feedback sensors. When a rule prevents repeated drift, it
belongs in the repo instead of remaining in chat history.

## Package architecture

```text
service.bal  -> receives typed public requests and maps failures to HTTP records
flow.bal     -> orders mapping, policy, state, adapters, and outcome construction
mapping.bal  -> translates edge records to canonical and target records
policy.bal   -> makes validation, routing, idempotency, retry, and replay decisions
*_adapter.bal -> owns connector or raw HTTP behavior
state.bal    -> owns durable outcome, replay, reconciliation, or idempotency state
types.bal    -> names source edge, canonical, target edge, outcome, and failure records
tests/       -> proves public contract and risk-focused behavior
```

A package earns each file. If there is no durable state, do not add `state.bal`.
If there is no connector or generated client, do not add an adapter file.

## Feedback sensors

The repo gate combines Ballerina's compiler and test runner with harness checks:

- public services have public contract tests
- adapter files have adapter tests
- state files have state tests
- cache behavior has cache tests
- core flow, mapping, and policy files do not pass raw `json`, `map<json>`, or `anydata`
- production integration files do not use `checkpanic`
- `bal scan` findings block unless a rule is explicitly demoted in `tools/check.py`
- package README scenario proof tables reference real test functions

The blank template is allowed to pass with no packages. Once packages exist
under `integrations/` or `examples/`, package checks and scan checks are
non-vacuous.

## Deployment boundary

Deployment is deliberately outside this repo. The package should be runnable and
provable with `bal build`, `bal test`, and `./tools/check.sh` before any
platform-specific deployment material is added elsewhere.
