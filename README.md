# SceneTruth

**A visual task factory for control-room screens.** SceneTruth draws synthetic industrial HMI / SCADA screens
(alarm logs, annunciator panels, gauges, 7-segment LCDs, P&ID symbol counts, shift-handover diffs, trend
charts) and asks questions about them. Every answer is true by construction, re-derived from the pixels before
the task is kept, and cross-checked by an independent pixel checker that never imports the generator.
Ten difficulty levels per module find the point where a vision model breaks.

## Quickstart (3 commands, no API key)

    make install      # local venv (uv), pinned deps from uv.lock
    make demo         # 20 fresh tasks, 5 shown, answered by the seeded random baseline (offline)
    make docker-demo  # full test suite + the same demo inside a clean python:3.11.11-slim container

More: `make test` (195 tests), `make validate` (re-derive all 1400 tasks + independent checker),
`make determinism` (3 builds from scratch, byte-identical).

## Judging criteria -> evidence

| criterion | evidence in this repo |
|---|---|
| Working implementation & repeatability | `make docker-demo` (195 passed in Docker); `make determinism`: 3 runs, PNG, pixel and Q/A digests identical (`validation/determinism.log`); Mac vs Docker pixels 1400/1400 identical (`reports/repeatability.md`) |
| Accuracy & validation | `make validate`: 1400/1400 answers re-derived from pixels, 1400/1400 wrong keys and flat images rejected, independent checker 111 agree / 0 disagree (`validation/validation.md`); 331 candidate scenes thrown away at build |
| Meaningful variation | 7 modules x 8-10 levels; axes: encoding, routing depth, clutter, degradation, temporal, cross-panel multi-hop; 774 distinct questions, 0% duplicate images (`reports/variation.md`) |
| Break-point finding | dense sweep (`reports/leaderboard.md`), binary search on fresh probes (`reports/breaksearch.md`), difficulty curve 14/14 cells monotone (`validation/difficulty-curve.md`) |
| Originality & engineering | pixel-level answer re-derivation, mutation tests, a second checker with its own OCR and geometry (`scripts/hmi_audit/`); design notes in `TECH.md` |

## Results (seed 42, 1400 tasks)

Opus 5.5 96.5%, Sonnet 5.5 92.9%, Haiku 5.5 89.0%, Gemma 4 31B (4-bit, 256 tasks) 59%,
Qwen2.5-VL-3B local (1289 tasks) 33.9%, random 13.1%. Gauges and alarm logs are where models break first.

Amazon Bedrock (`--models bedrock:<modelId>`, all 1400): Kimi K2.5 75.4%, Qwen3-VL 235B 62.3%,
Mistral Large 3 50.1%, Gemma 3 27B 43.6%; per-module tables, cost and latency in [results/bedrock-summary.md](results/bedrock-summary.md).

![break-points per module and model](reports/breakpoints.png)

## One sample sheet per module

| | |
|---|---|
| alarm log ![](reports/hmi-samples/contact_hmi_alarm_log.png) | annunciator ![](reports/hmi-samples/contact_hmi_annunciator.png) |
| gauge ![](reports/hmi-samples/contact_hmi_gauge.png) | 7-segment LCD ![](reports/hmi-samples/contact_hmi_lcd.png) |
| P&ID count ![](reports/hmi-samples/contact_hmi_pid_count.png) | shift diff ![](reports/hmi-samples/contact_hmi_shift_diff.png) |
| trend ![](reports/hmi-samples/contact_hmi_trend.png) | |

## Limitations

- Synthetic screens only: the look follows ISA-101 style HMIs but no real plant screenshot is in the set.
- The independent checker answers 111 of 1400 tasks (lcd, annunciator, gauge, shift_diff) and abstains on the
  rest; alarm_log, pid_count and trend are covered by the generator's own pixel re-derivation only.
- Several modules (lcd, annunciator, shift_diff, trend) are near 100% for Claude models: they saturate early.
- 20-25 tasks per (module, level) point: one task moves a point by 4-5%.
- Gemini results are excluded from the B8 leaderboard (cached answers no longer match the regenerated images).
