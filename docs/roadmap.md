# Roadmap

Five phases, built in this order. **How we build since 24 November 2026 (your decision):** Claude builds each
phase in turn and tests it itself on public videos (and re-tests the earlier phases); what only you can check
goes into [test.md](test.md); you test it with your own raw videos. **1.0.0, the first stable version, is out
(11 December 2026, your ask; Windows is your computer now):** the open boxes in test.md are the checks for your first
videos there. **1.2.0, the second stable version (12 December 2026):** your first full edit on Windows (doom-team),
seven looks in Resolve, and what they taught as rules and logic (CHANGELOG).

| Phase | What | Status (2026-11-25) |
|---|---|---|
| 1 | **Clean cut** and the export to DaVinci Resolve | **built** (2026-11-17); tested on made-up video and your voice sample |
| 2 | **Style card**: how three Hindi movie-review channels edit | **built** (2026-11-24); measured on 6 of their videos |
| 3 | **B-roll**: movie clips, pictures, GIF slots, covering weak face moments | **built** (2026-11-24); tried on a public 5:37 Hinglish conversation ([phase-3-broll.md](phase-3-broll.md)) |
| 4 | **Polish**: zooms, sound effects, music, text, picture motion, matched to the style card, built in DaVinci Resolve | **built** (2026-11-24); tried on the same conversation; the one-click build in Resolve ([phase-4-polish.md](phase-4-polish.md)) |
| 5 | **Review studio** and learning from your corrections | **built** (2026-11-24); tried through the real server ([phase-5-review-studio.md](phase-5-review-studio.md)) |

## What is done
- **Phase 1:** `ingest`, `transcribe`, `takes`, `cut` (and `--check`), `render`, `export` (with edit copies),
  `keep`, `remove`, `qa`, `find`, `fixword`, `gpu`, `test` ([usage.md](usage.md)); the `edit-video` skill and a
  helper for long footage. Tried on your Hinglish voice sample with a retake spliced in.
- **Phase 2:** `style` ([usage.md](usage.md)); the `style-card` skill and the `editkaro-style-analyst` helper. The
  card for movie reviews: `styles/movie-review/style.md`.
- **Phase 3:** `broll` ([usage.md](usage.md)); the `broll` skill, the `editkaro-broll-planner` and
  `editkaro-asset-judge` helpers; `preview.mp4`, `todo.md`, `credits.md`, `resolve/candidates.otio`. Not built yet:
  inserts (a film clip with its own sound between two lines) and "eyes closed" in the face check.
- **Phase 4:** `polish` ([usage.md](usage.md)); the `polish` skill; `preview.mp4` with everything, `style-check.txt`,
  `resolve/edit.json` and the one-click script (Workspace > Scripts > EditKaro). Not built yet: split screens, the
  pop animation on text, voice cleanup (optional).
- **Phase 5:** `studio` ([usage.md](usage.md)); the `studio` skill; the page in `web/studio/`; `rules.md` and the
  learning round; blind A/B tests; the hand-off to ClipKaro. YouTube retention came later, on the watch page (SH-004, 31 Dec 2026).

- **0.5.1:** the editing playbook and the kind of video ([knowledge/](knowledge/README.md)).
- **0.6.0:** sound effects that never swallow a word (and the final loudness in one step), your own files placed by
  themselves (`mine/`), edit instructions you say while recording, a prompt for an AI video tool in `todo.md`, your
  brand fonts.

- **0.7.0:** the storyboard: three directions and three openings to choose from (as recorded, a stronger start, a
  cold open), and a page with a still of every beat to approve before the long render.

- **0.8.0:** checking the finished file (every join heard again, picture-sound sync, the voice's level where takes
  meet), captions (`.srt` always; burned in for vertical videos or when asked), pop-ups that slide and fade in.

- **0.9.0:** vertical videos (pop-ups in the apps' clear area, landscape clips as a band away from the face, captions
  burned in, the short-form rules), contact sheets of the footage for vlogs, tutorials, games and documentaries, HDR
  noticed at ingest, built-in sound effects, a style card from a channel's most-viewed videos.

Every idea from the guide that the owner said yes to is now built. **1.0.0 (11 Dec 2026)**, the first stable version:
checked on a real Windows computer on every change, plus brands, starter sound effects, the caption check and Hinglish
caption spelling, YouTube's sign-in check and private settings, borrowed from ClipKaro ([CHANGELOG](../CHANGELOG.md)).

**1.1.0-1.2.0 (12 Dec 2026):** your seven looks at the first full edit, built in for every creator (1.2.0, the second
stable version). **1.3.0-1.6.0 (13 Dec), the editor that understands:** it looks at you line by line and shows a plan
for your yes, a fresh critic checks the edit before you, researchers look for clips the way you do, and code watches
your hands and face.

**2.0.0 (14 Dec 2026), equipped before the test** ([ideas-from-ai-editor-guide-2.md](ideas-from-ai-editor-guide-2.md),
section 4): your brand colours, moving graphics (12 kinds, words behind your head among them), fewer and better sound
effects, the critic's score with your 9.5 rule, learning from your own changes in Resolve, and a reference clip to
copy from. Then the test: a video edited again from scratch in a fresh window and compared with your own edit; your
changes on it become rules.

