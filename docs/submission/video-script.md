# SceneTruth demo video: script (final, as narrated)

Final cut: 2:55, 3840x2160, no captions (burned in later). Voice: ElevenLabs Daniel, eleven_multilingual_v2, played at 1.15x speed. Captions show the text below; the voice says the same words with the numbers spelled out.

0:00-0:02 Logo intro (no voice).

## 0:02-0:21 · s01 · Can a model read a control-room screen?
Visual: problem
- Operators and AI copilots read control-room screens: gauges, alarm logs, piping diagrams and trends.
- SceneTruth is a factory that builds verified screen-reading tasks for vision-language models,
- and finds the level where each model breaks.

## 0:21-0:37 · s02 · Seven control-room modules from one seed
Visual: modules
- Every task starts from a hidden, seeded scene: tags, values, alarm limits and valve states.
- The scene is rendered to pixels in one of seven modules, with themes, clutter and degradation.

## 0:37-0:50 · s03 · One knob per level
Visual: levels
- At level 1: which transmitter shows the highest reading?
- At level 14: count every instrument above its alarm limit, on a crowded screen with glare and noise.

## 0:50-1:16 · s04 · Every kept answer is proven from the pixels
Visual: funnel
- Before a task is kept, its answer is read back from the rendered pixels, not from the scene.
- If the two disagree, the task is thrown out.
- Of 1905 candidates, 505 were rejected at build, before any model saw them.
- Mutation tests, a wrong key or a blank image, were caught 1400 times out of 1400.

## 1:16-1:44 · s05 · Easy levels against hard levels
Visual: acc
- On levels 1 to 10, Opus and Sonnet both score above 90%.
- On levels 11 to 14, Opus falls to 78%, Sonnet to 67% and Haiku to 42%.
- Open models fall further: Kimi K2.5 to 28%, Qwen3-VL to 9%.
- A text-only model that never sees the screen scores 12%.

## 1:44-2:00 · s06 · The level where each model drops below 50%
Visual: breaks
- The break-point report shows where accuracy falls below fifty percent.
- Haiku breaks on gauges at level 8; Sonnet holds every module until level 11.
- Even Opus breaks on annunciators and trends at level 13.

## 2:00-2:11 · s07 · What the models actually got wrong
Visual: fails
- Haiku missed a bar sitting inside its red zone.
- Opus dropped a digit on a seven-segment readout: 2914 became 214.

## 2:11-2:29 · s08 · Checked four ways
Visual: valid
- All 1400 answers were re-derived from the pixels.
- An independent checker agrees on 1248 tasks, with zero disagreements.
- An Opus audit confirmed 140 of 140 sampled answer keys.

## 2:29-2:46 · s09 · One command, same pixels everywhere
Visual: docker
- It runs anywhere: make docker-demo builds the image and runs 20 tasks offline, with no keys.
- Mac and Docker produce identical pixels and answers, and 272 tests pass in Docker.

## 2:46-2:55 · s10 · 
Visual: outro
- SceneTruth: tasks that cannot leak, answers that are proven, and a clear map of where models break.

Spoken characters in final cut: 1868. Six lines from the first draft were cut to fit the 3-minute limit.
