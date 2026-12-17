# Spec 009: A faster full edit

Read [task.md](task.md) first. Build only the ideas he approved (task.md "Approved" names them). This spec is a plan,
not a contract: a better way found while building wins (write it under "Changes while building").

Updated 17 Dec 2026, after 010 (phases 1-4), 011 and 012 were built: the first version of this plan (15 Dec) is in git
history.

## What we know

### The clock (the test video, 14-15 Dec, from the work log)
| Step | Time |
|---|---|
| Transcription | 3 min |
| B-roll search (research, search, judges, downloads) | about 4 h |
| Searching again | 1 h 26 min |
| Critic | 55 min, 3 rounds |
| Storyboard drawing | 1-2 min |
| Small changes | often 30-60 min each (each ran `broll --place`, `polish --build` and the storyboard again; how much of it was code and how much Claude's own reading and deciding was not measured) |

### What was built since 15 Dec that touches these ideas
| Idea | Already there | Where |
|---|---|---|
| 1 Redo only what changed | the search skips a place whose `what`, `mine`, research stamp and `sources` are unchanged; `--place` uses a piece already on disk (case A) or cuts it from a whole file (case B); graphics kept by signature (2.0.0); the critic's `--again` sends only changed pictures with their neighbours | `broll.search_all()`, `assets.piece()`, `graphics.make()` (made.json), `critic.py` |
| 2 `export`, `qa` earlier | nothing: the full-edit skill runs them after the final storyboard (section 4, step 5) | `.claude/skills/full-edit/SKILL.md` |
| 3 Only this video's files | his rules wait for the wrap-up (`learn --asked`, the studio's learning round); code changes during an edit: nothing written | the full-edit, storyboard and studio skills |
| 4 Links checked at once | `research --check` refuses a link that is not a web address, or is a search or channel page; each link is then checked (`--skip-download --print`) and its 360p copy downloaded one by one inside `research.gather()`, during the search; a video the site calls gone is marked gone (010 phase 2) | `research.check()`, `research.gather()`, `assets.given_sources()`, `library_files.failed()` / `skip_gone()` / `web_length()` |
| 5 A plain search first | mostly another way: the library first (010 phase 3: a covered place gets no internet search, a covered person no researcher), the search steps (011 phase 4: one search at a time, judged by the titles, stopping at the first with enough), the search memory (011 phase 5: what failed is skipped); `"research": "quick"` for no researchers at all | `libraryfirst.py`, `searchsteps.py`, `research.mode()` |
| 6 3 downloads at once | nothing: every download runs one at a time (the 360p search copies, the pieces in `--place`, the GIF and video sites of 012) | `assets.search_copy()`, `assets.piece()`, `broll._fetch_source()`, `broll.place()` |

