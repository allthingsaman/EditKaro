# 011: EditKaro learns from every video, and searches like a person who knows what they want

- **Status:** approved (all five phases)
- **Kind:** default (for every creator)
- **Asked:** 2026-12-16, your message "Part 11: Persistent learning system, mistake tracking & intelligent search
  strategy" (sections 1-10)
- **Approved:** 2026-12-16, "yes, approve 011 all five phases" (the order with 010 as in the spec).
- **Spec:** [spec.md](spec.md)
- **Builds on:** [010, the B-roll library](../010-broll-library/task.md) (the same database)

## What you want
"I want EditKaro to learn from its own experience, avoid repeating mistakes, and become increasingly effective at
finding the right footage. It should not behave like a simple search script that keeps trying different keywords
randomly. It should understand what it is looking for, search intelligently, evaluate what it finds, and remember what
it learns."

**1. Remember every finding.** Every video's mistakes and good choices are kept, whether they were found by:
- the checks;
- the critic;
- your corrections;
- your finished edit;
- the searches that worked or failed.

Each is linked to the video, the person, the clip or the search it was about.

**2. Repeated mistakes become rules.** For each finding, EditKaro works out:
- what happened;
- why;
- what fixed it;
- whether it belongs to this video only, or to every video.

A rule has a reach: every video, one kind of video (a review, a list, gaming), one person or film, or one video. One
correction is not a rule: a pattern is needed first, or your "always". An old rule that newer feedback goes against
is noticed, not followed blindly.

**3. Only the lessons that matter, at the right moment.**
- Before a review, the review lessons.
- Before researching Hanuman, what is known about Hanuman's footage, and the searches that worked.
- Before the critic looks, the mistakes it should check again.

Never the whole history: context and Claude usage stay small.

**4. Searches that understand the need.** Before searching, EditKaro knows:
- who must be seen;
- doing what;
- whether it is an exact event, an introduction, or a mood;
- where it most likely is;
- how flexible it can be.

The searches are neither too broad ("Ram", "Ravan") nor too narrow ("Ram shoots the arrow that kills Ravan,
close-up"). They sit in between: "Ram Ravan yudh scene Ramayan 1987", "Ram vs Ravan war fan edit".

**5. Step by step, not random.** The search follows these steps:
1. Start reasonably specific.
2. Look at what came back.
3. Too broad: add one detail. Too narrow or nothing: drop a detail, or try other names, the film's title, the words
   fan editors use, another kind of source.
4. Never repeat almost the same search.
5. Keep which searches worked.

**6. Look before downloading.** Does the result name the right people and the right film? Is it the right kind
(official, fan edit, interview)? Is it long enough, and in the right mood? When results are poor, say why: too broad,
too narrow, no film named, the wrong words, the wrong site.

**7. Tied to the library (010).** A search that found a good clip is kept with the clip, the person, the times, and
whether it was used and what you thought. The next video tries it first.

**8. Measured.** Every video is measured: the critic's first score, your corrections, searches per clip found, the time
the B-roll took, and whether a rule's mistake came back. So we can see EditKaro getting better, or not.

Your message's examples used real films. Here they are made-up Ramayan ones, like every example in `vision/`.

## Why
- On the test video, most of the day went into B-roll searches. Many were the same search in other words, or a name
  alone.
- Every lesson from that video (a to s) had to be found and written by hand, in a long session. Nothing tells
  EditKaro whether the same mistake comes back in the next video.
- **What exists today, but stays in one video:**
  - `learn` (your changes in Resolve: a change made several times becomes a rule to offer);
  - `learn --asked` and the studio's corrections;
  - the critic's findings (a fixed list of kinds);
  - the researcher's searches;
  - the search's own log (each query, how many results named the person).

  None of it is kept across videos, connected, measured, or given back at the right moment.

## Done when
1. `python run.py learn --findings` lists what was found, by kind, video and person. It covers the critic, your
   corrections, your final edit, the checks and the searches, with no new work for you.
2. After a video, the learning round offers rules only from patterns (2 or more videos, or your "always"). Each offer
   shows its evidence and its reach, and needs your yes. Each rule shows how often it held and how often its mistake
   came back.
3. Each helper's input has a short LESSONS part: only this video's kind, people and step, at most about 400 tokens.
   The critic gets a CHECK AGAIN list.
4. On a copy of the test video's B-roll plan, every place has its need written out (who, doing what, exact,
   introduction or mood, where). The search steps for each place, and why each one was taken, are listed without
   downloading. There are no near-repeats, and no name-only searches for an exact event.
