# Decisions

Your decisions about EditKaro, dated, with the reason. New answers are added at the bottom of each
section, never rewritten, so the history stays readable.

## The starting decisions (2026-11-17)

1. **Editor: DaVinci Resolve (the free version).**
   - It runs on Windows, macOS and Linux. You use Fedora Linux and Windows.
   - It is free but **not open source** (the paid version is called Resolve Studio).
   - It opens timelines from other programs: **OpenTimelineIO (.otio)**, **Final Cut Pro 7 XML**,
     FCPXML, EDL and AAF (File → Import → Timeline; .otio since version 18.5).
   - You have never used an editor before, so the docs explain Resolve in simple words
     ([resolve.md](resolve.md)): importing the timeline, moving a cut, deleting a clip, adding a GIF,
     rendering.
   - **The Linux catch:** the free Resolve on Linux can't read normal phone and camera video (H.264 /
     H.265 picture) or AAC sound. So on Linux, EditKaro makes **edit copies** in a format Resolve
     reads (DNxHR or ProRes picture in .mov, with PCM sound). On Windows and macOS no copies are needed.
   - Resolve's official Linux system is Rocky Linux. On Fedora it runs inside a container
     ("davincibox"); the current way is in [resolve.md](resolve.md) (researched 2026-11-17).
   - CapCut was considered and rejected: no Linux version, and no way to import a timeline from
     another program.
   - Kdenlive (open source, made for Linux, opens phone video directly) is the backup if Resolve on
     Fedora proves impossible. It imports .otio timelines (checked, see [research.md](research.md)).
2. **Footage.** Usually one long file per video, with all takes in it. Sometimes several files; you
   then say their order ("part 2 comes after part 1"). EditKaro treats several files as one continuous
   recording.
3. **Movie clips and references (Phase 3).**
   - The film being reviewed (e.g. Ramayana): its official trailers, teasers, songs and clips from
     YouTube, or your own copy if you give one.
   - A film or show you mention (e.g. "the new Batman"): a YouTube search for that exact moment, else
     its official trailer, and the matching moment inside it.
   - When something can't be found or the match is weak: **no guessing**. It goes on a manual to-do
     list in the review ("I couldn't find X: please add it at 4:31"), with a marker in Resolve.
4. **Memes and GIFs: you add them by hand** in Resolve.
   - EditKaro places **GIF slots**: a marker plus a to-do line saying what kind fits ("a facepalm GIF",
     "shocked reaction", "slow clap") and for how long.
   - You will also give a folder of general GIFs and memes; EditKaro may place those itself when one
     clearly fits.
   - There is no free GIF service anymore: Google shut down Tenor's API on 30 June 2026, and GIPHY's
     API is paid. EditKaro builds on neither.
5. **Style references (Phase 2)**, first niche movie review / movie explanation (Hindi/Hinglish):
   three Hindi movie-review channels on YouTube that you named (the exact channels are confirmed with you
   before anything is downloaded). Their latest 2-3 videos each. Other niches
   (gaming, tech) come later with their own channels.
6. **Name:** EditKaro (the family: ClipKaro, PostKaro, EditKaro).
7. **Order:** Phase 1 first, tested on your raw Ramayana footage.
8. **Languages:** Hindi, Hinglish and English only. Nothing is downloaded for other languages.

## Answers to the Phase 1 questions (2026-11-17)
| Question | Your answer | What it changed |
|---|---|---|
| Edit-copy quality for Resolve on Linux | **DNxHR SQ** ("good", YouTube-grade). About 52 GB per hour of 1080p at 25 fps (about 4x that for 4K); kept-parts-only copies are about a third smaller. | settings.json `"edit_copy_codec": "dnxhr_sq"`. EditKaro shows the size and asks before making copies. |
| Jump zoom in clean.mp4 | **On** | settings.json `"jump_zoom": true`: every other piece of clean.mp4 is 8 % closer, which hides the jump. 0.12.1: in the Resolve timeline too (with Resolve first a saved video is rare), as an Inspector zoom; `"jump_zoom_resolve": false` = plain cuts there (before 0.12.1). |
| Where you finish the edit, knowing Resolve 21 asks for 32 GB of memory and your laptop has 14 GB | **Resolve on Fedora** (via davincibox); Kdenlive if it is too slow | [resolve.md](resolve.md) has the Fedora steps and the tips for a smaller computer |
| Your raw Ramayana footage | **not ready yet** | Phase 1 was tested on a made-up video and on your Hinglish voice sample (with one retake spliced in). The real test waits for the file. |

## What the research changed (2026-11-17)
- **DaVinci Resolve 21's official minimum is 32 GB of memory** (and 4 GB of graphics memory). Your
  laptop has 14 GB. Many people run the free version on 16 GB for 1080p video; it may be slow. You
  decided to try it (above).
