# 009: A faster full edit

- **Status:** waiting for yes (each idea separately)
- **Kind:** proposed by Claude
- **Asked:** 2026-12-15, your question "why is it taking so much time?"
- **Approved:**
- **Spec:** [spec.md](spec.md)

## What it would do
The same edit in less time and with less of your Claude plan. The benchmark's clock:
- transcription: 3 minutes;
- the B-roll search: about 4 hours, plus 1 h 26 min searching again;
- the critic: 55 minutes;
- every small change: often 30-60 minutes.

Six ideas. Say yes to each one you want:

1. **Redo only what changed.** A change at one beat rebuilds only that beat's clips, sounds and pictures, not the
   whole edit.
2. **`export` and `qa` before the final storyboard,** so a problem they find is fixed once, not after your yes.
3. **During an edit, fix only that video's files.** Code changes to EditKaro wait for the wrap-up (your rule: lessons
   at the end).
4. **Check the researchers' links at once.** A dead or wrong link is dropped in seconds, before any download.
5. **One plain YouTube search first** for each place. The deep research runs only where that finds nothing good.
6. **Download 3 clips at a time** instead of one.

## Why
Most of the day went to the B-roll search and to rebuilding everything for small changes. Your Claude plan is
limited, and a long session costs more than several short ones.

## Done when
For each idea you approve: the benchmark's steps timed before and after on a copy of fresh-test (no new edit of it),
with the time saved written in "Result".

## The way back
Each idea gets its own setting (named in the spec).

## Not in this task
Lower quality to save time: nothing here picks a worse clip or skips the critic.

## Result
