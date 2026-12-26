---
name: studio
description: EditKaro Phase 5, the review studio. Open the owner's review page (every decision of an edit: play, approve, swap, remove, Apply, Undo), turn the owner's corrections into rules (rules.md) after "I made changes in the studio", handle B-roll wishes left for Claude, set up blind A/B tests of two settings, and hand a finished video to ClipKaro for shorts. Use when the owner wants to review an edit, says they made changes in the studio, asks for an A/B test, or wants shorts from a finished EditKaro video.
---

# The review studio (Phase 5)

All commands run from the repo root. The full spec: `docs/phase-5-review-studio.md`. The studio itself never calls
Claude; Claude's part is the learning, the B-roll wishes and the A/B set-up.

## 1. Open it
```
python run.py studio <project>
```
It prints a link (127.0.0.1 only) and opens the browser. Run it in the background: it stays open until Ctrl+C. Tell the
owner in one line what they can do: every decision in a list (unsure first) and on a thumbnail strip; Play, Approve,
Swap, Remove for each; "Remove this" for a stretch they mark; "Show something here" for a B-roll wish; **Apply**
writes the changes and builds a 540p preview in the background (Undo is one click; "Full render" when done).

## 2. "I made changes in the studio": the learning round
1. `python run.py studio <project> --corrections` (one line per correction: what EditKaro had, what they did, the line,
   their note; 2.1.0: also what he asked for in the chat, `asked <stage> <where> -> <his words>`, from `learn --asked`) and `python run.py studio --rules` (the rules so far).
2. Look for **patterns**: the same kind of change at least 2-3 times, or a note that says "always" / "never". A one-off
   fix is not a rule.
2a. 2.1.0 (vision 011 phase 2): code has already counted the patterns across all his videos: `python run.py learn --rules`
   (the same list ends `studio <project> --corrections`). It shows every rule with its reach and record (given, held, broke,
   votes against) and **at most 5 rules to offer**, each with its reach (every video, kind:<review...>, subject:<person or
   film>, project:<video>), its evidence and what it would change. Put each offer into one plain line for the owner (the
   wording in the offer is a first draft only), say the reach in words ("in review videos", "for Hanuman"; a rule for a
   narrower reach than every video starts with it: "In review videos: ..."), and the evidence. Never invent a rule that
   is not in that list; his own idea ("add to my rules: ...") is his yes already. EK-035: an offer about who is on screen comes ready ("Don't
   make my face large for a small smile, in gaming videos. Yes or no?"): ask it as it stands and take his yes without `--as` (code follows it in the
   next video; other words keep that, `--change R --as` later keeps it only with a number in it, and says so).
3. Propose each rule to the owner in plain words **with its evidence** ("You removed 4 of 5 memes in serious story
   parts. Rule: no memes during serious story parts?"). Never add one without their yes.
4. For each approved offer: `python run.py learn --rules --yes N --as "<the rule in his words>"` (it keeps the reach and
   the record; `--no N` when he says no: never offered again). An offer to look at a rule again (2 votes against it, or it
   broke 2 of 3 times): `--keep R`, `--change R --as "..." [--reach ...]` or `--retire R --why "..."`. The test
   video's findings count only after he says so: `learn --release-test`. For a rule he words himself:
   `python run.py studio --rules --add "<the rule>" --section "<Clean cut | B-roll and GIFs |
   Polish>" --origin "<project>; <evidence>"`. A rule they no longer want: `--rules --retire N --why "..."` (kept, never
   proposed again). Keep rules few (about 40 at most): merge similar ones; when two disagree, ask.
5. The helpers read `rules.md` through a LESSONS part chosen by code for each video and step (2.1.0: only the rules whose reach fits, at most 8 lines; settings `"lessons_to_helpers": false` = the old RULES line of `broll --plan`, `polish` and the researcher) (the `edit-video` skill for takes);
   decisions name the rule they followed ("rule R2").
6. 2.0.0: rules also come from his finished timeline in Resolve (`python run.py learn <project>`, the edit-video skill,
   step 7): the same round, with `learn <project> --add N` instead of `--rules --add` (the reason goes in by itself).
7. 2.1.0 (vision 009): **EditKaro's own fixes noted during the edit.** Read `output/<project>/later.md` (bugs and missing
   features met while editing; during an edit only the video's files change, the full-edit skill, "During an edit"). Offer
   its open lines to the owner, one plain line each ("While editing, the clip search skipped your Tumblr link. Make it a
   task?"), lines marked fixed only as news. Each yes: a new task in Vishwakarma-HQ (CLAUDE.md, "New work starts in
   Vishwakarma-HQ": its task.md and spec.md in `../Vishwakarma-HQ/EditKaro/tasks/pending/`, then wait for his yes before
   building); write "-> EK-NNN" (or "no: <his words>") after the line in `later.md`.

## 3. B-roll wishes (studio/for-claude.json)
A wish the owner made ("show something here") is already a plan item `W<n>` (a purple marker). Do it like Phase 3 for
that item only: improve its `search` / `subject` in `plan.json` if needed, `python run.py broll <project> --again W1`,
one `editkaro-asset-judge` helper for the new batch, `broll --place`, then `polish --build` / `render` / `export` / `qa`.
Then clear the handled wishes from `for-claude.json`.

## 4. A blind A/B test
```
python run.py studio <project> --abtest punch-ins --a jump_zoom=true --b jump_zoom=false
```
Builds both versions (540p) in `abtest/<name>/` and picks about 5 excerpts where they differ most. The owner judges
them on the page's "A/B tests" tab; which was which stays hidden until the last excerpt. Report the result as a hint
("A won 4 of 5: one video, a small test"); changing a default is a behaviour change: ask first.

## 5. Shorts with ClipKaro
```
python run.py studio <project> --shorts [--final "<the final render from Resolve>"]
```
Writes `shorts-hints.md` (the strongest moments EditKaro knows of) and prints the command to run in the ClipKaro folder.
The two tools share only files and commands.

## Never
- Add, change or retire a rule without the owner's yes; turn a single correction into a rule.
- Edit the decision files while the owner has the studio open with changes waiting (Apply would refuse: "reload").
- Build a `later.md` line straight away: it becomes a task in Vishwakarma-HQ first, built after his yes.
