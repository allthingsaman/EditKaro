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
| "Score out of 10, not before 9.7"; a separate critic | The blind critic (1.4.0): must / should / could; 2.0.0: a score out of 10 per area, fixed until 9.5, at most 3 rounds of fixes (section 4, step 6) |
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

## 4. Approved: what is built before the big test (2.0.0)

The owner approved the plan on 13 Dec 2026 ("yes, approved, start with the brand colours"), with his rule that an
edit scores itself and is fixed until it reaches 9.5, and without colour correction (his footage is well lit; "add
it" brings it back, about 2 hours). Built in this order, each part tested and in the CHANGELOG:

1. **Brand colours** (3 above): **done** (`python run.py colours`, docs/usage.md).
2. **The graphics engine, tried in Resolve first:** a subscribe button and a title card made as see-through clips
   and opened in DaVinci Resolve; he approves the look before the rest is built. If Resolve doesn't take them well,
   the graphics are drawn with EditKaro's own picture tools instead. **Done**: he approved the look on 13 Dec ("The
   movement is good ... no black boxes and it all plays smoothly"), with the title moved to the bottom left and a
   click heard on the subscribe button.
3. **Motion graphics** (1 above), about 10 kinds: subscribe / like / bell, a team or title card, "#1 Name", a number
   with a bar, a quote, a topic card that lasts the topic, an arrow, circle or underline, an emoji pop, a name tag, a
   divider. The reader marks the moments, Claude picks the kind and the words, ready templates draw them in the
   brand's colours and fonts; their own track in Resolve, a sound on each, off his face, checked on the storyboard and
   by the critic. **Built**: eleven kinds on V6 "Graphics" (`docs/phase-4-polish.md` 3.18).
4. **Words behind the head** (2 above), with the outline the background blur already makes. **Built**: the
   `behind` graphic (the twelfth kind), his outline cut out of the words picture by picture, about 1.5-2 minutes a
   moment at 4K.
5. **Sound and knowledge** (7 above): "drop then hit", a repeated sound varied, a cap on hits a minute, the motion and
   beat numbers in the playbook, a note when about 45 s pass with no visual change, and the plan asks once in which
   language the on-screen text is. **Built**: `docs/phase-4-polish.md` 3.19, the playbook's rules 36-41 (and a fix:
   music starting after 0:00 had played from 0:00).
6. **The score and the 9.5 rule** (6 above, his rule): code measures the facts, a fresh critic looks at the pictures
   (a second one must agree on a "must"), and code adds it up into a score out of 10 per area (the cut, the sound,
   B-roll, the picture and graphics, the story and the opening, his rules); a "must" left caps it at 9.0. Under 9.5:
   fix what was listed and look again at the changed parts only, at most 3 rounds, then stop with the honest score
   and what needs him. Settings `"min_score": 9.5`, `"max_fix_rounds": 3`; posting warns (never blocks) under 9.5.
   **Built**: `critic` (`docs/usage.md`, "The score and your 9.5 rule"; why each number: `docs/research.md` section
   27), with four new facts from code (a cut inside a word, a busy minute of sounds, the music under his voice, 45 s
   with nothing new) and two new kinds for the critic (a retake left in, a slow start).
7. **Learning from his finished edit in Resolve** (4 above): the button saves his "v1" timeline; `learn` compares it
   with EditKaro's "v0" and offers the patterns as rules, each with his yes. Tested on the test video, but rules
   learned from it are kept aside until after the test. **Built**: a second script next to the button, "EditKaro
   save my edit" (the button itself would make new timelines on a second click), and `learn` (`docs/usage.md`,
   "learn"; why this way: `docs/research.md` section 28). Settings `"learn": false`: no reminders. **Not run on the
   test video** (the owner, 13 Dec): his changes to the earlier doom-team edit are not a reference to learn from.
   EditKaro learns from his later edits instead (what he asks for while an edit is made, and his own changes in
   Resolve), first from the test's new edit, where only real patterns count and small changes are left alone.
8. **A reference clip with notes** (5 above), through Gemini. **Built**: `refclip` (`docs/usage.md`, "refclip"; why
   this way: `docs/research.md` section 29): only the stretch downloaded, measured by code, watched by Gemini as a small
   file (up to 4 pictures a second), never his own videos; the plan says what it copies, polish and the B-roll planner
   follow it, `colours --pick reference` on his word. Off: no reference, nothing changes; "no Gemini": code and
   Claude's look. Tried on a public tutorial's 35 s opening: Gemini's seconds for its cards, its words and its light
   flashes matched the pictures within a second.
9. Tests and docs; then the big test in a fresh window; then version 2.0.0 (the owner, 13 Dec: the next stable
   version is 2.0, after every phase and the test). **Tests and docs done** (14 Dec): `install.py` sets up the
   graphics engine, "no motion graphics" switches the graphics off, a docs test keeps settings, commands and test
   files in step, and `docs/test.md` lists what to look at in the big test. **2.0.0 released on 14 Dec** (the owner's
   ask: merged into `main` and tagged before the big test, which comes next).

Each new thing can be switched off: "no motion graphics" for one video, settings for all.
