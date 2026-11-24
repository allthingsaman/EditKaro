# Changelog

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
