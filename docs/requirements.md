# What computer you need

EditKaro does its heavy work **on your own computer**: it writes down every word, cuts and renders the video, and
looks through trailers for B-roll. Then you finish the edit in DaVinci Resolve, which is heavy too. So how smoothly it
goes depends on your computer.

**In short:**
- ✅ **Recommended: an NVIDIA graphics card with 4 GB or more, 16 GB of memory, and 100 GB of free disk space.**
- **EditKaro takes about 8 GB of your disk with an NVIDIA card, about 4.5 GB without one**, plus about 5 GB for DaVinci
  Resolve and your videos. What is in it: [Disk space](#disk-space).
- **With an AMD or Intel graphics chip** (also the small one inside a processor): EditKaro uses it for what is really faster there; the
  words you say are written down by the processor ([Graphics cards](#graphics-cards)).
- ⚠️ **Without an NVIDIA card:** everything works, but writing down the words is slow (Hindi and Hinglish most of all),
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
| **Writing down your words** (every edit) | an NVIDIA card with 4 GB for full speed; other cards can't do it well enough yet | the processor: about 6 times as long |
| **The clean cut, zooms, words, sounds, the storyboard** | nothing special | - |
| **"Try the sample"** | nothing: no card, no login, no internet search | - |
| **B-roll** | internet; on Windows a graphics card with DirectX 12 makes the looking 4 times as fast (the small chip inside a processor: about twice) | the processor looks at the pictures |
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
| **AMD or Intel, a card of its own or the small chip inside the processor** | Each step tries itself on it once on your computer (a few minutes together) and stays there only when it is faster with the same result. The processor does the rest, your words too. DaVinci Resolve runs on them on Windows and Mac. |
| **Two chips** (many laptops) | The NVIDIA one is used. Another one: `"card"` in `settings.json` (`amd`, `intel`, `off`; [usage.md](usage.md)). |
| **Mac (any)** | EditKaro uses the processor (slow, but fine for short videos). DaVinci Resolve runs well on Apple Silicon. |

**What was tried, and on what** (26 December 2026):

| | Works, and tested | Should work, not tested by us | Doesn't, so far: the processor does it |
|---|---|---|---|
| **NVIDIA** | an RTX 3050 with 4 GB: everything on Windows; on Linux your words and the video jobs | other cards from the GTX 16-series on | on Linux: the blur's, the pictures' and the sounds' models |
| **AMD, Windows** | on the small chip inside a Ryzen laptop processor: the blur, the B-roll search's pictures and words, hands and expression, laughs and claps, whose voice it is; reading and writing 4K video | a graphics card of its own (faster than that chip); other processors with AMD graphics | your words; the better outline model on a small chip; the blurred room laid behind you |
| **Intel, Windows** | - | the same as AMD: it is asked the way ffmpeg's and Microsoft's own pages say | the same as AMD |
| **AMD or Intel, Linux** | - | reading 4K video (VAAPI); writing it, where your ffmpeg and driver have the chip's encoder | the picture and sound models, your words |

"Should work" means: it tries itself first, and when the chip refuses, is slower, or its picture isn't as good, the processor does that step. So
the worst that should happen is that it takes longer. **Do you have such a computer?** `python run.py gpu --try` tries every step now, and
`python run.py gpu --report` prints what came out as one text to send us (your chip, the times; no names, no folders). With it this table grows.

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

**EditKaro itself** (measured on Windows 11, 25 December 2026, version 2.3.0, everything installed):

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

**What only some videos need** (measured 29 December 2026). None of it comes with the setup: each part waits for the first video that uses it.

| Part | How big | Comes with |
|---|---|---|
| **The gaming library:** memes, sounds, music (EK-049) | about 125 MB | your first gaming video. Away again: "remove the gaming library" |
| The quick speech model | 0.8 GB | your first whole live stream (NVIDIA cards) |
| The careful speech model for Hindi and Hinglish | 1.5 GB | your first video in Hindi or Hinglish (NVIDIA cards) |
| The maps | 88 MB to fetch, 45 MB on your disk | your first map (a documentary) |
| The two voices of a podcast | 26 MB | your first two recordings of one talk |
| The outline for the blurred room | 0.1 GB, and 0.1 GB more for the better one | your first yes to the blur (the better one: your yes to its licence too) |
| Looking for B-roll: what is in a picture, whose face it is, scenes by their meaning | about 0.6 GB | your first video with B-roll |
| Faces, hands and laughs | 25 MB | your first full edit |
| **A made voice:** a copy of yours, or Jahnavi (EK-047) | about 5.5 GB for the model, about 5 GB for its programs | your yes to it (`myvoice --get-model`). Only with an NVIDIA card with 4 GB (it takes nearly all of it, and about 8 GB of the computer's memory while it speaks) |
| The cleaned voice | 15 MB | the first time a voice needs it |

Two things come with the setup, because nearly every video needs them: the moving graphics (they also draw the jokes of a gaming video and open the pages of proof cards; an edit should not stop in the middle for
Node.js), and with an NVIDIA card the large speech model (1.6 GB: English videos, and the English places in a Hindi one).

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

**On a chip inside the processor** (AMD Radeon Graphics in a laptop processor with 6 cores, 26 Dec 2026, a busy computer), each step against the
same processor: the outline for the blur 0.28 s a picture against 0.97; a second of 4K 60 fps written about three times as fast; the B-roll
search's pictures twice as fast; the words on them twice; 1080p video no faster, so the processor keeps that.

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

What whole edits really used of a Claude plan, measured, is in
[BE-SMART-USER.md](../BE-SMART-USER.md#what-an-edit-really-uses-measured-on-real-videos-december-2026).