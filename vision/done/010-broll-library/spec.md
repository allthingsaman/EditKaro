# Spec 010: A B-roll library that remembers



Read [task.md](task.md) first. This spec is a plan, not a contract: a better way found while building wins (write it

under "Changes while building"). It is built in **five phases, one fresh window each, in order** ("Build

vision/pending/010-broll-library, phase 1"). Each phase ends with its tests, a commit, and a line in "Result".



## What we know



### Research (16 Dec 2026)

- **SQLite, not JSON, for records that change often.**

  - SQLite's own guide recommends a database file as an application's file format: one file, safe writes, several

    programs reading and writing without harm (https://sqlite.org/appfileformat.html, https://sqlite.org/aff_short.html).

  - A benchmark from December 2026 rewrote a JSON file on every write. 5,000 writes took about 47 s, against well

    under a second for SQLite in WAL mode

    (https://www.blog.brightcoding.dev/2026/12/11/sqlite-vs-json-files-1-million-writes-benchmark). It is one author's

    test, but it is the same pattern as our `index.json` today.

  - **Nothing to install.** SQLite comes with Python. EditKaro's `.venv` has SQLite 3.50.4, with **FTS5** (full-text

    search with BM25 ranking), checked on his computer.

- **Words and meaning together.**

  - The usual local way: FTS5 for words, a vector search for meaning, and the two lists joined by **Reciprocal Rank

    Fusion** (https://simonwillison.net/2024/Oct/4/hybrid-full-text-search-and-vector-search-with-sqlite/,

    https://dev.to/soytuber/building-a-hybrid-rag-in-200-lines-sqlite-fts5-sqlite-vec-rrf-38h1).

  - **No vector database is needed at our size.** A plain exact scan is enough up to many thousands of rows

    (https://pypi.org/project/litesearch/0.0.32/). We have 2,666 moments now, and perhaps 30,000 after 50 videos.

    numpy (already installed) compares 30,000 vectors in milliseconds.

  - sqlite-vec would be an extra package, for no gain at this size.

- **A meaning model for Hinglish.**

  - **indic-e5-small** (https://huggingface.co/cidcodes/indic-e5-small) is 47 M parameters, distilled from

    multilingual-e5-small. It is trained so that romanised and mixed Hinglish lands near the same words in Hindi

    letters, and it comes as an ONNX file.

  - **EmbeddingGemma** (308 M, https://huggingface.co/blog/embeddinggemma) is stronger in general, but bigger, with no

    Hinglish numbers.

  - **Nothing new to install either way:** onnxruntime and tokenizers are already in `.venv`.

  - It covers other Indian languages too, so downloading it needs his yes (rule 7), as task 001 noted. One model would

    serve both (001's C9 and this library).

- **yt-dlp** names every video by its site and its id (`%(extractor_key)s` + `%(id)s`). That is the reliable way to

  tell that two links are the same video, whatever the file name. Its error words ("Private video", "Video

  unavailable", "This video has been removed") tell a gone video apart from a network failure.



### The code today

- **`editkaro/assets.py`, the library (since 0.3):**

  - `library()` (~46) is `~/.cache/editkaro/assets` (settings `asset_library`).

  - `index()` / `save_index()` (~52) load and rewrite the whole `index.json` on every `remember()` (~60).

  - Folders: `yt/<id>/`, `x/<post>/`, `web/<hash>/`, `wikimedia/`, `tmdb/<id>/`, `giphy/`, `stock/`, `mine/`.

  - In a YouTube folder:

    - `search.mp4` is a 360p copy to look through (`search_copy` ~242);

    - `piece-<a>-<b>.mp4` are the pieces used, at full quality, with 2 s of room on each side (`piece` ~273);

    - `frames.json` / `frames.npy` are the fingerprint and the shots (`moments.fingerprint`);

    - `map.json` holds the described stretches.

- **`editkaro/research.py`, the maps (1.5.0):**

  - `save_map` / `load_map` (~151-226): stretches with a, b, who, what, mood, shot and bad, by Gemini or a judge.

  - `library_for(names)` (~235) finds mapped sources by `who`, and up to 4 join a subject's pool.

  - **Gap:** `library_source` (~460) needs the video file (`gemini.video_file`). A deleted `search.mp4` means the map

    is never used again.

- **The researchers' answers stay in the project:** `output/<project>/broll/research/research-NN.json` (`rdir` ~50),

  and `pools.json`. A later video never sees them.

- **Uses:** `broll.py` ~2118 appends `{project, item, date}` to an asset's `used`, and sets `in_use`. It keeps no line,

  no why, no layout, no outcome.

- **Forgetting:**

  - `assets.clean()` (~769) removes expired and over-limit assets *and their records* (`del ix['assets'][aid]`).

  - `cleanup.py` (~265) does the same for a project's own downloads ("the library forgets it").

  - Both lose the research. The 6-month expiry of TMDB data (`TMDB_DAYS`, their terms) must stay.

- **Pieces are referenced in place.** The timeline and the Resolve build point at the library's files, so a deleted

  piece shows offline in an old Resolve project.

- **His other signals, all per project:**

  - `learn --asked` and `studio/corrections.jsonl` (his changes);

  - the storyboard answers (`storyboard/first-replies.json`, `replies.json`);

  - the critic's findings (`critic/r*/`);

  - `learn` after export (what stayed in his final edit).



### The evidence (local, never on GitHub)

- The library on his computer, 16 Dec 2026:

  - 771 sources: 316 YouTube, 276 TMDB, 146 Wikimedia, 31 GIPHY, 2 X;

  - 3.52 GB on disk;

  - 50 maps with 2,666 stretches;

  - 316 search copies and 143 pieces;

  - 2,075 use records from 4 projects;

  - `index.json` 652 KB.

- `output/fresh-test/broll/` (plan.json, research/, pools.json, picks.json) is the test for phase 3. Use a copy;

  never change `output/fresh-test`.



## The plan



### A. The database: SQLite plus the files on disk

| | JSON files (today) | SQLite | **SQLite + files (chosen)** |

|---|---|---|---|

| Records that change often | the whole file rewritten each time | a row at a time | a row at a time |

| Two downloads at once | can lose a change | safe (WAL) | safe |

| Search by words, filters | read it all | FTS5 and indexes | FTS5 and indexes |

| Videos and pictures | files | (blobs: no) | files, as today |

| Nothing new to install | yes | yes (Python's own) | yes |

| A person can read it | yes | with a tool | `library --to-json` writes a readable copy |



- **Where it lives:** `~/.cache/editkaro/library.db` (settings `"library_db"`). It sits **next to** the downloads folder,

  not inside it. Deleting the downloads folder (or pointing `asset_library` at another drive) never touches the

  research.

- **Safe and kept:** WAL mode, one transaction per change. A backup is made with SQLite's backup API at the start of

  every `broll` run, keeping the last 5 (`library-backups/`). It takes seconds.

- **Size:** about 1-2 KB a moment with its search words. After 50 videos, about 30-60 MB.

- **Moving to a new computer:** copy `library.db` too (docs/installation.md, section 5).

- **No mass move of files:** the folders stay as they are. Paths are stored relative to the downloads folder, so the

  folder can move.



### B. What is kept, and how the records join

```

sources         one row per thing found online: a video, a GIF, a picture

  id            'yt:<id>', 'x:<post>', 'web:<hash>', 'giphy:<id>', 'wikimedia:<file>', 'tmdb:<id>-<n>', 'pexels:<id>' ...

  platform, platform_id, url, title, creator, official, fan, kind (trailer, song, scene, fan edit, scene pack, gif, picture ...)

  duration, best_height (the best quality the site offers), licence, credit_line, expires (TMDB's 6 months)

  about         the whole video in a few lines: what it is, its vibe (playful, glamorous, dark ...), who is in it, its

                quality (sharp, a logo, text burnt in), written by whoever looked at it (Gemini, a judge, a researcher)

  looked        what was seen but not picked, and why ("the wrong person", "a studio logo", "too dark"): so a later

                video skips it, or picks it when that is what it needs

  discovered, downloaded, checked (dates)

  status        'ok' | 'gone' (gone_why: the site's own words) | 'replaced' (replaced_by: another source)

subjects        a character, a person, a film, a show, a franchise or a topic

  id, kind, name, aliases (other spellings, Hindi letters), note

subject_links   (a, how, b): a character played_by a person; a character in a film; a film part_of a franchise

source_subjects (source, subject)       what a source is about (the search, the researcher, its map)

moments         a stretch worth using (today's map stretches): the "extracted clips" of your message

  id, source, start, end, who (seen), what (the scene), action, details (faces, expressions, colours, text on screen)

  mood, shot (close or wide), quality (1-5) and bad (a logo, burnt-in text, blurry), by (gemini, judge, researcher), made

moment_subjects (moment, subject)

files           the copies on this computer (their own life: deleting one never deletes a record)

  id, source, kind ('search' 360p, 'piece' full quality, 'video', 'gif', 'picture', 'frames', 'sheet', 'thumb')

  path (inside the downloads folder), start and end in the source (pieces), height, bytes, checksum (BLAKE2b, Python's own)

  present, verified, made

research        what a researcher found about a subject, for any later video

  subject, project, date, need, films (where the best footage is), links (url, kind, why), searches, notes

projects        name, video name, genre, mood, made, exported

uses            one row per place a project used a moment or a source

  project, item (P12), source, moment, source_in, source_out, edit_from, edit_to

  line (L34 and its words), layout (full, beside, corner, ring, pile), why (the judge's reason)

  status        'placed' | 'approved' | 'replaced' | 'removed' | 'in_final'

use_events      what happened to a use: you approved it, replaced it or removed it (your words); the critic flagged it

                (its kind); it stayed in your final edit

words (FTS5)    a moment's what, who, action, details, mood, tags, its subjects' names and other spellings, the source's title

vectors         (phase 5) moment, model, vector

```

- One source has many moments. One moment can be used by many projects (`uses`). Its file is never copied for a

  project.

- A **source's** details are kept once. Its moments refer to it.



### C. Files: missing, gone, double, and space

**Names and doubles.**

- A source's id is the site's own id, never the file name. Every link is turned into one id before downloading:

  - youtu.be, `/shorts/`, `/embed/` and `/live/` all become `yt:<id>` (`YT_LINK`, as today);

  - X posts become `x:<post>`;

  - other sites use yt-dlp's `extractor:id`.

- If the id is already in `sources`, the download is skipped, even when it was found in another project.

- A picture found at two addresses is caught by its checksum.

- **The same video uploaded again by someone else** (another id, the same pictures) is spotted by the frame

  fingerprint we already make (`frames.npy`): phase 3, as a hint to the judge ("looks like a copy of yt:..."), never

  a block.



**Whole videos are never kept at full quality (as today).** EditKaro keeps:

- a small 360p copy, to look through;

- the full-quality **pieces** it used, with 2 s of room.



A whole 10-minute video at 1080p is 200-500 MB, so it is not kept. Your cases A-E, in EditKaro's terms:



| | On disk | What EditKaro does |

|---|---|---|

| A | the piece is there | uses it; no download |

| B | the piece is missing; a full-quality file covers it (an X or web `video.mp4`, a bigger piece) | cuts it from that file with ffmpeg; no download |

| B' | the piece is missing; only the 360p copy is there | fetches **only those seconds** again at full quality (`--download-sections`, as `piece()` does today). The 360p copy can't give a full-quality clip |

| C | the piece is there; the 360p copy is missing | uses the piece. The 360p copy is fetched again only if a judge must look through the whole video again. The fingerprint and the map's times stay valid |

| D | nothing is on disk | fetches again from the saved link, then checks it is the same video: the same id, the duration within 1 s, a few frames matching the saved fingerprint. If the frames differ (re-edited upload), its moments are marked "times may be off" and a judge looks again. Then the pieces are cut again and `files` is updated |

| E | the site says it is gone (private, removed, blocked in India, sign-in needed) | status `gone`, with the site's words and a date. **Nothing is deleted.** A piece still on disk can still be used (C). A place that needs it gets a normal search for another source; `replaced_by` records which. Checked again after 30 days (some come back). A network error or a time-out **never** marks a video gone |



**Checking files.**

- Every use does a quick check: the file exists, and its size is unchanged.

- `library --check` also reads each file's duration with ffprobe, and finds files nobody knows about.

- `library --check --deep` also checks every checksum.

- Missing files are marked, never forgotten.



**Space** (always asked first, like `cleanup`):

- `library --space`: the space by kind (360p copies, pieces, pictures, GIFs, fingerprints, sheets), and the 20 biggest

  sources.

- `library --clean` suggests, in this order, and deletes only after your yes:

  1. 360p copies of sources unused for 60 days (they come back in a minute when needed);

  2. sheets and thumbnails;

  3. pieces of projects already cleaned up.

- **Never deleted:**

  - a file a project in `output/` still points at (Resolve would show it offline);

  - a moment kept in a final edit, or used in 2 or more videos (your favourites);

  - anything you marked with `library --keep <source>`;

  - any record.

- `asset_cache_gb` (30) stays: past it, `broll` says so in one line and suggests `library --clean`.

- `cleanup <project>` after export deletes that video's own files, but **no longer forgets them** (today

  `cleanup.py` ~265 deletes the record).

- **TMDB's terms** still apply: their data is removed after 6 months, record and file. That is the one exception,

  written in `docs/assets-and-copyright.md`.



### D. Finding what was researched before

For every place in a new plan, its candidates from the library:

1. **The subject.** The place's person or film, its other spellings, and what is linked to it: a character finds its

   actor's footage and its film's, a film finds its characters. Name matching reuses `assets.names_it` and

   `research.mentions` (whole words, Hindi letters by sound).

2. **Words.** FTS5 with BM25 over the moment's words, from the place's `what` and `look_for`. A small list

   `data/library_words.txt` adds related words, Hinglish included:

   - pyaar = love = romantic;

   - takat = power = magic;

   - cute = sweet = smiling;

   - ladai = fight = battle.

3. **Fit.** The existing `_fit()`:

   - the mood against the video's (a playful video never gets crying or grim scenes);

   - close or wide;

   - long enough for the line (your rule: the clip lasts as long as its explanation);

   - not marked bad.

4. **Used before.** Shown, never hidden: "used in <project> (date); you kept it" / "you replaced it: <your words>".

   - A moment used in your last 3 videos, or replaced by you, moves down a little: viewers notice repeats.

   - It is never blocked.

5. **The best 2-3 go to the judge**, among the fresh candidates, as `MAP_SHOWN` does today. **The judge looks at the

   pictures and decides.** The library only suggests.

6. **Phase 5:** meaning, from the model's vectors, joined to the word ranking by Reciprocal Rank Fusion.



**The order for every place (his words, 16 Dec: the library is a shortcut, never a replacement for the search):**

1. **The library.** A place with a good library fit (step 3 above passes) goes to the judge with its library

   moments. When the judge takes one, that place gets no internet search.

2. **The internet, as today.** A place with no good fit in the library, or whose library moments the judge turned

   down, goes to the normal search: the researchers, his links first, official videos, fan edits, scene packs, then

   GIFs. A turned-down place is searched right away, in the judges' existing look-again round, not left for a later edit. The judge's reason is kept in

   `looked`.

3. **Him.** A place the internet can't fill either gets the purple "still needed" card and a line on the to-do list,

   as today. The links or files he gives are searched first (task 003) and kept in the library as sources. They

   count as "his link" only for the video he gave them for, as today.



So the library never stops a search that is needed. It only skips the searches whose answer it already knows.



### E. Who uses the library (your names -> EditKaro's helpers)

| Your name | In EditKaro | What changes |

|---|---|---|

| Creative Planner | `editkaro-broll-planner` | One line per person: "in your library: 3 sources, 41 moments (playful 12, action 9), used in 2 videos". It still plans from your words, never from what is on disk. |

| B-roll Researcher | `editkaro-broll-researcher` | Its input starts with "ALREADY IN YOUR LIBRARY": the earlier research on that person (films, best sources, links, searches, with dates), the sources with their moments by mood, the ones gone. It searches the web only for what is missing. A person whose places all have a good fit gets no web research (`"library_first": true`). Its answer is saved to `research`, for every later video. |

| Video Understanding | `editkaro-video-reader` (your recording); the source maps (Gemini or a judge) | The reader is unchanged. The names it finds, with the spellings you correct after `captions --names` (task 002), become `subjects` and their other spellings. The maps become `moments`, as now, but in the database. |

| B-roll Selection | `editkaro-asset-judge` | It gets library moments as candidates with their history ("used in ..., you replaced it"). It decides by the pictures, as always. Its reason goes to `uses.why`. Its maps of whole sources become moments. What it saw in a source it looked at (the vibe, who, the quality), and why it passed over a candidate, are kept too (`about`, `looked`): everything known about a video stays, used or not. |

| Editing | `broll --place`, `polish --build`, the Resolve build | Points at the library's files, never a copy. Writes `uses` (where, which line, layout, why). |

| Critique Agent | `editkaro-critic` | A finding on a picture (the wrong person, the wrong mood, too short) becomes a `use_event`. A moment flagged "the wrong person" by two critics is marked bad in the library. |

| You | the storyboard answers, `learn --asked`, `learn` after export | approved, replaced or removed (your words), and what stayed in your final edit, as `use_events`. Patterns ("you replaced 3 grim Ravan clips with playful ones") are shown to the planner and the judge as a hint for a similar video. A rule only with your yes, as today. |



### F. The phases

| Phase | What | Reuses | Build time (a fresh window) | Difficulty | Needs | Risk | Tests |

|---|---|---|---|---|---|---|---|

| 1. The database | `editkaro/library.py`: the tables, WAL, backups. Moves `index.json`, every `map.json` and the shots from `frames.json` into it (a dry run first, then the counts compared). `assets.index()`, `remember()` and `save_index()` keep their names but use the database, so the 30-odd callers work unchanged. Cleaning deletes files, never records. `library` and `library --to-json`. | assets.py, research.py's maps | about 1.5 h | high: the heart of the B-roll search | none | a mistake breaks a full edit. Guards: the same answers as before, checked on a copy of his library's JSON files; the old `index.json` kept; `test --full` | the move on a made-up library and on a copy of his JSON files (not the 3.5 GB of videos); the counts are equal; every existing B-roll test passes unchanged |

| 2. Files that come and go | the `files` table, checksums, `library --check [--deep]`, cases A-E with the same-video check, `gone` from the site's words only, `--space`, `--clean` (asked first), `--keep`, `cleanup` keeps records | `piece()`, `search_copy()`, `moments.fingerprint`, `youtube.run` | about 1 h | medium | phase 1 | a video wrongly marked gone (only the site's own words count; checked again after 30 days) | cases A-E with tiny made-up videos and a fake download (no internet in the tests); one real public clip fetched again by hand |

| 3. The library first | `subjects` and their links, the researchers' answers kept, FTS5 with `data/library_words.txt`, the ranking in D, "ALREADY IN YOUR LIBRARY" in the researcher's input, people fully covered skip the web, `broll --research --dry` (what it would search) | `library_for`, `map_candidates`, `_fit`, `names_it`, `mentions` | about 1.5 h | high | phases 1-2 | the same clips in every video (moved down when used recently); a name taken for another ("Ram" the name, "RAM" the word): whole words only, the kind of subject checked | on a copy of fresh-test's plan: places with a library candidate, people skipped, web searches before and after, all written in Result. The judge's picks are not run (that would be Claude's time); the before and after lists are compared by hand |

| 4. Each video's story | `uses` with where, which line, why and layout; `use_events` from the storyboard answers, `learn --asked`, the critic and `learn` after export; `library --history <name>`; the patterns as hints | broll.py ~2118, learn.py, critic.py, storyboard.py | about 1 h | medium | phases 1-3 | a hint read as a rule (it is shown as "you did this before", never followed blindly) | made-up project histories; a pattern needs 3 or more of the same change |

| 5. Search by meaning (**your separate yes**: given 17 Dec 2026) | indic-e5-small (ONNX, about 50-200 MB once), vectors for every moment, Reciprocal Rank Fusion with the words | onnxruntime, tokenizers, numpy (installed) | about 1 h | medium | phases 1-3; the download | it finds no more than the words do: measure first. It is kept only if 30 made-up requests find more right moments than words alone | the 30 requests' results, words alone against words and meaning |



**Total:** about 5-6 hours of building, one phase per window, phases 1-4 in order, 5 only after your yes.



**Task 011** (learning and smarter searches, 16 Dec) adds tables to this database. Phase 4's `use_events` are 011's

`findings` (one table). Read [011's spec](../../done/011-learning-and-smart-search/spec.md) before building phase 4. 011 also

suggests an order for building both tasks.



- **Each phase can be used when it is done:**

  - phase 1 changes nothing you see, except the `library` command;

  - phase 2 protects the research;

  - phase 3 is the speed-up;

  - phase 4 is the history.

- **It works with task 009**, if you approve it:

  - 009's 3 downloads at a time are safe only on a database (phase 1);

  - 009's plain YouTube search first runs after the library has had its say.



## Tests

- **Unit tests:** `tests/test_library.py`, one section per phase, with a made-up library in a temporary folder

  (Ramayan sources: Hanuman's leap, Sita in the Ashok Vatika, Ravan's laugh) and tiny ffmpeg test videos. No real

  download in the tests: the download is a stand-in function.

- **The check on real files:** on a copy of his library's JSON files (`index.json`, the maps, the frames lists, a few

  MB) and a copy of `output/fresh-test/broll/`, in `output/fresh-test-010/`. Deleted afterwards. Never change

  `output/fresh-test` or the library itself until phase 1's move is checked on the copy.

- Count and report the wrong hits (a moment of the wrong person, a wrong mood). Don't tune the numbers to one video.



## Docs to update

- `docs/phase-3-broll.md` (the library first, in simple words);

- `docs/usage.md` (the `library` command, the settings `library_db`, `library_first`, and later `library_meaning`);

- `docs/assets-and-copyright.md` (fetching again, gone videos, TMDB's 6 months);

- `docs/installation.md` (section 5: copy `library.db`);

- `docs/research.md` (why SQLite, why no vector database, the model);

- the broll and full-edit skills, and the researcher's and the judge's helper files;

- CHANGELOG.md;

- CLAUDE.md (the status line).



## Cost and risk

- **Claude usage.** Each build window is medium sized. Running it adds about 300-600 tokens a researcher input (the

  library summary). It saves web searches, downloads, and the judges' time on sources mapped before. The more videos,

  the bigger the saving.

- **Heavy jobs.** The move takes seconds. Fetching again happens only when a place needs it (one at a time). The

  meaning vectors for 3,000 moments take about a minute on the processor (phase 5).

- **Copyright and site rules:** as today (`docs/assets-and-copyright.md`):

  - only what is needed is downloaded;

  - a gone video is never fetched from a copy uploaded by someone else without the judge seeing it as a new source;

  - credits keep their source;

  - warn, never block.

- **Privacy.** `library.db` holds your project names and the lines B-roll covered. It stays in `~/.cache`, never on

  GitHub, never sent anywhere.

- **The biggest risk is phase 1** (it replaces how every B-roll step remembers). That is why it changes nothing you

  see, keeps the old file, and must give the same answers as today on a copy of your library before it is switched

  on.



## Changes while building



### Phase 1 (16 Dec 2026)

- **Each record is kept whole** in its row (`sources.data`, as index.json had it), with its main fields copied into

  columns for searching. Why: a lossless move (every field, also ones added later), so `assets.index()` gives exactly

  what it gave before and `--to-json` writes it back.

- **Uses: the same place used again the same day is one use.** His 2,075 use records were 168 places: every

  `broll --place` appended the same `{project, item, date}` again. The other fields of the spec's `uses` come with

  phase 4 (the schema has a version number; later phases add their tables and columns then: `files`, `subjects`,

  `research`, `projects`, `use_events`, the words index).

- **A newer map keeps the old one** (`moments.latest = 0`), so a map made again never loses the first.

- **The clean-up already keeps the records in phase 1** (the spec listed it in phase 2): `save_index()` never deletes,

  one rule for every caller. `library_for` still skips a source whose folder is gone, as before (its map was in that

  folder), until phase 2 can fetch it again.

- **Pixabay's 24 hours remove the record too**, as before (a site's terms, like TMDB's 6 months).

- **The shots are kept, not the fingerprints** (`frames.npy`, 156 MB on his computer): phase 2 decides which frames the

  same-video check needs.

- **An older EditKaro's `index.json` is brought in again by itself** when it changes (merged: its values over the

  database's, nothing deleted), so going back and forward between versions loses nothing. `library --to-json` marks

  the file it writes, so it isn't brought in again.

- **Where the database is in the tests:** a downloads folder other than the one the settings name (a test's own

  folder) keeps its database inside it, so a test never touches his. And, like his keys, `run.py test` sets

  `EDITKARO_LIBRARY=off`: a test that opens his library fails. Why: while building, another window ran the tests on

  this half-built code. One old test patched `assets.index` to an empty library, but `channel_of` had been switched to

  a new single-record read that went around the patch, so the run moved his real library at 22:26 (a faithful copy,

  checked inside the move; `index.json` untouched), and a test calling `broll`'s main made copies of it. Fixed:

  `channel_of` and `best_height` read `index()` as before, the guard added, his cache put back as it was. After the

  check on the copy below, his library was moved on purpose.

- **The copy is made before every search and `--place`** (the steps that change the library), not at the start of

  every `broll` run: `--plan`, `--check` and `--sketch` never change it.

### Phase 2 (17 Dec 2026)
- **One new module, `editkaro/library_files.py`** (the files table, the checks, the cases, space and clean); `library.py`
  only gets the flags. The database is version 3: the `files` table, and two columns on `sources` (`kept`,
  `gone_checked`); a version 2 file gets them by itself.
- **The same-video check (case D) uses the shots kept in phase 1, not frames.npy** (it is not kept): the length within a
  second, and the saved shot cuts inside the fetched seconds found where they were (within 0.6 s, at least half). Not
  sure (no cuts on either side) counts as the same: only a clear difference marks "times may be off", in the source's
  record (`times_may_be_off`). A judge looking again at such a source comes with phase 3.
- **Gone means the site's own words only.** A list of yt-dlp's words (private, removed, unavailable, not available in
  your country, terminated account ...). "Sign in to confirm your age" and YouTube's "confirm you're not a bot" are not
  gone (they play with a login), and any network word in the same message (time-out, connection, 429, 5xx) wins:
  not gone. The metadata call that asks the video's length is only made when nothing is on disk (case D).
- **Case C** is `assets.search_copy()` fetching a deleted 360p copy again; `research.library_source` (the researchers'
  pool) calls it for a mapped YouTube source whose copy is gone, and `library_for` no longer skips a YouTube source
  whose folder is gone (only a gone one). Phase 3 decides how the library comes first.
- **A place whose source is gone is not searched again by itself.** `assets.piece()` returns nothing, `--place` says "its
  piece could not be downloaded", and the place goes to the to-do list as before; `library_files.set_replaced` records
  which source stands in, but nothing calls it yet: changing `--place` to search again would change what it does, so it
  waits for your word (phase 3's library-first flow is the natural place).
- **Sheets and thumbnails:** no such files live in the downloads folder today (they are in the projects), so that
  step of `--clean` lists nothing until some do. Fingerprints and shots (`frames.*`) and maps are never listed.
- **`--clean` reads `output/`** (text files of each project up to 3 folders deep, over 30 MB skipped) for paths into the
  downloads: those are kept. A piece belongs to "a project already cleaned up" when every project that used it has
  `cleaned` in its project.json or no folder any more. The 360p step keeps a copy fetched or used in the last 60 days.
- **`broll --library --clean` (the old command) is unchanged** (it removes expired items and the oldest unused files over
  the limit, still without asking, as the owner typed it); the new line "past `asset_cache_gb`" is said at the start of a
  B-roll search, and suggests `library --clean`.
- **`mine/` and other files no record points at** are listed as "nobody knows" and never deleted.

### Phase 3 (17 Dec 2026)
- **One new module, `editkaro/libraryfirst.py`**, and `data/library_words.txt`. The database is version 4: `subjects`,
  `subject_links`, `source_subjects`, `research`, the `words` index (FTS5) and two columns on `sources` (`about`,
  `looked`); an older file gets them by itself. A computer with no FTS5 would simply have no word ranking.
- **Where the library comes in** (the simplest safe way): `research.write_inputs` (who is skipped, the new "ALREADY IN YOUR
  LIBRARY" lines), `research.gather` (the pool starts with the library's best moments for the places), `research.
  map_candidates` (an optional `adjust` for a library source: its ranking and notes), `broll.search_all` and `search_item`
  (a covered place: library moments alone, never fewer than a search if the library shows nothing), `broll --research
  --dry`, `broll --turned-down`, `place()` (the reminder, `replaced_by`), `merge_picks` (the judges' notes).
- **A skipped person's answer is a file** (`broll/research/research-library.json`: no links, no searches, the places that
  go to the judge with library moments alone), read by `research.load` like a researcher's answer, so the rest of the search
  (pools, sources, judges) needs no special case. Removed with `"library_first": false`.
- **The order for a turned-down place** uses the judges' existing round: `broll --turned-down` = `--again` for exactly
  those places (the other answers stay), marking each (`library_turned_down` in `finds.json`) so it is never library-only
  again. Not automatic: it needs the judges' answers first, so the skills say when to run it and `--place` says it too.
  `--again` always means the full search.
- **"Good fit" is stricter than showing.** A candidate may be shown to the judge with a weaker fit; only a good one skips
  the internet or a researcher: a mood = the person, in the video's mood; an exact scene = two matching words **and the
  source's title names the film the place names**; the moment is at least 60 % of the line long; a crowd (more than 3
  people named) covers nobody; one moment covers one place only (a second place needs another moment). A moment used in
  the last 3 videos counts less (half a point), so a person whose only moments were just used is still researched.
- **Strict names (found by the real check, see Result):** whole words and by kind (a person in who is on screen, never in
  the words of what happens; a film in a source's title); a name with a colour or a title ("Mighty Thor", "Black Widow",
  "Doctor Strange") matches whole only; a place that names its actor takes that actor's footage (another actor of the same
  character is left out when the title names him); the old lenient `research.mentions` is untouched for the old flow.
- **Used before is at source level** (`uses` has the video, the place and the date, not the seconds, until phase 4), so a
  source with many moments moves down as a whole by half a point. "You replaced it: your words" comes with phase 4's
  `use_events`.
- **What the researcher answers keep:** works, links, searches, per-place notes, `not_found`, `notes`, `site`, one row for
  each person and video (the same video again replaces it). Kept when `--research --check` finds no problem and at the
  start of the search.
- **The dry run's search counts are upper bounds** (a researched person: 4 web searches and 4 YouTube searches; a place:
  its first step and the ladder's other known steps plus the fan searches), because the real run stops at the first step
  with enough. Before and after use the same counting.
- **Not built (not in phase 3's list, or waiting):** the planner's line "in your library: 3 sources, 41 moments ..."
  (spec E; the planner still plans from his words); the names he corrects after `captions --names` becoming subjects'
  other spellings; the "looks like a copy of yt:..." hint from the frame fingerprint (spec C); a judge looking again at a
  source marked "times may be off" (phase 2's note); meaning search (phase 5, not approved); phase 4's `uses` with line, why
  and layout, `use_events` and "you replaced it".
- **A researched person's links still download for places the library covers** (a partly covered person: the researcher
  gives links for the missing places, the pool gathers all of them). Cheap to leave; not filtered by place.

### Phase 4 (17 Dec 2026)
- **Where it lives:** `editkaro/usestory.py` (new), `library.py` (the database is version 6: more columns on `uses`, two on
  `findings`; `library --history`), `findings.py` (a final-edit clip change now says which clip, and `collect()` settles the
  events), `broll.py` (`--place` keeps each clip's story; the hint line goes into the planner's and the judge's input),
  settings `"history_hints"`, the planner's and the judge's helper files, the broll skill.
- **One table, as 011 asked:** an event about a clip is a row of `findings`, linked by `findings.use` (the use's id) and
  `findings.event` (approved, replaced, removed, asked, flagged, in_final). The spec's separate `use_events` table is not
  built. Where one finding names several clips (a critic finding about P3 and P4), it is linked to the first; `--history`
  and the status read the clip ids in its `item` too.
- **Columns, not new JSON in `data`:** the spec's use fields (where, line, layout, why, status) are columns of `uses`; its
  `data` stays exactly as index.json had it, so `assets.index()` and `--to-json` give what they gave before. Added: `mood`
  (of the moment it was cut from), `moment`, `subjects`, `genre`, `test`, `replaced_by`, `note`, `updated`.
- **Statuses:** placed, approved, replaced, removed, in_final. How they are chosen (my rules; the spec gave none):
  `approved` = he submitted the last storyboard and gave no words about that clip; a change asked about a zoom, a sound or
  a title is never a change to a clip (event `asked`); his words are `removed` or `replaced` by the kind first, then a few
  plain words (remove / delete / hata ... and swap / replace / instead / another / different ...); anything else about the
  clip ("make it full screen") is `asked`. The final edit wins over the storyboard (a clip he deleted in Resolve is
  `removed` even if he approved it; one still there is `in_final`; both only when `learn` has run). The critic's flag
  changes no status. Placing again: the old clip is `replaced` (with `replaced_by`) or `removed` (not placed this time).
- **Not built:** the `projects` table (a video's name, mood, genre; genre is on each use and finding instead); "approved" at
  the storyboard before B-roll (its answers are kept as findings, but no clip exists yet to approve); a status for a clip
  the critic flagged and then fixed.
- **Patterns:** only changes he made himself (his words or his final edit), 3 or more uses in videos of the same kind (the
  `genre`), not the test video's, not the video being made; by mood word and person ("you replaced 3 grim clips of X"), by
  mood alone, and layouts he changed. At most 3 lines of hints, in one line of the input. The mood is the first word of the
  moment's mood, so a clip with no map has no mood and counts for the person only.
- **The test video:** its story is kept and shown ("the test video"), and never makes a hint.
- **Never in the tests:** the story is written only when the library is a test's own folder (or the owner's, in a real
  run); `usestory.on()` is the same guard as the search memory's.

### Phase 5 (17 Dec 2026)
- **Where it lives:** `editkaro/meaning.py` (new: the model, the meanings, kept in the library), `library.py` (version 8:
  the `meanings` table; the report line), `libraryfirst.py` (`join_meaning`, the rescue, `meanings_for`), `research.py`
  (`map_candidates` uses the same join through the adjuster), `vision.py` (the two model files), settings
  `"library_meaning"`, the judge's helper file. The spec's table was `vectors (moment, model, vector)`; built as
  `meanings (moment, sig, vec)`, where `sig` is a check of the model's name and the moment's words, so a changed moment or
  a new model gets a new meaning by itself.
- **The model file:** indic-e5-small's int8 ONNX (`onnx/model_quantized.onnx`, 53 MB) at a fixed revision, not the full
  one: the same answers on the card's example, a quarter of the size. The vectors are kept as float16 (1 KB a moment).
- **Version 1 failed and was dropped** (the spec's own guard: measure first). Meaning was joined by rank into a small
  bonus on a moment's points, with a floor of 0.5 for a mood and 0.6 for a scene in other words. On set 1: no gain
  (first 20 -> 20, among the 3 shown 25 -> 25) and one more place covered with a wrong moment. The bonus drowned under the
  mood and close-shot points, and "an exact scene needs a matching word" shut meaning out of the scenes, where it helps
  most. Meaning alone was strong (24 of 30 first), so the join moved, rather than the numbers being tuned to the set.
- **Version 2, built:** (1) the points decide which moments fit and whether a place is covered, exactly as before; among
  the moments that fit, the order is Reciprocal Rank Fusion (k = 60) of the points order and the meaning order, an equal
  say each; a tie (always the case with two) goes to more points, then to the closer meaning; a candidate with no meaning
  (not from the library) keeps its slot. One function, `join_meaning`, does it for `rank()` and for the judge's list
  (`map_candidates`), so the judge sees the order the ranking used. (2) The rescue: for an exact scene, the person's one
  closest moment by meaning (0.5 or more), with no word in common, gets a fit of 1.0 and `meaning_only`; it goes to the
  judge marked `(by meaning alone)`, and `good()` is always false for it, so it never covers a place.
- **A second set decided** (`tests/data/meaning_eval_2.json`): set 1 had been looked at while version 1 was diagnosed, so
  a new set of 30 (10 other characters) was written before version 2 was run. Numbers in task.md, "Result", phase 5.
- **Not built:** fumble C9 of task 001 (the same model could serve it; that is 001's to ask); a vector index (numpy scans
  all moments in milliseconds); meanings for the internet's candidates (only library moments have them; theirs keep their
  places in the order).
- **Never in the tests:** `EDITKARO_MEANING=off` (selftest), so no test loads the model, except the evaluation, which runs
  with `--full` only when the model is already on this computer.