- **The free Resolve on Linux can't export H.264 (normal MP4) at all**: Blackmagic's list says that
  needs the paid Studio version *and* an NVIDIA card. So on Linux you render a high-quality .mov
  (DNxHR SQ) from Resolve and turn it into the YouTube MP4 with one ffmpeg command, which also evens
  the sound to YouTube's loudness ([resolve.md](resolve.md), "Make the video for YouTube"). On Windows,
  Resolve's YouTube preset works directly.
- **Timeline paths:** the .otio file writes your video paths as `file:///...` addresses (the form shown
  to work in Resolve 21.1). If Resolve shows your clips as offline, see [resolve.md](resolve.md).
- **The Final Cut Pro 7 XML** is written by EditKaro itself: the ready-made writer left out the
  marker notes, the picture size and the link between picture and sound.
- **Python 3.14:** the timeline library has no ready-made package for 3.14 yet. On your Fedora laptop
  it built itself; on Windows or a Mac use Python 3.12 or 3.13 ([installation.md](installation.md)).
- **Keeping "um" and stutters in the transcript:** a "verbatim" option exists but is **off** until it is
  measured on your own footage (your rule: no switch without a measured gain; research found such
  prompts can make the speech model loop). EditKaro finds retakes without it.

## 2026-11-23 and 2026-11-24: how we build from here
- **Phase by phase, tested by Claude, then by you (24 Nov).** You asked Claude to build Phases 2, 3, 4 and 5 in
  turn. Claude tests each phase itself on public videos it downloads (and regression-tests the earlier phases);
  what only you can check goes into [test.md](test.md). You test everything before the first stable release,
  once you have recorded a raw video. (Before, a phase started only after the one before was tried on your
  footage.)
- **The reference channels are confirmed (24 Nov):** the three you named. Which they are is kept on your
  computer only (`styles/movie-review/sources.json`, never on GitHub); the card calls them channel-1, -2 and -3.
- **EditKaro uses DaVinci Resolve to the full (23 Nov).** ClipKaro keeps its simple Resolve export; EditKaro is
  where the real, film-style edit happens: cuts, B-roll, sound, colour, titles, finished and exported in Resolve.
  Found in Resolve 21's own scripting notes: a program outside Resolve can only drive it in the paid Studio
  version; in the free version, scripts run from inside Resolve (Workspace > Scripts). So EditKaro can hand you
  a script that builds the edit in Resolve with one click.
- **Resolve on Fedora: a direct install (24 Nov),** not the davincibox container: your laptop has an NVIDIA card
  and the normal Fedora, where Resolve 21 installs directly with three fixes ([resolve.md](resolve.md)).
- **Your camera: a Samsung Galaxy S25.** Suggested settings: 4K at 24 fps (movie trailers are 24 fps), shutter
  1/50 (no flicker under Indian 50 Hz lights), the 1x lens, HDR10+ off, a clip-on microphone. Edit at 1080p on
  this laptop.
- **Phase 3's command is `broll`** (Claude's choice: `find` already finds words in the transcript, and ClipKaro
  uses `broll` for the same job).

- **A search result must name the film (24 Nov, the first B-roll trial).** YouTube returned official trailers of
  other films for a search ("Regretting You" for The Roses, "The Revolutionaries" for Revolutionary Road, The Roses
  (2025) for The War of the Roses (1989)). Now a result counts only when its title names the film and no other year;
  a person's picture needs the full name. Left to the judge: a different film with the same name and no year in its
  title (a Malayalam "Marriage Story"); the judges rejected it every time.
- **Licensed clip channels count as official (24 Nov):** Movieclips, Movieclips Classic Trailers, Rotten Tomatoes
  Trailers (they post studio scenes and trailers with permission). Their small corner logo stays; say if you mind.
- **Letterboxed trailers keep their black bands (24 Nov),** as review channels show them in a 16:9 video; zooming
  to fill would cut the sides. Easy to change if you prefer.
- **The judge's two "no" answers (24 Nov):** `pick: null` = nothing fits (the wrong film or person); a pick with
  `"sure": false` = probably right, so it waits in `candidates.otio` for you, never on the timeline.

- **Phase 4 follows the card, and punch-ins are cut in (24 Nov).** The movie-review card's channels punch in about
  once a minute at about 127 %, show 2.5 text pop-ups a minute, almost never put music under speech (2 %), never
  animate stills and use no whooshes on B-roll: Phase 4 does the same by default. A punch-in is a fixed zoom cut in
  on a word (what the channels do, and the one form Resolve takes from a timeline file).
- **The one-click build in Resolve (24 Nov):** `export` copies a script into Resolve's Scripts folder
  (Workspace > Scripts > EditKaro); it builds the timeline with the zooms set in the Inspector. Free Resolve runs it
  from inside Resolve.
