# Agent Factory (Antigravity Plugin)

A lean, spec-driven multi-agent pipeline for building **Rust AI applications on PC** directly inside Antigravity.

## Pipeline Overview

1. **Requirements Analyzer (`spec_agent`)** — Interactive Q&A producing `finalized_spec.md`.
   - **Human Gate 1:** Approve `finalized_spec.md`.
2. **Architect (`architect_agent`) + Reviewer (`reviewer_agent`)** — Automated design & review loop (max 3 retries) producing `architecture.md` and the Cargo workspace skeleton.
   - **Human Gate 2:** Approve architecture and Cargo layout before implementation.
3. **Builder (`builder_agent`) + Reviewer (`reviewer_agent`) + Tester (`tester_agent`)** — Automated implementation, review, and `cargo test` verification loop (max 3 retries per loop).
   - **Human Gate 3:** Final approval after reviewing test & verification reports.
4. **Scripted Release (`release.ps1`)** — Deterministic `cargo fmt --check`, `cargo clippy -- -D warnings`, `cargo test --locked`, `cargo build --release`, checksums, and local Git tag.

An optional **Research / Retrieval Agent (`research_agent`)** is invoked on demand when external Rust crate docs, papers, or reference notes are needed.

## Telemetry

Every automated workflow stage appends structured JSON lines to `.agent-factory/runs/<run_id>/telemetry.jsonl`, making it straightforward to connect a live Node-Based Flow Dashboard UI later.
