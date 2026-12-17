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
