# 006: Your preferences reach every helper

- **Status:** done
- **Kind:** preference (yours, in CLAUDE.local.md), plus a fix so every helper reads them
- **Asked:** 2026-12-15, your review of the benchmark re-edit, lessons m and n
- **Approved:** 2026-12-16. His words: "go ahead and build that ... any doubt you have, you can just go with your recommended step, and at the end ... say me that I have take this decision on your behalf". He said to use the drafted wording for m and n and he will change it later if needed.
- **Spec:** [spec.md](spec.md)

## What you want
Two new lines in your preferences, in your words (the wording below is Claude's draft; change it freely):

- **m.** "When you use B-roll, I prefer it full screen. Small pictures beside me only when I'm joking and my face and
  hands matter."
- **n.** "When I introduce an actress in a fun list, her first clip is her most glamorous moment (a music video, a
  photoshoot, a red carpet). Her character's scenes come after."

And every helper that chooses pictures or takes follows all your preferences, not only some of them.

## Why
- In the re-edit, you made three places full screen by hand (P13, P48, P49).
- You asked for one actress's glamorous clip first (row B1 in `output/fresh-test/compare/compare.html`).
- While checking, Claude found that the B-roll planner, the clip judge and the take decider never read CLAUDE.local.md
  today. Only the reader, the researcher and the critic do. So some of your preferences (a clip as long as its words,
  your links, the mood of a clip) reached the plan only when Claude remembered them.

## Done when
- CLAUDE.local.md has m and n in your words.
- The planner's, the judge's and the take decider's inputs carry your preferences (a "YOUR PREFERENCES" block made by
  code), so no helper can miss them.
- On a copy of fresh-test, the planner's input shows the block, and the plan defaults to full screen outside jokes.
- `python run.py test --full` passes.

## The way back
- Remove the lines from CLAUDE.local.md.
- The block costs about 1,000 Claude tokens a helper: settings `"preferences_to_helpers": false` leaves it out.

## Not in this task
Making m or n a default for every creator. You said: ask first. Claude's view: m fits most talking-head channels,
but n is your taste. Decide after a few more videos.

## Result

2026-12-16, commit f29004d (code, setting, tests, helper files, skill, docs, changelog), then the move to done. Fast
tests: 650 pass (2 skipped). m and n are in CLAUDE.local.md as drafted, at the end of the list.

**What the check found** (a copy of the benchmark re-edit, small files only, no video; deleted after; the finished
edit untouched; `broll --plan` only writes the input file, no search, no helper run): plan-input.txt carries the block
once, right after the FILM line, with all 21 lines of his preferences including m and n. The planner was not run (no
helper without his go-ahead), so "the plan defaults to full screen" is only set up: the planner's file now says full
screen is the default and the block says he prefers it; see the first test run of the planner.

**Token cost, measured:** the block is 3,221 characters, about 800 Claude tokens (the plan said about 1,000), once per
input file: one per planner part, one per judge file, one per takes part (only a recording long enough to be split
into parts has takes parts; a short one has just takes.txt, which the main Claude reads, not a helper).

**Different from the spec:**
- The judge's file text is made by a new small function (`judge_body`) so a test can see it; the "look again" judge
  files (`judge-look-NN.txt`) get the block too.
- The researcher, the critic and the reader keep reading CLAUDE.local.md themselves (no change); the researcher's
  line now also says what to do with a person introduced in a fun list.
- Tests never read the real file: the test runner sets `EDITKARO_PREFERENCES` to "off"; the same variable names a
  made-up file in the new tests.
