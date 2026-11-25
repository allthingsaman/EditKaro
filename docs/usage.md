# Using EditKaro: every command and setting

Most of the time you don't type commands: you tell Claude what you want, in Claude Code opened in the
EditKaro folder, and Claude runs them. This page lists both.

On Linux and macOS type `python3` where this page says `python`. Every command runs from the
EditKaro folder. `<project>` is the project's name (the folder inside `output/`).

## What to tell Claude
| You say | What happens |
|---|---|
| "edit this video: /home/me/Videos/ramayana raw.mp4" | the whole clean cut: ingest, takes, decisions, cut, render, export, qa, then a short report |
| "edit these, in this order: part1.mp4, part2.mp4" / "part 2 comes after part 1" | the files become one continuous recording, in that order |
| "keep #12" / "bring back 4 and 7" | those removals come back (numbers from review.md), then the video is made again |
| "remove 3:12 to 3:15" | that stretch (raw recording time) goes |
| "remove the bit where I say 'phone band karo'" | Claude finds the words and removes them |
| "that word is wrong: 'Ravn' should be 'Ravan'" | the transcript is fixed everywhere |
| "make the Resolve copies" / "kept parts only" | the edit copies for DaVinci Resolve on Linux (Claude shows the size first) |
| "add to my preferences: never cut my intro" | a new line under "My preferences" in CLAUDE.md, followed every time |
| "make the style card" / "show me the style card" | Phase 2: measures how your reference channels edit (or shows the card): `styles/movie-review/style.md` |
| "add <channel> to the style card" | Claude shows you the channel first; after your yes its latest videos are measured and the card is made again |
| "let me review it" / "open the studio" | Phase 5: the review page in your browser: play, approve, swap or remove every decision; Apply, Undo |
| "I made changes in the studio" | Claude reads your corrections and proposes rules (with the evidence); you approve each; `rules.md` |
| "polish it" / "add zooms and text" / "finish the edit" | Phase 4: punch-ins, text pop-ups, sound effects, music, logo and outro, matched to the style card; a polished preview and the one-click build in Resolve |
| "add B-roll" / "show the films I talk about" / "cover where I look down" | Phase 3: plan, search, Claude's judge, then the B-roll on V2 of the Resolve timeline, a preview, `todo.md` for what wasn't found (never guessed) and `credits.md` |
| "edit the whole video" / "full edit" | the clean cut, then 3 directions and 3 openings to pick from, B-roll and polish, the storyboard page, and after your "approved" the render |
| "approved" / "Beat 7: no zoom" / "just render it" | the storyboard: render starts / that beat changes and a new storyboard is made / render without it |
| "here are my files" (you put them into `output/<project>/mine/`) | a file named after a purple marker (`P8.mp4`, `P8.jpg`) fills it; other files (best `01-website.mp4`, `02-dashboard.png` in speaking order) are placed where your words talk about them |
| while recording: "yahan zoom karo", "Cursor ki website yahan dikhana", "put a text here" | an edit instruction: Claude checks it was for the editor, the words are cut out, and it is done there (B-roll, zoom, text, sound or music) |
| "the film is Ramayana (2026)" | the film being reviewed, written into project.json (Phase 3 asks once when it can't tell) |
| "they use fewer memes than that" / "the card is right" | your change goes on the card with your reason (`--override`) / the card is confirmed (`--confirm`) |

## The commands
### ingest: start a project
```
python run.py ingest "<file>" ["<file 2>" ...] [--name ramayana-review]
```
Files in recording order. Your files are used where they are (never copied or moved). Runs
`transcribe` at the end.
- `--name NAME`: the project's name (default: the first file's name).
- `--lang auto|hinglish|en|hi`: the language (default: found by itself).
- `--no-transcribe`: stop before transcribing.
- `--force`: start again with other files or another order (the old results are kept aside in a
  `replaced-...` folder inside the project).
- A YouTube link works too, for testing with a public video.

### transcribe: the words and sound events
```
python run.py transcribe <project> [--again] [--lang hinglish] [--model large-v3-turbo] [--device cpu] [--verbatim]
```
`--again` transcribes again; `--verbatim` asks the speech model to keep "um", repeats and restarts
(off by default until it is measured on your footage).

### takes: find the problems
```
python run.py takes <project>
```
Writes `takes.txt` (what Claude reads) and `takes.json`. For long recordings also `takes-parts/`.

### cut: check the decisions and build the clean timeline
```
python run.py cut <project> --check     # check cut.json only: prints every PROBLEM
python run.py cut <project>             # build timeline.json, removals.json, review.md
python run.py cut <project> --merge     # first join the helpers' takes-parts/part-NN.json into cut.json
```

