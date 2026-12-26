# Phase 2: the style card

> **Status: built 2026-11-24** (`editkaro/style.py`, `stylecard.py`, `shots.py`, `vision.py`; the `style-card`
> skill and the `editkaro-style-analyst` helper). Measured on 6 videos of the three confirmed channels.
> Built as planned, with these differences:
> - **The first sort uses motion as well as the picture.** A shot's first and last frames are compared once
>   its zoom and pan are taken out: a still picture changes less than 2.0 (out of 255) even while zooming,
>   footage more. The image model then only chooses among the still kinds or the moving kinds. (One middle
>   frame of a trailer looked like a photo to the model.)
> - **The target is the middle of the channels' own values** (each channel counting once), the range the
>   middle 80 % of all videos.
> - **A trigger is the word as written** (`{"text": "Pushpa"}`); code finds where it was said (up to 8 s
>   before the B-roll). The helper also gives `names_said` / `names_shown` for the "shown share".
> - **Text on screen** is read with the English models only; the channel's own watermark (text seen in 30 %
>   of the shots or more) is left out of the pop-ups.
> - **Dissolves are not measured** (no second shot detector): the reference channels cut hard.
> - **Sound effects and music are measured after splitting the voice off** (Demucs, `htdemucs` in ONNX): YAMNet
>   alone can't hear an effect under a voice (research.md, section 10). Music's level is then measured directly
>   (non-voice against voice loudness while words are said), not estimated from the gaps.

- **Command:** `python run.py style <niche>` (first niche: `movie-review`)
- **Build time:** about 3-5 days
- **Helper agent:** `.claude/agents/editkaro-style-analyst.md` (one per reference video)
- Editing words (B-roll, punch-in, contact sheet, LUFS ...) are explained in `glossary.md`.

---

## 1. The goal in plain words

You like how certain channels edit their movie reviews. Phase 2 **measures** how they do it, so later
phases can edit your videos in that style.

- EditKaro watches the latest 2-3 videos of each reference channel you name (confirmed with you
  first). Which channels they are stays on your computer (`sources.json`); the card calls them channel-1, -2, -3.
- It counts things a human editor would notice: how often the picture changes, how much of the time
  the host's face is on screen, how soon a named film appears after it is mentioned, how often a meme,
  a zoom, a sound effect or a text pop-up comes, how loud the music is under the voice.
- It writes the result as a **style card**:
  - `styles/movie-review/style.json`: the numbers, each as a **target with a range** (for example
    "face on screen 35 %, anywhere from 28 % to 45 % is fine");
  - `styles/movie-review/style.md`: the same card in words, for example "face on screen 35 %; a shot
    every 2.8 s; every named film gets 2-4 s of it within 0.5 s; memes on jokes; whoosh on most
    B-roll entries".
- **You check the card** and say whether it matches how those channels feel to you.
- Their videos are **analysed only, never reused**. They are downloaded small and deleted once the
  numbers are taken. Only numbers, small contact sheets and notes are kept.

Phases 3 and 4 read the card: Phase 3 to decide how much B-roll to plan, Phase 4 to choose zooms,
sounds and music, and to check the finished edit against it.

Other niches (gaming, tech) get their own cards later, from their own reference channels.

---

## 2. Inputs and outputs

### 2.1 Inputs

| Input | Where it comes from |
|---|---|
| The reference channels' links | you confirm them; saved in `styles/<niche>/sources.json` |
| The latest 2-3 long videos of each channel | listed by yt-dlp from each channel's videos page (no Shorts, no live streams, longer than 5 minutes) |
| Your notes on the card | `styles/<niche>/notes.md`, and overrides you ask for |

### 2.2 Outputs (folder layout)

