# 001: The cut catches every fumble

- **Status:** waiting for yes
- **Kind:** default (for every creator)
- **Asked:** 2026-12-15, your review of the benchmark re-edit (project `fresh-test`), lessons a, b, c, d and l
- **Approved:**
- **Spec:** [spec.md](spec.md)

## What you want
When you stop a sentence half-way and start again, or say the same thing twice in other words, the cut keeps only the
last one. The re-edit left several of these in, and the critic still gave the cut 10.

- **a. Broken off.** A sentence that stops on a joining word ("se", "ke", "ka", "yaar", "and", ...) and starts again
  within about 10 seconds: the first try goes. Also a one-word false start after a pause, and a restart that repeats
  the start of a clause, not of the whole sentence.
- **b. Said again.** Two lines within about a minute that share a run of words or a name (the same idea said again):
  the last one stays.
- **c.** A phrase of 2-4 words said twice in a row is a stutter: one goes.
- **d.** A stray word, a pause, then a line that starts with that same word: the stray word goes.
- **l.** Removing a take must never take away words said only there (at its start or end): the cut check stops and
  names them.

How to choose: the new one stays (your rule: the last take is the one you accepted). A fumble you call intentional
in the video stays, as today.

## Why
In the re-edit you found fumbles left in at rows C1, C2, C5, C6, C8, C9 and C10 of
`output/fresh-test/compare/compare.html`, plus a stray word (raw 210.95-212.04). One removal took away words said
nowhere else (raw 222.84-223.32): 2 words at the start of a removed 20-word take, which the check let through
because the other 18 were said again.

## Done when
- `takes` on a copy of fresh-test lists C1, C2, C5, C6, C8, C9, C10 and the stray word, each as a group the take
  decider can choose in.
- `cut --check` with the 14 Dec decisions stops at the removal starting at raw 222.84 and names its words.
- The false alarms are counted on fresh-test and on one more of your recordings, and reported: a few, each easy to
  answer "keep". The numbers are not tuned to one video.
- Tests use made-up Ramayan lines. `python run.py test --full` passes.

## The way back
settings.json `"takes_other_words": false` turns a-d off (the finders from before stay). l has no switch: a removal
it stops at can be kept with `"said_once_ok": "<why>"`, as today.

## Not in this task
The critic hearing the cut (task 008). Choosing between two takes by how they sound.

## Result
