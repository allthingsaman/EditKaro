---
name: broll
description: EditKaro Phase 3. Add B-roll to a clean cut — clips of the film being reviewed, films and people the owner names, pictures, stock shots, face covers and GIF slots — on track V2 of the Resolve timeline, with purple markers and a to-do list for anything not found (never guessing). Use after the clean cut (Phase 1) when the owner asks for B-roll, "add clips", "show the films I talk about", "cover where I look down", or a full edit.
---

# B-roll (Phase 3)

All commands run from the repo root: `python run.py broll <project> ...`. The full spec: `docs/phase-3-broll.md`;
where assets come from and their terms: `docs/assets-and-copyright.md`. Claude never watches video: it reads one line
per sentence (the planner) and contact sheets (the judge).

## 0. Before you start
- **The kind of video** (project.json `"genre"`; `data/editing-playbook.md`): the planner follows the playbook's
  B-roll rules and that kind's section; the movie-review style card applies only to reviews and talking heads.
- The project has a clean cut (`timeline.json`): if not, run Phase 1 first (the `edit-video` skill).
- **Where the picture decides** (vlog, tutorial, gaming, documentary, explainer; the input's THE PICTURE line):
  `python run.py look <project>` and read `look/sheet-*.jpg` (with `look/index.txt`) before planning, and tell the
  planner helpers to read them too.
- **The film being reviewed:** `project.json` → `"film": {"title": "...", "year": 2026}`. If the transcript doesn't
  make it clear, ask the owner once, then write it into project.json.
- The style card (`styles/movie-review/style.json`): used when present; without it, built-in defaults (say so).
- **The owner's own files** (`output/<project>/mine/`): a file named after a marker (`P8.mp4`, `P8.jpg`, `G3.gif`)
  fills that marker over anything found, with no judge; other files (best named in speaking order:
  `01-website.mp4`, `02-dashboard.png`) are listed for the planner as YOUR FILES. GIFs become mp4 copies.
- **The owner's own links (1.1.0):** links he gives (a fan edit, a scene pack, an ad, a post on X) go into
  project.json `"references"`: `[{"for": "Kat Dennings", "url": "..."}]` (`"for"`: the person, film or item). The
  planner puts them on items as `"sources"`; the search looks inside them first, and the judge sees them marked.
  For items already planned, add `"sources"` to them in plan.json yourself and search those items again
  (`--again P7,P8`). How he searches and judges quality: `docs/knowledge/broll-research.md`.
- **Corner pictures (1.1.0):** where his face and hands tell the joke, the planner uses `"layout": "corner"`
  (small, in a corner; his face stays). Plan several in a row in alternating corners, away from his hands.
- Free keys (optional, `~/.cache/editkaro/keys.json`): `tmdb` (film stills and posters), `pexels` or `pixabay`
  (stock video). Without them those sources are skipped. Ask the owner the first time a key would help.

**The owner's rules for clips (1.2.0, the playbook's 10a-10c and 12a):** every character or person he names gets a
picture; a described event gets that exact scene, a person he only introduces gets footage in the video's mood
(playful video: smiling, fun, behind-the-scenes); his face stays the main picture (about 60 %); a clip starts and ends
on its subject (no studio logo). The planner and the judges have these rules.

