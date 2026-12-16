# 006: Your preferences reach every helper

- **Status:** waiting for yes
- **Kind:** preference (yours, in CLAUDE.local.md), plus a fix so every helper reads them
- **Asked:** 2026-12-15, your review of the benchmark re-edit, lessons m and n
- **Approved:**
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
