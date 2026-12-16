# Spec 002: Names checked early, every name gets a picture

Read [task.md](task.md) first. This spec is a plan, not a contract: a better way found while building wins (write it
under "Changes while building").

## What we know

### Research
No outside research is needed. This is about the order of EditKaro's own steps. The cost of fixing late was measured
on the benchmark: 34 `fixword` runs after the plans were made, then every B-roll and polish place whose "say" points
at those words had to be rewritten by a script.

### The code today
- **The caption check:** `python run.py captions <project>` (`editkaro/captions.py`; `check_lines` ~264 and the
  spelling table `spelling` ~70). It works on the finished timeline, so it runs after `export` (the edit-video skill,
  steps 4-5).
- **`fixword`** (`editkaro/fixword.py`) changes words in the transcript. Plans made before it keep the old words in
  their "say" anchors. That is why a fix made late breaks them.
- **The reader** writes `read/reader.json` with `subjects` (the people and films; `editkaro/reader.py` ~436-520).
  The B-roll plan (`plan.json`) has items with `what`, `look_for` and `subject`. Nothing compares the two today.
- The owner's preference (CLAUDE.local.md) says: "If we are talking about any specific character name in the video,
  we should add a B-roll for that."

## The plan
1. **e: a names check that needs no timeline.**
   - Add `captions <project> --names` (or a new step that `takes` runs at its end, whichever is simpler). It lists,
     from `transcript/words.json`:
     - every capitalised word and known name (reader subjects when present, project.json `references` "for", the
       film);
     - every number;
     - every word the Hinglish spelling table would change.
   - Each entry gets its times. Same names are grouped ("Ravan" x7, at 0:12, 1:40, ...).
   - It prints the `fixword` line to use.
2. **Where it runs.**
   - The edit-video and full-edit skills: right after `takes` (before cut.json is written), show the list and ask
     once: "Any of these written wrong?". His answers become `fixword` runs.
   - settings `"names_check": "start"` (the default). `"end"` keeps today's place.
   - The caption check at the end stays. It then usually finds nothing new.
3. **f: a NOTE for a name with no picture.**
   - In `broll --check`, for every subject in `read/reader.json` that is a person or a character, and every
     project.json `references` "for": if no plan item names it (in `what`, `look_for`, `subject` or `sources`), print
     `NOTE <name> (said at 3:12, 5:40): no picture planned`.
   - Without reader.json, use the capitalised names said 2 or more times.
   - The planner's helper file (`.claude/agents/editkaro-broll-planner.md`) already asks for this. The NOTE is the
     check that it happened.

## Tests
- **Unit tests:**
  - the names list from made-up Ramayan words (Ravan, Sita, "14 saal");
  - the NOTE when a subject has no item;
  - no NOTE when one item names it.
- **On a copy of fresh-test** (copy `transcript/`, `project.json`, `read/reader.json`, `plan.json`; never change
  fresh-test):
  - `captions --names` lists the names he corrected in row W1;
  - `broll --check`, with the row B2 character's items removed from the copy's plan.json, names that character.

## Docs to update
- `docs/usage.md` (the setting).
- The caption check's doc (find it from `docs/README.md`).
- The edit-video and full-edit skills.
- CHANGELOG.md.

## Cost and risk
- **Time:** about 1-1.5 hours.
- **Risk:** one more question for him at the start of an edit. Keep it to one question with the list, only when
  there is something to check.

## Changes while building
- The names list is `captions --names` (no new step in `takes`): the skills run it after `takes`, the setting
  `"names_check"` tells them where.
- Numbers: any word with a digit, and a big number word ("hazaar", "lakh", "crore", "percent") with the word before it.
- Names: known names (reader, references) and capitals mid-sentence; words also said in lowercase are skipped.
- The NOTE: parentheses in a subject's name are cleaned; "Aunt" and "May" said together merge; all-capital words
  (acronyms) and generic reference groups are skipped.
- Checked on a copy of the benchmark (small files only, deleted after).
