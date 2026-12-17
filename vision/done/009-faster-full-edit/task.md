# 009: A faster full edit

- **Status:** done (17 Dec 2026; ideas 1, 2, 3, 4 and 6; idea 5 dropped)
- **Kind:** proposed by Claude
- **Asked:** 2026-12-15, your question "why is it taking so much time?"
- **Approved:** 2026-12-17, "yes, approve 009 all ideas except the plain search first": ideas 1, 2, 3, 4 and 6.
  Idea 5 (a plain search first) is dropped.
- **Spec:** [spec.md](spec.md)

## What it would do
The same edit in less time and with less of your Claude plan. The test video's clock (14-15 Dec):
- transcription: 3 minutes;
- the B-roll search: about 4 hours, plus 1 h 26 min searching again;
- the critic: 55 minutes;
- every small change: often 30-60 minutes.

Since then, 010, 011 and 012 made part of this faster already: the library is asked first (a place it covers gets no
internet search, a person it covers gets no researcher), each place's search goes step by step and stops at the first
good one, and a search that failed before is skipped. What is left, idea by idea. Say yes to each one you want:

1. **Redo only what changed** (partly there). Already: the search skips places that didn't change, `broll --place`
   reuses clips already on this computer, the moving graphics are kept when unchanged, the critic looks again only at
   the pictures that changed. Left: measure the three steps a small change runs again (`broll --place`, `polish
   --build`, the storyboard) on a copy of the test video, and make only the slow one(s) redo just the changed beat.
   If the three take under 2 minutes together, this idea is dropped: the time went elsewhere.
2. **`export` and `qa` before the final storyboard,** so a problem they find is fixed before your yes, not after it.
3. **During an edit, fix only that video's files.** Your rules already wait for the wrap-up. Now code changes to
   EditKaro wait too: a note during the edit, the fix after it (unless the edit can't go on without it: then you're
   asked).
4. **Check the researchers' links at once.** Today each link is checked and its small copy downloaded one by one,
   during the search. New: right after the researchers, every link is checked together (4 at a time, no download, a
   second each). A dead link is dropped with the reason; a very long one (over an hour) is named. The library keeps
   what it learned, so no later video asks again.
5. **One plain YouTube search first, the researchers only where it finds nothing** (mostly done another way). The
   library first (010) and the search steps (011) already skip most of the extra searching. What's left would also
   skip the researchers for new people, and they are the ones who found your fan edits and best scenes. **Dropped**
   (17 Dec, your answer).
6. **Download 3 clips at a time** instead of one: the small copies for searching, the clips for the edit, and the
   other sites (GIFs, Dailymotion, the Internet Archive). When YouTube says "too many requests" or asks to sign in, it
   goes back to one at a time and waits.

## Why
Most of the day went to the B-roll search and to rebuilding everything for small changes. Your Claude plan is
limited, and a long session costs more than several short ones.

## Done when
For each idea you approve:
- **1:** the three steps timed before and after on a copy of the test video's files (no download, your edit
  untouched), the time saved in "Result"; or "dropped" with the times, when they were already quick.
- **2 and 3:** the skills say it (full-edit, storyboard, studio).
- **4 and 6:** timed before and after with a small download test of public clips (about 20 clips, a few hundred MB,
  only after your go-ahead in that window).
- `python run.py test --full` passes, with new tests for each idea.

## The way back
- 1: settings `"rebuild_all": true` (everything rebuilt, as today).
- 4: settings `"check_links": false` (links checked during the search, as today).
- 6: settings `"downloads_at_once": 1` (one at a time, as today).
- 2 and 3: skill text only; the commit can be undone.

## Not in this task
- Lower quality to save time: nothing here picks a worse clip or skips the critic.
- Searches on several sites at the same moment (only downloads run together here).

## Result

Built 17 Dec 2026 on `develop`, one commit per idea: idea 2 `d1220cd`, idea 3 `b321f36`, idea 6 `68d0e95`, idea 4
`caf5f0a`, idea 1 `4537565`. Idea 5 was dropped (your answer), nothing built for it.

- **2. The checks before you see it.** In a full edit, `export`, `qa`, `qa --listen` and the caption check now run
  before the final storyboard; a problem they find is fixed before the page reaches you. After your yes, `qa` runs
  again only if your answers changed the edit; "looks good" goes straight to Resolve. (The full-edit, storyboard and
  edit-video skills.)
- **3. Only this video's files during an edit.** A bug or a missing piece in EditKaro found while editing becomes a
  line in `output/<project>/later.md`, with one line to you; it is offered as a vision task at the wrap-up. Only when
  the edit can't go on does Claude ask "fix it now (about N minutes) or go around it?". (The full-edit, storyboard,
  edit-video and studio skills.)
- **6. 3 downloads at a time.** The search copies, the pieces for the edit, the GIFs and the other video sites are
  fetched 3 at a time just before each loop that used to fetch them one by one; the choices are the same as before.
  When YouTube says "too many requests" or asks for its sign-in check, everything goes back to one at a time and waits
  1, then 2, then 5 minutes. `"downloads_at_once": 1` = as before.
- **4. Your researchers' links checked at once.** Right after `broll --research --check`, every link is looked at, 4
  at a time, nothing downloaded: a link the site calls gone is dropped (kept under `"dropped_links"` with the site's
  words, and the library remembers it); a network error never drops one; a very long video is named. `"check_links":
  false` = as before.
- **1. Redo only what changed.** Measured on a copy of the test video's files (no download; your edit untouched; the
  copy deleted after). The second run, which is what a small change costs:

  | Step | Before | After |
  |---|---|---|
  | `broll --place` | 3.3 s | 3.3 s |
  | `polish --build` | 107.7 s | 3.0 s |
  | `storyboard` | 48.7 s | 48.5 s |
  | Together | 2 min 40 s | 55 s |

  Almost all of the build was the hand effects (hearts, love, heartbeat) drawn again every time. Now an effect and the
  held last frame are kept when nothing about them changed; changing one effect costs about 30 s. `"rebuild_all":
  true` = everything drawn again.
- **What came out different from the plan:** the slow part of the build was the effects, not the music bed the plan
  guessed; the storyboard was under a minute, so it was left as it is. The caption check moved before the storyboard
  too. Details: spec.md, "Changes while building".
- **The download timing of 4 and 6 (17 Dec, your go-ahead):** 20 short public clips (Blender Studio, NASA Goddard,
  ESA; 1-4 minutes each, 50 minutes in all), each run into its own empty temporary library (yours was not touched;
  all deleted after). About 300 MB downloaded in all.

  | What | Before | After |
  |---|---|---|
  | 6: the 20 small copies (146 MB) | 185 s (one at a time) | 36 s (3 at a time) |
  | 4: looking at 22 links (the 20 and 2 made-up ones) | 82 s (one at a time) | 24 s (4 at a time) |

  All 20 copies came in both times, and YouTube never asked to slow down. The 2 made-up links were dropped as "This
  video is unavailable" both times. The copies came in 5 times faster, more than 3 at a time alone explains: part of it
  may be the internet being quicker during the second run (it ran right after the first), so count on about 3 times
  faster.
- Tests: `tests/test_faster_edit.py` (30 tests) and the end-to-end test (a polish build twice). `python run.py test
  --full`: 965 tests OK (17 Dec).