```
styles/movie-review/
  sources.json          the channels, and which videos were measured (id, title, date, link)
  style.json            the numbers: targets with ranges (kept in git)
  style.md              the readable card (kept in git)
  notes.md              your comments on the card (kept in git)
  work/                 (git-ignored) the measurements, one folder per video
    <video-id>/
      words.json        what was said, with times (text only)
      shots.json        every shot and what was measured in it
      sheets/sheet-01.jpg ...   contact sheets for Claude (non-host shots, ~30 per sheet)
      input.txt         the compact text Claude reads with the sheets
      labels.json       Claude's final reading of each shot
      (video_480p.mp4, audio16k.wav: deleted after the card is made)
```

The `work/` folder holds thumbnails from other people's videos, so it is **never committed** and never
published.

### 2.3 Timeline tracks and markers

Phase 2 **fills no track and no marker**. It does not touch any project's `timeline.json`. It only
produces the style card, which Phases 3 and 4 read.

### 2.4 `sources.json`

```json
{
  "niche": "movie-review",
  "channels": [
    {"slug": "channel-1", "name": "<the channel's name>", "url": "https://www.youtube.com/@<handle>",
     "confirmed": "2026-12-01",
     "videos": [{"id": "abc123XYZ00", "title": "<title>", "published": "2026-11-20", "duration": 1122.4}]}
  ]
}
```

### 2.5 `shots.json` (one per video, written by code)

```json
{
  "video": "abc123XYZ00", "channel": "channel-1", "duration": 1122.4, "fps": "25/1",
  "shots": [
    {"i": 41, "start": 92.36, "end": 95.12, "transition": "cut",
     "face": {"host": true, "size": 0.41, "center": [0.52, 0.38], "faces": 1},
     "auto": {"talking_head": 0.81, "movie_clip": 0.08, "meme_gif": 0.02, "poster": 0.01},
     "text": {"area": 0.0, "words": ""},
     "motion": {"scale_start": 1.0, "scale_end": 1.0, "zoom_per_s": 0.0, "pan": [0.0, 0.0]},
     "punch_in": false,
     "sfx_at_start": null},
    {"i": 42, "start": 95.12, "end": 98.00, "transition": "cut",
     "face": {"host": false, "size": 0.0, "center": null, "faces": 2},
     "auto": {"talking_head": 0.05, "movie_clip": 0.77, "meme_gif": 0.04, "poster": 0.03},
     "text": {"area": 0.02, "words": "IN CINEMAS"},
     "motion": {"scale_start": 1.0, "scale_end": 1.0, "zoom_per_s": 0.0, "pan": [0.0, 0.0]},
     "punch_in": false,
     "sfx_at_start": {"kind": "whoosh", "score": 0.72, "at": 95.08}}
  ],
  "audio": {"music_under_speech": 0.83, "music_below_voice_db": -17.5, "voice_lufs": -14.6}
}
```

`auto` holds the first, automatic sort (scores from the image-text model, 0 to 1). It is a guess;
Claude makes the final call in `labels.json`.

### 2.6 What Claude reads: `input.txt` plus contact sheets

The text is one short line per shot, with the words being said. Host shots that the face check is sure
about are counted, not listed, and not put on a sheet.

```
VIDEO abc123XYZ00 "<title>" 18:42, 412 shots (median 2.6 s), channel channel-1
HOST (sure, not on the sheets): 141 shots, 34 % of the time; sheet H shows 12 of them
SHEET 1 (shots 42-77)
S42 1:35.1-1:38.0 2.9s auto movie_clip .77         text "IN CINEMAS"  said "...aur phir [Pushpa] ka woh scene..."
S43 1:38.0-1:39.2 1.2s auto meme_gif .58 / still .21  text "BRUH"     said "...kya hi bolein"
S44 1:39.2-1:42.4 3.2s auto poster .66             text "-"          said "...[Kalki] ki baat karein toh..."
```

Words in `[brackets]` are likely names (capitalised words, film titles found in the transcript). Each
contact sheet holds about 30 thumbnails (the middle frame of each shot, about 220 px wide), each
labelled with its shot number and time.

### 2.7 Claude's labels: `labels.json` (one per video)

