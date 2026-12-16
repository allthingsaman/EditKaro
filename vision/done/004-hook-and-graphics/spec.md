# Spec 004: The hook and the graphics in it

Read [task.md](task.md) first. This spec is a plan, not a contract: a better way found while building wins (write it
under "Changes while building").

## What we know

### Research
- The playbook already explains why a hook ends on its strongest word (rule 19, "Opening, middle, ending" in
  `data/editing-playbook.md`). Nothing new is needed from outside.
- "A hook that ends on a filler or a broken sentence feels like a mistake, not a teaser" is a known editing rule.
  Add it to the playbook only with his yes (CLAUDE.md, rule 2).

### The code today
- **The opening.** `brief.json` `opening` (`kind` cold_open, `from`, `to`) is checked in `editkaro/brief.py` (the
  `--check`). Nothing looks at the last words of `to`.
- **"stack" and "hook"** (added 15 Dec):
  - `editkaro/graphics.py`: the `behind` kind has `'opts': ('stack',)` (~92); the check is at ~456-461; at ~710
    `"hook": false` keeps a graphic out of the cold open.
  - `editkaro/polish.py` (~1518) also leaves its sounds out.
  - Both are off unless a graphic says so.
- **The graphic kinds** (`KINDS`, graphics.py ~45): subscribe, like, title, nametag, rank, stat, quote, topic, mark,
  emoji, divider, behind.
- **The takes list knows the tail.** `takes.py` `head_tail_info` and `take_notes` (~568) note a mumble after the last
  sentence end; reuse them.

## The plan
1. **g, the hook's last words** (brief.py `--check`).
   - Find the last real words of the cold open (its `to` line, after the cut). Warn (`WARN`, never a PROBLEM) when
     that line ends:
     - on a filler (`FILLERS` in common.py);
     - on a joining word (`data/joining_words.txt` from task 001; if 001 isn't built yet, a small list in brief.py);
     - with no sentence end and a new start right after it.
   - Suggest the nearest earlier line that ends cleanly.
   - **"Keep the fumble"** at the hook's end: when his words (wishes, the plan's notes) say so for the hook, keep the
     mumble right after the last words in the cold open. Extend the hook's end to the end of that tail, up to 1.5 s.
     Add one line to the full-edit skill on what the phrase means.
2. **h, graphics out of the hook by default.**
   - In graphics.py, a graphic of kind rank, divider, topic, like or subscribe gets `hook` False when it doesn't say;
     title, nametag, stat, quote, mark, emoji and behind keep today's behaviour (shown).
   - settings `"graphics_in_hook": true` turns the default off.
   - polish.py's sound rule follows the same value (read it through one helper, not twice).
3. **i, stacked words by default.**
   - The `behind` kind stacks 2-3 words a line when `stack` isn't set.
   - Keep one word a line when the whole text is 1-2 words.
   - settings `"stack_words": false` turns the default off.
4. **Docs and the skill.**
   - The polish skill's graphics part states the two defaults and their switches.
   - `docs/usage.md` the two settings.

## Tests
- **Unit tests:**
  - a cold open ending on "toh" gives the WARN with a suggestion;
  - a rank graphic in the hook's time is left out with no "hook" key;
  - `"hook": true` keeps it;
  - the settings switch;
  - `behind` text of 3-6 words is stacked by default and not with `"stack": false`.
  - Made-up Ramayan words.
- **On a copy of fresh-test** (`brief.json`, `cut.json`, `polish.json`, the transcript; never fresh-test itself):
  - `polish --check` shows the rank card out of the hook with no `"hook": false` in the copy;
  - `brief --check` warns on the hook before his H1 fix.

## Docs to update
- The polish skill.
- The full-edit skill (the meaning of "keep the fumble").
- `docs/usage.md`.
- CHANGELOG.md.
- The playbook only with his yes.

## Cost and risk
- **Time:** about 1-1.5 hours.
- **Risk:** a creator who wants the subscribe button in the hook. The per-graphic switch covers that.

## Changes while building
- The "tail" already existed (the cut's opening `"tail": [from, to]`, 1.1.4), so "keep the fumble" needed no new code:
  the WARN and the full-edit skill point at it. The skill says up to 1.5 s as advice; the cut's own limit is 10 s.
- A line with sentence-end punctuation counts as finished, even on a joining word ("... X-Men se."): without this a
  third of a real video's lines were flagged. Only a filler fails a punctuated line.
- Stacking is one word a line (the page already did that), not "2-3 words a line". The builder first stacked only 3+
  words; Claude's review changed it to 2+ words by default, because the owner's own fix (15 Dec) stacked a two-word text.
  Grouping words into lines was not built.
- The warning lives in `brief.hook_end_warnings()`; the check also prints `NOTE`s the same way, as `WARN` lines.
