# EditKaro: build brief (paste this whole file into a new Claude Code session)

You are starting a new project from scratch: **EditKaro**, an AI video editor for YouTube creators. The
owner (me) has already built two projects with Claude:
- **ClipKaro** at `/home/amanu/Desktop/Claude_Clipper` turns long videos into vertical shorts. It is
  mature: tested, documented, and it works on Windows, macOS and Linux.
- **PostKaro** at `/home/amanu/Desktop/PostKaro` posts clips to YouTube, Instagram and Facebook from the
  owner's laptop.

EditKaro is a different product, but most of its hard technical parts already exist in ClipKaro. This
brief tells you what to build, why, how, and what to reuse.

**Your job in this session:**
1. Create the project at `/home/amanu/Desktop/EditKaro` and run `git init`.
2. Write a complete, detailed `docs/` folder. It describes the whole product, **all five phases**,
   the architecture, the decisions and the research. It can be long; detail is wanted.
3. **Build Phase 1 only** (the clean cut and the export to DaVinci Resolve). Test it, and document it.
4. Stop and report: what was built, what was tested, and what the owner must check by hand.

Phases 2-5 are **documented, not built**. They will be built in later sessions, one at a time.

---

## 1. The idea, in plain words

The owner records a talking-head video in one long take, for example a review of the Ramayana movie.
While recording, he makes mistakes and says lines again:
- he retakes a line in the same recording;
- he stops halfway and starts the sentence over;
- he fumbles words, pauses, and talks to himself ("ek baar phir se").

Today he edits by hand. Because of time limits, his videos don't get the edit he wants: movie clips,
images, references and effects.

EditKaro does the editing:
1. **Clean cut** (Phase 1): remove the bad takes, the fumbles, the repeated lines and the dead air. Keep
   every line said once, and keep the best take of every line said twice.
2. **Learn a style** (Phase 2): measure how the owner's favourite channels edit. How often do they cut?
   When does B-roll appear? Memes, sound effects, music, zooms?
3. **B-roll** (Phase 3): when he names something ("take the new Batman movie..."), show it: a clip
   from that movie instead of his face, an image, a still. Cover moments where his face doesn't look
   good. Leave clear markers where a GIF or meme should go, so he can add it himself.
4. **Polish** (Phase 4): zooms, sound effects, music, text pop-ups and still-image motion, matched to
   the learned style.
5. **Review and learning** (Phase 5): a local review page to approve or swap every decision. His
   corrections become rules for the next video.

**This is editing, not clipping.** ClipKaro keeps only the best moments; EditKaro keeps the whole video
and makes it better. Nothing the owner said once may be lost by accident.

**The AI is the editor; the computer does the mechanics.** As in ClipKaro:
- Claude reads the transcript and makes the judgment calls, written as JSON files.
- Python scripts do everything mechanical: transcribe, detect, cut, render, export.

**The output is a first draft for a real editor.** Good editing is subjective, so EditKaro always
delivers:
- a rendered MP4 preview, and
- a timeline that opens in **DaVinci Resolve**, where the owner finishes it. Every cut, insert and
  marker is editable there.

---

## 2. The owner's decisions (record these in `docs/decisions.md`, dated 2026-11-17)

1. **Editor: DaVinci Resolve (free).**
   - It runs on Windows, macOS and Linux. The owner uses Fedora Linux and Windows.
   - Resolve is free but **not open source** (the paid version is Resolve Studio).
   - It imports timelines as **OpenTimelineIO (.otio)**, **Final Cut Pro 7 XML**, FCPXML, EDL and AAF
     (File → Import → Timeline; OTIO since 18.5).
   - The owner has never used an editor before. The docs must explain Resolve basics in simple words:
     importing the timeline, moving a cut, deleting a clip, adding a GIF, and rendering.
   - **Linux catch:** the free Resolve on Linux can't decode H.264/H.265 (normal phone and camera MP4)
     or AAC audio. So for Resolve on Linux, EditKaro must make **edit copies**: an intraframe codec
     (DNxHR or ProRes) in .mov, with PCM audio.
   - On Windows and macOS, the free Resolve opens H.264/AAC directly, so no copies are needed.
   - Resolve's official Linux target is Rocky Linux. Fedora users usually run it through a container
     tool (search "davincibox" / distrobox). **Research the current way before advising the owner**,
     and give him the commands in one block (see rule 11.3).
   - CapCut was considered and rejected: there is no Linux version, and no known way to import a
     timeline from another program.
   - Kdenlive (open source, Linux-native, opens H.264/AAC directly) is the backup if Resolve on Fedora
     proves impossible. Check its OTIO import before relying on it.
2. **Footage.**
   - Usually **one long file per video**, all takes in it.
   - Sometimes **several files**; the owner then says their order ("part 2 comes after part 1").
   - `ingest` must accept several files in order and treat them as one continuous recording.
3. **Movie clips and references** (Phase 3).
   - **The film being reviewed** (e.g. Ramayana): use its official trailers, teasers, songs and clips
     from YouTube (yt-dlp), or the owner's own copy if he provides one.
   - **A film or show he references** (e.g. "the new Batman"): search YouTube for that specific moment,
     else its official trailer, and find the matching moment inside.
   - **When something can't be found, or the match is weak:** don't guess. Put it on a **manual to-do
     list** in the review report ("I couldn't find X: please add it at 4:31"), and put a marker at that
     spot in the Resolve timeline.