### render: the preview
```
python run.py render <project> [--jump-zoom | --no-jump-zoom] [--encoder auto|nvenc|x264] [--size 1080] [--anyway]
```
`--size 1080`: a smaller preview of a 4K recording (faster). An edit with B-roll or finishing touches renders only
after you approved its storyboard (0.7.0); `--anyway` renders it without ("just render it"). `clean.mp4` is always the
plain cut; `preview.mp4` has everything, the cold open (if you chose one) first.

### export: the DaVinci Resolve files
```
python run.py export <project>                       # timeline.otio, timeline.xml, removed.otio
python run.py export <project> --estimate            # the size of the edit copies, in all six formats
python run.py export <project> --make-copies         # make the edit copies (Linux), then the timelines point at them
      [--codec dnxhr_sq] [--used-only | --full]
python run.py export <project> --originals           # point at your original files (Windows / macOS)
```
If Resolve shows the clips as "offline", try plain paths:
`EDITKARO_OTIO_PATHS=plain python run.py export <project>` (see [resolve.md](resolve.md)).

### keep and remove: your changes
```
python run.py keep <project> 4,12                   # bring back removals #4 and #12
python run.py remove <project> 31.2-33.0            # remove a stretch (raw recording seconds)
python run.py remove <project> 1:31.2-1:33          # the same, in minutes:seconds
python run.py remove <project> 0:05-0:06.5 --part 2 # a time inside part 2's own file
python run.py remove <project> 4                    # take #4 out again after a keep
      [--reason "why"]
```
Then `cut`, `render`, `export` and `qa` again.

### qa: the automatic check
```
python run.py qa <project>
```
Writes `qa.txt`: FAIL (fix first), check (look at it), ok.

### style: the style card (Phase 2)
```
python run.py style movie-review --add "https://www.youtube.com/@Channel"   # a channel you confirmed
python run.py style movie-review --list --videos 3     # its latest long videos (no Shorts, no live streams)
python run.py style movie-review                       # download small (480p), measure, make Claude's packets
python run.py style movie-review --card                # the card; the downloaded videos are deleted
python run.py style movie-review --show | --confirm | --override memes.per_min=0.5 --why "..."
```
Heavy (downloads, the speech model, the picture models): one video at a time, about 3-6 minutes per 10-minute
video. With `"separate_voice": true`, also about 6 minutes per 10 minutes of sound to split the voice from music and
effects; that needs about 9 GB of free memory (its model alone uses 6.4-8.4 GB), so it is off by default; with too
little free it is skipped and the card says the effects weren't measured (`--redo sounds` measures them later). Between `style` and `--card`, Claude's `editkaro-style-analyst` helpers read each video's packet
(`styles/<niche>/work/<id>/input.txt` and its contact sheets) and write `labels.json`. What is kept: the numbers,
the labels and small contact sheets, in `styles/<niche>/work/` (never committed); the card itself
(`style.json`, `style.md`, `sources.json`) is committed. The first run downloads the picture models (about 450 MB
in all) into `~/.cache/editkaro/models`.

### broll: B-roll (Phase 3)
```
python run.py broll <project> --plan     # face check + the planner's input (Claude plans: plan.json)
python run.py broll <project> --check    # the plan's words are found and kept; fields; clashes
python run.py broll <project>            # search, find the moments, contact sheets (Claude judges)
python run.py broll <project> --again [P6,P8]   # search again (all items, or the ones named); judges look again
python run.py broll <project> --place    # the chosen pieces at full quality on V2, markers, todo.md, credits.md
python run.py render <project>           # clean.mp4 and preview.mp4 (B-roll and placeholder cards)
python run.py export <project>           # V2 in the Resolve files, marker lengths, candidates.otio
python run.py broll --library [--clean]  # the asset library: size; remove expired / over-the-limit items
```
Where things come from (in order, per item): the film you review (its official trailers and teasers on YouTube,
TMDB stills), a film you name (that scene on YouTube, its trailer), a person or a painting (Wikimedia Commons), a
place or a thing (stock video, then Wikimedia), a joke (your meme folder; otherwise a GIF slot, a blue marker).
Other creators' reviews and reactions are never used. A weak or unsure match is never placed: it gets a purple
marker, a `todo.md` line, and goes into `resolve/candidates.otio` so you can drag it in if you like it.
Free keys (optional) go in `~/.cache/editkaro/keys.json`: `{"tmdb": "...", "pexels": "...", "pixabay": "..."}`.
After a change to the clean cut, `broll <project> --place` puts everything back with no new search.

