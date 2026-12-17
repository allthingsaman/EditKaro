# Spec 013: A README you can see

Read [task.md](task.md) first. This spec is a plan, not a contract: a better way found while building wins (write it
under "Changes while building"). One fresh window builds it, on `develop`, after your yes and your answers to the four
decisions at the end.

## What we know

### Your two READMEs (read on GitHub, 17 Dec 2026)
**ClipKaro** (origin/main, 723 lines):
- **The top:** the mascot (centred, 260 px, on Cloudinary), 3 badges, one bold paragraph, "What's new", the video
  guide's YouTube picture.
- **"See it work":** each feature is a heading with an emoji, then an 800 px GIF ("Left: the long video with a
  timeline. Right: the clip"), a small line "real ClipKaro output, not a mock-up", then a few lines of text.
- **The pictures:** 11 in `docs/media/`. The GIFs are 3.9-6.6 MB, the PNGs 0.2-0.8 MB.
- **How they're made:** `docs/media/make_demos.py`, with ffmpeg only (drawtext, palettegen). 800×480 px, 10 pictures a
  second, silent; the labels are burned in.

**Advisor-Vidur** (157 lines):
- **The top:** his picture (150 px, centred), the name, two bold lines, badges, then a hero GIF of real posts (800 px).
- **Then:** screenshots of the Telegram chat, with other creators' names blurred.
- **"What he does, best first":** sections with an emoji each.
- **"How it works":** one full-width diagram (`how-it-works.png`).

**What both do:**
- real output only, and the README says so under each picture;
- a long description of each picture, for people who can't see it;
- the best feature first.

### GitHub's limits
- **Width:** GitHub shows a README about 830 px wide, so the GIFs are 800 px.
- **Pictures play, videos don't:** pictures and GIFs in the repo show in the README. An MP4 in the repo does not play
  there.
- **A video with sound:** it plays only when you upload it on github.com yourself (drag it into the README's editor;
  it gets a `user-attachments` link). Keep it under 10 MB: GitHub's older help page gives 10 MB for videos on a free
  plan, and the newer one isn't clear
  ([attaching files](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/attaching-files),
  [an example repo](https://github.com/tiann/video-test)).

### Copyright (a warning: you decide)
- **How a GitHub notice works:** when a notice names only part of a repo, GitHub asks the owner to change it first.
  When it names the whole repo, GitHub can take the repo down. Every notice is published
  ([GitHub's DMCA policy](https://docs.github.com/en/site-policy/content-removal-policies/dmca-takedown-policy)).
- **What happened to a similar project:** in 2020, a takedown of a well-known YouTube downloader pointed at the
  examples in its README (famous artists' songs). GitHub put the project back later
  ([GitHub's blog](https://github.blog/news-insights/company-news/standing-up-for-developers-youtube-dl-is-back/)).
  EditKaro downloads from YouTube too, so studio film clips in its README add to the same risk.
- **History stays:** a picture once pushed stays in git's history, even after it is removed from the README.

### What's on this laptop (17 Dec)
- **The raw recording:** the 3 parts in `DemoForEditKaro` (5.4 GB).
- **The finished edit:** `output/fresh-test/final/fresh-test-upload.mp4` (3.5 GB, exported from Resolve on 15 Dec).
- **The project's files:**
  - `timeline.json`: every kept piece with its place in the raw recording, and the 55 removed pieces with their
    reasons;
  - both storyboard pages (74 stills, and the purple cards of the storyboard before B-roll);
  - the critic's four rounds, the comparison page, the reader's sheets, the blur, the colours.
- **The library** (`~/.cache/editkaro/library.db`):
  - 771 sources, 2,666 moments, 168 uses;
  - the newer tables (searches, subjects, findings, the files list) stay empty until the next video is edited;
  - 29 of the test edit's 46 clip records were deleted by the old clean-up on 15 Dec. They can be written back from
    the project's files: that is a separate yes, and the README doesn't need it.
- **Tools already installed:**
  - DB Browser for SQLite (`-R` opens a file read-only);
  - Edge and Chrome (they can take a picture of a page with no window);
  - ffmpeg.

## The plan

### The README, top to bottom
1. **The top:** the mascot (centred, about 200 px), "EditKaro", one bold line ("Your raw recording in, a finished
   edit out, in DaVinci Resolve"), the badges (version, licence, Python, Windows/macOS/Linux).
2. **The hero GIF**, `raw-vs-edit.gif`:
   - left: your raw recording, with a timeline under it (kept parts grey, removed parts red, the playhead skipping
     the red);
   - right: the finished edit, playing in step;
   - about 12-15 seconds, chosen where the edit shows the most (a cut, a zoom, a clip, words on screen).
3. **"What's new in 2.1"**, short, with links (when you release).
4. **"See it work"**, best first. Each section has one real picture and 2-5 lines:

   | Section | Picture | What it shows |
   |---|---|---|
   | ✂️ The clean cut | `clean-cut.gif` | a line said three times, the last kept; the red pieces on the timeline |
   | 🧠 It looks at you, then asks | `plan.png` | the reader's sheet (a picture of you per line) beside the short plan for your yes |
   | 🟪 The storyboard before B-roll | `storyboard-first.png` | the page: purple cards where pictures will go, a box under each beat, one button |
   | 🎬 B-roll | `broll.gif` | your line, then its clip: full screen, a pile of photos, small pictures beside you on a joke |
   | ✨ The finishing touches | `polish.gif` | a zoom on a punchline, words on screen, a moving graphic, the TV beep after the cold open |
   | 🌫️ The background blur | `blur.png` | the same picture, before and after |
   | 🫶 Your hands and face | `gestures.gif` | a heart with both hands, then hearts on screen |
   | 🧐 The critic | `critic.png` | the score out of 10 and its list, by beat |
   | 🎞️ DaVinci Resolve | `resolve.png` | the edit built in Resolve, tracks V1-V6 (your screenshot) |
   | 📚 The library | `library.png` | the database in DB Browser for SQLite: sources, moments, uses |

5. **"How it works"**, `how-it-works.png`, the path with your three yeses:
   - raw recording → clean cut → the reader;
   - the plan (**your yes**) → the storyboard before B-roll (**your yes**);
   - the library first, the researchers, the search → B-roll → the finishing touches → the critic;
   - the final storyboard (**your yes**) → Resolve → the upload video and the posting texts.
6. **Today's text, shorter:** how to install it, what you type, BE-SMART-USER, the docs, the licence. The details
   move to `docs/`, nothing is lost.

### How the pictures are made
- **`docs/media/make_demos.py` makes the GIFs:**
  - ffmpeg only, laid out like ClipKaro's. Its top line says what came from ClipKaro (the rule for copied code);
  - it reads `timeline.json` to play the raw recording in step with the edit and to draw the timeline;
  - 800 px wide, 8-10 pictures a second, about 3-6 MB each, silent, with short labels.
- **The pages** (the storyboards, the critic, the plan): pictures of the project's own pages, taken by Edge with no
  window, then cropped.
- **`how-it-works.png`:** drawn as a page and photographed the same way.
- **The library:** DB Browser for SQLite, opened read-only (`-R`) on a copy of `library.db`. You take the screenshot,
  or Claude captures that window.
- **Resolve:** your screenshot (Claude doesn't work Resolve's screen).
- **One heavy job at a time.** Each GIF takes a minute or two.

### What goes to GitHub, and what never does
- **In the repo:** only the small silent GIFs and pictures in `docs/media/`, and the script.
- **Never:** the raw recording, the finished edit, `output/`, your brand and sound files.
- **The exception:** this is an exception to rule 12 ("never commit his footage"), by your own ask, and only for these
  pictures.

## Decisions (yours)
1. **Which video:**
   - **(a) the test video's edit as it is (recommended):** every feature is real, and the film moments are kept short (2-3 s) and
     small.
   - **(b) the same, with the film clips blurred** in the GIFs; the rest as it is.
   - **(c) A new demo you record** (a minute) about something whose footage is free, for example the Internet
     Archive's old public-domain films (012).

   With (a) or (b), your video's title and the Marvel names appear on GitHub. If you ever want to test this same video
   blind again, a fresh window could read them, so use another video for that test.
2. **Where the GIFs live:**
   - **in the repo's `docs/media/`, like ClipKaro (recommended, simplest);**
   - **or the ones with film clips on your Cloudinary:** you remove them in one click, and nothing stays in git's
     history.
3. **The mascot:** you make it with an AI picture tool, from a prompt Claude writes, in ClipKaro's sticker style so the
   Karo family matches. Claude doesn't draw it (your thumbnail lesson). Two ideas:
   - **a green parrot (recommended)** in a director's cap, with a clapperboard and scissors: a parrot repeats lines,
     and EditKaro removes the repeats;
   - **a little tailor (darzi)** with a film-strip measuring tape, scissors and a needle: he cuts and stitches a video
     like cloth.
4. **A video with sound** (30-45 s, raw then edited, under 10 MB): optional. You upload it on github.com yourself;
   Claude never uploads.

## Cost and the way back
- **Claude:** one fresh window, a moderate amount (the script, about 10 pictures, the README).
- **Computer:** a few minutes of ffmpeg per GIF. About 30-50 MB of pictures in the repo.
- **The way back:** the README is one file, and the commits can be reverted. Pictures already pushed stay in git's
  history (decision 2).

## Changes while building
- **No task for README work from now on** (your words, 17 Dec): the README will change with every new feature, so
  showing features in it needs no task in `vision/`. This one is kept because it was already written.
- **Your answers to the decisions** (17 Dec): (1) the test video's edit, as it is, one feature at a time ("with blur,
  without blur, with background text, without background text, without b-rolls, with b-rolls"); (2) GIFs and photos in
  the repo, like ClipKaro, **no videos** ("GIF play itself"); (3) the mascot: a prompt from Claude, made by you with
  ChatGPT; (4) no video with sound.
- **The finished video runs 9.5 s ahead of EditKaro's timeline** (the cold open and the TV beep added before it in
  Resolve), and 5.7 s longer at the end. The script measures that shift by matching their sound, so every moment of the
  raw recording plays in step with the finished video.
- **The clean cut's GIF shows the cut itself on the right**, not the finished video: at that moment the finished video
  has a clip over his face, which hid the point (a fumble cut, the last take kept).
- **The colours of each GIF come from every pixel** (`stats_mode=full`), not only the moving ones as in ClipKaro's
  script: with only the moving ones, the yellow AFTER label came out beige.
- **The storyboard page's links had no colour of their own** (the browser's dark blue on the dark page). Fixed in
  `editkaro/storyboard.py` (links in the page's purple, a test); the picture of the test video's page is taken from a
  copy with the fix, the page itself left as it was.
- **The B-roll GIF moved to a brighter stretch** (your note, 17 Dec: the Obi-Wan and Vader duel was the darkest
  B-roll): Hailee Steinfeld's music video with her "#5 Kate Bishop" badge, then Hawkeye with "The Avengers (2012)";
  the hero's first shot is Kate Bishop's trick shot on the bridge. The Wanda clips were all dark (brightness 18-48 of
  255, the bright ones 80-130).
- **DaVinci Resolve pictures from you:** two of your three screenshots (your face with a small photo beside you; a
  clip full screen), the taskbar cropped off.
- **The library pictures are screenshots of DB Browser for SQLite**, on a copy of the library opened read-only: the
  moments table (2,666 moments) and the 19 tables.
