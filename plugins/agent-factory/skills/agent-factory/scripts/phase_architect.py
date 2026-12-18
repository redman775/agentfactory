"""Agent Factory Phase 2 Workflow: Architect <-> Reviewer loop (max 3 iterations).

Expected Args:
  run_id: str
  workspace_dir: str
  skill_dir: str
  max_iterations: int (default 3)
"""

import json
from datetime import datetime, timezone
from pathlib import Path

run_id = args["run_id"]
workspace_dir = Path(args["workspace_dir"])
skill_dir = Path(args["skill_dir"])
max_iterations = int(args.get("max_iterations", 3))

run_dir = workspace_dir / ".agent-factory" / "runs" / run_id
run_dir.mkdir(parents=True, exist_ok=True)
telemetry_path = run_dir / "telemetry.jsonl"

spec_path = run_dir / "finalized_spec.md"
arch_path = run_dir / "architecture.md"
review_path = run_dir / "architect_review.md"
guidelines_path = skill_dir / "references" / "rust_ai_guidelines.md"
arch_prompt_path = skill_dir / "references" / "prompts" / "architect_agent.md"
rev_prompt_path = skill_dir / "references" / "prompts" / "reviewer_agent.md"


def emit_telemetry(
    agent_id: str,
    status: str,
    iteration: int,
    next_node: str,
    gate_required: bool,
    artifacts: list[str],
    summary: str,
) -> None:
    event = {
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "run_id": run_id,
        "phase": "phase_2_architect",
        "agent_id": agent_id,
        "status": status,
        "iteration": iteration,
        "max_iterations": max_iterations,
        "next_node": next_node,
        "gate_required": gate_required,
        "artifacts": artifacts,
        "summary": summary,
    }
    with telemetry_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event) + "\n")


ARCH_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["READY", "ESCALATE_HUMAN"]},
        "artifacts": {"type": "array", "items": {"type": "string"}},
        "summary": {"type": "string"},
        "open_questions": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["status", "artifacts", "summary"],
}

REVIEW_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["PASS", "REVISE", "ESCALATE_HUMAN"]},
        "blocker_count": {"type": "integer"},
        "high_count": {"type": "integer"},
        "summary": {"type": "string"},
        "findings": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["verdict", "blocker_count", "high_count", "summary", "findings"],
}

architect_instructions = arch_prompt_path.read_text(encoding="utf-8")
reviewer_instructions = rev_prompt_path.read_text(encoding="utf-8")

architect = agent(
    prompt=architect_instructions,
    role="Architect Agent",
    type_name="self",
    workspace="inherit",
)
reviewer = agent(
    prompt=reviewer_instructions,
    role="Architecture Reviewer",
    type_name="self",
    workspace="inherit",
)

final_outcome = {
    "phase": "phase_2_architect",
    "verdict": "ESCALATE_HUMAN",
    "iteration": 0,
    "summary": "",
    "findings": [],
}

revision_feedback = ""

