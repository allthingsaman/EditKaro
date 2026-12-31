# Phase 3: B-roll

> **Status: built (0.3.0, 24 Nov 2026), tried on a public 5:37 Hinglish conversation (12 B-rolls placed, all from the
> right film or person). Not built yet: inserts (a clip with its own sound) and "eyes closed" in the face check.**
> (`editkaro/broll.py`, `assets.py`, `moments.py`, `facecheck.py`, `preview.py`, and V2 in
> `export.py` / `qa.py`; the `broll` skill; the `editkaro-broll-planner` and `editkaro-asset-judge` helpers).
> Built as planned, with these differences:
> - **The command is `broll`** (`find` already finds words), with `--plan`, `--check`, the search, `--place`,
>   `--library [--clean]`.
> - **Anchors are a line and the words said** (`{"line": "L101", "say": "the new Batman movie"}`); code finds the
>   word numbers, so the planner never copies them.
> - **Not built yet:** inserts (a film clip playing with its own sound between two lines; the planner isn't offered
>   them), eyes closed in the face check (needs a face-landmark model), subtitle search (`dialogue`), the 2 s
>   handles on stills, and a spoiler rule for your own film copy.
> - **The strong / weak thresholds** start at z 3 / 2 and are to be calibrated on real items (your video).
> - Search copies stay in the library until `broll --library --clean` (the contact sheets need their frames).

- **Commands (as planned then):** `plan <project>` and `find <project>`. What was built is one command, `python run.py broll <project>` with switches: [usage.md](usage.md)
- **Build time:** about 1-2 weeks
- **Helper agents:** `.claude/agents/editkaro-broll-planner.md` (reads one part of the transcript and
  plans it) and `.claude/agents/editkaro-asset-judge.md` (looks at contact sheets and picks clips)
- Editing words (B-roll, V2, marker, contact sheet, handle ...) are explained in `glossary.md`.
  Sources, licences and Content ID are explained in `assets-and-copyright.md`.

> **A name to settle when building.** Phase 1 already has `python run.py find <project> "exact phrase"`
> (it finds where a phrase was said). Two choices: `find <project>` with no phrase runs the asset search
> and `find <project> "<phrase>"` stays the phrase search; or the asset search gets its own name (for
> example `python run.py broll <project>`). This page writes `find`, as in the brief; the choice is made
> with you when Phase 3 starts.

---

## 1. The goal in plain words

When you name something, the viewer should **see** it.

> You say: "Take the new Batman movie, usme bhi yahi hua tha."
> For three seconds the viewer sees Batman walking in the rain, from the official trailer, while your
> voice continues. Then your face is back.

Phase 3 does this through the whole video:

- **Illustrate what you talk about:** a clip from the film you review, a clip of a film you mention,
  a poster or a still, a painting, a stock shot of a generic thing.
- **Cover moments where your face doesn't look good:** eyes closed, looking down at notes, out of
  frame, out of focus. These get B-roll when something fitting exists.
- **Leave GIF slots:** where a meme or reaction GIF would fit, a blue marker and a to-do line say what
  kind ("a facepalm GIF, 1.5 s"). You add it in Resolve. A file from your own meme folder is placed
  only when it clearly fits.
- **Never guess.** If EditKaro can't find the right picture, or the match is weak, it places nothing.
  It puts a purple marker at that spot and a line on your to-do list: "I couldn't find X: please add it
  at 4:31." A missing picture costs you a minute; a wrong picture (the wrong film, the wrong
  character) can embarrass you in front of your viewers.

**What you get:**
- the B-roll on track V2 of your Resolve timeline, at full quality, every clip editable;
- an MP4 preview where the B-roll plays, and a labelled **placeholder card** shows wherever you still
  have to add something;
- `todo.md`: every missing clip and GIF slot, with times and what to add;
- `credits.md`: every asset used, its source, licence and times.

---

## 2. Inputs and outputs

### 2.1 Inputs