```json
{
  "video": "abc123XYZ00",
  "shots": [
    {"i": 42, "kind": "movie_clip", "what": "a fight scene from the film being explained",
     "trigger": {"word": 2203, "text": "Pushpa"}, "why": "named film"},
    {"i": 43, "kind": "meme_gif", "what": "a facepalm reaction", "trigger": null, "why": "joke"},
    {"i": 44, "kind": "poster", "what": "poster of the film named", "trigger": {"word": 2219, "text": "Kalki"},
     "why": "first time this film is named"}
  ],
  "confirm_auto": "all other shots: auto label is right",
  "intro_ends_at": 24.6,
  "hook_first": true,
  "habits": ["a poster the first time a film is named, a clip after that", "memes only on jokes"],
  "notes": "uses split screens to compare the old and new versions of a scene"
}
```

The kinds are fixed: `talking_head`, `movie_clip`, `still`, `poster`, `meme_gif`, `text_card`,
`screenshot`, `map_diagram`, `gameplay`, `pip`, `split`, `other`.

### 2.8 `style.json` (the card's numbers)

Each number is a **target** (the middle value across the measured videos, weighted by their length)
and a **range** (what most of the videos fall inside: the middle 80 %). Shares are fractions of the
running time (0.35 = 35 %).

```json
{
  "version": 1,
  "niche": "movie-review",
  "made": "2026-12-02",
  "measured": {"channels": 3, "videos": 9, "minutes": 151.4, "shots": 3270},
  "blend": "all channels, equal weight",
  "targets": {
    "shot_length_s": {"target": 2.8, "range": [2.2, 3.6], "note": "median time between two picture changes"},
    "cuts_per_min": {"target": 21, "range": [17, 27]},
    "face_share": {"target": 0.35, "range": [0.28, 0.45], "note": "the host's face is the main picture"},
    "longest_face_s": {"target": 12, "range": [8, 20], "note": "a long face stretch without B-roll: 9 in 10 face stretches are shorter"},
    "broll_share": {
      "movie_clip": {"target": 0.38, "range": [0.30, 0.46]},
      "still": {"target": 0.08, "range": [0.04, 0.12]},
      "poster": {"target": 0.03, "range": [0.01, 0.05]},
      "meme_gif": {"target": 0.04, "range": [0.02, 0.07]},
      "text_card": {"target": 0.03, "range": [0.01, 0.05]},
      "screenshot": {"target": 0.02, "range": [0.0, 0.04]},
      "map_diagram": {"target": 0.01, "range": [0.0, 0.02]},
      "gameplay": {"target": 0.0, "range": [0.0, 0.01]},
      "pip_split": {"target": 0.06, "range": [0.02, 0.10]}
    },
    "named_thing": {
      "shown_share": {"target": 0.85, "range": [0.70, 0.95], "note": "named films, characters, people that get a picture"},
      "lag_s": {"target": 0.4, "range": [-0.3, 1.0], "note": "picture start minus the named word's start; negative = picture first"},
      "length_s": {"target": 3.0, "range": [2.0, 4.5]}
    },
    "movie_clip_length_s": {"target": 3.2, "range": [2.0, 5.0]},
    "still_length_s": {"target": 2.6, "range": [1.8, 4.0]},
    "memes": {
      "per_min": {"target": 0.8, "range": [0.4, 1.3]},
      "length_s": {"target": 1.6, "range": [1.0, 2.5]},
      "on": ["jokes", "sarcasm", "shock"]
    },
    "zoom": {
      "punch_ins_per_min": {"target": 3.5, "range": [2.0, 5.0]},
      "scale": {"target": 1.15, "range": [1.08, 1.25]},
      "on": ["emphasis", "punchlines", "jump cuts"]
    },
    "still_motion": {
      "moving_share": {"target": 0.9, "range": [0.75, 1.0]},
      "zoom_per_s": {"target": 0.03, "range": [0.015, 0.05]}
    },
    "text_popups": {
      "per_min": {"target": 1.2, "range": [0.6, 2.0]},
      "length_s": {"target": 2.0, "range": [1.2, 3.0]},
      "kinds": {"film_title": 0.5, "character_name": 0.3, "other": 0.2}
    },
    "sfx": {
      "on_broll_entry": {"target": 0.7, "range": [0.5, 0.9]},
      "per_min": {"target": 6, "range": [3, 9]},
      "kinds": {"whoosh": 0.6, "hit": 0.2, "other": 0.2}
    },
    "music": {
      "under_speech": {"target": 0.8, "range": [0.6, 0.95]},
      "below_voice_db": {"target": -18, "range": [-24, -14], "note": "an estimate from the gaps between words"},
      "changes_per_10_min": {"target": 2.5, "range": [1, 4]}
    },
    "intro": {
      "length_s": {"target": 25, "range": [15, 40]},
      "hook_first_share": 0.78
    },
    "transitions": {"cut": 0.93, "dissolve": 0.04, "other": 0.03}
  },
  "habits": [
    "every named film gets 2-4 s of it within 0.5 s",
    "a poster the first time a film is named, clips after that",
    "memes land on jokes, never during serious story parts",
    "a whoosh on most B-roll entries"
  ],
  "per_channel": {
    "channel-1": {"face_share": 0.31, "shot_length_s": 2.6, "memes_per_min": 1.1},
    "channel-2": {"face_share": 0.42, "shot_length_s": 3.1, "memes_per_min": 0.5},
    "channel-3": {"face_share": 0.33, "shot_length_s": 2.7, "memes_per_min": 0.9}
  },
  "overrides": [
    {"field": "memes.per_min", "was": 0.8, "now": 0.5, "why": "you said: fewer memes than they use", "date": "2026-12-03"}
  ],
  "confirmed": null
}
```

