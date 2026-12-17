# 010: A B-roll library that remembers

- **Status:** done (17 Dec 2026): all five phases; phase 5 (search by meaning) kept, on by default
- **Kind:** default (for every creator)
- **Asked:** 2026-12-16, your message "Persistent B-roll library, research history & intelligent footage reuse"
  (parts 18-30, and "Part 11: required technical design and planning")
- **Approved:** 2026-12-16, "yes, approve 010 phases 1 to 4". Phase 5: 2026-12-17, "approve the model download"
  (the meaning model, about 50-200 MB once; it also knows other Indian languages, so it needed his yes: rule 7).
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
- **Search by meaning with a downloaded model** is phase 5, with its own yes (given and built 17 Dec): about 50-200 MB once, the same model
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

- **Phase 2, files that come and go (17 Dec 2026, commits "vision 010 phase 2" and the docs after it):**
  - **What it does.** The library now keeps a list of every file in the downloads (size, length, a checksum), in the
    same database. `python run.py library --check` shows what is missing, changed, unknown or damaged (`--deep` reads
    every file again); `--space` shows where the room goes (by kind, and the 20 biggest sources); `--clean` lists what
    could be deleted and deletes nothing until you add `--yes` (first the 360p copies of videos unused for 60 days,
    then sheets, then the pieces of videos you already cleaned up; never a file a project in `output/` points at, a
    clip used in 2 or more videos or kept in a final edit, anything you marked with `library --keep`, or any record).
    A deleted file never loses its record. When a clip is needed again: the piece is used if it is there (A); cut from a
    whole file of the video if there is one (B); only those seconds fetched again if the 360p copy is there (B'); the
    piece is used and the 360p copy fetched again only when a judge must look again (C); with nothing on disk the video
    is fetched again and checked that it is the same one (D); a video is marked gone only when the site itself says so,
    and asked again after 30 days (E). A network error never marks a video gone.
  - **Checked.** The cases A-E with tiny made-up videos and a stand-in download (no internet): 31 new tests. On a copy
    of your database (771 sources) with an empty downloads folder and 3 small real files: `--check` in 0.1 s, 316 YouTube
    sources listed as "nothing on disk" (case D), 453 file records, nothing lost. One real public clip (19 s, 322 KB
    piece) fetched again by hand into that temp copy: case D worked, the same-video check passed; a made-up id was
    marked gone with YouTube's own words ("This video is unavailable"). Your real library and files were not touched.
  - **What came out different:** spec.md, "Changes while building", phase 2.
  - **What to watch:** the first `library --check` on your real library reads every file once (checksums of 3.5 GB,
    ffprobe on about 460 videos): a minute or two. A place whose source is gone gets "its piece could not be downloaded"
    on `--place`; EditKaro searching a replacement by itself for that place is not wired in (see spec.md): say if you
    want it.

- **Phase 3, the library first (17 Dec 2026, commits "vision 010 phase 3: the library first ..." and "... strict names ...,
  docs ..."):**
  - **What it does.** Before the internet is searched, every place of a new plan is asked of your library: "have I already
    found a moment of this person that fits?" For every place the order is the library, then the internet, then you.
    A place with a good moment goes to the judge with its best 2 or 3 library moments and gets **no internet search**; a
    person whose places are all covered (a different moment for each) needs **no researcher**; the other researchers are
    told "ALREADY IN YOUR LIBRARY" (what was researched about that person before, the sources and moments by mood, what is
    gone, the places already covered) and search the web only for what is missing. What the researchers find is kept in the
    library for every later video, with the people, characters and films and how they link (a character played by an
    actor, in a film). A moment is chosen by the person and what is linked to them (other spellings, the actor, the
    film), by words (with related words, Hinglish too: `data/library_words.txt`), by fit (the video's mood, close or wide,
    long enough for the line, a scene from the film it names) and by what happened before: a moment used in one of your last
    3 videos, or one a judge passed over before, moves down a little and says so on the judge's line; nothing is hidden.
    The library only suggests: the judge looks at the pictures. When the judge turns a place's library moments down,
    `python run.py broll <project> --turned-down` searches that place on the internet right away. Everything known about
    a source is kept, used or not: `about` (what it is, its vibe, its quality) and `looked` (why a candidate was passed
    over). A source gone from the internet with nothing left on this computer is never offered; its place gets the normal
    search and the source that replaces it is recorded (`replaced_by`): the gap phase 2 left is closed.
    `python run.py broll <project> --research --dry` lists all of it with no helper and no download. `"library_first":
    false` gives the research exactly as before.
  - **Checked.** 45 new tests (a made-up Ramayan library; no internet, no real library): subjects and links, kept answers,
    the words and related words, the ranking and its history, whole-word and kind-of-subject names, the places and people
    covered, the researchers' input with and without the setting, the library-only search (with the internet patched to
    fail), a turned-down place searched at once, the judges' notes, a gone source replaced. **Real check, dry, on a copy of
    your library database and a copy of the test video's plan** (`output/fresh-test-010/`, deleted; your library untouched;
    no downloads, no judges): of 63 plan items, 41 want footage. **17 of 41 places get a library moment; 8 of 28 people
    skip the web research; researcher helpers 10 before, 7 now; internet searches planned (at most) 318 before, 213 now.**
    The library holds these sources because they were found for this very video, so these numbers are the best case for a
    new video of the same people, not a typical one. **By eye** (descriptions, not pictures) I read all 17: **13 right, 4
    wrong** (a funny scared shot of one person that is only a stare; a "close shot of her face" that is a school room; a
    shared character name (two actresses played her) with a shot of boots; a "cool moment" of one person that is a pair).
    The first version found 25 places and 10 wrong (a black tank top taken for "Black Widow", the other Thor taken for
    "Mighty Thor", another actress's character, a scene of a different film, a crowd): the five rules in spec.md,
    "Changes while building", fixed those, not numbers tuned to this video. The judge's picks were not run (that is Claude's
    time); the 4 wrong ones would reach a judge, who looks at pictures.
  - **What came out different:** spec.md, "Changes while building", phase 3.
  - **What to watch:** (1) the first real `broll --research` on a new video: read its lines ("the library covers every
    place of N subject(s)") and `--dry` first if you want to see the list; (2) after the judges, run `broll <project>
    --turned-down` (`--place` reminds you): a place the library could not fill must get its normal search; (3) a person
    covered by the library gets no researcher, so no new fan edits for them: say "research everyone" (`"library_first":
    false`) when you want fresh material; (4) two actresses of one character (Jean Grey): the library can't tell their shots
    apart by the words, the judge does.

- **Phase 4, each video's story (17 Dec 2026, commits "vision 010 phase 4: each video's story ..." and the docs after it):**
  - **What it does.** `broll --place` now keeps, for every clip it puts on the timeline, where it went (in the edit and in
    the source, in seconds), under which line (L33 and its words), in which layout, why the judge chose it, and the mood of
    the moment it was cut from. Then what happens to it is added: **approved** (you saw the storyboard and said nothing
    about it), **replaced** or **removed** (your words at the storyboard, in the chat or the studio, or what you changed
    in Resolve), **in_final** (still in your finished edit after `learn`). A flag by the critic is kept too, but changes no
    status. These events are rows of the same `findings` table 011 uses, each linked to its clip: one table. Placing the
    clips again puts the old one aside (replaced by the new source, or removed). `python run.py library --history <video>`
    shows a video's clips one by one; `--history <person>` shows that person's clips, video by video. When you made the
    same change 3 or more times in earlier videos of the same kind ("you replaced 3 grim Ravan clips"), the planner and
    the judge get one line, "FROM YOUR EARLIER VIDEOS (a hint, not a rule ...)": they decide for themselves, one "no" is
    never a hint, and the test video never makes one. `"history_hints": false` turns the hints off.
  - **Checked.** 24 new tests (`tests/test_uses_story.py`, made-up Ramayan videos, a library of the test's own): the
    fields of a use, placing twice, a place given to another source, the storyboard answers (approved, replace, remove, ask),
    a change to a zoom is not a change to a clip, the critic's flag, the final edit, reading the files again changes
    nothing, `--history` by video and by person, the pattern of 3 (not 2, not another kind of video, not the test video,
    not this video, not a layout change), the hint in the planner's and judge's input. `python run.py test --full` passes.
  - **Real check** on copies of the test video's small files (plan, picks, timeline, storyboard answers, studio asks,
    critic files, search log) in a temporary folder, with a temporary copy of your library database (yours untouched):
    **46 clips placed, 46 with a line, 46 with the judge's reason, 40 with source seconds (6 are pictures), 9 with a mood**
    (the library had a map for few of those moments); **status: 44 approved, 2 placed** (the 2 you answered with "full
    screen", which is a layout wish, not a replacement); **71 events on 46 clips: 44 approved, 19 flagged by the critic, 8
    asks**; 218 of the video's 290 findings are now linked to a clip (147 of them are search notes about the clip's place);
    reading everything again changed nothing. No final-edit file of the test video exists on this computer, so
    "in final" and "removed by you in Resolve" were only tested with made-up files. `--history` for 2 people showed their
    clips with line, time, source seconds, layout, the reason and the events. The test video's story is marked and gives no
    hint. 29 of the 46 sources were no longer in the library's records, so stand-ins were made in the temporary copy; in a
    real `--place` the library always knows the source first.
  - **What came out different:** spec.md, "Changes while building", phase 4 (no separate `use_events` table; columns on
    `uses`; no `projects` table; the rules for each status).
  - **What to watch:** (1) a clip is `approved` only when you submit the last storyboard: with no storyboard answered, clips
    stay `placed`; (2) a hint appears only after 3 of the same change in videos of one kind, so for a while there will be none;
    (3) the moods are the library maps' words, so a clip never mapped has no mood and counts for its person only;
    (4) the first run opens your real library and adds the new columns by itself (version 6).
- **Phase 5, search by meaning (17 Dec 2026, commit 5977348):**
  - **What it does.** A small model that knows Hindi, Hinglish and English (indic-e5-small v2, MIT licence: its int8 file,
    53 MB, and its word list, 5 MB, downloaded once into `~/.cache/editkaro/models/` the first time the library is
    searched) gives every library moment and every place a meaning, as 384 numbers; lines that mean the same thing get
    close numbers whatever their words ("Ram aur Sita ka pyaar" and "a romantic moment in the garden"). Two small uses:
    (1) among the moments that already fit (the person, the mood, long enough, the film), the order is half the points
    and half the closeness in meaning, in the library-first ranking and in the judge's list alike; the judge's line says
    `meaning 0.62`, a hint for the order only; (2) for an exact scene, the person's single closest moment by meaning (0.5
    or more) with no word in common goes to the judge too, marked `(by meaning alone)`, and never covers the place, so
    its internet search still runs. What counts as "a good moment" did not change, so a place is covered exactly when it
    was covered before. The meanings are kept in the library (version 8, `meanings`); `python run.py library` says how
    many moments have theirs. `"library_meaning": false` = words alone, as before.
  - **The rule: kept only if 30 made-up requests find more right moments than words alone.** Two sets of made-up
    Ramayan and Mahabharat moments and requests (`tests/data/meaning_eval.json` and `meaning_eval_2.json`: 10 people,
    about 50 moments, 30 requests in the same words, in other words and in Hinglish, plus 6 with no right moment). The
    first try (meaning as a small bonus on the points) found nothing more on set 1 and covered one place more with a
    wrong moment, so it was dropped. Set 2 was written after that and before the final version was run; it decides:

    | | Set 2 (decides): words alone | Set 2: with meaning | Set 1: words alone | Set 1: with meaning |
    |---|---|---|---|---|
    | the right moment first | 18 of 30 | **23 of 30** | 20 of 30 | 21 of 30 |
    | the right moment among the 3 shown | 22 of 30 | **26 of 30** | 25 of 30 | 27 of 30 |
    | covered with the right moment | 18 | 19 | 19 | 19 |
    | covered with a wrong moment | 4 | 3 | 6 | 6 |
    | no right moment, but covered | 0 of 6 | 0 of 6 | 0 of 6 | 0 of 6 |

    No request got worse in either set (better: set 2's 12, 15, 17, 22, 28; set 1's 21, 27). **Kept, on by default.**
  - **Checked.** `tests/test_meaning.py`: the meanings kept and made again only when a moment's words change; the order
    when the points cannot tell; points and coverage unchanged; off = exactly as before, no model touched; a scene in
    other words reaches the judge and never covers; a grim moment stays out of a playful video; the judge's list gets the
    same order; a candidate with no meaning keeps its place; a tie goes to more points; no model = words alone; and the
    evaluation itself (run by `test --full` when the model is on this computer). The tests never load the model
    otherwise. `python run.py test --full` passes.
  - **Real size**, on a copy of your library (yours untouched, the copy deleted): 2,666 moments' meanings in 21 s the first
    time, 0.0 s after; the database 2.0 MB -> 4.7 MB.
  - **What came out different:** spec.md, "Changes while building", phase 5 (no bonus on the points; the order of the
    moments that fit and one rescue for a scene instead; the meanings in a table of the library; the int8 file).
  - **What to watch:** (1) the first search of the library after this downloads 58 MB and adds about 20 seconds, once;
    (2) a `(by meaning alone)` moment is a guess from words: the judge must see the scene in its pictures; (3) a meaning
    is only as good as the moment's words, so a moment mapped with few words is found no better than before.
