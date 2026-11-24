# Changelog

## 0.5.1 (2026-11-24): editing knowledge for any kind of video
- `docs/knowledge/`: research on cutting and pacing, each kind of video, fixing picture and sound (rules with numbers,
  sources and how sure each is), from web pages and the English subtitles of YouTube tutorials.
- `data/editing-playbook.md`: the short rules every decision follows (universal rules, then talking head, review,
  vlog, tutorial, explainer, podcast, gaming, documentary, short story).
- project.json `"genre"`: the kind of video, decided at the start; the planners' inputs say which playbook section to
  follow; the movie-review style card applies only to reviews and talking heads (projects with no kind set: as before).
- The skills and the B-roll planner read the playbook; tests for the kind of video and the playbook's sections.

## 0.5.0 (2026-11-24): Phase 5, the review studio
Every phase is built. Next: the first stable release, once you have tested everything with your own recording.

- **studio** (`python run.py studio <project>`): a page on this laptop only (127.0.0.1, a key per start, the Host and
  Origin checks and the cookie copied from PostKaro) with every decision of an edit: removals and retakes, B-roll (and
  what's still missing), GIF slots, sounds, punch-ins, text, music, transitions. Play each one; **Approve**, **Swap**
  (another take, another candidate clip, another sound or mood, another GIF emotion), **Remove**, **Restore**, edit a
  pop-up's text, trim a B-roll; mark a stretch and remove it ("said only once" asks first); wish for a B-roll at a line.
  A thumbnail strip with coloured marks; filters; keys (Space, A, S, R, J, K).
- **Apply** checks that no file changed meanwhile, keeps the files as they were (history), writes your changes into
  cut.json / plan.json / polish.json / broll/owner-picks.json, records each correction with its context, and builds the
  video again in the background (only the steps needed; a 540p preview; one job at a time). A failed step takes the
  change back by itself. **Undo** and **Full render** are one click.
- **Learning:** `studio <project> --corrections` (one line each, for Claude), the `studio` skill's learning round (rules
  only from patterns or your "always", each with its evidence and your yes), `studio --rules --add / --retire`;
  `rules.md` is read by the take decisions, the B-roll planner and the polish plan (active rules only).
- **Blind A/B tests** (`--abtest <name> --a key=value --b key=value`): both versions built (540p), about 5 excerpts where
  they differ most, judged on the page; which was which shows only at the end.
- **Shorts:** `--shorts` writes shorts-hints.md and prints the command for ClipKaro, quoted for your system.
- B-roll: your choices (broll/owner-picks.json) stay over the judges' answers; an item you removed stays out; words
  brought back with `keep` bring their B-roll item back (it stayed dropped before). Polish: a sound file you chose is
  used; each punch-in remembers its plan entry.
- New packages: starlette, uvicorn (httpx for the tests), the same as PostKaro.
- Not built yet: YouTube retention (waits for PostKaro), dragging B-roll edges on the strip, keeping a pause from the page.
- Tests: 105 fast tests (15 new for the studio: safety, Range, the decision list, every kind of change, conflicts,
  "said only once", undo, jobs, rules, A/B, the hand-off) and the start-to-end test, now through the studio.

## 0.4.0 (2026-11-24): Phase 4, polish
The finishing touches, as much as your style card shows, and a one-click build in DaVinci Resolve.