4. **Memes and GIFs: the owner adds them by hand** in Resolve.
   - EditKaro places **GIF slots**: a marker plus a to-do line saying what kind fits ("a facepalm GIF",
     "shocked reaction", "slow clap"), and for how long.
   - The owner will also give a folder of **general-purpose GIFs and memes**. EditKaro may place those
     itself when one clearly fits.
   - There is no free GIF API anymore: Google shut down Tenor's API on 30 June 2026, and GIPHY's API is
     paid. **Don't build on either.**
5. **Style references** (Phase 2), first niche **movie review / movie explanation** (Hindi/Hinglish):
   - **Three Hindi movie-review channels on YouTube** that the owner names: confirm the exact channels with him
     before downloading (keep their names on his computer only, never on GitHub).
   - Analyse their **latest 2-3 videos each**.
   - Other niches (gaming, tech) come later, with their own reference channels.
6. **Name:** EditKaro (the family: ClipKaro, PostKaro, EditKaro).
7. **Order:** Phase 1 first. Test it on the owner's raw Ramayana footage; ask him for the file path when
   Phase 1 is ready.
8. **Languages:** Hindi, Hinglish and English only. Never download models or packages for other
   languages.

---

## 3. The owner's computer and constraints

- **His computer:** Fedora Linux 43 laptop, NVIDIA GPU, **14 GB RAM**. A previous session crashed this
  laptop by running several heavy video jobs at once. **Run heavy steps one at a time** (transcription,
  rendering, transcoding, model inference). Run long steps in the background and give progress updates.
