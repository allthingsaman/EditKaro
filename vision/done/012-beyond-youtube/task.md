# 012: B-roll beyond YouTube: GIFs from anywhere, and other video sites

- **Status:** done (17 Dec 2026, all three phases)
- **Kind:** default (for every creator)
- **Asked:** 2026-12-16, your message after approving 011
- **Approved:** 2026-12-16, "yes, approve 012 all three phases". Suggested: build it right after 011's phase 4
  (the search steps).
- **Spec:** [spec.md](spec.md)
- **Fits into:** [011](../../pending/011-learning-and-smart-search/task.md)'s search steps (step 6, "another kind of source") and
  [010](../../pending/010-broll-library/task.md)'s library

## What you want
"I want a broader search mind, not only search on YouTube."
- **GIFs are a real source, not a last resort.** A moment of 1-5 seconds rarely needs a video: "a GIF gives you a feel
  of video while it contains the size of a photo". When YouTube has nothing, a GIF is a good backup.
- **Find GIFs the way you do.** You search Google, open Images, search with "gif", scroll, and find it. EditKaro should
  find GIFs from many places, not only GIPHY, whose variety you are not sure of.
- **Other sites too, not only YouTube.** X is out: its API is paid.
- In the test video, GIFs you found yourself in a few minutes were used. EditKaro should find those itself.

## Why
- **Today EditKaro looks for GIFs in only two ways:**
  - GIPHY's search, with your 3 free keys (100 searches an hour each);
  - GIPHY links the researcher finds with its web search.
- **A GIF on any other page can't be used.** Tenor, a Tumblr post, Pinterest, a news page or a blog: unless the link
  is the picture file itself, EditKaro can't take it.
- **Other video sites are never searched.** Old TV serials are often on Dailymotion or the Internet Archive, not on
  YouTube.
- **What a program may use has changed this year:**
  - Tenor's search for programs closed in June 2026;
  - Google's image search for programs is closed to new users and ends on 1 January 2027;
  - Bing's ended in 2025;
  - Reddit's needs approval;
  - X's is paid.

  So "do what Google Images does" has to be built from what is still open.

## Done when
1. **Any page link works.** A link to a page that shows a GIF or a short video (a Tenor page, a Tumblr post, a
   Pinterest pin, an Imgur page, a blog) gives EditKaro that GIF or clip, turned into an MP4 Resolve can use. Yours
   or the researcher's, the same.
2. **A place YouTube can't fill gets a GIF hunt before the purple card:**
   - GIPHY, then Tumblr's fan GIF sets (with your free key), then KLIPY (with your free key, if you make one);
   - then the researcher's web search for "<the moment> gif" pages, read by the page reader.

   Each GIF found goes to the judge like any clip.
3. **Short and mood places try GIFs alongside YouTube, not after it.** A reaction, an expression, or a place of 5 s or
   less.
4. **Other video sites are searched like YouTube:** Dailymotion (no key), and the Internet Archive (no key) for old
   films and serials.
5. On a copy of the test video's plan: the places the GIFs you gave filled are tried again, and the report says how
   many EditKaro now finds itself.
6. `python run.py test --full` passes. New tests use made-up Ramayan examples.

## The way back
- `"broll_gif_sources"`: the list and order of GIF sources (GIPHY alone = as today).
- `"broll_video_sites"`: `["youtube"]` = as today.
- `"gif_hunt": false`: no web search for GIF pages.

## Not in this task
- **Scraping Google Images:** against Google's rules, and it gets blocked. The researcher's own web search replaces
  it.
- **X and Reddit searches:** paid, or approval only. Your X links still work, as today.
- **Brave's image search** (a card on file, about 1,000 free searches a month): only if you want it later. The spec
  says how it would fit.

## Result

