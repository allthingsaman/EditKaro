# Roadmap

Five phases, built in this order, one at a time. Each phase is finished (tested, documented,
committed, tried on your real footage) before the next one starts.

| Phase | What | Time to build | Status (2026-11-17) |
|---|---|---|---|
| 1 | **Clean cut** and the export to DaVinci Resolve | 1 session | **built and tested on made-up video and your voice sample; waiting for your Ramayana footage** |
| 2 | **Style card**: how PJ Explained, BNF TV and Comicverse edit | about 3-5 days | planned ([phase-2-style-card.md](phase-2-style-card.md)) |
| 3 | **B-roll**: movie clips, pictures, GIF slots, covering weak face moments | about 1-2 weeks (the hardest) | planned ([phase-3-broll.md](phase-3-broll.md)) |
| 4 | **Polish**: zooms, sound effects, music, text, picture motion, matched to the style card | about 1 week | planned ([phase-4-polish.md](phase-4-polish.md)) |
| 5 | **Review studio** and learning from your corrections | about 1 week | planned ([phase-5-review-studio.md](phase-5-review-studio.md)) |

## Phase 1: what is done
- Commands: `ingest`, `transcribe`, `takes`, `cut` (and `--check`), `render`, `export` (with edit copies),
  `keep`, `remove`, `qa`, `find`, `fixword`, `gpu`, `test` ([usage.md](usage.md)).
- The `edit-video` skill that Claude follows, its decision rules, and a helper agent for long footage.
- 46 fast tests and one start-to-end test pass (`python run.py test --full`).
- Tried on your Hinglish voice sample (2:36) with one retake spliced in: the retake was found and
  removed, plus one real tiny stumble that was rightly kept; clean.mp4, the Resolve files and edit
  copies were made, and the quality check passed. GPU transcription took 40 seconds.

## Phase 1: what is waiting on you
1. **The path of your raw Ramayana footage.** Then Claude runs it start to end (one heavy step at a
   time) and shows you `review.md`, `clean.mp4` and how to open the timeline in Resolve.
2. **Installing DaVinci Resolve on Fedora** (the commands are in [resolve.md](resolve.md); they need
   `sudo`, so you run them).
3. **Checking by hand** (EditKaro can't do these for you):
   - importing `resolve/timeline.otio` into Resolve on Fedora: are the clips online, are the markers
     coloured with their notes?
   - the unsure cuts listed first in `review.md`;
   - the edit-copy quality (DNxHR SQ) on your screen, and whether Resolve plays smoothly on 14 GB.

## Phase 2 starts when
Phase 1 has run on your real footage and you are happy with the clean cut, and you have confirmed
the three reference channels.

## Claude usage per phase (rough, per hour of footage)
| Phase | Tokens | How it stays low |
|---|---|---|
| 1 Clean cut | about 20-35k (to be measured on your footage) | Claude reads only `takes.txt` (the likely mistakes with one line of context), not the transcript; long footage is split into parts for helper agents |
| 2 Style card | about 80-100k per hour of reference video, once per channel set (not per video) | contact sheets (30 thumbnails in one image) instead of video; numbers measured by code |
| 3 B-roll | about 100-200k (the most) | the plan reads the clean transcript once; the judge sees only contact sheets of the top candidates |
| 4 Polish | about 40-50k | mostly code, from the style card; Claude marks emphasis and jokes |
| 5 Review studio | about 10-30k per review, shrinking as the rules learn | your clicks are applied by code; Claude only writes the rules in plain words |

Phase 1's figure is an estimate until the first real video; the measured number will be written here.
