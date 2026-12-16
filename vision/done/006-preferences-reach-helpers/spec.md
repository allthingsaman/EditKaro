# Spec 006: Your preferences reach every helper

Read [task.md](task.md) first. This spec is a plan, not a contract: a better way found while building wins (write it
under "Changes while building").

## What we know

### Research
- None needed outside. The question is how to make sure a helper follows a rule.
- A rule in the helper's own input file is read every time. "Also read CLAUDE.local.md" is skipped now and then and
  costs a tool call. So code puts the preferences into the input. The critic and the reader can keep reading the
  file themselves, or move to the block too, for one way everywhere.

### The code today
- **Helpers that read CLAUDE.local.md:** `.claude/agents/editkaro-broll-researcher.md`, `editkaro-critic.md`,
  `editkaro-video-reader.md`.
- **Helpers that don't:** `editkaro-broll-planner.md`, `editkaro-asset-judge.md`, `editkaro-take-decider.md`.
- **Where their inputs are written:**
  - the planner: `broll --plan` → `broll/plan-input.txt` or parts (`editkaro/broll.py`);
  - the judge: `broll/judge-NN.txt` (broll.py, the judge sheets ~1135);
  - the take decider: `takes-parts/part-NN.txt` (`editkaro/takes.py` `write` ~811).
- **Layouts:** a plan item's `layout` (full screen, beside, corner, ring, pile). Today the planner chooses by the
  playbook (face first, about 60 %; small pictures on jokes).

## The plan
1. **His words.** Add m and n to CLAUDE.local.md exactly as he approves them in task.md. This happens only after his
   yes on the wording.
2. **One helper in common.py.**
   - `preferences_block()` returns "YOUR PREFERENCES (the owner's own; they come before EditKaro's defaults):"
     followed by the bullet lines of CLAUDE.local.md.
   - It skips the file's opening paragraph and anything not a bullet.
   - It returns empty when there is no file or settings `"preferences_to_helpers": false`.
3. **Put it in the inputs:** the plan input, every judge file, and every takes part, near the top.
4. **The helper files.** One line in each of the three: "Follow YOUR PREFERENCES in your input before the playbook".
   Remove "read CLAUDE.local.md" from the other three only if they move to the block too (decide while building, and
   write why).
5. **m in the planner.**
   - The planner's helper file: full screen is the default layout for a clip.
   - Beside him only on a `{punchline}` / `{joke}` line, or where the reader marked a gesture.
   - This follows from his preference through the block. No code rule unless he makes m a default.
6. **n in the researcher and the judge.** Their helper files get one line on an introduced person in a fun list:
   "the first clip of a person introduced in a fun list follows the owner's preference on it, if any". Keep it
   neutral: the preference itself lives in CLAUDE.local.md.

## Tests
- **Unit tests:**
  - `preferences_block()` with a made-up file (bullets kept, the opening paragraph left out);
  - empty with the setting off;
  - the plan input, a judge file and a takes part each contain the block.
- **On a copy of fresh-test** (`plan-input` needs the read files and the transcript): `broll --plan` on the copy
  writes the block into plan-input.txt. Don't run the planner helper itself without his go-ahead (Claude usage).

## Docs to update
- `docs/` on preferences (CLAUDE.md "My preferences" points there).
- The broll skill.
- `docs/usage.md` (the setting).
- CHANGELOG.md.

## Cost and risk
- **Time:** about 1 hour.
- **Claude usage:** about 1,000 tokens more for each planner, judge and decider helper (the file is about 60 lines).
  If that is too much later, send each helper only the lines that touch its job (tag lines by keyword).

## Changes while building
- Built as planned, with these differences: the block (`preferences_block()` in common.py) joins a wrapped bullet into
  one line; the judge's text is made by `judge_body()`; "look again" judge files get the block too; the three helpers
  that read the file themselves are left as they are (decided: a second way costs nothing, and a researcher or critic
  working from a block would lose nothing but gain nothing); the researcher's file got the neutral line about a person
  introduced in a fun list. The block is about 800 tokens, not 1,000. Decisions he did not make: the wording of m and n
  (as drafted), the setting name `"preferences_to_helpers"` (default true), full screen as default only through the
  planner's file and his preference, no code rule.

