# What computer you need

EditKaro does its heavy work **on your own computer**: it writes down every word, cuts and renders the video, and
looks through trailers for B-roll. Then you finish the edit in DaVinci Resolve, which is heavy too. So how smoothly it
goes depends on your computer.

**In short:**
- ✅ **Recommended: an NVIDIA graphics card with 4 GB or more, 16 GB of memory, and 100 GB of free disk space.**
- **EditKaro takes about 8 GB of your disk with an NVIDIA card, about 4.5 GB without one**, plus about 5 GB for DaVinci
  Resolve and your videos. What is in it: [Disk space](#disk-space).
- ⚠️ **Without an NVIDIA card:** EditKaro works, but writing down the words is slow (Hindi and Hinglish most of all),
  and DaVinci Resolve may be slow or refuse to start.
- **Disk space matters more than you might think:** on Linux, the free DaVinci Resolve can't read phone videos, so
  EditKaro makes "edit copies" that are about 30-75 GB per hour of video.

## Minimum and recommended

| | Minimum (works, but slow) | Recommended |
|---|---|---|
| **System** | Windows 10 (64-bit), macOS 13 on Apple Silicon, or 64-bit Linux (Ubuntu 22.04+, Fedora 38+) | Windows 11, macOS 14 or newer, a current Linux |
| **Graphics card** | none for EditKaro itself (slow); DaVinci Resolve needs a graphics card with 2 GB or more | **NVIDIA with 4 GB+ of video memory** (GTX 16-series, RTX 20-series or newer) and an up-to-date driver |
| **Memory (RAM)** | 8 GB (EditKaro alone) | 16 GB; 32 GB for DaVinci Resolve on Linux (Blackmagic's own minimum) |
| **Processor (CPU)** | 64-bit, 4 cores | 8 cores or more |
| **EditKaro on your disk** | about 4.5 GB (no NVIDIA card) | about 8 GB (with an NVIDIA card; the speech part is bigger and much faster) |
| **Free disk space** | 20 GB, plus room for your videos | **100 GB or more** (your projects, the B-roll library, the edit copies, see below) |
| **Python** | 3.10 | 3.12 or 3.13 ([installation.md](installation.md) explains 3.14 and 3.15) |
| **ffmpeg** | with libx264, libass and DNxHR | ffmpeg 6 or 7 |
| **DaVinci Resolve** | the free version, 20 or newer | the free version 21.2 (the one EditKaro is tested with) |
| **Internet** | for the setup (up to 4.5 GB, or 8 GB with an NVIDIA card, once; part of it comes with your first edits) | also for B-roll: trailers, pictures and the asset judges |
| **Claude Code** | a Claude plan that includes Claude Code | the same; long videos with many B-roll items use the most |

**Doesn't work on:** 32-bit computers, and Windows laptops with an ARM processor (like Snapdragon): the speech engine
has no version for them. Apple Silicon Macs (M1 or newer) work, without an NVIDIA card (slow transcription).

## What each part needs
Everything runs without a graphics card too, only slower. "The card" is found and used by itself; `python run.py gpu` lists what runs where.

| Part | Needs | Without it |
|---|---|---|
| **Writing down your words** (every edit) | an NVIDIA card with 4 GB for full speed | the processor: about 6 times as long |
| **The clean cut, zooms, words, sounds, the storyboard** | nothing special | - |
| **"Try the sample"** | nothing: no card, no login, no internet search | - |
| **B-roll** | internet; on Windows any graphics card with DirectX 12 makes the looking 4 times as fast | the processor looks at the pictures |
| **The background blur** (only after your yes) | any card with DirectX 12 on Windows (it uses 0.8 GB of its memory); about 1-2 GB of disk for every blurred minute, and as much again until the clean-up | the processor: about 4 times as long (almost an hour becomes almost four) |
| **... with the better outline model** | Windows, a card with 4 GB (1.5 GB of it free: close games and DaVinci Resolve), a 16:9 recording, your yes to its licence | the other model does it |
| **Your hands and face** (effects on gestures) | nothing special; faster with a card | - |
| **Moving graphics** | Node.js 22.19 or newer, 0.5 GB (`install.py` sets it up) | plain text pop-ups |
| **Proof cards** (the real page as a moving clip) | internet, and the browser that comes with the moving graphics | your own PDFs and pictures still work; web pages don't |
| **A game with your webcam** | nothing special | a small webcam gets a bit soft when your face is shown large (318 pixels wide was) |
| **DaVinci Resolve** | a graphics card with 2 GB, 16 GB of memory | it may be slow, or not start |
| **A YouTube login file** | only when YouTube asks for it | videos that ask are left out |
| **Free keys** (Gemini, Tumblr, KLIPY, TMDB) | your choice | everything works; a few more GIFs and maps with them |

## Graphics cards

| Your graphics card | What happens |
|---|---|
| **NVIDIA, 4 GB or more** | ✅ Fast. `install.py` finds it and sets it up by itself. The speech model uses about 2.3 GB of the card's memory. |
| **NVIDIA, 2-3 GB** | May work: if the card runs out of memory, EditKaro falls back to the processor (slow). |
| **AMD or Intel graphics** | On Windows (DirectX 12) the blur, the B-roll search and the hands and face run on the card. Writing down your words runs on the processor (slow). Tested only on an NVIDIA card so far. DaVinci Resolve runs on them on Windows and Mac. |
| **Mac (any)** | EditKaro uses the processor (slow, but fine for short videos). DaVinci Resolve runs well on Apple Silicon. |

DaVinci Resolve 21 on Linux wants NVIDIA driver 580.119.02 or newer. On a laptop where the screen runs on the built-in
graphics, Resolve must be started on the NVIDIA card ([resolve.md](resolve.md), section 3).

## Memory (RAM)

- **EditKaro itself** runs in 8 GB. It does one heavy job at a time on purpose (writing down the words, rendering,
  the B-roll search), so it doesn't run out of memory.
- **The style card's voice separation** (Phase 2, measuring the sound effects of reference channels) needs about
  **9 GB free**. With less, it is skipped and the card says so.
- **DaVinci Resolve** asks for 16 GB on Windows and Mac and 32 GB on Linux. It works on less (tested on a 14 GB
  laptop), but playback can stutter and long timelines can crash: save often, and stay off the Fusion page.
- Don't run DaVinci Resolve and a long EditKaro job (a render, a B-roll search) at the same time on a 14-16 GB
  computer.

## Disk space

**EditKaro itself** (measured on Windows 11, 25 December 2026, the coming version 2.3.0, everything installed):

| Part | With an NVIDIA card | Without |
|---|---|---|
| EditKaro's own files (10 MB of them: the practice recording for "try the sample") | 65 MB | 65 MB |
| Speech models, which write down what you say (shared with ClipKaro) | 3.2 GB | 1.7 GB |
| NVIDIA's files, so the speech model runs on the card | 1.9 GB | - |
| Other AI models: the blur, faces and hands, the B-roll search, sounds, text on screen, the two voices of a podcast | 0.8 GB | 0.8 GB |
| Python packages | 0.6 GB | 0.6 GB |
| Video tools (ffmpeg) | 0.65 GB | 0.65 GB |
| Moving graphics (Node.js, the engine and its browser) | 0.5 GB | 0.5 GB |
| **Together** | **about 8 GB** | **about 4.5 GB** |

Not in the table, because it comes only after your yes: the better outline model for the blur (109 MB, for non-commercial use only;
[usage.md](usage.md), "blur"). Without it the blur works with the other model.

You can leave out the moving graphics: `python install.py --no-graphics`. The AI models come one by one, the first time a step
needs them.

**What comes on top:**

| What | How big |
|---|---|
| DaVinci Resolve | about 5 GB |
| A project (`output/<name>/`) | a clean cut: a few hundred MB; a full edit: 2-3 GB (measured: 2.2 GB for a 6-minute video, 2.7 GB for a 16-minute one) |
| Your finished video | as big as you export it (measured in 4K: 3.6 GB for 6 minutes, 12.5 GB for 16 minutes; twice that while both the export and the upload copy are there). `python run.py cleanup <project>` lists what can go and asks first |
| **Edit copies** for DaVinci Resolve on Linux (DNxHR SQ) | **about 30 GB per hour of 720p video, about 75 GB per hour of 1080p** (measured: 1.29 GB for 2 min 38 s at 720p; 6.3 GB estimated for 4 min 52 s at 1080p) |
| The B-roll library (trailer pieces, pictures; `~/.cache/editkaro/assets`) | grows with use (measured: 10 GB after a handful of full edits); `python run.py broll --library` shows it and can tidy it |

Edit copies are only needed where Resolve can't read your video directly (the free version on Linux, and variable
frame rate phone videos). On Windows and Mac, Resolve usually reads phone videos as they are. `export --estimate`
tells you the size before anything is made; `export --make-copies --used-only` makes copies of the used parts only.

## How long it takes

Measured on a laptop with an RTX 3050 (4 GB), 14 GB of memory, Fedora 43, November 2026:

| Step | Time |
|---|---|
| Writing down the words, 2 min 36 s of Hinglish | 40 s on the NVIDIA card; 4 min on the processor |
| Edit copies, 2 min 38 s of 720p | 7 s |
| B-roll search | a few minutes per new trailer (each one is looked through once and remembered) |
| The background blur (4K 60 fps, 25 Dec 2026, Windows) | about 5 min for each minute you are on screen; a 16-minute review about 55 min (worked out from a timed 3-minute piece) |
| "Try the sample" | 1 min 39 s of computer time, plus a few minutes of Claude's reading |
| The clean cut and the preview with everything (B-roll, zooms, text, sounds), 4 min 52 s at 1080p | about 3½ min |
| The quality check (`qa`) | under a minute |

Claude's reading and writing (your plan's usage) per phase is in [roadmap.md](roadmap.md#claude-usage-per-phase-rough-per-hour-of-footage):
B-roll is the most (the judges look at contact sheets of every candidate).
