# Service Boundary Pattern

Use Ballerina services and resource functions for inbound integration contracts.
Bind public inputs early, call a flow function, and map internal failures to
typed HTTP status records at the boundary.

Do not return raw internal failure records from public resources. Public failure
bodies should be small, safe, and named in the integration's domain language.
