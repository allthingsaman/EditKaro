# Phase 4: polish

> **Status: built (0.4.0, 24 Nov 2026), tried on a public 5:37 Hinglish conversation.** What differs from the plan
> below, and why:
> - **Punch-ins are cut in, not animated:** a fixed zoom per piece, cut on the word and held to the sentence's end
>   (1-5 s). The style card measured exactly this ("zoom cuts"), and it is the one form that travels into Resolve
>   (research: Resolve reads a fixed scale and centre from FCP 7 XML with "Use Sizing Information"; keyframed moves
>   don't come through reliably, and scripts can't set keyframes). No slow drifts.
> - **The card sets the amounts:** its channels show no whooshes on B-roll entries, music under 2 % of the speech and
>   no moving stills, so those stay off unless the plan or settings ask (they are built and tested).
> - **Tracks:** V3 text pop-ups, **V4 the logo** (they overlap in time, so they can't share V3), A2 music, A3 sounds.
>   The outro is added after the last frame (in the preview and the Resolve files; clean.mp4 stays the clean cut).
> - **Into Resolve:** the **one-click build** (Workspace > Scripts > EditKaro, from `resolve/edit.json`) sets zoom and
>   position in the Inspector; `timeline.xml` carries them as Basic Motion; `timeline.otio` carries every track.
>   Transitions travel by hand: a **green marker** ("do this by hand") at each dip to black.
> - **The ducking is measured while building** (the music with and without ducking, where the voice is loud) and
>   `qa` checks it is at least 6 dB: a clean cut has no pauses long enough to measure it in the gaps.
> - **Not built yet:** split screens (side pictures are), the "pop" animation on text, voice cleanup (optional: see
>   research.md, section 12), green-marker suggestions from the style check (`--suggest`).
>
> Below: the plan as written on 2026-11-17.

- **Command:** `python run.py polish <project>`
- **Build time:** about 1 week
- **Helper agent:** none new. Claude writes the polish plan itself for videos up to about 30 minutes;
  longer videos reuse the B-roll planner helper (`.claude/agents/editkaro-broll-planner.md`) with a
  polish section in its instructions.
- Editing words (punch-in, ducking, sidechain, Ken Burns, transform, keyframe ...) are explained in
  `glossary.md`.

---

## 1. The goal in plain words

After Phase 3 your video has the right pictures. Phase 4 adds the **finishing touches** that make it
feel like a finished channel video, matched to your style card:

- **Zoom punch-ins** on your face: on important words and punchlines, and to hide jump cuts.
- **Sound effects:** a whoosh when B-roll flies in, a boom on a shocking line, a record scratch on a
  joke, chosen by mood from your own sounds folder.
- **Background music** from your own music folder, quietly under your voice, dipping automatically
  when you speak (ducking).
- **Text pop-ups:** film names ("The Batman (2022)"), character names, numbers, short quotes.
- **Still-image motion (Ken Burns):** posters and paintings slowly zoom, so they don't feel frozen.
- **Picture-in-picture and split screens:** a clip in a box beside your face; two pictures side by side.
- **Simple transitions:** a short dissolve or a dip to black where the style calls for it.
- **Your brand:** your logo in a corner and your outro at the end.
- **Voice cleanup (optional):** less fan and traffic noise in your voice.
- **A style check:** the finished edit measured against the style card, for example "face on screen
  62 %, target 35 %: about 14 more B-roll moments suggested".

In Resolve, everything stays editable. Where Resolve can't read a setting from EditKaro's file (for
example a zoom), EditKaro either bakes it into the media file or tells you plainly what didn't travel.

This phase reuses ideas that already work in ClipKaro (your shorts tool): its zoom levels, its sounds
by mood, its music bed with ducking, and its brand kit. The code is copied and adapted, never imported
across the two projects.

---

## 2. Inputs and outputs

### 2.1 Inputs

| Input | Where it comes from |
|---|---|
| The timeline with V1 and V2 | Phases 1 and 3: `timeline.json` |
| The B-roll plan | Phase 3: `plan.json` (B-roll entries, jokes, GIF slots, film names) |
| The words | `transcript/words.json` |
| The style card | Phase 2: `styles/movie-review/style.json` |
| Your sound effects | `sounds/<mood>/` in the EditKaro folder (moods in section 3.4) |
| Your music | `music/<mood>/` in the EditKaro folder (moods in section 3.5) |
| Your brand kit | `brand/logo.png`, `brand/outro.mp4` (both optional) |
| Fonts | `assets/fonts/` (Montserrat ExtraBold for Latin letters, Poppins ExtraBold for Hindi letters, as in ClipKaro; both under the SIL Open Font Licence) |
| Your rules | `rules.md` (from Phase 5) |
| Settings | `settings.json`: `jump_zoom`, `max_zoom`, `sfx`, `music`, `logo`, `outro`, `text_popups`, `voice_cleanup` |

Your folders can point at ClipKaro's folders (in `settings.json`), so you keep one set of sounds and
music for both tools.

### 2.2 Outputs

```
output/<project>/
  polish/
    polish-input.txt     what Claude reads (code)
    overlays/T01-1a2b3c4d.png ... text pop-ups and the logo, as transparent images
    motion/P14-kb.mov    still images with their slow zoom, as short video clips
    sfx/S08.wav ...      each sound effect, trimmed, with its loudness built in
    music/bed.wav        the music for the whole video, already ducked under your voice
    voice/               (optional) the cleaned voice, and before/after samples to compare
  polish.json            the polish plan (Claude)
  timeline.json          now with V1 zooms, V3, A2, A3 (and V2 motion, transitions)
  style-check.txt        the edit measured against the style card
  preview.mp4            the polished preview
  resolve/timeline.otio, resolve/timeline.xml   with the new tracks; transforms where they survive
```

### 2.3 Timeline tracks and markers this phase fills

| Track or marker | What Phase 4 puts there |
|---|---|
| **V1** (camera) | zoom transforms on your clips (punch-ins, slow drifts); the outro clip at the end |
| **V2** (B-roll) | still images replaced by their slow-zoom clips; size and position for picture-in-picture and split screens; transitions |
| **V3** (text and overlays) | text pop-ups and the logo, as transparent PNG images |
| **A2** (music) | the music bed (one pre-ducked file by default; see section 3.5) |
| **A3** (sound effects) | every sound effect, trimmed, at its moment |
| **V5** (effects, 1.1.3) | an animation over the picture (hearts out of your hands): see 3.15 |
| **V6** (graphics, 2.0.0) | moving graphics: a subscribe button that gets clicked, a name tag, a rank badge ...: see 3.18 |
| Purple markers | only when you ask the style check for suggestions: "B-roll suggested here (style check)" |
| A new colour, if needed | proposal: **green = "do this by hand"**, used only where a setting can't travel to Resolve and a note is the fallback. Added to the colour list in the docs only if the Resolve test (section 3.13) shows it is needed |

Red, yellow, blue and purple markers from Phases 1 and 3 are kept as they are.

### 2.4 `polish/polish-input.txt` (what Claude reads)

```
STYLE movie-review: punch-ins 3.5/min (115 %) on emphasis and punchlines; sfx 6/min, whoosh on 70 % of
  B-roll entries; music under 80 % of speech, ~18 dB below the voice; text pop-ups 1.2/min (film titles,
  character names); intro ~25 s, hook first.
RULES: R4 no sound effects during the verdict. R5 music off when you talk about a death in the film.
MOODS available: sounds: shock(4) funny(6) attention(3) reveal(2) | music: suspense(3) chill(5) emotional(2)
INSTRUCTIONS (you said these to your editor while recording; the words are cut out; do each one where it was said ...):
  G9 zoom at 5:12.4 (after L100 and before L101): zoom in on the phone screen  [said: "yahan zoom karna"]
LINES (clean time)                                           B-ROLL / SLOTS (from plan.json)
L101  5:12.4-5:16.0  "Take the new Batman movie, usme bhi yahi hua tha."   P12 5:12.7 The Batman (2022)
L102  5:16.0-5:21.3  "Hero ka introduction hi itna late aata hai ki..."
L103  5:21.3-5:24.9  "VFX dekh ke toh main hi confuse ho gaya."            G3 5:21.8 GIF facepalm
```

### 2.5 `polish.json` (Claude's polish plan)

```json
{
  "version": 1,
  "project": "ramayana-review",
  "made": "2026-12-15",
  "sections": [
    {"from": "L001", "to": "L012", "name": "hook and intro", "music": "suspense"},
    {"from": "L013", "to": "L140", "name": "the story", "music": "chill"},
    {"from": "L141", "to": "L199", "name": "what works and what doesn't", "music": "suspense"},
    {"from": "L200", "to": "L230", "name": "verdict", "music": null}
  ],
  "zooms": [
    {"anchor": {"line": "L102", "words": [5131, 5133], "say": "itna late"}, "kind": "punch", "why": "emphasis"},
    {"anchor": {"line": "L118", "words": [5402, 5402], "say": "lekin"}, "kind": "punch", "why": "turn in the argument"}
  ],
  "sfx": [
    {"id": "S08", "anchor": {"line": "L103", "words": [5140, 5141], "say": "VFX dekh"}, "mood": "funny", "why": "joke"},
    {"id": "S09", "anchor": {"line": "L119", "words": [5420, 5421], "say": "Ravan ka look"}, "mood": "shock", "why": "reveal"}
  ],
  "text": [
    {"id": "T01", "anchor": {"line": "L101", "words": [5123, 5126], "say": "the new Batman movie"},
     "text": "The Batman (2022)", "kind": "film_title", "why": "first mention"},
    {"id": "T02", "anchor": {"line": "L150", "words": [6280, 6281], "say": "rating doon toh"},
     "text": "3.5 / 5", "kind": "number", "why": "the rating"}
  ],
  "pip": [
    {"plan": "P31", "layout": "side", "corner": "auto", "asked": true},
    {"plan": "P40", "layout": "split", "with": "P41", "why": "old and new version of the same scene"}
  ],
  "transitions": [
    {"at": {"line": "L013", "edge": "start"}, "kind": "dip_to_black", "why": "the intro ends"}
  ],
  "brand": {"logo": true, "outro": true},
  "voice_cleanup": false,
  "notes": "no sound effects in the verdict (rule R4)"
}
```

| Field | Meaning |
|---|---|
| `sections` | the video's big parts, from line to line, with a music mood each (`null` = no music) |
| `zooms` | moments that deserve a punch-in (emphasis, punchline, a turn); code adds the routine ones (jump cuts, slow drifts) |
| `sfx` | mood sounds on jokes, reveals and shocks; code adds the routine whooshes on B-roll entries |
| `text` | each pop-up: its exact text and spelling, its kind (`film_title`, `character_name`, `number`, `quote`, `other`) |
| `pip` | which B-roll items show as a box beside your face (`side`) or side by side (`split`); EK-019: only where you asked for it (`"asked": true`), else they stay full screen |
| `transitions` | the few places that get more than a plain cut |
| `brand`, `voice_cleanup` | switch the logo, outro and voice cleanup on or off for this video |
| `effects` (1.1.3) | a small animation over the picture, on its own track (V5): see 3.15 |
| `voice` (1.1.3) | your voice turned down (or up) from a word to the end, or to an `"until"` word: see 3.16 |
| `sfx` `"start"` (1.1.3) | `"start": "E01"`: the sound starts with that effect (not with its loudest point on the word) |
| `graphics` (2.0.0) | moving graphics, on their own track (V6): see 3.18 |
| `anchor` | as in Phase 3: words, not seconds, so everything stays in place when the cut changes |

### 2.6 What Phase 4 adds to `timeline.json`

```json
{
  "tracks": {
    "V1": [{"media": "m1", "src_in": 1231.12, "src_out": 1235.40, "rec_in": 312.24,
            "transform": {"scale": 1.16, "center": [0.51, 0.42], "ease": "snap", "keys": [[0.0, 1.0], [0.24, 1.16]]}}],
    "V3": [{"media": "t1", "src_in": 0.0, "src_out": 2.4, "rec_in": 312.60, "kind": "text", "id": "T01",
            "text": "The Batman (2022)", "position": "bottom-left"},
           {"media": "logo", "src_in": 0.0, "src_out": 1810.0, "rec_in": 0.0, "kind": "logo"}],
    "A2": [{"media": "bed", "src_in": 0.0, "src_out": 1810.0, "rec_in": 0.0, "kind": "music_bed", "ducked": true}],
    "A3": [{"media": "s8", "src_in": 0.0, "src_out": 0.9, "rec_in": 321.70, "id": "S08", "mood": "funny",
            "gain_db": -12, "peak_at": 0.12}]
  },
  "transitions": [{"track": "V1", "at": 24.60, "kind": "dip_to_black", "dur": 0.40}]
}
```

`keys` are keyframes: `[seconds into the clip, scale]`. `peak_at` is where the sound's loudest point is
inside its file, so it lands exactly on the word.

### 2.7 `style-check.txt`

```
STYLE CHECK  ramayana-review  against the movie-review card (confirmed 2026-12-03)
  check  face on screen        62 %          target 35 % (28-45)  -> about 14 more B-roll moments;
                                                                     longest face stretches: 3:10-3:41 (31 s),
                                                                     8:02-8:29 (27 s), 12:40-13:02 (22 s)
  ok     picture changes       every 3.1 s   target 2.8 s (2.2-3.6)
  ok     B-roll lag            0.35 s        target 0.4 s (-0.3 to 1.0)
  check  named films shown     9 of 14       target 85 % -> 3 are purple markers (todo.md), 2 not planned (L171, L188)
  ok     memes and GIF slots   0.7 a minute  target 0.8 (0.4-1.3)
  ok     punch-ins             3.1 a minute  target 3.5 (2-5)
  ok     sound effects         5.2 a minute  target 6 (3-9)
  ok     music under voice     19 dB lower   target 18 dB (14-24)
  check  text pop-ups          0.2 a minute  target 1.2 (0.6-2.0) -> 12 film names said without a pop-up
  ok     intro                 22 s          target 25 s (15-40)
  ok     loudness              -14.1 LUFS, true peak -1.2 dB
```

The style check only reports and suggests. It never changes the edit by itself (warn, never block).

---

## 3. The steps

### 3.1 Commands

```
python run.py polish <project>             # polish-input.txt for Claude
   (Claude writes polish.json)
python run.py polish <project> --check     # check polish.json: anchors, moods available, fields
python run.py polish <project> --build     # lay zooms, V3, A2, A3; make overlays, motion clips, sounds, music bed
python run.py polish <project> --style     # the style check only -> style-check.txt
python run.py polish <project> --voice     # optional: before/after voice samples to compare; then --voice on
python run.py render <project>             # the polished preview
python run.py export <project>             # Resolve files with every track
python run.py qa <project>
```

### 3.2 What happens, in order

1. **Planner input** (code): `polish-input.txt` with the lines, the B-roll entries and slots, the card
   in a few lines, your rules, and which moods have files.
2. **The polish plan** (Claude): sections and music moods, emphasis beats, mood sound effects, text
   pop-ups, picture-in-picture and split choices, the few special transitions. Routine things are left
   to code.
3. **Check** (`--check`, code): anchors exist; every mood named has files; text fits on screen.
4. **Build** (`--build`, code), in this order:
   1. zooms on V1 (section 3.3);
   2. sound effects on A3 (section 3.4);
   3. the music bed on A2 (section 3.5);
   4. text pop-ups and the logo on V3 (sections 3.6 and 3.10);
   5. still-image motion on V2 (section 3.7);
   6. picture-in-picture and split screens on V2 (section 3.8);
   7. transitions (section 3.9);
   8. the outro (section 3.10);
   9. optional voice cleanup (section 3.11).
5. **Style check** (code): `style-check.txt` (section 3.12).
6. **Render, export, qa:** the polished preview; the Resolve files with every track and the transforms
   that survive (section 3.13); the loudness check (section 3.14).

Like Phase 3, every item is tied to words, so after a change to the cut, `polish --build` lays
everything again with no Claude usage.

### 3.3 Zoom punch-ins (ClipKaro's camera ideas)

- **Levels**, taken from ClipKaro: "wide" levels 100 %, 104 %, 102 % and "punch" levels 116 %, 122 %,
  113 %, 120 %, used in rotation so two punch-ins in a row never look the same. The style card's
  `zoom.scale` shifts the punch levels (for example a card at 110 % gives gentler punches).
- **Where:**
  - on the beats Claude marked (emphasis, punchlines, a turn in the argument);
  - on jump cuts, alternating wide and punch so the jump is hidden (Phase 1's `jump_zoom` setting);
  - a gentle drift (about 3 %) through long face stretches, so the picture stays alive.
- **How it moves:** "snap" (fast, then settles: about 0.25 s) for punches, "smooth" for drifts.
- **Framing:** centred on your face (YuNet finds it), never cutting off your head or chin.
- **Never** while full-screen B-roll covers your face (it would be invisible), and at most the card's
  upper range per minute.
- **Sharpness:** zooming into 1080p footage enlarges it, which softens it. `max_zoom` limits this
  (default 120 % for 1080p sources, 150 % for 4K sources).

**Your face in the middle (settings `"center_face"`, on by default).** You record without seeing where you sit in the
picture, so code measures your face in every piece (the reader's pictures, else a frame of the piece) and moves the
picture until your face is in the middle: a small steady zoom (at most 125 %) and a shift, the same for a whole
stretch, changed only at a cut or under a clip. A face already in the middle (1.5 % either way) is left alone; a face far
to the side (more than 17 %) is taken as on purpose. Punch-ins and the jump zoom go in from there. In Resolve they are the
clip's own Zoom and Position, so you can change them. `"center_face": false` = as you recorded it.

### 3.4 Sound effects by mood (ClipKaro's sounds)

- **Your folder:** `sounds/<mood>/`, one folder per mood, as in ClipKaro. The moods and what each is
  for:

| Mood | For | Loudness (dB, from ClipKaro) |
|---|---|---|
| `attention` | a new point, "listen to this" (a riser, a ding) | -14 |
| `shock` | a shocking line or reveal (a deep boom, a bass drop) | -11 |
| `fear` | something scary or tense (a suspense sting) | -15 |
| `funny` | a punchline or an awkward moment (a boing, a record scratch) | -12 |
| `sad` | a sad or emotional moment (a soft piano sting) | -16 |
| `hype` | a big win (an air horn, a crowd cheer) | -13 |
| `reveal` | an answer or a result (a ta-da, a sparkle) | -14 |
| `fail` | a mistake (a wrong buzzer, a sad trombone) | -12 |
| `money` | box office, budgets (a cash register) | -12 |

- **Built-in roles** (copied from ClipKaro with their licence notes): whoosh, hit, click.
- **Routine whooshes** (code): on the card's share of B-roll entries (for example 7 in 10), more often
  on fast cuts, never on inserts that play the film's own sound.
- **Mood sounds** (Claude): only where `polish.json` puts them.
- **Placement (1.3.0, ClipKaro's timing):** a mood sound **starts on its cue word, at most 0.1 s early**, so a slow
  sound (a trombone, a cheer) no longer starts a second or more before a joke and gives it away (the owner: "Clipkaro
  already doing that perfectly"); a whoosh (and a sound with `"align": "peak"`, a riser) still puts its loudest
  point **0.15 s before** the word (0.6.0), so it never hides it. For a joke, anchor the sound on the word after the
  punchline (playbook rule 33). Settings `"sound_onset": "peak"`: every sound as before 1.3.0. At most 2.5 s long (it
  fades out); never two sounds within 0.5 s; never during your rules' quiet parts (for example the verdict).
- **Level by loudness, not by peak (0.6.0):** each sound's loudest moment is measured as the ear hears it
  (momentary loudness), then set below your voice (-14 LUFS): whooshes 11 dB under it, sad and fear sounds
  8 dB, the rest 6 dB; never above -3 dBFS at its peak. The old peak-based levels were too quiet for soft
  sounds and too loud for punchy ones.
- **Ducked under your words (0.6.0):** where a sound overlaps your speech, it is turned down 6 dB for
  those words (with 30 ms ramps), built into its file.
- **Variety:** the same file is not used twice in a row, and each mood rotates through its files. 2.0.0: a file
  heard again plays slightly higher or lower and a little quieter (section 3.19).
- **How many (2.0.0):** about 3 a minute at most across the video; routine whooshes are left out first (section 3.19).
- **For Resolve:** each sound is saved trimmed, with its loudness built into the file
  (`polish/sfx/S08.wav`), so the level is right whatever Resolve keeps.

### 3.5 Music bed and ducking (ClipKaro's music)

- **Your folder:** `music/<mood>/`, as in ClipKaro: `chill`, `upbeat`, `hype`, `suspense`, `emotional`,
  `funny`, `inspiring` (a new folder is a new mood). EditKaro ships no music: use tracks you have the
  right to use (see `assets-and-copyright.md`, section 3.7).
- **Sections:** Claude gives each big part of the video a mood (or none, for example the verdict).
  A track plays from its start; between sections the music crossfades over about 2 s; a section
  longer than its track continues with another track of the same mood (never a hard loop).
- **Variety:** no track twice in one video; a track used in your last video is avoided when possible.
- **Level:** the bed sits at about -21 LUFS before ducking (ClipKaro's level), adjusted so the music is
  as far below your voice as the card says (`music.below_voice_db`, for example 18 dB).
- **Ducking:** your voice is the sidechain "key": while you speak, the music is pressed down further
  (ClipKaro's settings: threshold 0.03, ratio 4, attack 40 ms, release 400 ms), and comes back up in
  the gaps. Fade in 0.8 s, fade out 1.2 s.
- **Silence:** the music dips out under inserts that play the film's own sound, and under the outro.
- **For Resolve (default):** A2 holds one file, `polish/music/bed.wav`: the whole music bed, already
  ducked. It imports everywhere. The catch: if you move cuts in Resolve, the ducking no longer matches;
  run `polish --build` again after re-cutting in EditKaro, or adjust the music by hand in Resolve. The
  separate tracks stay in `polish/music/` if you prefer to lay them yourself.
- **In its place (fixed in 2.0.0):** music that starts after 0:00 (a second section, the outro) used to lose the
  silence before it: it played from 0:00 and the bed was shorter than the video. Now the bed is always as long as
  the video, each section's music where its section is.
- **Drop then hit (2.0.0):** the music stops for a moment just before a reveal's sound (section 3.19), written into
  `bed.wav`.

### 3.6 Text pop-ups

- **Kinds:** a film's title and year on its first mention; character names; numbers (box office, your
  rating); short quotes. How many and how long: the card (`text_popups`).
- **A film's title comes and goes with its footage (1.1.0, the owner's review):** it shows exactly while that film's
  B-roll is on screen (its clips from 1.5 s before the word to 6 s after; clips at most 0.25 s apart count as one),
  and is left out when the film never shows there or shows for less than 1 s (the build says so). A text pop-up
  never stays over his face after the clip it names has gone. Settings `titles_follow_footage`: `false` = the card's
  length from the word, as before.
- **The words:** Claude writes the exact text and spelling (film titles as officially written; Hindi
  names in Roman or Devanagari letters, as you prefer: a line in your preferences, `CLAUDE.local.md`). 2.0.0: in the
  language you chose once for the words on screen (English, Hinglish in Roman letters, Hindi in Devanagari; section
  3.19).
- **The look:** ClipKaro's fonts and look, or **your brand font** (0.6.0: a `.ttf` / `.otf` in the brand
  folder's `fonts/`, a Bold one first, or settings `brand_font`; Hindi text keeps Poppins when your font has
  no Hindi letters, checked letter by letter); inside the safe area (a margin from the frame's edges, so
  nothing is cut off on any screen); placed away from your face (YuNet's
  face box) and away from text already in the B-roll (found with OCR).
- **The colours (2.0.0):** your brand's (`colours.json` in its folder: the box, the words, the accent bar), else
  EditKaro's own (white words, a dark box 80 % solid, a yellow bar). `python run.py colours` (docs/usage.md).
- **For Resolve:** each pop-up is a transparent PNG image on V3, so it travels in any timeline format.
  The little "pop" animation (growing from 80 % to 100 % in 0.15 s) is in the MP4 only; in Resolve the
  text appears without it unless the scale keyframes survive (section 3.13).

### 3.7 Still-image motion (Ken Burns)

- Every still on V2 (posters, backdrops, paintings, stock photos) gets a slow zoom, at the card's speed
  (`still_motion.zoom_per_s`, for example 3 % per second).
- **Direction:** towards the subject (a face in the image, found with YuNet, else the centre);
  alternating zoom-in and zoom-out, with a slight pan, so a row of stills doesn't feel repetitive.
- **Smoothness:** the image is enlarged first and then moved, so the motion doesn't shake.
- **For Resolve:** the moving still is saved as a short video clip (`polish/motion/P14-kb.mov`, in the
  edit-copy format on Linux), which travels everywhere. The original still stays in the asset library
  if you prefer Resolve's own zoom.

### 3.8 Picture-in-picture and split screens

- **Side (picture-in-picture):** the B-roll in a box about 40 % of the frame's width, in the corner
  away from your face, with a thin border and a soft shadow. Your face stays visible.
- **Split:** two pictures side by side (for example the old and the new version of a scene), with your
  voice over them.
- **MP4:** drawn with ffmpeg.
- **For Resolve:** size and position as clip transforms if they survive the import (section 3.13).
  If not, a baked version: the box drawn into a short clip with a see-through background
  (ProRes 4444 in .mov, which keeps transparency). Which one is used depends on the test.

### 3.9 Simple transitions

- **Default: a plain cut.** Only what the card shows gets more:
  - a short cross dissolve (6-8 frames) into and out of B-roll, if the card shows dissolves;
  - a dip to black (about 0.4 s) between big sections, for example when the intro ends;
  - a white flash on a big reveal, rarely.
- Transitions need spare footage on both sides: Phase 3's 2 s handles provide it. A transition without
  enough spare footage becomes a plain cut, and the report says so.

### 3.10 Brand kit: logo and outro (ClipKaro's brand kit)

- **Logo:** `brand/logo.png`, in a corner (`logo_corner`, default bottom-right), at 70 % visibility (as
  in ClipKaro), the whole video except the outro. The 70 % is built into the PNG's transparency, so
  Resolve shows it right with no opacity setting. A plain background around the logo is made
  see-through, as ClipKaro's brand kit does.
- **Outro:** `brand/outro.mp4`, a 16:9 version, added after your last line on V1/A1. ClipKaro limits
  outros to 10 s because clips are short; long YouTube videos usually end on an end screen (YouTube
  allows end-screen elements in the last 5-20 s), so EditKaro's limit is 20 s, with a warning above it.
- **No intro clip by default:** the card says these channels open with a hook. `brand/intro.mp4` can
  be switched on in settings if you want one.
- The "(C) channel name" credit from ClipKaro is not needed: EditKaro edits your own footage.

### 3.11 Voice cleanup (optional, off by default)

- **Why:** less fan, traffic and room noise in your voice.
- **Candidates:** DeepFilterNet (an open-source noise remover for 48 kHz speech), and ffmpeg's own
  noise filter `afftdn` (nothing new to install). Both are researched first (section 5).
- **Listen first:** `polish --voice` makes three short before/after samples (a quiet part, a noisy part,
  a loud part). You listen and choose: off, light or strong. Too strong sounds robotic, so the strength
  is limited by default.
- **Where it goes:** the render uses the cleaned voice on A1. For Resolve, the cleaned sound goes into
  the edit copies (on Linux they exist already; on Windows and macOS this means making copies, which
  costs disk space: shown before they are made), so picture and sound stay in one linked file.

### 3.12 The style check

- **What it measures** (from `timeline.json`, the same way Phase 2 measured the channels):
  - face share: time where your face is the main picture (V1 not covered by full-screen V2);
  - picture changes: V1 cuts, V2 starts and ends, and punch-ins (Phase 2 counts these as cuts too);
  - the longest face stretch; B-roll lag (V2 start minus its anchor word); named things shown (placed
    priority-1 items);
  - memes and GIF slots, punch-ins, sound effects and text pop-ups per minute; whooshes on B-roll
    entries;
  - music level under the voice (measured on the real mix); the intro length; loudness and true peak.
- **Each line:** `ok` (inside the card's range) or `check` (outside it), with a concrete suggestion
  and where ("longest face stretches: 3:10-3:41").
- **Suggestions are only suggestions.** With `--style --suggest`, the longest face stretches get
  purple markers labelled "suggested by the style check"; Claude can add items for them to `plan.json`
  if you say so (then Phase 3's `find` runs for those items only).
- `keep_face` items from Phase 3 are not counted against the face target: you chose them.

### 3.13 What survives in Resolve (FCP 7 XML import: to test)

OTIO has no standard way to describe a zoom, a position or a volume change, so transforms are tested
through the FCP 7 XML file. Each row is tested on Resolve (free) on Fedora, Windows and macOS when the
phase is built; the results go into `research.md` and `resolve.md`.

| What | How EditKaro writes it | Survives? | If it doesn't |
|---|---|---|---|
| Clips on V1-V3 and A1-A3 | normal clip items | to test | (must work; Phase 1 tests V1/A1) |
| Scale (a fixed zoom per clip) | "Basic Motion": scale | to test | zooms stay in the MP4 only; a note at the start of the timeline says so; you add zooms in Resolve's Inspector if you want |
| Position (centre) | "Basic Motion": centre | to test | as above; picture-in-picture uses the baked clip |
| Keyframed scale (a moving zoom) | "Basic Motion" with keyframes | to test | fixed zoom per clip only; stills use the baked motion clip |
| Crop | "Crop" filter | to test | not used |
| Opacity | "Opacity" filter | to test | built into the PNG's transparency (logo, text) |
| Cross dissolve | transition item | to test | plain cut |
| Audio level per clip | "Audio Levels" filter | to test | loudness built into the trimmed sound files |
| Audio level keyframes (ducking) | "Audio Levels" with keyframes | to test | the pre-ducked music bed on A2 (the default anyway) |
| Transparent PNG on V3 | clip with an image file | to test | text and logo as short video clips with transparency |
| Stills with a length | clip with an image file | to test (Phase 3) | — |
| Markers with colour, length and note | markers | to test (Phases 1 and 3) | — |
| Mixed frame rates | 23.976 fps clips in a 25 fps timeline | to test (Phase 3) | — |
| Text generators | not used | — | text always comes as images |

Rule: anything that can be **baked into a file** (a level, a transparency, a still's motion) is baked,
because files travel; only things you would want to change easily (a zoom, a position) are sent as
settings, and only if they survive.

### 3.14 Loudness and the final mix

- Voice, music bed and sound effects are mixed first; then the whole mix is brought to **-14 LUFS**
  with a peak limiter keeping the **true peak at or below -1 dB**.
- **How (0.6.0):** the mix's loudness is measured once, then **one fixed gain** is applied, the limiter
  catches the peaks, and the result is measured again (and corrected, up to 4 tries). This keeps the
  voice's natural ups and downs; the old one-pass loudness filter kept adjusting the volume as it went,
  pumping quiet and loud parts toward each other. The voice alone (the clean cut) first gets a gentle
  clean-up chain: a 70 Hz low cut and a light compressor (2.5:1).
- `qa` checks both, plus: the music really drops while you speak (by at least 6 dB); no sound effect
  is louder than your voice's peaks.

### 3.15 Effects over the picture (1.1.3)

The owner, on his first full edit: "I made a heart with my hands ... a heart coming out between my hands, with a
heartwarming sound effect. It's just 1 or 2 seconds, but it makes a lot of effect."

```json
"effects": [{"id": "E01", "kind": "hearts", "anchor": {"line": "L12", "say": "Bajrang Bali"},
             "where": [0.5, 0.7], "dur": 1.8, "why": "he makes a heart with his hands"}],
"sfx": [{"id": "S12", "anchor": {"line": "L12", "say": "Bajrang Bali"}, "mood": "love", "start": "E01"}]
```
- **`kind`:**
  - `hearts`: a big glossy heart grows out of the spot, beats twice while it rises and comes closer, small hearts fly
    out around it, then all fade; a white edge keeps it seen over a red shirt (your hands making a heart);
  - `love` (1.1.4): the edges of the screen turn soft pink, hearts burst out of the spot to the left and right (away
    from your face above it) and float up, more rise from the bottom edge (a line of love for a character, "Janaki forever!": a simp moment);
  - `heartbeat` (1.1.4): a heart glows on the spot and beats three times, a pink ring going out with each beat (your
    hand on your heart).
- **`where`:** the spot in the recording's own picture (shares of its width and height, e.g. where your hands are),
  found by looking at a frame there. A zoomed piece (a punch-in, the jump zoom) moves it on screen; the effect
  follows.
- **`dur`:** 0.6-4 s (1.8 by default). It starts on the anchor's first word.
- **Its sound:** a normal `sfx` item with `"start": "<effect id>"`: it starts with the animation.
- **Where it goes:** V5, "Effects" (V3 is the text, V4 the logo). The animation is drawn as frame-sized see-through
  PNG pictures (`polish/effects/E01/frames-1a2b3c4d/f_0001.png` ...); the EditKaro button brings them into Resolve as one clip
  (Resolve's scripting imports a numbered run of pictures as one clip; PNG transparency already carries the text
  pop-ups). `timeline.xml`, `timeline.otio` and a saved video use the same animation as a ProRes 4444 `.mov`
  (see-through too). In Resolve it is a normal clip: move it, shorten it or delete it.
- **Built again (2.1.0):** an effect whose place, length, kind and zoom are unchanged is kept from the last build,
  not drawn again ("kept from the last build" in the report), and so is the held last frame: a small change elsewhere
  costs seconds. Settings `"rebuild_all": true` draws everything again.
- Before it goes in, look at it: on V2 a B-roll clip at the same moment would hide your hands (take that clip out of
  the plan).

### 3.16 Your voice turned down (1.1.3)

The owner: "at the end, you can lower my voice and add a shocking soundtrack."
```json
"voice": [{"id": "V01", "anchor": {"line": "L118", "say": "bas itna hi"}, "db": -12}]
```
- From the anchor's first word to the end of the video, or to the end of `"until": {"say": "..."}` (in the same line
  unless `"line"` says another). `db`: -30 to +6.
- In Resolve: the piece of your clip is cut there (the same take, no jump; its zoom stays) and that part's volume is
  lower. The edit's own sound (a saved video, the music's ducking) plays it the same way, with 30 ms ramps.
- Sounds aren't made quieter under your voice where it is turned down by 6 dB or more (the shock sound is the point
  there).

### 3.17 A song at the end, and the last frame held (1.1.4)

The owner, on his sixth look: "at the end, instead of the [short] sound effect, you could add the [meme song]
soundtrack ... if the soundtrack is longer but the end part is small, you can just take a still until the
soundtrack ends."
```json
"sfx": [{"id": "S10", "anchor": {"line": "L118", "say": "bas itna hi"}, "mood": "meme-ending",
         "file": "ending-song.wav", "align": "start", "whole": true}],
"hold_end": {"until": "S10"}
```
- **`"align": "start"`** on a sound: it starts exactly on its word (music, a meme song); `"peak"`: its loudest point
  just before the word (a whoosh, a riser); without it a sound starts on its word, at most 0.1 s early (1.3.0).
- **`"whole": true`:** the whole sound plays (at most 20 s), not only its first 2.5 s, **as loud as a song** (1.1.5,
  "the soundtrack is not audible"): 1 LU under the voice (about -15 LUFS) with its peaks held under -1.5 dB by a
  limiter, where an effect sits 6 LU under it.
- **`hold_end`:** the video's last frame, as it shows on screen (its zoom), held until that sound has played
  (`{"until": "<sound id>"}`), or for `{"s": seconds}` (at most 15 s). It is a short silent clip on V1 after the last
  frame (before an outro): in Resolve a normal clip you can shorten or delete. A B-roll or text on screen at the very
  last frame isn't in the held picture.

### 3.18 Moving graphics (2.0.0)

The owner's approved plan for 2.0.0: "motion graphics, about 10 kinds", in his colours (`colours`, 2.0.0) and his
brand's font. Each graphic is a small web page (`assets/graphics/<kind>.html`, with `ek.js` for the placing and
fitting they share) that the graphics engine plays frame by frame into see-through pictures (`editkaro/graphics.py`;
the engine and why it was chosen: `docs/research.md`, section 25).
```json
"graphics": [{"id": "G01", "kind": "nametag", "anchor": {"line": "L12", "say": "Dara Singh"},
              "words": {"name": "Dara Singh", "role": "Hanuman, Ramayan (1987)"}, "why": "first time he is named"},
             {"id": "G02", "kind": "topic", "anchor": {"line": "L40", "say": "ab baat karte"},
              "words": {"kicker": "PART 2", "text": "RAVAN'S LANKA"}, "until": {"line": "L88", "say": "yahi tha"}},
             {"id": "G03", "kind": "subscribe", "anchor": {"line": "L120", "say": "subscribe"}}]
```

| Kind | What it shows | Its words (most letters) | Length | Where |
|---|---|---|---|---|
| `subscribe` | the button rises, a pointer clicks it (SUBSCRIBED), then the bell rings; two clicks heard | label 14, done 16 | 3.4 s | bottom middle |
| `like` | a like button (`"mode": "comment"`: a comment one) clicked, it fills and pops; a click heard | label 16 | 2.8 s | bottom middle |
| `title` | a title card, letter by letter, an underline; a whoosh | title 32, kicker 24 | 3.6 s | bottom left, with padding |
| `nametag` | a person's name and what they are (only when you ask: a name is a plain text pop-up by default) | name 28, role 36 | 3.4 s | bottom, away from the face |
| `rank` | a list's number on a badge, its name beside it; a whoosh | number 4, name 28, sub 36 | 3.4 s | bottom, away from the face |
| `stat` | a number that counts up, what it is above it, a bar (`"bar"`: 0-1), `"size"`: 0.5-2.5 times the usual | value 14, label 28, prefix 3, suffix 8 | 3.2 s | the side away from the face |
| `quote` | a quote mark, the words one by one, who said it | text 90, by 30 | 4 s | the side away from the face, up to it |
| `topic` | a small tag while a part lasts (`"until"` its last words) | kicker 16, text 30 | to `until` | a top corner |
| `mark` | a hand-drawn circle, arrow or underline (`"shape"`) at `"where": [x, y]` | label 20 | 2.4 s | where asked |
| `emoji` | one emoji pops beside the face, small ones float up | emoji | 2.2 s | beside the face |
| `divider` | a band sweeps across with a new part's name; a whoosh | kicker 16, text 28 | 2.6 s | across the lower part |
| `behind` | 1-3 big words behind his head, the letters rise in; a whoosh | text 16 | 3 s (2-6) | across the middle, behind him |

| `when` | EK-032, a documentary: a date and a place ("1453 · Constantinople") on a small card; only what he says there | date 24, place 30 | 3.2 s (2-4) | bottom, away from the face |
| `years` | EK-032, a documentary: a line of years or days in their true distances (`"points"`), the one he talks about large (`"now"`); it comes back further along (`"again"`: its id) | title 40, a label a point | 4.6 s (3-8) | a band across the lower part |

EK-032: `when` and `years` are offered only in a documentary or a voice alone. `polish --check` stops a date or a place that is not said near that
line (`"said": "L31"` names the line that says it).

- **When:** a graphic starts a moment before its anchor's first word (0.1-0.4 s by kind: it lands as he says it; a
  `topic` starts on its word). `"dur"` changes the length within the kind's range (`graphics --list`); only a `topic`
  takes `"until"`.
- **Where:** code places it from the face it finds in that piece (the face's centre, the same as for the zooms):
  the bottom ones on the side away from the face, lifted above the logo on the logo's side and above a text pop-up
  showing at the same time; the side ones wrap their words so they stop short of the face. `"side": "left" |
  "right"` overrides. A vertical video: high up and centred, clear of the apps' buttons and the captions.
- **Sounds:** a click at each press (subscribe: two; like: one), quiet enough never to cover his words (`click` in
  the sound levels: its peak about 9 dB under full scale, 3 dB lower under a word; 2.0.0, the owner: "Not that much
  that it cut my main thing which I am telling, but there is still a decent amount of click sound"); a whoosh on a
  title, a rank badge and a band, loudest as it moves. They go to A3 with the other sounds (ids `G01-s1` ...).
- **The check:** an unknown kind, a missing or too long word, a word the kind doesn't have, a length out of its range,
  a mark without `"where"`, and two graphics at the bottom (or at the side) at the same time are PROBLEMs. More than
  two subscribe / like asks in a video, more than 3 graphics a minute, and an engine that isn't installed are NOTEs.
- **Drawing:** about 15 s per graphic at 1080p 30 fps, about 45 s at 4K 60 fps. Each is kept in
  `polish/graphics/<id>/` with a fingerprint of everything it depends on (its words, size, colours, font, the page):
  a `polish --build` after a change to the cut draws nothing again unless its words or look changed. A changed text,
  logo, effect or graphic is saved under a new name with a short code (`T01-1a2b3c4d.png`, `frames-1a2b3c4d.mov`,
  EK-020), so DaVinci Resolve and the storyboard never show the old one, and an older timeline in Resolve still finds
  its own files. The old files stay until `cleanup`. A long `topic`
  is drawn short (its arrival, one held picture, its leaving), so a 5-minute tag costs as much as a 4-second one.
- **In Resolve:** each run of pictures comes in as one clip on V6 "Graphics" (as the effects do since 1.1.3); a long
  topic's held picture is a still between its two runs. timeline.xml and timeline.otio get the same animation as a
  see-through .mov (ProRes 4444). The storyboard, the critic's pictures and a saved video show them.
- **Without the engine** (no Node.js 22.19+, or `graphics --setup` not run): the build says so and leaves them out;
  the rest of the edit is the same. `install.py` sets the engine up when Node.js 22.19+ is there (`--no-graphics`: not).
- **Off:** "no motion graphics" (project.json `"graphics": false`) for one video, settings `"graphics": false` for
  all: the GRAPHICS line tells Claude to plan none, `--check` notes any left in polish.json, and the build leaves them
  out (as before 2.0.0).
- **Words behind his head** (`behind`): the words are drawn big across the middle of the picture, then his outline
  is cut out of them picture by picture, so he stands in front of them. The outline comes from the model that blurs
  the room behind him (1.1.5; nothing new to download), in each piece's zoom. The words' colour is chosen to read on
  the wall behind them (the first of the accent, the words' colour, the second accent and the box colour with a
  contrast of at least 3 to 1 there). They sit just above his eyes, so his face stays clear. It costs about 1.5-2
  minutes per moment at 4K 60 fps (40 s at 1080p 30 fps), kept like the others between builds (in
  `polish/graphics/<id>/cut-1a2b3c4d/`). Under B-roll it is a PROBLEM (`--check`: he must be on screen). If the model can't
  run, the build prints a `!` line and leaves that one out; the rest of the edit is the same.
- **Two lines** (2.1.0, the owner: one word a line, "attached"): `"stack": true` on words behind his head puts
  each word on its own line, centred, the lines touching ("RAM" above "LAKSHMAN"); the lowest word sits where one line
  would, the block is at most 42 % of the picture high. The way back: take the line out (one line).
- **Three words** (EK-020: his head hid the middle one, nobody could read it): `"split": true` on words behind his
  head puts them on one line, left and right of his head ("SITA" | "AUR RAM"), as big as fits on both sides. `--check`
  prints a NOTE for three words without it. No room on one side (you sit at the edge, a vertical video): the build says
  so and shows them as usual. `"split"` and `"stack"` together, or `"split"` on one word: a PROBLEM.
- **A bigger number** (EK-020: the plan said "My rating, big"): `"size": 1.5` on a `stat` makes the whole card that many
  times bigger (0.5-2.5). It stops short of your face: with your face in the middle about 1.6 is the most for a short
  number; more is made smaller to fit. Without `"size"`: as before.
- **Not in the hook** (2.1.0, the owner: a "#4" badge showed in the cold open, where he isn't naming his pick yet):
  `"hook": false` on a graphic keeps it, and its sounds, out of the cold open at the start; it still plays where it
  belongs later. A cold open replays everything on screen in its stretch, so a graphic that starts just before the
  hook's first line runs into it. Not true or false: a PROBLEM. The way back: take the line out.
- **One graphic in its own colour** (2.1.0, the owner: big words in the colour of a character's costume): `"colour":
  "#2E5E3A"` on a graphic, only when he asks for a colour. Words behind his head are drawn in it (the wall isn't
  looked at); any other kind uses it as its accent (the badge, the bar, the button), its other colours stay the
  video's. Every other graphic keeps the video's colours. Not `#RRGGBB`: a PROBLEM. The way back: take the line out.

### 3.19 Sound, pace and the words' language (2.0.0)

Step 5 of the approved 2.0.0 plan (the playbook's rules 36-41; why: `docs/research.md`, section 26).
```json
"sfx": [{"id": "S07", "anchor": {"line": "L88", "say": "Ravan"}, "mood": "reveal", "why": "the big reveal",
         "drop": true},
        {"id": "S08", "anchor": {"line": "L95", "say": "yahan"}, "mood": "funny", "why": "he said: add a sound here",
         "asked": true}]
```
- **How many sounds:** about 3 a minute at most across the video (settings `sounds_per_min`; `0` = no cap), never
  more than 5 in one minute. Counted as the ear hears them: a button's two clicks are one, a song played whole is
  none. The build leaves the routine sounds out first, from the most crowded spot: the whooshes on B-roll entries,
  then a graphic's entry whoosh (the graphic still comes in, silently); a sound Claude chose and a button's click
  never. More of Claude's own sounds than the cap allows is a `--check` PROBLEM; a minute with more than 5 a NOTE. A
  sound the owner asked for (said while recording, or in a message) is `"asked": true` and never counted. The
  build's report says how many whooshes were left out and which.
- **Drop then hit:** `"drop": true` (0.3 s) or the seconds (0.15-0.5) on a reveal's sound: the music fades out in
  40 ms that long before the sound starts and comes back with it in 10 ms, written into `polish/music/bed.wav`; a
  routine whoosh ringing into the gap is left out, and one of Claude's own there is reported. Once or twice a video
  (`--check` notes a third). No music there: the report says so, and only the hit plays. A song played whole can't
  have one.
- **A sound heard again:** its second, third ... use plays at 1.03, 0.97, 1.045, 0.955 times the speed (pitch with
  it: about half a semitone up or down) and 1, 0.5, 1.5, 0.5 dB quieter, never louder, built into its file (Resolve
  gets it). The timeline uses the length as played. Settings `vary_repeats: false`: as before.
- **Nothing new on screen for 45 s:** `--check` notes each stretch of the video longer than that with no clip
  coming or going, no pop-up, no punch-in (or its end), no graphic, no effect and no dip to black (jump cuts don't
  count), with a hint (a punch-in on its strongest line, a pop-up, a topic tag); the build's report measures it again
  on what was laid. A NOTE, never a must: a sincere stretch may stay on his face. Settings `still_note_s` (`0` =
  never).
- **The words' language:** English, Hinglish in Roman letters, or Hindi in Devanagari: asked once with the first
  plan (`brief <project> --screen-text hinglish`, kept in `settings.local.json`; `--this-video` for one video). The
  polish input's ON-SCREEN TEXT line tells Claude; `--check` stops Devanagari letters in a pop-up or a graphic when
  his answer is Roman letters (a NOTE while it is only a guess from the recording), and notes English letters when
  he chose Devanagari (a name or a title may stay). Captions are not touched: they follow what he said
  (`captions_script`).
- **The polish input** also has a SOUNDS line: this video's budget, "drop" and "asked".

---

## 4. What Claude decides and what code does

| Claude decides (judgment) | Code does (mechanics) |
|---|---|
| The big sections of the video and the music mood of each (or none) | Picks and joins tracks, crossfades, levels, sidechain ducking, the ducked bed |
| Which words deserve a punch-in (emphasis, punchlines, turns) | Zoom levels and rotation, jump-cut zooms, drifts, face-centred framing, limits |
| Which moments get a mood sound, and which mood | Routine whooshes on B-roll entries; file choice and rotation; timing to the frame; loudness |
| The exact words and spelling of each text pop-up | Renders the PNGs with the right fonts; placement away from your face and other text |
| Which B-roll shows beside your face or side by side | Draws picture-in-picture and splits; tests or bakes the transforms |
| The few special transitions | Applies them where handles allow; plain cuts elsewhere |
| Whether to follow a style-check suggestion (with you) | Still-image motion; logo and outro; voice cleanup samples; the style check; export and qa |

---

## 5. Libraries (to research first)

Versions are confirmed when the phase is built, and recorded in `docs/research.md` with the date. For
each candidate, check: the licence; the download and memory size; that it fits **14 GB RAM and a 4 GB
NVIDIA RTX 3050 laptop GPU**; that it has a **CPU fallback**; and that it installs on **Windows, macOS
and Linux** with Python 3.10-3.14.

| Library or tool | Used for | What to check |
|---|---|---|
| ffmpeg (already required) | zooms, overlays, Ken Burns, crossfades, `sidechaincompress`, `loudnorm`, `afftdn` | the filters behave the same in the builds used on all three systems (Homebrew's `ffmpeg-full`, winget, Fedora) |
| DeepFilterNet | optional voice cleanup | reported as dual-licensed MIT / Apache-2.0 (confirm in its repository); whether the Python package needs PyTorch (large) or a lighter build exists; speed on the CPU (it should not need the GPU); wheels for Python 3.10-3.14 on all three systems |
| Pillow (already used) | text pop-ups, logo clean-up, placeholder images | Devanagari shaping (Hindi letters joined correctly) needs Pillow's text layout support (libraqm); check it on Windows and macOS |
| Fonts (Montserrat, Poppins) | text | already in ClipKaro under the SIL Open Font Licence |
| OpenCV / YuNet (already used) | your face's position for zooms and text placement | — |
| `opentimelineio` + FCP 7 adapter | V3, A2, A3, transforms, transitions in the Resolve files | see `research.md`; whether the adapter writes "Basic Motion", "Opacity", "Audio Levels" and transitions, or EditKaro writes those parts of the XML itself |

---

## 6. Risks

| Risk | What could go wrong | What we do |
|---|---|---|
| Resolve drops the transforms | zooms and positions vanish on import | the test table (section 3.13); bake what can be baked; say plainly what didn't travel |
| Over-polish | too many sounds and zooms feel cheap | the card's ranges are upper limits; your rules; Phase 5 corrections |
| Soft picture | big zooms on 1080p footage | `max_zoom` by source size |
| Music rights | a track you may not use gets the video claimed or muted | only your own folder; the warning in `assets-and-copyright.md` |
| Ducking out of step in Resolve | the pre-ducked bed doesn't follow cuts made in Resolve | re-build in EditKaro after re-cutting; the separate tracks are kept |
| Hindi text drawn wrong | joined letters broken on some systems | check Pillow's text layout on all three systems; a test that renders a Hindi word |
| Voice cleanup sounds robotic | too strong a setting | off by default; listen-first samples; limited strength |
| Long renders | many overlays on a 30-60 minute video | render in chunks; NVIDIA encoder when it works; one heavy job at a time |
| Disk space | motion clips, transparent clips, cleaned-voice copies | small pieces only; sizes shown before big copies |

---

## 7. Claude usage

A rough estimate per **hour of clean footage**, to be measured on the first real run:

| Step | Tokens |
|---|---|
| `polish-input.txt` (one line per sentence, plus B-roll entries, card, rules, moods) | ~30,000 |
| `polish.json` (sections, ~150 beats, ~100 sounds, ~60 text pop-ups) | ~10,000-15,000 |
| Helper overhead (long videos only) | ~5,000-10,000 |
| **Total** | **about 40,000-50,000 tokens per hour of clean footage** |

How it is kept low:

- **No images at all** in this phase.
- **Routine work is code:** whooshes on B-roll entries, jump-cut zooms, drifts, levels and timing need
  no Claude. Claude marks only the judgment calls.
- **Compact text,** tied to word numbers.
- **One reading, possibly shared:** an option to decide when building is to let the Phase 3 planner
  write the polish beats in the same reading of the transcript, which would save most of the 30,000
  input tokens.
- **Rebuilding after a re-cut costs nothing:** `polish --build` uses the saved plan.

---

## 8. Time estimate

**Building it: about 1 week (6-7 working days).**

| Part | Days |
|---|---|
| Zooms (copying ClipKaro's camera ideas to 16:9 footage) | 0.5 |
| Sound effects and the music bed with ducking | 1 |
| Text pop-ups, still-image motion, picture-in-picture, splits, transitions | 1.5 |
| Logo and outro | 0.5 |
| The style check | 0.5 |
| The Resolve transform test and the fallbacks | 1 |
| Voice cleanup research and samples | 0.5 |
| Tests and docs | 1 |

**Running it on your laptop:** building the polish takes a few minutes; the polished preview of a
30-minute video takes about 10-20 minutes with the NVIDIA encoder (longer on the CPU), in the
background.

---

## 9. Tests

All tests run without internet and without the speech model.

- **Zooms:** levels rotate as in ClipKaro; no zoom under full-screen B-roll; the face box stays inside
  the frame at every zoom; `max_zoom` respected for 1080p and 4K sources.
- **Sound effects:** a mood sound starts on its cue (at most 0.1 s early), a whoosh's loudest point lands before it,
  within 1 frame; the mood's loudness is applied;
  no two sounds within 0.5 s; no sound in a quiet part named by a rule.
- **Ducking:** a made-up voice (tone bursts) and made-up music: the music is at least 6 dB lower while
  the voice plays than in the gaps.
- **Loudness:** the final mix is -14 LUFS (±1) with a true peak at or below -1 dB.
- **Text:** a Hindi word and a Latin word render with no empty boxes; the image stays inside the safe
  area and off the face box.
- **Ken Burns:** the motion clip has the right length and frame count, and the right start and end
  zoom.
- **Picture-in-picture:** the box goes to the corner away from the face.
- **Transitions:** a dissolve without enough handles becomes a plain cut and is reported.
- **Brand:** the logo's transparency is 70 %; the outro is appended; a 25 s outro gives a warning.
- **The style check:** on a hand-made timeline, every number is right; `keep_face` items aren't
  counted against the face target.
- **Export:** the OTIO round trip keeps V3, A2 and A3; the XML parses and holds the transforms chosen
  after the Resolve test.
- **End-to-end (`test --full`):** a tiny made-up video plus one made-up sound effect, one made-up music
  track and a logo: the preview has the music under the voice, the effect at its cue, the logo in its
  corner; `export` and `qa` pass.

---

## 10. Done when

- Your Ramayana review has gone through `polish` → Claude's plan → `--build` → `render` → `export` →
  `qa`.
- The style check is `ok`, or every `check` is explained and accepted by you.
- **You have watched the polished preview and like the feel** (or your corrections are written down
  for Phase 5's rules).
- The Resolve transform test is done on Fedora (and on Windows or macOS when available); the table in
  section 3.13 is filled in, in `research.md` and `resolve.md`; the fallbacks work.
- Loudness is -14 LUFS with a true peak at or below -1 dB.
- Every test passes; `usage.md`, `user-guide.md`, `roadmap.md` and `CHANGELOG.md` are updated; the
  work is committed locally.
