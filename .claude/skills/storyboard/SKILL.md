---
name: storyboard
description: EditKaro 0.7.0. Before a full edit when the plan before the edit is off (1.3.0: normally the full-edit skill's plan chooses) — three directions (how the edit feels) and three openings (as recorded, start on a stronger line, or a cold open) for the owner to pick; then, before it goes to DaVinci Resolve (or a video is saved), a storyboard page with a still of every beat (B-roll, punch-ins, text, sounds, missing pictures) the owner approves or changes by beat number ("Beat 7: no zoom"); 2.1.0: the storyboard before B-roll, before any search (the whole plan beat by beat: purple cards where pictures go, everything else as it will be, every line he says), named after the video, and on both storyboards a box to answer under each beat and one Submit (his answers come back as a file). Use inside a full edit (the full-edit skill sends here), when the owner says "storyboard", "show me the stills", "approved", "Beat N: ...", "go ahead", "just open it" or "just render it", or sends answers from the page.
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
- **Openings:** (a cold open may have several lines: `"parts"`, the full-edit skill, step 3) one is always `as_recorded` (the way back). A **cold open** is a strong later line (3-40 s, from after
  the first 15 s) that makes the title's promise or a question the video answers: it plays first, then the video from
  the start (and the line again in its place). **start_at** cuts a slow warm-up (at most the first 2 minutes): only
  when the start is clearly weak, and never the intro the owner's rules keep.
```
python run.py storyboard <project> --check      # until no PROBLEM
```
Then ask the owner **two questions in one AskUserQuestion call** (direction; opening; each through `python run.py
questions <project> --ask` first: a question is asked once per video), your recommendation first, each
option's `what` as its description (quote the cold open's words). With the answer:
```
python run.py storyboard <project> --pick D1 O2
python run.py cut <project>                      # the opening is part of the cut
```
The owner said "you decide" / doesn't want to choose: pick your recommendation and say so. Then B-roll and polish as
usual: their inputs carry the chosen DIRECTION line, which comes before the style card's amounts.