- **Sounds, music and the logo come from ClipKaro's folders** when EditKaro's own are empty (one set for both tools);
  settings.json `sounds_folder`, `music_folder`, `brand_folder` change that.
- **Voice cleanup waits for your first recording (24 Nov):** optional and off by default; the clip-on microphone may
  make it unneeded. The best option found (DeepFilterNet3) is in research.md, section 12.

- **The review studio (24 Nov):** built like PostKaro's (127.0.0.1 only, a key per start, same libraries). Your
  choices are stored apart from the judges' answers, so a new B-roll placing keeps them; a failed rebuild takes the
  change back by itself; rules are only ever added with your yes.

- **EditKaro edits any kind of video (24 Nov):** the owner asked for general-purpose editing knowledge from the
  internet and YouTube. Researched (web pages and the subtitles of 35 tutorials) into `docs/knowledge/` and a short
  playbook (`data/editing-playbook.md`) that every decision follows, with a section per kind of video; project.json
  `"genre"` says which. The movie-review style card applies only to reviews and talking heads. Features the research
  points to are proposed to the owner before any are built.

## 2026-12-11: 1.0.0, Windows, no other creators' names
- **A stable version now, on Windows (11 Dec).** You plan to use EditKaro on Windows only, and asked for a stable
  version on GitHub with a clear installation guide, after borrowing what the sibling projects do better. 1.0.0 is that
  version; the open boxes in [test.md](test.md) became the checks for your first videos on Windows.
- **Windows is checked on a real Windows computer** (GitHub lends one free to a public repo, on every change): install,
  every test, a video in a folder with Hindi letters. It found four real problems, all fixed (CHANGELOG 1.0.0).
- **From ClipKaro:** brands per channel, private settings, free starter sounds, the Hinglish caption spelling and the
  caption check, YouTube's sign-in check, the PostKaro line at setup. Left out for now: notes on a raised voice or
  laughter (medium work, smaller gain), re-listening with extra speech models (matters less with one clean mic),
  animated titles from TulikaAI (large work, adds Node to the install), stars on swear words (your taste call).
- **No other creators' names on GitHub (11 Dec):** the style card calls its channels channel-1, -2, -3; which channels
  they are stays in `styles/<niche>/sources.json` on your computer only. Older versions on GitHub keep their history
  (not rewritten, your choice).

## 2026-12-13 and 14: 2.0.0, equipped before the test
- **Everything from the second AI-editing guide, before the test (13 Dec):** "yes, approved, start with the brand
  colours", with your rule that an edit scores itself and is fixed until it reaches 9.5, and without colour correction
  (your footage is well lit). The order: [ideas-from-ai-editor-guide-2.md](ideas-from-ai-editor-guide-2.md), section 4.
- **The next stable version is 2.0.0 (13 Dec)**, after every part and the test; built on a separate branch
  (`develop`), saved after every piece of work. You put it on GitHub yourself.
- **Not learning from your earlier edit of the test video (13 Dec):** you weren't confident in those changes, and
  EditKaro knows more now. It learns from what you ask for while it edits and from your own changes in Resolve, first
  on the test's new edit, where only changes you make again and again count and small ones are left alone.
- **Your old rules stay; `rules.md` stays on this computer (14 Dec)**, never on GitHub, like `CLAUDE.local.md`.
- **2.0.0 released before the test (14 Dec):** "merge develop into main and tag 2.0.0". The big test comes next, on
  2.0.0; its rules go into the next version.

## 2026-12-15 to 17: the test, the vision tasks, 2.1.0
- **The test (15 Dec):** the test video edited again from scratch on 2.0.0, in a fresh window; your review of it
  became eight tasks (001-008).
- **New work starts in `vision/` (16 Dec):** a task and a spec for every feature or fix, your yes, one fresh window
  each; README work needs no task (17 Dec).
- **Your ideas of 16 Dec:** the B-roll library that remembers (010), learning from every video (011), B-roll beyond
  YouTube (012). Claude's: a faster full edit (009; its idea 5, a plain search first, dropped by you).
- **2.1.0 released (17 Dec):** "merge develop into main and make a new release", after every task was done; `develop`
  goes to GitHub too, to show how the product is built.

## 2026-12-18: the tasks move to Vishwakarma-HQ
- **One home for all six projects' tasks:** your idea, "go with your picks". Tasks and specs of ClipKaro, PostKaro,
  EditKaro, DesignKaro, Vidur and Tulika AI now live in Vishwakarma-HQ (`../Vishwakarma-HQ` next to this folder, and
  on GitHub), which is also the link you give when you show Vishwakarma to people.