The numbers above are made-up examples of the format, not measurements. `per_channel` holds the main
numbers for each channel, so you can later say "more like <a channel>" and get a card leaning that way.
`overrides` records every change you asked for, with the reason; the measured value stays visible.
`confirmed` gets the date when you say the card feels right.

### 2.9 `style.md` (the readable card)

```markdown
# Style card: movie review (measured 2026-12-02 from 9 videos, 2 h 31 min)

- Your face is on screen about 35 % of the time (28-45 %). The rest is B-roll.
- The picture changes about every 2.8 s (21 cuts a minute).
- Every named film gets 2-4 s of it, starting within half a second of the name.
- The face never stays alone longer than about 12 s.
- Memes: about one every 75 s, only on jokes, sarcasm or a shock. 1-2 s each.
- Zoom punch-ins: 3-4 a minute, about 115 %, on emphasis and punchlines.
- Stills always move slowly (a gentle zoom).
- A whoosh on most B-roll entries (7 in 10).
- Music under the voice most of the time, about 18 dB quieter than the voice.
- The intro is about 25 s, and most videos open with a hook line before the greeting.

Per channel: channel-1 is the fastest (a shot every 2.6 s) ...
Your changes: fewer memes than measured (0.5 a minute) — 2026-12-03.
```

---

## 3. The steps

### 3.1 Commands

```
python run.py style movie-review --add "<channel link>"   # remember a reference channel (after you confirm it)
python run.py style movie-review --list                    # the videos it would measure; you say OK
python run.py style movie-review                           # download, measure, make contact sheets (skips what is done)
   (Claude: one style-analyst helper per video reads input.txt + sheets -> labels.json)
python run.py style movie-review --card                    # numbers + labels -> style.json + style.md; deletes the videos
python run.py style movie-review --show                    # print the card
python run.py style movie-review --override memes.per_min=0.5 --why "fewer memes than they use"
python run.py style movie-review --confirm                 # you agree the card feels right
```

### 3.2 What happens, in order

1. **Confirm the channels.** Claude finds the channels' links and shows you each name, link and its
   three latest video titles. You say yes, or correct it. Nothing is downloaded before that.
2. **Pick the videos.** The latest 2-3 long videos of each channel (longer than 5 minutes; no Shorts,
   no live streams). You see the list (`--list`) and can swap one out (for example a video that is
   not a review).
