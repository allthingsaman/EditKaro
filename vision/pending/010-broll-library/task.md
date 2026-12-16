# 010: A B-roll library that remembers

- **Status:** approved (phases 1-4; phase 5 waits for its own yes)
- **Kind:** default (for every creator)
- **Asked:** 2026-12-16, your message "Persistent B-roll library, research history & intelligent footage reuse"
  (parts 18-30, and "Part 11: required technical design and planning")
- **Approved:** 2026-12-16, "yes, approve 010 phases 1 to 4". Phase 5 (the meaning model, a download) is not
  approved yet: ask him before building it.
- **Spec:** [spec.md](spec.md)

## What you want
"I want EditKaro to develop a long-term memory of the visual research it performs." And, to be clear (16 Dec): "I am
not saying to keep every video on local, but I am saying that you should keep everything about that video on local,
which we have used in previous video and we will use ... the video and the vibe and everything about that", so that a
new video first looks in this record. The videos themselves may be deleted; what was learned about them stays. In
short:
- **Kept for every later video.** Everything the research finds is kept on this computer: a source video, a GIF or a
  picture, and every good moment inside it (start, end, who, what happens, the mood, why it was useful).
- **The library first.** Before searching the internet, EditKaro asks: "Have I already researched this person, film or
  kind of footage?" It reuses what fits, and searches only for what is missing.
- **A shortcut, not a replacement** (16 Dec): "I am developing this B-roll library ... not to replace the B-roll search
  we do on YouTube ... so we don't have to search the whole thing again. We exactly know which video to download if
  the same situation occurs again." For every place, in this order:
  1. the library: when the judge finds the best fit there, no internet search for that place;
  2. the internet search, as today: when the library has nothing good (or the judge turns its moments down);
  3. you: when the internet has nothing good either, EditKaro tells you (the purple "still needed" card and the
     to-do list, as today), and you give the links or the files. What you give is kept in the library too, so the
     next video knows it.
- **It must fit, not just show the right person.** A moment is reused only when it fits the new line and the video's
  mood. A sad Sita scene is not used where you joke about her. The library suggests; the planner and the judge still
  decide.
- **Search by meaning, not only by name.** "A sweet moment between Ram and Sita" finds moments described as smiling,
  together, romantic.
- **Research is never lost.**
  - A deleted file keeps its record, and EditKaro fetches it again when it is needed (the five cases A-E in your
    message).
  - A video gone from the internet is marked gone. Its record stays, and EditKaro finds another.
  - Deleting a project never deletes what other projects use.
- **Downloaded once.** The same video, found by two searches or two projects, is downloaded once and shared.
- **Each video keeps its own story.** Which moment it used, where, under which line, why, and whether you kept it,
  changed it, or the critic flagged it. One "no" is never a rule for every video.
- **You control the space.** See what takes the most room, and delete big files while the research stays.
- "The user's research effort should compound over time rather than being wasted after every export."

(Your message's examples used the people of your test video. Here they are made-up Ramayan ones, like every example in
`vision/`.)

## Why
- **The B-roll research is the slowest part of a full edit.** On the test video: about 4 hours of search, plus 1 h 26
  min of searching again.
- **EditKaro already keeps a shared library** (`~/.cache/editkaro/assets`). Today it holds 771 sources (3.5 GB), with
  2,666 described moments from 50 videos, used 2,075 times in 4 projects. But it forgets too easily:
  - **A moment is found again only while its small copy is on disk.** Delete the file, and the research behind it is
    no longer used.
  - **Cleaning deletes the research.** Cleaning the library, or cleaning up a project after export, deletes the
    record too, not only the file.
  - **The researchers' work stays in one project.** What they find for a person (the best films, the links, the
    searches) stays inside that project, and the next video starts from zero.
  - **A use remembers very little:** only the project and the place's number. Not the line, the why, or whether you
    kept it.
  - **All of it is one file**, rewritten on every change (652 KB now). It gets slower as it grows, and two downloads at
    once can lose a change.

## Done when
1. `python run.py library` shows the library:
   - its sources, moments, people and films;
   - the space it takes;
   - what is missing from disk, and what is gone from the internet.
2. **The library first.** On a copy of the test video's B-roll plan, a second research run finds candidates in the
   library for most places, and plans web searches only for the rest. Before and after counts go in "Result". This
   check uses no downloads.
3. **Nothing is lost when files are deleted.** Delete the small copies, the pieces, or the whole downloads folder,
   and no research is lost:
   - `library --check` lists what is missing;
   - the next edit fetches it again, and checks that it is the same video;
   - cases A-E are tested.
4. **A gone video.** A video made private or removed is marked gone, its record stays, and the search finds a
   replacement.
5. **No double downloads.** The same YouTube video, found twice, is downloaded once.
6. **Each project's history.** Its uses show where each moment went, under which line, why it was chosen, and what
   happened to it (kept, changed by you, flagged by the critic, still in your final edit).
7. `python run.py test --full` passes. New tests use made-up Ramayan examples.

## The way back
- **Research as before:** settings `"library_first": false` makes the research ignore the library, as it does today.
- **The old index file:** it is kept exactly as it was on the day of the move, and `library --to-json` writes a
  current one.

## Not in this task
- **Search by meaning with a downloaded model** is phase 5, with its own yes: about 50-200 MB once, the same model
  that would catch fumble C9 in task 001. Words, other spellings and a list of related words come first.
- **Your own recordings** never go in the library (as today). Your own files in `mine/` stay with their project.
- **Sharing the library** between computers or creators, or keeping it in the cloud.
- **The speed ideas of task 009** (separate, each with its own yes).

## Result
- **Phase 1, the database (16 Dec 2026, commit 2193aaa and the docs after it):** `~/.cache/editkaro/library.db`
  holds every source's record, its map, its shots and its uses; `python run.py library` shows it. Your library moved
  in by itself and was compared before it was kept: **771 sources, 2,666 moments in 50 maps, 327 shot lists, 168
  uses** (your 2,075 use records were 168 places, each `--place` had added them again); `index.json` is as it was
  (also `index-before-library.json`). On a copy of your JSON files the old code and the new gave **the same answers**
  everywhere (every record, map, shot list, the whole-source sheets, 58 names and 28 subjects of the test video's
  plan); a person's mapped sources are found in 0.2 s instead of 2.8. A clean-up now deletes files only. Different
  from the plan: spec.md, "Changes while building", phase 1 (one incident there: the tests of another window moved
  your library early; undone, then done on purpose). `python run.py test --full` passes. Next: phase 2 (files that
  come and go).
