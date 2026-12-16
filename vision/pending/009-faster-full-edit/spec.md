# Spec 009: A faster full edit

Read [task.md](task.md) first. Build only the ideas he approved (task.md "Approved" names them). This spec is a plan,
not a contract: a better way found while building wins (write it under "Changes while building").

## What we know

### The clock (benchmark, 14-15 Dec, from the work log)
| Step | Time |
|---|---|
| Transcription | 3 min |
| B-roll search (research, search, judges, downloads) | about 4 h |
| Searching again | 1 h 26 min |
| Critic | 55 min, 3 rounds |
| Storyboard drawing | 1-2 min |
| Small changes | often 30-60 min each, because each ran the whole chain again (`broll --place`, `polish --build`, storyboard) |

### Research to do while building
- **Downloads at once:** yt-dlp runs one process per clip. Three processes at a time need no new library. YouTube
  may slow or block many requests at once (HTTP 429), so keep it at 3 and back off on 429. Check yt-dlp's current
  advice on rate limits before choosing the number.
- **Checking links:** `yt-dlp --simulate` / `--print` reads a link's title and length in about a second, with no
  download.
- **Redo only what changed:** EditKaro already skips graphics whose inputs are unchanged (2.0.0). The same idea, an
  inputs hash per beat, can apply to `broll --place` and the storyboard stills.

### The code today
- `editkaro/broll.py`: the search, the downloads (one at a time), `--place`.
- `editkaro/polish.py`: `--build`.
- `editkaro/storyboard.py`.
- The skills set the order: full-edit, broll, storyboard.

## The plan (one commit per idea, only the approved ones)
1. **Redo only what changed.** An inputs hash per beat (its plan items, picks, polish entries). `broll --place`,
   `polish --build` and `storyboard` rebuild only the beats whose hash changed. Setting `"rebuild_all": false`.
2. **`export` and `qa` earlier.** In the full-edit skill, run them before the final storyboard and show what they
   found on the page. Skill text only.
3. **Fix only that video's files during an edit.** Skill text: during an edit, a lesson becomes a note for the
   wrap-up (his rule, "Rules wait for the wrap-up"). Code changes come later through a task here.
4. **Links checked at once.** After `broll --research --check`, run `yt-dlp --simulate` on every link, 4 at a time.
   A dead link is dropped, and a wrong length (a 2-hour stream) is noted.
5. **A plain search first.** For each place, the plain search runs first. The researchers run only for subjects whose
   places found nothing the judge would take. Setting `"research": "when_needed"` (today "deep").
   - Measure on the benchmark: how many places the plain search alone would have filled.
6. **3 downloads at a time.** A small pool of 3, with a back-off on HTTP 429. Setting `"downloads_at_once": 3`.
   - Network, not memory: it doesn't break the one-heavy-job rule. Check RAM anyway.

## Tests
- Unit tests per idea (the hash changes only for the changed beat; the pool runs 3; a 429 backs off).
- Timing on a copy of fresh-test, for steps that need no download (place, build, storyboard): before and after.
- Downloads only with his go-ahead.

## Docs to update
- `docs/usage.md` (each setting).
- The full-edit and broll skills.
- CHANGELOG.md.

## Cost and risk
- **Time:** ideas 2-3 are minutes (skill text), 1 and 5 are 2-3 hours each, 4 and 6 about 1 hour each.
- **Risk:** idea 5 can find fewer of the best clips. Measure before making it the default.

## Changes while building