3. **Download small, one video at a time.** Video at 480p (720p only if on-screen text turns out too
   small to read), plus the sound. Into `work/<video-id>/`. Downloads run one after another, never in
   parallel.
4. **Words with times.** The sound becomes 16 kHz mono, then Phase 1's `transcribe` writes
   `words.json` (the same speech models). One video at a time on the GPU.
5. **Sound events.** YAMNet (as in Phase 1) scores every moment for music, whooshes, hits, booms and
   other effect-like sounds.
6. **Shots.** A shot detector finds every cut. If the channels use many dissolves or flashes (checked
   by eye on one video first), a second detector that handles gradual changes is used as well.
7. **Frames per shot.** Three frames per shot (just after the start, the middle, just before the end),
   read at 480p straight from the file through ffmpeg (no video is held in memory).
8. **What each shot shows:**
   - **Faces:** YuNet finds faces; SFace turns each face into a fingerprint. Fingerprints are grouped;
     the biggest group that recurs through the whole video is **the host**. A big host face = a
     talking-head shot; a small host face beside another picture = picture-in-picture.
   - **First sort:** a local image-text model (SigLIP or CLIP) scores each middle frame against plain
     descriptions: "a person talking to the camera", "a scene from a movie", "a movie poster", "a
     still photo of an actor", "an internet meme with a caption", "a reaction GIF", "text on a plain
     background", "a screenshot of a website or a phone", "a map", "a diagram or chart", "video game
     footage", "a split screen with two pictures".
   - **On-screen text:** OCR (RapidOCR) reads text and measures how much of the frame it covers.
   - **Motion:** the first and last frames of a shot are matched; a steady change in size means a slow
     zoom (on a still image: still-image motion), a sudden size change between two host shots with the
     same background means a punch-in.
9. **Sound measures.**
   - **Sound effects at cuts:** an effect-like sound (from step 5) or a sharp sound burst within
     0.3 s of a cut, not at the start of a spoken word.
   - **Music under speech:** the share of speech time where the music score is high.
   - **Music level:** loudness in the gaps between words (music only) against loudness during words
     (voice plus music). This is an estimate, and the card says so.
10. **Make Claude's input.** `input.txt` (section 2.6) and the contact sheets: non-host shots only,
    about 30 per sheet, plus one sheet of 12 host shots so the framing and zoom style can be seen.
11. **Claude reads.** One style-analyst helper per video, at most three at a time, reads its
    `input.txt` and sheets and writes `labels.json` (section 2.7): the final kind of each shot, the
    word that triggered each B-roll, where the intro ends, and the habits it noticed.
