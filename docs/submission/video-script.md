# SceneTruth demo video: script (v4 story cut, as narrated)

Final cut: 2:37, 3840x2160, no captions (burned in later). Voice: ElevenLabs Daniel, eleven_multilingual_v2, played at 1.15x speed. The voice says the numbers in words; the cards show digits.

Story: hook, problem, what we built, what we found, why trust it, close. The previous cut is kept in backup-v1/video-script-v3.md.


## 0:00-0:15 · Hook
- Claude Opus read two thousand nine hundred fourteen on a control-room screen as two hundred fourteen.
- Claude Haiku did not notice a gauge sitting inside its red danger zone.
- In a real plant, that is an alarm nobody hears.

## 0:16-0:42 · The problem
- Factories and power-grid control rooms are starting to let AI help operators read their screens.
- Those screens are dials, alarm lists, pipe diagrams and trend charts.
- One misread number can stop a production line, or hide a real danger.
- But nobody can measure how reliable these AI models are on such screens.
- Real screenshots come with no checked answers, and public test sets leak into the models' training data.

## 0:43-1:13 · What we built
- So we built SceneTruth.
- It draws brand-new control-room screens, so the right answer is known before any model looks.
- Then it checks every answer against the picture itself.
- Any answer it cannot prove is thrown away: five hundred and five of nineteen hundred and five, before any model saw them.
- And it turns the difficulty up in fourteen steps, from one clean dial at level one to a crowded, noisy screen with glare at level fourteen.

## 1:14-1:59 · What we found
- We tested twelve AI models on fourteen hundred verified questions.
- On levels one to ten, Opus and Sonnet both score above ninety percent.
- On levels eleven to fourteen, Opus falls to seventy-eight percent, Sonnet to sixty-seven, and Haiku to forty-two.
- Open models fall further: Kimi K two point five to twenty-eight percent, Qwen three V L to nine percent.
- A text-only model that never sees the screen scores twelve percent, about what guessing gets.
- And we can see exactly where each model breaks: Haiku on dials at level eight, Sonnet holds every screen type until level eleven, and even Opus breaks on alarm panels at level thirteen.

## 2:00-2:29 · Why trust it, why it matters
- Why trust these numbers?
- Anyone can rerun the whole test with one command, offline, and get the same pixels and the same answers.
- Every answer is checked four ways, and an independent checker agrees on all twelve hundred and forty-eight answers it can judge, stays silent on the rest, and has zero disagreements.
- So AI labs, and testing firms like Innodata, can see where each model stops being reliable, before a plant depends on it.

## 2:29-2:36 · Close
- SceneTruth: from a misread number to proof anyone can rerun.

Spoken characters: about 2,630 new from ElevenLabs, plus three lines reused from an earlier cut.
