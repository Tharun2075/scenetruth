# Validation report

Run: `out/hmi-seed42` (seed 42, 1400 tasks). Regenerate: `make validate`.
Per-task rows: [validation.csv](validation.csv). Code: `scenetruth/validate.py`.

## Every task, re-derived
| module | tasks | re-derived ok | rejected at build | checker agree | checker disagree | checker abstain | wrong key rejected | flat pixels rejected |
|---|---|---|---|---|---|---|---|---|
| hmi_alarm_log | 200 | 200 | 44 | 0 | 0 | 200 | 200 | 200 |
| hmi_annunciator | 200 | 200 | 30 | 38 | 0 | 162 | 200 | 200 |
| hmi_gauge | 200 | 200 | 3 | 15 | 0 | 185 | 200 | 200 |
| hmi_lcd | 200 | 200 | 15 | 29 | 0 | 171 | 200 | 200 |
| hmi_pid_count | 200 | 200 | 35 | 0 | 0 | 200 | 200 | 200 |
| hmi_shift_diff | 200 | 200 | 118 | 29 | 0 | 171 | 200 | 200 |
| hmi_trend | 200 | 200 | 86 | 0 | 0 | 200 | 200 | 200 |
| TOTAL | 1400 | 1400 | 331 | 111 | 0 | 1289 | 1400 | 1400 |

- re-derived ok = PNG SHA-256 matches the manifest, `measure()` re-reads the answer from the decoded pixels, and the scorer accepts the key. **1400/1400**.
- rejected at build = candidate scenes the factory threw away because their pixels did not re-derive the answer (sum of `meta.attempt`; run.json says 331).
- tasks.jsonl matches the manifest: ok.

## Independent pixel checker
`scripts/hmi_audit/` imports nothing from scenetruth: it finds tags, tiles, dials and breakers in the PNG itself and answers from that reading alone; it abstains when unsure. Coverage (answered / tasks): alarm_log 0/200, annunciator 38/200, gauge 15/200, lcd 29/200, pid_count 0/200, shift_diff 29/200, trend 0/200.
Disagreements: **0**.

## Mutation tests (the checks are not lenient)
- Wrong key (int + tolerance + 1, another choice, altered string): rejected by re-derivation and scorer in **1400/1400** tasks.
- Flat pixels (image replaced by its median colour, scene graph kept): re-derivation fails in **1400/1400** tasks, so answers are read from pixels, not copied from the scene.

## Model audit (independent of the generator)
- B5 classic families (seed 7, n 400): pixel checker 0 disagreements; claude-opus-5-5 blind + judge on 200 tasks, every miss ruled by hand: no wrong answer key ([reports/truth-audit.md](../reports/truth-audit.md)).
- HMI modules v1 (seed 42, n 1400): claude-opus-5-5 on 140 tasks (20/module), blind agree 136/140, judge yes 139/140, every miss opened and ruled by hand: **140/140 keys correct**, no generator fix.
