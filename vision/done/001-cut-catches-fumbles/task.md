# 001: The cut catches every fumble

- **Status:** done
- **Kind:** default (for every creator)
- **Asked:** 2026-12-15, your review of the benchmark re-edit (project `fresh-test`), lessons a, b, c, d and l
- **Approved:** 2026-12-16, his words: "go ahead and build that ... any doubt you have, you can just go with your recommended step, and at the end ... say me that I have take this decision on your behalf"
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

2026-12-16, commits 43ccd7d (code, setting, tests), dcdb011 (weak joining words, decider, skill, docs, changelog), then
the move to done. Fast tests: 613 pass (2 skipped). Checked on a copy of the benchmark re-edit (small files only, no
video; deleted after); the finished edit was not touched.

**What `takes` found on the copy (rows of `compare.html`):**
- C2 (a start you dropped): found, BROKEN (stops on "se" and a mumble; the new start repeats a word of it).
- C5 (a line said twice in nearly the same words): found, SAID_AGAIN (5 shared words in a row; the later line stays).
- C6 (a phrase said twice): found, FUMBLE "phrase said twice".
- C8 (a start you broke off): found, BROKEN (stops on "ke"; the stopped piece is just the last clause, 4 words).
- C10 (a start you broke off): found, BROKEN (stops on "se", the new start repeats its first word; the piece is 4 words).
- The stray word (raw 210.95): found, FUMBLE "stray word".
- C1 (a half sentence with no pause): **not found.** It stops on "yaar" with no pause and goes on in other words; a rule
  that catches it also fires on about 56 places of this video.
- C9 (the same idea in other words): **not found.** The two lines share only the subject of the whole video, so words
  cannot tell it from the 12 other lines that name it. This is the case for the meaning model (a separate yes).

**False alarms:** the copy went from 19 to 40 groups: 6 targets, 15 more. Of the 15, 13 are real: his own 14-15 Dec
cut removed the same stretch (they are the fumbles the decider found by reading, now listed by code). 2 are false: a
stop on "ka" that was a whole sentence ("... lene ka.", answer: keep both), and the end of his first Wanda recording
(the end of his first recording of the opening passage, C3's region, which he kept). So 2 false alarms in 11.8 minutes, each easy to answer "keep". `takes.txt` grew from
about 2,900 to about 6,500 tokens (more for the decider to read: 21 more groups).
Other recordings: none of his in `output/` (all the other projects are the same video). Run read-only on
ClipKaro's public podcasts (not raw takes, so this only shows noise): a 19.5-minute talk 7 new groups, a 10-minute
talk 6, a 49-minute comedy show with many speakers 61 (interruptions look like broken sentences there), a 1-minute
song 4. Not his kind of recording; on a raw one-take video the count was 1.8 a minute, mostly real.

**l (the cut check):** with the 14 Dec decisions' removal of raw 222.84-229.71 the check stops: `SAID ONCE (start):
extra 3:42.8-3:49.7 removes "<its first two words>" ...`, and it names the words. On the 15 Dec cut (removal starting at
223.33, the two words kept) and on all 52 removals of the copy: 1 stop, the right one, nothing else.

**Different from the spec** (details in spec.md, "Changes while building"): the 2 words were not "said only there" by
a count over 180 s (the same two words are said 22 s earlier), so the check looks within 20 s and at each word on its own;
the override is `"edge_ok"`, not `"said_once_ok"` (his decisions all carry a said-once reason, which would have
silenced it); the stray word does not need to start the next line; "the" is not a joining word; "ka", "ko", "to",
"toh", "bhi", "yaar" count only with a repeated word; SAID_AGAIN names are not used (no reader.json yet), only runs.
To check: whether `takes.txt` being twice as long is worth it; the 5 words marked `?` in `data/joining_words.txt`.
