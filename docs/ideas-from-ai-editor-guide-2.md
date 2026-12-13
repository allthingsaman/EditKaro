# Ideas from a second AI video-editing guide (evaluated 13 Dec 2026)

**What this is:** a creator's 20-minute Hindi tutorial (December 2026) and its 7-page guide, on making Claude Code a
video editor: a folder with raw footage, references and output; six open-source skills (transcription, cutting, an
editing-rules kit, an HTML-to-video motion-graphics engine, video effects, sound effects) plus ffmpeg; a rule book
(CLAUDE.md); one long prompt ("ask me clarifying questions", "write the whole plan", "score yourself out of 10 and
don't come back before 9.7"). He edited a 16:44 video with it: 126 graphics, 763 sound effects, about 4 hours, 13
messages. The owner asked (13 Dec 2026) for everything worth learning from it before the big test (phase 5).
Gemini watched the video (the owner's keys); Claude read the guide and the six tools (read only, nothing run).
**Status:** the proposal in section 4 waits for the owner's yes (rule 2).

The earlier guide is in [ideas-from-ai-editor-guide.md](ideas-from-ai-editor-guide.md).

## 1. What EditKaro already does (often more)

| In the guide | EditKaro |
|---|---|
| A human cuts the retakes first (55 min to 16:44; "10 %" of the work) | The clean cut is EditKaro's own first step, Hinglish included |
| Clarifying questions before the edit (his were: the parts already edited, export size, paid AI shots, the language of on-screen text) | The plan before the edit: what it understood, the opening, "I'm not sure about" with a guess beside each |
| A storyboard and a plan before editing | The plan (1.3.0) and the storyboard of stills before Resolve (0.7.0) |
| "Score out of 10, not before 9.7"; a separate critic | The blind critic (1.4.0): must / should / could, at most 2 rounds of fixes (no score yet: section 2) |
| A QA report (format, sync, black frames, loudness) | `qa`, `qa --listen` (every join heard again), `final` (length, loudness, peaks, black) |
| Rule book: colours, fonts, never-do rules; "after each mistake, a new rule" | `CLAUDE.local.md` (his preferences), `rules.md` (learned), the playbook, brands (logo, fonts); no brand colours yet |
| His own B-roll folder, then paid AI-made shots | Real footage found online (researchers, judges, Gemini maps), his `mine/` files; prompts for AI tools in `todo.md` |
| Music swapped by hand for licensed tracks | His own music folder only |
| The human's last 30 %: took text off the face, removed repeated cards, added zooms on jokes, muted grating sounds | Already rules: nothing over the face, titles only with their footage, punch-ins on punchlines, few sounds (never the same file twice in a row), the critic checks it |
| Loudness -14 LUFS, true peak, two-pass | Yes (`render`, `final`) |

## 2. What is new and worth taking

1. **Motion graphics** (the owner asked for them the same day: a call to like the video with a button rising from the
   bottom, a team's name with a graphic). A spoken intent maps to a graphic: a call to like or subscribe, a team or
   segment title, a list number, a number or stat (with a bar or ring, never a pie), a short quote, a thesis or topic
   card that lasts the whole topic, an arrow or circle on something shown, an emoji pop. Each is a short see-through
   clip on its own track in Resolve, in the brand's colours and fonts, off the face, readable in under a second.
   The engine the guide used turns small HTML pages into video (Apache 2.0, Node 22 or newer, a headless Chrome it
   downloads once; see-through ProRes 4444 or a picture sequence, which Resolve reads); about 1 s of rendering per
   second of graphic. Claude would only pick the moment, the kind and the words; ready templates do the drawing.
2. **Words behind the head** (a title behind him, he stays in front). EditKaro already cuts him out for the background
   blur; the same outline puts the words behind him. (The guide's own version of this effect is non-commercial only:
   not used, not copied.)
3. **Brand colours:** 3-5 colours, each with a meaning (background, text, accent), optionally taken from his own room
   (the guide's lesson); motion graphics and pop-ups use them.
4. **Learning from his finished edit in Resolve.** He finishes every edit in Resolve ("v1 my edit"); EditKaro learns
   today only from the review studio. Comparing "v0 EditKaro" with his "v1" after an export (clips he deleted or
   swapped, zooms, text, sounds, music) and offering the patterns as rules is the shortest road to "after 2-3 videos
   it edits the way I want". Not in the guide (its human 30 % is never learned): an idea from it.
5. **A reference clip with notes** ("this video, 0:45-1:20: copy its motion graphics"): Gemini watches that stretch and
   writes what to copy (kinds of graphics, colours, sounds, pace) for the plan. The style card measures whole
   channels; this is one moment he points at.
6. **A score:** the critic's list turned into a score out of 10 (each must and should costs points), shown with the
   storyboard; fixes aim at no "must" and 9 or more.
7. **Knowledge for the playbook** (numbers from the tools read):
   - motion: entering eases out, leaving eases in; in about 0.4 s, out about 0.25 s; a stagger under 0.5 s in all;
     never one ease or direction everywhere; text at least 60 px from the edge;
   - beats: a graphic starts 0.2-0.6 s before its word; one card per topic, lasting the topic, rather than many
     flashes; on a long talking stretch, no more than about 30-45 s without any visual change;
   - sound: a hit about 80 ms before the picture changes, a whoosh 0.2-0.6 s before; "drop then hit" (the music dips
     for 0.15-0.5 s, then the hit) before a reveal, once or twice a video; designed hits about 2-3 a minute at most
     (a study of 39 motion videos: a median of 2.5 a minute), each tied to something seen; a repeated sound varied
     slightly (pitch, level); public-domain (CC0) sound sources for starter sounds;
   - the language of on-screen text is a question the plan asks once (English, Hinglish in Roman letters, or Hindi).

## 3. Not taken, and why

- **45 sound effects a minute** (763 in 16 minutes): the human muted the grating ones afterwards; the sound tool the
  guide itself installs advises 2-5 designed sounds in a film and most cuts with none.
- **The whole video rendered with ffmpeg** and pasted into an editor afterwards: EditKaro builds the edit in Resolve,
  where every piece stays editable.
- **Paid AI-made B-roll** through connectors: later (`future-enhancements.md`, section 3); always asked first, with the
  cost.
- **A paid transcription service:** EditKaro's own transcription handles Hinglish, free.
- **Equation and diagram animations:** for technical explainers, not talking-head videos.
- **A cut-by-hand first step:** EditKaro makes the clean cut itself.

## 4. Proposed (waiting for the owner's yes)

Before the big test: 1 (with 2, 3 and a sound on each graphic), 6 and 7. After it: 4 (its first real use: what he
changes in the test's edit) and 5 (when he has a reference he likes). Each new thing can be switched off: "no motion
graphics" for one video, settings for all.
