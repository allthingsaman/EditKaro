# How EditKaro is built

For Claude, other AI helpers, and anyone reading the code. The owner's guide is
[user-guide.md](user-guide.md).

## 1. The shape
- **One entry point:** `python run.py <command>` (`python3` on macOS/Linux). `run.py` always runs the
  step inside `.venv` with Python's UTF-8 mode on (`PYTHONUTF8=1`: Hindi words and file names are
  everywhere), finds ffmpeg (Windows' winget folder, Homebrew's `ffmpeg-full`), and puts the NVIDIA
  libraries from `.venv` on the Linux library path. Copied from ClipKaro.
- **One folder per video:** `output/<project>/` (git-ignored). Every step reads and writes plain JSON
  and text there, so any step can be re-run, done by hand, or inspected.
- **Claude decides, code does the mechanics.** The skill `.claude/skills/edit-video/SKILL.md` drives
  the workflow; Claude's only output is `cut.json`. Helper agents live in `.claude/agents/`
  (`editkaro-take-decider` for long footage; later a style analyst, a B-roll planner, an asset judge).
- **Settings and setup:** `settings.json` (the owner's defaults; `editkaro/common.py`
  `DEFAULT_SETTINGS` explains every key), `install.py` (safe to re-run).
- **Tests from day one:** `run.py test` (fast) and `run.py test --full` (a drawn video, start to end).

## 2. The pipeline, all phases (✅ = built in Phase 1)
```
raw video(s)
  ✅ ingest       probe, order the parts, VFR check, 16 kHz sound            -> project.json, audio16k.wav
     gamecam      (EK-028) a game with a webcam? where?                       -> project.json "genre", "webcam"
     alongside    (EK-029) a second recording? lined up by the sound           -> project.json "together", alongside/
  ✅ transcribe   words with times, sound events, tidy                         -> transcript/, sounds.json
  ✅ takes        candidate problems: retakes, restarts, fumbles, cues, dead air -> takes.json, takes.txt
  ✅ (Claude)     which take stays, what goes, and why                         -> cut.json
  ✅ cut          check the decisions, tighten pauses, build the timeline      -> timeline.json, review.md
  ✅ render       the preview                                                  -> clean.mp4
  ✅ export       OTIO + FCP 7 XML for Resolve, removed pieces, edit copies     -> resolve/
  ✅ qa           automatic checks                                             -> qa.txt
     style        (Phase 2) a style card from reference channels  -> styles/<niche>/style.json + style.md
     refclip      (2.0.0) one moment of another video to copy from: measured, watched by Gemini -> refclip/R1/notes.json
     plan         (Phase 3) B-roll, GIF slots, face-cover moments  -> plan.json
     find/broll   (Phase 3) clips and images for the plan          -> assets/, credits.md
     polish       (Phase 4) zooms, sound effects, music, text, picture motion
     storyboard   (0.7.0) directions and openings to choose (after the cut); stills of every beat to approve (before render)
     studio       (Phase 5) a local review page; corrections become rules
     learn        (2.0.0) your finished timeline in Resolve against EditKaro's -> learn/, rules with your yes
```

## 3. Times
- **Recording time**: seconds from the start of the first file, as if all parts were one file (part 2
  starts where part 1 ends). Words, takes, cut.json, `remove` use it.
- **Source time**: seconds inside one file. Timeline pieces use it (`src_in`, `src_out`), always on
  that file's **frame grid** (whole frames; the exact frame rate is kept as a fraction, e.g. 30000/1001).
- **Clean time**: seconds in clean.mp4 and in the Resolve timeline (`rec_in`; markers' `at`).
- `editkaro/timeline.py` converts between them (`part_of`, `split_at_parts`, `snap_pieces`, `rec_map`,
  `clean_time`).

## 4. The file formats

### project.json
```json
{"name": "ramayana-review", "title": "ramayana raw", "created": "2026-11-17T10:00:00",
 "duration": 2291.4, "fps": "25/1", "width": 1920, "height": 1080, "vfr": false,
 "language": "hinglish", "asr_model": "Hub84/faster-whisper-hinglish-prime", "asr_device": "cuda", "verbatim": false,
 "sources": [{"path": "/abs/raw/part1.mp4", "name": "part1.mp4", "offset": 0.0, "duration": 2291.4,
              "width": 1920, "height": 1080, "rotation": 0, "codec": "h264", "pix_fmt": "yuv420p",
              "r_frame_rate": "25/1", "avg_frame_rate": "25/1", "fps": "25/1", "vfr": false,
              "vfr_check": {"rate_diff": 0.0, "odd_steps": 0.0, "sampled_steps": 747},
              "audio_codec": "aac", "audio_tracks": 1, "sample_rate": 48000, "mic_track": null, "size": 1734000000}]}
```

EK-028, a gaming video: `"genre": "gaming"`, `"gaming": true` (false: edited as a normal one), `"webcam": {"x", "y", "w", "h", "shape": "circle" |
"rect"}` in pixels (or false: a game without him), `"gamecam": {"gaming", "why"}` what `gamecam.py` found. A piece of a longer file: its source has
`"in"` (where the piece starts in the file) and `"file_duration"`; a piece of a link: `"stream_at"` and `"stream_s"` (the file on disk is only the
piece). `common.own_where` says times in the whole stream.
EK-048, the mode: `"mode": "basic" | "standard" | "advanced" | "off"`, or one for each kind (`{"default", "gaming"}`), written by `ingest` from the setting; none = "off" (begun before the
modes). `"mode_was": [{"mode", "until"}]` when it was changed in the middle. A switch of the table in `modes.py` written here (`"critic": true`) is his wish for this video and the strongest.
EK-037: `"style_by_kind"`: false = this video without his gaming card, true = with it, also when the video was begun before his yes; `{"face_times": 1.6}` =
these numbers for this one video. `styles/gaming/style.json`: `"lines"` (each: the measured number, `"set"` = the one he said yes to, `"use"`, `"yes"` = when),
`"measured"` (how many videos and minutes; no names and no links: those are in `sources.json`, on this computer only).

EK-029, two recordings at once: `"genre": "tutorial" | "podcast"`, `"together": {"kind", "names", "second": {as a source}, "shift", "speed", "how", "checked",
"sound": "first" | "second" | "both", "mics"}`: the second recording's second is `(t - shift) * speed`. The first source's `"sound"` is the file
whose sound the video plays when it isn't its own (`alongside/together.wav`). `alongside/`: `screen.npz` (what moves on the screen, 5 times a second in
48 x 27 blocks), `private.json` (what nobody should read: the kind, the first letters, where and when), `talk.npz` (a podcast: how both move and
look 15 times a second, voice prints twice a second), `who.jpg` (both faces while one voice talks, when it has to be asked whose it is), `faces.json`, `closer/` (stretches that go closer or are blurred). `views.json`: what he said about the views, by the
moments of the first recording.