**Your own files** go into `output/<project>/mine/` (make the folder): a picture or clip named after a marker
(`P8.mp4`, `P8.jpg`, `P8.png`, `G3.gif`) fills that marker over anything found, with no judge, after
`broll <project> --place`; a GIF becomes an mp4 copy. Other files (best named in speaking order: `01-website.mp4`,
`02-dashboard.png`) are offered to the planner, which puts each where your words talk about it (`"mine"` on the plan
item; `"mine_from": 12.5` starts a long clip 12.5 s in). `todo.md` says which name to use, and for a thing or a place
(never a real film or person) gives a prompt for an AI video tool, if you'd like to make the shot yourself.
`credits.md` lists them as your own files.

### polish: the finishing touches (Phase 4)
```
python run.py polish <project>            # polish/polish-input.txt (Claude writes polish.json from it)
python run.py polish <project> --check    # anchors, moods that have files, text that fits
python run.py polish <project> --build    # zooms (V1), text (V3), logo (V4), sound effects (A3), music (A2),
                                          # side pictures, dips to black, the outro; style-check.txt
python run.py polish <project> --style    # the style check only
python run.py render <project>            # clean.mp4 with the zooms, preview.mp4 with everything
python run.py export <project>            # + resolve/edit.json and the one-click script (Workspace > Scripts > EditKaro)
```
Claude marks the words worth a punch-in, writes each text pop-up, puts mood sounds on jokes and reveals and gives each
big section a music mood (or none); code does the rest, as much as your style card shows (a card whose channels
barely use music or sounds gets little of them). After a change to the cut: `cut`, `broll --place`, then
`polish --build` again (no new plan). Sounds, music, logo and outro come from your folders (settings below); nothing
is downloaded in this phase.