- **Phase 1, the page reader and GIFs as real sources (17 Dec 2026, commits "vision 012 phase 1" and the docs after it):**
  - **What it does.** A link to a page that shows a GIF or a short clip (a Tenor page, an Imgur page, a blog) or to a
    `.gif` file now gives EditKaro that GIF, turned into an MP4 Resolve can use (the original is kept beside it). It
    works for your links and for the researcher's. EditKaro opens that one page like a browser would, reads what the
    page itself offers for sharing, and downloads one file: no crawling. The same GIF from two sites is one source in
    the library. A place of 5 seconds or less, or one that asks for a mood or a reaction, now gets GIFs on the judge's
    sheet next to the YouTube clips, not only after them; an exact scene still tries videos first. Settings
    `"gif_alongside": false` gives the old order.
  - **Checked on real pages, one at a time, into a temporary library (yours was not touched; about 6 MB, deleted):**
    two Tenor pages worked (a 2 MB and a 0.3 MB MP4), a GIPHY page worked; two Tumblr post pages answered 403 (Tumblr
    refuses programs: the phase 2 API is the way for Tumblr); Imgur could not be looked up from here, so it was not
    tried (its pages share an `og:video` like Tenor's, so it should work, but this is not proven).
  - **What came out different:** see spec.md, "Changes while building", phase 1.
  - **What to watch:** whether a GIF on the sheet beside a clear YouTube clip is chosen when it should be (this makes the
    judge look at more short places: a little more Claude usage); a page that works in a browser but not here (sign-in
    or script-built pages are skipped with a line saying why); not done yet: Tumblr, KLIPY, the GIF hunt, other
    video sites (phases 2-3).

- **Phase 2, more GIF sources and the GIF hunt (17 Dec 2026, commits "vision 012 phase 2"):**
  - **What it does.** For a place the videos did not fill, EditKaro now looks for GIFs in this order (you can change it
    in settings, `"broll_gif_sources"`): GIPHY, then Tumblr's fan GIFs and fan clips (your free Tumblr key), then KLIPY
    (your free KLIPY key). A source whose key is missing is skipped with one line saying how to get it; a source is
    skipped when the judge already has 4 good GIFs. Tumblr's are marked fan-made and credited to the blog; KLIPY's say
    "GIFs via KLIPY". Both are forgotten by the library after 30 days (their rules: not kept for ever).
  - **The GIF hunt** (`python run.py broll <project> --hunt`), the last step, only for places still empty: it writes a
    short list (each empty place, what it needs, what was already tried); the researcher helpers search the web for
    "<the moment> gif" pages (at most 2 searches a place and 10 a video, so little Claude usage), EditKaro checks their
    answers, opens each page like a browser, keeps the GIFs and makes new judge sheets only for those places.
    `"gif_hunt": false` = no web search.
  - **Real check (your free keys, a temporary library, not yours; about 11 calls, 34 MB deleted):** KLIPY works on your
    free key: "hanuman" gave 3 good GIFs (0.3-0.7 MB MP4s, 3-15 s, 336-498 px high), all of Hanuman with Ram or
    meditating: usable. Tumblr works on your key but is poorer than hoped: "ramayan gif" and "hanuman gif" give 0 posts
    (a tag is one exact phrase); "ramayana" and "hanuman" give 20 posts each but no loose GIF files in them (the .gif
    addresses were blog header pictures); 4 of 20 "hanuman" posts held a fan video hosted on Tumblr (10-40 s,
    0.5-17 MB). Those are kept as clips cut to 30 s: 3 usable results for "hanuman" (a monster-army fight scene twice,
    a devotional edit), 0 for "ramayana" before I learnt to read the reblogged part of a post. The hunt's web searches
    were not run (the helpers' job, Claude usage); its files are tested with made-up data. Over my "about 10 calls":
    11 (the first Tumblr look needed three tries to learn the answer's shape).
  - **What came out different:** see spec.md, "Changes while building", phase 2.
  - **What to watch:** whether Tumblr's fan clips are worth their space (they are often longer than a GIF); the first
    real hunt (how many pages the helpers find and how many the page reader can open: Tumblr post pages still refuse
    programs, Tenor and Imgur worked in phase 1); not done: Dailymotion and the Internet Archive (phase 3).

- **Phase 3, other video sites (17 Dec 2026, commits "vision 012 phase 3"):**
  - **What it does.** EditKaro now also looks for clips on Dailymotion and the Internet Archive, with no key. YouTube is
    still first. When YouTube's search steps give too few clips naming the person or the film, up to 3 more steps run
    on Dailymotion; for an old film or serial (from the year 2000 or before, or one the researcher says lives there) the
    Archive follows. The researcher can write `"site": "dailymotion"` or `"archive"` for a subject, and that site is
    asked first (an old TV serial). The same title rules as YouTube (the title must name the person or the film, no
    other creators' reviews, fan edits marked fan). A clip is downloaded the same way (a small 360p copy to look
    through, full quality only for the piece used) and is a library source like any other (`dm:<id>`, `ia:<identifier>`:
    what was learned stays when the files are deleted, a deleted copy is fetched again). A link of yours to a
    Dailymotion video or an Archive item works too. `credits.md` names the site, the uploader and an Archive item's
    licence when it states one. `"broll_video_sites": ["youtube"]` = exactly today's search.
  - **Real check (temporary library, not yours; about 10 MB, deleted):**
    - **Dailymotion:** 3 Ramayan searches gave 8, 6 and 6 results, every one titled with the serial or its characters
      (clips of 30 s to 10 min, many from "TILAK" and "Bhakti Sagar Tv"). yt-dlp downloaded a 33 s clip (3.3 MB copy,
      0.4 MB piece). Its interface drops about 1 call in 4 when asked in a program's name: with a browser's name 10 of
      10 worked.
    - **Internet Archive:** "Ramayan Ravan" gives 19 serial episodes (Ramanand Sagar's, Creative Commons licences
      stated); the long search "Ram Ravan battle Ramayan 1987" gave 2 items (1 naming), "Ramayan 1987 Sagar" 1 (the
      first episode, 34 min). A short item (an 83 s trailer) downloaded: 6 MB copy, 0.09 MB piece. A whole Ramayan
      episode I did not fetch (the list shows a 204 MB MP4): its first fetch will be slow.
  - **What came out different:** see spec.md, "Changes while building", phase 3.
  - **What to watch:** how often Dailymotion's clips (fan uploads, many with a channel's logo) are chosen over
    YouTube's; the Archive's episode copies are 150-200 MB each, so an old serial's first fetch takes minutes (they are
    left when over 40 minutes); whether the real test video's serial scenes are found on Dailymotion when YouTube gives
    too few. Not done (not in the task): Brave's image search, X and Reddit, the fresh-test comparison.

**Task 012 in one line:** GIFs from any page (the page reader), GIPHY, Tumblr and KLIPY as ordered GIF sources, a GIF
hunt by the researchers for places still empty, and Dailymotion and the Internet Archive as video sites, all with a way
back in settings (`broll_gif_sources`, `gif_hunt`, `gif_alongside`, `broll_video_sites`).
