# EditKaro

**Your raw recording in, a clean first cut out.** You record a talking-head video in one long take,
mistakes and all. EditKaro removes the bad takes, the restarts, the stumbles and the dead air, keeps
the best take of every line, and hands you a DaVinci Resolve timeline to finish it.

> "edit this video: C:\Users\me\Videos\ramayana raw.mp4"

That's all you type, in Claude Code. Claude asks once: just take the mistakes out, or the full edit (B-roll, zooms,
text, sounds)? For the full edit it first looks at you line by line and shows you a short plan for your yes. For the
clean cut, a few minutes later:

- **DaVinci Resolve opens with your edit one click away** (Workspace > Scripts > EditKaro): your video
  without the retakes, stumbles and long pauses, every cut still editable, a coloured marker at each one
  (red = removed, yellow = unsure, please check), in its own project, with a copy to work on and the
  export already set up. Check it, add your GIFs and memes, export.
- **`review.md`**: every removal, numbered, the unsure ones first. "keep #12" brings one back.
- **A video file only when you ask:** "save the video" makes `clean.mp4` (evened to YouTube's
  loudness, with a subtle zoom on every other piece to hide the jumps) right here.

> 💡 **Use it smartly:** [BE-SMART-USER.md](BE-SMART-USER.md) shows how to record so the edit is easy, which request
> fits which video (clean cut or the full pro edit), what to type, and how to save your Claude plan, disk and memory.

## What makes it good
- **It never loses what you said.** A line said only once can't be removed without a written reason;
  when it isn't sure, it keeps the line and asks you to check. A wrong removal is worse than a missed one.
- **It finds retakes the way you make them.** A line said again, a passage said again, a sentence
  stopped halfway, "ki ki ki", "ek baar phir se", a clap. In Hinglish, written in Devanagari or Roman
  letters: it compares words by their sound, so "kya" and "क्या" match.
- **It keeps the best take, not just the last one.** Complete? A stumble? More energy? Claude reads the
  facts and decides, with a reason you can read.
- **Every cut is clean.** Cuts land between words (never inside one), on whole frames, with a tiny
  sound fade so nothing clicks. Long pauses are shortened, not removed: 0.4 s of air stays.
