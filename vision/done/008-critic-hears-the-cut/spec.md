# Spec 008: The critic hears the cut

Read [task.md](task.md) first. This spec is a plan, not a contract: a better way found while building wins (write it
under "Changes while building"). Build after task 001.

## What we know

### Research
- The critic is blind on purpose (1.4.0): it never sees why something was chosen. Facts measured by code are allowed
  ("facts from code" in its input), and it must answer each.
- So this adds facts, not reasons.

### The code today
- `editkaro/critic.py` writes `critic/r<N>/critic-input.txt` with the sheets and a facts part that it must answer.
- The score has six areas (cut, sound, B-roll, picture, story, rules). Each starts at 10, and points come off per
  open problem. A confirmed must caps the total at 9.0.
- `qa --listen` (0.8.0) already writes `qa-listen.json` (what a listen pass heard). The critic doesn't get it.

## The plan
1. **The facts.**
   - From `takes.json` and `cut.json`, list every group of kind BROKEN, SAID_AGAIN or FUMBLE (task 001) where the cut
     kept more than one take, or kept the fumble.
   - Leave out the ones marked intentional or `"sure": false` by the decider (those are his to judge).
   - Add the `qa-listen.json` findings in the kept stretch (a clipped word, a cut in mid-word).
   - Each fact gets its time in the edit and its picture's sheet number.
2. **The answers.** The critic answers each: a fumble (must or should, with a fix: "remove 2:31.4-2:33.0") or fine
   (why).
3. **The score.** A fumble it confirms is an open problem in the cut area, like any other. No new scoring rule.
4. **The switch.** settings `"critic_hears_cut": true`.

## Tests
- **Unit tests:**
  - a kept BROKEN group appears as a fact with its edit time;
  - an intentional one doesn't;
  - the switch.
- **On a copy of fresh-test**, after task 001: build the critic input only (no helper run without his go-ahead), and
  check that the C rows appear as facts.

## Docs to update
- The critic's doc.
- `.claude/agents/editkaro-critic.md` (one line on these facts).
- `docs/usage.md`.
- CHANGELOG.md.

## Cost and risk
- **Time:** about 1 hour.
- **Claude usage:** a few lines more for each critic.
- **Risk:** the critic repeating the decider's choices without thinking. Its answer must say why.

## Changes while building
- **Two new kinds, both "should" in the cut area:** `fumble_left` (a kept fumble) and `join_heard` (a flagged join).
  Code measures them, so the critic agrees by default and answers "fine here, why" otherwise. No new scoring rule.
- **"Kept" is read from the edit itself** (a take counts when half its words are in the timeline), not from cut.json,
  so a decider's choice never hides a fumble. cut.json is used only to leave out a group called on purpose
  (words like "on purpose", "for emphasis" in its reason) or marked `"sure": false`.
- **At most 10 fumble facts and 5 join facts** (the first in time) to keep the critic's input short; a line says how
  many more there are.
- **The qa-listen findings count only while the heard file is unchanged** (the same check `qa` uses).
- **The switch also works per video** (project.json `"critic_hears_cut"`).
- **Tests:** `tests/test_critic_hears.py`, registered in `editkaro/selftest.py`.
