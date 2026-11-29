# Industry mapping: what each SceneTruth module stands for in a control room

SceneTruth's seven HMI modules are synthetic copies of screens that operators read every shift in
process plants (oil and gas, chemicals, power, water). This page maps each module to the operator task
it stands for, to the industry standard that governs that kind of screen, and to what goes wrong when a
vision model misreads it. It makes no cost or ROI claims, and it quotes no standard text; standards are
cited by title only.

Standards referred to (titles only):

- **ANSI/ISA-101.01-2015**, *Human Machine Interfaces for Process Automation Systems* (HMI design and
  display hierarchy).
- **ANSI/ISA-18.2-2016**, *Management of Alarm Systems for the Process Industries* (alarm lifecycle;
  IEC 62682 is the international counterpart).
- **ANSI/ISA-5.1**, *Instrumentation Symbols and Identification* (tag letters such as FT, PT, TT and
  P&ID symbols).
- **IEC 61511**, *Functional safety: Safety instrumented systems for the process industry sector*
  (referred to only for what this data must NOT be used for).

## Module map

Verdicts come from [reports/SAFE-MODEL-MATRIX.md](../reports/SAFE-MODEL-MATRIX.md) (Wilson 95% lower
bound; seed-42 run, 200 tasks per module for the three API models). Example misreads come from
[reports/FAILURE-CASEBOOK.md](../reports/FAILURE-CASEBOOK.md).

| module | control-room task it stands for | standard area | consequence of a misread | best verdict in matrix |
|---|---|---|---|---|
| alarm_log | Reading the alarm summary: which tag alarmed last, which alarms are still unacknowledged, which priority | ISA-18.2 (alarm states, priority, acknowledgement); ISA-5.1 (tag names) | Wrong tag or wrong unacknowledged count sends the operator to the wrong unit, or leaves a standing alarm unanswered | UNSAFE for every model (Opus 82.00%) |
| annunciator | Scanning an alarm tile panel for which points are in ALARM vs WARN | ISA-18.2 (alarm priority and state); ISA-101 (colour use for alarm states) | A missed red tile hides an active alarm; a WARN read as ALARM triggers a needless response | SAFE (Opus, Sonnet, Haiku) |
| gauge | Reading dials, bargraphs and 7-segment values and the headroom to a HI limit | ISA-101 (analog indication, alarm limits shown on displays) | Wrong headroom to a HI limit: the operator believes there is margin when there is not, or acts early | HUMAN-IN-THE-LOOP (Opus, Sonnet); UNSAFE (Haiku) |
| lcd | Reading PID loop faceplates: PV, SP, OUT and AUT/MAN/CAS mode | ISA-101 (faceplates); ISA-5.1 (loop tags) | A loop read as AUTO while in MAN means nobody is controlling it; a wrong PV-SP deviation hides a drifting loop | SAFE (Opus, Sonnet, Haiku) |
| pid_count | Tracing a P&ID line-up: which valves are OPEN, CLOSED or FAULT, what is isolated if a valve closes | ISA-5.1 (P&ID symbols); ISA-101 (equipment state colours) | Wrong isolation answer during lock-out or a line change: a vessel thought isolated is still fed, or vice versa | HUMAN-IN-THE-LOOP (Opus, Sonnet); UNSAFE (Haiku) |
| shift_diff | Shift handover: what changed on a switchgear one-line between two shifts | ISA-101 (state indication); handover practice | A breaker change missed at handover leaves the incoming shift with a wrong picture of the plant | SAFE (Opus, Sonnet, Haiku) |
| trend | Reading a trend: value at a time, which pen crossed the HI line first, how long above limit | ISA-101 (trend displays); ISA-18.2 (alarm limits) | Wrong time or order of a HI excursion misleads incident review and the next corrective action | SAFE (Opus, Sonnet); HUMAN-IN-THE-LOOP (Haiku) |

The consequences in the table describe the kind of error, not a measured incident. The matrix decides
how far a model can be trusted on each screen type; the casebook shows real stored misreads, for
example Haiku reading PC-482 as 388 instead of 488 on a faceplate.

## How a plant team would use this

1. Pick the screen types the assistant will read, and look up their row in the matrix.
2. SAFE: candidate for unattended reading, still subject to the gap section below.
   HUMAN-IN-THE-LOOP: the model drafts, an operator confirms every read.
   UNSAFE: do not deploy on that screen type.
3. Re-run SceneTruth (`make validate`, `make report`) for each new model version; the verdict belongs
   to one model version and one prompt.

## Synthetic-to-real gap

SceneTruth's screens are generated, so a good score here is necessary, not sufficient, for plant use.
Known gaps:

- **Rendering.** Real HMIs come from vendor DCS/SCADA packages with their own fonts, symbols, colour
  palettes and layouts; ours follow common ISA-101 style but match no vendor.
- **Capture.** Real reads may come from screenshots, remote-desktop streams or phone photos of a
  console (moire, glare, angle, compression). The generator adds some glare and scanline texture, not
  camera geometry.
- **Context.** Operators read screens with process knowledge, alarm history and other displays. Each
  SceneTruth question is answered from one image alone.
- **Distribution.** Scene parameters and question templates are ours; a plant's real mix of screens and
  questions will differ. Verdicts pool levels 1-10.
- **Leakage.** The blind text-only baseline finds that some pid_count, gauge and annunciator questions
  can be partly guessed without the image ([validation/blind-baseline.md](../validation/blind-baseline.md));
  those modules' scores include that prior.

Closing the gap needs a small set of real, de-identified plant screenshots with operator-confirmed
answers, scored the same way; SceneTruth does not include such data.
