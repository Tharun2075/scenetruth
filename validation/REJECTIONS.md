# Rejections: why 505 scenes never became tasks

Source: `out/b21-seed42/tasks.jsonl` (1400 kept tasks; `meta.attempt` = rejects before each kept scene) and `out/b21-seed42/run.json`. Regenerate: `python scripts/rejections.py`.

The factory keeps a scene only when every candidate question's answer, recomputed from the decoded PNG pixels, agrees with the scene graph. A failed scene is thrown away whole and the next attempt seed is drawn; answers are never patched. Each attempt seed is deterministic, so this page replays every rejected attempt and records which gate stopped it.

Replayed rejects: **505** (run.json reports `{"rejected_candidates": 505}`).

## By reason

| reason | count |
|---|---:|
| measure failed | 324 |
| generator: crossing count unclear | 41 |
| generator: too few breakers closed in both shifts | 32 |
| generator: unit filter too thin | 30 |
| generator: too few switched breakers | 29 |
| re-derive disagree | 29 |
| generator: too few unambiguous deep trend questions | 8 |
| generator: too few hard alarm questions | 6 |
| generator: crowded count target | 3 |
| generator: unack count target | 1 |
| generator: PV out of display range | 1 |
| generator: too few answerable questions | 1 |

- **measure failed**: the pixel reader declined to read the rendered PNG with confidence (a glyph whose best template match is weak or close to the runner-up, a half-lit 7-segment digit, glare or scanline texture, a panel it cannot line up). The scene is dropped rather than guessed.
- **generator**: the generator refused the scene before rendering because it could not plant enough unambiguous questions (message verbatim from `Reject`).
- **re-derive disagree**: the scene rendered and was read, but at least one question's pixel answer differed from the scene-graph answer, so the whole scene was dropped.

## Module x reason

| module | reason | count |
|---|---|---:|
| alarm_log | measure failed | 20 |
| alarm_log | generator: too few hard alarm questions | 6 |
| annunciator | measure failed | 88 |
| annunciator | generator: unack count target | 1 |
| gauge | measure failed | 13 |
| lcd | generator: unit filter too thin | 30 |
| lcd | measure failed | 21 |
| lcd | generator: PV out of display range | 1 |
| lcd | generator: too few answerable questions | 1 |
| pid_count | measure failed | 48 |
| shift_diff | measure failed | 87 |
| shift_diff | generator: too few breakers closed in both shifts | 32 |
| shift_diff | generator: too few switched breakers | 29 |
| trend | measure failed | 47 |
| trend | generator: crossing count unclear | 41 |
| trend | re-derive disagree | 29 |
| trend | generator: too few unambiguous deep trend questions | 8 |
| trend | generator: crowded count target | 3 |

## Re-derive disagreements by question template

A scene counts once per template that disagreed.

| module | template | scenes |
|---|---|---:|
| trend | hi_excursions | 10 |
| trend | total_crossings | 5 |
| trend | peak_time | 4 |
| trend | crowded_crossings | 3 |
| trend | rank_at | 3 |
| trend | minutes_above | 2 |
| trend | highest_at | 2 |
| trend | count_above_at | 2 |
| trend | first_to_cross | 1 |
| trend | value_at_peak | 1 |

## Answer-key audit: the blind misses

Source: `out/b7-seed42/audit/model-merged.json` (140 audited tasks of the first HMI build, seed 42, claude-opus-5-5 answering blind without our key, then judging our key against the image; summary in [reports/truth-audit.md](../reports/truth-audit.md)). A blind miss is a task where the blind answer does not match our key under the audit's own rule. Blind misses: **4**.

### hmi_annunciator-s42-00388 (exactly_one_lit)

![hmi_annunciator-s42-00388](rejections/hmi_annunciator-s42-00388.png)

- Question: Line the three annunciator panels up by row and column position. At how many positions is the tile lit (ALARM or WARN) on exactly one of the three panels?
- Our key: `6`
- Blind reply (last 200 chars): `y hidden by the ACK PENDING popup. The visible edges are yellow, so I read it as`
- Judge on our key: `yes Lining the panels up gives six positions lit on exactly one panel: B (2,3), C (3,2), C (3,3), C (4,1), C (5,2) and B (6,1), reading the two partly covered tiles from their visible edges (A (3,2) n`

### hmi_pid_count-s42-00135 (fed_despite_blocked_line)

![hmi_pid_count-s42-00135](rejections/hmi_pid_count-s42-00135.png)

- Question: How many destination vessels receive flow from pump P-134 even though their own horizontal line has at least one CLOSED or FAULT valve? Flow passes only OPEN valves; crossover lines count. A crossover that hops over a line (semicircle bump) does NOT connect to it; a dot marks a real junction.
- Our key: `2`
- Blind reply (last 200 chars): `eam of it, so no flow arrives. - **TK-590B:** XV-464A is CLOSED and XV-767 is FA`
- Judge on our key: `yes Only RX-306 (fed through open XV-287 past closed XV-639A) and DR-820 (fed through open XV-416 past closed XV-287A and faulted XV-645) qualify, while VS-274, TK-590B and RX-401 stay blocked.`

### hmi_pid_count-s42-00268 (open_valves_cut_off)

![hmi_pid_count-s42-00268](rejections/hmi_pid_count-s42-00268.png)

- Question: How many valves shown OPEN (line and crossover valves) are cut off from pump P-217, i.e. flow cannot reach either side of them? Flow passes only OPEN valves; crossover lines count. A crossover that hops over a line (semicircle bump) does NOT connect to it; a dot marks a real junction.
- Our key: `6`
- Blind reply (last 200 chars): `(empty)`
- Judge on our key: `yes Tracing open paths from the pump reaches only XV-654C, XV-868B, XV-795, XV-933A, XV-933B, XV-870, XV-260 and XV-133B. That leaves exactly 6 open valves cut off: XV-905B, XV-649C, XV-170A, XV-572, `

### hmi_pid_count-s42-00401 (min_valves_to_open)

![hmi_pid_count-s42-00401](rejections/hmi_pid_count-s42-00401.png)

- Question: What is the smallest number of CLOSED valves that would have to be opened so that flow from pump P-323 reaches TK-842? FAULT valves never pass flow. Flow passes only OPEN valves; crossover lines count. A crossover that hops over a line (semicircle bump) does NOT connect to it; a dot marks a real junction.
- Our key: `2`
- Blind reply (last 200 chars): `(empty)`
- Judge on our key: `yes The minimum is 2: XV-276 must always be opened because it is the only valve into TK-842, and opening XV-780A then lets flow go along row 1, down through XV-365B, across XV-256 and up XV-403B to re`

**Ruling.** In all blind misses above, the blind reply was cut off before an answer or was empty, so no answer could be parsed; none gave a different answer. The judge, shown the image and our key, accepted the key in every one. These are reply-format failures, not wrong keys; no key was changed.

## Judge 'no' votes

- hmi_gauge-s42-00252: our key `103`, blind `105` (agrees within tolerance 7); judge: `no The needle reads about 30 M3/H against a HI limit of 150, so the margin is about 120, not 103.`

**Ruling (checked by eye on the image).** FT-412's needle sits just below the 30 mark (about 27) and the red HI band starts at about 130, well before the 150 scale end; 130 - 27 is about 103. Our pixel re-derivation and the blind read (105) agree; the judge took the scale end (150) as the limit. Key kept.

![hmi_gauge-s42-00252](rejections/hmi_gauge-s42-00252.png)

