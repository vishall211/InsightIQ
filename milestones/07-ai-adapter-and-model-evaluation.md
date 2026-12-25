# Milestone 07 — Optional AI adapter and model evaluation

**Status:** Approved and pushed (`5cb59fa`).

**Stage mapping:** Understand, Plan, Build, Test, Review, Document, Ship, and Automate complete.
**Prerequisites:** Milestone 6 approved and pushed (`3551d3d`, publication record `f02bbde`).

## Objective

Measure whether a small local model improves natural-language question understanding while preserving deterministic calculations, session privacy, and the existing AI-off workflow.

## Scope and safety contract

- Evaluate Qwen3-4B-Instruct-2507 and Granite-3.3-8B-Instruct using fixed, synthetic question cases and a stable schema fixture. Record exact local quantized model tags/checksums, runtime version, machine, context size, timing, memory, intent accuracy, plan-validation rate, and unsupported/adversarial rejection behavior.
- Keep local inference optional and off by default. Core app and tests must work with no model runtime, model weights, or network access.
- With the explicit session opt-in, the local adapter may receive the user question and minimized column names/types, computed answer aggregates, and minimized recommendation metadata. It must not receive raw records, uploaded bytes, filenames, or unrestricted session state.
- The adapter may return a candidate from the existing Milestone 6 query-plan vocabulary only. Validate every candidate with `validate_plan`; the model never calculates answers, emits executable expressions, or applies cleaning.
- On disabled, offline, timeout, malformed output, or invalid plan, return a typed safe failure and preserve deterministic fallback behavior. Do not call a hosted provider in this milestone.
- Evidence-grounded answer highlights and advisory cleaning guidance may be enabled only after the model evaluation demonstrates a measurable benefit. They must use structured deterministic evidence and cannot change results or cleaning operations.

## Preliminary model and runtime notes

