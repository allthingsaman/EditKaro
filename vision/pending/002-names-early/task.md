# 002: Names checked early, every name gets a picture

- **Status:** waiting for yes
- **Kind:** default (for every creator)
- **Asked:** 2026-12-15, your review of the benchmark re-edit, lessons e and f
- **Approved:**
- **Spec:** [spec.md](spec.md)

## What you want
- **e.** The check of the words as viewers will read them (names, capital letters, numbers, spellings) comes right
  after the takes list, before anything is built on the words. Today it comes at the end, after Resolve's copy is
  ready.
- **f.** Every person or character named in the video has a picture. `broll --check` says so plainly when a name has
  no picture planned.

## Why
- In the re-edit, the wrong words were fixed at the very end (34 fixes). Each one broke the places where the B-roll
  and polish plans point at his words, and those had to be repaired by hand.
- Your list of wrong words and capitals (row W1 in `output/fresh-test/compare/compare.html`) would have been
  10 minutes at the start instead.
- One named character had no picture at all (row B2).

## Done when
- After `takes`, EditKaro prints the names-and-numbers list (each with its time). It is fixed with `fixword` before
  the plan, so the B-roll and polish plans never point at a word that changes later.
- `broll --check` on a copy of fresh-test, with that character's place taken out of the plan, prints a NOTE naming
  the character.
- Tests use made-up Ramayan names. `python run.py test --full` passes.

## The way back
- settings.json `"names_check": "end"` moves the check back to the end.
- The NOTE in f is a hint, never a stop (warn, never block).

## Not in this task
Making the B-roll search find that picture: task 003 and the planner's own rules.

## Result