## 1. Plan
```
python run.py broll <project> --plan
```
It checks where the face could be covered (`broll/face.json`) and writes the planner's input:
`broll/plan-input.txt`, or `broll/parts/plan-part-NN.txt` for long videos. Start one **`editkaro-broll-planner`**
helper per part, all at once (prompt: the input file's path; for one part: "Input: output/<project>/broll/plan-input.txt").
If the helper type isn't available yet: a general helper with "You are the EditKaro B-roll planner. Read
.claude/agents/editkaro-broll-planner.md; everything after its front matter is your instructions. Input: <path>".
Then:
```
python run.py broll <project> --check
```
until it prints no PROBLEM (fix plan.json: a `say` not found in its line, a missing field).

## 2. Search (long: in the background, one heavy job at a time)
```
python run.py broll <project>
```
For every item: official trailers and scenes on YouTube (other creators' reviews and reactions are skipped),
Wikimedia Commons pictures, TMDB stills, stock clips, the owner's meme folder; each source's frames are fingerprinted
once (the asset library) and the best moments found. It writes `broll/finds.json`, contact sheets and
`broll/judge-NN.txt`. Tell the owner how many items and roughly how long (a few minutes per new trailer).
An interrupted search goes on where it stopped; a search with nothing new keeps the judges' answers.
If it prints YouTube's sign-in check ("confirm you're not a bot"), give the owner the cookies-file steps it prints
(docs/user-guide.md, "YouTube asks you to sign in"; about 2 minutes, once) and run the search again after.
`--again` (or `--again P6,P8`) searches again, e.g. after a better search phrase in plan.json; the judges then look
again (the candidates are renumbered). 1.1.0: with a list (or when only some items' `what` changed), the judges'
answers about every other item stay (`broll/judge-00-kept.json`) and the new sheets hold only the items searched
again: start judges only for the new judge-NN.txt files. An item whose `search` or `look_for` changed but not its
`what` is not searched again by itself: name it in `--again`.
**Any material, when no official clip has it** (the owner, 1.1.0): fan uploads of a scene, fan edits, compilations,
music videos and photoshoots are fine. The search keeps a video only when its title names the item's subject, word
for word, so for fan material give the subject the short name such uploads use ("Clea", "Reed Richards", "Jane
Foster"), not the film's full title. Pictures of real people: only from their adult years; glamorous is fine,
nudity never. **When the film itself has nothing** (not out digitally yet, a role only teased), use the actor's other
films and shows (the owner, 2026-12-12: "any previous shows or movies of these actors"; his examples: 2 Broke Girls for
Kat Dennings, Sinners for Hailee Steinfeld, X-Men edits or The Hunger Games for Jennifer Lawrence); the pop-up still
names the character he talks about. Never a role where the actor plays a child, under a glamour or "obvious reason" line.

## 3. Judge
One **`editkaro-asset-judge`** helper per `broll/judge-NN.txt`, all at once (prompt: its path). Each writes
`broll/judge-NN.json`. **Never lower the bar:** a wrong film or character is worse than a purple marker.

**No clip shows that moment** (the judge says none, or only a part of the explanation; the owner, 2026-12-12: "if you
couldn't find a video on YouTube, search a high quality GIF, Vader and Obi-Wan clashing their lightsabers"): first
look at the scene uploads the search kept but ranked low (dark scenes rank below bright trailer shots; give a good one
to the item as `"sources"` and search it again), then look for a GIF of that exact moment on the web (official
accounts first, the biggest version, at least 480p; look at its frames before using it). Put it in
`output/<project>/mine/<item>.gif` (it loops for the whole explanation), tell the owner where it came from and its
size, and run `--place`. A GIF is mostly 480p: soft full screen in a 4K video, so say so.

## 4. Place, export, check, hand to Resolve
```
python run.py broll <project> --place
python run.py storyboard <project>    # unless polish comes next: the stills, approved by the owner (storyboard skill)
python run.py export <project>        # V2 in timeline.otio/.xml, markers with lengths, candidates.otio
python run.py qa <project>
python run.py resolve <project>       # opens Resolve; the EditKaro button builds it there (0.11.0)
```
A saved video (`render`: clean.mp4 and preview.mp4 with the B-roll and purple cards) only when the owner asks for one
("save the video", "render it": the edit-video skill, step 4).
After a change to the clean cut (`keep`, `remove`, `cut`): `broll <project> --place` again (no new search).

## 5. Report (short, plain words)
How many placed, the `NOTE face first` lines it printed (a minute mostly clips, a long run of clips: bring his face
back; his rule: the face stays the main picture, about 60 %), how many still needed (purple), GIF slots (blue), the must-haves not found, and where:
`preview.mp4`, `todo.md`, `credits.md`. For each one still needed, `todo.md` names the file to drop into `mine/`
(then `broll --place`), and for things and places (never a real film or person) a ready prompt for an AI video tool. Warn once about copyright (studio clips can get a Content ID claim;
`credits.md` has the description text). Never claim more than was placed.

## Never
- Place a weak or unsure match: it gets a purple marker and goes into `candidates.otio` instead.
- Use clips from other creators' reviews or reactions; download a whole film; upload anything.
- Read the whole transcript yourself or watch video: the planner input and the sheets are enough.
