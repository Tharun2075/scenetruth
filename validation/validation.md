# Validation report

Run: `out/b8-seed42` (seed 42, 1400 tasks). Regenerate: `make validate`.
Per-task rows: [validation.csv](validation.csv). Code: `scenetruth/validate.py`.

## Every task, re-derived
| module | tasks | re-derived ok | rejected at build | checker agree | checker disagree | checker abstain | wrong key rejected | flat pixels rejected |
|---|---|---|---|---|---|---|---|---|
| hmi_alarm_log | 200 | 200 | 44 | 164 | 0 | 36 | 200 | 200 |
| hmi_annunciator | 200 | 200 | 30 | 147 | 0 | 53 | 200 | 200 |
| hmi_gauge | 200 | 200 | 3 | 117 | 0 | 83 | 200 | 200 |
| hmi_lcd | 200 | 200 | 15 | 145 | 0 | 55 | 200 | 200 |
| hmi_pid_count | 200 | 200 | 35 | 196 | 0 | 4 | 200 | 200 |
| hmi_shift_diff | 200 | 200 | 118 | 200 | 0 | 0 | 200 | 200 |
| hmi_trend | 200 | 200 | 86 | 143 | 0 | 57 | 200 | 200 |
| TOTAL | 1400 | 1400 | 331 | 1112 | 0 | 288 | 1400 | 1400 |

- re-derived ok = PNG SHA-256 matches the manifest, `measure()` re-reads the answer from the decoded pixels, and the scorer accepts the key. **1400/1400**.
- rejected at build = candidate scenes the factory threw away because their pixels did not re-derive the answer (sum of `meta.attempt`; run.json says 331).
- tasks.jsonl matches the manifest: ok.

## Independent pixel checker
`scripts/hmi_audit/` imports nothing from scenetruth: it finds tags, tiles, dials and breakers in the PNG itself and answers from that reading alone; it abstains when unsure. Coverage (answered / tasks): alarm_log 164/200, annunciator 147/200, gauge 117/200, lcd 145/200, pid_count 196/200, shift_diff 200/200, trend 143/200.
Disagreements: **0**.

What each checker cannot read yet (it abstains there, never guesses):
- alarm_log: LIVE VALUES readout tags cut or not matched to a well under degradation (tag-length 9, tag-not-in-live 6), wells missed after a smear (wells-missed 4); 36 of 200
- annunciator: d>=6 three-panel screens whose tile rows cannot be spaced (deep-row-height 18, gap-in-grid 17) or whose panel captions are hidden (8); an unclear lamp colour (cell-colour 5)
- gauge: a panel face not recognised as dial, bar or 7-segment after degradation (no-face, ~40); dial or bar scale labels unread (~25); target tag unread; ranking margins under 2 units
- lcd: 7-segment wells left blank or too faint to fit segments (empty-well 19, seg-fit 18); well role or plate layout unclear (15)
- pid_count: deep sheets (d>=8) where a crossover chain has no readable junction dot, or a crossover valve tag scores under 0.6 (4 of 200)
- shift_diff: none on seed 42 (200/200); would abstain on a tied largest change, an amps line that disagrees with the box colour, or a feeder count other than 10/12/14 on a deep screen
- trend: a pen hidden under another at the asked minute (hidden, 25); legend swatch count or tag unreadable after degradation

## Mutation tests (the checks are not lenient)
- Wrong key (int + tolerance + 1, another choice, altered string): rejected by re-derivation and scorer in **1400/1400** tasks.
- Flat pixels (image replaced by its median colour, scene graph kept): re-derivation fails in **1400/1400** tasks, so answers are read from pixels, not copied from the scene.

## Model audit (independent of the generator)
- B5 classic families (seed 7, n 400): pixel checker 0 disagreements; claude-opus-5-5 blind + judge on 200 tasks, every miss ruled by hand: no wrong answer key ([reports/truth-audit.md](../reports/truth-audit.md)).
- B7 HMI modules (seed 42, n 1400): claude-opus-5-5 on 140 tasks (20/module), blind agree 136/140, judge yes 139/140, every miss opened and ruled by hand: **140/140 keys correct**, no generator fix.