### storyboard: choose the direction and the opening, see the edit before rendering (0.7.0)
```
python run.py storyboard <project> --choices     # the input for Claude's 3 directions and 3 openings
python run.py storyboard <project> --check       # checks storyboard/choices.json
python run.py storyboard <project> --pick D1 O2  # your choice; then `cut` again (the opening is part of the cut)
python run.py storyboard <project>               # storyboard/storyboard.html: a still of every beat (no render)
python run.py storyboard <project> --approve     # you said "approved": render may start
python run.py storyboard <project> --status      # off / not needed / none / waiting / changed / approved
```
**Directions** are how the edit feels (for example tight and punchy, a calm conversation, a film essay): the pace,
how many punch-ins, pop-ups and sounds, music or not, more or less B-roll. The B-roll and polish plans follow the one
you pick before the style card's amounts. **Openings:** as recorded; start on a later, stronger line (the warm-up
before it is cut); or a **cold open**: a strong line from later in the video (3-40 s) plays first, then the video from
the start (the line plays again in its place). The cold open is in `preview.mp4` and the Resolve files; `clean.mp4`
and every time in review.md, todo.md and the studio stay the plain cut's.
**The page** (`output/<project>/storyboard/storyboard.html`, open it in your browser): one card per beat (a B-roll,
a punch-in, a pop-up, a sound, a missing picture, a new part), with a still drawn from your video with everything
planned on it, the time, your words and what happens. Answer Claude by beat number ("Beat 7: no zoom", "Beat 12:
another clip"), or "approved". Any change after the approval asks for a new storyboard.

### studio: the review studio (Phase 5)
```
python run.py studio <project>                 # the page in your browser (127.0.0.1 only); Ctrl+C stops it
python run.py studio <project> --corrections   # your corrections, one line each (Claude reads these for rules)
python run.py studio --rules                   # rules.md; --add "<rule>" --section "Clean cut|B-roll and GIFs|Polish"
                                               #   --origin "<where from>"; --retire N --why "..."
python run.py studio <project> --abtest <name> --a jump_zoom=true --b jump_zoom=false   # a blind A/B test
python run.py studio <project> --shorts [--final "<final video>"]  # shorts-hints.md + the ClipKaro command
```
On the page: every decision (unsure first) with Play, Approve, Swap, Remove; a thumbnail strip with coloured marks;
"Remove this" for a stretch you mark, "Show something here" for a B-roll wish; Apply (a 540p preview in the background),
Undo, Full render, Make shorts; the A/B tests and Rules tabs. Keys: Space, A, S, R, J, K.

### Helpers
```
python run.py find <project> "Ravan ne Sita"        # where a phrase was said (word-exact times)
python run.py find <project> "Lanka" --near 470     # only near 470 s
python run.py fixword <project> "Ravn" "Ravan"      # fix a misheard word everywhere (--at 92.5: one place; --dry: show only)
python run.py gpu                                   # check that transcription can use the NVIDIA card
python run.py test [--full]                         # EditKaro's own tests
```

## settings.json
Your defaults. Change a value, save, and the next command uses it.
| Key | Default | What it does |
|---|---|---|
| `language` | `"auto"` | `auto`, `hinglish`, `en` or `hi` |
| `model` | `"auto"` | the speech model (auto: large-v3-turbo on the GPU for English) |
| `hinglish_model` | `"auto"` | Hindi/Hinglish: the Hinglish model on an NVIDIA card, else large-v3-turbo |
| `device` | `"auto"` | `auto` (NVIDIA if usable), `cuda` or `cpu` |
| `max_pause` | `0.6` | pauses longer than this (seconds) are shortened |
| `pad` | `0.25` | seconds of quiet kept after a word where a pause is shortened (and 60 % of it before the next word) |
| `cut_fillers` | `true` | "um" / "uh" inside a shortened pause go too (never real words) |
| `retake_window` | `180` | a line said again within this many seconds counts as a possible retake |
| `jump_zoom` | `true` (your choice) | clean.mp4: every other piece 8 % closer, hiding the jumps |
| `jump_zoom_scale` | `1.08` | how far that zoom goes in |
| `resolve_copies` | `"auto"` | edit copies: `auto` (Linux yes, Windows/macOS no), `yes`, `no` |
| `edit_copy_codec` | `"dnxhr_sq"` (your choice) | `dnxhr_lb`, `dnxhr_sq`, `dnxhr_hq`, `prores_proxy`, `prores_lt`, `prores_422` |
| `edit_copy_used_only` | `false` | `true`: copies of the kept parts only (smaller; removed takes can't be dragged back in Resolve) |
| `encoder` | `"auto"` | clean.mp4: `auto` (NVIDIA if it works), `nvenc`, `x264` |
| `verbatim` | (not set = off) | `true`: the speech model is asked to keep fillers and repeats |
| `style` | `"movie-review"` | the style card later phases follow (`styles/<name>/style.json`) |
| `separate_voice` | `false` | style card: split the voice off to measure sound effects and music (Demucs). Needs about 9 GB of free memory, so it is off on your 14 GB laptop; without it the card says effects weren't measured |
| `meme_folder` | (not set) | Phase 3: your meme and GIF folder, one folder per emotion (`facepalm/`, `shocked/` ...) |
| `asset_library` | `~/.cache/editkaro/assets` | Phase 3: where found clips and pictures are kept, shared by all projects |
| `sounds_folder` | (EditKaro's `sounds/`, else ClipKaro's) | Phase 4: your sound effects, one folder per mood (`shock/`, `funny/` ...) |
| `music_folder` | (EditKaro's `music/`, else ClipKaro's) | Phase 4: your music, one folder per mood (`chill/`, `suspense/` ...) |
| `brand_folder` | (EditKaro's `brand/`, else ClipKaro's) | Phase 4: `logo.png`, `outro.mp4`, and your fonts in `fonts/` (a `.ttf` or `.otf`; a Bold one is used first) for the text pop-ups. Hindi text keeps Poppins when your font has no Hindi letters |
| `storyboard` | `true` | 0.7.0: an edit with B-roll or finishing touches renders only after you approve its storyboard; `false`: render straight away (as before 0.7.0) |
| `brand_font` | (not set) | Phase 4: one font file for the pop-ups, instead of the brand folder's `fonts/` |
| `max_zoom` | `0` (by the footage) | Phase 4: the strongest punch-in; 0 = 120 % for 1080p, 150 % for 4K |
| `still_motion` | `auto` | Phase 4: still pictures zoom slowly: auto (if the card's channels do it), true or false |
| `logo`, `logo_corner`, `outro` | `true`, `bottom-right`, `true` | Phase 4: your logo (70 % visible) and your outro, when the files exist |
| `asset_cache_gb` | `30` | the asset library's size limit; over it, the oldest unused items go (`broll --library --clean`) |

## Your cue list
`data/retake_cues.txt` holds the phrases you say to yourself before a retake ("ek baar phir se",
"galat bola", "let me redo that" ...). Add your own, one per line, in Roman or Devanagari. A cue is
only a hint: Claude still reads what was said around it.

## Your edit instructions
`data/edit_cues.txt` holds the phrases you say to your editor while recording: "yahan zoom karo", "yahan website
dikhana", "screen pe likh dena", "isko hata dena", "zoom in here", "put a text here" ... Each line is a type (zoom,
show, text, sound, music, cut, note) and words that must come in that order, close together (`a/b` = either word).
`takes` lists every match as an INSTRUCTION; Claude decides whether it was for the editor (then the words are cut out
and the instruction goes to the B-roll or polish plan) or for the viewer ("main aapko yahan dikhana chahta hun": it
stays). Add your own phrases.

## Where things are
Everything for one video is in `output/<project>/`: `clean.mp4`, `review.md`, `resolve/` (open
`timeline.otio` in Resolve), `qa.txt`. The full list: [phase-1-clean-cut.md](phase-1-clean-cut.md#2-inputs-and-outputs).
