# Validation report

Run: `out/b8-seed42` (seed 42, 1400 tasks). Regenerate: `make validate`.
Per-task rows: [validation.csv](validation.csv). Code: `scenetruth/validate.py`.

## Every task, re-derived
| module | tasks | re-derived ok | rejected at build | checker agree | checker disagree | checker abstain | wrong key rejected | flat pixels rejected |
|---|---|---|---|---|---|---|---|---|
| hmi_alarm_log | 200 | 200 | 44 | 98 | 0 | 102 | 200 | 200 |
| hmi_annunciator | 200 | 200 | 30 | 115 | 0 | 85 | 200 | 200 |
| hmi_gauge | 200 | 200 | 3 | 117 | 0 | 83 | 200 | 200 |
| hmi_lcd | 200 | 200 | 15 | 145 | 0 | 55 | 200 | 200 |
| hmi_pid_count | 200 | 200 | 35 | 196 | 0 | 4 | 200 | 200 |
| hmi_shift_diff | 200 | 200 | 118 | 90 | 0 | 110 | 200 | 200 |
| hmi_trend | 200 | 200 | 86 | 143 | 0 | 57 | 200 | 200 |
| TOTAL | 1400 | 1400 | 331 | 904 | 0 | 496 | 1400 | 1400 |

- re-derived ok = PNG SHA-256 matches the manifest, `measure()` re-reads the answer from the decoded pixels, and the scorer accepts the key. **1400/1400**.
- rejected at build = candidate scenes the factory threw away because their pixels did not re-derive the answer (sum of `meta.attempt`; run.json says 331).
- tasks.jsonl matches the manifest: ok.

## Independent pixel checker
`scripts/hmi_audit/` imports nothing from scenetruth: it finds tags, tiles, dials and breakers in the PNG itself and answers from that reading alone; it abstains when unsure. Coverage (answered / tasks): alarm_log 98/200, annunciator 115/200, gauge 117/200, lcd 145/200, pid_count 196/200, shift_diff 90/200, trend 143/200.
Disagreements: **0**.

What each checker cannot read yet (it abstains there, never guesses):
- alarm_log: LIVE VALUES readout tags and 7-segment wells under degradation (tag-length, well-unread, no-wells), lists with a missed row (gap-in-list); value templates abstain most
- annunciator: d>=6 screens with three panels and pop-ups (deep-screen, 75); a tile missed after degradation (gap-in-grid, no-tiles) or an unclear lamp colour (cell-colour)
- gauge: a panel face not recognised as dial, bar or 7-segment after degradation (no-face, ~40); dial or bar scale labels unread (~25); target tag unread; ranking margins under 2 units
- lcd: 7-segment wells left blank or too faint to fit segments (empty-well 19, seg-fit 18); well role or plate layout unclear (15)
- pid_count: deep sheets (d>=8) where a crossover chain has no readable junction dot, or a crossover valve tag scores under 0.6 (4 of 200)
- shift_diff: d>=6 screens (deep-screen, 75); the two shift panels read different tag sets or a tag is unread
- trend: a pen hidden under another at the asked minute (hidden, 25); legend swatch count or tag unreadable after degradation

## Mutation tests (the checks are not lenient)
- Wrong key (int + tolerance + 1, another choice, altered string): rejected by re-derivation and scorer in **1400/1400** tasks.
- Flat pixels (image replaced by its median colour, scene graph kept): re-derivation fails in **1400/1400** tasks, so answers are read from pixels, not copied from the scene.

## Model audit (independent of the generator)
- B5 classic families (seed 7, n 400): pixel checker 0 disagreements; claude-opus-5-5 blind + judge on 200 tasks, every miss ruled by hand: no wrong answer key ([reports/truth-audit.md](../reports/truth-audit.md)).
- B7 HMI modules (seed 42, n 1400): claude-opus-5-5 on 140 tasks (20/module), blind agree 136/140, judge yes 139/140, every miss opened and ruled by hand: **140/140 keys correct**, no generator fix.
