# Spec 001: The cut catches every fumble

Read [task.md](task.md) first. This spec is a plan, not a contract: a better way found while building wins (write it
under "Changes while building"). A change to what the task does needs the owner's yes.

## What we know

### Research (2026-12-15)
- **The shape of a speech mistake.** It has three parts: what was said wrong (the reparandum), an optional
  "uh / matlab / I mean" (the interregnum), then the repair. Source: E. Shriberg, *Preliminaries to a Theory of
  Speech Disfluencies* (PhD thesis, 1994). Repetitions and restarts are the most common kinds. A **fresh start**
  (a sentence dropped and said another way) is the hardest for word matching, because the repair need not repeat any
  words. That is lesson a.
- **Recent work** on cleaning transcripts uses code (a tagger) to find candidates and a language model to decide. One
  example is "Mind the Pause" (ACL 2026), which combines a MuRIL tagger with an LLM on Hindi/English speech and
  reports that about 30 % of Whisper transcripts carry disfluencies. Check the paper before relying on its numbers.
  EditKaro already splits the work the same way: `takes` finds the candidates, the take decider (Claude) chooses.
- **Same idea in other words (b)** with no shared words needs a meaning model, not word matching.
  - A small model for romanised and code-mixed Hinglish exists: **indic-e5-small**
    (https://huggingface.co/cidcodes/indic-e5-small). It has 47 M parameters, is distilled from multilingual-e5-small
    and runs with sentence-transformers.
  - No public Hinglish sentence-similarity benchmark was found, so the model would have to be measured on his own
    lines.
  - It covers 13 Indian languages, so downloading it needs his yes (rule 7).
  - **Decision: build b with words first.** That means a shared run of 2 or more content words, or a shared name.
    Measure what it misses on fresh-test, and propose the model (a separate yes, about 200 MB once) only if it
    misses lines he cares about.

### The code today
- `editkaro/takes.py`:
  - `find_retakes` (~248) catches the same words said again (`RETAKE_SIM` 0.60, within the retake window).
  - `find_restarts` (~411) catches the first 2-6 words of a stopped sentence said again within 12 words and 12 s
    (`RESTART_K`, `RESTART_REACH`, `RESTART_MAX_S`; a 2-word restart also needs `RESTART_PAUSE_2`). It misses:
    - a stop on a joining word followed by **new** words;
    - a 1-word false start;
    - a restart of a clause in the middle of a sentence.
  - `find_fumbles` (~496) catches single-word stutters only (`STUTTER_GAP` 0.6).
- `editkaro/cut.py`:
  - `said_once` (~212) checks the share of a removal's real words heard again (`SAID_ONCE_COVER` 0.60), and skips
    removals of 2 words or fewer (`SAID_ONCE_SMALL`).
  - A long removal whose first 2 words are heard nowhere else passes, because about 90 % of it is covered.
- The take decider's rules: `.claude/agents/editkaro-take-decider.md` and the edit-video skill's step on the takes
  list. Both already say "the last take stays" and "an intentional fumble stays".

### The evidence (local, never on GitHub)
In `output/fresh-test/`:
- `compare/compare.html`, rows C1-C10: his choice for each row, with raw times.
- `studio/corrections.jsonl`: his 15 Dec asks.
- `cut.json`: the 14 Dec decisions.

Read the raw times there. Never copy his lines into code, tests or docs: `tests/test_docs.py` keeps the benchmark a
fair test.

## The plan
One commit per step, on `develop`.

1. **The joining words.** Create `data/joining_words.txt`, one word a line, Hinglish and English, so the owner can
   add his own. Start with: se, ke, ka, ki, ko, mein, me, par, aur, ya, toh, to, jo, bhi, lekin, kyunki, ki, yaar,
   and, the, of, a, with, for, but, because, that. Load it like `data/edit_cues.txt` is loaded.
2. **a: BROKEN OFF** (a new `find_broken` in takes.py, plus an extended `find_restarts`).
   - A stretch ending on a joining word, with a pause of 0.5 s or more after it (or a line end), and a new start
     within 10 s (`BROKEN_REACH`), becomes a group of kind `BROKEN`: the broken piece plus the new start. Its note
     says "stops on 'se'".
   - A 1-word restart counts when the word is a content word, not a filler, and has a pause of 0.5 s or more before
     the new start (`RESTART_PAUSE_1`).
   - Restarts are also searched from the start of a clause: after a joining word, or after a pause of 0.3 s or more
     inside a sentence.
   - Skip anything already inside a RETAKE or RESTART group.
3. **b: SAID AGAIN** (a new `find_said_again`).
   - Two lines within 60 s (`SAID_AGAIN_REACH`) become a group of kind `SAID_AGAIN` when they share either:
     - a run of 2 or more content words in order (not fillers, not joining words); or
     - the same name: a capitalised word, or a subject from `read/reader.json` when it exists.
   - Lines already in a RETAKE group are left out.
   - Note for the decider: "the same idea said again: the last one stays, unless the earlier one says more".
4. **c and d** (extend `find_fumbles`).
   - A run of 2-4 words repeated at once (the gap under `STUTTER_GAP`) becomes a FUMBLE noted "phrase said twice".
   - A single word, a pause of 0.6 s or more, then a line starting with the same word (`norm_token`) becomes a
     FUMBLE noted "stray word".
5. **l: the edges** (`said_once` in cut.py).
   - Besides the share, look at the first 3 and the last 3 real words of the removal.
   - If a run of 2 or more of them is heard nowhere in the window, it is a PROBLEM that names the words and the fix:
     move the removal's edge, or `"said_once_ok": "<why>"`.
   - This also covers removals of 2 words or fewer that sit at the edge of a longer cut.
6. **The decider and the skill.**
   - Add BROKEN and SAID_AGAIN to `.claude/agents/editkaro-take-decider.md` and the edit-video skill: keep the new
     one; a fumble he calls intentional stays.
   - When unsure, keep both and mark it `"sure": false` (rule 8).
   - Keep the added text short: the decider runs on every video.
7. **The switch.** settings.json `"takes_other_words": true`. When false, steps 2-4 are off. Document it in
   `docs/usage.md`.

## Tests
- **Unit tests** (`tests/test_takes.py`, or a new `tests/test_fumbles.py`), each a made-up Ramayan line:
  - a sentence broken on "se", then said with new words;
  - the same idea twice, sharing a name;
  - a phrase said twice ("Ravan ne Sita ko, Ravan ne Sita ko");
  - a stray word before a line that starts with it;
  - a removal whose first 2 words are said nowhere else.
  - Also: `"takes_other_words": false` finds exactly what it found before this task.
- **On real files (a copy, never fresh-test itself):**
  1. Copy only what `takes` and `cut --check` read: `project.json`, `transcript/`, `sounds.json`, `audio16k.wav` and
     `cut.json`. Put the copy in `output/fresh-test-001/`, with no video copies.
  2. Run `takes fresh-test-001` and check that it finds C1, C2, C5, C6, C8, C9, C10 and the stray word at raw
     210.95.
  3. Run `cut --check` and check that it stops at raw 222.84.
  4. Count every new group that is not one of these: those are the false alarms. Report them in "Result", and run
     on one more of his recordings if one exists in `output/`.
  5. Delete the copy afterwards.

## Docs to update
- `docs/usage.md`: the setting.
- The doc that explains the takes list (find it from `docs/README.md`).
- The edit-video skill.
- The take decider.
- CHANGELOG.md.

## Cost and risk
- **Time:** about 2-3 hours in a fresh window.
- **Main risk:** more groups means more for the decider to read (Claude usage) and more false alarms. Measure and
  report the count. If SAID AGAIN is noisy, raise the run to 3 words before adding a model.
- **No heavy jobs.** `takes` takes seconds.

## Changes while building
- **The two missing rows.** C1 (a half sentence with no pause) and C9 (the same idea in other words) are not found. A
  rule for C1 (a repeated word after a joining word, no pause needed) fired 56 times on the benchmark; for C9 the lines
  share only the video's subject. Both stay for a meaning model (separate yes, spec's own advice: words first).
