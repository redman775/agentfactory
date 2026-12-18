"""Agent Factory Phase 3 Workflow: Builder <-> Reviewer + Tester <-> Builder loop.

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
code_review_path = run_dir / "code_review.md"
verify_report_path = run_dir / "verification_report.md"

guidelines_path = skill_dir / "references" / "rust_ai_guidelines.md"
builder_prompt_path = skill_dir / "references" / "prompts" / "builder_agent.md"
reviewer_prompt_path = skill_dir / "references" / "prompts" / "reviewer_agent.md"
tester_prompt_path = skill_dir / "references" / "prompts" / "tester_agent.md"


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
        "phase": "phase_3_build_and_test",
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


BUILD_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["READY", "ESCALATE_HUMAN"]},
        "modified_files": {"type": "array", "items": {"type": "string"}},
        "summary": {"type": "string"},
        "blockers": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["status", "modified_files", "summary"],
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

TEST_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["PASS", "REVISE", "ESCALATE_HUMAN"]},
        "tests_passed": {"type": "integer"},
        "tests_failed": {"type": "integer"},
        "summary": {"type": "string"},
        "failures": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["verdict", "tests_passed", "tests_failed", "summary", "failures"],
}

builder = agent(
    prompt=builder_prompt_path.read_text(encoding="utf-8"),
    role="Builder Agent",
    type_name="self",
    workspace="inherit",
)
reviewer = agent(
    prompt=reviewer_prompt_path.read_text(encoding="utf-8"),
    role="Code Reviewer",
    type_name="self",
    workspace="inherit",
)
tester = agent(
    prompt=tester_prompt_path.read_text(encoding="utf-8"),
    role="Tester Agent",
    type_name="self",
    workspace="inherit",
)

final_outcome = {
    "phase": "phase_3_build_and_test",
    "verdict": "ESCALATE_HUMAN",
    "iteration": 0,
    "summary": "",
    "details": [],
}

# --- Stage 3A: Builder <-> Reviewer ---
review_passed = False
review_feedback = ""

for iteration in range(1, max_iterations + 1):
    phase(f"Builder Iteration {iteration}/{max_iterations}")
    emit_telemetry(
        agent_id="builder_agent",
        status="Running" if iteration == 1 else "In Reflection/Retry",
        iteration=iteration,
        next_node="reviewer_agent",
        gate_required=False,
        artifacts=[],
        summary=f"Starting implementation pass {iteration}/{max_iterations}.",
    )

    build_prompt = (
        f"Run ID: {run_id}\n"
        f"Iteration: {iteration} of {max_iterations}\n"
        f"Workspace directory: {workspace_dir}\n"
        f"Approved spec: {spec_path}\n"
        f"Approved architecture: {arch_path}\n"
        f"Rust AI guidelines: {guidelines_path}\n"
        f"Implement all required Rust modules and inline unit tests, and ensure "
        f"`cargo check --workspace --all-targets`, `cargo clippy --workspace --all-targets -- -D warnings`, "
        f"and `cargo test --lib` pass.\n"
    )
    if review_feedback:
        build_prompt += f"\nFix all of these findings from the previous review:\n{review_feedback}\n"

    build_res = await builder(build_prompt, BUILD_SCHEMA)
    log(f"Builder [{build_res['status']}]: {build_res['summary']}")

    if build_res["status"] == "ESCALATE_HUMAN":
        emit_telemetry(
            agent_id="builder_agent",
            status="Waiting on Gate",
            iteration=iteration,
            next_node="human_gate_3",
            gate_required=True,
            artifacts=build_res.get("modified_files", []),
            summary=build_res["summary"],
        )
        final_outcome = {
            "phase": "phase_3_build_and_test",
            "verdict": "ESCALATE_HUMAN",
            "iteration": iteration,
            "summary": build_res["summary"],
            "details": build_res.get("blockers", []),
        }
        break

    emit_telemetry(
        agent_id="builder_agent",
        status="Passed",
        iteration=iteration,
        next_node="reviewer_agent",
        gate_required=False,
        artifacts=build_res.get("modified_files", []),
        summary=build_res["summary"],
    )

    phase(f"Code Review {iteration}/{max_iterations}")
    rev_prompt = (
        f"Run ID: {run_id}\n"
        f"Phase: Phase 3 (Code Audit)\n"
        f"Iteration: {iteration} of {max_iterations}\n"
        f"Workspace directory: {workspace_dir}\n"
        f"Approved spec: {spec_path}\n"
        f"Approved architecture: {arch_path}\n"
        f"Rust AI guidelines: {guidelines_path}\n"
        f"Write your full Markdown review to: {code_review_path}\n"
        f"Run `cargo check --workspace --all-targets` and "
        f"`cargo clippy --workspace --all-targets -- -D warnings`, and audit spec coverage, "
        f"Rust safety hygiene, and numerical/AI correctness.\n"
    )
    rev_res = await reviewer(rev_prompt, REVIEW_SCHEMA)
    verdict = rev_res["verdict"]
    if verdict == "REVISE" and iteration >= max_iterations:
        verdict = "ESCALATE_HUMAN"

    log(
        f"Code Reviewer [{verdict}] (blockers={rev_res['blocker_count']}, high={rev_res['high_count']}): "
        f"{rev_res['summary']}"
    )

    if verdict == "PASS":
        review_passed = True
        emit_telemetry(
            agent_id="reviewer_agent",
            status="Passed",
            iteration=iteration,
            next_node="tester_agent",
            gate_required=False,
            artifacts=[str(code_review_path)],
            summary=rev_res["summary"],
        )
        break

    if verdict == "ESCALATE_HUMAN":
        emit_telemetry(
            agent_id="reviewer_agent",
            status="Waiting on Gate",
            iteration=iteration,
            next_node="human_gate_3",
            gate_required=True,
            artifacts=[str(code_review_path)],
            summary=f"Code review escalated: {rev_res['summary']}",
        )
        final_outcome = {
            "phase": "phase_3_build_and_test",
            "verdict": "ESCALATE_HUMAN",
            "iteration": iteration,
            "summary": rev_res["summary"],
            "details": rev_res.get("findings", []),
        }
        break

    emit_telemetry(
        agent_id="reviewer_agent",
        status="In Reflection/Retry",
        iteration=iteration,
        next_node="builder_agent",
        gate_required=False,
        artifacts=[str(code_review_path)],
        summary=f"Code review requested revisions: {rev_res['summary']}",
    )
    review_feedback = "\n".join(f"- {item}" for item in rev_res.get("findings", []))

# --- Stage 3B: Tester <-> Builder ---
if review_passed:
    for iteration in range(1, max_iterations + 1):
        phase(f"Verification & Testing {iteration}/{max_iterations}")
        emit_telemetry(
            agent_id="tester_agent",
            status="Running" if iteration == 1 else "In Reflection/Retry",
            iteration=iteration,
            next_node="human_gate_3",
            gate_required=False,
            artifacts=[],
            summary=f"Running verification suite pass {iteration}/{max_iterations}.",
        )

        test_prompt = (
            f"Run ID: {run_id}\n"
            f"Iteration: {iteration} of {max_iterations}\n"
            f"Workspace directory: {workspace_dir}\n"
            f"Approved spec: {spec_path}\n"
            f"Approved architecture: {arch_path}\n"
            f"Rust AI guidelines: {guidelines_path}\n"
            f"Write or update integration, numerical accuracy, determinism, and boundary tests, "
            f"execute `cargo test --workspace`, and write the report to: {verify_report_path}\n"
        )
        test_res = await tester(test_prompt, TEST_SCHEMA)
        verdict = test_res["verdict"]
        if verdict == "REVISE" and iteration >= max_iterations:
            verdict = "ESCALATE_HUMAN"

        log(
            f"Tester [{verdict}] (passed={test_res['tests_passed']}, failed={test_res['tests_failed']}): "
            f"{test_res['summary']}"
        )

        if verdict == "PASS":
            emit_telemetry(
                agent_id="tester_agent",
                status="Waiting on Gate",
                iteration=iteration,
                next_node="human_gate_3",
                gate_required=True,
                artifacts=[str(verify_report_path)],
                summary=f"All tests passed ({test_res['tests_passed']} passed). Ready for Human Gate 3.",
            )
            final_outcome = {
                "phase": "phase_3_build_and_test",
                "verdict": "PASS",
                "iteration": iteration,
                "tests_passed": test_res["tests_passed"],
                "tests_failed": test_res["tests_failed"],
                "summary": test_res["summary"],
                "details": [],
            }
            break

        if verdict == "ESCALATE_HUMAN":
            emit_telemetry(
                agent_id="tester_agent",
                status="Waiting on Gate",
                iteration=iteration,
                next_node="human_gate_3",
                gate_required=True,
                artifacts=[str(verify_report_path)],
                summary=f"Testing escalated to human review: {test_res['summary']}",
            )
            final_outcome = {
                "phase": "phase_3_build_and_test",
                "verdict": "ESCALATE_HUMAN",
                "iteration": iteration,
                "tests_passed": test_res["tests_passed"],
                "tests_failed": test_res["tests_failed"],
                "summary": test_res["summary"],
                "details": test_res.get("failures", []),
            }
            break

        emit_telemetry(
            agent_id="tester_agent",
            status="In Reflection/Retry",
            iteration=iteration,
            next_node="builder_agent",
            gate_required=False,
            artifacts=[str(verify_report_path)],
            summary=f"Tests failed ({test_res['tests_failed']} failed); routing back to Builder.",
        )

        phase(f"Builder Test-Fix {iteration}/{max_iterations}")
        failure_text = "\n".join(f"- {item}" for item in test_res.get("failures", []))
        fix_prompt = (
            f"Run ID: {run_id}\n"
            f"Tester iteration {iteration} reported failures. Read {verify_report_path} and fix the root causes:\n"
            f"{failure_text}\n"
            f"Re-run `cargo clippy --workspace --all-targets -- -D warnings` and `cargo test --workspace`.\n"
        )
        fix_res = await builder(fix_prompt, BUILD_SCHEMA)
        log(f"Builder Fix [{fix_res['status']}]: {fix_res['summary']}")
        if fix_res["status"] == "ESCALATE_HUMAN":
            final_outcome = {
                "phase": "phase_3_build_and_test",
                "verdict": "ESCALATE_HUMAN",
                "iteration": iteration,
                "summary": fix_res["summary"],
                "details": fix_res.get("blockers", []),
            }
            break

del builder
del reviewer
del tester

print(json.dumps(final_outcome, indent=2))
