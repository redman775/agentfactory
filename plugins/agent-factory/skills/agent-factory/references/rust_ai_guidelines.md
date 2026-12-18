# Rust AI PC Application Guidelines (v2.0)

Authoritative engineering standard enforced across Architect, Builder, Reviewer, and Tester roles in Agent Factory.

## 1. Runtime & Language Scope

- **Target:** Standard Rust (`std`) running on PC (Windows / Linux / macOS).
- **Edition:** Rust 2021 or 2024 (consistent across workspace crates).
- **Toolchain Checks:** Code must pass `cargo fmt --all -- --check`, `cargo clippy --workspace --all-targets -- -D warnings`, and `cargo test --workspace`.

## 2. Safety & Error Handling Hygiene

- **Zero unjustified `unsafe`:** Avoid `unsafe` blocks completely unless explicitly required for FFI/SIMD and documented with a `// SAFETY:` invariant proof approved at review.
- **No panics in library / runtime paths:** Do not use `.unwrap()`, `.expect()`, or unchecked slice indexing (`slice[i]`) in production code paths. Return typed `Result<T, E>` (e.g., via `thiserror`) or `Option<T>`, and use `.get()` / checked arithmetic.
- **Explicit configuration & state errors:** Validate tensor/vector shapes, hyperparameters, file paths, and serialized model weights at boundaries with clear error messages.

## 3. Accuracy-First Numerical & AI Discipline

- **Precision:** Default to `f64` for analytical/reference calculations and sensitive accumulators, or explicitly justified `f32` / quantized types when specified for neural-network compute or memory efficiency. Document precision choices in `architecture.md`.
- **Numerical Guards:** Guard divisions against zero/near-zero denominators (explicit epsilon where appropriate), handle log/exp overflow/underflow cleanly (e.g., log-sum-exp / numerically stable softmax), and check `.is_finite()` at model boundaries and state updates so `NaN`/`Inf` never silently corrupt memory or outputs.
- **Deterministic Reproducibility:** All random initialization, sampling, and stochastic training/simulation paths must accept an explicit seed (`u64`) via a deterministic PRNG (e.g., `rand_chacha` / `SmallRng` seeded explicitly) so runs are reproducible across tests.

## 4. Memory & Architecture Hygiene for Stateful AI

- **Pre-allocated / Bounded Working Buffers:** Prefer reusing buffers in hot inference/training loops and bounding long-lived memory stores (e.g., ring buffers, sliding windows, explicit capacity limits) so long-running stateful AI apps do not leak memory unboundedly.
- **Clean Module Separation:** Separate core domain/model logic (pure, testable crates/modules) from I/O, CLI/UI adapters, persistence, and external API calls.
- **Bounded Loops & Turnaround:** All iterative solvers, optimization loops, and tests must enforce explicit iteration caps (`max_steps` / `max_epochs`) and sensible test runtimes (seconds to minutes, never runaway loops).

## 5. Spec Traceability & Testing

- **Traceability:** Public modules, key structs, and core functions should cite their `REQ-###` requirement IDs in `///` Rustdoc comments.
- **Verification Coverage:** Every project must test nominal behavior, numerical invariants/accuracy against known references or finite-difference checks, boundary/invalid inputs (`NaN`, empty input, shape mismatch), and deterministic seed replay.
