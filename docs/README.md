# EditKaro docs

EditKaro edits your raw talking-head recording into a clean first cut, then hands it to DaVinci
Resolve, where you finish it. Start with the page that fits you.

## If you make the videos (the owner)
| Page | What it holds |
|---|---|
| [../BE-SMART-USER.md](../BE-SMART-USER.md) | **Use it smartly:** record so the edit is easy, the right request for each video, **what is on by itself and what you ask for**, what to type, saving your Claude plan, disk and memory |
| [code-tab.md](code-tab.md) | **No terminal, no code editor:** EditKaro in the Claude app's Code tab, one page from installing the app to your first edit |
| [setup-guide.pdf](setup-guide.pdf) | **The same setup as a PDF to send to someone:** 2 pages to read or print, with what it costs and what to do when something goes wrong |
| [user-guide.md](user-guide.md) | **Start here: the best way to use EditKaro.** Step by step from your raw footage to Resolve, your export and the clean-up; what to say; keeping your disk and memory safe |
| [vision.md](vision.md) | What EditKaro does and doesn't do, and what "good" looks like |
| [library.md](library.md) | **The B-roll library on one page:** a picture of how it works, the shelves, which clip wins, what you can say |
| [your-voice.md](your-voice.md) | **Your own voice, once:** the 11 lines to read into your phone, what happens then, and how to take it back |
| [resolve.md](resolve.md) | DaVinci Resolve for beginners: installing it, opening EditKaro's timeline, markers, fixing a cut, adding a GIF, rendering for YouTube |
| [usage.md](usage.md) | Every command and setting, and what to say to Claude ("edit this video", "keep #12") |
| [installation.md](installation.md) | Setting EditKaro up: Windows first, then macOS and Linux; moving to a new computer |
| [requirements.md](requirements.md) | What computer you need, **part by part** (what each feature needs, and what happens without it): graphics card, memory, disk space, how long each step takes |
| [glossary.md](glossary.md) | Editing words explained: B-roll, jump cut, marker, edit copy, LUFS ... |
| [roadmap.md](roadmap.md) | The five phases, the next versions, what is done, what waits on you |
| [future-enhancements.md](future-enhancements.md) | Ideas for later (avatar videos and voice cloning, made B-roll and music, voice cleanup ...), each with how we could do it |
| [test.md](test.md) | **What you test on your first videos**, phase by phase (marked: Claude tested / quick look / you must test); what the Windows check proved |
| [decisions.md](decisions.md) | Your decisions, dated, and the open questions |
| [assets-and-copyright.md](assets-and-copyright.md) | Where movie clips and pictures come from (Phase 3), what is free to use, Content ID |
| [editors.md](editors.md) | DaVinci Resolve vs CapCut vs Kdenlive, and why Resolve |

## How it is built (for Claude, other AI helpers, and anyone reading the code)
| Page | What it holds |
|---|---|
| [architecture.md](architecture.md) | The pipeline, every file format (timeline.json in full), the code map, what came from ClipKaro, the design rules |
| [phase-1-clean-cut.md](phase-1-clean-cut.md) | The full Phase 1 spec, as built (status: built) |
| [phase-2-style-card.md](phase-2-style-card.md) | Phase 2: learning a style from reference channels (built 2026-11-24) |
| [phase-3-broll.md](phase-3-broll.md) | Phase 3: B-roll, movie clips, GIF slots (built) |
| [knowledge/](knowledge/README.md) | EditKaro's editing knowledge: cutting, each kind of video, picture, sound (researched, with sources) |
| [phase-4-polish.md](phase-4-polish.md) | Phase 4: zooms, sound effects, music, text (built) |
| [phase-5-review-studio.md](phase-5-review-studio.md) | Phase 5: the review page, and learning from your corrections (built) |
| [ideas-from-ai-editor-guide.md](ideas-from-ai-editor-guide.md) | What we took from an AI-editing guide (and what not, and why); the build order of 0.6.0-0.9.0 |
| [ideas-from-ai-editor-guide-2.md](ideas-from-ai-editor-guide-2.md) | A second guide (13 Dec 2026): what EditKaro already does, what is worth taking (motion graphics, brand colours, learning from your Resolve edit ...), what not |
| [research.md](research.md) | What was looked up (Resolve, timeline formats, libraries, speech models), with sources and dates |

The project's own rules for Claude are in [../CLAUDE.md](../CLAUDE.md); for other AI helpers in
[../AGENTS.md](../AGENTS.md).
