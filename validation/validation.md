# Validation report

Run: `out/b8-seed42` (seed 42, 1400 tasks). Regenerate: `make validate`.
Per-task rows: [validation.csv](validation.csv). Code: `scenetruth/validate.py`.

## Every task, re-derived
| module | tasks | re-derived ok | rejected at build | checker agree | checker disagree | checker abstain | wrong key rejected | flat pixels rejected |
|---|---|---|---|---|---|---|---|---|
| hmi_alarm_log | 200 | 200 | 44 | 173 | 0 | 27 | 200 | 200 |
| hmi_annunciator | 200 | 200 | 30 | 175 | 0 | 25 | 200 | 200 |
| hmi_gauge | 200 | 200 | 3 | 192 | 0 | 8 | 200 | 200 |
| hmi_lcd | 200 | 200 | 15 | 184 | 0 | 16 | 200 | 200 |
| hmi_pid_count | 200 | 200 | 35 | 196 | 0 | 4 | 200 | 200 |
| hmi_shift_diff | 200 | 200 | 118 | 200 | 0 | 0 | 200 | 200 |
| hmi_trend | 200 | 200 | 86 | 159 | 0 | 41 | 200 | 200 |
| TOTAL | 1400 | 1400 | 331 | 1279 | 0 | 121 | 1400 | 1400 |

- re-derived ok = PNG SHA-256 matches the manifest, `measure()` re-reads the answer from the decoded pixels, and the scorer accepts the key. **1400/1400**.
- rejected at build = candidate scenes the factory threw away because their pixels did not re-derive the answer (sum of `meta.attempt`; run.json says 331).
- tasks.jsonl matches the manifest: ok.

## Independent pixel checker
`scripts/hmi_audit/` imports nothing from scenetruth: it finds tags, tiles, dials and breakers in the PNG itself and answers from that reading alone; it abstains when unsure. Coverage (answered / tasks): alarm_log 173/200, annunciator 175/200, gauge 192/200, lcd 184/200, pid_count 196/200, shift_diff 200/200, trend 159/200.
Disagreements: **0**.

What each checker cannot read yet (it abstains there, never guesses):
- alarm_log: a readout tag whose suffix and stem both miss the LIVE VALUES wells (tag-not-in-live 9), wells missed after a smear (wells-missed 4), an unsure ack marker or blank well (3 each); 27 of 200
- annunciator: d>=6 three-panel screens whose panel captions are hidden (9), an unclear lamp colour (cell-colour 8), a deep panel whose border split leaves no whole tile (4); 25 of 200
- gauge: a panel face not recognised as dial, bar or 7-segment after degradation (kind 5), panel layout unclear (2), a 7-segment value unread (1); 8 of 200
- lcd: plate layout unclear (7), digits too faint to fit segments (seg-fit 5), a blank well or a digit that fits no glyph (2 each); 16 of 200
- pid_count: deep sheets (d>=8) where a crossover chain has no readable junction dot, or a crossover valve tag scores under 0.6 (4 of 200)
- shift_diff: none on seed 42 (200/200); would abstain on a tied largest change, an amps line that disagrees with the box colour, or a feeder count other than 10/12/14 on a deep screen
- trend: a pen hidden under another at the asked minute (hidden, 39); a legend tag unread (1); 41 of 200

## Mutation tests (the checks are not lenient)
- Wrong key (int + tolerance + 1, another choice, altered string): rejected by re-derivation and scorer in **1400/1400** tasks.
- Flat pixels (image replaced by its median colour, scene graph kept): re-derivation fails in **1400/1400** tasks, so answers are read from pixels, not copied from the scene.

## Model audit (independent of the generator)
- B5 classic families (seed 7, n 400): pixel checker 0 disagreements; claude-opus-5-5 blind + judge on 200 tasks, every miss ruled by hand: no wrong answer key ([reports/truth-audit.md](../reports/truth-audit.md)).
- B7 HMI modules (seed 42, n 1400): claude-opus-5-5 on 140 tasks (20/module), blind agree 136/140, judge yes 139/140, every miss opened and ruled by hand: **140/140 keys correct**, no generator fix.
