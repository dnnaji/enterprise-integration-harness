# Concept Model

Before coding or changing an integration, name:

- bounded contexts: source, target, and owned subsystems
- edge records: source and target payload languages
- canonical concept: the flow's internal typed record, not a universal model
- policy: validation, routing, idempotency, value maps, retry, replay
- adapter boundaries: connector or generated-client wrappers
- outcome: business result plus safe evidence
- proof command: the package or repo validation that proves the behavior

For enterprise integrations, also name the business seam. Keep this scoped to
the flow being built; do not invent a generic enterprise model.

- business event: what happened or was requested in business language
- source business object: the source system's term, such as SAP S/4HANA sales
  order, Salesforce account, Chrome River expense report, invoice, vendor,
  employee, or settlement
- target business action: the target system's term, such as create, submit,
  approve, update, attach, reconcile, or acknowledge
- reference and value maps: company codes, currency, tax, payment terms,
  cost centers, GL accounts, account/customer ids, status mappings, and other
  lookup policy the flow depends on
- reconciliation key: the stable business key used to compare source, owned
  state, and target outcome
- idempotency key: the key claimed before irreversible target work
- safe audit evidence: ids, status, timestamps, correlation, and non-sensitive
  business facts that prove the outcome without exposing payloads or secrets

EIP names such as router, splitter/aggregator, dead-letter, idempotent receiver,
claim check, and message store are planning vocabulary; they are not file
layout, skill taxonomy, or a substitute for the flow's canonical concept.

Use official Ballerina terms: service, listener, resource function, remote
function, client, record, error, check, `do` with `on fail`, configurable,
worker, transaction, module, package, Ballerina test framework, `bal persist`,
observability, and contract tools.

Map concepts to Ballerina shapes deliberately:

- choices become discriminated unions of records, not flag-heavy universal
  records
- absence becomes optional fields, not sentinel values
- keyed durable or in-memory state becomes `table<T> key(...)` when table shape
  fits the domain
- enrichment from AI or other inference systems must become a schema-checked
  typed response before policy or side effects