### Research (17 Dec)
- **Several YouTube downloads at once.** No official yt-dlp advice on a safe number was found. A wrapper for parallel
  downloads (yt-pdlp, https://pypi.org/project/yt-pdlp/) puts the useful range at 4-8 workers and names YouTube's
  per-address limit (HTTP 429) as the bottleneck, not the computer; another (yt-dlpp, https://pypi.org/project/yt-dlpp/1.0.1)
  warns that parallel YouTube downloads may not shorten the total time when the internet line is the limit. A
  troubleshooting guide (https://www.videoproc.com/resource/yt-dlp-not-working.htm) lists "Sign in to confirm you're
  not a bot" next to 429 as what too many requests bring. So: 3 at a time, back to 1 at the first 429 or sign-in check,
  and measure before calling it faster.
- `-N` / `--concurrent-fragments` is about pieces of one video, not several videos: not this idea.
- Found on the way, not this task: yt-dlp 2026.08.19 drops Python 3.10 (https://github.com/yt-dlp/yt-dlp/releases),
  and EditKaro says 3.10-3.13. A computer on 3.10 keeps an older yt-dlp. Worth a line in `docs/installation.md` later.
- **The library's database** is SQLite in WAL mode with a 30 s busy timeout and `BEGIN IMMEDIATE` (`library._open()`),
  made for several steps at once. A connection can't be shared between threads: each worker opens its own, or the
  workers only download and the main thread writes the records.

## The plan (one window, one commit per idea, only the approved ones; in this order)

### 2. `export` and `qa` before the final storyboard (skill text, minutes)
- full-edit skill, section 4: after the critic's last round, `export` (the Resolve files, no edit copies) and `qa`;
  a FAIL is fixed before `storyboard`; qa's "check" lines are named in the message that sends the page.
- After his yes: `export` and `qa` again only if his answers changed the timeline; otherwise straight to `resolve`.
- The edit-video skill's steps 4-5 say the same for a full edit.

### 3. During an edit, only that video's files (skill text, minutes)
- full-edit, storyboard and studio skills: during an edit, change only `output/<project>/` (and the library through
  EditKaro's own commands). A bug or a missing feature in EditKaro itself: a line in `output/<project>/later.md` (what,
  where, his words if any) and one line to him; it becomes a vision task after the wrap-up.
- The exception: the edit can't go on (a crash with no way around): ask him in one line, "fix it now (about N min) or
  go around it?"
- The wrap-up (the studio skill's learning round) reads `later.md` and offers its lines as tasks.

### 6. 3 downloads at a time
- **Prefetch, not a new search order.** The logic stays as it is; before each loop that downloads one by one, the
  same files are fetched together, and the loop then finds them on disk (case A, instant):
  - `research.gather()`: the search copies of a subject's links and its searches' chosen results;
  - `broll._step_sources()`: a step's chosen results (after the titles are judged, as today);
  - `broll.place()`: every piece the layout needs (`assets.piece()` with the same arguments), then the loop as today;
  - 012's GIF and video sites: the files of the chosen results.
- A small helper (`assets.fetch_many(jobs, at_once)`): a thread pool of `settings "downloads_at_once"` (3); each job
  is the existing function (`search_copy`, `piece`, ...), so cases A-E, the same-video check and "gone" all stay.
- **Back-off:** a job whose yt-dlp words say 429 / "Too Many Requests" or the sign-in check (`youtube.SIGN_IN`) sets a
  shared flag: the pool drops to 1, waits 60 s (then 2, then 5 min at most), and the job is tried again once. The
  sign-in check keeps today's handling (the cookies file, `youtube.run()`).
- **The database:** workers only download; `_after_fetch()` and `remember()` run in the main thread after each job
  returns (or each worker opens its own connection: whichever the code makes simpler; tests for both writes landing).
- Memory: 3 yt-dlp processes and their ffmpeg merges, a few hundred MB together. Network, not a heavy job (rule 6),
  but not started while transcription or a render runs.

### 4. Links checked at once
- At the end of `broll --research --check` (no PROBLEM left): every link of every research-NN.json, 4 at a time,
  `yt-dlp --skip-download --print "%(title)s\t%(channel)s\t%(duration)s\t%(height)s"` (60 s each at most). GIPHY,
  Tumblr, X and page links: one plain web request each (the status code).
- What comes back goes into the library record (`remember()`: title, channel, length, height), so
  `given_sources()` skips its own check later (it already does when title and height are known).
- **Dead** (the site's own words, as `library_files.failed()` decides: removed, private, unavailable): dropped from
  that subject's links, with a line "dropped: <title or link> (<the site's words>)", and marked gone (010 phase 2). A
  network error is never dead: the link stays.
- **Long** (over 60 min): kept, with a line "long: <title> (2 h 10 min): a big download for its small copy" (warn,
  never block). A wrong-looking length for its `kind` (a "scene" of 3 hours) the same.
- `settings "check_links": false`: as today.

### 1. Redo only what changed (measure first)
- **Measure** on a copy of the test video's small files (plan, picks, finds, timeline, polish.json, project.json,
  transcript, the storyboard's answers) in a temporary `output/` folder, with a **temporary copy of the library
  database** (as 010's real checks did: `--place` writes uses), never his real one; media paths stay pointing at the
  pieces on disk (read only, no download). Time `broll --place`, `polish --build`, `storyboard`, each twice (the
  second run is what a small change costs). Delete the folder after.
- **Then only what is slow** (over a minute on its second run):
  - the storyboard: each still named by a signature of what is on screen at its moment (V1 piece and its zoom, the V2,
    V3, V5, V6 items, the blur), reused when the file is there; `still()` already caches within one run;
  - `polish --build`: the music bed (`build_bed()`) and the pictures it makes, kept when their inputs' signature is
    unchanged (as graphics do);
  - `broll --place`: likely quick already (pieces on disk); `probe()` results kept by file if it is not.
- `settings "rebuild_all": true`: everything rebuilt, as today.
- If the three together take under 2 minutes on their second run: no code; "dropped" with the times in "Result".

### 5. A plain search first: dropped (17 Dec, his answer)
Not built. If it comes back later, as a new task: researchers only for subjects with a place the library and the plain
search's titles leave empty; `"research": "when_needed"`; measured with `--research --dry` counts before and after.

## Tests
- 2, 3: `tests/test_docs.py`-style checks that the skills say it (the order export, qa, storyboard; `later.md`).
- 6: the pool runs at most N jobs at once (a stand-in download that sleeps); a 429 drops it to 1 and retries once;
  the sign-in words do the same; `downloads_at_once: 1` is today's order exactly; the records all land in the
  database (two threads, a temporary library).
- 4: dead / network error / long / fine with stand-in yt-dlp answers (no internet in tests); a dead link is dropped
  and marked gone, a network error is not; `check_links: false` changes nothing.
- 1: a still reused when nothing on screen changed, made again when one item at its moment changed; the bed kept and
  rebuilt the same way; `rebuild_all: true` rebuilds all.
- Made-up Ramayan examples only (never the test video's people in tests or docs).
- Timing: 1 on the copy (no download); 4 and 6 with a download test of about 20 public clips (a few hundred MB) only
  after his go-ahead in that window, before and after, in "Result".

## Docs to update
- `docs/usage.md`: `downloads_at_once`, `check_links`, `rebuild_all` (only the ones built).
- The full-edit, broll, storyboard, studio and edit-video skills.
- CHANGELOG.md (2.1.0, being built), CLAUDE.md's status line, `vision/README.md`'s list.

## Cost and risk
- **Time:** 2 and 3 about 15 minutes; 6 about 1.5 h; 4 about 1 h; 1: 20 minutes to measure, 1-2 h only if a step is
  slow. About 3-4 hours in all, one window.
- **Risk:** 6: YouTube may slow down sooner with 3 at once: the back-off and the setting; and on a slow internet line it
  saves little (measured). 4: a link that only fails for a moment (network) must never be dropped: only the site's own
  words drop it. 1: a still reused when it shouldn't be shows him an old picture: the signature takes everything drawn.

## Changes while building

Built 17 Dec 2026 on `develop`, in the planned order 2, 3, 6, 4, 1, one commit each.

- **2:** the caption check (`run.py captions`) moved before the final storyboard too, with `export`, `qa` and
  `qa --listen`, so every automatic check has run when he sees the page.
- **6:**
  - The helper lives in its own file, `editkaro/downloads.py` (`fetch_many`, `prefetch`, `ready`), not in
    `assets.py`.
  - A fetched-ahead result is not found "on disk (case A)" alone: each function (`search_copy`, `piece`,
    `link_video`, `giphy_file`, `_keep_gif`, `video_info`, `web_media`) first asks `downloads.ready()` for the result
    of the same call (the same arguments, defaults included). So a download that failed in the pool is not tried
    again in the loop, and a stub in a test is called exactly as before.
  - `_video_sources` runs every search of a round first and then the downloads, in the same order as before.
  - Each worker opens the library's database for itself (WAL, built for 010); nothing moved to the main thread.
  - The tests run one at a time unless a test turns the pool on (`EDITKARO_DOWNLOADS=one` in the test runner), so
    the older tests that stub one function stay as they were.
  - Two downloads of one video never run at once (a "group" per video: its jobs run one after another).
- **4:**
  - The check runs in `broll --research --check` after `research.check()` finds no problem (`research.check_links`),
    not inside `research.check()`, so `check()` stays a quick look at the files.
  - A page link (a GIF page, X, Tumblr) is dead only on 404 or 410; a 401/403 or anything else keeps it. Links of the
    kind "picture" or "video" (a file) are not looked at: the search fetches them as before.
  - A dropped link is kept in its answer under `"dropped_links"` with the site's words, not deleted.
  - "Long" has a limit per kind: 60 min for anything, 20 min for a "scene", 30 min for a fan edit, 5 min for a GIF.
  - One look at a page waits 60 s at most (`assets.INFO_TIMEOUT`; was 300 s inside `given_sources`).
- **1:**
  - Measured on a copy of the test video's files (`output/ft-measure-009`, deleted after) with a copy of the
    library's database and the internet blocked. 29 of its B-roll files had been deleted by an earlier clean-up:
    grey stand-ins of the same length and size took their place (the timing does not depend on what a picture shows).
  - The second run (the cost of a small change): `broll --place` 3.3 s, `polish --build` 107.7 s, `storyboard` 48.7 s
    (2 min 40 s together, so not dropped). Only `polish --build` was over a minute, and not because of the music bed
    the plan guessed: 98 of its 108 s were the 3 hand effects (hearts, love, heartbeat) drawn again every build, 341
    4K pictures and their ProRes file. The held last frame took 7.6 s more.
  - So the effects (`effects.render`, `made.json` in the effect's folder; its fingerprint takes the kind, size, frame
    rate, place, length, zoom and the drawing code itself) and the held last frame (`polish.hold_clip`,
    `hold.json`) are kept from the last build when nothing they depend on changed, as the graphics already were. The
    storyboard (under a minute) and `--place` were left as they are.
  - `"rebuild_all": true` also makes the graphics draw again (it skips their `made.json` and `cut.json` too).
