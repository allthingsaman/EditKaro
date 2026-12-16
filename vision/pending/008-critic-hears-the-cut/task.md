# 008: The critic hears the cut

- **Status:** waiting for yes
- **Kind:** proposed by Claude
- **Asked:** 2026-12-15 (Claude's idea, after your review of the benchmark re-edit)
- **Approved:**
- **Spec:** [spec.md](spec.md)

## What it would do
The critic gets, as facts from code, every place where the cut kept something that looks like a fumble: a sentence
broken off, the same idea said twice, a phrase stuttered, a stray word. It answers each one, and the cut's score drops
for each it agrees is a fumble.

## Why
The critic gave the cut 10 out of 10, yet you found 7 fumbles left in. The critic looks at pictures and reads the
words, but it never hears the video, and nothing told it where to look.

## Done when
- The critic's input on a copy of fresh-test lists the fumbles you found (once task 001 finds them), each as a fact
  to answer.
- A fumble it confirms takes points off the cut's score.
- `python run.py test --full` passes.

## The way back
settings `"critic_hears_cut": false`.

## Not in this task
Finding the fumbles (task 001: build that first).

## Result
