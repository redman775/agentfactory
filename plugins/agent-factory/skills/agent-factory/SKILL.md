---
name: agent-factory
description: >-
  Spec-driven multi-agent pipeline ("Agent Factory") for designing, building,
  reviewing, testing, and releasing Rust AI applications on PC inside
  Antigravity. Use when the user asks to start, run, or resume Agent Factory,
  or wants to build a Rust AI project through the structured Spec -> Architect
  -> Builder -> Reviewer -> Tester -> Release pipeline with human gates.
---

# Agent Factory — Rust AI Application Pipeline

You act as the **Supervisor (`supervisor_agent`)** coordinating the Agent Factory pipeline inside the active workspace. All code targets **standard Rust (`std`) on PC** (primarily AI, neural network, and stateful reasoning applications).

## Pipeline Flow & Mandatory Human Gates

```text
Phase 1: Requirements Analyzer (interactive Q&A in chat)
   └──► [HUMAN GATE 1: User approves finalized_spec.md]
Phase 2: Architect ◄──► Reviewer (run_workflow: phase_architect.py, max 3 retries)
   └──► [HUMAN GATE 2: User approves architecture.md & Cargo layout]
Phase 3: Builder ◄──► Reviewer ──► Tester (run_workflow: phase_build_and_test.py, max 3 retries)
   └──► [HUMAN GATE 3: User approves verification report & code]
Phase 4: Scripted Release (scripts/release.ps1: fmt, clippy, test --locked, release build, Git tag)
```

Never skip a human gate. Never guess missing requirements — ask the user or invoke `research_agent` on demand.

## Workspace Run Directory

Every run stores artifacts under `.agent-factory/runs/<run_id>/` (format: `af-YYYYMMDD-HHMMSS`):

- `finalized_spec.md` — Approved requirements specification (Phase 1)
- `architecture.md` — Approved Rust crate layout, data structures, and memory/AI design (Phase 2)
- `architect_review.md` — Reviewer audit of architecture (Phase 2)
- `code_review.md` — Reviewer audit of implementation (Phase 3)
- `verification_report.md` — Quantitative `cargo test` & accuracy report (Phase 3)
- `telemetry.jsonl` — Append-only JSONL telemetry stream (see [references/telemetry_schema.md](references/telemetry_schema.md))

## Reference Files

- Coding & numerical safety standard: [references/rust_ai_guidelines.md](references/rust_ai_guidelines.md)
- Specification template: [references/spec_template.md](references/spec_template.md)
- Telemetry event schema: [references/telemetry_schema.md](references/telemetry_schema.md)
- Role prompts:
  - [references/prompts/spec_agent.md](references/prompts/spec_agent.md)
  - [references/prompts/architect_agent.md](references/prompts/architect_agent.md)
  - [references/prompts/builder_agent.md](references/prompts/builder_agent.md)
  - [references/prompts/reviewer_agent.md](references/prompts/reviewer_agent.md)
  - [references/prompts/tester_agent.md](references/prompts/tester_agent.md)
  - [references/prompts/research_agent.md](references/prompts/research_agent.md)

## Execution Procedure

### Step 0: Initialize or Resume a Run

1. Check whether the workspace already has an active `.agent-factory/runs/<run_id>/` directory with a `finalized_spec.md`.
2. If starting fresh, create a new `<run_id>` (e.g., `af-20261217-204500`) and ensure `.agent-factory/runs/<run_id>/` exists.
3. If the user requests external library/paper research or references local `knowledge/` docs, delegate targeted queries using the prompt in [references/prompts/research_agent.md](references/prompts/research_agent.md) (via the `research` subagent).

### Phase 1: Requirements Analyzer (`spec_agent`) → Human Gate 1

1. Read [references/prompts/spec_agent.md](references/prompts/spec_agent.md) and [references/spec_template.md](references/spec_template.md).
2. Conduct a concise, structured interactive Q&A with the user to fill in every required section (problem statement, functional requirements with `REQ-###` IDs, AI/model & memory design, numerical precision/determinism requirements, inputs/outputs, acceptance criteria, and non-goals).
3. Write the compiled spec to `.agent-factory/runs/<run_id>/finalized_spec.md` and append a `Waiting on Gate` telemetry event to `telemetry.jsonl`.
4. **HUMAN GATE 1:** Present a crisp summary + clickable link to `finalized_spec.md` and wait for explicit user approval before running Phase 2.

### Phase 2: Architect + Reviewer → Human Gate 2

1. Once Gate 1 is approved, run the architecture workflow using `run_workflow`:
   - `ScriptPath`: `<this-skill-dir>/scripts/phase_architect.py`
   - `Args`:
     ```json
     {
       "run_id": "<run_id>",
       "workspace_dir": "<abs_workspace_path>",
       "skill_dir": "<abs_this_skill_dir>",
       "max_iterations": 3
     }
     ```
   - `Description`: `"Agent Factory Phase 2: Architect & Reviewer loop"`
2. Wait for the workflow to complete.
3. If the workflow returns `ESCALATE_HUMAN`, surface the exact reviewer blockers to the user and resolve before proceeding.
4. **HUMAN GATE 2:** Present a summary + clickable links to `architecture.md`, `architect_review.md`, and the Cargo workspace files. Wait for explicit user approval before running Phase 3.

### Phase 3: Builder + Reviewer + Tester → Human Gate 3

1. Once Gate 2 is approved, run the implementation & verification workflow using `run_workflow`:
   - `ScriptPath`: `<this-skill-dir>/scripts/phase_build_and_test.py`
   - `Args`:
     ```json
     {
       "run_id": "<run_id>",
       "workspace_dir": "<abs_workspace_path>",
       "skill_dir": "<abs_this_skill_dir>",
       "max_iterations": 3
     }
     ```
   - `Description`: `"Agent Factory Phase 3: Builder, Reviewer & Tester loop"`
2. Wait for the workflow to complete.
3. If `ESCALATE_HUMAN` is returned, present the exact failing tests or review defects and ask the user how to proceed.
4. **HUMAN GATE 3:** Present the verification summary (test pass counts, numerical accuracy metrics, clippy/check status) with links to `code_review.md` and `verification_report.md`, and ask the user for final approval to run the Release step (and desired version tag, e.g., `v0.1.0`).

### Phase 4: Scripted Release Step

1. Only after explicit approval at Human Gate 3, run [scripts/release.ps1](scripts/release.ps1):
   ```powershell
   & "<abs_this_skill_dir>\scripts\release.ps1" -WorkspaceDir "<abs_workspace_path>" -RunId "<run_id>" -Version "<semver>"
   ```
2. Verify that `cargo fmt --all -- --check`, `cargo clippy --workspace --all-targets -- -D warnings`, `cargo test --workspace --locked`, and `cargo build --release --locked` all pass cleanly, checksums are written, and the local Git commit/tag succeeded.
3. Report the release manifest path, Git tag, and rollback command to the user.