EK-036, a side in several files, or paused inside one: `"together"` has `"seconds"` and `"firsts"` (every file of a side; `"second"` is the first of them),
and instead of one shift the `"map"`: `[{"first", "second": numbers of the files, "from", "to": seconds in the first's own file, "shift", "speed",
"checked", "agree", "how"}]`, every stretch where both ran. It speaks of files, not of parts, so `move` changes nothing in it. No `"map"`: one file each
and one shift, as before (`alongside.stretches` reads both). Also there: `"pauses"` (`who`, `lo`, `hi`, `at`, `gap`; the camera paused: `alone`, `cut`), `"open"` (files without a place, and why),
his answers (`"same"`, `"left_out"`, `"by_itself"`, `"keep"`, `"asked"`: the files as given), and `"alone"`: where only the second one ran (`in`: in the
video or not). Such a stretch is a source like others with `"side": "second"` and `"grid"` (counted in the video's picture rate). `views.json`,
`private.json` and `talk.npz` count all files of a side one after another, each starting on an even second (`alongside.zeros`, a media's `"zero"`), so
answers stay right when a passage is moved. `alongside/`: `lineup.json` (what the sound of every two files said, so an answer costs a second),
`together-<n>.wav`, `alone-<n>.wav`, `second-even-<n>.mp4`, `screen-<n>.npz`.

### transcript/words.json
`[{"w": "Ravan", "s": 192.4, "e": 192.71, "p": 0.97, "part": 0}, {"w": "nahi", ..., "unsure": true}, ...]`
(`s`/`e` recording seconds, `p` confidence 0-1, `unsure` when the speech model was guessing.)

### sounds.json
`{"v": 1, "model": true, "clap": [[s, e, score]], "cough": [...], "laughter": [...], "noise": [[s, e, score, "door"]], "music": [[s, e]]}`

### takes.json
```json
{"v": 1, "lines": 612, "max_pause": 0.6, "tokens": 9400, "parts": [],
 "counts": {"RETAKE": 31, "RESTART": 12, "CUE": 4, "FUMBLE": 18, "UNCLEAR": 2, "INSTRUCTION": 1},
 "pauses": {"count": 312, "fillers": 4, "saved": 291.0, "longest": [[1802.3, 14.2]]},
 "head_tail": {"silence_before": 2.1, "silence_after": 4.0, "head": [{"n": 1, "range": [2.1, 4.8], "text": "..."}], "tail": [...]},
 "groups": [{"id": "G7", "kind": "RETAKE", "range": [192.4, 208.6], "span": [812, 840], "lines": [44, 45],
             "takes": {"A": {"range": [192.4, 199.8], "words": [812, 825], "text": "...", "notes": ["no sentence end", "then 1.8 s pause"]},
                       "B": {"range": [201.0, 208.6], "words": [826, 840], "text": "...", "notes": ["complete", "+2 dB louder"]}},
             "options": {}, "notes": ["cue 'nahi nahi' at 3:19.9"], "hint": "keep B (the last complete take)",
             "before": "Ab baat karte hain kahani ki.", "after": "Aur yahin se..."},
            {"id": "G8", "kind": "FUMBLE", "what": "\"ki\" said 3 times", "takes": {},
             "options": {"X": {"range": [230.1, 230.5], "words": [901, 902], "text": "ki ki"}}, "...": "..."}]}
```

### cut.json
See [phase-1-clean-cut.md](phase-1-clean-cut.md#34-claude-decides-cutjson). Keys: `decisions` (group,
keep, remove, reason, sure, said_once_ok; `instruction` for an INSTRUCTION group), `extra_removals`, `keep_pauses`,
`notes`, from the owner's commands `restored` and `manual_removals`, and from `storyboard --pick` (0.7.0) the
`opening`: `{"kind": "start_at", "line": "L4", "at": 12.4}` (a removal of everything before `at`, recording seconds)
or `{"kind": "cold_open", "from": "L18", "to": "L18", "range": [45.1, 49.5]}` (no `opening` = as recorded). A cold
open's `"tail": [from, to]` (recording seconds, at most 10 s; 1.1.4) plays at its end only, even when it is cut from
the video (the owner: a fumble that is funny in the hook, cut where the passage plays later); when it goes straight on
in the recording, the cold open's last clip simply runs longer. A hook line can keep its own words the video no longer
has: a `"tail"` on that line in `"parts"`. `"look": {"style": "bw", "label": "COMING UP"}` (`teaser.py`) makes the
opening a teaser: black and white, the label at the top left, until the TV break; with no `"look"`, a video over
`teaser_min_s` gets it by itself (EK-019, `teaser.look_for`; `{"style": "none"}` = plain). Several hook lines: `"parts": [{"from", "to", "range"},
...]` in the order they play (`from`, `to` and `range` beside it are the first one's).
project.json gets `"direction"` (the chosen direction; `common.direction_line` puts it in the planners' inputs).

### timeline.json: one canonical timeline, many outputs
Every renderer and exporter reads this one file. It is designed for all phases now; Phase 1 fills V1,
A1 and the markers.
```json
{
  "version": 1,
  "fps": "25/1", "width": 1920, "height": 1080, "sample_rate": 48000,
  "frames": 48210, "duration": 1928.4, "built": "2026-11-17T10:20:00",
  "media": {
    "m1": {"path": "/abs/raw/part1.mp4", "edit_copy": "/abs/output/x/resolve/media/part1.dnxhr_sq.mov",
           "edit_copy_codec": "dnxhr_sq", "edit_copy_map": null,
           "duration": 2291.4, "fps": "25/1", "kind": "raw", "part": 0, "vfr": false,
           "width": 1920, "height": 1080, "audio_tracks": 1}
  },
  "tracks": {
    "V1": [{"media": "m1", "src_in": 12.36, "src_out": 20.12, "rec_in": 0.0,
            "in_f": 309, "out_f": 503, "rec_f": 0, "len_f": 194, "rec_range": [12.36, 20.12], "note": "Namaste ... dosto"}],
    "V2": [], "V3": [],
    "A1": [{"media": "m1", "src_in": 12.36, "src_out": 20.12, "rec_in": 0.0,
            "in_f": 309, "out_f": 503, "rec_f": 0, "len_f": 194, "rec_range": [12.36, 20.12],
            "fade_in": 0.01, "fade_out": 0.03}],
    "A2": [], "A3": []
  },
  "markers": [
    {"at": 7.76, "frame": 194, "color": "red", "name": "cut #4", "kind": "removal", "num": 4,
     "note": "removed (G7): \"Ravan ne Sita ko uthaya aur... nahi\" - A stops halfway"}
  ],
  "removed": [{"num": 4, "media": "m1", "src_in": 192.36, "src_out": 200.84, "in_f": 4809, "out_f": 5021,
               "name": "#4 G7", "note": "Ravan ne Sita ko uthaya aur... nahi"}],
  "stats": {"raw": 2291.4, "clean": 1928.4, "pieces": 655, "pauses": 290, "pause_saved": 271.2, "fillers": 4}
}
```
- **Tracks:** V1 your camera (A-roll; Phase 4's zooms are kept beside it in `timeline.json` "zooms" and cut into
  the clips only when the Resolve files are written); V2 B-roll (Phase 3); V3 text pop-ups and V4 the logo (Phase 4);
  A1 your voice; A2 music (Phase 4); A3 sound effects (Phase 4). The outro (Phase 4) follows the last frame.
- **The cold open (0.7.0)** is `"cold_open": {"f0", "f1", "len_f", "t0", "t1", "lines", "say"}`: a stretch of the
  clean timeline. It is never in the tracks, so every clean time (markers, B-roll, review.md, the studio) stays the
  plain cut's. `timeline.with_cold_open()` makes the copy the Resolve files are written from: every track's items in
  that stretch, trimmed, in front, and everything else later by its length. `preview.mp4` gets that stretch of itself
  in front (with a short dip); the studio's copy and thumbnails skip it. Several hook lines: `"parts"` (a stretch each,
  in the order they play; `len_f` is all of them; `timeline.cold_open_parts()` gives the list either way).
- **Times** in seconds, snapped to the source's frame grid, plus the exact frame numbers (`in_f`,
  `out_f` in the file's frames; `rec_f`, `len_f` in timeline frames). V1 and A1 items of one piece have
  the same frames, so Resolve keeps picture and sound linked.
- **Edit copies:** `edit_copy` is filled when the Resolve copies exist; the exporters point at them,
  the renderer always uses the originals. `edit_copy_map` (kept-parts-only copies): `[[orig_a, orig_b,
  copy_a], ...]`, every time inside a kept stretch maps to `copy_a + (t - orig_a)`.
- **The cleaned voice without copies (0.14.0):** when a clip points at the original recording (Windows, Mac,
  `--originals`) and that recording has a cleaned voice, the Resolve files take A1 from
  `resolve/media/voice-part-NN.wav` (made by `voice.resolve_sound`: 48 kHz 16-bit stereo, the copies' limiter, no
  delay): `export.voice_of` decides per clip; the plan places the picture alone (`media_type` 1) and the sound alone
  (`media_type` 2, `"voice": true`, counted in timeline frames from the same second), with a shared `"link"` that both
  builders (Lua and Python) pass to `Timeline.SetClipsLinked`. OTIO and FCP 7 XML point A1 at the wav with the same
  in/out. `qa` counts the plan's clips without the voice ones. settings `"resolve_clean_voice": false` = before.
- **Markers** (one per frame at most: Resolve keeps one marker per frame) and their colours:

| Colour | Meaning | From |
|---|---|---|
| red | removed (a retake, a stumble, dead air ...) | Phase 1 |
| yellow | unsure: please check | Phase 1 |
| blue | GIF slot | Phase 3 |
| purple | B-roll still needed | Phase 3 |

- **Two recordings at once (EK-029):** `"together": {"kind", "names", "views": [{"id": "W1", "f0", "f1", "view": "first" | "second" | "corner" | "both",
  "corner", "why", "yours", "rule": "R12" (EK-035: his rule that made it so)}], "closer": [{"id": "C1", "f0", "f1", "x", "y", "w"}], "private": [{"id": "E1", "kind", "text", "f0", "f1", "blurred"}]}`. Tracks: `O1` the
  second recording for the whole edit (`"enabled": false`: there, not seen), `O2` the first one in a corner or half of the picture (`"box"` with
  `"crop"`), `OA` its sound, off. `twoviews.lay` makes them again on every `cut` and `polish --build` (then with the reader's marks). In Resolve they
  are V2, V3 and A2: `export.lanes` says which track gets which number.
- **A gaming video (EK-028)** has `"gaming": {"webcam": {box} | null}`: every step that would look for his face, zoom, blur or clean the voice by
  itself asks this first. His large face (`"view": "F01"`) lies on V2 and V5, with `"rule": ["R12"]` when a rule of his had a say (EK-035). `takes.json` has `"game"`: `list` (the Q stretches: id, range, whole, kind, sheet), `fails`, `reactions`, `story`, `tasks`; cut.json
  `"game"` answers them. What was measured is in `game/scan.json` (4 times a second: how much the game changes, how dark, how much the webcam moves,
  how loud; every 2 s: what the picture shows and the words on it; the sound events) and `game/face.json` (his face, expression and hands 8 times
  a second, inside the webcam).

- **Its views (`polish --build`):** an item with `"view": "F01"` is his large face (V5, `"kind": "view"`) or the blurred game behind it (V2,
  `"overlay": true`, no `plan`); `"view": "Z1"` is his webcam as it was over a closer game. They are no B-roll: whatever counts, checks or lists
  clips takes `gameviews.broll_tracks(timeline)`. A closer game is a zoom with `"game": true`.

### removals.json
Every removal in time order, numbered as in review.md: `[{"num", "range", "cut", "kind", "group",
"label", "text", "reason", "sure", "restored", "clean_at", "said_again"}]`. `keep` reads it.

## 5. The code map (`editkaro/`)
| Module | What it does | From ClipKaro |
|---|---|---|
| `common.py` | settings, paths, json, `norm_token`, `is_sentence_end`, `has_devanagari`, `sound_key`, `roman`, `imread`/`imwrite`/`open_video`, `ffmpeg`, `probe` (exact frame rates, codecs, sound tracks), `fmt_ts` | `common.py`, `asrbench.sound_key` |
| `modes.py` | (EK-048) basic, standard, advanced: `TABLE` (switch by switch), `value(pdir, key)` = the one door: a wish in project.json, then `settings.local.json`, then the mode, then the default; `choose` (his word), `line` (the first message), `mode [project]`. `settings()` knows no mode, so what is not in the table (the cut, sound, `qa`, captions, private data, the score to reach) can't follow one: only the modules listed in `tests/test_modes.py` may ask | the three modes' words |
| `ingest.py` | files in order, VFR check, timeline frame rate, `audio16k.wav`, YouTube links for tests | `fetch.local_source`, `download` ideas |
| `transcribe.py` | language, model choice, transcription in pieces, repairs, words with parts, transcript.txt; verbatim option | `fetch.py` (most of it, copied) |
| `sound.py` | YAMNet sound events in 60 s blocks | `sound.py`, `speakers.model_file` |
| `tidy.py` | made-up words during laughter/noise, loops → unsure | `tidy.py` |
| `gamecam.py` | (EK-028) is it a game, where the webcam is (a steady small face, its round or square border, the picture around it), `gamecam <project>` | `facecam.py` (the finding, made smaller) |
| `gamescan.py` | (EK-028) the look at the game, in a process of its own: numbers 4 times a second, SigLIP and OCR every 2 s, YAMNet, his face at 8 times a second in the enlarged webcam -> `game/` | new |
| `gamecut.py` | (EK-028) the cut of a gaming video: the quiet stretches (Q list), what is held, their pictures, cut.json `"game"`, the soft fades | new |
| `gaming.py` | (EK-028) his reactions (a laugh, a shock, a start with the head, after a fail, both hands up), what the game shows in the edit's times | new |
| `streamscan.py` | (EK-030) the quick look at a whole stream: 4 small grey pictures a second, one larger picture every 4 s, his webcam 2 times a second, loudness -> `stream/scan.npz`, `pics/`, `looks.json`, `face.json`; break screens, marks | `eagleeye.py`, `kind.py` (the ideas, made smaller) |
| `fun.py` | (EK-040) the fun of a gaming video: the shelf (since EK-041 in the library: `funlib.py`; his own folder, the sounds folder), polish.json `"fun"` checked (`resolve`, `check`), laid on V6 and A3 or as stops (`lay`), `fun` | new |
| `fundraw.py` | (EK-040) draws it: clips cut out of their green, stickers, emojis, words with a black edge, flashes; PNG runs and ProRes 4444 | new |
| `funlib.py` | (EK-041) the memes, sounds and music in `library.db` (`fun_things`, `fun_uses`): which video used what, the order things are offered in, `library --memes` and its page | new |
| `funscene.py` | (EK-041) music at a moment with its level against the voice, the looks (clips of the finished picture), a comment's card, labels; is a comment real? | new |
| `jokes.py` | (EK-043) a written joke drawn as the thing it talks about: the list of designs, what the editor reads, drawing (`assets/jokes`: a web page, GSAP, one hidden browser through `draw.mjs`), its pictures for V6 and for a stop; called by `fun.py` |
| `textmotion.py` | (EK-043) the texts that move: curves, twelve movements as tables of numbers, six styles, motion blur, the bars; called by `fundraw.py` (a see-through clip) and `fun.stop_clip` (on a picture that stands still) | new |
| `chat.py` | (EK-041) a stream's saved chat, words and times only, `output/<stream>/stream/chat.json`; the messages he answers, for the readers | new |
| `funmusic.py` | (EK-045) music: what code can measure of a piece (`facts`: length, silence, tempo, a voice, its notes as a fingerprint; kept in `fun/music.json`), `check` before it goes on the shelf (`funfetch.take_music`), the order it is offered in (`order`, asked by `funlib.in_order`), `fun --music` | new |
| `funfetch.py` | (EK-041) new files: fetched one every few seconds, ten at a time looked at by Gemini (no time left there: `--sheets`, Claude helpers with pictures, the title and the words heard), the good ones onto the shelf (`fun/new/`) | new |
| `funfresh.py` | (EK-041) `fun --fresh`: the weekly look, out of fashion after 120 days; where to look is in `fun/sources.json`, on this computer only | new |
| `funtone.py` | (EK-053) what a video lives from, written down before the first joke (`polish/fun-tone.json`): it stands first in the editor's input, and `polish --check` counts the jokes made of it; the one rule about cheeky jokes |
| `funshelves.py` | (EK-054) film lines: the kinds of moments (`data/fun_kinds.json`), which clips stand on which shelf, filling them beside an edit, the scenes of a video for two choosers (`polish/shelves/`), what both said put together, and what he says about a clip for a scene (table `fun_said` in library.db) |
| `funsame.py` | (EK-054) is this line there already? Words by their sound (Hindi or Latin letters, "kaun" or "kon"), then the pictures: how much of one clip is found in the other, and how large the scene stands in it; asked before anything is fetched |
| `funcare.py` | (EK-054) the weekly care of the shelves, in a program of its own behind everything else (`beside()`, called by `final --look` and `autopilot --report`): is somebody editing (`busy`) or playing (`played`), doubles, the look at each clip (`funfill.asked`), clearer copies, new lines for the thinnest shelves; what it changed, with the way back, in `fun/care.json` |
| `funmend.py` | (EK-053) what the fun layer had at the last build (`polish/fun-built.json`): a joke that went out with nothing in its place is told |
| `funstart.py` | (EK-049) the first set of memes, sounds and music: from a name in `data/fun_starter.json` to a file that is really the thing (which result first, are the words said in it, which seconds); what a helper found popular, checked. Knows nothing of EditKaro (ClipKaro may carry a copy) | new |
| `funfill.py` | (EK-049) EditKaro's side of it: when the first set starts (`beside()`, called by `gamecam.py` and `stream.py`), searching, fetching, hearing, putting on the shelf, the one look, the weekly look without `fun/sources.json`, `library --memes --remove` and back again; everything in `fun/start.json` | new |
| `funnow.py` | (EK-045) `fun --now`: the list of what people laugh about now (`fun/now.json`, on this computer only): when the helper is asked and what it is given (`output/trend-scout/`), its answer checked (two places apart, every page opened, the page's own date), rising / everywhere / old by the day it was last seen, waiting when its use is only guessed, the block for the editor, the storyboard's "why here"; what is a clip or a sound goes on to `funfill.py` | new |
| `funjokes.py` | (EK-045) three ideas for a written joke (polish.json `"versions"`): what is wrong with them, `settle()` (the chosen one takes the entry's place; called by `fun.resolve`, `check`, `lay`), `fun <project> --judge` (the input and the picture pages for the `editkaro-joke-judge` helper, its answer checked and taken), everything in `polish/jokes/`; the jokes he praised or refused: `fun/loved.json` on this computer only, filled from the watch page, `fun --loved` | new |
| `opening.py` | (EK-052) the opening of a stream's video by what is seen: `signals()` (what code sees and hears in the game and in his face, for a whole stream and for a video), `place()` (a part onto its event, or "nothing happens"), `stream <video> --opening` (what code measured, the sheet for the `editkaro-video-judge` helper, its answer, `--move`), `trimmed()` (the seconds the helper named go, no word is cut); everything in `opening/`. The words over it: `teaser.py` (`lay_words`) | new |
| `funseen.py` | (EK-052) the fun in the picture: `fun <project> --look` (pictures of the cut and the game's own words for the `editkaro-fun-finder` helper, never a word that was said; its answer checked and told with a ready anchor), `--quiet` (stretches longer than usual in the earlier videos beside this project), `--count`; `polish/jokes/look-*`, `seen.json` | new |
| `strangers.py` | (EK-053) who watches a video made to entertain: the inputs of up to three strangers (`critic/r<N>/viewer-<who>.txt`, or `polish/strangers/` with `fun <project> --watch`) with their own sheets, without a reason and without the reader's marks; what was added (`things()`); their answers checked and kept, look by look, in `critic/strangers.json` | new |
| `funscore.py` | (EK-053) the fun mark: its weights on top, `mark()`, what has to go, the three weakest places, both marks in words for the storyboard, autopilot's message, the watch page and posting; `fun <project> --score`, `--said`, `--agree` | new |
| `jokeproof.py`, `web/proof/` | (EK-045) old jokes beside new ones on a page, unmarked (`fun --proof <folder>`): moments drawn by a seed from finished videos, a brief for the writer that never tells the old joke, both jokes built the same way from the same seconds of `clean.mp4`, the key in `key.json`, his picks (`--picks`) in plain words | new |
| `funlook.py` | (EK-045) code's weekly look for it, beside other work: the newest videos of the channels in `fun/sources.json`, what several of their viewers write (counted, no name kept), what their editors put in (Gemini, each video once), the sounds that climbed, the day's searches about games; `fun/now-look.json` | new |
| `funreplay.py` | (EK-045) `fun --replays`: the "most replayed" curve and the times named in comments of the videos `funlearn.py` has a list of (library.db, table `replays`, made with the first curve), four more popular videos a week from the channels in `fun/sources.json` (the curve first, Gemini only for one that has a curve); `against()` = every second against the rest of its video, `group()` = a kind of moment or thing with its error (whole videos, never single things), `marks()` and `lines()` = what is clear, for the editor's input; `fun/replays.json` = when it last looked | new |
| `funlearn.py` | (EK-041) a tool for learning: Gemini watches a public video and writes down every added thing by kind of moment | new |
| `funwatch.py` | (EK-040) a tool for learning: one edited video packed for a helper (pictures, sudden changes, sounds, the most replayed seconds) | new |
| `stream.py` | (EK-030) `stream`: fetching, the readers' files, their scenes checked, the choice checked and fitted to the length, the list and its page (shorten's), the video's own project | new |
| `gamestyle.py` | (EK-037) measures one edited gaming video: the player, every large face (how it came, how large, how long, what was before it), the game closer, black, grey, stopped; the helper's packet | new |
| `stylekinds.py` | (EK-037) the card of another kind than a review (`KINDS`: gaming): the lines, honest numbers, his yes line by line, `in_use` = what the edit asks | new |
| `stylecompare.py` | (EK-037) `style gaming --compare`: a stretch of a project twice, side by side | new |
| `quicklook.py` | (EK-034) look before you listen: parts without sound, break screens (still pictures, their words read), from a file or from YouTube's sound and preview pictures; a channel's list; the words of another copy fitted -> `stream/quick.json`, project.json `"nothing"` | new |
| `quickwords.py` | (EK-034) the two listens to a stream: all of it quickly (`transcript/heard.json`: `"quick": true`, what was unclear), then `careful` for the chosen stretches; `refuse`: never into an edit | new |
| `wordsbench.py`, `funwatch.py` | builder's tools: which way of writing down words is how fast and what it loses; what makes an edited video fun | the idea of the first: `asrbench.py` |
| `facemoves.py` | (EK-030) the picture that moves to his webcam: how far, how fast (`scales`), which one (`offer`), the "maybe" smiles, the clip itself in the video's own colours, the game's lines kept in place | new |
| `gameviews.py` | (EK-028) the three views: the seconds for his large face (`moments`), `game/faces.jpg`, polish.json `"faces"`, `"zooms"` with `"where"`, `"attempts"`; the pictures (V5, V2) and the counter (V3); the storyboard's and the critic's words for them | new |
| `alongside.py` | (EK-029) two recordings lined up by their sound (sound prints over the whole length, a line through them, then sample by sample at three places), refused when not sure; whose sound; the second one's tracks; `pair` | new |
| `lineup.py` | (EK-036) every file of one side in every file of the other one: windows, lines, pauses and their place, what can't be true together, the right order | new |
| `inparts.py` | (EK-036) `pair` with several files or a pause: his answers, the sound of the video over all files, the second one alone as a part | new |
| `twoviews.py` | (EK-029) which of the two is seen and why: a tutorial's views, the corner, closer, what he said (`views.json`); the storyboard's, the critic's and the helpers' words for them; `views` | new |
| `whotalks.py` | (EK-029) a podcast: who talks (a microphone each; else voice prints say when, and who moves along with each voice says whose it is; not clear: one question), "haan" ignored, both, the listener's look | new |
| `screenlook.py` | (EK-029) what happens on a screen recording and where, and what nobody should read (the proof cards' text reader) | new |
| `sidebyside.py` | (EK-029) two recordings in one picture: boxes, closer, the blur, the stills, the saved video | new |
| `voiceonly.py` | (EK-032) a recording that is only a voice: the plain picture under it, what the helpers are told, every second a picture (`stretch`, `fill`: the picture before, a detail, a card, a red hole) | new |
| `stillmove.py` | (EK-032) a still picture as a slowly moving clip: whole or cropped, a detail, towards a point | new |
| `oldsources.py` | (EK-032) a documentary's old pictures: museums and Wikimedia Commons, when each was made, its credit line, whom nobody pictures (`data/faith_words.txt`) | new |
| `whenwhere.py` | (EK-032) dates and places: the reader's `when` marks, was it really said, the points of a line of years | new |
| `maps.py` | (EK-032) `maps.json` held against its sources (a border, a place, a way without one stops the map), the pages opened, the places in plan.json (`MP1` ...), the clips on V2, the storyboard's, the critic's and the description's lines; `map` | new |
| `mapdata.py` | (EK-032) the map files: fetched once, checked, packed; a state's shape for a year, a town, a country; India's outline against seven places | new |
| `mapdraw.py` | (EK-032) one map drawn: the projection, the land, a state that grows from year to year, places, a dashed way, the camera | new |
| `takes.py` | the retake finder: retakes, passages, restarts, fumbles, cues, unclear; takes.txt and parts | `cut.false_start` (generalised) |
| `timeline.py` | removals snapped to words, pauses, slivers, parts, frames, fades, clean time | `cut.snap_range`, `jump_pieces`, `join_fade`, `piece_fades` |
| `cut.py` | reading and checking cut.json ("said once"), building timeline.json, merging parts | new |
| `teaser.py` | the opening's look: black-and-white copies of its clips for Resolve (`resolve/teaser/`), its label on V4 with the logo in it | new |
| `review.py` | review.md | new |
| `edits.py` | `keep`, `remove` | new |
| `render.py` | clean.mp4: chunked frame-exact picture, sample-exact sound, loudness, jump zoom | `edit.video_encoder`, `mix_audio`, `encode_audio`, `true_peak` |
| `export.py` | timeline.otio, timeline.xml (FCP 7, written directly), removed.otio, edit copies, size estimates | new |
| `bgblur.py` | 1.1.5: `blur`: the talking clips' background blurred (Robust Video Matting + a learned wall; on Windows on the graphics card through DirectML, its own folder in the cache), one copy per recording (`resolve/media/<name>.blur.mov`, map in `blur/blur.json`); export's `picture_for` points V1's picture at it, the sound stays; 1.2.0: `--check` (is the room busy?); EK-022: only after his yes (`"background_blur": "ask"`, `--offer`, `--yes`, `--off`, `--keep-sharp`), made of parts (blurred, or packed as recorded) read by the recording's clock; `outline()` is where a second model goes; `source_of` for render, the preview and the storyboard | new |
| `matanyone.py` | EK-022 phase 2: the better outline model (MatAnyone-E, the default since the owner's review of 25 Dec 2026; non-commercial, its files never in the repo: `get`, `blur --get-model --agree`, fetches them from EditKaro's release `blur-model-1`, each checked): EditKaro's own runner of its three graphs, the five pages of its memory, the good moment it starts from (`blur/start-<name>.npz`), and the reasons why today's model does it instead; `bgblur.Finders` picks per recording, `bgblur.Watch` gives back a hand it missed, `bgblur.compare` checks both at the hardest moments | new |
| `wrist.py` | (EK-031) a watch or strap the outline model left out: what lies beside the outline, differs from the learned room (not a shadow, a thin line, or black before black) and is at a wrist the hand finder of `gestures.py` sees joins the outline, followed for up to 12 looks without the hand; one `Wrist` a stretch, called in `bgblur.blur_stretch`; `"blur_keep_wrist"` | new |
| `seen.py` | EK-022: which stretches of his recordings the edit shows (under a full-screen clip, a shot without him, a scene he named: not), with their margins, and how a stretch is cut into blurred and as-recorded parts; no pictures, only frame numbers | new |
| `quality.py` | 1.2.0: how good a found video looks, measured once on its 360p search copy and kept in the asset index: its best height, sharp or soft (fine detail against itself at half size), a watermark's corner; the judge's sheet reads it, and `broll` ranks a soft or marked source a little behind a clean one; EK-018: `grade` (good, ok, low) for the library | new |
| `final.py` | 0.12.0: finds your export from Resolve (the final folder, then Videos / Desktop / Downloads / home), checks it is finished, makes the upload MP4 (H.264 at YouTube's rates, -14 LUFS) | new |
| `post.py` | 0.13.0: the posting texts checked against YouTube's rules, chapters from transcript lines, credits; `final/post.json` for PostKaro (the long video for YouTube + Facebook, the Instagram teaser after YouTube) and its "Post it" link | new |
| `learn.py` | (2.0.0) `learn`: reads the file "EditKaro save my edit" (`resolve_save.lua`, a second Lua script next to the button: your "v1" and EditKaro's "v0" as Resolve sees them, written with `bmd.writefile`) with a reader for Lua tables; every clip of your recording back to the recording's own time (its file, edit copy or blurred copy, a part inside a file); the cut compared as kept stretches (put back: which removal; cut more: words, pauses, edges), the zooms per piece, the other clips paired by file and expected place (`Mapper`: a clip that only moved with a cut has not moved; a moment played twice, as in a cold open, takes the nearer copy), then deleted / swapped / moved / longer / shorter / another moment / box / volume / turned off, yours and your markers; patterns become rules to offer (`patterns`: a rule and its reason apart), one-offs listed; `--add` into `rules.md`, `--test` keeps them aside (`--parked`, `--unpark`), the history ("also in") in the cache | new |
| `viewlearn.py` | (EK-035) who is on screen, for `learn`: both timelines turned into spans of the recording's own time (first, second, corner, both, something else; by file, not by track; opacity, switched-off clips and tracks, crop and zoom read), a cut in between taken out, each moment of the opening matched to its place; the difference as rows with EditKaro's reason (`changes`), their words (`line`, `lines_of`), the private places uncovered (`warnings`); `changes.json` "views" | new |
| `viewrules.py` | (EK-035) what such a change means as a rule: a table from a finding's kind and `detail` ("smile", "corner:top left") to plain words and to what code follows (`about`), the limits, opposites (`family`, `outvoted`), a video's rules as one (`together`) and the storyboard's "(your rule R12)" (`ends`). `rulefacts.view_rules` reads them from `library.db` (`rules.follows`; only rules older than the video), `gameviews.moments`, `twoviews.lay` and `whotalks.views` follow them | new |
| `cleanup.py` | 0.12.0: what a clean-up deletes and keeps ("keep the edit" / "all"), B-roll downloads only this project uses; deletes only with `--yes` | new |
| `handoff.py` | 0.11.0: Resolve first: `resolve` (the button's plan, the Deliver page by free space, starting Resolve, what is left), the edit's sound for the checks, install.py's Resolve check | new |
| `qa.py` | the automatic checks | `qa.media_stats` ideas, the report style |
| `find.py`, `fixword.py` | phrase search (also by sound), fixing a misheard word; EK-033: `put` and `reach` carry it into the .srt files, the plans' `say`, the texts on screen and the posting texts, `keep_fixed` into a new transcription | `find.py`, `fixword.py` |
| `unclear.py` | (EK-033) the words that were hard to hear: which places are doubted (`doubtful`, `places`), what else knows the words (names, the game's own subtitles), the ranked list (`judge`, `Seen`), with `--listen` a second model (`listen`, the one of `quickwords.py`; kept in `unclear/heard.json`) laid over the first (`compare`), the page with sounds (`write_page`, `board_of`), the answers (`take`) | `clipper/hearing.py` (the "no" words) |
| `heardnames.py` | (EK-033) names you corrected, kept a game or series (table `heard_names` in library.db, made the first time), put right in the next video by itself (`apply`), taken back (`undo`), forgotten | new |
| `lowquality.py` | (EK-018) low-quality library clips: the marks (`library --low`, `--not-low`, the judge's), the list, measuring a source before it covers a place, the better copies found (`better_found`, table `better_copies`), the clips named to the critic (`placed`) | new |
| `librarytree.py` | (EK-023) the library as a tree: `library --tree` (`--dry`, `--undo`, `--again`) and `--put`; what a title belongs to (`branch_of`: TMDB's shared-world keyword, its collection as a level under it, Wikidata for games and what TMDB does not know; two franchises for a crossover; unsure = nothing); what a source's title surely names (`Namer`); the labels as rows of tables that were there (`subject_links`: `is_a`, `part_of`, `version_of`; `source_subjects`), each with who said it (`by`: tree, plan, you) since schema 10; the change in one transaction with every table counted and compared (`_change`), a copy first; `Tree`: how far a source is from a place (same title, same franchise, another), another version of its character; `keep_up` during an edit; the thin branches | new |
| `sorttitles.py` | (EK-031) the clips code could not sort, read by helpers: `library --sort-titles` (packets in `output/library-sort/`), `--take` (the answers' form, each title known to TMDB or Wikidata, `Reading`: what would be written, one transaction by `librarytree._change`), `--undo` (`take_off`); its labels are by `read`, the readings are the table `title_reads` (each clip once; a clip whose title nobody could be asked about waits there); fan dubs and reactions get the mark of `lowquality.py`; who was read stands behind a video's title for the search | new |
| `fresh.py` | (EK-024) newer official footage: which titles of a video are due (table `checks`), what TMDB and the official channels' feeds have that the library does not (`ask`; yt-dlp's channel list when a feed is down), which of it fits a place (`fits`, `choose`), the characters without an official clip searched again (`climb`, table `climbs`), the sources for the judge (`pool`), "fresh footage" (`now`), `library --fresh` (`report`); what one video got is in `broll/research/fresh.json` | new |
| `sameshot.py` | (EK-024) the very same shot in an official video: the fingerprints of both videos' pictures compared at one shift in time (`compare`, `look`), kept in `better_copies` with how it is known (`link`), taken back (`undo`); `library --clearer` | new |
| `linknames.py` | (EK-024) his own links keep the character, the actor and the film they were given for (`keep_all` after a search, `by_hand` for `library --who`) | new |
| `pictures.py` | (EK-019) the owner's rules for the picture: how much his face is on screen as a number (`face_line`), the old share rule behind its setting, small pictures made full screen unless he asked (`full_screen`), the pictures counted in each quarter of the video (`quarter_lines`) | new |
| `clipedges.py` | (EK-020) the last step of `broll --place`: the first and last 0.45 s of every clip read from the sharp file (a flash of another shot or a black frame: the clip moves inside its own shot or gets a little shorter), the same shot in two places named, one sheet of all clips; remembered in `broll/edges/` | new |
| `card.py` | (EK-016) the graphics card in one place: `session` (a model on the card when wanted, free and able, else the processor; DirectML on Windows, CUDA on Linux), `ffmpeg_args` (a video job's reading and writing on the card), `free` (at most half its memory in use, not kept busy), `used` (a fact for the stopwatch), `model` (a small model that tries itself on this card once: `card.json` in the cache; all models on the card share one turn, `OnCard`), `sampled` (reading a recording on the card, only the wanted pictures copied), `x264_or_card` (small videos written), `together` and `ahead` (several pictures at once, in order; the next stretch opened early), `room` (the planner), and the tables `MODELS` and `JOBS` behind `python run.py gpu`. A new model or video job gets a row there | new |
| `together.py` | (EK-016) `python run.py together <project>`: the steps that only read the edit (`STEPS`, with the memory each needs) side by side, their words one after the other. A new step gets a row there only when it changes nothing another one reads | new |
| `timing.py` | (EK-016) the stopwatch's table. `run.py` (`timed`, `write_time`) times each command; the command notes its project (`common.project_dir`), its models (`card.used`) and a page that waits (`common.clock`) in a small temporary file named by EDITKARO_CLOCK, and run.py writes one line to `output/<project>/timing.jsonl` | new |
| `arrange.py` | (EK-021) "Story order": the reader's topics -> `arrange.json` (the order, the opening's lines, lines to check), his list; `--approve`: the recording's stretches in the new order (`move.reorder`), every decision of cut.json carried over (`carry`), the same words checked, the reader's marks and the plan renumbered; `--undo` | new |
| `shorten.py` | (EK-027) "Make it 10 minutes": project.json `target_minutes` -> `read/shorten-input.txt` -> the helper's `read/shorten.json` (stretches, a reason, a weight 1-5, what stays, pairs) -> `shorten.json` (his list; every length is a cut built in memory: `seconds`, `pick`, `never`, `pairs`), the page (`board_of`, on boardserver.py); `--approve`: removals with `"by": "shorten"` in cut.json; `keep_full` (from `cut`) writes `cut.full.json` and `timeline.full.json` with every later change; `for_resolve` gives export the full version (`edit.json` `more`); `before_move`/`after_move`: the list keeps to its lines when arrange.py renumbers; `--undo` | new |
| `access.py` | (EK-020) which of EditKaro's folders Claude Code lets a helper change without a question (both the link and the place behind it must be allowed), and adding the missing ones to `.claude/settings.local.json` (`python run.py access`, install.py) | new |
| `youtube.py` | the one way to run yt-dlp; (EK-017) the pace (`_wait_turn`, across all workers), the rest after a refusal, the line of refused videos (`put_off`, `line`, `since`), `patiently()` for a step with nothing else to do, the login file (looked at by the names of its entries, a copy for yt-dlp, dropped when it dies, a new one found while it runs), the one warning, `python run.py login` | copied, then EK-017 |
| `downloads.py` | (2.1.0) downloads fetched a few at a time just before the loop that needs them; (EK-017) `try_again`: the line of refused videos, one by one, at the end of a search; `beside()`: the next videos fetched while the graphics card looks through this one, those not started yet taken back when a place stops early | new |
| `standins.py` | (EK-017) `--place --draft` and `--sharp`: the small copies that stand in for the sharp clips, swapped in the newest timeline at the same seconds, and the refusal of export, render and resolve while one is left | new |
| `estimate.py` | (EK-017) how long a B-roll search takes: the videos, pictures and seconds counted while it runs (into `timing.jsonl` as `counts`), the speeds of the last 3 searches, the first line, the line every 10 places, how far off it was | new |
| `chips.py` | (EK-038) which graphics chips the computer has (Windows' own lists, Linux' own files; no package), which one is used (`"card"`), and `MAKES`: what each make's encoder and reader are asked for. The NVIDIA row is compared letter by letter with a photograph (`tests/test_card_photo.py`, `tests/data/card-nvidia.json`): never tidy it up. A chip is found by its maker, never by number 0 | new |
| `trials.py` | (EK-038) another make's encoder (`writes_as`: as good a picture, not much bigger, clearly faster) and reader (`reading`: the very same pictures, clearly faster) tried once a computer; kept in `card.json` with the maker's name before the job's. An NVIDIA card is never tried here | new |
| `modeltrials.py` | (EK-038) the models on another make's card, each tried in a program of its own (`own_process`: a crash is a no), with the exams of the big ones (`pictures`, `words`, `outline`, `outline-fine`) | new |
| `gpu.py`, `models.py` | the NVIDIA self-test, the list (`gpu`, `--try`, `--report`), robust model downloads (cache shared with ClipKaro) | copied |
| `captions.py` | (0.8.0) cues from the kept words (pauses, sentence ends, commas, 2 x 42 letters, 1-6 s), `.srt` for clean.mp4, preview.mp4 and Resolve (the cold open first), the ASS file the preview burns in (libass, EditKaro's fonts) | ideas from ClipKaro's captions |
| `finalcheck.py` | (0.8.0) the voice's level where takes meet (in every `qa`); `qa --listen`: every join heard again by the speech model (one file of all the joins), sync by sound (cross-correlation with audio16k.wav) and picture (frames against the recording); qa-listen.json | new |
| `synth.py` | (0.9.0) built-in sound effects made with numpy (whoosh, ding, boom, boing, sparkle, wah-wah, riser, ka-ching, chord, low hit), written once to ~/.cache/editkaro/sounds-builtin/; `polish.folder('sounds')` uses them last | new |
| `look.py` | (0.9.0) contact sheets of the clean video (a picture every 10 s, 30 a sheet, index.txt with the words) for the kinds of video where the picture decides | ideas from ClipKaro's frame sheets |
| `reader.py` | (1.3.0) `read`: a picture of the owner per line (the loudest word; long lines, laughs and the clock too), cropped around his face and hands (YuNet), 21 a sheet; the marks code measures (laughter, louder/quieter against the lines around, pauses, speed, looks away); the reader's input (parts for long videos), merging and checking `read/reader.json`; `line_marks` for the planners | new (sheets and markers as ClipKaro's `watch.py`) |
| `thoughts.py` | (EK-019) the same thought said again in other words, for `takes`: code's guesses (`meaning.py` + rare shared words, within 90 s), the page a helper reads once (`takes-meaning/read-NN.txt`), its answer kept in `takes-meaning/thoughts.json` with each place's second in his own file (so it survives `move`); the M groups (kind THOUGHT) in takes.json, which `cut` treats as offers | new |
| `questions.py` | (EK-019) `output/<project>/questions.json`: every question the owner is asked about a video, once: `[{id, q, stage, file, at, where, quote, asked, reply, replied}]`; `file` and `at` are the recording and its own second, so a place survives `move`. `--ask` prints how to ask it or ALREADY ASKED; `--reply`; `brief --check` writes the plan's questions down and refuses one that is done | new |
| `brief.py` | (1.3.0) the plan the owner approves before a full edit: `brief.json`'s check (plain words, the opening as the storyboard checks it), the plan message, `--approve` (direction and opening into the edit, his words kept), `plan_lines` and the marks' legend for the B-roll planner and polish | new |
| `critic.py` | (1.4.0) `critic`: pictures of the finished edit (the storyboard's stills: no render) at every change, clip ends, every 5 s and strips where things move, with the words said under each, 16 a sheet; what is on screen in words (the clip's source title and channel, never the planner's reasons); the facts code measures (face share and runs of clips, a joke under a full-screen clip, a scene with too little picture, the same source stretch twice, a title without its clip, text over the face (YuNet under the text's ink) or cut off, black or empty clip frames, purple cards); the critic's input (parts for long videos), the review's check, the merge (a must needs a code fact or a second critic: `--second`), `--skip`, round 2 on changed pictures only (`--again`), `owner_list` for the storyboard; 2.0.0: the score (`AREAS`, `score`, `settle`: six areas out of 10 from what is still open, at most 9.0 with a must left), rounds until `min_score` or 1 + `max_fix_rounds` (`before.json` per round, `--stop`), facts for the cut, the sound and the pace (`qa.cuts_inside_words`, a busy minute, the music's dip, `polish.still_stretches`), `owner_score` / `score_warning` for the storyboard and `post` | new (ClipKaro's blind critic: `critic.py`) |
| `research.py` | (1.5.0) the researcher: the plan's places grouped by subject (the actor, else the character, else the film) with what each needs (variety, exact, brief); the researchers' inputs (3 subjects a file) and the check of their answers; each subject's pool (the library's mapped sources, the researcher's links and YouTube searches, capped); source maps kept in the asset library (010: the source's moments in `library.db`; until 2.1.0 `<source>/map.json`: each stretch with seconds, who, what, mood, shot, what's bad; Gemini's times moved to the shot cuts); candidates from the maps (the words of what it shows, a light mood under a playful video, never a stretch marked bad); the judges' maps saved | new |
| `gestures.py` | (1.6.0) `gestures`: your face and hands along every kept stretch (decoded on the NVIDIA card where it can be): MediaPipe's palm finder and 21 hand points (the OpenCV model zoo's ONNX files, run with onnxruntime; the zoo demo's steps), YuNet on a half-size picture, ClipKaro's expression model every 2nd picture; `read/face-hands.json` kept per stretch (after a change to the cut only new stretches); the rules on the points (a heart: two curled hands whose index tips touch; fists at the chest; thumbs up with a stretched thumb; a flat hand resting low and still on the chest; a hand on the face; a laugh, a big smile, surprise on the video's usual face size), held long enough, tied to every line they span; the reader's marks and pink pictures, the polish input's YOUR HANDS line and an effect's "where", the plan's effect NOTEs | new (the expression part from ClipKaro's `reactions.py`) |
| `refclip.py` | (2.0.0) `refclip`: a moment of another video to copy from: only the stretch fetched (yt-dlp `--download-sections`, or ffmpeg from a file), measured (`shots.detect` and `motion`, `colours.all_clusters` and a readable set, YAMNet on the mix, loudness) and drawn (sheets); Gemini watches the stretch's file (`gemini.with_keys`, `fps` up to 4) with a JSON schema in EditKaro's graphic kinds; never a file on this computer, his channel (`my_channels`) or `--mine`; Claude's `claude.json` when Gemini can't; the REFERENCE lines for polish and the B-roll planner, the plan's `reference`, `colours --pick reference` | new |
| `gemini.py` | (1.5.0) Gemini by plain web calls: the Interactions API (`generateContent` if refused), a YouTube video by its link, another internet clip uploaded and deleted after, `store: false`; refuses anything that isn't an internet source in the asset library (never the owner's recordings); counts the free tier's 8 hours of YouTube a day; the map's prompt and JSON schema; 2.0.0: `with_keys` (the patient asking and the keys in turn, shared with `refclip`) and `fps` (pictures a second, `processing` on the video part) | new |
| `library.py` | (010) the B-roll library's memory: `~/.cache/editkaro/library.db` (SQLite, WAL, opened per step and closed): every source's record whole (as `index.json` had it) with its main fields as columns, its shots, its map's stretches as moments (an older map kept, not latest), its uses; `assets.index()` / `remember()` / `save_index()` read and write it (nothing is deleted there; `forget()` only for a site's terms); the move from `index.json`, the maps and `frames.json` (by itself the first time, compared before it is kept; `--move --dry`), a copy before every B-roll search and `--place` (the last 5), `--to-json` (the way back), `library` (what it holds) | new |
| `storyboard.py` | (0.7.0) the choices input and check, `--pick`, the beats, the stills drawn with Pillow (raw frame, zoom, B-roll, cards, text, logo), storyboard.html, the approval and render's gate (`sig` = the polish fingerprint + the cold open); 2.1.0: both storyboards (`--first`: pre-broll-storyboard.html), every line said per beat, the TV break's beat, the video's name, the answer boxes | new |
| `firstboard.py` | (2.1.0) the storyboard before B-roll: `broll --sketch` (purple cards in their places on V2), the yes and the search's gate, what came out different, his answers as text; export, render, resolve and the critic refuse a sketch | new |
| `proof.py` | (EK-025) the facts he states -> `proof.json`: which get a card (about one a minute), the green cards in the plan (`PR1` ...), his links and files from the storyboard's boxes checked and put in their places, one line per fact and what to do next | new |
| `capture.py` | (EK-025) a web address, a PDF or a picture -> pictures of the real page and where the words are on it: walls recognised and told (blocked, login, paywall, cookies, robot check), the site and the dates read from the page, the marked words compared with the browser's own highlight; EK-031: a vertical video gets the phone's page, 300 to 430 wide, by the captions' size; `run.py capture` | new |
| `assets/capture/page.mjs` | (EK-025) the page itself in the graphics engine's browser with no window: one screen after another, the words measured again at every picture | new |
| `proofclip.py` | (EK-025) the capture as a moving clip: the glide down, the move closer, the marker over the line, the rest dimmed, the strip with the source and the dates | new |
| `proofpages.py` | (EK-025) the pages of one video: one search input for the facts without a link, his number against the page's, a second source, the clips on V2, the credits, what the storyboard and the critic say | new |
| `triedpages.py` | (EK-031) `proof/tried.json`: every page that could not be used for a fact (address, why, when): the next one is opened, all are listed when none works, a link of his that is on the list is told on the page and in the chat, the next search leaves them out | new |
| `boardserver.py` | (2.1.0) the storyboard page with its answer boxes, served on 127.0.0.1 with a key until he presses a button; saves his answers (`first-replies.json` / `replies.json`) | new |
| `selftest.py` | the test runner | copied |

Files copied from ClipKaro say so at the top. EditKaro never imports ClipKaro: it stands alone.

Other files: `data/retake_cues.txt` (the cue phrases, the owner can add), `data/edit_cues.txt` (the edit
instructions said while recording: a type and words in order; an INSTRUCTION group in takes.json has `"type"`, and its
cut.json decision may carry `"instruction"`, what to do; `broll.spoken_instructions` finds the ones cut out and the
lines around them for the B-roll and polish inputs), `output/<project>/mine/` (the owner's own files for B-roll), `tests/test_editkaro.py`,
`tests/test_end_to_end.py`, `.claude/skills/edit-video/` (+ `references/deciding-takes.md`),
`.claude/agents/editkaro-take-decider.md`, `data/fun_cheeky.json` (EK-053: the cheeky set, made the same way), `data/fun_starter.json` (EK-049: the names of the first memes, sounds and pieces of music, what is said in each and what
to search for: no file and no address; `.claude/agents/editkaro-trend-scout.md`, EK-045, looks up what people laugh about now, and its clips are fetched too), `.claude/agents/editkaro-joke-judge.md` (EK-045: picks one of three ideas for a written joke, or none; EK-052: knows only what a viewer knows), `.claude/agents/editkaro-fun-finder.md` (EK-052: what is funny in the picture, without hearing anything), `.claude/agents/editkaro-viewer.md` (EK-040, EK-053: one of three strangers who watch the finished video; four words, no mark).

## 6. Design rules
1. **Never lose what was said.** Whole words decide removals; the "said once" check; unsure = keep
   and mark; every removal numbered with a one-command way back.
2. **Order never changes.** The timeline is the recording minus the removals, in order.
3. **Frame-exact and sample-exact.** Every edge on its file's frame grid; sound cut to the sample;
   picture and sound of a piece share their frames.
4. **Memory stays flat.** Sound is read in blocks; the picture is rendered and copied in chunks; long
   transcriptions go in pieces. One heavy job at a time.
5. **Plain files between steps.** Any step can be re-run or done by hand; nothing hidden.
6. **Thresholds in one place, with the reason** (top of `takes.py`, `timeline.py`, `cut.py`, `qa.py`).
7. **Compact text for Claude.** Claude reads takes.txt (about 100 tokens per group), not the transcript.
8. **Warn, never block** on the owner's choices (copyright, disk space); refuse only what would lose
   his words without a reason.
9. **Works on Windows, macOS and Linux:** UTF-8 everywhere (also named in every file and program read, 0.14.0), safe
   picture I/O for Hindi paths, ffmpeg found where installers put it, paths written as URLs for Resolve
   (`file:///C:/...` and network shares on Windows, read back by `qa`), file names Windows accepts (`safe_name`, no
   "con"/"nul" projects), a file in use waited for and never a half-done clean-up (Windows locks open files).
   Windows is checked by tests that pretend to be it (`tests/test_windows.py`).
