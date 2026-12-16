# 005: An action without words stays

- **Status:** waiting for yes
- **Kind:** default (for every creator)
- **Asked:** 2026-12-15, your review of the benchmark re-edit, lesson j
- **Approved:**
- **Spec:** [spec.md](spec.md)

## What you want
When you stop talking but something happens on screen (you walk out of the frame, hold something up, react), the
takes list shows it as an **ACTION**, with a picture, so it can be kept. After the goodbye, an action that ends the
video stays, instead of being trimmed as silence. So does an action followed by more of your words.

## Why
In the re-edit, your walk-out at the end was cut as a silent tail. You put it back by hand (raw 671.845-674.5, kept
with `keep_pauses`).

## Done when
- `takes` on a copy of fresh-test lists the end walk-out as an ACTION with a picture, and the cut keeps it by
  default.
- A long pause where nothing changes on screen is still trimmed as today.
- Tests use made-up pictures and times. `python run.py test --full` passes.

## The way back
settings.json `"keep_action": false`: pauses are trimmed as before, whatever happens on screen.

## Not in this task
Effects on gestures (1.6.0 already does those).

## Result