- **polish** (`python run.py polish <project>`): the input for Claude (one line per sentence, the card, the moods that
  have files); `--check`; `--build` lays it all on the timeline with no Claude:
  - **punch-ins** on the words Claude marks: cut in on the word, held to the sentence's end (1-5 s), at the card's
    zoom (at most 120 % on 1080p, 150 % on 4K), centred on your face (YuNet), never under full-screen B-roll; the
    jump-cut zoom between them;
  - **text pop-ups** (V3): frame-sized see-through pictures, Montserrat / Poppins (Hindi letters), lower left (right
    when your face is there), the card's length;
  - **the logo** (V4): 70 % visible, a plain background made see-through (ClipKaro's brand kit);
  - **sound effects** (A3): from your sounds folder by mood, loudest point on the word, ClipKaro's levels, at most
    2.5 s, never two within 0.5 s, never the same file twice in a row; whooshes on B-roll entries as often as the card;
  - **music** (A2): your tracks by section mood, crossfaded, at the card's level, ducked under your voice (ClipKaro's
    sidechain), as one file; the ducking measured while building;
  - still pictures moving slowly (when the card's channels do it), side pictures in a box beside your face, dips to
    black (green "do this by hand" markers in Resolve), your outro after the last frame;
  - `style-check.txt`: the edit against the card, with suggestions (targets measured on too few videos skipped).
- Sounds, music and the logo come from settings.json `sounds_folder` / `music_folder` / `brand_folder`, else
  EditKaro's own folders, else ClipKaro's next to it.
- **render**: clean.mp4 gets the punch-ins; preview.mp4 everything, with the sound mix at -14 LUFS.
- **export**: V1 cut where zooms start and end (Basic Motion in timeline.xml), V3, V4, A2, A3 and the outro in both
  files; `resolve/edit.json` and **the one-click script**, copied into Resolve's Scripts folder (Workspace > Scripts >
  EditKaro): every track, the zooms and side pictures set in the Inspector, every marker with its length.
- **qa**: the preview's loudness and peak, the ducking (at least 6 dB), no sound effect louder than your voice, the
  polish files, the one-click plan; clip counts per track; the outro's length.
- The `polish` skill; fonts (Montserrat, Poppins; SIL Open Font Licence) in `assets/fonts/`; `EDITKARO_SETTINGS` (an
  extra settings file, for tests).
- Not built yet: split screens, the pop animation on text, voice cleanup (optional; research.md, section 12).
- Tests: 89 fast tests (17 new: zooms, text and Hindi, the logo, sound placement, ducking, still motion, the Resolve
  files, the one-click script against a stand-in for Resolve) and the start-to-end test, now through polish.

## 0.3.0 (2026-11-24): Phase 3, B-roll
When you name a film, a person or a place, the viewer sees it: on track V2 of the Resolve timeline, never guessed.