## 1b. The storyboard before B-roll (2.1.0: after the B-roll planner, before any search)
In a full edit the `full-edit` skill, step 3b, runs it: `broll <project> --sketch` puts a purple card wherever a
picture will go, polish builds everything else on top, and `python run.py storyboard <project> --first` draws the
whole plan beat by beat (`storyboard/pre-broll-storyboard.html`, called "<the video's name>: storyboard before
B-roll"; `--name "..."` sets the name). `--first --open` (in the background) shows it with the answer boxes and ends
when he presses a button; `--first --replies` lists his answers; `--first --approve` takes his "go ahead", and only
then may the researchers and the search start (`broll` stops before it; `--anyway`).
EK-025: green cards are facts he states (`python run.py proof <project>`). Every beat has two boxes: **Your feedback** (any words of his), and one for a link
or the path of a file, checked when he presses a button and put in its place by itself (`--replies` shows it as `| his link: ...`). "No proof here" on a
green card is one click; the page takes that card out by itself (then `broll --check`). A link that was opened before and did not work
(EK-031) is told at its box, with a button to send it all the same (`"again": true` in the replies).
A documentary (EK-032): the maps are on it as they will look, each with where its things come from; "not drawn" on one says why. **Look at each
map yourself first**, and with India on one, at India's outline. A red card is a stretch of his voice without a picture: his box there says what he wants to
see. The question about a prophet or a Guru stands on the page once: no picture of them unless he gives one himself.

## 2. The storyboard (after B-roll and polish are built, before `resolve` and `render`)
2.1.0 (vision 009): in a full edit, `export` and `qa` (and the caption check) run just before this page (the full-edit
skill, step 4.4), so a FAIL is fixed before his yes; name qa's "check" lines in the message that sends the page.
```
python run.py storyboard <project>
```
It writes `storyboard/storyboard.html` (a page called "<the video's name>: final storyboard (with B-roll)": one card
per beat with its still, time, what happens and every line he says until the next beat), `storyboard/storyboard.txt`
(one line per beat, for you) and the stills. Read `storyboard.txt`; look at a few stills yourself when something may
clash (a punch-in under a full-screen card, two pop-ups at once). It refuses while the B-roll is still the purple
sketch (that is `--first`'s job). Then show it with the answer boxes, **in the background**:
```
python run.py storyboard <project> --open       # opens his browser; ends when he presses a button, prints his answers
python run.py storyboard <project> --replies    # his answers again, one line each (storyboard/replies.json)
```
Tell the owner in a few lines: the number of beats, what to look at, and that he can write under any beat and press
one button at the end (or answer in the chat: then stop the page's task). After a storyboard before B-roll (2.1.0),
the page and `storyboard.txt` (`DIFFERENT` lines) list what came out different from it: a picture with no good clip
found yet, one left out, one added since: name those first, they are what's new to him. EK-025: `PROOF NOT SHOWN` lines are facts whose
page could not be shown, with why (blocked, paid, another number): say each in one line, with what he can give (a link, the page saved
as a PDF, "show it", "leave it"). On a beat with a page he found nothing himself for, ask him to look at the link once: you found it.

**A gaming video (EK-028):** every beat starts with its view ("the game with your webcam", "your face large", "the game closer (130 %)"),
the fails and the reactions that stayed small are beats too (with the reason; a clear smile has a button, "Make it large"), and a still of the game comes at least every 20 seconds.

**Two recordings at once (EK-029):** every change of view is a beat with its reason ("Your screen, you small in the corner (bottom right) (you say
"click karo")", "Ram, full screen (Ram talks)"), so is the screen closer (C1 ...) and everything blurred on his screen (E1 ...): say the E list
in one line above the page.

## 3. The owner answers
**Change only where he points (1.2.0, the owner: "the edit I asked for is only for the Hanuman part which comes later
in the video, not for the main hook"):** a passage that plays twice (in the cold open and later) changes only where his
screenshot or time points; the cold open keeps its look (`cut.json` opening `"tail"`, `"look"`, `"ring_style_cold_open"`) unless
he names the hook. Keep what he said was good ("that was good", "keep it"): never swap a clip he praised.

**A change against his own words there (2.1.0, the owner):** he asks for something that doesn't match what he says at
that place (Ravan's clip where he talks about Hanuman): say so in one line (what he says there, what you would show,
that the critic would mark it wrong), then do what he decides. **Every change he asks for** is kept for learning:
`python run.py learn <project> --asked "<his words>" --at "Beat 7" --stage storyboard` (the full-edit skill, "His way
of working").

| The owner says | You do |
|---|---|
| "approved" / "looks good" / **Looks good, go ahead** on the page | `python run.py storyboard <project> --approve --note "<their words>"`, then **the question about the blur** (EK-022, below), then `resolve` (`render` only if he asked to save the video); notes sent with it: make them first (small ones without asking again). `export` and `qa` ran before the page (2.1.0): `qa` again only when his notes changed the edit (`resolve` makes the Resolve files again by itself); without that earlier run (not a full edit): `export`, `qa`, then `resolve` |
| "Beat 4: L12 says Raavan, not Ravan" (a word written wrong) | `python run.py fixword <project> "Ravan" "Raavan" --at <second> --his` (the captions, the texts on screen and the plans follow; EK-033: `--his` keeps a name for his next video of the same game) |
| "Beat 9: use these people: ..." (a ring or a pile) | those names in the ring items' `what` and `look_for` in plan.json, in his order |
| "Beat 7: no zoom" | remove that zoom from polish.json (the beat's line in storyboard.txt names it) |
| A gaming video (EK-028), "Beat 9: my face stays small" / "Beat 9: my face large" | polish.json `"faces"`: that beat's F-id `"no"` / `"asked"` (no F-id there: an entry with its words), then `polish --check`, `--build` |
| A gaming video (EK-030), "Make my face large here (M03)." (the button on a smile) | polish.json `"faces": {"M03": "asked"}`, then `polish --check`, `--build` |
| A gaming video (EK-030), "Beat 9: slower" / "not so sudden" / "bigger" | polish.json `"faces"`: that F-id `"creep"` / `"glide"` / `"large"` |
| A gaming video (EK-037), "without the card" (the line "Your card: ..." at the top) | project.json `"style_by_kind": false`, then `polish --build`; "never use it": `python run.py style gaming --off` |
| A gaming video, "Beat 5: this isn't the third try" / "no attempt counter" | polish.json `"attempts"`: `{"X2": false}` / `false` |
| Two recordings (EK-029), "Beat 4: show my face" / "show the guest" / "both" / "the screen alone" / "not closer there" | `python run.py views <project> --beat 4 me` / `guest` / `both` / `only-screen` / `whole`, then the storyboard again |
| Two recordings, "leave E2 visible" / "blur my screen at 1:20" / "me at the top left" | `views <project> --leave E2` / `--hide "1:20-1:30=x,y,w,h"` (look at the still for the place) / `--corner "top left"` |
| "Beat 7: small, in the corner" | that B-roll item in plan.json: `"asked": true, "layout": "corner"` (EK-019: B-roll is full screen unless he asks) |
| "the hook in colour" / "no COMING UP" | cut.json opening: `"look": {"style": "none"}`, then `cut`, `broll --place`, `polish --build` |
| "Beat 12: another clip" / "Beat 12: no B-roll" | the B-roll item (P-id) in plan.json: another candidate, `"removed_by_you": true`, or a file in `mine/` |
| "Beat 3: the text should say ..." | that text in polish.json |
| "Beat 9: a pile of photos" / "photos until the screen is covered" | the ring's items in plan.json: `"layout": "ring"`, `"ring": "R1"`, `"ring_style": "pile"` (2.1.0: tilted photos piling up; `"cover"`: a straight wall, only when he asks for rows or a grid) |
| "a different opening" / "the cold open is too long" | `storyboard --pick` again (or edit cut.json "opening"), then `cut`, `broll --place`, `polish --build` |
| "Beat 7: https://..." or a path (EK-025) | `python run.py proof <project> --link "Beat 7" "<it>"` (on the final storyboard: with `--final`), then `broll --check` and the change below. It says `NOT TAKEN: I already tried this page ...` (EK-031)? Tell him that line at once; `--again` only when he says "try it again" |
| "Beat 7: no proof" / "that is not a fact" | `python run.py proof <project> --skip PR2`, then `broll --check` |
| "show it anyway" (his number is not the page's) | `python run.py proof <project> --show PR3`, then `broll --place` and `polish --build` |
| "mark the other sentence" / "that is from The Hindu, 3 December" | `python run.py proof <project> --quote PR2 "<the sentence as the page has it>"` / `--label PR2 "The Hindu, 3 Dec 2026"`, then the same |
| "Beat 5: no map" / "the map longer" / "another year" (EK-032) | that map in `output/<project>/maps.json`: `"skip": true` / a later `"until"` / `"years"`; `python run.py map <project>`, `broll --check`, then the change below |
| "just open it in Resolve" / "just render it" | `python run.py resolve <project> --anyway` / `python run.py render <project> --anyway` (no approval needed) |
After a change: `broll --place` (if B-roll changed) and `polish --build`, then `storyboard` again and show only what
changed. An approval holds for exactly that edit: any later change asks for a new storyboard.

**The question about the blur (EK-022), once, after "approved" and before Resolve opens** (`--approve` says when it is due):
the full-edit skill, step 4.6, and the edit-video skill, step 4. "Just open it" asks nothing and blurs nothing.

**Only this video's files (2.1.0, vision 009):** his answers change `output/<project>/` only. When one needs something
EditKaro can't do or does wrong, don't fix EditKaro now: a line in `output/<project>/later.md` and one line to him
("Noted for after this edit: ..."); the nearest this video's files can do now. Only an edit that can't go on asks him
"fix it now (about N minutes) or go around it?" (the full-edit skill, "During an edit").

## Never
- Hand a full edit to Resolve or render it before "approved" unless the owner said "just open it" / "just render it"
  (or settings `"storyboard": false`).
- Offer a cold open that doesn't keep the title's promise, or one that spoils the ending the video builds to.
- Read the whole transcript for the choices: the choices input is enough.
- Change EditKaro's code, skills or playbook for an answer during the edit: a line in `later.md` instead.
