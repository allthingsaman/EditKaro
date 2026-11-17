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
python run.py render <project> [--jump-zoom | --no-jump-zoom] [--encoder auto|nvenc|x264] [--size 1080]
```
`--size 1080`: a smaller preview of a 4K recording (faster).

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

## Your cue list
`data/retake_cues.txt` holds the phrases you say to yourself before a retake ("ek baar phir se",
"galat bola", "let me redo that" ...). Add your own, one per line, in Roman or Devanagari. A cue is
only a hint: Claude still reads what was said around it.

## Where things are
Everything for one video is in `output/<project>/`: `clean.mp4`, `review.md`, `resolve/` (open
`timeline.otio` in Resolve), `qa.txt`. The full list: [phase-1-clean-cut.md](phase-1-clean-cut.md#2-inputs-and-outputs).
