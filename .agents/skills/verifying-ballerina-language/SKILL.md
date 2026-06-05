---
name: verifying-ballerina-language
description: Verifies Ballerina syntax, APIs, typing, data binding, records/json, isolation, workers, transactions, errors, services, clients, connectors, generated clients, persist, observability, tool behavior, and code examples before claims or code changes.
---

# Verifying Ballerina Language

Use this skill as a quick verification workflow for answering "how do I do this
in Ballerina?" and for writing Ballerina code that is likely to compile. Keep it
generic: identify the language or library surface, look up the closest primary
source, inspect local examples, then write the smallest code that matches both.

## Sources

- Start at the Learn index for the current docs map:
  https://ballerina.io/learn/
- Runnable syntax examples: https://ballerina.io/learn/by-example/
- Integration posture and examples: https://ballerina.io/use-cases/integration/
- REST service contracts and status records:
  https://ballerina.io/learn/write-a-restful-api-with-ballerina/
- API docs root: https://lib.ballerina.io/
- Semantics: https://ballerina.io/spec/lang/ when typing, isolation,
  transactions, workers, errors, or concurrency behavior matters.
- Standard library and connectors: https://central.ballerina.io/
- Constraint validation: `ballerina/constraint` in Ballerina API docs.
- Data formats and network protocols:
  https://ballerina.io/learn/supported-data-formats/ and
  https://ballerina.io/learn/supported-network-integration-protocols/
- Connector implementation: GitHub source for the relevant
  `ballerina-platform/module-ballerina-*` or `ballerina-platform/module-ballerinax-*`
  repository.
- Official sample code: `wso2/ballerina-integrator-samples`,
  `ballerina-guides/integration-samples`, and the module repository linked from
  `ballerina-platform/ballerina-library`.
- Local tool surface: `bal --help`, `bal <command> --help`, and tool-specific
  help such as `bal openapi --help`.
- Repo evidence: in this blank template, prefer `docs/patterns/`,
  `.agents/skills/verifying-ballerina-language/references/code-writing-tips.md`, Ballerina By
  Example, and the repo-local `./tools/check.sh` gate, which includes strict
  `bal scan`; once packages exist, inspect only packages that pass the gate.

## Workflow

1. Classify the question: syntax, typing, data binding, errors, HTTP services,
   clients, persistence, transactions, workers, observability, generated code,
   connectors, or tool usage.
2. Check the closest primary source above before claiming how the surface works.
3. Search Ballerina by Example for a runnable snippet matching the surface.
4. Use repo pattern docs and Ballerina By Example for craft while the template
   is blank; once local packages exist, inspect only packages that pass the gate
   for the same pattern, names, imports, return types, and failure handling.
5. Run local help for tool behavior before using flags: `bal --help`,
   `bal <command> --help`, or the relevant subcommand help.
6. Write code from the verified surface and local pattern, not from memory alone.
7. Compile or test the smallest relevant package when practical. If validation
   cannot run, report the exact command still needed.
8. Return the URL or local file reference used. If you did not verify the claim,
   say `unverified` and name the scan still needed.

## Lookup Map

- HTTP services: check RESTful API docs and By Example entries for service
  declarations, resource methods, `@http:Payload`, and status return types.
- Data modeling: check language basics, data docs, and By Example entries for
  records, open vs closed records, optional fields, unions, tables, streams,
  and query expressions.
- Wire formats: check supported data formats and module docs for JSON, XML,
  YAML, TOML, CSV/TSV, EDI, FHIR, HL7, Protobuf, or format-specific conversion.
- Connectors: search Ballerina Central for the vendor, confirm `ballerina/*`
  vs `ballerinax/*`, read the module quickstart for configuration records and
  client, producer, consumer, or listener construction, then inspect examples
  and the linked module repository.
- Testing: check Ballerina service/client testing docs for `http:Client` test
  fixtures, `@test:Mock`, `test:prepare`, `dependsOn`, and `tests/Config.toml`.
- Tools: check the Learn index and local `bal <tool> --help` before using
  OpenAPI, GraphQL, AsyncAPI, gRPC, FHIR/HL7, EDI, WSDL, XSD, persist, or
  documentation commands.

## Code-Writing Checklist

- Start from typed records, services, clients, errors, `check`, and `do` blocks
  with `on fail` clauses in official docs or nearby package code.
- Copy import/module names from compiling local files or Ballerina Central, not
  from guessed package names.
- Model data as data: prefer records for shaped payloads, unions for meaningful
  alternatives, optional fields for absence, tables for keyed tabular data, and
  query expressions for readable structured transforms.
- Prefer `readonly & record {| ... |}` for edge records that must not mutate
  after boundary binding.
- Choose open vs closed records intentionally. Use closed records when extra
  fields are not part of the contract; use open records or narrower structural
  types only when flexible shape is deliberate.
- Prefer typed binding such as `cloneWithType` or the current `lang.value`
  conversion helpers over manual field walks when binding JSON-like data.
- Prefer `from ... where ... select` query expressions over chained ad hoc loops
  when a structured transform has multiple stages.
- Use `table<T> key(...)` for keyed tabular state when table shape fits better
  than a manually composed `map<T>` key.
- Let HTTP resources return typed records, arrays, or typed HTTP error/status
  responses where possible; Ballerina serializes records to JSON at the resource
  boundary.
- Put shared module-level `final` clients or listeners in `connections.bal`
  when a package has earned that boundary. Initialize clients in service `init`
  only when failure-open startup is a deliberate behavior.
- Use `configurable int <SLUG>_PORT` or `http:getDefaultListener()` for service
  listeners instead of hardcoded listener ports.
- Check suspicious identifiers against Ballerina keywords, nearby compiling code,
  and compiler feedback; prefer specific names such as `dbClient`, `httpClient`,
  `sourceEvent`, or `resourceId` when generic names collide or read ambiguously.
- Make union returns explicit when inference is fragile: assign a typed local
  before returning, return `()` for the nil branch of optional results, and
  return the typed error or failure record for failure branches.
- Treat compiler hints about isolation, transactions, workers, and mutable state
  as design feedback; check the docs or simplify the design before forcing it.
- For generated code, verify generator flags with local help and keep manual
  edits outside generated files unless the tool documentation says otherwise.