**2.1.0 (17 Dec 2026), the fourth stable version: you see the edit before it is made.** The test (15 Dec) and your
review of it as eight tasks (001-008); the storyboard before B-roll; the B-roll library that remembers, is asked
first and finds by meaning (010); learning from every video and smarter searches (011); GIFs and clips beyond YouTube
(012); a faster full edit (009); a README you can see (013). Every task with its result: [Vishwakarma-HQ](https://github.com/allthingsaman/Vishwakarma-HQ/tree/main/EditKaro) (EK-001 to EK-014).

**2.2.0 (24 Dec 2026), the fifth stable version: a faster edit, and your film review as defaults.** Six tasks from your full edit of a film
review: the graphics card and steps side by side (EK-016), a B-roll search that keeps going when YouTube refuses (EK-017), the
library's best quality and the right person (EK-018), your picture and word rules (EK-019), 16 fixes (EK-020) and story order, only when you
ask (EK-021).

**2.3.0 (26 Dec 2026), the sixth stable version and the first big release: every kind of video.** Ten tasks: the blur only after your yes, with a
better model (EK-022); the library sorted like shelves, with newer and clearer clips (EK-023, EK-024); proof cards (EK-025); the sample and the
one-page guide without a terminal (EK-026); "make it 10 minutes" (EK-027); gaming (EK-028) and whole live streams (EK-030); tutorials and podcasts
from two recordings (EK-029); the fixes from your review (EK-031). And the demo video.

**2.4.0 (28 Dec 2026), the seventh stable version: autopilot, videos made to laugh at, documentaries.** Eleven tasks: a documentary from a voice alone, with maps (EK-032); words that
were hard to hear, asked once (EK-033); a whole stream read in a third of the time (EK-034); learning who you want on screen (EK-035); two recordings in several
parts (EK-036); a style card for gaming (EK-037); every make of graphics card (EK-038); the fun in a gaming video (EK-040), stream videos made to entertain, with a library of memes, sounds
and music (EK-041); autopilot (EK-042); the text animations creators use (EK-043). Next: more of the owner's streams, the first raw video on autopilot, his changes in Resolve as rules. On hold: a desktop
app (EK-039).

**2.5.0 (28 Dec 2026), the eighth stable version: the watch page** (EK-044). A video made on autopilot ends on a page: the video with an editor's keys, a button for every place to look at, the storyboard with a box under
every picture, and one button that sends all of it to Claude. The same day as 2.4.0, from your first look at eight finished videos.

**After 2.5.0 (29 Dec 2026 to 1 Jan 2027), ready on `develop` and not released yet.** One release will hold all of it: a gaming library that comes with the first gaming video (EK-049); jokes that stay current (EK-045); more than one video from a
stream, when it is really there (EK-046); good gameplay found by itself (EK-051); three modes for how much work goes into a video (EK-048); lines spoken in your own voice (EK-047, first part); a stream's opening and jokes that a stranger understands (EK-052);
what your viewers did, laid over your edit (SH-004); and the small faults found while editing your streams.

## Next versions
From the AI-editing guide's good ideas, built EditKaro's way ([ideas-from-ai-editor-guide.md](ideas-from-ai-editor-guide.md)),
most valuable first, each as its own version with tests and docs:

| Version | What |
|---|---|
| 0.7.0 ✅ | **The storyboard before rendering:** three directions and three hooks to choose from, then a page in the studio with a still per beat; approve or change beats; the long render only after your yes |
| 0.8.0 ✅ | **Checking the finished file:** every join heard again by the speech model, picture and sound in sync (`qa --listen`), the voice's level where takes meet (every `qa`). **Captions:** an `.srt` always, burned in for vertical videos or when asked. **Pop-ups that slide and fade in** (the preview). *Left for later:* a check of the frames around each cut, a single score, and Resolve's own animated titles through the one-click script (they need testing inside Resolve first) |
| 0.9.0 ✅ | **Vertical videos** (the apps' clear area for pop-ups, landscape clips as a band away from the face, captions burned in, the playbook's short-form rules; split-screen and face-bubble layouts left for later); **contact sheets of the footage** for vlogs, tutorials, games, documentaries and explainers (`look`), and HDR noticed at ingest (Log can't be told from the file); **built-in sound effects** made by code; a style card from a channel's **most-viewed** videos (`style --list --best`) |

Ideas for after that (avatar videos and voice cloning, made B-roll and music, voice cleanup, fixing bad picture ...):
[future-enhancements.md](future-enhancements.md).

## What waits on you
1. **The checks only you can do:** the open boxes in [test.md](test.md).
2. **Your voice:** the 11 lines of [your-voice.md](your-voice.md), once.
3. **The next raw video of you talking:** the first one on autopilot, measured from start to end.

## Claude usage per phase (rough, per hour of footage)
These are early guesses of the content alone. What whole edits really used, measured in December 2026, is much more:
[BE-SMART-USER.md](../BE-SMART-USER.md#what-an-edit-really-uses-measured-on-real-videos-december-2026).

| Phase | Tokens | How it stays low |
|---|---|---|
| 1 Clean cut | about 20-35k (to be measured on your footage) | Claude reads only `takes.txt` (the likely mistakes with one line of context), not the transcript; long footage is split into parts for helper agents |
| 2 Style card | about 80-100k per hour of reference video, once per channel set (not per video) | contact sheets (30 thumbnails in one image) instead of video; numbers measured by code |
| 3 B-roll | **measured on the trial: about 6k per B-roll item for the judges** (25 items in 5 minutes: 145-160k for two judges); a 20-minute review with 60-80 items: about 400-500k, plus the planner. The most of all phases | the plan reads the clean transcript once; the judge sees only contact sheets of the top candidates; strong official finds go on quick-check sheets (12 to a picture). To lower it later: fewer items per minute in the plan, more quick checks |
| 4 Polish | **on the trial: about 10k of reading and writing for a 5-minute video** (122 lines in, the plan out; real usage is a few times that, as ClipKaro measured); about 40k of it for 20 minutes | mostly code, from the style card; Claude marks emphasis and jokes |
| 5 Review studio | about 10-30k per review, shrinking as the rules learn | your clicks are applied by code; Claude only writes the rules in plain words |

Phase 1's figure is an estimate until the first real video; the measured number will be written here.