- **broll** (`python run.py broll <project>`): `--plan` checks where your face could be covered (turned away, out of
  frame, blurred; YuNet landmarks at 4 frames a second) and writes the planner's input; `--check` checks the plan's
  words against the clean cut; the search finds official trailers, teasers and licensed scenes on YouTube (other
  creators' reviews and reactions skipped; a result must name the film, and no other year), Wikimedia Commons
  pictures (a person's need the full name), TMDB stills and Pexels / Pixabay stock video with your free keys, and your
  meme folder; each source's frames are fingerprinted once (SigLIP 2) into the asset library, shared by all projects,
  and the best moments found; contact sheets for the judge. `--again [P6,P8]` searches again. `--place` lays the
  chosen pieces on V2 at full quality (only the piece plus 2 s handles is downloaded): the end in a gap between
  words, jump cuts covered, at least 1 s, no glimpse of your face under 0.8 s, films named in a row as a quick
  montage. Purple markers and `todo.md` (with the reason) for what wasn't found, blue markers for GIF slots, the
  judge's unsure picks in `resolve/candidates.otio`, `credits.md` with the text for your video description.
  `--library [--clean]` for the asset library.
- **The `editkaro-broll-planner` helper** reads one line per sentence and plans every item (what the viewer should
  see, when, how long, what else is acceptable); **the `editkaro-asset-judge` helper** looks at the contact sheets
  and picks, or says no (`null`: the wrong film or person) or not sure (`"sure": false`).
- **render** also makes `preview.mp4`: the B-roll laid over the clean cut, a card where something is still missing.
- **export** puts V2 in the .otio and .xml, gives markers their length, and writes `candidates.otio`; **qa** checks the
  B-roll (files, overlaps, to-do list, credits) and counts V1 and V2 clips apart.
- The `broll` skill; `data/official_channels.txt` (studios, streaming services, Indian labels, licensed clip
  channels; add your own).
- Tried on a public 5:37 Hinglish conversation (25 items): 12 placed, all from the right film or person; 5 likely
  matches wait in candidates.otio; 8 not found, each with its reason. The judges use about 6k tokens per item.
- Not built yet: inserts (a film clip with its own sound between two of your lines) and "eyes closed" in the face
  check.
- Tests: 72 fast tests and the two start-to-end tests.

## 0.2.0 (2026-11-24): Phase 2, the style card
EditKaro measures how the channels you like edit their videos, so later phases edit yours that way.

- **style** (`python run.py style <niche>`): reference channels you confirmed (`--add`), their latest long videos
  (`--list`, no Shorts or live streams), small 480p downloads one at a time, then per video: the words (the same
  speech models as Phase 1, in their own process so the graphics card is freed), every cut (PySceneDetect's
  adaptive detector), three frames per shot, the faces and which face is the host (YuNet + SFace fingerprints:
  the person seen across the whole video), still picture or moving footage (the picture compared once its zoom
  and pan are taken out), a first sort of each other shot (SigLIP 2 base in ONNX, no PyTorch), text on screen
  (RapidOCR, English), slow zooms and punch-ins, and the sound: music under the voice and its level (YAMNet).
  Sound effects under a voice can't be heard by YAMNet (tested), so with `"separate_voice": true` the voice is
  split off first (Demucs in ONNX) and effects are found in the rest; it needs about 9 GB of free memory, so it is
  off by default and the card then says effects weren't measured. Claude's packet: one short line per shot plus contact sheets (30 shots each; sure host shots counted,
  not shown).
- **The `editkaro-style-analyst` helper** (one per video) corrects the first sort, names the word that started
  each B-roll, the intro's end, and the habits it sees (`labels.json`).
- **The card** (`--card`): every number as a target and a range (each channel counting equally), per channel
  too, in `style.json` and in plain words in `style.md`; the downloaded videos are deleted; `--override` (your
  change, with your reason, the measured value kept), `--confirm`, `--show`, `--redo`.
- The `style-card` skill; `docs/test.md` (what you test before the first stable release, marked Claude tested /
  quick look / you must test).
- New packages: opencv-python, scenedetect, Pillow, tokenizers, demucs-onnx, rapidocr (installed without its own
  copy of OpenCV). The models (about 750 MB) download on first use.
- Tests: 58 fast tests and two start-to-end tests (Phase 1's tiny video; Phase 2's drawn "channel videos").

## 0.1.0 (2026-11-17): Phase 1, the clean cut
The first version: a raw talking-head recording in, a clean first cut and a DaVinci Resolve timeline out.

- **ingest**: one or several files in recording order (one continuous "recording time"); variable
  frame rate check; a separate microphone track used for the words; 16 kHz sound for transcription.
- **transcribe**: copied from ClipKaro (Hinglish model on NVIDIA, large-v3-turbo otherwise; long audio
  in pieces; repairs); stutters kept (up to 5 repeats); every word knows its file; Hindi, Hinglish and
  English only; an optional "verbatim" prompt (off until measured). Sound events with YAMNet: claps,
  coughs, laughter, noises, music.
- **takes**: retakes (also whole passages said again), restarts, stutters, cut-off words, retake cues
  (`data/retake_cues.txt`, extendable), claps, unclear mumbles, setup chatter at the ends; words
  compared by sound across Devanagari and Roman spellings; facts per take (complete, louder, cue,
  cough); a hint per group; long lists split into parts for helper agents.
- **cut**: checks Claude's cut.json (every group decided, no contradictions, the "said once"
  protection) and builds the clean timeline: whole words, 0.25 s / 0.15 s of air at cuts, pauses over
  0.6 s shortened, um/uh cut, dead air at the ends, every edge on the frame grid, sound fades at every
  join, coloured markers, numbered removals; `review.md`.
- **render**: clean.mp4 at the recording's size and frame rate, -14 LUFS, frame-exact in chunks
  (memory stays small), optional jump zoom (on: the owner's choice).
- **export**: timeline.otio (markers with colours and notes, file:/// paths), timeline.xml (FCP 7,
  written directly), removed.otio, edit copies for Resolve on Linux (DNxHR SQ by default; six formats;
  size measured and shown first; kept-parts-only option).
- **keep / remove**, **qa** (cut words, clicks, lengths, loudness, black frames, the Resolve files),
  **find**, **fixword**, **gpu**, **test** (47 fast tests + a start-to-end test).
- The `edit-video` skill, its decision rules, and the `editkaro-take-decider` helper agent.
- Docs for all five phases.
