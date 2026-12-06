# SceneTruth: technical notes

## Design decisions

- **Scene graph first, pixels second, answer last.** Each module samples a scene (tags, values, states,
  layout) from a seeded RNG, renders it with Pillow, then re-derives the answer from the rendered PIXELS
  (`read_mono` cell OCR against the bundled font's own glyphs, `read_7seg` segment sampling, colour and
  geometry reads). Layout geometry may come from the scene; values, states and tags never do. A candidate
  whose pixel answer differs from the scene answer is thrown away (505 of 1905 candidates in the canonical seed-42 set `out/b21-seed42`).
- **A second, independent checker** (`scripts/hmi_audit/`) never imports `scenetruth`. It finds widgets by
  colour and shape, reads text by its own template matching, and abstains when unsure. Result:
  1248 agree / 0 disagree / 152 abstain on all 7 modules (abstain: trend 45, alarm_log 35, gauge 28, annunciator 22, lcd 15, pid_count 7, shift_diff 0). All counts: `reports/numbers.json`.
- **Mutation tests** in `make validate`: every task's key is corrupted (int + tol + 1, another choice, an
  altered string) and every image is flattened; the scorer must reject all of them (1400/1400 each).
- **Determinism:** one seed -> identical PNG bytes, pixels and Q/A on the same machine (3 parallel builds);
  across Mac and Docker the pixels and Q/A match, PNG bytes differ only by the system zlib.
- **Difficulty = composition of axes**, not one knob: a level raises routing depth, clutter and
  degradation together, and the top levels add temporal and cross-panel questions.
- **Scoring:** exact match for tags and states, numeric tolerance per template for read values.

## Assumptions

- A correct reading of the rendered screen is the ground truth; we do not model what a human operator
  would "usually" mean. Questions name tags exactly as drawn.
- Models get the image plus the question and an answer-format hint, temperature 0, one try.
- Screens follow ISA-101 conventions (grey chassis, red = alarm / closed breaker, green = normal / open).

## Variation axes (see `reports/variation.md`)

| axis | values |
|---|---|
| module | alarm_log, annunciator, gauge, lcd, pid_count, shift_diff, trend |
| encoding | text, digits, colour, colour+text, colour+digits, 7seg, bar, dial, mixed |
| routing depth | 1, 2, 3, 4-6, 7-12, 13+ hops from question to answer |
| clutter | 0-3, 4-7, 8+ distractor widgets |
| degradation | 0-5 (scanlines, glare, contrast loss, downsample, noise) |
| temporal | trend history and shift A -> B comparisons |
| cross-panel multi-hop | answer needs two panels |
| theme | dark (#1E242B) and light grey |

## Model choices

12 models in the final eval on `out/b21-seed42` (table: `results/final-summary.md`):
- Claude Opus 5.5 (700-task weighted sample), Sonnet 5.5 and Haiku 5.5 (all 1400) via the Anthropic API.
- Amazon Bedrock: Kimi K2.5, Qwen3-VL 235B, Mistral Large 3, Gemma 3 27B (all 1400 each).
- Gemini 3.8 Flash and Gemini 3.1 Pro preview via Vertex AI (PARTIAL: stopped at the spend cap).
- Gemma 4 31B (4-bit, mlx, PARTIAL) and Qwen2.5-VL-3B-Instruct (4-bit, mlx, all 1400) run locally, offline.
- gpt-oss-120b as a TEXT-ONLY baseline (no image, same 700 tasks as Opus).
- A seeded random baseline answers from the task's choice set or answer type (the keyless demo); it is not one of the 12.
- Model weights are never bundled. Users download them under each model's own terms
  (check the model card; some small Qwen checkpoints carry a research-only licence).

## Reused components and licences (full scan: `validation/licences.md`, no GPL/AGPL)

| part | reused | licence |
|---|---|---|
| drawing, PNG | Pillow | MIT-CMU |
| arrays | NumPy | BSD-3-Clause |
| charts | Matplotlib | PSF-style (matplotlib licence) |
| connected components, stats | SciPy | BSD-3-Clause |
| perceptual hash (duplicate check) | ImageHash, PyWavelets | BSD-2-Clause, MIT |
| CLI | Typer | MIT |
| local models | mlx, mlx-vlm (optional, not a package dependency) | MIT |
| fonts | DejaVu Sans, DejaVu Sans Mono | Bitstream Vera licence, `scenetruth/assets/LICENSE_DEJAVU` |
| tests | pytest | MIT |

## Home-made parts and the replacement we rejected

| part | rejected replacement | why |
|---|---|---|
| glyph template OCR (`read_mono`, `hmi_audit/core`) | Tesseract / EasyOCR | heavy native or torch deps; less exact than matching the known font cell by cell |
| needle ray scan (`hmi_audit/gauge`) | OpenCV Hough lines | extra dependency; the dial geometry is known, so a ray scan is simpler and abstains cleanly |
| connected components (`hmi_audit/core.components`) | scipy.ndimage.label | kept own flood fill to keep the checker numpy-only and independent |
| one-sided Fisher test (`scripts/difficulty_curve.py`) | scipy.stats.fisher_exact | ours is 4 lines of exact hypergeometric tail; scipy would give the same p |

## Manual changes

Manual changes: none to answers. No answer key was edited by hand; every change to the set came from a
generator change and a full rebuild.

## Colours (brand lock)

Charts and report figures take every colour from `brand-tokens/` (`chart-palette.json`: one fixed colour
per model; `tokens.json`: light-theme surface/ink/accent), locked by `BRAND.lock`. `brand-check` runs with
`--exclude scenetruth/families --exclude scripts/hmi_audit` (plus `out`, `.venv`, `tests`) on purpose:
those folders draw the simulated plant screens that are the task content (alarm reds, gauge faces, LCD
greens, shared background in `families/_scene.py`, audit palette in `hmi_audit/shapes_spec.py`). Those
pixel values are part of the answer keys, so they must not follow the brand palette.
