# Changelog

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
  **find**, **fixword**, **gpu**, **test** (46 fast tests + a start-to-end test).
- The `edit-video` skill, its decision rules, and the `editkaro-take-decider` helper agent.
- Docs for all five phases.