for iteration in range(1, max_iterations + 1):
    phase(f"Architect Iteration {iteration}/{max_iterations}")
    emit_telemetry(
        agent_id="architect_agent",
        status="Running" if iteration == 1 else "In Reflection/Retry",
        iteration=iteration,
        next_node="reviewer_agent",
        gate_required=False,
        artifacts=[],
        summary=f"Starting architecture pass {iteration}/{max_iterations}.",
    )

    arch_turn_prompt = (
        f"Run ID: {run_id}\n"
        f"Iteration: {iteration} of {max_iterations}\n"
        f"Workspace directory: {workspace_dir}\n"
        f"Read the approved spec at: {spec_path}\n"
        f"Read the Rust AI guidelines at: {guidelines_path}\n"
        f"Write or update the architecture document at: {arch_path}\n"
        f"Create/update the minimal compilable Rust Cargo workspace skeleton in {workspace_dir} "
        f"and run `cargo check --workspace` to verify it compiles.\n"
    )
    if revision_feedback:
        arch_turn_prompt += f"\nAddress these findings from the previous review:\n{revision_feedback}\n"

    arch_res = await architect(arch_turn_prompt, ARCH_SCHEMA)
    log(f"Architect [{arch_res['status']}]: {arch_res['summary']}")

    if arch_res["status"] == "ESCALATE_HUMAN":
        emit_telemetry(
            agent_id="architect_agent",
            status="Waiting on Gate",
            iteration=iteration,
            next_node="human_gate_2",
            gate_required=True,
            artifacts=arch_res.get("artifacts", []),
            summary=arch_res["summary"],
        )
        final_outcome = {
            "phase": "phase_2_architect",
            "verdict": "ESCALATE_HUMAN",
            "iteration": iteration,
            "summary": arch_res["summary"],
            "findings": arch_res.get("open_questions", []),
        }
        break

    emit_telemetry(
        agent_id="architect_agent",
        status="Passed",
        iteration=iteration,
        next_node="reviewer_agent",
        gate_required=False,
        artifacts=arch_res.get("artifacts", []),
        summary=arch_res["summary"],
    )

    phase(f"Architecture Review {iteration}/{max_iterations}")
    rev_turn_prompt = (
        f"Run ID: {run_id}\n"
        f"Phase: Phase 2 (Architecture Audit)\n"
        f"Iteration: {iteration} of {max_iterations}\n"
        f"Workspace directory: {workspace_dir}\n"
        f"Spec path: {spec_path}\n"
        f"Guidelines path: {guidelines_path}\n"
        f"Architecture path: {arch_path}\n"
        f"Write your full Markdown review to: {review_path}\n"
        f"Verify `cargo check --workspace` passes and audit 100% REQ-### traceability, "
        f"Rust safety hygiene, precision/determinism plan, and bounded memory design.\n"
    )
    rev_res = await reviewer(rev_turn_prompt, REVIEW_SCHEMA)
    verdict = rev_res["verdict"]
    if verdict == "REVISE" and iteration >= max_iterations:
        verdict = "ESCALATE_HUMAN"

    log(
        f"Reviewer [{verdict}] (blockers={rev_res['blocker_count']}, high={rev_res['high_count']}): "
        f"{rev_res['summary']}"
    )

    if verdict == "PASS":
        emit_telemetry(
            agent_id="reviewer_agent",
            status="Waiting on Gate",
            iteration=iteration,
            next_node="human_gate_2",
            gate_required=True,
            artifacts=[str(arch_path), str(review_path)],
            summary=f"Architecture review PASSED. Awaiting Human Gate 2 approval. {rev_res['summary']}",
        )
        final_outcome = {
            "phase": "phase_2_architect",
            "verdict": "PASS",
            "iteration": iteration,
            "summary": rev_res["summary"],
            "findings": rev_res.get("findings", []),
        }
        break

    if verdict == "ESCALATE_HUMAN":
        emit_telemetry(
            agent_id="reviewer_agent",
            status="Waiting on Gate",
            iteration=iteration,
            next_node="human_gate_2",
            gate_required=True,
            artifacts=[str(arch_path), str(review_path)],
            summary=f"Architecture escalated to human review: {rev_res['summary']}",
        )
        final_outcome = {
            "phase": "phase_2_architect",
            "verdict": "ESCALATE_HUMAN",
            "iteration": iteration,
            "summary": rev_res["summary"],
            "findings": rev_res.get("findings", []),
        }
        break

    emit_telemetry(
        agent_id="reviewer_agent",
        status="In Reflection/Retry",
        iteration=iteration,
        next_node="architect_agent",
        gate_required=False,
        artifacts=[str(review_path)],
        summary=f"Revision requested: {rev_res['summary']}",
    )
    revision_feedback = "\n".join(f"- {item}" for item in rev_res.get("findings", []))

del architect
del reviewer

print(json.dumps(final_outcome, indent=2))
