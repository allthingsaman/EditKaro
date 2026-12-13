---
name: storyboard
description: EditKaro 0.7.0. Before a full edit when the plan before the edit is off (1.3.0: normally the full-edit skill's plan chooses) — three directions (how the edit feels) and three openings (as recorded, start on a stronger line, or a cold open) for the owner to pick; then, before it goes to DaVinci Resolve (or a video is saved), a storyboard page with a still of every beat (B-roll, punch-ins, text, sounds, missing pictures) the owner approves or changes by beat number ("Beat 7: no zoom"). Use inside a full edit (the full-edit skill sends here), when the owner says "storyboard", "show me the stills", "approved", "Beat N: ...", "just open it" or "just render it".
---

# Storyboard (0.7.0)

All commands run from the repo root: `python run.py storyboard <project> ...`. Nothing here renders: it's choices and
stills, so wrong edits are caught before the slow part.

## 1. Directions and openings (once, after the clean cut, before B-roll and polish)
**1.3.0: a full edit normally gets the plan instead** (the `full-edit` skill: the reader and `brief.json`, which sets
the direction and the opening on his yes). This step is for when the plan is off: settings `"plan_first": false`, or
he said "no plan, just edit". A clean cut alone needs none of this.
```
python run.py storyboard <project> --choices
```
Read `output/<project>/storyboard/choices-input.txt` (the start, the liveliest lines, the end; a few hundred tokens
for a 30-minute video). Follow `data/editing-playbook.md` ("Opening, middle, ending" and the kind of video). Write
`output/<project>/storyboard/choices.json`:
```json
{"directions": [
   {"id": "D1", "name": "Tight and punchy", "what": "short pauses, a punch-in on every strong opinion, titles on screen",
    "pace": "tight", "zooms": "card", "text": "card", "sfx": "few", "music": "none", "broll": "card", "why": "..."},
   {"id": "D2", ...}, {"id": "D3", ...}],
 "openings": [
   {"id": "O1", "kind": "as_recorded", "what": "starts with his first line: '...'"},
   {"id": "O2", "kind": "cold_open", "from": "L18", "to": "L18", "what": "opens on '...jabda gir jaega...', then the start"},
   {"id": "O3", "kind": "start_at", "line": "L4", "what": "skips the warm-up, opens on '...'"}],
 "recommend": {"direction": "D1", "opening": "O2", "why": "..."}}
```
- **Directions** really differ (pace, amounts, music), fit the kind of video and the style card, each in plain words.
  Allowed values: pace tight / normal / loose; zooms, text, sfx none / few / card / more; music none / intro_outro /
  card / more; broll less / card / more ("card" = as the style card says).
- **Openings:** one is always `as_recorded` (the way back). A **cold open** is a strong later line (3-40 s, from after
  the first 15 s) that makes the title's promise or a question the video answers: it plays first, then the video from
  the start (and the line again in its place). **start_at** cuts a slow warm-up (at most the first 2 minutes): only
  when the start is clearly weak, and never the intro the owner's rules keep.
```
python run.py storyboard <project> --check      # until no PROBLEM
```
Then ask the owner **two questions in one AskUserQuestion call** (direction; opening), your recommendation first, each
option's `what` as its description (quote the cold open's words). With the answer:
```
python run.py storyboard <project> --pick D1 O2
python run.py cut <project>                      # the opening is part of the cut
```
The owner said "you decide" / doesn't want to choose: pick your recommendation and say so. Then B-roll and polish as
usual: their inputs carry the chosen DIRECTION line, which comes before the style card's amounts.

## 2. The storyboard (after B-roll and polish are built, before `resolve` and `render`)
```
python run.py storyboard <project>
```
It writes `storyboard/storyboard.html` (a page: one card per beat with its still, time, words and what happens),
`storyboard/storyboard.txt` (the same in one line per beat, for you) and the stills. Read `storyboard.txt`; look at a
few stills yourself when something may clash (a punch-in under a full-screen card, two pop-ups at once). Tell the
owner in a few lines: the number of beats, what to look at, and how to answer. Give the page's full path.

## 3. The owner answers
**Change only where he points (1.2.0, the owner: "the edit I asked for is only for the Mystique part which comes later
in the video, not for the main hook"):** a passage that plays twice (in the cold open and later) changes only where his
screenshot or time points; the cold open keeps its look (`cut.json` opening `"tail"`, `"ring_style_cold_open"`) unless
he names the hook. Keep what he said was good ("that was good", "keep it"): never swap a clip he praised.

| The owner says | You do |
|---|---|
| "approved" / "looks good" | `python run.py storyboard <project> --approve --note "<their words>"`, then `export`, `qa`, `resolve` (`render` only if he asked to save the video) |
| "Beat 7: no zoom" | remove that zoom from polish.json (the beat's line in storyboard.txt names it) |
| "Beat 12: another clip" / "Beat 12: no B-roll" | the B-roll item (P-id) in plan.json: another candidate, `"removed_by_you": true`, or a file in `mine/` |
| "Beat 3: the text should say ..." | that text in polish.json |
| "a different opening" / "the cold open is too long" | `storyboard --pick` again (or edit cut.json "opening"), then `cut`, `broll --place`, `polish --build` |
| "just open it in Resolve" / "just render it" | `python run.py resolve <project> --anyway` / `python run.py render <project> --anyway` (no approval needed) |
After a change: `broll --place` (if B-roll changed) and `polish --build`, then `storyboard` again and show only what
changed. An approval holds for exactly that edit: any later change asks for a new storyboard.

## Never
- Hand a full edit to Resolve or render it before "approved" unless the owner said "just open it" / "just render it"
  (or settings `"storyboard": false`).
- Offer a cold open that doesn't keep the title's promise, or one that spoils the ending the video builds to.
- Read the whole transcript for the choices: the choices input is enough.
