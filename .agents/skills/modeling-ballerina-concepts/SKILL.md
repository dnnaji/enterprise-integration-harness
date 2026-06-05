---
name: modeling-ballerina-concepts
description: Models Ballerina integration concepts before coding. Use for iFlow, SAP CPI, webMethods.io, or migration work to name bounded contexts, edge records, canonical concepts, adapters, policy, outcomes, and safe evidence.
---

# Modeling Ballerina Concepts

Use this lightweight skill before coding. The output should be a small concept
map that guides names, types, files, tests, and validation.

## Mental Model

Each external system speaks its own language. Ballerina code translates between those languages, enforces rules, records outcomes, and exposes evidence.

Ballerina is strongest when the integration model is expressed as data: records
for shaped payloads, unions for business alternatives, optional fields for
absence, tables for keyed tabular state, and query expressions for readable
transforms.

Map choices to discriminated unions of records, absence to optional fields,
keyed state to `table<T> key(...)` where the shape fits, and AI or other
inferred enrichment to a schema-checked typed response before policy or side
effects.

## iPaaS Term Map

| iPaaS term | Ballerina/code term |
| --- | --- |
| iFlow / flow service | Package, module, service, or function that exposes the integration concept |
| Sender adapter/channel | `service` attached to a `listener` |
| Receiver adapter/channel | `client` and `remote function`, wrapped by an anticorruption adapter |
| Message mapping | Typed mapping function between bounded-context records |
| Value mapping | Policy/configurable lookup |
| Content modifier/enricher | Named transform or enrichment function |
| Router | Typed `match`/`if` policy |
| Splitter/aggregator | Worker fan-out/join when real concurrency is needed |
| JMS retry/dead-letter | Classified retry plus durable outcome state |
| MPL/message monitor/message store | Durable outcome record plus safe evidence |
| Security material/externalized parameter | `configurable` value and secret |
| LLM enrichment | Typed enrichment with a schema-checked response record, never loose `string|json` passed forward |

## Workflow

1. In this blank template, start from `docs/patterns/`,
   `.agents/skills/verifying-ballerina-language/references/code-writing-tips.md`, and
   Ballerina By Example before inventing shape; once packages exist, inspect
   only packages that pass `./tools/check.sh`.
2. Name each external system or owned subsystem as its own bounded context.
3. Name source and target edge records in each system's language.
4. Name one canonical concept for this flow, narrower than an enterprise model.
5. Name adapter boundaries that wrap connectors, generated clients, protocols,
   and target mechanics.
6. Name policy and outcome decisions: validation, routing, idempotency, replay,
   value maps, retry, status, reconciliation, and safe evidence.
7. Decide where shape should be strict or flexible: closed records for owned
   contracts, open records or narrow structural types only when extra fields are
   intentional.

## Output

Before editing, write or hold this compact map:

- Contexts:
- Source edge:
- Canonical concept:
- Target edge:
- Adapter boundaries:
- Policies:
- Outcome/evidence:
- Strict vs flexible shapes:

Then make the code expose those names directly.

## Validation

- Check whether the proposed names appear naturally in records, functions, modules, tests, logs, or outcomes.
- If the code cannot expose the model cleanly, revisit the concept map before adding abstraction.
