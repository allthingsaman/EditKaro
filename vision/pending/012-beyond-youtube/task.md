# 012: B-roll beyond YouTube: GIFs from anywhere, and other video sites

- **Status:** approved (all three phases)
- **Kind:** default (for every creator)
- **Asked:** 2026-12-16, your message after approving 011
- **Approved:** 2026-12-16, "yes, approve 012 all three phases". Suggested: build it right after 011's phase 4
  (the search steps).
- **Spec:** [spec.md](spec.md)
- **Fits into:** [011](../011-learning-and-smart-search/task.md)'s search steps (step 6, "another kind of source") and
  [010](../010-broll-library/task.md)'s library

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
