# Spec 012: B-roll beyond YouTube: GIFs from anywhere, and other video sites

Read [task.md](task.md) first. This spec is a plan, not a contract: a better way found while building wins (write it
under "Changes while building"). It is built in **three phases, one fresh window each**. It plugs into 011's search
steps and 010's library, but works without them too (on today's ladder).

## What we know

### Research (16 Dec 2026)
**What a program may still use for GIFs and pictures:**

| Source | Status for a program | Use it? |
|---|---|---|
| GIPHY API | free "beta" keys, 100 calls an hour each, no fee (https://support.giphy.com/hc/en-us/articles/360035527611, https://developers.giphy.com/docs/api). He has 3 keys | yes (as today) |
| Tenor API | closed 30 June 2026. The website and existing GIF addresses (media.tenor.com) still work (https://pcgamer.com/hardware/google-kills-yet-another-api-shutting-out-all-non-google-platforms-from-favoured-gif-database/, https://forum.ghost.org/t/changes-to-gif-card-support-in-the-editor/63032) | only pages, through the page reader |
| KLIPY | Tenor's replacement in WhatsApp and other apps. A free key at partner.klipy.com; similar to Tenor's API, results under `files` (https://book.zuplo.com/learning-center/klipy-api, https://agentdeals.dev/tenor-alternatives). Whether it stays free is disputed | yes, if his key works (optional) |
| Tumblr API | a free key (register an app at tumblr.com/oauth/apps); `/tagged` searches public posts by tag, 20 a call; limits around 1,000 calls an hour (https://www.tumblr.com/docs/api/v2). Fans post film and TV scenes there as sharp GIF sets | yes (his free key) |
| Google Custom Search (images) | closed to new users, ends 1 January 2027 (https://developers.google.com/custom-search/v1/overview, https://brave.com/learn/google-api-shutdown/) | no |
| Bing Image Search | retired in 2025 | no |
| Brave Search API | image search included; about $5 of free searches a month, but a payment card is required (https://brave.com/search/api, https://apiserpent.com/blog/free-image-search-api) | later, only if he wants it |
| Reddit API | new keys need approval since Nov 2025; public access ending (https://apiserpent.com/blog/free-reddit-api) | no |
| X API | paid | no (his links still work through yt-dlp, as today) |

**Other video sites:**
- **Dailymotion's public API** reads public video data without a key: `api.dailymotion.com/videos?search=...` gives
  ids, titles and lengths. yt-dlp downloads them. Many Indian TV serial scenes are there.
- **The Internet Archive's `advancedsearch.php`** is free with no key. It has old films, serials, public-domain and
  community uploads, and yt-dlp downloads them.
- (Not confirmed by a search this time: check both pages before building.)

**How a machine does "Google Images, then GIF, then scroll":**
1. Claude's own web search (WebSearch, already used by the researcher) finds pages for "<the moment> gif".
2. A **page reader** opens each page once, like a browser. It takes the GIF or video the page itself declares for
   sharing (`og:video`, `og:image`, `twitter:player:stream`, `<video src>`, `<img>` ending in .gif or .webp).
3. It downloads that one file.

That is what the share preview of WhatsApp or X does: one page, not crawling.

### The code today
- `assets.giphy(query)` (~679) and `giphy_file` (~654) search GIPHY and take its MP4 version.
- `giphy_id` (~302) reads GIPHY links.
- `given_sources` (~393) handles his and the researcher's links:
  - YouTube, X and pages yt-dlp knows go through yt-dlp;
  - direct picture links (`PICTURE_EXTS`: jpg, png, webp) are fetched;
  - **a direct `.gif` link, or any page that only shows a GIF, falls through.**
- The researcher (`editkaro-broll-researcher`) may find GIF links (`kind: "gif"`) and writes `gif_search` (2-4 words)
  per place. Its web searches are capped at 4 a subject.
- The search ladder in `broll.search_item` (~645) uses YouTube, the pool, Wikimedia, stock, TMDB and GIPHY. GIPHY
  comes for jokes (GIF slots), or after the rest.
- `MEDIA_EXT` (~739) already accepts .gif for his own files (`mine/`).

### The evidence (local)
- `output/fresh-test/`: the plan's items that ended with his own GIFs (his links in `project.json` `references`, and
  the files in `mine/`).
- Read them to list the moments a GIF filled. Don't copy names into the repo.

## The plan

### Phase 1: the page reader, and GIFs as real sources (about 1 h)
1. **The page reader.** `assets.page_media(url)` reads a page's sharing tags (`og:video`, `og:video:secure_url`,
   `og:image`, `twitter:player:stream`) and its `<video>` and `<img>` tags. It returns the best GIF, WebP or MP4 on
   it (video first, then the biggest GIF).
   - Built-in `urllib` and `html.parser`: nothing to install.
   - One page, a normal browser User-Agent, 20 s at most. Pages that need a sign-in are skipped with a note.
2. **Every GIF becomes an MP4** (Resolve and the judge's sheets need it): ffmpeg, the size kept, at least 360 px high
   preferred. The original stays next to it.
   - A GIF shorter than the place may loop at most twice, else the place gets shorter (the judge sees its length).
   - The library id is `web:<hash of the file>`, so the same GIF from two sites is one source (010).
3. **`given_sources`** takes direct `.gif` links and, through the page reader, any page link that yt-dlp doesn't
   know. His pasted GIF pages work, and so do the researcher's.
4. **Short and mood places try GIFs alongside YouTube, not after it.** Places of 5 s or less, or a mood or reaction
   need (011's `need.kind == "mood"`, or a `{punchline}` / reaction mark), get GIF candidates in the same judge sheet
   as the video candidates. The judge picks the better one. Exact events still try videos first.

### Phase 2: more GIF sources, and the GIF hunt (about 1 h)
1. **Tumblr** (`assets.tumblr(tag, n)`):
   - `/v2/tagged?tag=...` with his free key (keys.json `"tumblr"`);
   - only posts with GIF or video media are kept;
   - tags as fans write them ("ramayan", "ramayan 1987", "hanuman", the actor's name).

   A Tumblr post's credit is its blog. Its GIFs are fan-made from the film, so they are marked `fan`, like fan edits
   today.
2. **KLIPY** (`assets.klipy(query, n)`), only when keys.json has `"klipy"`. A key that stops working is rested like
   the other keys (`rest_key`).
3. **The GIF hunt** (only for places still empty after the code-run sources):
   - one short **`gif_hunt`** list per video for the researcher helpers (or one small helper): each empty place, its
     need, its `gif_search` words;
   - at most **2 web searches a place** and **10 a video** (Claude usage), for "<the moment words> gif" and
     "<names> <film> gif tumblr / tenor";
   - it returns page links, the page reader fetches them, and the judge looks as usual;
   - settings `"gif_hunt": true`, `"gif_hunt_max": 10`.
4. **The order** (settings `"broll_gif_sources"`, default `["giphy", "tumblr", "klipy", "hunt"]`): GIPHY, then Tumblr,
   then KLIPY (if keyed), then the hunt. Each stops early when the judge's sheet has enough good candidates (4).

### Phase 3: other video sites (about 1 h)
1. **Dailymotion** (`assets.dailymotion_search(query, n)`):
   - the public API, no key: id, title, length, owner;
   - the same title filters as YouTube (`names_it`, `NOT_OTHERS`, official / fan);
   - downloaded with yt-dlp like YouTube (a 360p search copy, full-quality pieces);
   - library id `dm:<id>`.
2. **The Internet Archive** (`assets.archive_search(query, n)`):
   - `advancedsearch.php` (mediatype movies), no key;
   - for old films, serials and public-domain footage, with its licence when the item states one;
   - library id `ia:<identifier>`.
3. **The order** (settings `"broll_video_sites"`, default `["youtube", "dailymotion", "archive"]`): YouTube first;
   Dailymotion when YouTube's step gives too few (011's "too narrow / too few"), or first for a TV serial the
   researcher says lives there; the Archive for old material.
4. **The researcher's input** names the sites, so its searches and links can point there.

### How it fits 011 and 010
- **011's step 6** ("another kind of source") becomes these GIF sources and video sites, in the orders above. Their
  searches are `queries` rows like any other, so the sites that work for a kind of moment move up for the next video.
- **Every GIF and clip is a library source (010),** with its moments. A GIF is one moment, the whole GIF.
- **Credits** keep the site, the page and the creator (a Tumblr blog, a GIPHY channel, a Dailymotion owner), as today.

### Copyright and site rules (as today, docs/assets-and-copyright.md)
- GIFs of films are studio material, like clips. They are used as short review clips, credited, and he decides
  (warn, never block).
- **The page reader** opens only pages he or the researcher found, one at a time, like a browser. No crawling, and no
  sign-in walls.
- **Tumblr and KLIPY:** their API terms (credit, no storing beyond use) are written into the credits and into the
  library's expiry, as TMDB's are today.

## Tests
- **Unit tests:** `tests/test_more_sources.py`.
  - Saved made-up pages for the page reader: Tenor-like, Tumblr-like, Pinterest-like, a page with no media.
  - A tiny GIF made by ffmpeg, turned into an MP4, and looped.
  - Stand-in API answers for Tumblr, KLIPY, Dailymotion and the Archive: no internet in the tests.
- **The check on real sources:** a copy of fresh-test's plan (`output/fresh-test-012/`).
  - Re-run only the places his GIFs filled, with GIF sources and the hunt (titles and pages, then the GIFs found,
    a few MB).
  - The judge's picks are not run (Claude's time). Compare the candidates with his GIFs by eye in the report.
  - Report how many places now have a fitting GIF among the candidates.

## Docs to update
- `docs/phase-3-broll.md` (GIFs as real sources, the hunt, other sites);
- `docs/assets-and-copyright.md` (Tumblr, KLIPY, Dailymotion, the Archive, the page reader);
- `docs/usage.md` (the settings);
- `docs/installation.md` (where to get the free Tumblr and KLIPY keys, and pasting them into keys.json yourself);
- `docs/research.md` (the table above: what is open, what closed, why);
- the broll and full-edit skills; the researcher's and the judge's helper files;
- CHANGELOG.md.

## Cost and risk
- **Claude usage:** only the GIF hunt uses it: at most 10 web searches a video, only for places still empty. Every
  other source is code, with no Claude tokens.
- **Keys:** GIPHY (he has 3). Tumblr and KLIPY are free; he makes them and pastes them into keys.json himself (never
  in the chat). Without a key, that source is skipped, with one line saying how to add it.
- **Risks:**
  - GIFs with burnt-in captions or watermarks: the judge turns them down (`looked`).
  - Low resolution: 360 px is preferred, smaller only when nothing else exists, and marked.
  - Sites changing their pages: the page reader uses only standard sharing tags; a page it can't read is skipped with
    a note.
  - KLIPY's free status: optional, and rested when refused.
- **Heavy jobs:** none. GIFs are small; Dailymotion and Archive downloads are like YouTube's.

## Changes while building

### Phase 1 (17 Dec 2026)
- **Where it lives:** `assets.py` (`page_media`, `parse_page`, `gif_to_mp4`, `web_gif`, link kinds `gif` and `page`),
  `broll.py` (`gifs_alongside`, the call to `other_kind_of_source`, a GIF's site on the judge's sheet),
  `library_files.py` (a web GIF is kind `gif`). `other_kind_of_source` is still the place phase 2 plugs the GIF source list
  into.
- **Only the sharing tags and the biggest GIF:** a page's clip (`og:video`, `twitter:player:stream`, `<video>`) comes
  first, then a `.gif` (in `og:image`, `twitter:image` or the biggest `<img>`). An embed player page (HTML) is not a
  clip. Animated WebP is left out: ffmpeg cannot play animated WebP, so "GIF, WebP or MP4" became "GIF or MP4".
- **Looping:** the MP4 plays the GIF up to 3 times in all, until 12 s (my reading of "at most twice"); a clip that is
  long enough is not repeated; the place gets shorter when the GIF is shorter (as GIPHY's already did).
- **The library id** is `web:<checksum of the downloaded file>` (folder `web/<hash>/`, `gif.mp4` and `original.*`), so
  the same file from two sites is one source. A page that yt-dlp can read keeps the old id (hash of the link).
- **Which links go where:** a known GIF site (Tenor, Tumblr, Imgur, Pinterest, Gfycat, KLIPY and a few more) goes to the
  page reader first; any other page goes to yt-dlp first and to the page reader when yt-dlp gives nothing.
- **"Alongside":** `need.kind` exact = videos first (even for 5 s places; my reading of "exact events still try videos
  first"); otherwise 5 s or less, or `need.kind` mood (or, with no need, a `vibe` clip). With a GIF on the sheet a clear
  clip's status becomes `weak`, so the quick check does not skip the judge. New setting `gif_alongside`.
- **A 403 is told plainly:** "the site shows it only with a sign-in, or refuses programs" (Tumblr's post pages answer 403).

### Phase 2 (17 Dec 2026)
- **Where it lives:** `assets.py` (`tumblr`, `klipy`, `tumblr_media`, `_keep_gif`, `_api_json`; `gif_to_mp4(max_s=)`),
  `broll.py` (`gif_candidates(source=)`, `gif_sources`, `other_kind_of_source`, `tumblr_tags`, `_gif_score`),
  `gifhunt.py` (new: inputs, check, fetch), `common.py` (three settings), the researcher's helper file (a "GIF hunt"
  part) and the broll and full-edit skills (step 2b).
- **Tumblr gives few real GIFs.** The tagged search returns newest posts in the new block format; the media sits in the
  post's HTML (`<img>` for a GIF, a `data-npf` figure for a Tumblr-hosted video, often in the reblogged part). What is
  found in practice is mostly short fan videos, not GIF files. They are kept as clips, cut to the first 30 s (a new
  `max_s` of `gif_to_mp4`), and still marked "GIF on Tumblr" and fan. Up to 3 tags a place (the long words, the
  character, the actor or film), since a tag is one exact phrase.
- **KLIPY:** the customer id is the fixed word `editkaro` (its API asks for one); the MP4 copy of the biggest size is
  used; an entry that is not a gif, clip or meme (an ad) is skipped.
- **Expiry 30 days** for both (the spec said "as TMDB's"; their exact terms were not found, so a short, safe time).
- **"Enough good candidates (4)"** = 4 GIFs whose match is above average (z over 0) among those found so far; the next
  source is then not asked.
- **The hunt is its own step, not inside the search** (it needs helpers): `broll --hunt`, after the search and before the
  judges. In the order list `"hunt"` marks where it comes (last; leaving it out switches it off, like `"gif_hunt":
  false`). An empty place = wants footage and has no clip or GIF (pictures alone count as empty). Exact scenes first,
  then the shortest, up to 5 places a helper file; the budget (2 each, 10 a video) is fixed by code in the input and
  checked in the answer (a place's searches over its number, or more than the video's total, is a PROBLEM). No new
  setting for "2 a place" (a constant).
- **A page the hunt finds that is not a GIF or clip (a YouTube video) is left out:** code searched YouTube already. Its
  GIFs replace the place's empty candidates but its pictures stay beside them.
- **Not built:** Dailymotion and the Archive (phase 3); no real hunt run (the owner's Claude usage); the fresh-test
  comparison with `output/fresh-test-012/` (the evidence step) was not run: it needs the hunt's helpers.

### Phase 3 (17 Dec 2026)
- **Where it lives:** `assets.py` (`dailymotion_search`, `archive_search`, `SITES`, `site_of`, `source_url`; `search_copy`,
  `piece` and the link reader take a `site`), `broll.py` (`video_sites`, `_site_search`, `_site_wanted`, `_step_sources`
  runs the sites in order, `_fetch_source`, credits), `research.py` (the subject's `"site"`, the TOOLS line),
  `library_files.py` (`web_length(url=)`, `check`, `keep`), `common.py` (the setting).
- **Both public APIs were checked live first** (the spec had not confirmed them): Dailymotion
  `api.dailymotion.com/videos` answers `list[]` with dotted field names (`owner.screenname`); the Archive's
  `advancedsearch.php` answers `response.docs[]`; `runtime` is missing on many items and `licenseurl` is often there.
- **Dailymotion has no "verified" field** I could read, so an official upload is only one from `official_channels.txt`.
- **YouTube is always searched.** The spec's order is a list; if the owner's list leaves YouTube out it is put first
  anyway (the search steps were built on it). The way back is `["youtube"]`.
- **"Too few" = the steps' own "enough" verdict** (011's `ENOUGH` titles naming everyone who must be seen), over YouTube
  and the sites before. A site after the first takes at most 3 steps (`OTHER_SITE_STEPS`), not 6.
- **"Old material" for the Archive** = the film's year is 2000 or before, or the researcher wrote `"site": "archive"`.
  A film with no year does not go to the Archive (my choice: it would only add noise).
- **The Archive's search needs care:** every word must be in the item, so the year and scene words (battle, clip, hd)
  are dropped from the question, and with no answer the two longest words are tried. Items over 40 minutes are left (a
  copy is the item's own MP4, 150-200 MB, not a small one); an item with no runtime is left when over 300 MB. The format
  is `b[ext=mp4]/w` (its copies have no height in yt-dlp's list) and only the item's first file is taken.
- **Dailymotion is asked in a browser's name** with up to 4 tries: its interface dropped about 1 call in 4 from a
  program's name. A site that cannot be reached is skipped with one line; YouTube's failing still stops, as before.
- **The researcher's part is small:** the input's TOOLS line names the sites in use, and the answer may carry a subject's
  `"site"`; its searches and links already reach the sites (a link to either site is fetched; its `searches` stay
  YouTube phrases, since they are run through the YouTube search for the pool). No new helper.
- **Tests never use the internet:** a site search answers nothing in the tests unless the test puts its own stand-in
  answer in place of `_get`.
- **Not built:** nothing beyond the task; the fresh-test comparison (the evidence step) was not run, as in phase 2.

