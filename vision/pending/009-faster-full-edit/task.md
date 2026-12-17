# 009: A faster full edit

- **Status:** approved (ideas 1, 2, 3, 4, 6), to be built; idea 5 dropped. Plan updated 17 Dec 2026 for what 010, 011
  and 012 built.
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
