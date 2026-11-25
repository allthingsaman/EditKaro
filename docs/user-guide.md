# User guide: from your raw recording to DaVinci Resolve

For you, the creator. No editing or programming knowledge needed. Words in **bold** that you don't
know are in the [glossary](glossary.md).

## What you'll have at the end
- `clean.mp4`: your video with the bad takes, stumbles and long pauses taken out. Watch it anywhere.
- `review.md`: a list of everything that was taken out, numbered, with a one-line way to bring any of
  it back. The unsure ones are at the top.
- A **timeline** for DaVinci Resolve: the same edit, but every cut is editable, with a coloured
  **marker** at each one. There you add your GIFs, memes and anything else, and render the final video.

Nothing is ever deleted from your original recording: EditKaro only reads it.

## Before the first video (once)
1. EditKaro is set up (see [installation.md](installation.md); Claude can do it: "install this repo").
2. DaVinci Resolve is installed (see [resolve.md](resolve.md); on Fedora it needs a few commands you
   run yourself).
3. Recording tip: when you mess up a line, **pause for a second, then say the whole sentence again
   from its start**. Saying "ek baar phir se" or clapping once before the retake helps too. EditKaro
   finds retakes without these, but they make it surer.
4. Another tip: **tell your editor what you want while you record.** "Yahan zoom karna", "yahan pe meri website
   dikhana", "screen pe likh dena 50 crore", "ye part hata dena", or in English "zoom in here", "put a text here".
   EditKaro cuts those words out of the video and does what they say (the list of phrases it knows:
   `data/edit_cues.txt`; add your own).

## Step 1. Give Claude your video
Open Claude Code in the EditKaro folder and type:

> edit this video: /home/amanu/Videos/ramayana raw.mp4

Several files? Say their order:

> edit these, part 1 first: /home/amanu/Videos/ram1.mp4 /home/amanu/Videos/ram2.mp4

Put a path in quotes if it has spaces. Tip: in the Files app, right-click the video → "Copy" and paste
it into Claude Code: the path comes with it.

## Step 2. Wait (Claude keeps you posted)
Claude runs the steps one at a time (your laptop has 14 GB of memory; running heavy jobs together can
crash it). For a 40-minute video, roughly:
- writing down your words: 10-15 minutes on your NVIDIA card;
- finding the retakes and deciding: a few minutes;
- making clean.mp4: 10-15 minutes.

## Step 3. Edit copies (only on Linux, only the first time per video)
The free DaVinci Resolve on Linux can't open normal phone and camera videos. So EditKaro makes **edit
copies** Resolve can open. They are big. Claude tells you the size and your free disk space and asks
first, for example:

> The copies for Resolve need about 35 GB; you have 46 GB free. Make them now?

- **Yes**: the whole recording is copied (DNxHR SQ, your choice: good enough to render the final video from).
- **Kept parts only**: smaller (about a third less), but then a removed take can't be dragged back
  inside Resolve (bringing it back with "keep #N" still works; the copy is then made again).
- On Windows, no copies are needed at all.

## Step 4. Check the result (10 minutes)
1. Open `output/<project>/review.md` (any text editor; in VS Code press Ctrl+Shift+V for a nicer view).
   - The top says how long the raw video was, how long the clean one is, and what was removed.
   - **"Unsure: please check these first"**: the few things EditKaro wasn't sure about.
   - **"Please check by watching"**: the 3-5 cuts most worth a look, with their time in clean.mp4.
2. Watch `clean.mp4` at those times. Listen: is anything you meant to say missing? Does a join sound odd?
3. Something wrong? Tell Claude:
   - "keep #12": removal number 12 comes back;
   - "remove 3:12 to 3:15": that bit goes (time in your raw recording; review.md shows both times);
   - "that word is wrong: X should be Y".
   Claude makes the video again.

## Step 4b. The full edit (optional): B-roll, polish, your review
Say **"edit the whole video"** (or ask for B-roll or polish). First Claude asks you two quick questions:
- **the direction**: three ways the edit could feel, for example "tight and punchy", "a calm conversation", "a film
  essay" (how short the pauses, how many zooms, pop-ups and sounds, music or not);
- **the opening**: as recorded, start on a stronger line (the slow warm-up is cut), or a **cold open**: a strong line
  from later in your video plays first, as a teaser, then the video from the start.

