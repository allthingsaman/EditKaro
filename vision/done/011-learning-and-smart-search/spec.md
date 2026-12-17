# Spec 011: EditKaro learns from every video, and searches like a person who knows what they want

Read [task.md](task.md) first. This spec is a plan, not a contract: a better way found while building wins (write it
under "Changes while building"). It uses the database of [010](../../pending/010-broll-library/spec.md) (`library.db`), so 010's
phase 1 comes first. It is built in **five phases, one fresh window each**. The order with 010 is at the end.

## What we know

### Research (16 Dec 2026)
- **Lessons as a short list that is voted on, not a pile of notes.** ExpeL (Zhao et al., AAAI 2024,
  https://arxiv.org/abs/2308.10144) turns an agent's successes and failures into general insights written in plain
  language, recalled at the next task, with no model training.
  - The list is kept small and current with four moves: add, edit, vote up, vote down. A rule that keeps failing
    goes.
  - Its prompt asks for general rules, not one-off ones, and allows only a few changes at a time.
  - That is our design, with one difference: **his yes** replaces the automatic add.
- **Search words that learn from how earlier searches did.** A multi-agent video search paper (Dec 2025,
  https://arxiv.org/html/2602.19040v1) rewrites a query using a memory of how past queries performed. When few
  results match, it calls a query too broad and adds context.
  - Another paper (https://arxiv.org/html/2407.12341v2) shows that video search results swing on small wording
    changes, which is why rewording must be judged by results, not tried at random.
  - The classic loop (an old patent on related-item search): too many results, add a word; too few, drop one.
- **What we take from it:**
  - code measures "too broad" and "too narrow" from the result titles (does a title name every person who must be
    seen, and the film?);
  - one detail is added or dropped at a time;
  - a near-repeat is never run;
  - how every search did is kept for the next video.

### The code today
- **Learning:**
  - `editkaro/learn.py`: his Resolve changes against EditKaro's. The same change made several times becomes a rule to
    offer; a change made once is only listed. "Also in:" notes a rule that came back in another video. `--add` writes
    to `rules.md`, and `--asked` keeps his chat changes.
  - `editkaro/studio.py`:
    - `rules.md` (~42, ~697) has numbered rules in sections, with where each came from, and retired ones;
    - `corrections.jsonl` (~488) is per project;
    - the rules a planner gets come from the project's own `rules.md` first, else EditKaro's (~715);
    - the learning round is `studio <project> --corrections`.
  - The critic (`.claude/agents/editkaro-critic.md`): findings from a fixed list of kinds (`mood_mismatch`,
    `wrong_subject`, `logo_or_other_film`, `random_zoom` ..., plus 2.1.0's `fumble_left`, `join_heard`), each must,
    should or could, fixed or skipped (`critic/r*/`).
  - **What is missing:**
    - all of it is per project;
    - nothing counts a kind of mistake across videos;
    - a rule has no reach (every video, a kind of video, a person);
    - nothing records whether a rule held.
- **The pattern to copy:** task 006's `preferences_block()` (common.py) writes his preferences into each helper's
  input. LESSONS works the same way, but chosen per video and capped.
- **Searching:**
  - Each place's own searches come from the planner (`search`). `broll._queries` (~637) adds "<title> <year> official
    trailer/teaser".
  - `_video_sources` (~601) runs YouTube searches, keeps results whose titles name the subject (`assets.names_it`),
    drops other creators' reviews and reactions (`NOT_OTHERS`), and logs `{query, results, naming_it}` in the
    project's `finds.json`.
  - The researcher (`editkaro-broll-researcher`) writes `need` (exact, variety, brief), link kinds, and at most 4
    YouTube searches a subject.
  - The planner marks places `{scene}` / `{intro}` / `{punchline}` (the reader's marks; playbook: an exact scene for a
    described event, mood footage for an introduction).
  - **What is missing:**
    - a place's need is spread over several fields;
    - a search is never judged too broad or too narrow;
    - nothing stops the same search in other words;
    - nothing remembers, across videos, which searches found the clip that was used.

### The evidence (local, never on GitHub)
- `output/fresh-test/`:
  - `critic/r*/` (findings);
  - `studio/corrections.jsonl` (his asks);
  - `storyboard/*replies*.json`;
  - `learn/` (his final edit);
  - `broll/finds.json` (every search and its counts);
  - `broll/research/` (the researchers' searches).

  Its lessons a-s (tasks 001-008) are the hand-made version of what this task does by itself.
- Never learn from his old edit of the test video (only the re-edit `fresh-test`). The other folders in `output/` are
  tests: leave them out.

## The plan

### Data: five tables added to `library.db` (010)
```
findings     every mistake or good choice, from anyone
  id, project, stage (cut, plan, research, search, judge, polish, critic, final edit), by (check, critic, judge, you, final edit)
  kind          one fixed list for everyone: the critic's kinds + more (too_much_broll, face_hidden_long, search_too_broad,
                search_too_narrow, search_wrong_site, clip_late, clip_too_short, caption_wrong, audio_cut, pacing_slow ...),
                and 'good' (worked well) and 'other' (free words; Claude groups them in the learning round)
  about         the video's kind (genre), subjects (010's subjects), item, beat, line, source, query
  what          what happened, in a line
  fix           what fixed it (your words when it was you)
  why           the cause, when known ("the search had no film name", "the planner missed the mood")
  status        open, fixed, skipped, on purpose
  rule          the rule it led to, or it went against
rules        the rules' facts (the words stay in rules.md, each with its number, so you can read and change them)
  id (R12), reach (every video | kind:<review/list/gaming...> | subject:<id> | project:<name>), stage (which helpers get it)
  made (date, your words), evidence (findings), held, broke (videos where it was given and its mistake didn't / did come back)
  status        active, changed (replaced_by), retired (why)
rule_uses    (rule, project, helper, result: held, broke, unknown)
queries      every search, linked to the library
  project, item, subjects, need (exact, intro, mood), site (youtube, x, giphy, wikimedia, web), text, step (1, 2 ...)
  why           first, too broad, too narrow, other name, other words, other kind of source, worked before
  results, naming_all (titles naming every must-see person), naming_film, kept, downloaded
  picked        a candidate from it was chosen by the judge; used (in the edit); in_final (still there in your export)
progress     one row per video: the critic's first score, must-fixes, your corrections (per 10 minutes of video),
             places, places filled by the library or the first search, searches per place filled, downloads per clip used,
             B-roll time, rules given and how many held
```
010's `use_events` (approved, replaced, removed, flagged, in the final) are findings about a B-roll use, in this one
table. 010's phase 4 builder should read this spec first.

### 1. How findings are caught (your question 1)
Code collects them from what each step already writes, at the end of that step. Nothing new is asked of you or the
helpers:

| From | When | Becomes |
|---|---|---|
| `cut --check`, `brief --check`, `qa --listen`, `broll --check` | their warnings, only those the critic or you confirmed | kind, stage, the line |
| the judge | a candidate turned down, and why (010's `looked`) | `wrong_subject`, `mood_mismatch`, `logo_or_other_film` ... at the source |
| the search | a place left with nothing, or a step "too broad" / "too narrow" | `search_*`, at the query |
| the critic | every finding, and whether it was fixed or skipped | its kind, at the beat and clip |
| you | storyboard answers, `learn --asked`, studio corrections | the kind (Claude picks it from the list when it records your words; 'other' if none fits), your words as `fix` |
| your final edit | `learn` after export: what you changed in Resolve | its kinds (already counted there) |
| good choices | a clip, zoom or search you approved, or kept in your export | `good`, at what it was |

### 2. When a finding becomes a rule (question 2)
- **Code counts; Claude writes; you decide.** After a video (the learning round, as today:
  `studio <project> --corrections`), code groups open findings by kind and reach:
  - the same kind in **2 or more videos**, or 3 times in one, and not marked on purpose, is a **rule to offer**;
  - a kind that keeps appearing for one person or film (wrong_subject at Hanuman, twice) is a person-level offer
    ("Hanuman: the 1987 serial's clips show Lakshman with him; check who is in front");
  - your "always" or "every time" makes an offer at once;
  - one correction alone is kept as a finding and never offered.
- **Each offer says:** the rule in a line, its reach (every video, this kind of video, this person, this video), the
  evidence (which videos, which beats), and what it would change. Only your yes writes it into `rules.md` (as `learn
  --add` does today).
- **The reach is the narrowest that fits the evidence.** Two list videos give "list videos", not "every video". The
  same mistake in a review and a gaming video gives "every video".

### 3. How rules are kept, given and changed (question 3)
- **Words in `rules.md`, facts in the database,** joined by the rule's number. You can read and change the words, and
  `studio --rules` shows both.
- **The order when rules disagree** (first wins):
  1. what you said for this video;
  2. your preferences (`CLAUDE.local.md`);
  3. this project's rules;
  4. rules for a person or film;
  5. rules for this kind of video;
  6. rules for every video;
  7. the playbook.

  The newer rule wins within the same reach.
- **A rule going stale.** A new finding that goes against a rule (you undo what the rule did) is a vote against it.
  Two votes against, and the learning round offers to change it, narrow its reach ("only in playful videos") or
  retire it, with your yes. Retired rules stay listed, with why: nothing is deleted.
- **Rules held, rules broken.** When a rule was given to a helper and its kind of mistake didn't come back in that
  video, it held; when it came back, it broke. `learn --rules` shows each rule's record. A rule that broke 2 times
  out of 3 is a rule that doesn't work as written: offer to rewrite it.

### 4. Only the lessons that matter (question 4)
Each helper's input gets a **LESSONS** part (like 006's preferences), chosen by code. It is capped at about **8 lines /
400 tokens**:
- only active rules and person notes whose reach matches **this video** (its kind, from the reader; its people, from
  the names check);
- and **this helper's step** (the planner gets plan rules, the researcher gets person notes and searches, the critic
  gets CHECK AGAIN);
- ranked by exact reach first, then how often the mistake happened, then how recent.

**CHECK AGAIN** (the critic): the 3-5 kinds of mistakes made most in his last videos of this kind ("too much B-roll in
list sections: 3 of the last 4 lists"). The critic looks at those first. It is never told what was fixed, so it stays
blind.

The researcher gets, per person: earlier research and sources (010), **searches that worked** (picked, used), and
**searches that failed** (nothing naming the person), at most 4 lines a person.

The whole history is never loaded. `learn --findings` is for you and for the learning round.

### 5. A place's need before any search (questions 5 and 9)
The planner (one more field per place) writes the **need**; the researcher may sharpen it:
```json
"need": {"kind": "exact",                         // exact (an event or scene) | intro (the person, any fitting footage) | mood (an expression, a reaction)
         "must": ["Ram", "Ravan"],                // must be seen
         "doing": "the war, facing each other",   // what happens; empty for an intro
         "in": "Ramayan (1987)",                  // where it most likely is: a film, show, ad, interview
         "mood": "epic",                          // the video's and the line's mood
         "nice": ["close-up"],                    // helps, never required
         "free": "any moment of their battle"}    // how far it may stray: what still counts
```
- **exact:** footage of that event first, never footage of one of them alone.
- **intro:** any footage of the person in the video's mood (his rule: playful video, playful clips; an actress in a
  fun list, her most glamorous moment first).
- **mood:** expressions, reactions, interviews, fan edits that carry the mood.

The reader's marks already give most of this (`{scene}`, `{intro}`, `{punchline}`). The planner fills the rest.

### 6. The search steps (questions 5 and 6)
Code builds the steps from the need and the researcher's words. It runs them one at a time, and stops when a step
gives enough good results:

| Step | Example (exact: Ram and Ravan's war) | When |
|---|---|---|
| 1. Worked before | the search that found the used clip last time (from `queries`) | if the library (010) didn't already fill the place |
| 2. Specific | `Ram Ravan yudh scene Ramayan 1987` | always |
| 3a. Too broad: add one detail | `Ram Ravan yudh last scene Ramayan 1987` | many results, few naming both |
| 3b. Too narrow: drop one detail | `Ram Ravan yudh` | 0-1 results naming both |
| 4. Other names | `Rama Ravana battle`, `राम रावण युद्ध`, the actors' names | still too few |
| 5. Fan words | `Ram vs Ravan fan edit`, `Ram Ravan status`, `best scenes`, `scene pack` | still too few, or the mood is wrong |
| 6. Other kind of source | official channel, behind the scenes, interview, GIF | still nothing |

- **Too broad / too narrow is measured from the titles** (`names_it`, already used): how many results name every
  must-see person and the film. "Enough" means at least 2 results that name them all and pass the title filters.
- **No near-repeats.** A search whose words are 80 % or more the same as one already tried is skipped.
- **At most 6 searches a place** (settings `"search_steps_max"`).
- **Site styles.** YouTube uses uploaders' words: "scene", "fan edit", "status", "4K", "scene pack". GIPHY uses the
  feeling plus the name. X uses short names and the film. A small file, `data/search_words.txt`, holds them (Hindi and
  Hinglish too: "yudh", "pyaar", "funny scene").

### 7. Looking at results before downloading (question 6)
Each result gets a score from what the search already returns (title, channel, length), before any download:
- names every must-see person;
- names the film;
- the right kind (official, fan edit, compilation, behind the scenes, interview; another creator's review is left out
  as today);
- the length fits (an exact scene: short; variety: a compilation);
- the mood words in the title ("funny", "cute", "emotional").

Only the top few are downloaded (today's numbers). A place that ends with nothing gets a **diagnosis line** from its
steps, on the purple card and the to-do list:
- "too broad: 9 results, none naming both";
- "too narrow: nothing for the exact action; the war in general found 3";
- "no film named";
- "probably not on YouTube: a GIF or your link".

### 8. Searches and the library (question 7)
Every search is a `queries` row linked to what it found: the source (010's `sources`), the moment picked, the use, and
your verdict. For a later place with the same people and the same kind of need:
1. the library first (010);
2. then the searches that worked, first;
3. then the steps above.

Searches that failed for that person are skipped, and listed to the researcher as "don't".

### 9. Measuring (question 8)
`learn --progress`, one row per video:

| Measure | What it shows |
|---|---|
| the critic's first score | the edit before any fix is getting better |
| must-fixes; your corrections per 10 minutes of video | fewer mistakes reach you |
| places filled by the library or the first search | the search knows what it wants |
| searches per place filled; downloads per clip used | less wasted searching |
| B-roll time | the time saved |
| rules given, held, broke | the rules work |
| mistakes repeated | a finding whose kind matches an active rule given that video: the number that should fall to 0 |

### 10. Who does what (question 9)
| Who | Does |
|---|---|
| The reader (`editkaro-video-reader`) | the video's kind and mood, the marks, the names: the keys that choose the lessons. Unchanged |
| The planner (`editkaro-broll-planner`) | writes each place's `need`; gets plan LESSONS (face share, B-roll in lists, mood) |
| The researcher (`editkaro-broll-researcher`) | gets person notes, earlier research (010), searches that worked and failed; writes the words for steps 2-5 (other names, fan words, the film), at most 4 web searches a person, only where the library and the searches that worked don't cover it |
| Code (the search) | the steps, too broad / too narrow, no near-repeats, the score before download, the diagnosis, every `queries` row |
| The judge (`editkaro-asset-judge`) | picks and turns down with reasons (`looked`): the result of each search |
| The editor (`broll --place`, `polish`, Resolve) | applies its step's LESSONS (pacing, zooms, sounds); writes the uses |
| The critic (`editkaro-critic`) | CHECK AGAIN first; its findings become findings |
| You and Claude (the learning round) | code lists the patterns, the rules that broke, the stale ones; Claude writes them in a line each; you decide |

## Phases
| Phase | What | Build time | Difficulty | Needs | Risk | Tests |
|---|---|---|---|---|---|---|
| 1. Findings and measures | the `findings` and `progress` tables; collecting from the checks, the judge, the critic, your answers and corrections, `learn` after export, the search log; `learn --findings`, `learn --progress`; fresh-test's files read in once (on a copy, marked as the test video) | about 1 h | medium | 010 phase 1 | the wrong kind given to your words (Claude picks; 'other' when unsure) | made-up findings from every source; the counts on a copy of fresh-test |
| 2. Rules with a reach | rule facts in the database, joined to `rules.md` by number; patterns counted; offers with evidence and reach; votes against; held and broke; the order when rules disagree; `learn --rules` | about 1.5 h | medium-high | phase 1 | too many offers (only patterns, at most 5 offers a round, narrowest reach) | made-up videos: one correction gives no offer, two videos give one; a vote against; held and broke counted |
| 3. Lessons at every step | LESSONS in the planner's, researcher's, judge's, take decider's and polish inputs; CHECK AGAIN for the critic; the cap; `"lessons_to_helpers"` | about 1 h | medium | phase 2 | a wrong lesson spreads (only rules you said yes to, and person notes from the library) | the block chosen by kind, person and step; under the cap; nothing from another kind of video |
| 4. The search steps | `need` per place (planner, researcher, `broll --check`), the steps, too broad / too narrow from titles, no near-repeats, `data/search_words.txt`, the score before download, the diagnosis line, `"search_steps"` | about 2 h | high | none (better with 010 phase 3) | more searches than today on easy places (it stops at the first good step); YouTube's limits (searches are cheap, no downloads) | made-up needs and fake search results; on a copy of fresh-test's plan, the steps listed without downloading (`broll --search --dry`), and then real YouTube searches (titles only, no downloads) for 10 places: results naming everyone, before and after |
| 5. Searches remembered | `queries` rows linked to 010's sources, moments and uses; worked and failed searches per person; worked-before as step 1; "don't" to the researcher | about 1 h | medium | phase 4, 010 phase 3 | a search that worked once taken as always good (it is step 1, not the only step) | made-up history: worked first, failed skipped |

**Total:** about 6.5 hours of building.

**The suggested order with 010.** Each phase is usable when done:
1. 010 phase 1 (the database);
2. 011 phase 1 (findings and measures: everything after is measured);
3. 010 phase 2 (files);
4. 011 phase 4 (the search steps: the biggest time win, needs no library);
5. 010 phase 3 (the library first);
6. 011 phase 5 (searches remembered);
7. 010 phase 4 with 011 phase 2 (the history and the rules);
8. 011 phase 3 (lessons at every step).

## Tests
- **Unit tests:** `tests/test_learning.py`, `tests/test_search_steps.py`. Made-up Ramayan videos, findings and
  searches. Search results are a stand-in (no internet in the tests).
- **The check on real files:** on copies in `output/fresh-test-011/` (deleted afterwards); never change
  `output/fresh-test`. Phase 4's real YouTube searches are titles only, with no downloads.
- Report the wrong kinds, the wrong offers and the searches that got worse. Don't tune the numbers to one video.

## Docs to update
- `docs/usage.md` (`learn --findings`, `--rules`, `--progress`; the settings `lessons_to_helpers`, `search_steps`,
  `search_steps_max`);
- `docs/phase-3-broll.md` (the need, the steps, the diagnosis);
- `docs/phase-5-review-studio.md` (the learning round: offers with reach and evidence);
- `docs/research.md` (ExpeL-style voting, the broaden/narrow loop, why no automatic rules);
- the full-edit, broll and studio skills; the planner's, researcher's, judge's and critic's helper files;
- CHANGELOG.md;
- CLAUDE.md (the status line).

## Cost and risk
- **Claude usage.**
  - Each helper's input grows by at most about 400 tokens (LESSONS).
  - The learning round already exists; it gets a short list, not his whole history.
  - The search steps are code: they cost no Claude tokens, and fewer researcher web searches are needed as the
    searches that worked accumulate.
- **Heavy jobs:** none. YouTube searches return titles only.
- **Rules nobody asked for:** impossible by design. Only patterns are offered, and only his yes makes a rule.
- **Lessons that go stale:** votes against, held and broke counts, and offers to change or retire.
- **More searches on easy places:** the steps stop at the first good one, and the cap is 6.
- **Privacy:** findings hold his words and his lines. They stay in `library.db` (`~/.cache`), never on GitHub.

## Changes while building

### Phase 1 (17 Dec 2026)
- **Where it lives:** `editkaro/findings.py` (new); two tables (`findings`, `progress`) added to 010's database, which
  is now version 2 (an older file gets the tables by itself when opened). The column for "by" is `found_by` (`by` is an
  SQL word). Each finding has a `key` (a fingerprint of video, who, kind and the thing it was about) so reading the
  files again changes nothing; a status he set ("on purpose") is never overwritten.
- **When it is collected:** at the end of the critic's `--check`, after `learn` and after `learn --asked`, and by hand
  (`learn <project> --findings`). Not inside `broll`: search and judge findings are read when one of those runs or by
  hand. Never stops a step (a locked or damaged file loses only its own findings); never in the tests.
- **The checks:** only those the critic carries (its facts "by code": card left, cut in a word ...) are read, as the
  spec says ("only those the critic or you confirmed"); the checks' own warnings (`cut --check`, `brief --check`,
  `qa --listen`, `broll --check`) are not read again.
- **The judge:** `judge-NN.json` has no `looked` list yet (010 phase 3), so only "the judge picked nothing here" is
  read (`place_empty`); its turned-down candidates come when the judge writes them.
- **The kind of his words** is a small word list in code (`full screen` -> `layout_wanted`, `zoom`, `sound`, `my link`
  ...); `other` when none fits. Claude can name the kind: `learn --asked "..." --kind K` (new, small).
- **Too broad / too narrow (until phase 4):** nothing or nothing naming the person, with few results = too narrow; 6 or
  more results with at most 1 naming the person = too broad; a search that kept something = `good`.
- **The test video:** a project named `fresh-test...`, one with `"test": true` in project.json, or one with a
  `learn-parked` folder is marked `test = 1`: kept, shown as the test video, left out of patterns (phase 2 must skip
  `test = 1` until he says so).
- **Measures not written by any step yet** stay empty: downloads per clip, the B-roll's time, rules given / held / broke,
  repeated mistakes (phase 2).

### Phase 4 (17 Dec 2026)
- **Where it lives:** `editkaro/searchsteps.py` (new: the need, the ladder, the measure, the score, the diagnosis),
  `data/search_words.txt` (new), `broll.py` (`_fetch_source` split out of `_video_sources`, `_step_sources`, `steps_on`,
  `need_notes` in `check_plan`, `other_kind_of_source`, `list_steps` = `broll --steps`), `research.py` (the researcher's
  per-place `need`), `findings.py` (a step's `verdict` makes the finding). A dry run is `broll <project> --steps`, not
  `--search --dry`.
- **`need` per place:** planner (new rule 24 in its file) > researcher's sharpening (`items.<id>.need`, only the fields it
  changes) > code's guess, field by field. Code's guess: `kind` from `clip_kind` (scene = exact, vibe = intro; a joke
  mark = mood), then the reader's mark; `must` = the character (or the person) first, then a second person from the
  words of `what` ("X and Y", "X fighting Y", "X / Y" gives Y as another name for X); `doing` = `what` without the
  film's title, brackets and a second idea; `free` = `also_ok`. A guess marks `"by": "code"` and is made again at each
  `--check`; the planner's is never overwritten. `must` has at most 4 names (code: 3).
- **The steps as built** (not the spec's table exactly): 1 worked before (empty until phase 5), 2 specific (people + film +
  year + one scene word + one word of what happens), 3 one detail more (once; spec: repeated) or less (up to 2: year,
  detail, scene word, film; never the names alone for an event), 4 the planner's own words (spec: not a step; it is
  the old flow, kept as a fallback, the film's trailer searches included), 5 other names (the actor, another spelling,
  Hindi letters, the researcher's names), 6 fan words (`[fan]` in the words file and the researcher's `fan_search`),
  7 another kind of source = `broll.other_kind_of_source` (GIPHY today; 012 plugs in there). The old fan step and GIF
  step stay after, with the near-repeat rule and the place's cap applied to the fan one.
- **Why one detail only, once:** a real try on a two-person place (8 results every time, 0 or 1 naming both, because
  YouTube always fills a page) said "too broad" again and again, and the words piled up (six words
  more by the fifth search). Once is the spec's "add one detail"; then the names change.
- **The measure** (`measure`): a title "names everyone" when each `must` person is named by the name, the actor
  (`aka`), `also` or `[aliases]`; with no `must`, naming the film. `names_it` as before (another year = not the film).
  Enough = 2, too broad = 6 or more results with at most 1 naming everyone (phase 1's number, `BROAD`).
- **No near-repeats:** same set of words after stemming (plural), or the difference only filler words (`[filler]`), or
  80 % the same for 10+ words. The planned add / drop steps skip the 80 % rule (they are one word away on purpose).
- **Score before download:** 3 per share of people named, +1 for all, +2 the film, +1 a fit word (`[fit.*]`), +1 official
  (+0.5 fan edit), -0.5 a trailer for an exact scene, length (exact: 300 s or less +1, over 600 s -1), +1 a mood word.
  The best 4 that name a person who must be seen or the film are downloaded (before: up to 2 official per search, often
  3-4 in all). The numbers are mine, not tuned on one video.
- **The cap** counts the fan step of the old ladder too; the GIF step and the researcher's pool (its own searches) are
  outside it.
- **`search_steps: false`** runs `_video_sources` exactly as before (tested). A place with no `must` and no film (nothing
  to measure titles by) also takes the old way.
- **The dry run lists only what is known before searching:** the specific step, what "too broad" and "too narrow" would
  do, then the fallback steps in order. Which one runs depends on the results.
- **Not built (phase 5 / 012):** step 1's source (the `queries` table and "worked before"), per-person failed searches,
  other GIF sources and video sites (the hook is `broll.other_kind_of_source`), the researcher getting "don't" lists.
- **Existing tests** that fake `_video_sources` in `search_item` set `steps_on` to false (they test the old flow).

### Phase 5 (17 Dec 2026)
- **Where it lives:** `editkaro/queries.py` (new), two tables in `library.db` (now version 5: `queries`, `query_sources`),
  `searchsteps.py` (the ladder's step 1), `broll.py` (`_step_sources` asks the memory and writes the notes;
  `search_all` records each place; `--place` settles picks and uses; `--steps` shows it), `libraryfirst.py` and
  `research.py` (the researcher's lines), `learn.py` (in the final edit), `library.py` (`--searches`),
  `findings.py` (downloads per clip). Setting `"search_memory"`.
- **Rows:** one for each place, site and text (a search repeated for the same place is the same row; its numbers are the
  newest; picked, used and in_final are never reset). `subjects` = the people who must be seen (normalised, sorted);
  `need` = the kind. `picked`, `used`, `in_final` on a search are counts of its linked clips, kept in `query_sources`
  with the stretch (`start_s`, `end_s`, the map's `moment`).
- **"Worked" and "failed"** (my definitions, the spec gave none): worked = a clip of it was picked by the judge or used;
  failed = nothing came back or nothing named the people, nothing kept, nothing picked or used, and no other row with
  the same words ever worked. Both only for the same people, the same kind of need and the same site, from earlier
  videos, not the test video's (phase 1's rule), only searches for clips (YouTube, Dailymotion, the Archive, GIPHY,
  Tumblr, KLIPY; a TMDB or Wikimedia picture search is no lesson).
- **A failure expires after a year** (`FAILED_DAYS`; my choice: sites change). The spec skipped failed searches for
  good. One failure is enough to skip (the spec: skipped), and it only costs one search not made.
- **Step 1 is never the only step:** when the "worked before" search gives enough, the specific search still runs (one
  more search). The spec's table has it as step 1 and the specific step "always"; phase 4's ladder had stopped at the first
  "enough". Up to 2 worked searches (the second after the specific one). A worked search from another site is not tried
  on this one.
- **Which search found which clip.** New logs say it (`assets` in each step's note, `downloaded` too). An older log
  does not: the clip is linked to the first search of its site that kept anything (`approx = 1`). A clip that came from
  the pool, the library or his own link is linked to no search.
- **In his final edit:** from `learn/changes.json` (a clip he deleted or swapped is 0, the others 1); not known (empty)
  until `learn` runs.
- **The researcher:** 4 lines a person at most, 2 and 2, one kind filling what the other leaves. Not the full "don't"
  list in a separate part of the input: it is two kinds of line in "ALREADY IN YOUR LIBRARY".
- **Not built:** a rule or a count of how often a worked search worked again (phase 2's rules/progress measure it);
  `X` / `web` sites as `queries` rows beyond what the log already has (Twitter is not used); the researcher's own
  suggestions are not stored as separate searches (only what the code ran).
- **Tests** never open the owner's library: `queries.on()` is false when a test did not point the library at a folder
  of its own, so existing tests that search are unchanged.

### Phase 2 (17 Dec 2026)
- **Where it lives:** `editkaro/rulefacts.py` (new), three tables in `library.db` (now version 7: `rules`, `rule_uses`,
  `rule_votes`), `findings.py` (settles held / broke after a video's findings are read; `learn --progress` has the new
  columns), `learn.py` (`--rules` and its answers, `--against`, `--release-test`), `studio.py` (`--corrections` ends with the
  offers, `--rules` shows each rule's record; `read_rules`, `add_rule`, `write_rules`, `retire_rule` now look up `RULES` when
  called, not when the module loads: a test could not point them elsewhere, and my own first test wrote a `rules.md`
  into the repo folder, which I deleted: it did not exist before).
- **The facts table is keyed by the rule's number** in the main `rules.md`. A rule written by hand has no record until
  `learn --rules --link N --kind K`; with no kind of mistake it is not counted (held / broke need a kind). A rule written
  by `learn --add` gets a record with reach "every video" and no kind.
- **What counts as a pattern:** findings that are `open` or `skipped` (the spec said "open"; a critic finding that was
  fixed never reached him, so it does not count towards an offer; it does count for "broke", see below), not "on purpose",
  not `good`, `other` or a note. **Also left out: the search and place kinds** (`search_too_broad`, `search_too_narrow`,
  `search_wrong_site`, `place_weak`, `place_empty`): a rule in `rules.md` goes to Claude's helpers, and those steps are run
  by code; what worked and failed for a person is the search memory's (phase 5). My first run on the test video offered
  "elizabeth-olsen: place_weak" and "charlize-theron: search_too_narrow", which are exactly that.
- **Counting:** a place is counted once (the same item or beat or time seen twice, e.g. in two rounds). 2 or more videos, or
  3 places of one video. A person: 2 places, any number of videos; if the kind also has a general offer for more than one
  video, the person's is not made; if the general one is only "this video", the person's replaces it. His "always" /
  "every time" / "never" / "hamesha" / "har baar" / "kabhi nahi" in his own words (found by `you`) is an offer at once,
  reach every video, or the kind of video if he names one.
- **The reach:** one video = `project:<name>` (spec: "this video"); all evidence in one known kind of video = `kind:<genre>`;
  anything else = every video. Not the spec's "one genre only qualifies": a mistake seen in 2 lists and once in a review is
  "every video" here.
- **Cap and order:** 5 a round. Offers to look at a rule again first, then his "always", then patterns (more videos, then
  more places), then persons. The rest waits ("N more wait for the next round").
- **Yes, no and the rest:** `learn --rules --yes N --as "..."` (N is the number in the list just shown; a short key also
  works). Without `--as` the code's own first wording is used ("Watch for: ... in review videos."): meant as a draft only,
  Claude words it. A no is a row of its own (status declined): that kind and reach are never offered again; so are the
  kinds of retired and changed rules. The rule's section comes from the kind (cut kinds: Clean cut, polish kinds: Polish,
  the rest B-roll and GIFs). `--change` writes a new rule (the next number), retires the old one in `rules.md` ("changed to
  R20") and keeps the link (`replaced_by`).
- **A narrower reach is in the rule's words, not in a filter yet:** `rules_line` still gives every active rule to every
  planner (phase 3 chooses by reach and step). So the learning round tells Claude to begin a narrower rule with its reach
  ("In review videos: ..."). `rulefacts.active_rules(pdir)` is the clean function for phase 3: the rules that fit this video,
  in the order they win (this video, a person or film, this kind of video, every video; the newer first), each with its kind
  and stage. A project's own `rules.md` (a project-level reach is written to the main one in phase 2) is not used.
- **Held and broke:** a rule is "given" to a video when it was made before the video's `created` and its reach fits (a
  person's rule: his name is in the transcript). It "broke" when a finding of its kind (not on purpose, fixed ones too: the
  mistake came back and the critic caught it) is in that video; else it "held". Recomputed each time the video's findings
  are read, so a video that held at the critic can break after his final edit. One row per rule and video (`helper` is
  "all": phase 3 will record the helpers). The test video is not counted until released. `rules_given`, `rules_held`,
  `rules_broke` and `repeated` of the video's progress row are written there.
- **Votes against:** my choice, since the spec gave no way to see "undoes what a rule did": a small table of opposites
  (`rulefacts.OPPOSITE`: put back words / cut more, clip too short / too long, too much B-roll / nothing new on screen,
  and so on). A finding of the opposite kind from him (`you` or his final edit), in a video the rule was given to, is a vote.
  Or by hand: `learn <project> --against R --why "..."`. 2 votes, or broke 2 times and in at least 2 of 3 of the videos it
  was given to, makes an offer to keep, change, narrow or retire it. `--keep` ignores the votes so far; two more bring it back.
- **Not built:** the LESSONS part and CHECK AGAIN (phase 3); critic findings carry no person, so a person's offer comes from
  the judge's and the research's findings only (and from his final edit when it names an item); the playbook is not in the
  list of rules to compare; no automatic check that an offer repeats something already in `CLAUDE.local.md`.

### Phase 3 (17 Dec 2026)
- **Where it lives:** `editkaro/lessons.py` (new, no tables), one setting `"lessons_to_helpers"` (default on). Wired in
  `broll.plan_input` and the judge's files (`judge_body`, `judge-look`), `research.write_inputs`, `polish.make_input`,
  `critic.head_lines`, and the take decider's parts (`takes.write`).
- **LESSONS replaces the RULES line** where there was one (planner, researcher, polish, critic); the reader and the storyboard
  keep theirs (the reader chooses the video's kind; the storyboard is for him). The judge and the take decider had no rules, so
  they get a LESSONS part only when a rule fits.
- **Which step a rule is for** (my choice; the spec said "this helper's step" without a table): the rule's stage from phase 2,
  else its kind of mistake (`rulefacts.KIND_STEP`), a B-roll kind the code does not run goes to the planner and the judge;
  `wrong_subject` and `mood_mismatch` also to both; with no kind, by section (Clean cut: the cut, Polish: polish, B-roll: the
  planner, the researcher and the judge). The critic gets every rule that is not only a search rule.
- **A project's own `rules.md`** is read as before (all its rules, reach every video, by section): phase 2 writes reach into
  the main file only.
- **Ranking** is exact reach first (this video, person or film, kind, every video), then the number of times that kind of mistake
  is in the findings (not the test video's until released), then the newer rule. A cap cuts the weakest first; a very long
  rule is cut at 600 letters.
- **Person notes** (my reading of "person notes from the library"): nothing stores a note per person (`subjects.note` is never
  written), so the notes are the `notes` the researchers wrote in earlier research (`research.data`), newest first, one line
  a person, 220 letters, never from the test video until released.
- **CHECK AGAIN:** last 5 earlier videos of the same kind (by their newest finding), kinds the critic can see (its fixed list and
  the kinds code measures), in 2 or more of them, "on purpose" left out, fixed ones counted (the mistake was made, the critic
  caught it), at most 5, kind and "N of M" only. Nothing is told about status, fix or video.
- **Not built:** `rule_uses` still says helper "all" (which helper got a rule is not recorded; a rule counts as given when its
  reach fits); `learn --progress` has no "lessons given" column; the reader gets no LESSONS (it makes the keys that choose them).
