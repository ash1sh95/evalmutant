# Release notes

## 1.0.0

- Test nested tool arguments, structured outputs and citation IDs without executing the recorded tools.
- Compare two scorers on the same probes. Export interactive HTML, Markdown summaries and machine-readable reports.
- Run the self-contained Agent Skill or optionally connect a local stdio MCP client.
- Convert approved MLflow TOOL spans to fixtures and log aggregate metrics to an explicit run.
- Compare report history and externally measured cost per passing example.
- Retain offline SQL counterexamples, Spark contract tests and legacy name-only fixtures. The key `calls` is now reserved for structured tool records. Rename unrelated fields with this key before upgrading.

The core CLI and fixture format are the v1 interface. MLflow, MCP and cost analysis are optional early integrations. This release does not evaluate live models or certify production readiness.
