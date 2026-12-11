# EditKaro

**Your raw recording in, a clean first cut out.** You record a talking-head video in one long take,
mistakes and all. EditKaro removes the bad takes, the restarts, the stumbles and the dead air, keeps
the best take of every line, and hands you a DaVinci Resolve timeline to finish it.

> "edit this video: /home/me/Videos/ramayana raw.mp4"

That's all you type, in Claude Code. A few minutes later:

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
- **Local and private.** Everything runs on your computer. Windows, macOS and Linux (built on Linux; Windows checked
  by reading and by tests that pretend to be Windows, 0.14.0: the first real Windows run is in docs/test.md).

## Status
| Phase | | Status |
|---|---|---|
| 1 | Clean cut + DaVinci Resolve export | **built** (tested; waiting for the first real video) |
| 2 | Learn a style from your favourite channels | **built** (the movie-review card, from three Hindi movie-review channels) |
| 3 | B-roll: movie clips, pictures, GIF slots | **built** (tried on a public video; nothing guessed) |
| 4 | Polish: zooms, sound effects, music, text | **built** (and a one-click build in DaVinci Resolve) |
| 5 | Review page; your corrections become rules | **built** |

See [docs/roadmap.md](docs/roadmap.md).

## Get started
1. Install: [docs/installation.md](docs/installation.md) (or open Claude Code here and say "install this repo").
2. Install DaVinci Resolve: [docs/resolve.md](docs/resolve.md).
3. Open Claude Code in this folder and say: `edit this video: "<path to your video>"`.
4. Read [docs/user-guide.md](docs/user-guide.md): the best way to use EditKaro, from raw footage to Resolve, your
   export and the clean-up, step by step.

## For AI agents installing EditKaro
Run `python install.py` (`python3` on Linux; `python3.13 install.py` on a Mac: Homebrew's default
Python is too new; `py -3.13 install.py` on Windows: Python 3.14 has no Windows package of the timeline library yet).
Never run `sudo`: give the user the exact commands it prints, in one block, and
wait for "done". On Windows, keep the folder out of OneDrive (e.g. `C:\Users\<you>\EditKaro`); DaVinci Resolve for
Windows is a normal installer and needs no edit copies. Then tell the user to start Claude Code
inside this folder. Details per system: [docs/installation.md](docs/installation.md).

## How it works
Claude is the editor; the computer does the mechanics. Python writes down your words with their
times (faster-whisper; a Hinglish model on NVIDIA cards), finds every candidate problem and writes a
compact list. Claude reads the list (not the whole transcript, to save usage) and decides which take
stays and why. Python checks those decisions, builds the clean timeline, writes the Resolve files
and opens Resolve (and renders a video with ffmpeg when you ask). Details: [docs/architecture.md](docs/architecture.md).

All docs: [docs/README.md](docs/README.md). Part of a family: ClipKaro (shorts from long videos),
PostKaro (posting), EditKaro (editing).

MIT licence.
