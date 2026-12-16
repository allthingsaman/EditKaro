# 004: The hook and the graphics in it

- **Status:** done
- **Kind:** default (for every creator)
- **Asked:** 2026-12-15, your review of the benchmark re-edit, lessons g, h and i
- **Approved:** 2026-12-16, his words: "go ahead and build that ... any doubt you have, you can just go with your recommended step, and at the end ... say me that I have take this decision on your behalf"
- **Spec:** [spec.md](spec.md)

## What you want
- **g. A hook that ends well.** `brief --check` warns when the cold open ends on a filler or a sentence broken off.
  When you say "keep the fumble" at the end of a hook, you mean the mumble right after its last words (the tail): it
  stays in the hook.
- **h. No list graphics in the hook.** A rank (#4), a divider, a topic tag, and the like and subscribe buttons stay
  out of the cold open by default. They belong to the video's real place, not to the teaser.
- **i. Words behind your head stacked.** The words that sit behind your head show 2-3 words a line, one above the
  other, by default.

## Why
- In the re-edit, the hook needed your fix to end on the right word plus the mumble after it (row H1 in
  `output/fresh-test/compare/compare.html`).
- A #4 rank card showed inside the hook, so you had to add `"hook": false`.
- You stacked the words behind your head by hand (`"stack": true`).
- Both switches were added on 15 Dec (commits 30664da and 5377481). This task makes them the default.

## Done when
- `brief --check`, on a plan whose cold open ends on a filler or a broken-off line, prints a WARN that names the line
  and suggests the line to end on.
- A rank, divider, topic, like or subscribe graphic is left out of the hook unless it says `"hook": true`.
- The words behind the head are stacked unless they say `"stack": false`.
- Tests use made-up Ramayan lines. `python run.py test --full` passes.

## The way back
- h: per graphic `"hook": true`; for every video, settings `"graphics_in_hook": true`.
- i: per graphic `"stack": false`; for every video, settings `"stack_words": false`.
- g is a warning only.

## Not in this task
Choosing which line opens the video (the reader and the plan already do that).

## Result

Built 2026-12-16 (commits 2f32838, 2062498).
- g: `brief --check` prints a WARN when the cold open ends on a filler, on a joining word with no sentence end, or on a line
  that runs straight into the next one; it names the line and the nearest earlier line that ends cleanly. A line with a
  full stop, a ? or a danda counts as finished (only a filler fails it). The joining words are `data/joining_words.txt`
  (task 001's loader), not a second list.
- h: `graphics.in_hook()` (one helper; polish's sounds use it too): rank, divider, topic, like, subscribe stay out of the hook
  unless `"hook": true`; settings `"graphics_in_hook": true` turns the default off.
- i: `graphics.stacked()`: words behind his head, 3 words or more, stacked (one word a line) unless `"stack": false`;
  settings `"stack_words": false` turns it off.
- Tests: `tests/test_hook_graphics.py` (13), registered in `selftest.py`. No existing test had to change. Fast suite: OK.
- Check on a copy of the re-edit (small JSON files only, copy deleted): a hook ending on a broken-off line warned and
  suggested the nearest clean earlier line; the clean ending was quiet. The copy's graphics with no "hook" key: every rank,
  like and divider out of the hook, both behind-words in. (`polish --check` itself doesn't show hook membership.)
- Suggestion, not added (needs his separate yes): a playbook rule "a hook ends on its strongest word, a finished sentence".