- **Systems to support:** Windows, macOS and Linux, like ClipKaro. Copy ClipKaro's lessons from its
  v2.5 install check (`docs/installation.md`, `install.py`, `run.py`):
  - Homebrew's `python` is 3.15 now, and onnxruntime has no 3.15 build yet. Recommend
    `brew install python@3.13` and `python3.13 install.py`.
  - Homebrew's plain `ffmpeg` has no libass. Use `ffmpeg-full`, which is kept off the PATH; find it in
    `/opt/homebrew/opt/ffmpeg-full/bin` (see `find_ffmpeg()` in ClipKaro's `run.py`).
  - Windows: after winget installs ffmpeg, it is only on the PATH of new terminals; ClipKaro's
    `find_ffmpeg()` handles this.
  - Run every step in Python's UTF-8 mode (`PYTHONUTF8=1`): Hindi titles and words appear everywhere.
  - Windows: OpenCV's `imread`/`imwrite` fail on paths with Hindi letters. Use ClipKaro's
    `common.imread` / `imwrite` / `open_video`.
  - Keep the project out of OneDrive-synced folders on Windows (the docs must say so).
- **Python:** 3.10-3.14 (3.12 or 3.13 recommended). Use a private `.venv` made by `install.py`.
- **ffmpeg:** needed with libx264 and libass. `install.py` checks it, as ClipKaro's does.
- **Video sizes:** raw footage can be 30-60+ minutes at 1080p or 4K. Analyse small copies (audio at
  16 kHz; low-resolution video only when pictures are needed). Render and export from the originals.
- **Claude usage matters.** The owner pays for a Claude plan, and ClipKaro already uses a lot. Design
  every Claude step to read compact, prepared text, not raw dumps:
  - Long footage is read in parts by helper agents, as ClipKaro's `parts.py` and
    `.claude/agents/clipkaro-part-reader.md` do.
  - Write down a rough cost (tokens per hour of footage) for each phase in the docs.

---

## 4. Architecture of the whole product (put the full version in `docs/architecture.md`)

### 4.1 The shape (copied from ClipKaro, because it works)
- **One entry point:** `python run.py <command>` (`python3` on macOS/Linux). It always runs inside
  `.venv`, sets UTF-8 mode, finds ffmpeg, and sets the NVIDIA library path. Copy ClipKaro's `run.py`.
- **One folder per video:** `output/<project>/` (git-ignored). Every step reads and writes plain JSON
  and text files there, so any step can be re-run, done by hand, or inspected.
- **A Claude Code skill drives the workflow:** `.claude/skills/edit-video/SKILL.md`. Helper agents live
  in `.claude/agents/` (for example a part reader for long footage, and later a style analyst, a
  B-roll planner and an asset judge). `CLAUDE.md` holds the project rules plus a "My preferences"
  section the owner edits. `AGENTS.md` is for other AI agents.
- **Settings and setup:** `settings.json` holds the owner's defaults; `install.py` is a safe-to-re-run
  setup.
- **Tests from day one:** `run.py test` (fast unit tests) and `run.py test --full` (a tiny made-up video
  from start to end, as in ClipKaro's `tests/test_end_to_end.py`).
- **Docs** in simple, everyday words. The owner is a creator, not an editor and not a programmer.

### 4.2 The pipeline, all phases (✅ = Phase 1)
```
raw video(s)
  ✅ ingest       probe, order the parts, constant frame rate check, 16 kHz audio
  ✅ transcribe   words with times (Hinglish-Prime / large-v3-turbo, as in ClipKaro), sound events
  ✅ takes        find candidate problems: repeated lines, restarts, fumbles, retake cues, dead air
  ✅ (Claude)     decide: which take stays, what goes; the reasons  ->  cut.json
  ✅ cut          check the decisions, tighten pauses, build the clean timeline  ->  timeline.json
  ✅ render       clean.mp4 (a preview anyone can watch)
  ✅ export       timeline.otio + timeline.xml (FCP 7) for Resolve (+ edit copies on Linux), markers
  ✅ review       review.md: every removal, the unsure ones first, how to restore any of them
  ✅ qa           automatic checks of the result
     style        (Phase 2) a style card from reference channels  ->  styles/<niche>/style.json + .md
     plan         (Phase 3) Claude marks every B-roll, GIF slot and face-cover moment  ->  plan.json
     find         (Phase 3) clips and images for every point in the plan  ->  assets/, credits.md
     polish       (Phase 4) zooms, sound effects, music, text, still-image motion, from the style card
     studio       (Phase 5) a local review page; corrections become rules
```

### 4.3 The timeline: one model, many outputs
EditKaro has **one canonical timeline file**, `output/<project>/timeline.json`. It is EditKaro's own
simple format, and every renderer and exporter reads it:
- `render` makes the MP4 with ffmpeg;
- `export` writes OTIO and FCP 7 XML.

Design it now for all phases, even though Phase 1 only fills V1/A1 and markers:

```json
{
  "version": 1,
  "fps": "25/1", "width": 1920, "height": 1080, "sample_rate": 48000,
  "media": {
    "m1": {"path": "/abs/raw/part1.mp4", "edit_copy": null, "duration": 2291.4, "fps": "25/1", "kind": "raw"}
  },
  "tracks": {
    "V1": [{"media": "m1", "src_in": 12.36, "src_out": 20.12, "rec_in": 0.0, "note": "line 14-16"}],
    "V2": [], "V3": [],
    "A1": [{"media": "m1", "src_in": 12.36, "src_out": 20.12, "rec_in": 0.0, "fade_in": 0.01, "fade_out": 0.02}],
    "A2": [], "A3": []
  },
  "markers": [
    {"at": 7.76, "color": "red", "name": "cut #4", "note": "removed the first take: 'Ravan ne Sita ko...'"}
  ]
}
```

- **Tracks:**
  - V1 your camera (A-roll); V2 B-roll (Phase 3); V3 text and overlays (Phase 4);
  - A1 your voice; A2 music (Phase 4); A3 sound effects (Phase 4).
- **Times:** stored in seconds, but **snapped to the source's frame grid**. Video and audio of one piece
  always share the same in and out frames, so Resolve keeps them linked and in sync.
- **Edit copies:** `edit_copy` is filled when the Linux Resolve copies exist. The exporters then point
  at those, and the renderer always uses the originals.
- **Markers:** for removals, unsure decisions, and later GIF slots and missing B-roll. Colours mean
  something; list them in the docs:
  - red: removed retake;
  - yellow: unsure, please check;
  - blue: GIF slot;
  - purple: B-roll still needed.

### 4.4 Folder layout of a project
```
output/<project>/
  project.json          sources (in order), fps, sizes, language, VFR flag, created
  audio16k.wav          for transcription and sound detection
  transcript/words.json every word: w, s, e, p (confidence), part, unsure
  transcript/transcript.txt  numbered sentence lines with times (what Claude reads)
  sounds.json           claps, coughs, laughter, noises (YAMNet, as in ClipKaro's sound.py)
  takes.json / takes.txt   the candidate problems, grouped (what Claude decides on)
  cut.json              Claude's decisions (and the owner's changes)
  timeline.json         the clean timeline (section 4.3)
  clean.mp4             the rendered preview
  resolve/timeline.otio, resolve/timeline.xml, resolve/removed.otio   for DaVinci Resolve
  resolve/media/        edit copies (Linux only)
  review.md             the review report
  qa.txt                the automatic check
```

---

## 5. Phase 1 in detail: the clean cut (build this now)

### 5.1 Commands
```
python run.py ingest "<file>" ["<file 2>" ...] [--name ramayana-review]   # files in recording order
python run.py transcribe <project>        # (ingest runs it) words + sounds
python run.py takes <project>             # candidate problems  ->  takes.txt / takes.json
   (Claude reads takes.txt and writes cut.json, as the skill says)
python run.py cut <project> --check       # validate cut.json; prints problems, cuts nothing
python run.py cut <project>               # build timeline.json + review.md
python run.py render <project>            # clean.mp4
python run.py export <project>            # Resolve files (+ edit copies on Linux)
python run.py keep <project> 4,12         # restore removals #4 and #12 (then cut/render/export again)
python run.py remove <project> 31.2-33.0  # remove a stretch by hand (source seconds)
python run.py qa <project>
python run.py find <project> "exact phrase"   # word-accurate times (copy ClipKaro's find.py)
python run.py fixword <project> "wrong" "right"   # (copy ClipKaro's fixword.py)
python run.py gpu [model]                 # (copy ClipKaro's gpu check)
python run.py test [--full]
```

### 5.2 `ingest`
- **Inputs:** one or more files (or a YouTube link, for testing with public videos). Keep the given
  order. Never copy or move the originals: reference them in place, as ClipKaro does with local files.
- **Probe each file** (ffprobe): duration, fps, resolution, codecs, audio streams.
- **Variable frame rate:** phone footage often has it, and Resolve drifts out of sync on it. Detect it
  (compare `r_frame_rate` with `avg_frame_rate`, and check the spread of frame timestamps). Record it in
  `project.json`. The fix is constant-frame-rate edit copies (5.8).
- **Several parts** become one continuous "recording time". Each word and range keeps its part, and its
  times inside that part.
- **Audio:** extract 16 kHz mono for transcription. If a file has a separate microphone track, use it,
  as ClipKaro's `fetch.mic_track` does.

### 5.3 `transcribe`
Reuse ClipKaro's transcription almost as is (`clipper/fetch.py`):
- **Models:** `pick_model`, `hinglish_model`. Hinglish-Prime (Hub84/faster-whisper-hinglish-prime) for
  Hindi/Hinglish on the GPU, large-v3-turbo for English or the CPU.
- **Long audio:** `decode_in_pieces` and `split_points` (VAD pieces; Prime loops on 30 s windows).
- **Repairs:** `repair_stretched` (skipped words heard again), `unsure_stretches`, and `tidy_words` from
  `clipper/tidy.py` (no made-up words during noise).
- **`condition_on_previous_text=False`** and word timestamps, as ClipKaro uses.

**New for EditKaro: keep the disfluencies.** Whisper tends to "clean up" speech, and leaves out
stutters, repeated words and false starts. Those are exactly what Phase 1 needs to see.
- Research how to make faster-whisper more literal (an initial prompt with fillers and repetitions; any
  current verbatim models for Hindi/Hinglish/English).
- Measure on the owner's footage: listen to 5-10 fumbles and check whether they appear in the words.
- Document what you find in `docs/research.md`. Don't switch models without a measured gain.

**Sound events:** reuse ClipKaro's `sound.py` approach (YAMNet through sherpa-onnx) to mark claps (a
take marker), coughs, laughter and loud noises.

**Transcript for Claude:** `transcript.txt` holds numbered sentence lines with times, like ClipKaro's
`fetch.sentences` / `write_transcript`.

### 5.4 `takes`: finding the problems
Write `takes.txt` (compact, for Claude) and `takes.json` (full data). Each candidate group gets an id
(`G1`, `G2` ...) and **context**: one line before and one line after.

**What to detect** (every threshold goes in one place in the code, with a comment saying why):
1. **Repeated lines (retakes).** A sentence or passage that is said again within ~3 minutes, the same or
   nearly the same.
   - Compare sentence-level tokens with fuzzy matching (rapidfuzz: token-set ratio, plus the longest
     shared run of words).
   - Hinglish is written in both Devanagari and Roman. Compare words by sound, not spelling: reuse
     `sound_key` from ClipKaro's `clipper/asrbench.py` ("kya" = "क्या", "mein" = "में"), and
     `common.norm_token`.
   - Catch **passage retakes** (several sentences said again) by aligning windows of sentences, not
     only single sentences.
   - Several takes of the same line form one group: A, B, C ... in time order.
2. **Restarts / false starts.** A sentence that stops mid-way (no sentence end, then a pause) and the
   next sentence starts with the same 2-6 words. ClipKaro's `cut.false_start` is a small version of
   this; generalise it.
3. **Fumbles.**
   - stuttered or repeated words ("ki ki ki");
   - a run of low-confidence words;
   - a word cut off and said again.
4. **Retake cues.** The owner talking to himself, or to someone else in the room:
   - "ek baar phir se", "phir se", "dobara", "ruko", "wait", "cut", "galat bola", "nahi nahi", "sorry",
     "let me redo", "one more time", "chalo";
   - a clap (YAMNet).

   Keep the cue list in a data file the owner can extend. A cue alone is not proof: Claude judges.
5. **Dead air and setup chatter.** Before the first real line ("recording on?") and after the last
   one; long silences in between.
6. **Long pauses.** Pauses over ~0.6 s are tightened automatically in `cut`, not listed one by one:
   only a count and the total time go in `takes.txt`.
   - Reuse the rules of ClipKaro's `cut.jump_pieces`: keep about 0.25 s of air around words, never cut
     inside a word, and treat fillers ("um", "uh", "matlab", "toh") separately.
   - Deliberate dramatic pauses can be kept by Claude (`keep_pauses` in `cut.json`).

**What a group looks like in `takes.txt`:**
```
[G7] RETAKE, 2 takes                                             3:12.4-3:28.6
  A 3:12.4  "Ravan ne Sita ko uthaya aur... nahi"        stops mid-sentence, then 1.8 s pause
  B 3:21.0  "Ravan ne Sita ko uthaya aur Lanka le gaya."   complete
  before: "Ab baat karte hain kahani ki."   after: "Aur yahin se..."
```

**Long footage:** if `takes.txt` is long, split it into parts with overlap (groups never cross a part
edge), so helper agents can decide parts in parallel.

### 5.5 Claude's decisions: `cut.json` (written as the skill instructs)
```json
{"decisions": [
   {"group": "G7", "keep": ["B"], "remove": [[192.4, 199.8]], "reason": "A stops halfway; B is complete", "sure": true},
   {"group": "G9", "keep": [], "remove": [[400.0, 402.3]], "reason": "retake cue, talking to himself", "sure": true}],
 "extra_removals": [{"range": [1.2, 9.8], "reason": "setup chatter before the intro", "sure": true}],
 "keep_pauses": [{"range": [612.0, 613.4], "reason": "dramatic pause before the reveal"}],
 "notes": "anything the owner should know"}
```

**Rules for Claude** (put them in the skill):
- **Keep every line that was said only once.**
- **Which take stays:** normally the **last complete take** of a repeated line. Keep an earlier one only
  when it is clearly better: complete, no stumble, and more energy (say why in the reason).
- **A passage retake that is longer or shorter:** keep the take that makes sense with the lines around
  it.
- **When unsure, keep and mark `sure: false`.** Unsure items go first in the review report and get
  yellow markers. **A wrong removal is worse than a missed one:** the owner can delete a leftover in
  Resolve in a second, but he may never notice a lost line.
- **Never change the order** of what was said, and never cut inside a word.
- **"Talking to himself" moments:** remove them only when they are clearly not for the viewer.

### 5.6 `cut`: checking and building
- **`--check` validates `cut.json`:**
  - ranges inside the recording, and not overlapping in a way that makes no sense;
  - every group decided;
  - "said once" protection: no removed range may contain a sentence that has no near-duplicate kept
    elsewhere, unless the decision says why (e.g. setup chatter);
  - print each warning with the words.
- **Building:**
  - apply the removals and the pause tightening;
  - snap every edge to word boundaries, then to the frame grid;
  - add short audio fades at every join so nothing clicks (reuse `cut.join_fade` / `cut.piece_fades`:
    a few ms at plain cuts, 20-100 ms where the room sound changes).
- **Outputs:**
  - `timeline.json`;
  - `review.md`, including numbered removals (#1, #2 ...) that `keep` and `remove` can refer to.

### 5.7 `render`: `clean.mp4`
- **Format:** same resolution and frame rate as the source; H.264 (the NVIDIA encoder when it works:
  copy ClipKaro's `edit.video_encoder`) and AAC. Sound evened to **-14 LUFS** with a peak limiter (copy
  `edit.mix_audio` / `encode_audio`).
- **Hiding the jumps:** ClipKaro alternates a subtle zoom (punch-in) at cuts to hide jump cuts.
  - Add it as an option for the MP4 (`"jump_zoom"` in settings.json).
  - **Ask the owner** whether he wants it on by default.
  - The Resolve timeline gets plain cuts plus markers; the owner adds zooms there if he likes.
- **Memory:** render through an ffmpeg concat of trimmed pieces (or a filter graph in chunks). Never
  hold a long video in memory.

### 5.8 `export`: DaVinci Resolve
- **Two timeline formats from `timeline.json`:**
  - **OTIO** (`resolve/timeline.otio`, with the `opentimelineio` package);
  - **Final Cut Pro 7 XML** (`resolve/timeline.xml`, with the `otio-fcp-adapter` package, or written
    directly if the adapter is weak).
  - Test which one Resolve imports best, and recommend that one in the docs. Keep both.
- **Markers:** every removal and every unsure decision becomes a marker with a colour and a note.
- **A second timeline, `removed.otio`,** holds everything that was cut, in order, so the owner can
  restore a piece by dragging it back.
- **Linux edit copies** (`"resolve_copies": "auto"`: on for Linux, off elsewhere):
  - an intraframe codec in .mov with PCM 48 kHz audio, at a constant frame rate. Test which of DNxHR
    LB/SQ/HQ or ProRes Proxy/LT/422 the free Resolve on Linux imports;
  - **measure the file sizes**: these copies are big (tens of GB per hour of 1080p). Show the owner the
    size before making them;
  - **ask him which quality he wants.** A lower profile works for editing, but if he renders the final
    video from Resolve on Linux, the copy's quality is the final quality;
  - option `--used-only`: copy only the kept ranges plus 1-2 s handles. Smaller, but restoring removed
    takes then needs the full copy.
- **Variable frame rate sources** get constant-frame-rate copies on every system.
- **Paths:** use absolute paths written the way Resolve on that system expects (watch the `file://`
  prefix issue reported for OTIO between programs; test it).
- **Docs:** `docs/resolve.md` has step-by-step import instructions with what the owner will see, for
  Linux, Windows and macOS.

### 5.9 `review.md`
- **The top:**
  - raw length → clean length (and the % removed);
  - the count of each kind of removal;
  - the time saved by pause tightening.
- **Unsure items first**, then every removal, numbered. Each one shows:
  - its time in the raw file and in the clean video;
  - the words;
  - the reason;
  - "to restore: `keep N`" (or tell Claude "keep #N").
- **At the end:** a short "please check by watching" list: the 3-5 riskiest cuts.

### 5.10 `qa`
- no cut inside a word (as ClipKaro's `qa.py`: 0.12 s or more into a word);
- no clicks at joins (a short peak check around each join);
- picture and sound the same length;
- loudness and peaks;
- black frames;
- `timeline.otio` reads back with `opentimelineio`, and its length equals `clean.mp4`;
- the XML parses;
- the marker count equals the removal count;
- every source file referenced in the export exists.

Writes `qa.txt` (FAIL / check / ok, like ClipKaro).

### 5.11 `settings.json` (Phase 1 keys; add more as needed, each with a comment in the code)
`language` (auto), `model` (auto), `hinglish_model` (auto), `device` (auto), `max_pause` (0.6 s), `pad`
(~0.25 s), `jump_zoom` (ask the owner), `resolve_copies` (auto), `edit_copy_codec` (decided with the
owner), `retake_window` (180 s), `encoder` (auto).

### 5.12 Tests (all must pass before Phase 1 is called done)
- **Unit tests:**
  - repeat detection on made-up word lists in English, Roman Hinglish, and mixed Devanagari/Roman;
  - false starts;
  - stutters;
  - retake cues;
  - "said once" protection;
  - pause tightening (never inside a word, air kept);
  - frame snapping;
  - the multi-part time mapping;
  - `keep` / `remove`;
  - the OTIO round trip (write, read back, compare clips, times and markers);
  - XML validity;
  - VFR detection on a made-up variable-rate file.
- **End-to-end (`test --full`):** ffmpeg draws a short video with a tone; a hand-written transcript has
  a retake and a long pause. Then:
  - `takes` finds the retake;
  - a scripted `cut.json` removes it;
  - `cut`, `render`, `export` and `qa` all pass;
  - `clean.mp4` has the expected length (±1 frame).
- **Fast:** tests run without the speech model and without internet.

### 5.13 Phase 1 is done when
- every test passes;
- the docs are written;
- everything is committed locally;
- the owner's real Ramayana footage went through ingest → takes → decisions → cut → render → export
  → qa;
- you have listed what the owner must check by hand:
  - importing into Resolve on Fedora;
  - the unsure cuts;
  - the edit-copy quality.

---

## 6. Phases 2-5: document in detail, don't build yet
Each phase gets its own doc (`docs/phase-N-*.md`) with these sections:
- the goal in plain words;
- inputs and outputs (file formats);
- the steps;
- what Claude decides and what code does;
- libraries (to research first);
- risks;
- Claude usage;
- time estimate;
- tests;
- "done when".

### Phase 2: the style card (about 3-5 days)
- **Inputs:** the latest 2-3 videos of each of the three channels. Download them small
  (480p/720p, yt-dlp) for analysis only, and delete them afterwards; keep only the numbers, the contact
  sheets and the notes.
- **Measure:**
  - **Shots:** every cut and each shot's length (PySceneDetect, or TransNetV2 if gradual transitions
    matter: research).
  - **Shot type:**
    - the host on camera, recognised as the same face recurring (YuNet + SFace, both used in ClipKaro);
    - B-roll, by kind: movie clip, still image with slow zoom, meme or GIF, text card, screenshot,
      map/diagram, poster, gameplay.
    - Use a local image-text model (SigLIP / CLIP) for a first sort and OCR (RapidOCR) for text. Claude
      looks only at **contact sheets** (one image holding ~30 shot thumbnails with times) for the final
      reading, to keep usage low.
  - **The words at each B-roll** (from the transcript): what was said when it starts, the lag from the
    named word to the picture, and how long it stays.
  - **The rest:** zoom punch-ins, still-image motion, text pop-ups, sound effects at cuts (sharp sounds
    at shot changes), music under speech and how loud it is, how long the intro is, how often a meme
    appears, and picture-in-picture or split screens.
- **Outputs:**
  - `styles/movie-review/style.json`: the numbers, as targets with ranges;
  - `style.md`: a readable card, for example "face on screen 35 %; a shot every 2.8 s; every named
    film gets 2-4 s of it within 0.5 s; memes on jokes; whoosh on most B-roll entries".
- **Check:** the owner confirms the card matches how those channels feel to him.
- **Copyright:** the channels' videos are only analysed, never reused.

### Phase 3: B-roll (about 1-2 weeks; the hardest part)
- **The plan (Claude), `plan.json`.** For each moment:
  - keep the face, show B-roll full-screen, or show a small picture beside the face;
  - what exactly ("The Batman (2022): Batman walking in rain");
  - duration and priority;
  - GIF slots (emotion and kind);
  - face-cover moments.

  Claude reads the clean transcript, the style card and the face-quality notes.
- **Face quality** (code): mark stretches where the face looks bad (eyes closed, looking down at notes,
  out of frame or out of focus, odd expression) as "cover with B-roll if possible".
- **Finding assets, in this order:**
  1. **The film being reviewed:** its official trailers, teasers, songs and clips on YouTube, or the
     owner's copy.
  2. **Referenced films:** YouTube search for the specific scene, else the official trailer.
  3. **Stills:** TMDB (posters, backdrops, stills; free key, credit required) and Wikimedia Commons
     (public-domain art, e.g. Ramayana paintings).
  4. **Generic visuals:** Pexels / Pixabay stock (free keys).
  5. **The owner's meme and GIF folder:** organised by emotion; placed automatically only on a clear
     match.
- **Finding the moment inside a long source:**
  - sample frames;
  - score them against the description with SigLIP;
  - if the owner gives a subtitle file, also search by dialogue;
  - show Claude a contact sheet of the top candidates to pick and trim.
- **Weak or no match → the manual to-do list + a purple marker. Never guess.**
- **Cache:** an asset library (`~/.cache/editkaro/assets` or a folder in settings) with source URL,
  title, licence and times, reused across videos.
- **Copyright:**
  - keep movie snippets short (the style card decides; usually 2-5 s);
  - log every asset in `credits.md`;
  - **warn, never block** (the owner's rule from PostKaro): Content ID claims are possible, and the
    owner decides.
- **Export:**
  - B-roll on V2, at full quality;
  - GIF slots and missing B-roll as markers plus to-do lines;
  - the MP4 preview shows placeholders (a labelled card) where the owner must add something.

### Phase 4: polish (about 1 week)
- **Matched to the style card:**
  - zoom punch-ins on emphasis (reuse ClipKaro's `plan.build_camera` ideas);
  - sound effects on B-roll entries and jokes (reuse ClipKaro's sounds by mood);
  - background music from the owner's folder, ducked under the voice (reuse ClipKaro's music bed and
    sidechain);
  - text pop-ups (film names, character names);
  - slow motion on stills (Ken Burns);
  - picture-in-picture and split screens;
  - simple transitions;
  - the logo and outro (reuse ClipKaro's brand kit).
- **Voice cleanup:** research an open-source option (DeepFilterNet or similar), optional.
- **A style check** (like `qa`): face %, shot length and B-roll lag against the style card targets ("this
  edit: face 62 %, target 35 %: 14 more B-roll moments suggested").
- **Resolve export:** export the transforms where the format allows (test what Resolve keeps from FCP 7
  XML: scale, position, opacity); otherwise use markers with instructions.

### Phase 5: review studio and learning (about 1 week)
- **A local web page** (127.0.0.1, Starlette, like PostKaro):
  - a timeline strip with thumbnails;
  - every decision (removal, B-roll, GIF slot, sound effect) with play, approve, swap (the next
    candidates) and remove;
  - "apply" writes `cut.json` / `plan.json` and re-renders.
- **Learning:** every correction is saved as a rule, in plain words, in `rules.md` (applied by the skill
  next time), e.g. "no memes during serious story parts".
- **Measuring:**
  - blind A/B tests, as ClipKaro did: the owner watches two versions without knowing which is which;
  - later: YouTube retention from PostKaro's read-back.
- **Shorts:** hand the finished long video to ClipKaro for shorts. The two products meet here.

---

## 7. The docs to write now (the folder `docs/`)
Write every one in simple, everyday words. Short sentences. Explain every editing term the first time
it appears.

| File | What it holds |
|---|---|
| `docs/README.md` | the index: which doc is for what, and who reads it |
| `docs/vision.md` | the idea: what EditKaro does and doesn't do, how it differs from ClipKaro, and what "good" looks like (with the Batman example) |
| `docs/decisions.md` | section 2 of this brief, dated; plus open questions and the answers as they come |
| `docs/roadmap.md` | all 5 phases: order, time estimates, status (Phase 1 in progress), what is waiting on the owner |
| `docs/phase-1-clean-cut.md` | the full Phase 1 spec (section 5, refined by what you learn while building) |
| `docs/phase-2-style-card.md` ... `docs/phase-5-review-studio.md` | section 6, expanded |
| `docs/architecture.md` | the pipeline, the file formats (`timeline.json` in full), the module map, the reuse from ClipKaro, the design rules |
| `docs/editors.md` | DaVinci Resolve vs CapCut (vs Kdenlive as a backup): price, open source or not, Windows/Mac/Linux, timeline import, beginner-friendliness, the Linux codec catch; and why Resolve |
| `docs/resolve.md` | a beginner's guide: installing Resolve (Windows; Fedora via the current community route; macOS), importing EditKaro's timeline, the markers' colours, restoring a cut, adding a GIF, rendering for YouTube |
| `docs/assets-and-copyright.md` | where clips and images come from (section 6, Phase 3), what's free to use, the GIF situation, Content ID, `credits.md` |
| `docs/installation.md` | Windows, macOS and Linux, with ClipKaro v2.5's lessons |
| `docs/usage.md` | every command and option, and what to tell Claude ("edit this video", "keep #12", "this part comes after that one") |
| `docs/user-guide.md` | for the owner: step by step, from raw footage to Resolve |
| `docs/glossary.md` | A-roll, B-roll, take, retake, jump cut, J/L cut, marker, timeline, OTIO, edit copy, proxy, frame rate, LUFS ... |
| `docs/research.md` | what you looked up (libraries, models, Resolve facts, APIs), with sources and dates, and what was chosen and why |
| `CHANGELOG.md`, `README.md`, `CLAUDE.md`, `AGENTS.md` | as in ClipKaro (the README shows the best features first; CLAUDE.md holds the rules and "My preferences") |

---

## 8. What to reuse from ClipKaro (read before writing code)

**Read first:**
- `/home/amanu/Desktop/Claude_Clipper/docs/architecture.md`;
- `CLAUDE.md`;
- `.claude/skills/clip-video/SKILL.md`;
- `README.md`;
- the modules below.

**Copy and adapt the code** (same owner, MIT licence). Don't import across the two repos: EditKaro must
stand alone. Note the origin in a comment at the top of each copied module.

| ClipKaro file | Take |
|---|---|
| `run.py`, `install.py` | the launcher (UTF-8 mode, `find_ffmpeg`, NVIDIA paths, the command map) and setup (Python check `python_problem`, ffmpeg libx264/libass check, per-system install hints, GPU setup, model download, safe to re-run) |
| `clipper/common.py` | `settings`, `slugify`, `norm_token`, `is_sentence_end`, `has_devanagari`, `imread`/`imwrite`/`open_video`, `ffmpeg`, `probe`, `fmt_ts`, `load_json`/`save_json`, `project_dir` |
| `clipper/fetch.py` | download (yt-dlp with `--js-runtimes node`), `to_wav16k`, `mic_track`, language detection, `pick_model`, `hinglish_model`, `decode_in_pieces`, `split_points`, `repair_stretched`, `unsure_stretches`, `transcribe`, `sentences`, `write_transcript` |
| `clipper/tidy.py` | no made-up words during noise and laughter |
| `clipper/sound.py` | YAMNet sound events (claps, coughs, laughter, bursts) |
| `clipper/asrbench.py` | `sound_key` (compare Hindi and Roman spellings by sound), and the speech-model test tooling if you test models |
| `clipper/cut.py` | `jump_pieces` (pauses and fillers), `false_start`, `snap_range` / `snap_piece`, `join_fade`, `piece_fades` |
| `clipper/edit.py` | `mix_audio`, `encode_audio`, `true_peak` (loudness and peaks), `video_encoder` (NVENC test), the zoom ideas (`plan.build_camera`) for `jump_zoom` |
| `clipper/qa.py` | `media_stats`, the cut-inside-a-word check, the report style |
| `clipper/gpu.py`, `clipper/models.py` | the GPU check and robust model downloads |
| `clipper/find.py`, `clipper/fixword.py` | phrase search and fixing a misheard word everywhere |
| `clipper/parts.py`, `.claude/agents/clipkaro-part-reader.md` | reading long text in parts with helper agents |
| `clipper/brandkit.py` | (Phase 4) logo, outro, credit |
| `clipper/selftest.py`, `tests/` | the test runner, and the made-up-video end-to-end test |

**New libraries** (research the current version and licence of each before adding it; write the
findings in `docs/research.md`):
- `opentimelineio` and `otio-fcp-adapter`: the Resolve export;
- `rapidfuzz`: fuzzy matching of repeated lines;
- `scenedetect` (Phase 2);
- a SigLIP/CLIP runtime that fits 14 GB RAM and the GPU (Phase 2-3);
- `rapidocr` (Phase 2).

Keep `requirements.txt` small, and put optional parts behind `install.py` flags.

---

## 9. Repo layout
```
EditKaro/
  run.py  install.py  settings.json  requirements.txt  README.md  CHANGELOG.md  CLAUDE.md  AGENTS.md  LICENSE (MIT)
  editkaro/            the steps: common, ingest, transcribe, sound, takes, cut, render, export, review, qa, find, fixword, gpu, models, selftest
  data/retake_cues.txt the retake phrases (Hindi, Hinglish, English), one per line, the owner can add
  .claude/skills/edit-video/SKILL.md   (+ references/ for the decision rules)
  .claude/agents/      helper agents (a take-decider for long footage parts)
  docs/                section 7
  tests/
  output/              (git-ignored) one folder per video
```
`.gitignore`: output, videos, audio, `.venv`, caches, and anything personal. Never commit the owner's
footage.

---

## 10. Order of work for this session
1. Read the ClipKaro files in section 8.
2. **Research** (online, briefly) and write `docs/research.md`:
   - free Resolve on Linux: which codecs it imports; the current way to install it on Fedora;
   - Resolve's OTIO and FCP 7 XML import: what survives (markers, colours, disabled clips, two
     timelines);
   - `opentimelineio` and adapter versions;
   - making faster-whisper keep disfluencies;
   - rapidfuzz.
3. Write the docs (section 7) and `CLAUDE.md` / `README.md` / `AGENTS.md`. Then tell the owner, in a few
   lines, what the roadmap and the Phase 1 spec say, and continue. **He has already approved this plan.**
   Ask him only about the open questions:
   - the raw footage path;
   - the edit-copy quality and disk size;
   - whether `jump_zoom` is on by default;
   - anything the research changed.
4. Build Phase 1 step by step, with tests for each step. Commit locally after each working step.
5. Run it on the owner's real footage (one heavy step at a time). Show him `review.md`, `clean.mp4` and
   the Resolve import steps.
6. Report:
   - what works;
   - what was measured (e.g. how many retakes were found, and how many he agreed with);
   - what he must check by hand;
   - what's next (Phase 2).

---

## 11. The owner's standing rules (put them in `CLAUDE.md` too)
1. **Research online first.** Before choosing a library or model, or when a problem forces a choice,
   look up the current best options. Then decide, and write down why.
2. **Ask before changing behaviour.** Once something works, any change to what it does needs a short
   plain-words plan first (what changes, why, the way back, the cost). Wait for his yes.
3. **Never run `sudo` yourself.** Give the owner the exact commands in one block; he runs them and says
   "done".
4. **Git:** commit locally only. The owner creates the GitHub repo and pushes himself. Never use `gh`,
   never push, and **never add an AI co-author line** ("Co-Authored-By") to commits.
5. **Do only what was asked.** No long jobs (re-renders, big downloads) without his go-ahead.
6. **One heavy job at a time** (14 GB RAM). Background long steps, with progress updates.
7. **Languages:** Hindi, Hinglish and English only.
8. **Never lose what he said:** when unsure, keep it and flag it.
9. **Warn, never block** (copyright, risky choices): he decides.
10. **Simple words** in every doc and message: he is a creator, not an editor and not a programmer.
11. **No other product or open-source project names in the user docs** as competitors or inspiration;
    comparisons stay in chat. Tools EditKaro actually uses (DaVinci Resolve, ffmpeg, the libraries) and
    the editor comparison in `docs/editors.md` are fine.
12. **Never commit or upload** his footage, his assets, or anything in `output/`.
