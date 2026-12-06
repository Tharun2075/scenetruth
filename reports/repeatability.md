# Repeatability (T4): seed 42, n=1000

Command: `scenetruth make --seed 42 --n 1000` (Mac: `make hashes`; Docker: `make docker-t4`).

| comparison | PNG bytes (sha256) | decoded RGB pixels | question / answer / choices | task ids |
|---|---|---|---|---|
| Mac run 1 vs run 2 vs run 3 | 1000/1000 identical | 1000/1000 | 1000/1000 | 1000/1000 |
| Mac vs Docker (python:3.11.11-slim) | 0/1000 identical | 999/1000 identical | 1000/1000 | 1000/1000 |

Both sides use the same locked libraries (uv.lock): Pillow 13.0.0, numpy 2.4.6, Python 3.11.

## Residual differences, exactly

1. PNG bytes differ on every file, pixels do not. The PNG deflate stream is produced by the
   system zlib (Mac: zlib-ng from the Pillow wheel / Homebrew; Debian: zlib 1.2.13). Same
   pixels, different compressed bytes. This is why every manifest row stores
   `meta.pixel_sha256` (hash of the decoded RGB array) next to `meta.png_sha256`; verification
   across machines compares `pixel_sha256`.
2. One image differs in pixels: `gauge-s42-00059` (320x320), 113 pixels inside the box
   x 166-245, y 163-210 (needle anti-aliasing edge). Its question, answer and choices are
   identical, so the task and its ground truth are unchanged. The cause is float rounding in
   the needle end-point (`math.sin/cos` from the platform libm) landing on a different side of
   a pixel edge in the anti-aliased line raster.
3. Fixed during this wave: the slim image lacked libfribidi, so Pillow's raqm text layout was
   off and text, gauge and grid images were drawn with a different layout engine. The
   Dockerfile now installs `libfribidi0`; before the fix many text, gauge and grid images
   differed in pixels, after it 1 image does.

Verdict: same machine, byte-identical; across Mac/Linux, ground truth identical 1000/1000 and
pixels identical 999/1000; the one residual pixel diff is documented above.

## HMI set v1 (seed 42, n 1400)
`scenetruth make --seed 42 --n 1400` with the 7 HMI modules.
- Mac run 1 vs run 2: 1400/1400 identical (PNG bytes, pixels, question/answer/choices, task ids).
- Mac vs Docker: decoded pixels 1400/1400 and question/answer/choices 1400/1400 identical; PNG bytes
  0/1400 (zlib, as above). Docker test suite at that check: 272 passed, 1 skipped (optional google-genai SDK absent; 273 pass on Mac). Current suite: 286 tests, see README.
