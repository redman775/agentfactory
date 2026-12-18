# Agent Factory Telemetry Contract (JSONL)

Every automated stage appends one JSON object per line to `.agent-factory/runs/<run_id>/telemetry.jsonl`. This log is intentionally structured so a Node-Based Flow Dashboard (e.g., React Flow) can tail or replay runs without any schema changes.

## Event Schema

```json
{
  "timestamp": "2026-12-17T20:45:00Z",
  "run_id": "af-20261217-204500",
  "phase": "phase_2_architect",
  "agent_id": "architect_agent",
  "status": "Passed",
  "iteration": 1,
  "max_iterations": 3,
  "next_node": "reviewer_agent",
  "gate_required": false,
  "artifacts": [
    ".agent-factory/runs/af-20261217-204500/architecture.md",
    "Cargo.toml"
  ],
  "summary": "Created Cargo workspace layout and architecture.md covering REQ-001..REQ-006."
}
```

## Allowed `agent_id` Values

- `spec_agent`
- `supervisor_agent`
- `architect_agent`
- `builder_agent`
- `reviewer_agent`
- `tester_agent`
- `research_agent`
- `release_step`

## Allowed `status` Values

- `Idle`
- `Running`
- `In Reflection/Retry`
- `Waiting on Gate`
- `Passed`
- `Failed`