12. **Make the card** (`--card`). Code joins the measurements and the labels:
    - per video: every number in section 2.8 (for example the lag = B-roll start minus the trigger
      word's start);
    - per channel, then for all channels: the target (weighted middle value) and the range (middle
      80 %);
    - `style.json`, and a draft `style.md`; Claude then writes the "habits" lines in plain words.
13. **Clean up.** The downloaded videos and sound files are deleted. `words.json`, `shots.json`,
    `labels.json` and the sheets stay in `work/` (git-ignored), so the card can be rebuilt without
    downloading again.
14. **Your check.** You read `style.md` (`--show`). If something feels off ("they use fewer memes than
    that", "the zooms feel bigger"), Claude records an override with your reason, or measures one more
    video. When it feels right, `--confirm`.

### 3.3 Re-running

Every step writes its own file and skips work already done. `--redo shots` (or `faces`, `labels`,
`card`) repeats one step. Adding a channel or a newer video later measures only the new video and
rebuilds the card.

---

## 4. What Claude decides and what code does

| Claude decides (judgment) | Code does (mechanics) |
|---|---|
| Which channels are meant, shown to you for a yes | Lists channel videos, filters out Shorts and live streams, downloads small copies |
| The final kind of each non-host shot (movie clip, meme, poster ...) from the contact sheets | Finds every cut; takes three frames per shot; recognises the host's face |
| Which spoken word a B-roll belongs to (the "trigger": a film name, a character, a thing) | First sort with the image-text model; OCR; zoom and motion measures |
| Where each video's intro ends, and whether it opens with a hook | Sound events, effects at cuts, music under speech, music level |
| The habits, in plain words ("memes only on jokes") | Turns labels and measures into numbers: lag, shares, rates, lengths |
| The wording of `style.md` | Targets and ranges per video, per channel and overall; writes `style.json` |
| Proposes overrides from your comments | Applies and records overrides; deletes the downloads; keeps `work/` out of git |

Claude never watches a video. It reads compact text and contact sheets only.

---

## 5. Libraries (to research first)

Versions are confirmed when the phase is built, and recorded in `docs/research.md` with the date. For
each candidate, check: the licence; the download and memory size; that it fits **14 GB RAM and a 4 GB
NVIDIA RTX 3050 laptop GPU**; that it has a **CPU fallback**; and that it installs on **Windows, macOS
and Linux** with Python 3.10-3.14.

| Library or model | Used for | What to check |
|---|---|---|
| `scenedetect` (PySceneDetect) | cut detection | see `research.md` |
| TransNetV2 | cuts that fade or dissolve (only if the channels use many) | The original project is reported as MIT, with weights of about 30 MB (to confirm in its own repository). The original runs on TensorFlow; a PyTorch port exists. Prefer a way to run it without installing a big framework (an ONNX export), check its speed on CPU, and whether it helps at all on these channels |
| YuNet + SFace (OpenCV) | faces and the host's fingerprint | already used in ClipKaro; copy its loading code and licence notes |
| SigLIP / CLIP runtime | the first sort of each shot | see `research.md`; the same model is reused in Phase 3, so pick one that fits both |
| `rapidocr` (RapidOCR) | on-screen text | see `research.md`; also check whether it reads Devanagari (Hindi titles) or only Latin letters |
| YAMNet through sherpa-onnx | music, whooshes, hits | already used in Phase 1 (`sound.py`); check which of its sound classes match effects well |
| yt-dlp | listing and downloading the reference videos | already used; keep it updated (YouTube changes often) |
| Pillow | contact sheets | already used |

Run **one heavy model at a time** (transcription, then faces, then the image-text model, then OCR),
and free the GPU between them.

---

## 6. Risks

| Risk | What could go wrong | What we do |
|---|---|---|
| Wrong channels | a channel name said aloud can be unclear | confirm every channel with you before any download |
| A small sample | 9 videos can mislead (one unusual video pulls the numbers) | ranges, not single numbers; per-video numbers kept; `--videos 5` to measure more |
| Memes look like movie stills | Indian memes are often film stills with a caption | the automatic sort is only a first guess; Claude decides from the sheets; OCR captions help |
| No host on camera | a channel that is all voice-over has no "face" share | the card says so; that channel's face numbers are left out of the blend |
| Missed soft cuts | dissolves and flashes are not hard cuts | check one video by eye first; add the second detector only if needed |
| Music level is a guess | voice and music are mixed in one track | measured only in the gaps between words; marked "estimate"; you listen and correct |
| Downloads break | YouTube changes; age limits; region blocks | keep yt-dlp updated; skip a video that fails and pick the next one |
| The laptop overloads | heavy models and downloads at once | one heavy job at a time; long steps in the background with progress lines |
| Copying their style too closely | your videos should feel like yours | the card is a guide: later phases suggest, never force; your overrides always win |
| Copyright | their footage must never reach your videos | analysis only; videos deleted after measuring; sheets local and git-ignored |
| Claude usage | many contact sheets | host shots skipped; small thumbnails; one compact line per shot (section 7) |

---

## 7. Claude usage

A rough estimate, to be measured on the first run:

| Per hour of reference video | Amount |
|---|---|
| Shots (about one every 2.8 s) | ~1,300, of which ~850 are not the host |
| Contact sheets (30 thumbnails each, ~1,600 tokens per image) | ~29 sheets: ~45,000 tokens |
| `input.txt` (one short line per non-host shot) | ~25,000 tokens |
| Claude's `labels.json` (only shots whose automatic sort is wrong or unsure get a line) | ~10,000-20,000 tokens |
| Helper overhead (instructions per helper) | ~5,000 tokens |
| **Total** | **about 80,000-100,000 tokens per hour of reference video** |

Nine videos of about 17 minutes are about 2.5 hours, so **one style card costs roughly 200,000-250,000
tokens, once per niche.** Adding a video later costs only that video.

How it is kept low:

- Claude never watches video; it reads one compact line per shot and contact sheets.
- Host shots that the face check is sure about are counted, not shown.
- Shots whose automatic sort is clearly right are confirmed in one line ("all other shots: right").
- One helper per video, reading in parallel (at most three at a time), so no single reading is long.
- Labels are saved, so rebuilding the card costs no Claude usage at all.

---

## 8. Time estimate

**Building it: about 3-5 days.**

| Part | Days |
|---|---|
| Channel and video listing, small downloads, clean-up | 0.5 |
| Shots, frames per shot, the host's face | 1 |
| Image-text first sort, OCR, motion and punch-in measures | 1 |
| Sound measures (effects at cuts, music under speech, music level) | 0.5 |
| `input.txt`, contact sheets, the style-analyst helper and its instructions | 0.5 |
| `style.json`, `style.md`, overrides, tests, docs | 1 |

**Running it on your laptop:** about 15 minutes per 20-minute reference video with the GPU (download
1-2 min, words 3-5 min, shots 1-2 min, frames and models 3-5 min). Nine videos: about 2-3 hours, in the
background, one at a time. Without the GPU, roughly three times longer.

---

## 9. Tests

All tests run without internet and without the speech model (downloads and models are replaced by
small saved examples).

- **Cuts:** ffmpeg draws a video of coloured shots with known cut times and one dissolve; the detector
  finds every hard cut within 1 frame.
- **The host:** made-up face fingerprints (three groups, one recurring through the whole video); the
  biggest recurring group is chosen as the host.
- **Zoom:** ffmpeg makes a still image zoom slowly (3 % a second) and one sudden 115 % punch-in; both
  are measured within 0.5 % a second and 2 %.
- **Effects at cuts:** short clicks placed at some shot changes; the share found matches.
- **Music:** a made-up "voice" (tone bursts) over quiet noise "music" 18 dB below it; measured within
  3 dB.
- **Lag and lengths:** hand-made words and shots give the expected lag, shares and rates.
- **The card:** targets are the weighted middle values; ranges cover the middle 80 %; per-channel
  numbers are right; `style.json` matches its schema; `style.md` holds the main lines.
- **Overrides:** an override changes the target, keeps the measured value, and is listed with its
  reason.
- **Clean-up:** after `--card`, no video or sound file is left; `words.json`, `shots.json`, labels and
  sheets remain; `work/` is git-ignored.
- **Contact sheets:** the right number of tiles, each labelled; each image within the size limit.
- **End-to-end (`test --full`):** two tiny made-up "channel videos" go through shots, sound measures,
  scripted labels and `--card`, and give the expected card.

---

## 10. Done when

- The reference channels are confirmed with you, and their latest 2-3 videos each are measured.
- `styles/movie-review/style.json` and `style.md` exist, with targets, ranges and per-channel numbers.
- A spot check passed: two minutes of one video compared by eye with its measured shots (cuts within
  1 frame; kinds right for at least 9 shots in 10).
- **You have read the card and confirmed it** (`--confirm`), or your overrides are recorded with
  reasons.
- No reference video or sound file is left on disk; nothing from `work/` is in git.
- Every test passes; `usage.md`, `roadmap.md` and `CHANGELOG.md` are updated; the work is committed
  locally.

---

## 11. Another kind of video: gaming (EK-037)

A gaming video is edited another way than a film review, so its card is another one: a table with one line for each thing EditKaro decides
in a gaming video. Each line says what EditKaro does now, what the videos you like do, and what would change. **Nothing changes before your
yes, and only the lines you say yes to.** The movie-review card and every edit made with it stay exactly as they are.

**What you do:** send links of 2 or more gaming videos whose editing you like ("learn how these are edited: ..."). One link is one video; a
channel works too, and so does a video file on this computer.

```
python run.py style gaming --add "<link or file>"        once for each video
python run.py style gaming                               fetch them small, look at every picture (heavy: one video at a time)
python run.py style gaming --card                        the table (the fetched videos are deleted, your own files never)
python run.py style gaming --confirm                     the table again; it asks which lines
python run.py style gaming --confirm 1,3,4               your yes to these lines ("all": every line with a new number)
python run.py style gaming --override face_times=1.7 --why "softer"     another number for a line; then --confirm 4
python run.py style gaming --override face_times --off   this line as before (--off alone: all of them)
python run.py style gaming --compare <project> --from 3:00 --to 5:00     a stretch of a video you have, twice, side by side
```

**What is measured** (`gamestyle.py`, by code; no model "watches" the video):

| Line | What it is |
|---|---|
| `face_per_min`, `face_apart_s` | how often the player's face gets large, and how far apart |
| `face_s`, `face_times`, `jump_more` | how long it stays, how large it gets, how much further a jump goes |
| `glide_s`, `out_s`, `creep_s` | how fast the picture gets there and back |
| `move_laugh`, `move_shock`, `move_fail` | which movement comes on a laugh, a scream, a fail |
| `zoom_per_min`, `zoom_scale` | how often and how much closer the game comes |
| `fun_meme`, `meme_s`, `fun_joke` | memes and joke captions (counted only after a helper has looked at them) |
| `fun_freeze`, `freeze_s`, `fun_black`, `black_s` | stopped pictures and black cuts |

How it knows an edit from the game or the man:
- The webcam is found first, and the player is the face most often in it. Another person's face, or a character of the game, never counts.
- His face is larger, but the room behind him stands still: he leaned forward. That is no edit.
- The picture stopped, went black or came closer **with his webcam in it**: a game can't do that, so an editor did.
- The speed is laid against EditKaro's own movements, so a measured number can be used as it is.

**Honest numbers:**
- A line gets a number only from **2 videos or more**, and 20 minutes of them (how often) or 20 examples (how large, how long); how often the game
  comes closer needs at least 5 of them. Else it says
  **"too few to tell"** and stays as it is. No clear habit is said too.
- EditKaro keeps its limits: his face at most about 45 % of the picture's height, half a time to 6 times a minute, 0.8 to 5 seconds, the
  game at most 1.6 times closer. The table says when a number was held at a limit.
- **Not measured:** the editor's sounds (nobody can tell them from the game's own by code), and slow zooms or zooms of the game alone (they look
  like the game's own camera). The table says so.
- A video whose face is too small to be found in 480 lines is fetched once more in 720.

**Who wins:** what you say for this video, your own rules, your preferences, your own settings, then this card, then EditKaro's default. So
`"gaming_face_size"` in your settings is stronger than the line `face_times`; the table says it.

**From when:** only videos you begin after your yes follow it, so an older edit never changes its look by itself. For one video: "without the card"
(project.json `"style_by_kind": false`), or "use my gaming card here too" (`true`). For all: settings `"style_by_kind": false`. Measuring again
never changes an edit either: the number you said yes to stays until you say yes to another.

**Where you see it:** the storyboard has one line, "Your card: made with your gaming card: ...". The critic is told too, so it doesn't count
"seldom" or "short" as a mistake.

**Names stay here:** `style.json` and `style.md` say "video-1", "video-2"; the links and titles are only in `sources.json`, on this computer.

**Another kind** (a podcast, a tutorial) goes into `KINDS` in `stylekinds.py`: a module that measures it, its lines, and the places in its edit that
ask for them. Podcasts are planned in EK-037 and not built: there is no podcast of the owner's to use it on.