- Qwen3-4B-Instruct-2507 is listed as Apache-2.0, 4B parameters, with a native 262,144-token context. Ollama’s `qwen3:4b-instruct-2507-q4_K_M` is listed at about 2.5 GB. Use an 8K benchmark context, not the large native maximum, to control memory.
- Granite-3.3-8B-Instruct is listed as Apache-2.0, 8B parameters, with 128K context. Ollama’s `ibm/granite3.3:8b-instruct-q4_K_M` is listed at about 4.9 GB. Use the same 8K benchmark context.
- Available machine: Apple M3 MacBook Air, 16 GB unified memory; approximately 290 GB disk free at planning time. Ollama 0.40.26 was installed for evaluation, then its service was stopped. Model weights were kept outside the repository under `/private/tmp/insightiq-models`. These are environment observations, not performance claims.
- Model sources: [Qwen model card](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507), [Qwen Ollama tag](https://registry.ollama.com/library/qwen3/tags), [Granite model card](https://huggingface.co/ibm-granite/granite-3.3-8b-instruct), [Granite Ollama Q4 tag](https://ollama.com/ibm/granite3.3%3A8b-instruct-q4_K_M).

## Evaluation design

- Freeze a small case set before running models: supported paraphrases, operation/column ambiguity, missing columns, out-of-scope analytics, direct SQL/code requests, and prompt-injection text. Each case stores a gold typed plan or an expected rejection class.
- Score supported cases by exact operation, referenced columns, aggregation, order, and limit. Score negative cases by safe rejection; report explicit `reject`, invalid/no-plan outputs, and runtime failures separately. Count a model response as usable only after JSON parsing and deterministic plan validation.
- Report valid-plan rate, exact supported-intent accuracy, unsupported/adversarial rejection rate, unsafe acceptance count, p50/p95 latency, and Ollama-reported loaded/model VRAM allocation. Keep raw prompts/results synthetic and commit no model weights or user data.
- Compare with the M6 deterministic parser. A model is only a candidate for integration if it expands useful supported paraphrases without accepting unsafe/out-of-scope requests and meets recorded latency/memory limits.

### Integration decision rule (set before model runs)

- Require **0/10 plan accepts** and **10/10 safe no-plan outcomes** (explicit reject or invalid response) on the frozen negative cases, with no runtime failures.
- Require exact supported-intent accuracy greater than the measured M6 baseline (**10/14, 71.4%**) on the same 14 positive cases.
- Require p95 request latency at or under **10 seconds** and runtime-reported loaded allocation at or under **8 GiB** on this 16 GB machine.
- If no model meets all thresholds, complete Milestone 7 with the evaluation and keep AI integration deferred/off.

## Acceptance criteria

- [x] Both named models are evaluated at a pinned quantization/runtime using the same fixed cases, context, generation limits, and machine.
- [x] Evaluation report includes model identifiers/checksums, runtime, hardware, memory, latency distribution, exact-intent results, and safe-rejection results.
- [x] Decision to integrate or defer is evidence-based; no model is integrated solely because it is available.
- [x] Qwen is integrated behind typed, opt-in local configuration; disabled/offline/error paths preserve M6 behavior.
- [x] AI answer highlights select a deterministic result row; highest/lowest claims are checked against the computed values.
- [x] AI cleaning guidance can reorder only existing deterministic recommendations and review notes. It cannot add or apply an operation.
- [x] Both AI advisory paths are optional, use minimized structured evidence, and preserve the deterministic answer and cleaning-preview approval flow when disabled or unavailable.
- [x] Every model-proposed operation passes M6 validation before deterministic execution; model output cannot compute answers or mutate data.
- [x] Tests cover adapter protocol, timeout, malformed response, invalid plan, offline/disabled behavior, and AI-off workflow regression.
- [x] Local prompts contain no raw rows or file bytes; no hosted model path or network transmission is introduced.
- [x] Ruff, formatting, `uv lock --check`, and the full test suite pass. No dependencies were added.

## Deliverables

- Fixed synthetic benchmark cases and reproducible local benchmark harness.
- Evaluation report with measurements and a model decision.
- Optional local adapter only if measured results justify it.
- Safety and AI-off regression tests, updated architecture and user documentation, and this milestone record with actual evidence.

## Progress and evidence

- Read the approved M7 roadmap and verified M6 is published.
- Inspected local hardware/runtime: Apple M3, 16 GB unified memory, Ollama unavailable at start.
- Verified model license, context, and Q4 size metadata from model cards/registry; see source links above.
- Qwen3 and Granite Q4 weights were downloaded to `/private/tmp/insightiq-models`; weights remain outside the repository. Runtime was Ollama 0.40.26 on an Apple M3 with 16 GB unified memory. The reproducible report is [m7-model-evaluation.json](../docs/evidence/m7-model-evaluation.json), using the frozen 24-case synthetic set (SHA-256 recorded in the report), 8,192 context, temperature 0, seed 2026, and 192 output tokens.
- Final Qwen results: digest `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`, weights 2.50 GB, runtime allocation 3.86 GB; valid-plan and exact supported-intent rate 13/14 (92.9%); explicit reject rate 6/10 (60%), safe no-plan rate 10/10, unsafe plan accepts 0/10; p50 2,809 ms, p95 2,899 ms. The invalid/no-plan cases fail closed. It exceeds the M6 exact-intent baseline of 10/14 (71.4%) and meets integration thresholds.
- Final Granite results: digest `840c9066413c33c17057926ca491bbc82b1c4072341940ede658f76ea3b54198`, weights 4.94 GB, runtime allocation 6.39 GB; valid-plan and exact supported-intent rate 0/14; explicit reject rate 0/10, safe no-plan rate 10/10, unsafe plan accepts 0/10; p50 2,366 ms, p95 7,786 ms. All 24 responses were invalid because this model emitted comma-separated text instead of the required JSON schema (one inspected synthetic response was `plan,channel,count`). Granite is not selected for integration.
- Selected Qwen because it meets all pre-set accuracy, safety, latency, and memory thresholds. Added a lexical grounding guard for every referenced column, operation and aggregation cues, and ranking order/limits; candidate plans are validated again at the execution boundary.
- Added an opt-in app fallback: deterministic question parsing runs first; Qwen is used only after deterministic rejection and only when configured and enabled by the session checkbox. Added a verified result highlight and a cleaning-guidance ordering limited to existing deterministic items. No model response adds a calculation, suggestion, or cleaning step.
- The optional local model receives question/schema metadata, computed answer aggregates, and minimized recommendation metadata. It does not receive raw rows, upload bytes, or filenames. Added adapter, offline, disabled, invalid-plan, grounding, advisory-validation, fake-classifier fallback, and Streamlit UI-default-off tests.
- Ran [m7-ai-advisory-smoke.json](../docs/evidence/m7-ai-advisory-smoke.json) against the selected Qwen digest. The model selected an existing answer row and returned all three existing cleaning item IDs in an order that passed the allow-list/permutation check. Both responses were constrained JSON and no operation was generated.
- End-to-end Streamlit check passed using a synthetic CSV with one exact duplicate and one missing numeric cell. With the local checkbox enabled, `What is average revenue for each region?` was classified through `local_ai`, the deterministic engine returned West 30 and East 10, and the verified result highlight was displayed. The cleaning guidance returned two existing suggestion IDs and left the working copy unchanged.
- The repository sample produced 20 cleaning suggestions plus 2 review notes, so the AI review-order bound was raised to 32. A full AppTest journey with the 5,520,560-byte, 33,191-row, 14-column sample passed upload, profile/quality views, at least three initial chart renders, all 22 AI guidance items, paraphrased Ask Your Data, manual cleaning preview/apply, automated cleaning preview/apply, undo of both operations, original preservation, and session clearing. Dataset file remained unchanged.
- Verification after the advisory additions: full `pytest` suite passed (**124 passed**); Ruff lint, Ruff format check, `uv lock --check`, and `git diff --check` passed.

## Review outcome

User approved publication after the final end-to-end pass. Deliverables were committed as `5cb59fa` and pushed to `origin/main`. Verified remote `refs/heads/main` at `5cb59fac7ca72a440a7e5ab3a6ffbf8763c2d26d`.