| Input | Where it comes from |
|---|---|
| The clean timeline and transcript | Phase 1: `timeline.json`, `transcript/words.json` (`cut` must have run) |
| The style card | Phase 2: `styles/movie-review/style.json` (without it, built-in defaults are used and the review report says so) |
| The film you review | `project.json` → `"film"`: title and year (Claude asks you once if the transcript doesn't make it clear) |
| Your copy of the film (optional) | a file path you give; read in place, never copied |
| Subtitle files (optional) | `.srt` files you give, for the film you review or a film you mention |
| Your meme and GIF folder (optional) | `settings.json` → `"meme_folder"` (one folder per emotion, see section 3.7) |
| Your own files (optional, 0.6.0) | `output/<project>/mine/`: `P8.mp4` / `P8.jpg` / `G3.gif` fill that marker; other files (`01-website.mp4`) go to the planner as YOUR FILES (section 3.4) |
| Your edit instructions (0.6.0) | said while recording ("Cursor ki website yahan dikhana"), found by `takes`, cut out by the cut decisions; the planner input lists the `show` and `note` ones as INSTRUCTIONS |
| Your rules | `rules.md` (from Phase 5, once it exists) |
| API keys | TMDB, Pexels, Pixabay: free keys, kept in a private file outside git; asked for the first time they are needed |

### 2.2 Outputs

```
output/<project>/
  broll/
    face.json             stretches where your face doesn't look good (code)
    plan-input.txt        what the planner reads (code)
    parts/plan-part-NN.txt, plan-part-NN.json   (long videos: one part per helper)
    finds.json            the candidates found for every plan item (code)
    sheets/S01.jpg ...    contact sheets for the asset judge (code)
    judge-input.txt       the text that goes with the sheets (code)
  plan.json               the B-roll plan (Claude)
  picks.json              the chosen candidate and trim for each item (Claude)
  todo.md                 the manual to-do list
  credits.md              every asset used (see assets-and-copyright.md, section 7)
  timeline.json           now with V2 and blue/purple markers
  preview.mp4             the preview with B-roll and placeholder cards (see section 3.10)
  resolve/timeline.otio, resolve/timeline.xml   now with V2 and the new markers
  resolve/candidates.otio the weak matches, so you can drag one in if you like it
  resolve/media/          Linux edit copies of the used asset pieces
  review.md               gains a "B-roll" section
```

The **asset library** (shared by all projects) lives outside the project: see section 3.9.

### 2.3 Timeline tracks and markers this phase fills

| Track or marker | What Phase 3 puts there |
|---|---|
| **V2** (B-roll) | every placed clip, still and meme, at full quality |
| V1 and A1 | changed only by **inserts** (a film clip that plays with its own sound between two of your lines, which adds time; see section 2.6). The clip's sound goes on A1, where your voice is silent at that moment |
| **Blue markers** | GIF slots, with a length |
| **Purple markers** | B-roll still needed: nothing found, or only a weak match |
| Yellow markers | B-roll that was placed although the planner marked it unsure ("is a meme right here?") |
| Red markers | unchanged, from Phase 1 |

Proposed extra marker fields (to agree with the Phase 1 format when building): `"id"` (P12, G3),
`"dur"` (the length of the missing piece, so Resolve shows the marker as a span), and `"by"`
(`"cut"`, `"broll"`, `"polish"`), so each step replaces only its own markers when it runs again.

### 2.4 `broll/face.json` (code)

```json
{
  "version": 1,
  "sampled_fps": 4,
  "reference": {"sharpness": 182.0, "face_height": 0.38, "brightness": 121.0},
  "stretches": [
    {"id": "F7", "part": 1, "src": [1531.00, 1534.40], "clean": [612.40, 615.80],
     "why": ["looking_down"], "worst": 0.81, "note": "looking down for 3.4 s (notes?)"},
    {"id": "F9", "part": 1, "src": [2010.20, 2012.40], "clean": [700.00, 702.20],
     "why": ["eyes_closed", "blur"], "worst": 0.66, "note": "eyes closed 0.9 s, then blurred"}
  ]
}
```

`reference` holds this video's own typical values; problems are measured against them, not against a
fixed number, because lighting and cameras differ.

### 2.5 `broll/plan-input.txt` (what the planner reads)

```
FILM: Ramayana (2026), the film you review. Your copy: none. Subtitles: none.
STYLE movie-review: face 35 % (28-45); named film -> 2-4 s within 0.5 s; movie clips 2-5 s;
  memes ~0.8/min, on jokes; longest face stretch ~12 s.
RULES: R2 no memes during serious story parts. R3 prefer the official trailer over song videos.
FACE (cover if possible): F7 10:12.4-10:15.8 looking down | F9 11:40.0-11:42.2 eyes closed, blur
INSTRUCTIONS (you said these to your editor while recording; the words are cut out; ...):
  G12 show at 2:31.0 (after L44 and before L45): show the Cursor website  [said: "yahan pe Cursor ki website dikhana"]
YOUR FILES (output/<project>/mine/; use them first, ...): 01-website.mp4 (video 14.2 s); 02-dashboard.png (picture)
LINES (clean time | raw time)
L101  5:12.4-5:16.0 | 20:31.4  "Take the new Batman movie, usme bhi yahi hua tha."
L102  5:16.0-5:21.3 | 20:35.0  "Hero ka introduction hi itna late aata hai ki..."
L103  5:21.3-5:24.9 | 20:40.3  "VFX dekh ke toh main hi confuse ho gaya."
```

One line per sentence, with clean and raw times, exactly like Phase 1's `transcript.txt`. Long videos
are split into parts of about 20 minutes (with a little overlap), one per planner helper.

### 2.6 `plan.json` (Claude's plan)

```json
{
  "version": 1,
  "project": "ramayana-review",
  "made": "2026-12-08",
  "style": "movie-review",
  "film": {"title": "Ramayana", "year": 2026, "tmdb_id": null, "own_copy": null, "subtitles": null},
  "items": [
    {
      "id": "P12",
      "type": "broll",
      "anchor": {"line": "L101", "words": [5123, 5126], "say": "the new Batman movie", "src": 1231.42},
      "lag": 0.3,
      "dur": 3.0,
      "dur_range": [2.0, 4.0],
      "layout": "full",
      "sound": "off",
      "kind": "movie_clip",
      "what": "The Batman (2022): Batman walking in the rain",
      "subject": {"type": "referenced_film", "title": "The Batman", "year": 2022},
      "look_for": ["a man in a dark bat costume walking in heavy rain at night",
                   "Batman in the rain in a dark city street"],
      "also_ok": "any shot of Batman in costume from this film",
      "dialogue": null,
      "search": ["The Batman 2022 rain scene", "The Batman official trailer"],
      "sources": ["youtube_scene", "trailer", "tmdb"],
      "priority": 1,
      "covers": [],
      "reason": "named film; the card says named films get 2-4 s within 0.5 s",
      "sure": true
    },
    {
      "id": "P13",
      "type": "insert",
      "anchor": {"line": "L118", "words": [5410, 5418], "say": "aur teaser mein Ravan kehta hai", "src": 1302.10},
      "position": "after",
      "dur": 4.0,
      "dur_range": [3.0, 5.0],
      "layout": "full",
      "sound": "on",
      "kind": "movie_clip",
      "what": "Ramayana (2026) teaser: Ravan speaking his line",
      "subject": {"type": "reviewed_film", "title": "Ramayana", "year": 2026},
      "look_for": ["a powerful king with a crown speaking angrily, close-up"],
      "also_ok": null,
      "dialogue": "<the line, as you quoted it>",
      "search": ["Ramayana official teaser"],
      "sources": ["own_copy", "trailer"],
      "priority": 2,
      "covers": [],
      "reason": "you introduce the line; the card shows these channels let the film speak here",
      "sure": true
    },
    {
      "id": "G3",
      "type": "gif_slot",
      "anchor": {"line": "L103", "words": [5140, 5144], "say": "VFX dekh ke toh", "src": 1239.70},
      "lag": 0.2,
      "dur": 1.5,
      "layout": "full",
      "emotion": "facepalm",
      "gif_kind": "reaction GIF",
      "describe": "a facepalm GIF",
      "from_folder": true,
      "priority": 2,
      "reason": "joke about the weak VFX",
      "sure": true
    },
    {
      "id": "P14",
      "type": "face_cover",
      "face": "F7",
      "anchor": {"line": "L152", "words": [6301, 6318], "say": "jungle mein jab woh jaate hain", "src": 1531.00},
      "lag": 0.0,
      "dur": 3.4,
      "dur_range": [3.0, 4.0],
      "layout": "full",
      "sound": "off",
      "kind": "movie_clip",
      "what": "Ramayana (2026) trailer: Ram and Sita walking in the forest",
      "subject": {"type": "reviewed_film", "title": "Ramayana", "year": 2026},
      "look_for": ["a man and a woman in ancient Indian clothes walking in a forest"],
      "also_ok": "any calm forest shot from this film",
      "dialogue": null,
      "search": ["Ramayana official trailer"],
      "sources": ["own_copy", "trailer", "wikimedia"],
      "priority": 2,
      "covers": ["F7"],
      "reason": "you look down at your notes for 3.4 s; the line is about the forest exile",
      "sure": true
    },
    {
      "id": "K2",
      "type": "keep_face",
      "anchor": {"line": "L200", "words": [8010, 8090], "say": "mera final verdict yeh hai", "src": 2101.50},
      "dur": 14.0,
      "reason": "your verdict: the viewer should see your face, even past the card's 12 s"
    }
  ],
  "skipped": [{"line": "L160", "why": "serious story part: rule R2, no memes here"}],
  "notes": "two lines name films I could not identify (L171, L188): listed for you to check"
}
```

| Field | Meaning |
|---|---|
| `id` | `P` = picture, `G` = GIF slot, `K` = keep the face; numbered through the video |
| `type` | `broll` (over your voice), `insert` (plays between two lines with its own sound; adds time), `gif_slot`, `face_cover`, `keep_face` |
| `anchor` | the words it belongs to: line number, word numbers in `words.json`, the words themselves, and their raw time. Items are tied to **words, not seconds**, so they stay in place when the clean cut changes |
| `lag` | seconds from the first anchor word to the picture (negative = before); the card's target if left out |
| `position` | inserts only: `before` or `after` the anchor line |
| `dur`, `dur_range` | the wished length, and what is acceptable |
| `layout` | `full` (B-roll fills the frame), `side` (a smaller picture beside your face) or `corner` (1.1.0: a small picture, 30 % of the frame, in a corner, where you ask for one: `"asked": true`, else `--check` makes it full screen, EK-019; `corner`: `top-right` (default), `top-left`, `bottom-right`, `bottom-left`) |
| `sound` | `off` (default: your voice continues) or `on` (inserts only) |
| `kind` | `movie_clip`, `still`, `poster`, `stock`, `art`, `screenshot`, `text_card` |
| `what` | what the viewer should see, in plain words; this is what the judge checks against |
| `subject` | what it is about: `reviewed_film`, `referenced_film`, `person`, `art`, `place`, `thing`, with title and year for films; 1.2.0: `who`, the character and the actor the clip shows ("Hanuman (Dara Singh)"), for fan edits and GIFs |
| `clip_kind` | 1.2.0: `scene` (a specific event: that exact scene; looked harder for when not found) or `vibe` (someone only introduced: footage in the video's mood) |
| `fan_search`, `gif_search` | 1.2.0, optional: the searches for the ladder's fan-edit and GIF steps (otherwise made from `who`) |
| `look_for` | 1-3 short **English** descriptions of the picture, for the image-text model |
| `also_ok` | a looser description the planner accepts if the exact moment can't be found; `null` = only the exact moment |
| `dialogue` | a line to search for in subtitles (only when you quoted it or a subtitle file exists) |
| `search` | search phrases for YouTube and the image APIs |
| `sources` | 1.1.0: links to look inside first (your references: YouTube, a post on X, a picture's address; see section 3.4) |
| `priority` | 1 = must (a named film), 2 = good, 3 = nice to have |
| `covers` | face stretches this item also hides |
| `emotion`, `gif_kind`, `describe`, `from_folder` | GIF slots: the feeling, the kind of GIF, the to-do text, and whether your folder may fill it |
| `face` | face covers: the face stretch it answers |
| `reason`, `sure` | why, in one line; `sure: false` places it with a yellow marker so you check |

### 2.7 `broll/finds.json` (code)

```json
{
  "P12": {
    "status": "strong",
    "tried": [
      {"source": "youtube_scene", "query": "The Batman 2022 rain scene", "results": 8, "kept": 3},
      {"source": "trailer", "query": "The Batman official trailer", "results": 5, "kept": 1}
    ],
    "candidates": [
      {"c": "C1", "asset": "yt:Xa1bC2dE3f", "title": "The Batman - Main Trailer", "official": true,
       "in": 61.80, "out": 64.80, "shot": [60.92, 66.30], "score": 0.31, "z": 3.6, "subs": false,
       "text_area": 0.0},
      {"c": "C2", "asset": "yt:Pq9Rs8Tu7Vw", "title": "Batman rain scene HD", "official": false,
       "in": 12.40, "out": 15.40, "shot": [11.90, 16.00], "score": 0.29, "z": 2.9, "subs": false,
       "text_area": 0.04}
    ],
    "suggest": "C1",
    "sheet": "broll/sheets/S04.jpg"
  },
  "P18": {"status": "none", "tried": [{"source": "trailer", "query": "Ramayana official trailer", "results": 4, "kept": 2}],
          "candidates": [], "suggest": null, "sheet": null}
}
```

`status` is `strong`, `weak` or `none` (section 3.5, step 9). `z` says how far a shot stands out from the
rest of its source (section 3.5, step 6).

### 2.8 `picks.json` (Claude's choices)

```json
{
  "picks": [
    {"item": "P12", "pick": "C1", "in": 62.10, "out": 65.10, "sure": true, "why": "Batman walking in rain, clear"},
    {"item": "P14", "pick": "C4", "sure": true, "why": "no forest shot in the trailer; the public-domain painting of Ram and Sita in the forest fits"},
    {"item": "P22", "pick": null, "why": "C1 and C2 show Ravan, not Hanuman: wrong character"},
    {"item": "P23", "pick": "C2", "sure": false, "why": "looks like the right scene, but an unofficial upload"},
    {"item": "G3", "pick": "M2", "sure": true, "why": "your facepalm/02.gif fits the joke"}
  ],
  "quick_check": {"ok": ["P15", "P16", "P19"], "reject": [{"item": "P21", "why": "shows the wrong character"}]},
  "notes": ""
}
```

`pick: null` means nothing fits (the wrong film, person, character or scene): a purple marker and a to-do line
with the judge's reason. A pick with `sure: false` means probably right but not certain: it is never placed; it
waits in `resolve/candidates.otio` (the judge's own choice and trim), with a purple marker and a to-do line saying
why the judge wasn't sure. A new search (`--again`) renumbers the candidates, so it removes the old answers and the
judges look again; a search that finds nothing new keeps them.

### 2.9 The asset library's records (010: in `~/.cache/editkaro/library.db`)

Until 2.1.0 these records were `~/.cache/editkaro/assets/index.json`. Since task 010 they live in the library's
database (`editkaro/library.py`, SQLite): one row per source with its whole record as below (`sources.data`), its
shots, its map's stretches as `moments`, and its uses as `uses` (the same place used again the same day is one use).
`assets.index()` still gives this shape, so every step reads it as before. `python run.py library --to-json` writes
`index.json` (and each source's `map.json`) from the database again.

```json
{
  "version": 1,
  "assets": {
    "yt:Xa1bC2dE3f": {
      "source": "youtube",
      "url": "https://www.youtube.com/watch?v=Xa1bC2dE3f",
      "title": "The Batman - Main Trailer",
      "channel": "<the studio's official channel>",
      "official": true,
      "film": {"title": "The Batman", "year": 2022, "tmdb_id": 414906},
      "kind": "trailer",
      "licence": "studio copyright; used as short review clips",
      "duration": 172.6, "fps": "24000/1001", "width": 1920, "height": 1080,
      "shots": "yt/Xa1bC2dE3f/shots.json",
      "fingerprints": {"model": "<siglip model name>", "file": "yt/Xa1bC2dE3f/frames.npy"},
      "subtitles": null,
      "pieces": [{"in": 59.8, "out": 68.3, "path": "yt/Xa1bC2dE3f/piece-59.8-68.3.mp4", "height": 1080}],
      "fetched": "2026-12-08",
      "expires": null,
      "used": [{"project": "ramayana-review", "item": "P12", "in": 62.10, "out": 65.10, "date": "2026-12-08"}],
      "in_use": true
    },
    "tmdb:414906:backdrop:abc.jpg": {
      "source": "tmdb", "url": "https://www.themoviedb.org/movie/414906", "title": "The Batman (backdrop)",
      "licence": "studio image via TMDB API: credit TMDB; non-commercial terms (see assets-and-copyright.md)",
      "file": "tmdb/414906/backdrop-abc.jpg", "fetched": "2026-12-08", "expires": "2027-06-08", "used": []
    },
    "wikimedia:Ram_and_Sita_painting.jpg": {
      "source": "wikimedia", "url": "https://commons.wikimedia.org/wiki/File:...", "title": "Ram and Sita in the forest",
      "author": "Raja Ravi Varma", "licence": "Public domain", "credit_line": "Raja Ravi Varma, public domain",
      "file": "wikimedia/Ram_and_Sita_painting.jpg", "fetched": "2026-12-08", "expires": null, "used": []
    },
    "mine:facepalm/02.gif": {
      "source": "your_folder", "path": "/home/you/memes/facepalm/02.gif", "emotion": "facepalm",
      "licence": "your folder, licence unknown", "duration": 1.8,
      "fingerprints": {"model": "<siglip model name>", "file": "mine/facepalm-02.npy"}, "caption": "", "used": []
    }
  }
}
```

### 2.10 What Phase 3 adds to `timeline.json`

```json
{
  "media": {
    "a7": {"path": "/home/you/.cache/editkaro/assets/yt/Xa1bC2dE3f/piece-59.8-68.3.mp4",
           "edit_copy": "/abs/output/ramayana-review/resolve/media/a7.mov",
           "duration": 8.5, "fps": "24000/1001", "kind": "asset", "asset": "yt:Xa1bC2dE3f", "offset": 59.8},
    "a9": {"path": "/home/you/.cache/editkaro/assets/wikimedia/Ram_and_Sita_painting.jpg",
           "edit_copy": null, "duration": null, "fps": null, "kind": "still", "asset": "wikimedia:Ram_and_Sita_painting.jpg"}
  },
  "tracks": {
    "V2": [
      {"media": "a7", "src_in": 2.294, "src_out": 5.297, "rec_in": 312.60, "plan": "P12", "layout": "full",
       "label": "P12 The Batman: Batman in the rain"},
      {"media": "a9", "src_in": 0.0, "src_out": 3.40, "rec_in": 612.40, "still": true, "plan": "P14",
       "layout": "full", "label": "P14 Ram and Sita (painting)"}
    ]
  },
  "markers": [
    {"at": 321.84, "dur": 1.5, "color": "blue", "name": "G3 GIF slot",
     "note": "a facepalm GIF, about 1.5 s (the joke about the VFX)", "id": "G3", "by": "broll"},
    {"at": 371.00, "dur": 3.0, "color": "purple", "name": "P18 B-roll needed",
     "note": "I couldn't find: Ramayana (2026), Hanuman's leap. Tried the official trailer and 2 teasers. Please add 3 s on V2.",
     "id": "P18", "by": "broll"}
  ]
}
```

- `src_in` / `src_out` are times inside the piece, snapped to **the asset's own frame grid**; `rec_in`
  is snapped to **the timeline's frame grid**. `offset` maps piece time back to the original source
  (for `credits.md`).
- A still has no frame rate; its length is a whole number of timeline frames.

### 2.11 `todo.md`

```markdown
# To do by hand: ramayana-review (Phase 3, 2026-12-08)

2 pictures missing, 1 weak match, 3 GIF slots. Each line also has a marker in Resolve.
Times: clean video (raw recording).

## B-roll I couldn't find (purple markers)
Have one yourself? Put it into `mine/` named after its marker (`P18.mp4`, `.jpg` or `.png`), then run
`broll --place`: it goes in by itself.

- [ ] P18 at 6:11.0 (raw 22:47.3), 3 s, must-have: Ramayana (2026), Hanuman's leap across the sea.
      Tried: the official trailer and 2 teasers; nothing showed it. Please add a clip on V2.
- [ ] P22 at 7:02.4 (raw 25:10.8), 2.5 s: only a weak match. My best guess is in the "candidates"
      timeline (teaser 1:12.0-1:14.5); I'm not sure it shows Hanuman.
- [ ] P25 at 8:40.2 (raw 31:02.0), 3 s: a packed single-screen cinema hall at night. Nothing found (tried: stock,
      wikimedia). Or make it with an AI video tool: "16:9, cinematic, a slow push-in, soft natural light. a packed
      single-screen cinema hall at night. Nobody speaks, mouths stay closed; no logos, no visible branding, no text
      on screen. Ambient room sound only, no dialogue, no music."

## GIF slots (blue markers)
- [ ] G3 at 5:21.8, 1.5 s: a facepalm GIF (the joke about the VFX).
- [ ] G5 at 9:12.0, 2 s: a slow clap (sarcastic praise of the dialogue).

## Optional: face moments with nothing to cover them
- [ ] F9 at 11:40.0, 2.2 s: eyes closed, then blurred. Cover it if you have something.
```

---

## 3. The steps

### 3.1 Commands

The names of the plan. Today they are all one command, `broll` ([usage.md](usage.md)): `plan` is `broll <project> --plan`, `plan --check` is `broll <project> --check`, `find` is `broll <project>`, `find --library` is `library`.

```
plan <project>                            # face check + plan-input.txt (+ parts for long videos)
   (Claude, broll-planner helpers: read the parts -> plan.json)
plan <project> --check                    # check plan.json: anchors exist, fields valid, no clashes
find <project>                            # search, download small, score, contact sheets -> finds.json
   (Claude, asset-judge helpers: look at the sheets -> picks.json)
find <project> --place                    # check picks, fetch full-quality pieces, lay V2 + markers,
                                          #   write todo.md and credits.md
python run.py render <project>            # the preview, with B-roll and placeholder cards
python run.py export <project>            # Resolve files with V2, markers, candidates.otio
python run.py qa <project>
find --library                            # the asset library: size, counts, expired items
find --library --clean                    # remove expired and over-the-limit items
```

`find` is the long step (downloads and image scoring). It runs in the background, one heavy job at a
time, with progress lines.

### 3.2 What happens, in order

1. **Face check** (`plan`, code): your kept footage is read at 360p, 4 frames a second, through ffmpeg
   (never held in memory). Stretches where your face doesn't look good go into `face.json`
   (section 3.3).
2. **Planner input** (`plan`, code): the clean transcript with clean and raw times, the style card in
   two lines, your rules, the face stretches; split into parts of about 20 minutes for long videos.
3. **The plan** (Claude): one planner helper per part writes its items; code joins them into
   `plan.json` and numbers them. The planner follows these rules (they go in the skill):
   - aim for the card's face share and B-roll lag, but keep your face where it matters (your verdict,
     a strong emotion, a direct appeal to viewers): a `keep_face` item says why;
   - every named film, character or person gets a priority-1 item the first time, priority 2-3 later;
   - `what` must be specific and visual; `look_for` in short English picture words;
   - never invent a scene that may not exist: if unsure the moment exists, describe what a trailer
     would show and fill `also_ok`;
   - memes only where the card puts them (jokes, sarcasm, shock) and never against `rules.md`;
   - face covers get priority 2 and, when possible, a picture that fits the words at that moment;
   - when unsure about an item, `sure: false` (it is placed with a yellow marker for you to check).
4. **Plan check** (`plan --check`, code): every anchor's words exist and are kept in the clean cut;
   lengths within range; no two priority-1 items on top of each other; GIF slot fields complete.
5. **Search** (`find`, code): for each item, the sources in order (section 3.4). The asset library is
   searched first; a source already fingerprinted there is reused without downloading.
6. **Find the moment** (`find`, code): inside each long source, the best shots for the item
   (section 3.5). Result: up to 6 candidates per item, with a strength: strong, weak or none.
7. **Contact sheets** (`find`, code): items that need a choice get a sheet; strong items from an
   official source go on shared "quick check" sheets; items with nothing found get no sheet.
8. **The judge** (Claude): asset-judge helpers look at the sheets, in parallel, and write their picks;
   code joins them into `picks.json`.
9. **Place** (`find --place`, code): picks are checked; the full-quality pieces are fetched (with 2 s
   handles); everything is laid on V2 by the placing rules (section 3.8); blue and purple markers are
   added; `todo.md`, `credits.md` and the "B-roll" section of `review.md` are written. Then the edges of every clip
   are checked (EK-020, `editkaro/clipedges.py`, below).
10. **Render, export, qa** (Phase 1's commands, extended): the preview with placeholder cards; V2 and
    the markers in the Resolve files; `candidates.otio`; Linux edit copies of the used pieces.

**After a change to the clean cut** (`keep`, `remove`, then `cut`): run `find <project> --place`
again. Items are tied to words, so they move with them. No new search and no Claude usage is needed.
Items whose words were removed are dropped and listed in the report.

**When YouTube refuses (EK-017, `editkaro/youtube.py`, `downloads.py`).** YouTube counts the videos one computer opens. In
the search of 22 December 2026 it refused from the 5th of 131 places on; every refusal stopped all downloads for minutes,
the login was used for every video until YouTube ended it, and refused links were skipped for good. Now:
- **The pace:** one YouTube video starts every 6 s (`download_pace_s`), by all downloads together. A look at a video's page
  counts too. Searches and other sites have no pace.
- **Refused** ("too many requests", "try again later", the sign-in check): no YouTube video is opened for 1 minute (then 2,
  then 5). Nothing waits for that: the search takes the next place, Dailymotion, GIFs and the library go on, and each
  refused video stands in a line (`"refused"` in finds.json, with its place). No link is marked gone, and the searches of
  such a place get no verdict in the library's memory.
- **The end of the line:** at the end of the search, up to 3 times, or as soon as a new login file is there, the refused
  videos are fetched one by one, and the places that wanted them are searched again (no web search is asked twice). What
  is still refused then waits for the next `broll <project>`, which tries just these.
- **The login** goes only to a video that asks, without it first. The tool gets a copy, because it writes the file back.
  When YouTube no longer takes it, it is dropped, with one warning that starts with `!!`.
- **An age check** is about the video, not about us: that video waits for a login, YouTube is not rested for it.
- `--place` has nothing else to do meanwhile, so it waits: up to 3 rests, then the place stays open and `todo.md` says why.

**How long it takes (EK-017, `editkaro/estimate.py`).** The search prints it at the start, corrects it every
10 places (or 10 minutes) by its own speed, and says at the end how far off the first number was. `--steps` prints it
without searching. It is places x videos a place x (seconds a video + pictures x seconds a picture), as measured in your
last 3 searches; before the first measured one, the numbers of 23 December 2026: 3 videos a place (2.2 when a place stops at a
clear match), 25 s a video.

**Fewer downloads (EK-017 phase 2, `searchsteps.py`, `broll.py`, `downloads.py`, `standins.py`).**
- **A place stops at its first clear match** (`"stop_at_clear_match"`). Its videos come one at a time, the best title first.
  A clear match (in this video, in your links or in the pool of its person or film) ends the place, and the rest is never
  fetched. At least one video of its own is looked at even when the pool looks clear. A place you search again by name
  (`--again P6`) still looks at every video.
- **A scene known by its title** (`"scene_links"`): for an exact scene, a title that names everyone who must be seen, the film
  and the word "scene", in a video of at most 5.5 minutes, is as good as a hit. Only that video is fetched. When no moment of it
  is clear by itself, the judge gets every shot of it on a sheet.
- **Downloads beside the pictures:** while the graphics card looks through one video, the next ones are fetched: the other
  results of the same step, and the pools of the next two people or films. They keep the pace of 6 seconds. A place
  that stops early takes the ones not started yet back. `"downloads_at_once": 1` = one after the other, as before.
- **`--place --draft`, then `--sharp`:** the small copies the search left stand in for the sharp clips, at the same seconds,
  so polish and the critic start at once. `--sharp` fetches the sharp ones meanwhile and puts them in place; nothing else in
  the timeline changes. The storyboard and the critic's packet say how many are small copies; `export`, `render` and
  `resolve` refuse while one is left.

**The edges of every clip (EK-020, `editkaro/clipedges.py`).** The search finds its shots on a small copy of a video,
and a place in the edit is often a little longer than the judge's trim, so a clip could start or end on a flash of
another shot, a black frame or a channel's end card. At the end of `--place` the first and last 0.45 s of every clip are
read again from the sharp file, with half a second around them (about 40 s for 140 clips, 4 at a time; what was read is
kept in `broll/edges/`, so the next time only the changed clips are read):
- a cut or a black frame there: the clip moves inside its own shot; its place in the edit stays the same;
- the shot is too short for its place: the clip gets a little shorter, only next to your face and never under 0.8 s;
  when that isn't possible a NOTE names it, so another moment is chosen;
- the same shot in two places (also from two uploads, one darker, smaller or with bars): a NOTE names both; nothing is
  taken out. One clip going on in the next place is not a repeat;
- `broll/all-clips-01.jpg` ...: the first, middle and last picture of every clip as placed, to look over at once.

Glows, lightning and explosions are not cuts. A cut between two very similar pictures can be missed: that clip stays as
it was. The way back: settings `"clip_edges": false`.

### 3.3 Face quality: how it is measured

| Problem | How it is measured | Flagged when |
|---|---|---|
| Eyes closed | eye openness from face landmarks (a landmark model: to research, section 5) | closed for more than 0.5 s (a normal blink is 0.1-0.4 s) |
| Looking down or away | head angle from YuNet's five face points (eyes, nose, mouth corners) | down or away for more than 1.0 s |
| Out of frame | no face found, or the face box cut by the frame edge | more than 0.5 s |
| Out of focus or blurred | sharpness of the face area, against this video's typical value | below 50 % of it for more than 1.0 s |
| Too far away | face height, against this video's typical value | below 60 % of it for more than 1.0 s |
| Too dark | face brightness, against this video's typical value | below 60 % of it for more than 1.0 s |
| Odd expression | hard to measure reliably | not automatic at first; optionally Claude looks at one sheet of the 20 worst-scored moments; your Phase 5 corrections teach the rest |

Flags less than 0.5 s apart are joined; stretches shorter than 0.8 s are dropped (a cover that short
looks jumpy). Only the parts kept in the clean cut are checked. Every threshold sits in one place in
the code, with a comment saying why.

### 3.4 Where assets come from, in order

| Subject | Example | Tried in this order |
|---|---|---|
| The film you review | "Ramayana" | your copy (if given) → its official trailers, teasers, songs and clips on YouTube → TMDB backdrops → nothing: purple marker |
| A film or show you mention | "the new Batman" | a YouTube video of that exact scene → its official trailer → TMDB backdrops or poster → purple |
| A person (actor, director) | the film's lead actor | Wikimedia Commons photo → TMDB profile photo → purple |
| Art, myth, history | "Ravan's ten heads" | Wikimedia Commons (public-domain paintings) → the reviewed film's trailer → purple |
| A place or a thing | "a packed cinema hall" | Pexels or Pixabay → Wikimedia Commons → purple |
| A reaction (GIF slot) | facepalm | your meme folder, on a clear match only → GIPHY (1.2.0, with its key; the judge decides) → otherwise a blue marker |

**A documentary (EK-032): old pictures first.** When the kind of video is `documentary`, a person, an event, a place or a thing of the past is
searched in this order (`editkaro/oldsources.py`):
1. **Wikimedia Commons and three museums** (the Metropolitan Museum, the Cleveland Museum of Art, the Rijksmuseum), all free and without a key:
   paintings, manuscripts, photos, coins, buildings. Only pictures that are free to use; long side 1920 dots or more when there are three such.
   Fewer than three pictures: free films of the Internet Archive too (at most 15 minutes long).
2. **Pexels and Pixabay** for a quiet picture or a place today.
3. **YouTube** only when nothing above fits, or when you ask for another look. A scene of a film or serial then keeps its name and year on
   screen, and the critic says so when it is missing.

Each picture keeps **when it was made** and where it is kept. A painting made long after the story says so on the storyboard ("painted about
1590, 400 years after the story"). The judge reads the museum's own text: the right name there beats a nicer picture. Prophets, the Sikh
Gurus and others whom believers do not picture (`data/faith_words.txt`) get a place, a building or a manuscript instead; the first
storyboard asks once, and a picture you gave yourself is always used. For the search a small copy is enough; only the chosen picture is
fetched large. Off: settings `"history_first": false`.

**A voice alone (EK-032): no second without a picture.** `broll --check` lists every stretch without one; `--place` closes what is left: the
picture before stays longer (up to 9 seconds), then another part of the same picture, then a card with the date or the place you say
there. Still nothing: a **red card** on the storyboard with a box for your wish; in the edit the pictures around it go on, so it is never
black. Still pictures always move slowly, in and out by turns, towards what the line is about.

**The ladder (1.2.0).** For a film or a person (the owner: "the first option is YouTube official source or fan made
edits or anything. Then GIF is an easy way out"): your links and official videos, as in the table; when no shot
stands out clearly, **fan edits and scene packs** of the character or actor the item names (`subject.who`, "Hanuman
(Dara Singh)": "Hanuman Dara Singh scene pack 4k" for a scene, "... edit 4k" and "... cute moments" for a mood;
or the planner's own `fan_search`), two videos of each search whose title names the character, the actor or the film;
still nothing clear: **GIFs from GIPHY** (`gif_search`, or the character and the film; up to 4, 2 on the judge's
sheet), each kept as an MP4 looped to 12 s; then pictures; then a purple marker. A GIF from a studio's verified GIPHY
account counts as official (`data/official_channels.txt`); the others are "a GIF on GIPHY, not official" in
`credits.md`, whose description text then says "GIFs via GIPHY". Free key: `keys.json` `"giphy"`.

**GIFs are real sources (2.1.0, vision 012, phase 1).** A short moment rarely needs a video: a GIF has the feel of
video in the size of a photo. So:
- **A GIF from any page works.** Give EditKaro a link to a Tenor page, an Imgur page, a blog, or the GIF file itself
  (`...hanuman.gif`), and it takes the GIF (or the clip the page shows), turns it into an MP4 Resolve can use, and keeps
  the original next to it. A short GIF is played again up to 3 times in its MP4 (the clip gets shorter, never stretched).
  The same GIF from two sites is one source. The researcher's GIF links are read the same way.
- **Short and mood places try GIFs next to the videos.** A place of 5 seconds or less, or one that asks for a mood or
  a reaction, gets GIFs (GIPHY today) on the judge's sheet beside the YouTube clips, and the judge picks the better
  one. An exact scene or event still tries videos first. Settings `"gif_alongside": false` = GIFs only after the
  videos, as before.
- **A small GIF never fills the screen while a video is there (EK-019).** A GIF of 270 lines filled the screen in one edit
  although a video of the same moment was on the sheet. Now a GIF under 480 lines comes after the videos on the judge's
  sheet, marked with its size. The judge may take it only when no video there shows the moment, and must say why
  (`"no_video"`); without that reason it is not placed: a purple card, the GIF in the "candidates" timeline, and a line at
  `--place`. A small picture you asked for, and your own links and files, are never touched. No switch: it is a fix.
- Other video sites: see the part below (phase 3).

**More GIF sources and the GIF hunt (2.1.0, vision 012, phase 2).** A place the videos did not fill tries these, in the
order of the setting `"broll_gif_sources"` (default `["giphy", "tumblr", "klipy", "hunt"]`; `["giphy"]` = as before):
1. **GIPHY**, as before.
2. **Tumblr's fan GIFs** (`assets.tumblr`, your free Tumblr key in keys.json as `"tumblr"`). EditKaro asks Tumblr's own
   interface for public posts under a tag, the way fans write it ("hanuman ramayan", "hanuman", the actor, the film:
   up to 3 tags a place), and keeps the GIFs and short clips in those posts, cut to their first 30 seconds. They are
   fan-made: marked fan, credited to the blog in `credits.md` ("GIFs from Tumblr blogs: ..."). Tumblr's post pages
   refuse programs, which is why this goes through its interface and not the page reader.
3. **KLIPY** (`assets.klipy`, your free KLIPY key as `"klipy"`): the GIF service that took over from Tenor. Its MP4s,
   credited "GIFs via KLIPY".
4. **The hunt** (`python run.py broll <project> --hunt`), the last step and the only one that uses Claude: the
   researcher helpers do by web search what you do by hand ("<the moment> gif", then look through the pages). It is only
   for a place still empty after everything above (no clip and no GIF; a picture alone counts as empty), at most 2 web
   searches a place and `"gif_hunt_max"` (10) a video, exact scenes first, then the shortest places. `--hunt` writes
   `broll/hunt/hunt-NN.txt` (the places, what each needs, what was already tried, its searches); a helper writes
   `hunt-NN.json` (page addresses, at most 3 a place, no search pages); `--hunt --check` checks the numbers; `--hunt`
   again opens each page like a browser (the page reader), keeps the GIFs as MP4s, adds them to their place as
   candidates and makes new judge sheets for those places only. `"gif_hunt": false` (or no `"hunt"` in the order) = no
   web search.

Each source is skipped when the judge's sheet already has 4 good GIFs (a match above average), and a source without its
key is skipped with one line saying how to get the key (docs/installation.md). Tumblr's and KLIPY's results are kept
30 days, then the library forgets them (their terms: not kept for ever), like TMDB's six months.

**Other video sites (2.1.0, vision 012, phase 3).** YouTube is not the only place with footage: old TV serials are often
on Dailymotion, and the Internet Archive has old films, serials and public-domain or community uploads. Neither needs a
key. They are searched in the order of the setting `"broll_video_sites"` (default `["youtube", "dailymotion",
"archive"]`; `["youtube"]` = exactly the search before 2.1.0):
1. **YouTube**, as before (the search steps of 011).
2. **Dailymotion** (`assets.dailymotion_search`, its public interface): when YouTube's steps gave too few clips naming the
   person or the film (the steps' own "enough" test), up to 3 more search steps there. For a TV serial the researcher
   says lives there (the subject's `"site": "dailymotion"` in its answer), Dailymotion is asked first and YouTube only
   when it gave too few.
3. **The Internet Archive** (`assets.archive_search`, `advancedsearch.php`, movies): for old material, meaning a film or
   serial from the year 2000 or before, or one the researcher names (`"site": "archive"`), and only when the sites before
   it gave too few. Items longer than 40 minutes are left (their copies are big); an item of unknown length is left
   when it is over 300 MB.

Their results are filtered like YouTube's: the title must name the person or the film (and no other year), other
creators' reviews and reactions are left out unless official, fan edits are marked fan. They are downloaded with the
same tool as YouTube (yt-dlp): a small copy to look through, full quality only for the piece that is used. The library
knows them as `dm:<id>` (folder `dm/<id>/`) and `ia:<identifier>` (folder `ia/<identifier>/`), and everything the
library does for a YouTube source works for them (what was learned stays when the files are deleted, a deleted copy is
fetched again, a video the site says is gone is not asked again for 30 days). A link of yours or the researcher's to
a Dailymotion video or an Archive item is fetched the same way. `credits.md` names the site, the uploader (the
Dailymotion owner, the Archive's creator) and, for an Archive item that states one, its licence; the description part says
"Some clips from Dailymotion: ..." and "Some clips from the Internet Archive: ...". A site that cannot be reached is
skipped with one line, and the search goes on. Notes: the Archive's copies come as they were uploaded (an episode is
about 150-200 MB), so an old serial's first fetch is slower than a YouTube one.
**Quality on the judge's sheet (1.2.0, `editkaro/quality.py`).** Each found video is measured once, on its 360p search
copy: its best height (YouTube's list of formats), sharp or soft (fine detail against itself at half size; under 0.16:
an old or blown-up picture), and a channel's logo in a corner (edges that stay put while the picture changes). The line
reads "| 1080p, sharp, a mark top-right". A soft, marked or under-720p source counts half a step (z 0.5) less sure, so
the clean one of two right shots comes first; a clearly found match keeps its place. Kept in the asset index
(`quality`, `height`).

**Looking harder (1.2.0, the trailer lesson).** An exact scene not found clearly (not a mood clip, `"clip_kind":
"vibe"`) also gets a sheet with **every shot** of its best official video or linked video (at most 5.5 minutes; 80
frames a sheet, each labelled with its seconds; a long shot every 3 s): `broll/sheets/W-<item>-<C>-1.jpg`, named on a
`WHOLE` line of the judge's file. The judge picks that candidate with `in`/`out` anywhere in it. `broll --look P14`
makes it for any item without a new search (`judge-look-NN.txt`; its answer replaces the earlier one about that item).

Rules for YouTube results:
- **It must name the film.** A result counts only when its title names the film (or the person): the
  name's words in order (a leading "The" may be missing; a long name may differ a little in spelling, "Akele
  Ham Akele Tum"), not as the end of a longer title ("The War of the Roses" is not "The Roses"), and no other
  year in it (a 1989 trailer is not the 2025 film). Pictures of a person need the person's full name in the
  file's title. (The first real trial, 24 Nov 2026, found official trailers of other films for a search:
  "Regretting You" for The Roses, "The Revolutionaries" for Revolutionary Road.)
- **Official first.** A result counts as official when its channel is in `data/official_channels.txt`
  (studios, music labels, and the licensed clip channels Movieclips and Rotten Tomatoes Trailers; you can
  add names) or YouTube marks the channel as verified and the title says "Official". Unofficial uploads
  (fan edits, reaction videos, re-uploads) are used only when nothing official fits, and get a warning.
- A **person** item that wants footage (an interview, a documentary) also searches YouTube, with the same
  name check.
- **Avoid other creators' videos.** Results that look like someone else's review or reaction
  (a face in the corner, a channel logo on screen, words like "review" or "reaction" in the title) are
  skipped.
- **Downloads stay small.** For searching: 360p only. For the timeline: only the used piece plus 2 s
  handles, at full quality (up to your video's height), with yt-dlp's section download.

**Your own files come first (0.6.0).** A file in `output/<project>/mine/` named after an item (`P8.mp4`, `P8.jpg`,
`P8.png`, `G3.gif`) is that item's picture: `broll --place` uses it over anything found or judged (no search, no judge;
a GIF is copied to an mp4 in `broll/mine-copies/`; a clip plays from its start, or from the plan's `"mine_from"`).
Other files there (best named in speaking order, `01-website.mp4`) are listed in the planner's input as YOUR FILES; the
planner gives an item `"mine": "<file name>"` where the words talk about it (no `look_for`, `subject` or `search`
needed). In `credits.md` they are "your own file"; they never enter the shared asset library.

**Your list, once (2.1.0).** Right after `broll --place`, Claude tells you in a few lines what it couldn't find (what
it wants, where in the video, how long), while the finishing touches and the critic run: no more searching for it. You
look; a file you put into `mine/` (named after the place) goes in. Found nothing either? Say "not found": the place
gets `"none_found": true` in `plan.json`, and `--place` puts in the best match there is (the judge's unsure one), or
leaves your face (no purple card). The critic never scores your own files or those places: they go on your list as
"your own picture (the best you found): not scored", so the rounds of fixes don't loop on what nobody can find.

**Your own links (1.1.0).** project.json `"references"` (`[{"for": "Dara Singh", "url": "..."}]`) are listed in
the planner's input (REFERENCES); the planner puts each on the items whose moment it may hold, as `"sources"`. The
search looks through each linked video whole, like a trailer (YouTube, other pages yt-dlp knows), takes a post on X
(its video, or its photos through X's public embed data, no login; since December 2026 X answers "Forbidden" there, so
a post of photos gives nothing: give the picture's own address, right-click > "Copy image address") and a picture's
address, and adds what it finds to
its own finds: up to 2 of the sheet's first 4 places go to your links. The sheet marks them "THE OWNER'S OWN LINK"
and shows every clip's height (720p, 1080p); the judge prefers them when they show the moment, and a sharper clip
over a blurry one, with any watermark off the main subject.
2.1.0, your links first: each of your links is always among the first 4 clips the judge sees for a place of that
person (the judge may still say it doesn't show the moment, then the next one). A reference reaches every place of
that person by itself when the search runs (by the person's name as whole words in the place's subject, or in its
words when it has no named subject; "Hanuman (Dara Singh)" matches "Hanuman" or "Dara Singh"), also a link you add
after the plan. A new or changed link means those places are searched again, and `broll` says so ("a new link for
Sita: 3 places searched again"); `broll --check` tells you before the search. The judges' answers about other places
stay. A link that gives nothing is printed and skipped.
A link to a video from an official channel (Marvel's own trailer, DC's own scene: `data/official_channels.txt`) counts
as official, as if the search had found it: `credits.md` gives it the studio's copyright line, with no warning (1.1.2).
A link is always shown on a judge's sheet, never only as a quick check.

**How the planner searches (1.1.0, the owner's way):** besides trailers, fan edits, song edits, scene packs, ads and
photoshoots of the person, and the actor's other films and shows when the film itself has nothing; never a role
where the actor plays a child, under a glamour line; adults only, nothing nude.

**A prompt for what nobody can find (0.6.0).** A purple marker for a thing or a place (never a real film or person,
and never a screenshot or poster, which are pictures of something real) gets a ready prompt in `todo.md` for an AI
video tool of your choice: the frame's shape (16:9 or 9:16), a slow push-in, soft natural light, what to show, "mouths
closed, no logos, no text on screen, ambient sound only". EditKaro itself never calls a paid generator.

**The researcher (1.5.0).** Between the plan and the search, `broll <project> --research` groups the plan's places
by subject (the actor, else the character, else the film: a character and the actor herself share one pool) and
writes `broll/research/research-NN.txt`, 3 subjects a file: the video's kind and mood, then per subject its places
(time, length, an exact scene or a mood, what it should show, what he says), his own links, and what the library
already knows of it. One `editkaro-broll-researcher` helper per file (with web search) writes `research-NN.json`:

```json
{"subjects": [{"key": "dara-singh", "need": "variety",
   "works": [{"title": "Ramayan", "year": 1987, "why": "his Hanuman: the scenes the video describes"}],
   "links": [{"url": "https://www.youtube.com/watch?v=...", "kind": "compilation", "what": "best moments, 6 min", "for": []}],
   "searches": ["Ramayan 1987 Hanuman best scenes"],
   "items": {"P7": {"look_for": ["a man in a monkey costume flying with a mountain"], "fan_search": ["..."], "gif_search": "..."}},
   "not_found": "", "notes": ""}]}
```
`broll --research --check` names any problem (a search page instead of a video, a place of another subject, too many
links). With none left (2.1.0, vision 009) it looks at every link together, 4 at a time and nothing downloaded: a video
site's page gives its title, channel, length and height (kept in the library: the search asks no more); any other link
gets one plain request. A link the site itself calls gone (removed, private, unavailable; a page's 404) is dropped from
its subject (`"dropped_links"` with why) and marked gone in the library; a network error never drops one; an hour or
more (or a "scene" of 20 minutes) is named as a big download. Settings `"check_links": false` = as before. The search then builds each subject's **pool** (sources mapped for an earlier video, the researcher's links,
its YouTube searches; at most 6 new sources for `variety`, 3 for `exact`, 2 for `brief`) and searches it for every
place of the subject, next to the official videos. Every pool source gets a **map** (in the asset library: `{"by",
"made", "stretches": [{"a", "b", "who", "what", "mood", "shot", "bad"}]}`; until 2.1.0 `<source folder>/map.json`,
since 010 the source's `moments` in `library.db`, kept when the source's files are deleted): Gemini makes
it when keys.json has `"gemini"` (`gemini.py`: a YouTube video by its link, another internet clip as a file; never
the owner's recordings; times moved to the nearest shot cut), else the judges write it from the source's whole sheet.
A place gets up to 2 stretches from the maps among its candidates (by the words of what it shows; a light mood under a
playful video; never a stretch marked bad), and all the pool's sources as `W1`, `W2` ... (numbers kept for good in
`broll/research/pools.json`). The judges get a subject's places in one file (`SUBJECT ...` first, each unmapped source
up to 10 minutes shown whole once, at most 8 such sheets), choose them together (never the same stretch twice) and
write the maps (`"maps"` in judge-NN.json, kept in the library by `--place` or the next search). `"research":
"quick"` (or "quick B-roll") skips all of it; `"gemini": false` (or "no Gemini") leaves Gemini out.

### 3.4a The need and the search steps (2.1.0, vision 011 phase 4)

**The idea.** Before any search, every place that wants footage knows what it needs. The search then goes step by step
and looks at what comes back, like a person who knows what they want, instead of trying other words at random.

**The need** (`need` on the place, in `plan.json`; `python run.py broll <project> --steps` lists them):

| Field | Meaning | Example |
|---|---|---|
| `kind` | `exact` (an event or a scene), `intro` (the person, any fitting footage) or `mood` (a feeling, a reaction) | `exact` |
| `must` | who must be seen (up to 4) | `["Ram", "Ravan"]` |
| `doing` | what happens (empty for an introduction) | `the war, facing each other` |
| `in` | where it most likely is: a film, a show, an ad, an interview | `Ramayan (1987)` |
| `mood`, `nice`, `free` | the feeling; what helps but is never needed; how far it may stray | `epic`, `["close-up"]`, `any moment of their battle` |
| `look` | (EK-019) the look he names: only when his words name one | `clean-shaven`, `sadhu look`, `without the mask` |

The planner writes it (the planner's file says how). Where it did not, `broll --check` makes it from what the plan
already says: the reader's mark of the line (a scene, an introduction, a joke), `clip_kind`, `subject.who` (the
character and the actor), `what` (the second person: "Ram and Ravan", "Batman fighting Superman") and `also_ok`. The
researcher may sharpen it for a place (`items.<id>.need`). The planner's own need wins over code's guess; the
researcher's over both, field by field. A badly made need (a wrong `kind`, `must` not a list) is a PROBLEM in the check.

**A look you name is what the picture shows (EK-019).** You said "clean shaven look mein" and got a bearded picture. So a
look in your words ("clean shaven look mein", "sadhu vaala look", "bina daadhi ke", "in his monk costume") is written into
the place's need, searched for, and printed for the judge (`THE LOOK: ...`), who may only pick a picture that shows it.
Such a place never goes to the quick check, and a library moment covers it only when its words name that look. When two
pictures stand on one line, or a line names two looks ("not with the beard, clean shaven"), code does not guess: the
planner writes the look. This is a fix and has no switch.

**The steps** (the search stops at the first that gives enough; at most `search_steps_max`, 6, YouTube searches a place):

| Step | What | When |
|---|---|---|
| 1. Worked before | a search that found a clip that was picked or used for the same people and the same kind of place, in an earlier video (up to 2; see 3.4c). The specific search still runs after it | if there is one |
| 2. Specific | the people, the film, the year and one word for the scene: `Ram Ravan Ramayan 1987 scene war` | always |
| 3. One detail more or less | too broad: one more detail (once). Too narrow: the year first, then a detail, then the scene word, then the film (at most 2 steps); never the names alone for an event | after the specific search |
| 4. The planner's own words | its `search` list and the film's trailer search (never a near-repeat of what was tried) | still not enough |
| 5. Other names | the actor instead of the character, another spelling (`data/search_words.txt`, `[aliases]`), the name in Hindi letters, the researcher's names | still not enough |
| 6. Fan words | the fan edit and scene pack words of `[fan]`, and the researcher's `fan_search` | still not enough |
| 7. Another kind of source | GIFs today (`broll.other_kind_of_source`: the one place where other GIF sources and video sites plug in) | the videos left the place weak |

- **Too broad and too narrow are measured from the titles.** A result "names everyone" when its title names every
  person in `must` (or the film, when nobody is named), the actor or another spelling counting for the character, and a
  title of another year does not name the film. 6 or more results with at most 1 naming everyone: too broad. Fewer, or
  none naming everyone: too narrow. **Enough** is 2 results naming everyone.
- **No near-repeats.** A search whose words are the same as one already tried (another order, a plural, only a word like
  "clip" or "HD" added or taken away, or a long search 80 % the same) is never run. Planned "one detail more or less"
  steps are meant to be one word away and are allowed.
- **A score before any download.** Each result is scored from its title, channel and length: names everyone (most),
  names the film, a word that fits the kind of need (`scene`, `fight` for an exact scene; `interview`, `behind the scenes`
  for an introduction), official or a fan edit, short for an exact scene (a trailer cuts away, a whole hour is too
  long), the mood in the title. Only the best 4 that name a person who must be seen, or the film, are downloaded.
  `finds.json` keeps each step (`steps`: its words, why, how many results, how many named everyone, the verdict).
- **A place left with nothing says why**, on the purple card, in `todo.md` and in `finds.json` (`diagnosis`): "too broad:
  9 results, none naming Ram and Ravan", "too narrow: nothing at all came back for 6 searches", "no film named in any
  title", "probably not on YouTube: a GIF or your link".
- **`data/search_words.txt`** holds the words (the scene word, the fan words, the moods, the other spellings of names in
  Latin and Hindi letters, the words that change nothing). Add your own; a missing line falls back to the built-in one.
- **The way back:** settings `"search_steps": false` gives the searches exactly as before 2.1.0 (the planner's searches
  and the trailers, 3 at most, then fan edits and GIFs). `"search_steps_max"` is the cap.
- **Checked on real YouTube (titles only, no downloads), 17 Dec 2026:** see Vishwakarma-HQ (EditKaro/tasks/done/011-learning-and-smart-search)
  (task.md, "Result", phase 4).

### 3.4c Searches remembered (2.1.0, vision 011 phase 5)

**The idea.** EditKaro keeps every B-roll search, and what came of it. The next video starts from what worked and skips
what never did, for the same people.

- **What is kept** (in `library.db`, the table `queries`; one row for each search of a place): the words, the site
  (YouTube, Dailymotion, the Internet Archive, GIPHY, Tumblr, KLIPY ...), which step it was and why, how many results
  there were, how many titles named everyone, how many were kept and downloaded, and the people and the kind of need
  of the place. Each search is linked to the sources it found; and for those, whether the judge picked one (and which
  stretch), whether it was used in the edit, and whether it is still in your finished edit (after `learn`). No video or
  GIF is kept in it, only these notes. Deleting downloads never forgets any of it.
- **When:** each place is written right after it is searched; the picks and the uses when the B-roll is placed
  (`broll --place`); "still in your final edit" when you run `learn` after Resolve.
- **A search "worked"** when a clip found by it was picked or used. **It "failed"** when nothing came back, or nothing
  named the people, nothing was kept, and no clip of it was ever picked or used (also not by the same words in another
  place).
- **Step 1, worked before.** A place asks for the searches that worked for the same people, the same kind of need
  (exact, introduction, mood) and the same site, in earlier videos: those in your final edit first, then used, then
  picked, then the newest; at most 2. They run first. **The specific search still runs after them** (one more search):
  a search that worked once is a good start, never the only one.
- **Failed searches are skipped,** only for the same people, the same kind of need and the same site. A search that
  failed for one person is tried for another; one that failed for an exact scene is tried for an introduction. A failure
  older than a year is tried again. Words almost the same as a failed search are skipped too (the no near-repeat rule).
- **The researcher is told both,** per person, 4 lines at most: "SEARCH THAT WORKED ..." and "DON'T SEARCH AGAIN ...",
  in the ALREADY IN YOUR LIBRARY part of its input.
- **The test video** is left out of all of this (kept, shown, never used), as for the findings.
- **Look at it:** `python run.py library --searches [--person NAME]` lists the searches that worked and failed, by
  person. `python run.py broll <project> --steps` shows the step 1 and the skipped ones for each place.
- **An older log** (before 2.1.0) did not say which search found which clip: the clip is then linked to the first search
  of its site that kept anything. That link is marked approximate (`query_sources.approx`).
- **The way back:** settings `"search_memory": false`: nothing is remembered or asked.

### 3.4a Each video's story (2.1.0, vision 010 phase 4)

`broll <project> --place` keeps, for every clip or picture it puts on the timeline, a row in the library's `uses`
(`editkaro/usestory.py`): where it is in the edit (from, to) and in the source (in, out), the line it sits under (L33 and
its words), the layout (full, corner, ring, pile), the judge's reason, the mood of the moment it was cut from and its
status. **The status** is `placed`, then `approved` (you saw the storyboard and did not answer about it), `replaced` or
`removed` (your words, or what you changed in Resolve), or `in_final` (still in your finished edit after `learn`). Placing
again puts an old clip aside: `replaced` (with the source that took its place) or `removed`.
**The events** are rows of the same `findings` table the learning uses (`findings.use`, `findings.event`): approved, the
critic's flag, your replace / remove / change words (from the storyboard, the chat, the studio) and your final edit. No
second table, and nothing new is asked of you or the helpers. A change to a zoom, a sound or a title is not a change to a
clip (it is linked as "asked", never as replaced).
`python run.py library --history <video>` shows the story use by use; `--history <person>` shows that person's clips,
video by video. The test video's story is kept and marked.
**The hints.** When the same change (for example "you replaced 3 grim Ravan clips", or "you wanted 3 full-screen clips
changed") was made 3 or more times in earlier videos of the same kind, the planner's and the judge's input carry one line,
"FROM YOUR EARLIER VIDEOS (a hint, not a rule ...)". They decide for themselves. The test video and the video being made
never count. Settings `"history_hints": false` = no hints.

### 3.4b The library first (2.1.0, vision 010 phase 3)

**The idea.** Everything the research found for earlier videos is kept in the B-roll library (`library.db`). A new video
asks it first: "have I already found a moment of this person that fits?" The library is a shortcut, never a replacement
for the search: for every place the order is **the library, then the internet, then you**.

1. **The library.** A place with a good moment goes to the judge with the best 2 or 3 library moments, nothing else, and
   no internet search. A person whose places all have a good moment (a different moment for each) needs no researcher.
2. **The internet, as before.** A place with no good moment, or whose library moments the judge turned down. Turned-down
   places are searched right away: `python run.py broll <project> --turned-down` (it keeps the judge's reasons in the
   library, searches only those places, and writes sheets for them; the judges look at those sheets only).
3. **You.** The purple card and `todo.md`, as before.

**What counts as "a good moment".** A moment whose `who` names the person (the whole name, another spelling, or the
actor or character linked to them; the exact rule is under "The right person" below), that is not low quality, that
passes the same fit as the maps always had (the video's mood: never crying under a playful video; close or wide; not
marked bad), is at least 60 % as long as the line (shorter than the line goes down a little), and scores enough: for a
mood the person in the video's mood (a light moment under a light video), for an exact scene two matching words of what
happens, **and the source's title must name the film** when the place names one. A moment that names more than 3 people is
a crowd: it is shown to the judge but never counts as covering one person. The words come from SQLite's full-text search
(`words`, BM25) with the related words of `data/library_words.txt` (Hinglish too), and add up to one point.
Another actor's version of the same character (a source titled with the other actress's name, not this one's) is left
out. What happened before moves a moment down by half a point and says so on the judge's line: used in one of your last
3 videos, or a judge passed it over before ("looked": the reason). Nothing is ever hidden because of it.

**The right person, and low quality last (EK-018, `editkaro/lowquality.py`).** In one real edit the library covered 10
places, 8 of them with the wrong clip: one shared first name was enough, or another role of the same actor, or the right
character in the wrong film. Now:

- **A moment is of a person when it names them whole.** One shared word (a surname, a first name) counts only when the
  source's title names the person whole or a film they are in, and never when the word next to it is somebody else's
  name ("Ram Kumar" is not "Ram Gopal"). Another role of the same actor counts only in the place's own film.
- **A place is covered only for sure:** by the full name (on screen or in the title), or by the character together with
  the film. When the plan names the film in what to show, only that film covers it.
- **Every source has a grade** (`quality.grade`): `low` is a best picture under 480 lines, a soft one, a channel's
  watermark on an upload that is not official (an official upload has its own logo: no reason to look elsewhere), or a
  title that says it was filmed off a screen; `good` is 720 lines or more, sharp and clean; the rest is `ok`. GIFs and
  pictures are not graded (small by nature, and they never cover a place). A mark wins
  over the numbers: yours (`library --low`, `--not-low`), then the judge's (`"low": "filmed in a cinema hall"` in its
  `about`). A source nobody measured yet is measured the moment it would cover a place.
- **A low moment never covers.** The place is searched as usual, with one more search made of the low clip's own words
  ("Hanuman Ramayan leaps ocean scene"), official uploads first, and the researcher is asked for the same moment in
  better quality. A clear better clip: the low one is left out. Nothing clear: it is the last of the four on the sheet.
- **The better copy is remembered** (table `better_copies`): `--place` says "P2: a better copy, ..., instead of ...",
  `library --low` lists it. The low moment is not offered there again; for an exact scene, not in any later video either
  (unless the better one disappears).
- **The library's own titles first** (`by_title`): videos in the library that were never mapped have no moments, so the
  library step did not see them. Now a video whose title names the place's film or person and shares a word with the
  place joins the subject's pool (at most 6 a subject), is searched by picture, and the judge reads "IN YOUR LIBRARY, by
  title: W5 ...". No Gemini minutes are spent on them.

`--research --dry` says for each place "better quality searched first; ...", "not covered: no good library moment ("..."
in the library is another person, or another film's)", and which titles are looked through. **Switch:**
`"library_low_last": false` (low clips count like any other). The rule about names has no switch: it is a fix.

**Its own branch first (EK-023, `editkaro/librarytree.py`).** After `python run.py library --tree` every source whose title is
sure has a label: a title, its franchise(s), its type. For a place that names a title, `rank` takes the moments of that title and
the ones not sorted yet; when none of the sorted ones is good, those of the same franchise join; then everything.
- **Sure only.** A title is named whole, not as the start of a longer one ("Ramayan 2"), and a name that is also a plain word or a
  character's needs its year, a place of its own between bars, or somebody of that film beside it. The film kept with a source is
  not used: it is the film of the video it was searched for.
- **Another version is never offered** to a place that names a title: the game's clip for the film, the same character played by
  another actor. A moment that names the place's own actor always may be.
- **The label decides what film a clip is from** where there is one, before the words of its title.
- **What code can't be sure of is read by a helper, once (EK-031, `editkaro/sorttitles.py`, `library --sort-titles`).** The helper gives
  a title and year, a franchise, a type, "none" or "not sure"; the title must exist at TMDB or Wikidata. A franchise alone never hides
  a clip (only another *title* does), so a wrong guess there costs little. A fan dub or a reaction is graded low.
- **Off:** `"library_tree": false`, or a library that was never sorted: the same moments in the same order as before.
- Measured on a copy of a real library (2,208 sources, 142 places of a real plan): the same 50 places covered, none lost; the clip
  that was used in the end is among the 3 offered 45 times of 110 (44 before), the very seconds 27 times (25 before).

**Newer and clearer footage (EK-024, `editkaro/fresh.py`, `sameshot.py`, `linknames.py`).** At a video's first B-roll search:
- **Which titles are due.** The films, shows and games of the plan, by their label in the tree. Each has a row in `checks` (last,
  next, what was found): 7 days for a title of the last 18 months, 30 for the others, `"fresh_days_new"` / `"fresh_days_old"`.
- **Who is asked.** TMDB, one question a title: its official videos in English, Hindi or no language. Then the feeds of at most 3
  official channels: the ones the library's official clips of that title came from, with their id in
  `data/official_channels.txt`. A feed that is down: yt-dlp's list of that channel, once. "Official" is decided by our own list
  alone, never by a word in a title or TMDB's tick. The whole check stops asking after 45 seconds.
- **What fits a place.** It names the character or the actor, or shares a telling word with what the place asks for; a trailer of a
  new title fits a little. At most 2 a title, 8 a video. The place stays covered: the new video joins its subject's pool (fetched at
  the steady pace of EK-017) and the judge reads `NEW, out 17 Dec 2026`.
- **The steps.** `lowquality.step`: low, clear but not official, official. A covered place whose character has nothing official gets
  up to 2 official videos: from the check's own answer, else from one search. At most 6 characters a video, the worst first, and once
  a video (`climbs`). A character filmed in a place that is searched anyway needs no extra search.
- **The same shot.** After a search, the new official videos are laid beside the library's unofficial moments: the fingerprints of
  their pictures, at one shift in time, every picture, 0.97 alike on average, no title card in between. Then the official
  one is offered instead, with the old one's words until it has its own map. `library --clearer` does it for the whole library. The
  judge can say it too: `"same_scene": true`. The old clip stays, also when it is asked for by name.
- **Switches:** `"library_fresh": false`, `"library_climb": false`, "quick B-roll" (both off for that video). An edit that was
  searched before EK-024 is left as it is until `broll <project> --fresh`.

**Everything known about a source is kept**, used or not (`about`: what it is, its vibe, who is in it, its quality;
`looked`: what was seen and not picked, and why). The judge may write both in its answer (`"about"`, `"looked"`); when it
picked nothing for a place its reason is kept on the library candidates it saw. A later video shows them to the judge on
the candidate's line.

**What the researchers get.** `ALREADY IN YOUR LIBRARY` in each subject's input: the earlier research on that person
(the best works, the number of links, the searches, what was not found, with the date), the sources and moments by mood,
which videos used them, which are gone, the places the library already covers and the ones it does not. They search the
web only for what is missing, and their answers are kept (`research`) for every later video.

**A source gone from the internet** with no piece or copy left on this computer is never offered; its place gets the
normal search, and when another source is chosen for it, the library notes `replaced_by` on the gone one. A piece still on
disk still works.

**Files.** `data/library_words.txt` (related words), `broll/research/research-library.json` (the people the library
covers and the places that go to the judge with library moments alone; made by `--research`, removed with
`"library_first": false`). **Switch:** `"library_first": false` gives the research exactly as before 2.1.0.

**By meaning too (2.1.0, vision 010 phase 5).** Words miss a moment written in other words: "Ram aur Sita ka pyaar" and
"a romantic moment in the garden" share no word. A small model that knows Hindi, Hinglish and English (indic-e5-small,
about 58 MB, downloaded once into EditKaro's models folder the first time the library is searched) gives every moment
and every place a meaning, as 384 numbers; two lines that mean the same thing get close numbers, whatever their words.
It is used in two small ways, and nothing else changes:

1. **The order.** Among the moments that already fit (the person, the mood, long enough, the film), the order is half the
   points as before and half the closeness in meaning (Reciprocal Rank Fusion). The judge's line says `meaning 0.62`: a
   hint for the order, never a reason to pick. A moment that only meaning likes is never made "good".
2. **One scene in other words.** An exact scene used to need a matching word. Now the person's one closest moment by
   meaning (0.5 or more), with no word in common, goes to the judge too, marked `(by meaning alone)`; the judge checks
   that the pictures show that scene. It never covers a place alone, so the internet search still runs for it.

What counts as "a good moment" is unchanged, so a place is covered exactly when it was covered before. The first search
of the library works out every moment's meaning (about 20 seconds for 2,700 moments) and keeps it in the library
(`meanings`); later searches take no time, and a moment whose words change gets a new meaning. `python run.py library`
says how many moments have theirs. **Checked on 60 made-up requests** (Ramayan and Mahabharat, in other words and in
Hinglish; the 30 that decided were written before the final version was run): the right moment first 18 -> 23 of 30,
among the 3 shown 22 -> 26, no request worse, no place covered that should not be (Vishwakarma-HQ (EditKaro/tasks/done/010-broll-library/task.md),
"Result", phase 5). **Switch:** `"library_meaning": false` gives words alone, as before.

**Checked on a copy of the owner's library and a copy of the test video's plan, with no downloads and no judges:** see
Vishwakarma-HQ (EditKaro/tasks/done/010-broll-library/task.md), "Result", phase 3.

### 3.5 Finding the moment inside a long source

A trailer is 2-3 minutes of 100+ shots; your copy of a film is 2-3 hours. The moment finder narrows
that down to a few candidates for Claude to choose from:

1. **A small copy.** YouTube sources at 360p. Your own copy is read in place at 360p through ffmpeg;
   it is never copied.
2. **Shots.** The shot detector splits the source into shots (shortest shot 0.4 s, because trailers
   cut very fast and flash a lot).
3. **Sample frames.** Three frames per shot (at 15 %, 50 % and 85 % of it); one frame a second inside
   shots longer than 4 s. Near-black frames (fades) and frames mostly covered by text (title cards such
   as "COMING SOON", found with OCR) are skipped unless the item wants text.
4. **Image fingerprints.** The image-text model (SigLIP or CLIP) turns each frame into a fingerprint,
   in batches on the GPU (or the CPU). Fingerprints and shots are saved in the asset library under the
   source and the model's name, so **each source is processed once, ever**. A full film is about
   3,000-9,000 frames: minutes on the GPU, up to about half an hour on the CPU, once.
5. **Text fingerprints.** Each `look_for` description (and `also_ok`) is turned into a fingerprint by
   the same model.
6. **Scores.** Each frame gets a similarity score with each description; a shot's score is its best
   frame's. Raw scores differ between sources, so the code also computes `z`: how far a shot stands out
   from the typical shot of the same source (its score minus the source's middle score, divided by the
   usual spread).
7. **Dialogue (optional).** When you give a subtitle file, or a source has subtitles, the item's
   `dialogue` is searched in them with fuzzy matching (rapidfuzz), comparing Hindi and Roman spellings
   by sound (Phase 1's `sound_key`). A hit lifts the shots that overlap that subtitle.
8. **Candidates.** The best 6 shots across all sources tried for the item, at least 2 s apart. Each
   gets a suggested trim: the item's length, centred on the best frame, kept inside the shot. If the
   shot is too short, it continues into the next shot only when that one also matches; it never loops.
9. **Strength.** `strong`, `weak` or `none`. Starting values: strong = `z` of 3 or more and clearly
   ahead of the second-best; weak = `z` of 2 or more; otherwise none. These are **calibrated** before
   Phase 3 is called done: about 30 items from your Ramayana video are labelled by hand, and the
   thresholds are set so that "strong" is almost never wrong.
10. **The judge's sheet.** One sheet holds up to 3 items. Each item has a header ("P12 at 5:12.6, 3 s:
    The Batman (2022), Batman walking in the rain; you say: 'the new Batman movie'") and up to 4
    candidates, each shown as two thumbnails (start and end of the trim) with a label: source title,
    official or not, source time, `z`, subtitle hit.
11. **Quick check sheets.** Strong items from official sources show one thumbnail each, 12 items per
    sheet; the judge confirms or rejects each in one word.
12. **The judge's pick.** One candidate and a trim inside it, or `none`. It checks the picture shows
    **what the item says** (or what `also_ok` allows) and is from **the right film**.

Stills work the same way: TMDB's images for a film (often 20-100 posters and backdrops) and Wikimedia
results are fingerprinted and scored; the sheet shows the best 8.

### 3.6 The never-guess rule

- **Weak or none means nothing is placed.** No "close enough" clip ever goes on V2.
- Instead, at the item's spot:
  - a **purple marker** with the item's length and a note (what was wanted, what was tried);
  - a **line in `todo.md`**, with clean and raw times;
  - a **placeholder card** in the MP4 preview;
  - for a pick the judge wasn't sure of, that candidate goes into **`resolve/candidates.otio`**, a second
    timeline, named "P22 weak: <source title>", so you can drag it in if you like it (items nobody judged:
    the best-matching candidate). What the judge rejected never goes there.
- **The wrong film is the worst mistake.** A candidate from an unofficial source must clearly show the
  right film; any doubt makes it weak. The judge's `sure: false` also makes it weak.
- Claude never lowers its bar to fill a gap. If the planner allows a looser picture, it says so in
  `also_ok` up front, not after the search failed.
- The counts (placed, weak, missing) are at the top of `todo.md` and of the "B-roll" section of
  `review.md`.

### 3.7 GIF slots and your meme folder

- **Your folder** (`settings.json` → `"meme_folder"`): one folder per emotion, for example `facepalm/`,
  `shocked/`, `laughing/`, `slow-clap/`, `cringe/`, `angry/`, `sad/`, `confused/`, `mind-blown/`,
  `celebrate/`. A new folder is a new emotion. `.gif`, `.mp4`, `.webm`, `.png`, `.jpg` all work.
- **Indexing:** each file gets a fingerprint (its middle frame), its caption text (OCR) and its length,
  stored in the asset library under `mine:`. Your files are read in place, never copied or uploaded.
- **A clear match** places the file itself: the slot's emotion has a folder with files; the best file
  stands clearly ahead of the others for the slot's `describe`; and it hasn't been used in this video
  (and preferably not in your last 3 videos). It goes on V2 (a GIF is turned into a short video copy
  first, so Resolve's GIF support doesn't matter), and `review.md` lists it under "placed from your
  folder" so you can swap it.
- **No file of that feeling** (1.2.0): GIPHY's GIFs for the slot (`gif_search`, else "<emotion> reaction"), when
  the GIPHY key is there; the judge picks one or none.
- **Anything else** is a GIF slot: a blue marker with the slot's length, a `todo.md` line (with a GIPHY search link),
  and a small placeholder card in the preview.
- **Length:** the card's meme length (usually 1-2.5 s); a GIF may loop to fill it; a video never loops.

### 3.8 Placing on the timeline

- **Start** = the first anchor word's start + `lag` (the card's target if not given), on the frame grid.
- **End**: within `dur_range`, nudged by up to 0.3 s to land in a gap between words.
- **Hide jump cuts:** if a cut on V1 (from Phase 1) is within 0.5 s of a B-roll's edge, the B-roll is
  stretched to cover it (only as far as its piece allows, 1.1.3).
- **No B-roll shorter than 1.0 s,** and no glimpse of your face shorter than 0.8 s between two B-rolls
  (they are joined, or one is extended: the first runs on to the next if its piece allows, else the next starts
  sooner if its piece allows, else the short glimpse stays: never a stretch into other shots, 1.1.3). A film named
  in passing (the plan asks 0.8 s) gets 1 s when its shot is long enough: a piece may use its whole shot in the
  source, around the judge's trim.
- **No overlaps on V2.** Higher priority is placed first, then in time order. An item that collides starts
  where the one before it ends (at most 0.6 s late, so the picture still meets its words; it keeps at least
  1 s) and ends where the next one begins: three films named in a row become a quick montage. When that
  leaves less than 1 s, it is listed in `todo.md` with the reason.
- **Inserts** go only at a sentence end. Everything after them moves later; the clip's own sound goes
  on A1 for that stretch.
- **Length limit:** movie clips longer than `max_movie_clip` (settings; default 8 s) get a warning in
  the review report. Never a refusal.
- **Shape:** a source that isn't 16:9, or has black bars in its picture, is shown whole over a blurred, enlarged
  copy of itself, in the MP4 and (1.1.0) in Resolve too: `export` makes a small file of the seconds used, bars cut
  away (`resolve/fit/`); a clip in a box (beside your face, in a corner) only loses its black bars. Settings
  `broll_fit`: `blur` (default), `fill` (cropped), `as_is` (before 1.1.0: black bars or your face around it).
  A channel's logo or a phone number inside a bar goes with the bar (EK-020): a bar is a row that is mostly black.
- **On the explanation, not the mention (1.1.0):** a picture goes where the line explains or shows the thing, not
  where it is only named; when the name itself is the joke, a quick flash on the name.
- **As long as the explanation (1.1.2):** `"until": {"line": "L8", "say": "Ram versus Ravan"}` in a plan
  item: the clip lasts until those words end (`broll --check` sets `dur` and `dur_range`, within 0.3 s, from the
  words; the line may be left out when it is the anchor's). The planner gives one to every clip at an explanation,
  from where the thing is named to where the explanation ends. A clip that must last longer than its matched moment
  shows four pictures across that whole stretch on the judge's sheet, and the judge gives a trim of about that length
  where every picture fits. `broll --check` NOTEs a clip under 60 % of its explanation (the time to its line's end
  or the next clip, when that is 2.5 s or more).
- **Corner pictures** (`layout: corner`, 1.1.0; since EK-019 only with `"asked": true` on the item or settings
  `corner_pictures`, else `broll --check` turns them full screen) may sit inside a stretch where your face must stay (they don't cover
  it); several in a row alternate corners where your hands aren't.
- **A ring of photos** (`layout: ring`, `ring: "R1"`, 1.1.1): the ring's items, in the order they appear, get boxes
  around the frame's edge (`broll.ring_boxes`: a photo in each corner, the rest shared out by each side's length, as
  big as fits, at most a quarter of the height; the top middle stays clear). A step may be as short as 0.2 s (each
  photo stays to the ring's end). `export` turns the steps into frame-sized see-through PNGs (`resolve/rings/`, each
  with every photo so far, cropped around its face with a white border), each lasting until the next photo comes.
- **A wall of photos** (`"ring_style": "cover"` on a ring's items, 1.1.3): the photos keep coming until they cover
  the whole screen. They sit in rows, edge to edge (`broll.cover_boxes`: as many rows as make the photos closest to
  portrait shape), and come from the outside in, so your face, in the middle, is covered last; each has a thin white
  edge. The default (`"edge"`, or no `ring_style`) is the ring around your face, as before.
- **A pile of photos** (`"ring_style": "pile"`, 2.1.0, the owner: "one photo come, second photo come with more zoom
  but on tilted angle, then third, fourth, until it will cover the whole screen"): printed photos (a white border, a
  soft shadow) land one on another, each a little bigger and tilted left or right in turn: the first ones around your
  face, then up to four big wide ones over the four quarters of the screen, the last and biggest over your face. At
  the end the whole screen is photos (code checks every corner). The way photos cover the screen when you ask for
  that; the straight wall above only when you ask for rows or a grid. 8-12 photos look best.
  `"ring_style_cold_open"` (1.1.4) gives the ring another style where it plays in the cold open (the owner: the hook
  keeps the ring around his face, the same moment later in the video gets the wall).
- **How long a clip may run** (1.1.1): its shot in the source, as before; a clip that *runs on* (one of your own
  links, or `"run_on": true` in the plan) goes past its shot for as long as the words need, at most 12 s, starting
  at the judge's trim. A trailer you linked yourself (other shots follow) gets `"run_on": false`. When the judge
  chose another moment of the source than the search found (1.1.3), that moment's trim is its shot.
- **Frame rates:** a 23.976 fps trailer in a 25 fps video keeps its own speed. Its in and out points
  sit on its own frame grid; its place on the timeline sits on the timeline's grid. The render repeats
  frames as needed; it never speeds up or slows down a clip.
- **Side pictures** (`layout: side`) are drawn as a box beside your face in the MP4. In Resolve they
  need a size and a position; whether those survive the import is tested in Phase 4. Until then they
  come into Resolve full-size, with "SIDE" in the clip's name.

### 3.9 The asset cache (the asset library)

- **Where:** `~/.cache/editkaro/assets` (Windows: `C:\Users\<you>\.cache\editkaro\assets`), or the folder in
  `settings.json` → `"asset_library"`. Shared by all your projects.
- **Layout:** one folder per source: `yt/<id>/`, `tmdb/<movie id>/`, `wikimedia/`, `pexels/`, `pixabay/`, `mine/`
  (fingerprints of your own files only).
- **The records (010):** `~/.cache/editkaro/library.db` (settings `library_db`), next to the downloads folder, never
  inside it: every source's record (section 2.9), its map, its shots and its uses. Deleting downloads never deletes
  them; only a site's terms do (the expiry below). `python run.py library` shows what it holds. A copy is made before
  every B-roll search and `--place` (`library-backups/`, the last 5). The first time, `index.json`, every `map.json` and
  the shots in `frames.json` move in by themselves; everything is compared before it is kept, and `index.json` stays
  as it was (also as `index-before-library.json`). Why a database: [research.md](research.md), section 30.
- **What is kept:** shots, fingerprints and subtitles of every source searched (small); the
  full-quality pieces used. The 360p search copies are deleted once fingerprinted (they can be
  downloaded again if a new piece is needed).
- **Reuse:** a film already in the library is searched there first, with no download. Your next video
  about the same film costs much less time.
- **Files that come and go (010, phase 2):** the library lists its files (size, length, checksum): `python run.py
  library --check [--deep]`. A clip whose file is gone is fetched again when a place needs it: the piece is used if it
  is there (A); cut from a whole file of the video if one is there (B); only those seconds are fetched again if the 360p
  copy is there (B'); the 360p copy is fetched again only when a judge must look again (C); with nothing on disk, the
  video is fetched again and checked it is the same one (D: the same length and cuts, else "times may be off" and a
  judge looks again). A video the site itself says is gone (private, removed) is marked gone, kept as a record, and
  asked again after 30 days (E). Code: `editkaro/library_files.py`.
- **Size limit:** `settings.json` → `"asset_cache_gb"` (default 30). Over the limit, `broll` says so in one line and
  suggests `python run.py library --clean`, which lists what could go and deletes only with `--yes`: 360p copies of
  videos unused for 60 days, sheets, pieces of cleaned-up videos (never what a project points at, a favourite used in
  2 or more videos, or what `library --keep` marked; never a record). `broll --library --clean` still removes
  expired items and the oldest unused files over the limit, as before.
- **Expiry:** TMDB items expire 6 months after download (TMDB's terms); Pixabay searches are cached for
  24 hours (Pixabay's API rules). An expired item goes whole, its file and its record: the one way a record leaves
  the library.
- **Privacy:** never committed to git, never uploaded.

### 3.10 Export: Resolve and the MP4 preview

- **Resolve (`export`):**
  - **V2 at full quality:** clips point at the full-quality pieces, your own film copy, or the stock
    originals, never at a 360p search copy. Each clip is named by its label ("P12 The Batman: Batman in
    the rain") and has 2 s handles, so you can slide or lengthen it.
  - **Linux:** edit copies of the used pieces, as in Phase 1 (DNxHR or ProRes in .mov, PCM sound,
    constant frame rate). Pieces are short, so these copies are small. Stills are used as they are
    (PNG or JPG; to test that Resolve on Linux imports both).
  - **Markers:** blue GIF slots and purple missing B-roll, each with its length and its to-do note.
    To test: that marker lengths and colours survive both the OTIO and the FCP 7 XML import.
  - **`candidates.otio`:** the weak matches, like Phase 1's `removed.otio`.
- **The MP4 preview (`render`):**
  - full B-roll replaces your picture; side B-roll sits in a box beside your face;
  - a missing B-roll shows a **purple-bordered placeholder card**, full frame: "ADD B-ROLL: Ramayana
    (2026), Hanuman's leap, 3 s (P18)";
  - a GIF slot shows a **small blue-bordered card** at the side, so your face stays visible: "GIF:
    facepalm, 1.5 s (G3)";
  - cards are drawn as images (Pillow, with a font that has Hindi letters) and laid over the video.
  - Proposal, to decide when building: `render` writes `preview.mp4` with every track, and `clean.mp4`
    stays the plain clean cut, so you can compare both.
- **`review.md`** gains a "B-roll" section: counts (placed, reused from the library, weak, missing, GIF
  slots, placed from your folder), the film footage totals and copyright warnings
  (see `assets-and-copyright.md`, section 6), and links to `todo.md` and `credits.md`.
- **`qa`** adds: every V2 clip's file exists and has the needed length (with handles); no V2 overlaps;
  every purple and blue marker has a `todo.md` line; every placed asset is in `credits.md`.

---

## 4. What Claude decides and what code does

| Claude decides (judgment) | Code does (mechanics) |
|---|---|
| **Where** B-roll goes, and where your face stays (`keep_face`) | Face-quality check; planner input; splitting into parts |
| **What** each picture should show (`what`, `look_for`, `also_ok`), and its priority | Checks the plan: anchors, lengths, clashes |
| Which moments are jokes that deserve a GIF slot, and which emotion | Searches YouTube and the APIs in the set order; prefers official sources |
| Which film or person a line refers to (and asks you when it can't tell) | Downloads small copies; detects shots; fingerprints frames; scores; reads subtitles |
| Inserts: when the film itself should speak | Picks up to 6 candidates and suggests trims; rates strong, weak or none |
| **The pick** from each contact sheet, and the trim; or "none" | Makes contact sheets and quick-check sheets |
| Whether a quick-check item is right | Fetches full-quality pieces with handles; places on V2 by the rules; frame grids |
| | Purple and blue markers, placeholder cards, `todo.md`, `credits.md`, `candidates.otio`, warnings |
| | The asset library: reuse, size limit, expiry |

Claude never watches video and never sees a whole source: only text and contact sheets.

---

## 5. Libraries (to research first)

Versions are confirmed when the phase is built, and recorded in `docs/research.md` with the date. For
each candidate, check: the licence; the download and memory size; that it fits **14 GB RAM and a 4 GB
NVIDIA RTX 3050 laptop GPU**; that it has a **CPU fallback**; and that it installs on **Windows, macOS
and Linux** with Python 3.10-3.14.

| Library, model or service | Used for | What to check |
|---|---|---|
| SigLIP / CLIP runtime | image and text fingerprints (the moment finder, the meme folder) | see `research.md`. Also: the same model as Phase 2; English descriptions only (no other languages needed); half-precision on the 4 GB GPU; speed on CPU |
| `scenedetect` | shots inside sources | see `research.md`; settings for very fast trailer cuts |
| `rapidfuzz` | subtitle search | see `research.md` (already used in Phase 1) |
| `rapidocr` | skipping title cards; meme captions | see `research.md` |
| `opentimelineio` + FCP 7 adapter | V2, stills, marker lengths in the Resolve files | see `research.md` |
| yt-dlp | YouTube search (`ytsearchN:`), small downloads, section downloads of pieces | already used; `--js-runtimes node` (ClipKaro's lesson); keep it updated |
| TMDB API | finding the film (id, year), posters, backdrops | free key; terms and the 6-month cache limit (`assets-and-copyright.md`) |
| Wikimedia Commons API | public-domain and openly licensed pictures | no key; read each file's licence and author from its metadata |
| Pexels API, Pixabay API | stock video and photos | free keys; rate limits (Pexels 200 an hour; Pixabay 100 a minute, 24-hour cache) |
| A face-landmark model for eye openness | "eyes closed" in the face check | candidates: OpenCV's facial-landmark models, MediaPipe's face landmarker. Check licence, size, CPU speed, and wheels for all three systems |
| YuNet (OpenCV) | faces and head angle | already used in ClipKaro |
| An HTTP client | the APIs | prefer what is already installed; add nothing big |
| Pillow, numpy | contact sheets, placeholder cards; similarity search | already used. A few thousand fingerprints per source need no search database: plain numpy is enough |

---

## 6. Risks

| Risk | What could go wrong | What we do |
|---|---|---|
| The wrong film or character | a fan edit of another film, a look-alike scene | official sources first; the judge checks the film; any doubt = weak = purple |
| Many purple markers at first | the bar is high, so you have more to add by hand | measure the hit rate on the Ramayana video; improve search phrases and sources; never lower the bar silently |
| The image model doesn't know names | "Ravan in the 2026 Ramayana" means nothing to it | the planner writes picture words ("a king with a golden crown"); subtitles and the right source do the rest |
| YouTube changes or blocks | searches or downloads fail | keep yt-dlp updated; a failed source is listed in `todo.md`, never guessed |
| YouTube's terms and Content ID | downloading is against YouTube's terms; clips can be claimed | your decision; short clips; warnings; `credits.md` (`assets-and-copyright.md`) |
| TMDB and a monetised channel | TMDB's free API is for non-commercial use | a one-time warning; you decide; other still sources exist |
| Spoilers | your own film copy holds the ending | the planner avoids shots from the last third of your copy unless you say the review has spoilers (a preference in `CLAUDE.md`) |
| Out of sync after a re-cut | B-roll stuck at old times | items are tied to words; `find --place` re-places them with no new search |
| Frame rates and shapes | 23.976 fps clips in a 25 fps edit; vertical clips | own frame grid per clip; no speed change; blurred fill in the MP4 |
| Disk space | trailers, pieces and Linux edit copies add up | small search copies deleted after fingerprinting; library size limit; sizes shown before big downloads |
| Memory and heat | image scoring of a full film on a 14 GB laptop | batches; one heavy job at a time; background with progress; fingerprints saved once |
| Too much B-roll | the face disappears; the video feels cold | `keep_face` items; the card's ranges; Phase 4's style check; your rules |
| Claude usage | many contact sheets | 3 items per sheet; quick-check sheets; no sheets for "none" (section 7) |

---

## 7. Claude usage

A rough estimate per **hour of clean footage**, to be measured on the first real run:

| Step | Tokens |
|---|---|
| Planner input (one line per sentence, ~600 lines, plus card, rules and face notes) | ~30,000 |
| Planner output (`plan.json` parts: ~100-150 items) | ~15,000 |
| Judge: ~25 contact sheets (3 items each, ~1,600 tokens per image) | ~40,000 |
| Judge: ~5 quick-check sheets (12 items each) | ~8,000 |
| Judge text and output (`judge-input.txt`, `picks.json`) | ~15,000 |
| Helper overhead (instructions per helper) | ~15,000 |
| **Total** | **about 100,000-200,000 tokens per hour of clean footage** |

How it is kept low:

- **Compact text:** one line per sentence; items tied to word numbers, not long JSON dumps.
- **Contact sheets, never video:** small thumbnails, 3 items per sheet; strong official matches on
  quick-check sheets with one thumbnail each.
- **No Claude for "none":** items with nothing found go straight to `todo.md`.
- **Helper agents read parts in parallel:** about 20 minutes of transcript each for the planner, a few
  sheets each for the judge, so no single reading is long.
- **The library:** sources already fingerprinted cost nothing to search again.
- **Re-placing after a re-cut costs nothing:** `find --place` uses the saved plan and picks.

---

## 8. Time estimate

**Building it: about 1-2 weeks.**

| Part | Days |
|---|---|
| Planner input, parts, the planner helper, `plan --check` | 1 |
| Face-quality check | 1 |
| Asset library; yt-dlp search and section downloads; TMDB, Wikimedia, Pexels and Pixabay clients | 2 |
| Moment finder: shots, frame sampling, fingerprints, scores, subtitles, candidates, strength | 2 |
| Contact sheets, quick-check sheets, the judge helper, `picks.json` | 1 |
| Placing on V2, inserts, re-placing after a re-cut, the meme folder | 1 |
| Export (V2, marker lengths, `candidates.otio`, Linux copies), placeholder cards, `todo.md`, `credits.md`, `review.md`, `qa` | 1.5 |
| Tests, threshold calibration on the Ramayana video, docs | 1.5 |

**Running it on your laptop** (a 30-minute review, first time): face check 2-3 min; `find` 30-45 min
(mostly downloads, then 5-10 min of image scoring on the GPU); placing and the preview render 10-15 min.
A second video about the same film is much faster (the library is reused).

---

## 9. Tests

All tests run without internet and without the speech model: the YouTube and API answers are saved
examples, and a fake scorer can stand in for the image model.

- **The plan check:** every field validated; anchors exist and are kept; lengths in range; GIF slot
  fields complete; clashing priority-1 items reported.
- **Re-cut safety:** a plan, then `keep` / `remove` and `cut`, then `--place`: items move with their
  words; items whose words were removed are dropped and reported.
- **Face rules** (fake detector output): eyes closed for 0.3 s is not flagged, 0.7 s is; flags 0.4 s
  apart are joined; stretches under 0.8 s are dropped; values are relative to the video's own.
- **The moment finder** (a made-up source of coloured shots and a fake scorer): the right shots are
  found; `z` is computed right; candidates are at least 2 s apart; trims stay inside shots; nothing
  loops.
- **Subtitles:** a saved `.srt`; a line found when spelled in Devanagari or in Roman letters.
- **Never guess:** a weak and a "none" item give no V2 clip, a purple marker with the right length, a
  `todo.md` line; the weak one is in `candidates.otio`; the preview frame at that time shows the
  placeholder card (a pixel colour check).
- **GIF slots:** no clear match gives a blue marker and a to-do line; a clear match is placed; the
  same file is never used twice in one video.
- **Source order and official-first** with saved search results; other creators' videos skipped.
- **API clients** with saved answers: Wikimedia licence and author read; TMDB expiry set to 6 months;
  Pixabay's 24-hour cache honoured; rate limits respected (with a fake clock).
- **The library:** a second run downloads nothing; the size limit removes the oldest unused items and
  never one that is in use.
- **The timeline:** V2 times on the right frame grids (mixed 23.976 and 25 fps); no V2 overlaps; the
  jump-cut cover rule; no B-roll under 1.0 s; no face glimpse under 0.8 s; inserts shift what follows.
- **Export:** the OTIO round trip has the V2 clips, their names, and markers with colours and lengths;
  the XML parses and has two video tracks; Linux edit copies of pieces are made.
- **`credits.md`:** one line per asset with URL, licence and times, and the description block.
- **End-to-end (`test --full`):** a tiny made-up video, a made-up "trailer" in a temporary asset
  library, a scripted `plan.json` and `picks.json`: V2 is filled; the preview shows the trailer's
  colour at the right time and a placeholder card for a missing item; `export` and `qa` pass.

---

## 10. Done when

- Your Ramayana review has gone through `plan` → `find` → judge → `find --place` → `render` → `export`
  → `qa`.
- **Every priority-1 item is either placed or has a purple marker and a `todo.md` line.** Nothing is
  dropped silently.
- You have watched the preview and judged the placed B-roll: **at least 7 in 10 right, and no clip
  from the wrong film.**
- The strong/weak thresholds are calibrated on about 30 hand-labelled items, and the numbers are in
  `research.md`.
- In Resolve (checked by you on Fedora): V2 at full quality, blue and purple markers with their lengths
  and notes, and `candidates.otio` imports.
- `credits.md` is complete; the copyright warnings are in `review.md`.
- A second run on the same project reuses the library with no downloads.
- Every test passes; `usage.md`, `user-guide.md`, `roadmap.md` and `CHANGELOG.md` are updated; the work
  is committed locally.