Then, before the long render, you get a **storyboard**: a page (`storyboard/storyboard.html`, open it in your
browser) with a picture of every moment where something happens (a clip, a zoom, a title, a sound), drawn from your
own video with everything planned on it. Nothing is rendered yet. Say **"approved"**, or change things by number:
"Beat 7: no zoom", "Beat 12: another clip". "Just render it" skips this.

**Captions** come with every video as a file (`clean.srt`, `preview.srt`): upload it on YouTube with the video
(Subtitles > Upload file). Vertical videos also get them burned into the picture. **Vertical videos** (9:16, for
Shorts and Reels) are edited as such: titles high up where the apps' buttons don't cover them, film clips as a band
so your face stays on screen.

Each step is one sentence to Claude, after the clean cut:
1. **"Add B-roll"**: when you name a film or a person, the viewer sees it (a piece of the official trailer, a
   picture). What it couldn't find gets a purple marker and a line in `todo.md`; nothing is guessed. Watch
   `preview.mp4`. **Have the picture yourself?** Put it into `output/<project>/mine/` named after the marker
   (`P8.jpg`, `P8.mp4`) and say "I put my files in": it goes in by itself. Screen recordings or screenshots you
   already have (your website, an app): put them there *before* "add B-roll", named in the order you talk about them
   (`01-website.mp4`, `02-dashboard.png`).
2. **"Polish it"**: punch-in zooms on the words that land hardest, a film's title and year when you first name it,
   sound effects on clear jokes (from your sounds folder), music only where your style card's channels use it, your
   logo and outro. `preview.mp4` shows it all.
3. **"Let me review it"**: a page opens in your browser with every decision. Play each one; approve, swap or remove
   it; then **Apply** (the video is built again in a few minutes) or **Undo**. When you're done, tell Claude "I made
   changes in the studio": it proposes rules from your corrections (you approve each), and the next video follows
   them.
4. In Resolve (step 5), use **Workspace → Scripts → EditKaro**: it builds the whole timeline in one click, with the
   zooms set and every track and marker in place.

## Step 5. Open it in DaVinci Resolve
Full steps with pictures-in-words: [resolve.md](resolve.md), "Importing EditKaro's timeline". In short:
1. Open Resolve, make a new project.
2. File → Import → Timeline → pick `output/<project>/resolve/timeline.otio`.
3. Tick "Automatically import source clips into media pool" → OK.
4. Your edit appears: your video on track V1, your voice on A1, and coloured markers on the ruler:
   - **red**: something was removed here (hover to read what);
   - **yellow**: unsure, please check.
5. Move between markers, fix what you like, add your GIFs and memes on track V2 above your face, then
   render for YouTube (Deliver page). On Linux the free Resolve can't make an MP4: you render a .mov
   and one ffmpeg command turns it into the YouTube file ([resolve.md](resolve.md), section 8.2; or ask
   Claude to run it for you).

## Things to know
- **Your original files must stay where they are.** EditKaro and Resolve point at them. Moved a file?
  Put it back, or tell Claude the new path.
- **Disk space:** edit copies are tens of GB per hour of video. Delete a project's `resolve/media/`
  folder when the video is published (you can always make the copies again).
- **The jump zoom:** clean.mp4 zooms in a little on every other piece, which hides the jumps
  (your choice). The Resolve timeline has plain cuts: add zooms there if you like. After "polish it", the zooms (and
  the punch-ins) come into Resolve too, with the one-click build.
- **Nothing leaves your computer.** Everything runs locally; the only downloads are the speech models
  the first time.
- **Your preferences:** tell Claude "add to my preferences: ..." and it will follow it every time
  (they live in CLAUDE.md under "My preferences").

## If something goes wrong
| What you see | What to do |
|---|---|
| Claude says the GPU can't be used | it still works, slower. Ask Claude to run `python3 run.py gpu` and follow what it says |
| A line you said once is missing | say "keep #N" (find N in review.md), and tell Claude it was a real line, so it learns the pattern |
| Resolve shows red "media offline" clips | [resolve.md](resolve.md), "If the clips are offline" |
| Resolve plays slowly | [resolve.md](resolve.md), troubleshooting (lower the playback resolution) |
| The sound drifts out of sync in Resolve | the video has a variable frame rate: use the edit copies (Claude makes them) |