- **EditKaro's tasks 001-014 moved there unchanged** as EK-001 to EK-014; `vision/` keeps a page pointing there. The
  way of working stays the same, plus one step in every spec: research again before building ("Step 0").

## 2026-12-24: 2.2.0
- **All open phases in one go, then the release:** "go ahead the next phase as soon as you completed the phase", with Claude's recommended
  choice at every step; then, after a look, "yes, merge develop into main and tag 2.2.0". The demo in the README is your own finished
  film review on YouTube; the old GIFs stay, two new ones came with it.

## 2026-12-25: your review of the seven new features
- **"No flaws, some confusion":** the gaming video, "make it 10 minutes", the library and the blur stay as they are.
- **The better blur model for everybody:** its switch is on in EditKaro itself. Whoever uses it says yes once to its licence (non-commercial), then its
  files are fetched. The blur still never starts by itself: at the end, after your yes, or when you ask for it in your message.
- **Both boxes on the storyboard:** your feedback and the link, each with its name, and "No proof here" on a proof card.
- **The sample comes with EditKaro** (voice 1, four pictures with their licences).
- **Clear pages:** what is on by itself and what you ask for (BE-SMART-USER.md), what each part needs (docs/requirements.md), the library as a picture
  (docs/library.md).

## 2026-12-25: three more tasks before 2.3.0 (EK-029 to EK-031)
- **"Yes, I approve all three tasks, build everything in one run":** two recordings at once, a stream that becomes a video, the four fixes from your
  review. Decisions on the way are Claude's, told at the end; 2.3.0 waits for your look.
- **A stream becomes one story, not a pile of loud moments,** and you say yes to a list first.
- **How your face gets large** follows what edited gaming videos do: smooth or sudden, "you need to intelligently decide".

## 2026-12-26: 2.3.0
- **The demo video:** in your own voice, copied by a computer with your permission, on moments from your own videos; its words stay professional, with
  light humour, because it goes on LinkedIn. "The demo video, it is magnificent."
- **The release:** "let's push the tag ... and merge it on main also". The eight tasks after it (EK-032 to EK-039) are started by you.

## 2026-12-28: 2.4.0
- **Eleven tasks, decided on the way by Claude and told at the end** ("you will take it on my behalf").
- **A stream's video is entertainment,** never a walkthrough unless you say so; no fixed number of memes; music when the moment comes; "go fully rough if required".
- **Nothing you said goes out because it is delicate.** EditKaro names the place, you watch the video before you upload it. Only private data goes out; calls with friends stay.
- **Autopilot** is your one word for "decide everything for me", and the fixed rule for streams. For a raw video of yours it is new and not tried yet: you test it when you have time.
- **The moving texts** are EditKaro's own drawing, learned from twelve presets you chose; none of those files is in the repo.

## 2026-12-28: 2.5.0, the watch page (EK-044)
- **A video made on autopilot ends on a page,** never only on a message: your wish after the page for the eight stream videos.
- **One button for everything:** the big box and the boxes under the storyboard's pictures go together. Claude changes only what you point at.
- **No program starts with Windows.** After a restart the link sleeps until Claude is open here; the page is also a file for a double click. (Starting it with Windows would change your computer's settings: only if you ask.)
- **When no Claude waits,** the button opens Claude with your feedback in its box, and you press Enter. Claude's own links can fill the box in, never send it.

## 2026-12-28 and 31: your own voice (EK-047)
- **You read 11 lines once,** and EditKaro can speak a script in your voice. The voice model stays the one of the demo video, and Jahnavi is the only ready voice: you chose both by ear.
- **Permission first, without a switch.** No copy without line 0 in the same voice. Voices are compared by their sound: two people can sound alike, so this stops mistakes and other speakers, not somebody who really wants to cheat.
- **Your yes counts for exactly these clips.** When a clip is another one, you hear a new sample and say yes again.
- **Decided while building** (Claude, in the night of 31 December): of two tries that are equally good the later one stays, as in your videos. "Forget my voice" deletes only files that are still exactly as EditKaro wrote them. The makers' newer code and weights are not taken by
  themselves: one fixed version, checked after the download.

## Open questions
| Question | When | Status |
|---|---|---|
| The path of your raw Ramayana footage (one file, or several in order) | now | waiting for you |
| The exact reference channels | before Phase 2 downloads anything | **confirmed 24 Nov:** your three channels (local only) |
| Phase 3's command name | when Phase 3 starts | **`broll`** (24 Nov) |
| Does the "verbatim" option catch more of your fumbles on your footage, without loops? | after the first real video | to measure |
| Full edit copies or kept parts only, for each video (disk space: about 46 GB free) | each video, when `export` shows the size | you decide each time |
| Does Resolve on Fedora import the .otio with media online and coloured markers? Is it fast enough on 14 GB? | your first import | to check by hand |
