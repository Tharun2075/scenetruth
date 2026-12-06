# Validation report

Run: `out/b21-seed42` (seed 42, 1400 tasks). Regenerate: `make validate`.
Per-task rows: [validation.csv](validation.csv). Code: `scenetruth/validate.py`.

## Every task, re-derived
| module | tasks | re-derived ok | rejected at build | checker agree | checker disagree | checker abstain | wrong key rejected | flat pixels rejected |
|---|---|---|---|---|---|---|---|---|
| hmi_alarm_log | 200 | 200 | 26 | 165 | 0 | 35 | 200 | 200 |
| hmi_annunciator | 200 | 200 | 89 | 178 | 0 | 22 | 200 | 200 |
| hmi_gauge | 200 | 200 | 13 | 172 | 0 | 28 | 200 | 200 |
| hmi_lcd | 200 | 200 | 53 | 185 | 0 | 15 | 200 | 200 |
| hmi_pid_count | 200 | 200 | 48 | 193 | 0 | 7 | 200 | 200 |
| hmi_shift_diff | 200 | 200 | 148 | 200 | 0 | 0 | 200 | 200 |
| hmi_trend | 200 | 200 | 128 | 155 | 0 | 45 | 200 | 200 |
| TOTAL | 1400 | 1400 | 505 | 1248 | 0 | 152 | 1400 | 1400 |

- re-derived ok = PNG SHA-256 matches the manifest, `measure()` re-reads the answer from the decoded pixels, and the scorer accepts the key. **1400/1400**.
- rejected at build = candidate scenes the factory threw away because their pixels did not re-derive the answer (sum of `meta.attempt`; run.json says 505).
- tasks.jsonl matches the manifest: ok.

## Independent pixel checker
`scripts/hmi_audit/` imports nothing from scenetruth: it finds tags, tiles, dials and breakers in the PNG itself and answers from that reading alone; it abstains when unsure. Coverage (answered / tasks): alarm_log 165/200, annunciator 178/200, gauge 172/200, lcd 185/200, pid_count 193/200, shift_diff 200/200, trend 155/200.
Disagreements: **0**.

What each checker cannot read yet (it abstains there, never guesses; reasons and counts from the seed-42 audit, scripts/audit_hmi.py):
- alarm_log: a readout tag whose suffix and stem both miss the LIVE VALUES wells (tag-not-in-live 9), wells missed after a smear (wells-missed 4), an unsure ack marker or blank well (3 each); 27 of 200
- annunciator: d>=6 three-panel screens whose panel captions are hidden (9), an unclear lamp colour (cell-colour 8), a deep panel whose border split leaves no whole tile (4); 25 of 200
- gauge: a panel face not recognised as dial, bar or 7-segment after degradation (kind 5), panel layout unclear (2), a 7-segment value unread (1); 8 of 200
- lcd: plate layout unclear (7), digits too faint to fit segments (seg-fit 5), a blank well or a digit that fits no glyph (2 each); 16 of 200
- pid_count: deep sheets (d>=8) where a crossover chain has no readable junction dot, or a crossover valve tag scores under 0.6 (4 of 200)
- shift_diff: none on seed 42 (200/200); would abstain on a tied largest change, an amps line that disagrees with the box colour, or a feeder count other than 10-22 (even) on a deep screen
- trend: a pen hidden under another at the asked minute (hidden, 39); a legend tag unread (1); 41 of 200

## Mutation tests (the checks are not lenient)
- Wrong key (int + tolerance + 1, another choice, altered string): rejected by re-derivation and scorer in **1400/1400** tasks.
- Flat pixels (image replaced by its median colour, scene graph kept): re-derivation fails in **1400/1400** tasks, so answers are read from pixels, not copied from the scene.

## Model audit (independent of the generator)
- Classic families (seed 7, n 400): pixel checker 0 disagreements; claude-opus-5-5 blind + judge on 200 tasks, every miss ruled by hand: no wrong answer key ([reports/truth-audit.md](../reports/truth-audit.md)).
- HMI modules v1 (seed 42, n 1400): claude-opus-5-5 on 140 tasks (20/module), blind agree 136/140, judge yes 139/140, every miss opened and ruled by hand: **140/140 keys correct**, no generator fix.
