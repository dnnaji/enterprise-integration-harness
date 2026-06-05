# Agent Skills

The executable in-repo skills live under [`.agents/skills/`](../.agents/skills/),
which is the standard discovery location for project-specific agent skills.

Current skills:

- [`modeling-ballerina-concepts`](../.agents/skills/modeling-ballerina-concepts/SKILL.md): models bounded contexts, edge records, canonical concepts, adapters, policy, outcomes, and safe evidence.
- [`testing-ballerina-integrations`](../.agents/skills/testing-ballerina-integrations/SKILL.md): drives one risk-focused test through the smallest typed Ballerina slice and validation loop.
- [`verifying-ballerina-language`](../.agents/skills/verifying-ballerina-language/SKILL.md): verifies Ballerina syntax, APIs, connectors, tools, and examples before claims or code changes.

This directory is only a human-readable index so the harness keeps a visible
`skills/` entry in public documentation without duplicating the skill sources.