- **SAID_AGAIN is a run of 3 content words, not 2** (the spec's own fallback). 2 words were the same as the video's
  subject or a name in dozens of lines. A run that 4 or more lines have is the subject and is skipped. The decision "same
  name" (reader subjects, capital letters) was dropped: names in a talk about people repeat all the time. Lines already
  taken out by another group, and a second group on the same stretch (BROKEN wins), are left out.
- **BROKEN.** The stopped piece starts where the new start's first word was said before (so the last clause, not
  the whole line); otherwise it starts at the sentence start (at most 25 words back). A mumble after the joining word (a joining
  word, then two more words, the last one unsure) counts as the stop. Needs a pause of 0.5 s after the joining word, or the mumble.
  Joining words are compared with `loose` (it keeps vowels): the sound key made Hindi "tha" the same as English "the".
  "the" is not in the list (Hindi "the" ends sentences all the time). Words marked `?` in the file ("ka?", "ko?",
  "to?", "toh?", "bhi?", "yaar?") can end a real sentence, so they count only when the new start repeats one of the
  piece's words. A piece with no meaning word ("To,") is a hesitation, not a broken sentence. No `RESTART_PAUSE_1`
  (the one-word restart): the new BROKEN rule covers it ("vah ... | Vah ...").
- **Stray word.** The spec said "a line that starts with that same word"; in the benchmark the word comes back as the
  third word of the next line ("word, | pause | two words and the word again"), so: a content word, a pause of 0.5 s, then the same word within 4
  words. No sentence end needed before it (the transcript had "hai" glued to it).
- **Phrase twice** is 3-4 words (2 words and 1 word were found before). **A stumble inside a kept take stays its own
  group** (it was folded into the retake group as a note, where the decider did not see it); inside a take that goes,
  it is still a note.
- **l, the check (`cut.py`).** Counting words nowhere in 180 s found nothing: the two words are said 22 s earlier, and
  the other 51 removals of the benchmark all had unlike words at an edge (a false start always differs from its retake),
  so a bigram or a 180 s rule flagged 65 problems. What works: two words in a row among the first (or last) 3 real words,
  neither said by anything kept within 20 s (not even alone), and the rest of the removal said again (>= 60 %). The end
  is checked only when it ends a sentence the speech model was sure of (a cut-off ending is normal). Not checked: cues,
  instructions, removals by hand, the opening, dead air, and the first/last 20 s (setup chatter). **The override is
  `"edge_ok": "<why>"`, not `"said_once_ok"`**: every decision already carries a said-once reason, so it would have
  silenced the check (the benchmark's removal had one). Result on the benchmark: 1 stop of 52, the right one.
- **`takes_other_words`** (default true) turns BROKEN, SAID_AGAIN, the phrase and the stray word off. The edge check has
  no switch, as the task said. The studio's own said-once look when he swaps a take is unchanged (share only).
- **Cost.** takes.txt on the benchmark went from about 2,900 to about 6,500 tokens (40 groups instead of 19); the
  decider text got 2 lines, the skill 3.
