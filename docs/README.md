# EditKaro docs

EditKaro edits your raw talking-head recording into a clean first cut, then hands it to DaVinci
Resolve, where you finish it. Start with the page that fits you.

## If you make the videos (the owner)
| Page | What it holds |
|---|---|
| [user-guide.md](user-guide.md) | **Start here.** Step by step, from your raw footage to Resolve, in plain words |
| [vision.md](vision.md) | What EditKaro does and doesn't do, and what "good" looks like |
| [resolve.md](resolve.md) | DaVinci Resolve for beginners: installing it, opening EditKaro's timeline, markers, fixing a cut, adding a GIF, rendering for YouTube |
| [usage.md](usage.md) | Every command and setting, and what to say to Claude ("edit this video", "keep #12") |
| [installation.md](installation.md) | Setting EditKaro up on Windows, macOS and Linux |
| [glossary.md](glossary.md) | Editing words explained: B-roll, jump cut, marker, edit copy, LUFS ... |
| [roadmap.md](roadmap.md) | The five phases, what is done, what waits on you |
| [test.md](test.md) | **What you test before the first stable release**, phase by phase (marked: Claude tested / quick look / you must test) |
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
| [research.md](research.md) | What was looked up (Resolve, timeline formats, libraries, speech models), with sources and dates |

The project's own rules for Claude are in [../CLAUDE.md](../CLAUDE.md); for other AI helpers in
[../AGENTS.md](../AGENTS.md).