5. `python run.py learn --progress` shows the measures, video by video.
6. `python run.py test --full` passes. New tests use made-up Ramayan examples.

## The way back
- `"lessons_to_helpers": false`: no LESSONS part.
- `"search_steps": false`: the searches as today.
- The finding records cost nothing to keep. Rules change only with your yes, as today.

## Not in this task
- **Rules made without your yes:** never. This task only finds, offers and measures.
- **Your preferences** stay in `CLAUDE.local.md`, in your words. The playbook changes only when you say a lesson is for
  every creator.
- **Google Images:** EditKaro's pictures come from Wikimedia, TMDB and your links; no new picture site.
- **The library itself** is task 010.

## Result

- **Phase 1, findings and measures (17 Dec 2026, commits "vision 011 phase 1" and the docs after it):**
  - **What it does.** Every video's mistakes and good choices are now kept across videos, in the same database as the
    B-roll library (`~/.cache/editkaro/library.db`). EditKaro reads what each step already writes: the critic's list (and
    the checks it carries), the searches that came back empty or with many results and few naming the person, the places
    the judge left empty, your storyboard answers, your asks (chat and studio) and what you changed in Resolve. One line
    for each, a kind from one fixed list, who found it, the video's kind, what fixed it. Reading again never doubles.
    It happens by itself when the critic finishes a round, after `learn`, and after `learn --asked`; or by hand:
    `python run.py learn <project> --findings`. `learn --findings [--kind K] [--person NAME]` lists them;
    `learn --progress` shows each video's measures. Nothing makes a rule (that is phase 2).
  - **On a copy of the test video's files** (in a temp database, never yours): 264 findings read in (250 kept: the same
    search or the same critic line repeated across rounds is one), the second reading added 0. By kind: search too
    narrow 25, "good" 121, layout wanted 19 ("use full screen"), places left weak 18, his own link wanted 5, wrong
    subject 4, card left 7; by who: checks 164, you 49, critic 37. Measures: first score 7.8, last 9.5, 14 musts, 49
    asks (87 per 10 minutes), 57 places, 39 filled, 183 searches (4.7 per place filled).
  - **What came out different:** see spec.md, "Changes while building", phase 1. In short: the rows for the final
    edit (`learn`) could not be tried on the test video (no `learn/` folder); 21 of your 49 asks stayed "other" (my
    plain-word guess of the kind is small on purpose); downloads per clip and the B-roll's time are empty (no step
    writes them).
  - **What to watch:** the kind of your own words (`other` is where a wrong kind hides; say "kind: ..." or let Claude
    pass `--kind`); the search rows count "too broad / too narrow" by a simple rule until phase 4 measures it from the
    titles; the test video's findings are marked and will not count towards a pattern until you release them
    (phase 2).

