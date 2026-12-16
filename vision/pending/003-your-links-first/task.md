# 003: Your links first

- **Status:** waiting for yes
- **Kind:** default (for every creator)
- **Asked:** 2026-12-15, your review of the benchmark re-edit, lesson k
- **Approved:**
- **Spec:** [spec.md](spec.md)

## What you want
The links you give (character-specific references you find with effort) are always looked at first, for every place
that shows that person. A link you add later reaches every place of that person too, and those places are searched
again.

## Why
In the re-edit, two people's links you gave were not used: one was pushed out of the 4 clips the judge looks at, and
one was added after the planner ran, so no place ever got it (your 15 Dec asks in
`output/fresh-test/studio/corrections.jsonl`).

## Done when
- Each of your links is in the judge's first 4 candidates for every place of that person. The judge can still say
  your link doesn't show the moment (then the next one), but it always sees it.
- A link added to project.json `references` after the search reaches every place of that person, and `broll` searches
  those places again.
- Tests use made-up Ramayan names and links. `python run.py test --full` passes.

## The way back
Nothing to switch: your links were always meant to come first. The way back is the previous commit.

## Not in this task
Which clip the judge picks from your link (task 006 carries your taste to the judge).

## Result
