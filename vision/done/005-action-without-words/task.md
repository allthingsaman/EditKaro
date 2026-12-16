# 005: An action without words stays

- **Status:** done
- **Kind:** default (for every creator)
- **Asked:** 2026-12-15, your review of the benchmark re-edit, lesson j
- **Approved:** 2026-12-16, his words: "go ahead and build that ... any doubt you have, you can just go with your recommended step, and at the end ... say me that I have take this decision on your behalf"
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

2026-12-16, commit f4d251f (code, setting, tests, docs), then the move to done. Fast tests: 645 pass (2 skipped; 13 new
in `tests/test_actions.py`). Checked on a copy of the benchmark re-edit (small files only; the raw video read in place
by ffmpeg, 2 tiny pictures a second of the pauses only, about a minute; `keep_pauses` entry [671.845, 674.5] taken out of
the copy; deleted after; the finished edit was not touched).

**Found:** the end walk-out is listed as an ACTION with a picture (raw 671.64-674.35, kept by default as it comes after
the goodbye), and `cut` on the copy keeps it by itself: the same stretch he kept by hand (the cut piece ends at 674.35;
the silence after it is trimmed as before).

**The other ACTION entries (false alarms): 3 in 11.8 minutes.**
- 664.88-669.59 (after the goodbye, kept by default, words follow it): him reaching for the camera, then he goes on
  talking. Likely a false alarm for the viewer (5 s kept): answer `"trim_actions": ["A2"]`.
- 677.55-685.35 (later in the same long silence): listed, not kept (only the first move of a silence stays by itself).
- 229.76-233.96 (middle of the talk): leaning to the camera; listed, not kept.
No other pause of the 37 long ones (2 s or more) was an action. A first try at 4 % of the picture found 35 of 37 (he
moves his head and body while he thinks); the real ones scored 55-80 %, the next highest 24 %: the line is a third.

**Different from the spec** (details in spec.md, "Changes while building"): no face data (it does not exist when
`takes` runs), only pictures of the pauses; the cut keeps only the action, not the whole silence; pauses of 2 s, not
1.5 s; the default keep is done in `cut`, not by writing `keep_pauses` into cut.json.