- **A real editor's timeline, not just a video.** OpenTimelineIO and Final Cut Pro 7 XML for DaVinci
  Resolve, a second timeline with every removed piece to drag back, and on Linux the "edit copies" the
  free Resolve needs (sized and shown to you before they're made).
- **Several files, one video.** "part 2 comes after part 1": they become one continuous recording.
- **Checked before you see it.** An automatic check looks for cut words, clicks, loudness, black
  frames, and that the Resolve files match the video to the frame.
- **Your channels, your look.** Your logo, outro and fonts per channel (one brand folder each), captions in the
  Hinglish spelling creators use, sound effects ready from the first day (a free starter set).
- **Local and private.** Everything runs on your computer: **Windows**, macOS and Linux. Windows is checked on a real
  Windows computer on every change (install, every test, a video in a folder with Hindi letters).

## Status: 2.0.0 (14 Dec 2026, the third stable version)
| Phase | | Status |
|---|---|---|
| 1 | Clean cut + DaVinci Resolve export | **built** (used on real videos) |
| 2 | Learn a style from your favourite channels | **built** (the movie-review card, from three Hindi movie-review channels) |
| 3 | B-roll: movie clips, pictures, GIF slots | **built** (tried on a public video; nothing guessed) |
| 4 | Polish: zooms, sound effects, music, text | **built** (and a one-click build in DaVinci Resolve) |
| 5 | Review page; your corrections become rules | **built** |

1.2.0 (12 Dec 2026) carries what the first full edit of a real video taught: seven rounds of the owner's notes became
rules (every character he names gets a picture, the exact scene when he describes one, his face first) and features
(effects over the picture, the room behind him blurred on the graphics card, on by default when it isn't plain). Its
B-roll researcher searches like a creator: official videos, then fan edits and scene packs, then GIFs; it measures
every find's quality, and looks through every shot of a trailer when a scene isn't found. All of it is built in, so
every creator who installs EditKaro starts with it; your own wishes go in your private `CLAUDE.local.md`.

1.3.0 (13 Dec 2026), the editor that understands, part 1: before a full edit EditKaro looks at you, one picture per line
(your face and hands) with what it can measure (a laugh, a louder line, a pause), marks every joke, scene and
introduction, and shows you a short plan in plain words before anything expensive starts. Sound effects land on their
word, as ClipKaro's do. 1.4.0, part 2: a fresh critic checks pictures of the finished edit before you see it (the
wrong character, a black frame, text over your face, a clip over your punchline, a logo inside a clip, a grim clip
under a joke ...), Claude fixes what it finds, and the storyboard lists what is left for you. 1.5.0, part 3:
researchers look for clips the way you do (which films and shows give the best footage of each person, how much the
video needs, a web search for official videos, fan edits, scene packs and GIFs), every source found gets a map of what
happens in it, kept for your next video (made by Gemini with your free key, never from your own recordings), and the
judges choose a person's places together, never the same shot twice. 1.6.0, part 4: code watches your hands and
face 10 times a second (a heart with both hands, even a quick one, a hand on your heart, crossed arms, a thumbs up, a
laugh), the plan offers effects there, and the hearts come out of your hands exactly.

2.0.0 (14 Dec 2026), equipped before the test: your brand colours on every text and graphic; moving graphics (a
subscribe button that gets clicked, title cards, a list's numbers, a topic tag, big words behind your head) in your
colours and font, on their own track in Resolve; fewer, better-placed sound effects (about 3 a minute, the music
dropping out just before a reveal); a score out of 10 from the critic, with the edit fixed until it reaches 9.5; your
own changes in Resolve offered back as rules (with your yes); and a moment of another video you point at ("copy its
motion graphics"), watched and copied. Next: the test, a video edited again from scratch and compared with your own
edit; your changes on it become rules.

After the edit: `final` makes the upload video from your Resolve export, `post` writes the YouTube and Facebook texts
with chapters (posted by PostKaro, with an Instagram teaser made by ClipKaro). What's new: [CHANGELOG.md](CHANGELOG.md).
See [docs/roadmap.md](docs/roadmap.md).

## Get started
**The easy way:** open [Claude Code](https://claude.com/claude-code) in the folder where EditKaro should go (on Windows
a Terminal in `C:\Users\<you>`) and say: **install https://github.com/allthingsaman/EditKaro**

**By hand, on Windows** (in Terminal):
```powershell
winget install -e --id Python.Python.3.13
winget install -e --id Gyan.FFmpeg
winget install -e --id Git.Git
```
Close Terminal, open a new one (new programs only show up there), then:
```powershell
git clone https://github.com/allthingsaman/EditKaro.git EditKaro
cd EditKaro
py -3.13 install.py
```
macOS and Linux, an NVIDIA card, and what each step does: [docs/installation.md](docs/installation.md).

Then:
1. Install DaVinci Resolve (free): [docs/resolve.md](docs/resolve.md).
2. Open Claude Code in the EditKaro folder and say: `edit this video: "<path to your video>"`.
3. Read [docs/user-guide.md](docs/user-guide.md): the best way to use EditKaro, from raw footage to Resolve, your
   export, posting and the clean-up, step by step.

## For AI agents installing EditKaro
Clone `https://github.com/allthingsaman/EditKaro.git` (on Windows into `C:\Users\<you>\EditKaro`), then
run `python install.py` (`python3` on Linux; `python3.13 install.py` on a Mac: Homebrew's default
Python is too new; `py -3.13 install.py` on Windows: Python 3.14 has no Windows package of the timeline library yet).
Never run `sudo`: give the user the exact commands it prints, in one block, and
wait for "done". On Windows, keep the folder out of OneDrive (e.g. `C:\Users\<you>\EditKaro`); DaVinci Resolve for
Windows is a normal installer and needs no edit copies. install.py's last lines say whether DaVinci Resolve and
PostKaro (the optional posting app, https://github.com/allthingsaman/PostKaro) are installed: ask the user before
installing either. Then tell the user to start Claude Code inside this folder. Details per system: [docs/installation.md](docs/installation.md).

## How it works
Claude is the editor; the computer does the mechanics. Python writes down your words with their
times (faster-whisper; a Hinglish model on NVIDIA cards), finds every candidate problem and writes a
compact list. Claude reads the list (not the whole transcript, to save usage) and decides which take
stays and why. Python checks those decisions, builds the clean timeline, writes the Resolve files
and opens Resolve (and renders a video with ffmpeg when you ask). Details: [docs/architecture.md](docs/architecture.md).

All docs: [docs/README.md](docs/README.md). Part of a family: ClipKaro (shorts from long videos),
PostKaro (posting), EditKaro (editing).

MIT licence.