- **Phase 4, the search steps (17 Dec 2026, commit "vision 011 phase 4" and the docs after it):**
  - **What it does.** Every place that wants footage now knows what it needs before any search: who must be seen, doing
    what, in which film, and whether it is an exact scene, an introduction or a mood. The planner writes it; where it
    did not, `broll --check` makes it from the reader's marks and what the plan already says. The YouTube search then
    goes step by step: one specific search ("Ram Ravan Ramayan 1987 scene war"), one more detail if the titles
    are too broad (once), one less if too narrow, then the planner's words, other names (the actor, another spelling,
    Hindi letters), fan words. "Too broad" and "too narrow" are measured from the titles: how many name everyone who
    must be seen; two are enough and the search stops. A search almost the same as one already tried is never run
    (at most 6 a place). Each result is scored from its title before anything is downloaded, and only the best 4 are.
    A place left with nothing says why on its card and in the to-do list ("too broad: 9 results, none naming Ram and
    Ravan", "probably not on YouTube: a GIF or your link"). `python run.py broll <project> --steps` lists every place's
    need and its steps without searching. The words are in `data/search_words.txt`. Settings `"search_steps": false`
    gives exactly today's search; `"search_steps_max"` is the cap (6).
  - **Checked, real YouTube titles only (no downloads), 10 places of the test video's plan, copies of its small files
    (deleted afterwards), before = the old searches (the planner's words and the trailer ones, 3 a place) and after =
    the steps, measured the same way (a title naming everyone who must be seen):**
    - searches: **30 before, 16 after** (9 places stopped at the first or second step; one place, a character the
      film hides, took the full 6 and went from 0 to 3);
    - results that would be downloaded and name everyone: **13 of 33 before, 32 of 40 after**; no place got fewer;
      place by place before / after: 0/3, 1/4, 1/2, 3/4, 1/3, 3/4, 2/4, 1/3, 1/3, 0/2;
    - the other way round it looks worse, on purpose: results naming everyone anywhere in the searches fell from 75 to
      45 and all results from 178 to 101, because the steps stop early. The judge sees fewer sources per place.
    - Not measured (a judge costs Claude usage and the clips themselves were not looked at): whether the chosen clips are
      better. Names are measured, not pictures.
  - **What came out different:** spec.md, "Changes while building", phase 4. In short: the need's second person comes
    from the words of `what` ("X and Y", "X fighting Y"), a guess code makes; the search of the film's trailer is a
    fallback step now, not the first; one detail is added once, not repeatedly; the old flow's 3 searches became up to
    6 steps.
  - **What to watch:**
    - the `must` of each place (`broll <project> --steps`): a wrong or missing person makes the search look for the
      wrong names (code finds a second person only in words like "X and Y" or "X fighting Y"; one named without a
      joining word is missed: write `need` in the plan);
    - a place where the first step says "enough" but the first results are all the same upload;
    - places that took 6 steps and still left it weak: the diagnosis says why;
    - the steps change which sources reach the judge: if a place that used to be found is now weak, say so and use
      `"search_steps": false`, or `broll <project> --again P7`.

- **Phase 5, searches remembered (17 Dec 2026, commits "vision 011 phase 5" and the docs after it):**
  - **What it does.** Every B-roll search is now kept in the library's database (`library.db`, the table `queries`): the
    words, the site (YouTube, Dailymotion, the Archive, GIPHY, Tumblr, KLIPY ...), which step it was and why, how many
    results there were, how many titles named everyone, how many were kept and downloaded, the people and the kind of
    need of the place. Each search is linked to the sources it found, to the stretch the judge picked, to where it was
    used, and, after `learn`, to whether it is still in your finished edit. No video or GIF is stored in it, only these
    notes. The next video asks two things before it searches: the searches that **worked** for the same people, the
    same kind of need and the same site come first (step 1, up to 2: in your final edit first, then used, then picked;
    the usual specific search still runs after them, so a search that worked once is never the only one); the searches
    that **failed** for them (nothing named them, nothing kept, never picked or used) are not run again, and the same
    goes for words almost the same. A failed search is skipped only for the same people, the same kind of need and the
    same site, and is tried again after a year. The researchers' "ALREADY IN YOUR LIBRARY" part lists both, "SEARCH THAT
    WORKED" and "DON'T SEARCH AGAIN", 4 lines a person at most. `python run.py library --searches [--person NAME]`
    lists them by person; `broll <project> --steps` shows step 1 and the skipped searches for each place. The test
    video's searches are kept and shown, never used. Settings `"search_memory": false` = nothing remembered, nothing
    asked. `learn --progress` now fills "downloads per clip".
  - **Checked on a copy of the test video's files** (the real library copied with SQLite's backup into a temp folder, no
    downloads, no judges, the copies deleted afterwards; the test video counted as an ordinary earlier video for this
    check only): **169 searches read in (127 of them look for clips; the rest are picture searches from TMDB and
    Wikimedia, which are kept but give no lessons); 12 led to a clip the judge picked, 3 to a clip that was used**
    (11 picked and 3 used on YouTube, 1 picked from GIPHY); 103 kept something; 66 found nothing naming the people.
    The people with the most searches had 3 to 4 failed searches each and some had 1 to 3 that worked; for 3 of them
    the lines for the researcher came out 4, 4 and 2 (cap 4). A new video of the same people would have **step 1
    propose a search that worked for 10 of 37 places** and skip a failed search in 8 places.
  - **What came out different:** spec.md, "Changes while building", phase 5. In short: no step wrote which search found
    which clip before, so the old log links a clip to the first search of its site that kept anything (all 42 links in
    this check are approximate; new logs say it exactly); "used" is 3 of 12 because the copy of the library knows only
    38 uses of that video; "still in your final edit" is empty (that video has no `learn/` folder); picture searches
    are not lessons.
  - **What to watch:**
    - that "worked" is only "picked or used": a clip a judge picked can still be a poor one; in your final edit counts
      most, so run `learn` after Resolve;
    - that a search failed because YouTube returned only unrelated titles on a bad day: it is skipped for the same people
      and need for a year; `"search_memory": false` turns the memory off, or ask Claude to delete that row; `library --searches --person NAME` shows what is skipped;
    - the first videos after this have an empty memory: nothing changes until a few videos have been made;
    - the library file `~/.cache/editkaro/library.db-shm` and `-wal` showed up next to the database during my check
      (about 12:01); they are SQLite's normal side files while the database is open in WAL mode; I did not delete them.

- **Phase 2, rules with a reach (17 Dec 2026, commits "vision 011 phase 2" and the docs after it):**
  - **What it does.** EditKaro now counts, across all your videos, which mistakes keep coming back, and offers a rule
    only when a pattern is there: the same kind of mistake in 2 or more videos, or in 3 places of one video, or twice
    at one person or film, or your own "always" / "every time" (at once). One correction alone is never offered. Each
    offer says its **reach** (every video, this kind of video, this person or film, this video; always the narrowest that
    fits what was seen), its evidence and what it would change, at most 5 a round. They show at the end of the learning
    round (`studio <project> --corrections`) and in `python run.py learn --rules`. Claude puts an offer into plain
    words; only your yes writes a rule (`learn --rules --yes N --as "..."`), and a no is remembered. Each rule's words
    stay in `rules.md`; its reach and record are in the library's database, joined by its number. After that EditKaro
    watches the rule: for each later video it counts whether the rule held (its mistake did not come back) or broke;
    a change of yours that undoes what the rule did is a vote against it; after 2 votes, or when it broke 2 of 3 times,
    the round offers to keep, change, narrow or retire it (retired rules stay listed, with why). The order when rules
    disagree is written down (your words for this video first, then your preferences, ... the playbook last).
    `learn --progress` has the new columns (rules, held, broke, repeat). The test video's findings do not count until
    you run `learn --release-test`.
  - **Checked on a copy of the test video's files** (a temporary copy of the files, a temporary database and a copy of
    rules.md, nothing of yours touched; the copies deleted): 264 findings read in. **Before releasing the test video: 0
    offers** (as it must be). After releasing it in the copy only: **2 offers**, both for "this video" (one video only, so
    no wider reach can be said): "a clip wanted bigger or smaller" (16 places: your many "use full screen" asks, which is
    already in your preferences, so this one looks redundant) and "a clip much shorter than its explanation" (6 places).
    My first run, before two fixes, gave 10 offers; 3 were mistakes the critic had fixed (a purple card, a black frame) and 5
    were search and weak-place kinds at persons (Elizabeth Olsen, Sophie Turner ...): none of them is a rule for Claude's
    helpers, so they are no longer counted.
  - **Tests:** `python run.py test --full` passes, 920 tests (the 27 new ones are in `tests/test_learning.py`: one
    correction gives no offer, two videos give one, the reach, a person's, "always", the test video, the cap of 5, yes and
    no, votes against and keep, held and broke, broke 2 of 3, change and retire, the order, the command line).
  - **What came out different:** spec.md, "Changes while building", phase 2. In short: only mistakes that reached you
    count (open or skipped, not fixed by the critic); search and weak-place kinds are not offered; "votes against" are
    seen through a small table of opposites (put back words / cut more ...) or said by hand; a narrower reach is
    in the rule's words until phase 3 chooses by reach; one video gives the reach "this video".
  - **What to watch:**
    - the offers when real patterns exist: the first real ones need 2 of your videos. Whether an offer looks like a
      taste or a one-off is yours to say; a no is final;
    - an offer that repeats something already in your preferences (nothing compares them yet);
    - the table of opposites for votes is small and mine; tell me a pair that is wrong;
    - rules written by hand have no kind of mistake until `learn --rules --link N --kind K`, so held and broke are not
      counted for them;
    - the helpers still get every active rule; choosing by reach and step is phase 3.
