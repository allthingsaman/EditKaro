# Installation

EditKaro works on **Windows, macOS and Linux**. Setting it up takes about 10-30 minutes, mostly downloads, and you do
it once. (It follows the same steps as ClipKaro; if ClipKaro already runs on your computer, most of this is done, and
the speech models are shared, so they are not downloaded again.)

EditKaro's home: **https://github.com/allthingsaman/EditKaro**

DaVinci Resolve is installed separately: [resolve.md](resolve.md).

## The easiest way: let Claude Code do it
1. Get [Claude Code](https://claude.com/claude-code) and sign in.
2. Open it in the folder where EditKaro should go (on Windows: open **Terminal**, which starts in `C:\Users\<you>`,
   a good place) and type:
   **install https://github.com/allthingsaman/EditKaro**
   If the EditKaro folder is already there, open Claude Code inside it and type **install this repo**.
3. Claude checks your computer and installs what's missing. **It finds an NVIDIA graphics card by itself** and sets
   it up. Anything that needs your password (`sudo` on Linux) or the administrator, it gives you to run yourself,
   in one block: run it, then say "done".
4. When it says "Setup complete", start Claude Code inside the EditKaro folder and say
   `edit this video: <path>`.

**You don't use a terminal or a code editor?** The Claude app for your computer does the same in its **Code** tab, step by step on
one page: [code-tab.md](code-tab.md).

The rest of this page is the same setup by hand.

## What gets installed
| | What | Why |
|---|---|---|
| 1 | **Claude Code** (or another AI helper: [AGENTS.md](../AGENTS.md)) | the editor that decides which take stays |
| 2 | **Python 3.10-3.14** (**3.12 or 3.13 recommended**; on Windows 3.13) | the language EditKaro is written in |
| 3 | **ffmpeg** with **libx264** and **libass** (and DNxHR/ProRes, which full builds have) | cutting, rendering, captions |
| 4 | **Node.js 22.19+** (optional) | helps downloads from YouTube (B-roll, style cards); 2.0.0: draws the moving graphics (subscribe button, title cards); without it the edits go on without them |
| 5 | **Git** | downloads and updates EditKaro |
| 6 | **NVIDIA driver** (only with an NVIDIA card) | fast transcription (10x or more) |
| 7 | **EditKaro itself**: `python install.py` | sets up everything else inside EditKaro's own folder |

`install.py` also downloads 33 free sound effects (from Mixkit: free for your videos, no credit needed) when none of
your folders has sounds yet ([sounds/README.md](../sounds/README.md); `--no-sounds` skips them).

**Python versions (as of December 2026):**
- 3.12 or 3.13: everything installs from ready-made packages. **Use one of these.**
- 3.14: works on Linux, but the timeline library (OpenTimelineIO) has no ready-made package for 3.14 yet, so pip
  builds it on your computer, which needs a C++ compiler and cmake. On Fedora that worked out of the box; on a Mac it
  usually fails: use 3.13. **On Windows `install.py` stops early on 3.14** and tells you to use 3.13 (the timeline
  library has Windows packages for 3.10-3.13 only).
- 3.15 (what `brew install python` gives on a Mac now): too new for the speech engine. `install.py` stops early and
  tells you what to do.

---

## Windows 10 and 11
**Checked on a real Windows computer (1.0.0).** On every change to EditKaro, a fresh Windows computer on GitHub follows
the steps below exactly: winget's ffmpeg, Python 3.13, `py -3.13 install.py`; then all of EditKaro's tests, and a short
spoken video kept in a folder with Hindi letters and spaces (`C:\Users\...\वीडियो टेस्ट\raw files\मेरा video 1.mp4`)
goes through `ingest`, `transcribe` and `takes`, which find its retake. Hindi text on pictures (pop-ups, purple cards)
is drawn with its letters joined. What a borrowed computer can't check: DaVinci Resolve and its EditKaro button, an
NVIDIA card, and your own recordings. Those are the "Windows" list in [test.md](test.md), for your first video there.

### 1. The tools
Open **Terminal** (Start → type "Terminal") and run, one by one:
```powershell
winget install -e --id Python.Python.3.13
winget install -e --id Gyan.FFmpeg
winget install -e --id Git.Git
winget install -e --id OpenJS.NodeJS.LTS
```
**Close the window and open a new one** (new programs only show up in new windows). EditKaro also finds ffmpeg by
itself right after winget installs it, even in an old window.
- **Python 3.13** (3.12 works too). Not 3.14 or newer: the timeline library has no Windows package for it yet, and
  `install.py` stops and says so. From python.org instead of winget? Tick **"Add python.exe to PATH"**, and take the
  usual **64-bit (x64)** installer, also on a laptop with an ARM (Snapdragon) processor.
- **`Gyan.FFmpeg`** is the full ffmpeg (with libx264, libass, DNxHR and ProRes), which EditKaro needs; `install.py`
  checks it has them.
- If `python` opens the Microsoft Store: Settings → Apps → Advanced app settings → App execution aliases → switch off
  the two "python" entries.

### 2. EditKaro
A new Terminal starts in `C:\Users\<you>`, which is a good place. **Don't put EditKaro in Documents, Desktop or any
folder OneDrive backs up**: your videos' results are many GB and would fill your OneDrive and slow everything down
(`install.py` warns when it is in one).
```powershell
git clone https://github.com/allthingsaman/EditKaro.git EditKaro
cd EditKaro
py -3.13 install.py
```
After that, `python run.py ...` works with any Python: EditKaro uses its own (`.venv\Scripts\python.exe`).
Using ClipKaro too? Put it next to EditKaro (`C:\Users\<you>\ClipKaro`): EditKaro then shares its sound effects,
music, brand folders and YouTube login.

**Long paths.** Windows refuses file paths longer than 260 letters unless "long paths" are switched on. EditKaro's own
file names are short, so in `C:\Users\<you>\EditKaro` this never matters; `install.py` warns when EditKaro sits deep
inside other folders. To switch long paths on anyway, open **Terminal as administrator** (right-click Start →
"Terminal (Admin)") and run this one line yourself, then restart the computer:
```powershell
New-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" -Name LongPathsEnabled -Value 1 -PropertyType DWORD -Force
```

### 3. An NVIDIA graphics card
Install or update its driver with the [NVIDIA App](https://www.nvidia.com/en-us/software/nvidia-app/) first (check:
`nvidia-smi` in a new Terminal shows the card). `install.py` then finds the card by itself, installs NVIDIA's helper
files into `.venv` (about 1.5-2.5 GB; on Windows they are DLL files in `.venv\Lib\site-packages\nvidia\...\bin`, which
EditKaro loads itself) and runs a short GPU test. No CUDA Toolkit install is needed. Without an NVIDIA card it still
works, more slowly (transcribing Hindi then takes 1-4 times the video's length).

**An AMD or Intel chip?** Nothing to install but its normal driver. Each step tries itself on it once and stays there only when it is faster
with the same result ([requirements.md](requirements.md#graphics-cards)).

### 4. DaVinci Resolve for Windows
The normal installer from Blackmagic's site ([resolve.md](resolve.md), section 3.2): keep the folder it suggests
(`C:\Program Files\Blackmagic Design\DaVinci Resolve`), or tell EditKaro where it is in `settings.local.json`:
`{"resolve_app": "D:\\Resolve\\Resolve.exe"}`. Differences from Linux:
- **No edit copies.** Resolve for Windows opens phone and camera video (H.264/H.265, AAC sound) directly
  (`export --originals`, or settings `"resolve_copies": "no"`). A recording with a variable frame rate still gets
  copies, because Resolve drifts out of sync on it; EditKaro says so.
- **A noisy recording's cleaned voice** reaches Resolve as a sound file next to your video on the voice track (A1),
  linked to the picture (on Linux the edit copies carry it).
- **Resolve makes the MP4 itself.** The EditKaro button sets the Deliver page to H.264 MP4; `final` then only evens
  the sound to YouTube's loudness (the picture is copied, nothing re-made).
- The EditKaro button goes to `%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Utility\EditKaro.lua`.
- **Close Resolve before a clean-up**: Windows can't delete a file a program has open (the clean-up skips those and
  tells you).

### 5. Moving from another computer
`git clone` brings everything that is on GitHub. Your own files are never on GitHub: copy them across (a USB stick or
a cloud folder) into the same places, if you have them:

| What | Where |
|---|---|
| your private settings | `settings.local.json` in the EditKaro folder |
| your preferences (1.2.0) | `CLAUDE.local.md` in the EditKaro folder |
| the rules EditKaro learned from you (2.0.0) | `rules.md` in the EditKaro folder; the history of what `learn` offered: `learn-history.json` in EditKaro's cache folder (`~/.cache/editkaro`) |
| which channels your style card measured (needed only to update the card) | `styles/movie-review/sources.json` |
| your music, sound effects, logo and outro | `music/`, `sounds/`, `brand/` in the EditKaro folder, or the same folders in ClipKaro's folder (clone ClipKaro next to EditKaro first) |
| your YouTube login file | `cookies.txt` or `www.youtube.com_cookies.txt` in the EditKaro folder (or export it again: [user-guide.md](user-guide.md), "YouTube asks you to sign in") |
| the B-roll library's memory (010): what EditKaro learned about every clip and picture it found, and where each video used it | `library.db` in EditKaro's cache folder (`~/.cache/editkaro`; a few MB). Copy it while EditKaro isn't running. The downloads beside it (`assets/`, GB) may stay behind: a clip is downloaded again, only the seconds needed, when a video needs it (010, phase 2: `python run.py library --check` lists what is missing there) |

Finished projects in `output/` don't need to move. Start an unfinished one again from its raw video on the new
computer (its notes point at the old computer's files).

## macOS
Install [Homebrew](https://brew.sh) if needed, then:
```bash
brew install python@3.13 ffmpeg-full git node
git clone https://github.com/allthingsaman/EditKaro.git EditKaro
cd EditKaro
python3.13 install.py
```
Two Mac details (November 2026):
- **`python@3.13`, not `python`:** `brew install python` gives 3.15, too new for the speech engine. Only install.py
  needs `python3.13`; afterwards `python3 run.py ...` works.
- **`ffmpeg-full`, not `ffmpeg`:** Homebrew's plain ffmpeg has no libass. `ffmpeg-full` has everything; Homebrew keeps
  it off the PATH, and EditKaro finds it by itself.

Macs have no NVIDIA card, so transcription runs on the processor: it works, but slowly (for Hindi, 1-4 times the
video's length). Apple Silicon (M1 or newer) is the Mac to use.

## Linux
Type `python3` wherever the docs say `python`.

### Fedora
Fedora's own ffmpeg (`ffmpeg-free`) has no libx264. Use the full ffmpeg from RPM Fusion. Run these yourself (they need
your password):
```bash
# 1. RPM Fusion (skip if it's already on)
sudo dnf install https://mirrors.rpmfusion.org/free/fedora/rpmfusion-free-release-$(rpm -E %fedora).noarch.rpm https://mirrors.rpmfusion.org/nonfree/fedora/rpmfusion-nonfree-release-$(rpm -E %fedora).noarch.rpm
# 2. the full ffmpeg (fine if it says "No packages to remove for argument: ffmpeg-free")
sudo dnf swap ffmpeg-free ffmpeg --allowerasing
# 3. the rest (gcc-c++ and cmake are only needed with Python 3.14, to build the timeline library)
sudo dnf install git python3-pip nodejs gcc-c++ cmake
```
**NVIDIA card?** If `nvidia-smi` doesn't show it yet:
```bash
sudo dnf install akmod-nvidia xorg-x11-drv-nvidia-cuda
```
Wait 5-10 minutes until `modinfo -F version nvidia` prints a version, then restart. With **Secure Boot** on, sign the
driver first (the steps are in [resolve.md](resolve.md), Fedora section, step 0). Use only one source for the NVIDIA
driver; don't mix them. (DaVinci Resolve 21 wants driver 580.119.02 or newer.)

### Ubuntu, Debian, Linux Mint
```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip ffmpeg git nodejs
```
Don't skip `python3-venv`. NVIDIA: `sudo ubuntu-drivers install`, restart, check `nvidia-smi`.

### Arch, Manjaro
```bash
sudo pacman -S python ffmpeg git nodejs npm
```

### Then, on every Linux
```bash
git clone https://github.com/allthingsaman/EditKaro.git EditKaro
cd EditKaro
python3 install.py
```

---

## What `install.py` does
```
python install.py              # everything; an NVIDIA card is found and set up by itself
python install.py --cpu        # skip the NVIDIA part
python install.py --models     # also download the speech models now (useful without an NVIDIA card)
python install.py --no-sounds  # don't download the free starter sound effects
python install.py --no-graphics  # don't set up the moving graphics' engine (2.0.0)
```
1. **Checks your tools**: Python, ffmpeg (with libx264, libass, DNxHR and ProRes), Node.js. If something is missing it
   prints an `[X]` line with the exact command for **your** system.
2. **Sets up EditKaro's private parts** in a `.venv` folder: the speech engine (faster-whisper), the timeline library
   (OpenTimelineIO), a few helpers.
3. **Looks at your graphics card** and says what will be used. An NVIDIA card: it installs NVIDIA's helper files into `.venv` (about 1.5-2.5 GB;
   reused from pip's cache if ClipKaro got them already), runs a quick GPU test, and makes sure the speech models are
   there. AMD, Intel or none: nothing extra is downloaded.
4. **Sound effects**: the free starter set, only when none of your folders (EditKaro's or ClipKaro's) has sounds yet.
   A sound you delete stays deleted.
5. **Moving graphics** (2.0.0): with Node.js 22.19 or newer, the graphics engine and its browser (about 270 MB, once,
   in EditKaro's cache folder). Without Node.js it says so in one line, and the edits go on without moving graphics.
6. **Says whether DaVinci Resolve and PostKaro** (the posting app, optional) are installed.
7. On Windows: warns if the folder is inside OneDrive, or so deep that long paths could fail.

It changes nothing outside the EditKaro folder, except the downloaded models (below). **You can run it again any
time**; finished work is skipped, and a broken download continues where it stopped.

A good run on Windows looks like this (the Windows check's own run: no NVIDIA card, `--cpu`, Resolve not yet
installed):
```
== EditKaro setup ==
[ok] Python 3.13.17
[ok] ffmpeg (version 9.1-full_build-www.gyan.dev, C:\Users\you\AppData\Local\Microsoft\WinGet\Links\ffmpeg.EXE)
[ok] ffprobe
[ok] ffmpeg has libx264, libass, DNxHR and ProRes
[ok] node v22.23.5 (helps YouTube downloads)
-> creating .venv ...
-> installing Python packages (first time takes a few minutes) ...
[ok] Python packages (yt-dlp up to date)
[ok] rapidocr (text on screen)
[!] DaVinci Resolve is not installed. EditKaro hands every edit to it: download the free DaVinci Resolve for Windows
    and run its installer ...
[ok] Claude's helpers may save their answers in EditKaro's own folders (output, styles)
[ok] sound effects: 33 free starter sounds downloaded into C:\Users\you\EditKaro\sounds
[ok] moving graphics engine
-> PostKaro (the posting app, optional) is not installed. ... say "install PostKaro" in Claude Code to add it

Setup complete. Open this folder in Claude Code (or another AI coding agent, see AGENTS.md) and say:
    edit this video: "C:\Users\you\Videos\my video.mp4"
```

## Free keys for GIFs (optional)
EditKaro finds more GIFs with two free keys. Put them into `~/.cache/editkaro/keys.json` yourself (Windows:
`C:\Users\<you>\.cache\editkaro\keys.json`), never into a chat:
```json
{"giphy": "...", "tumblr": "...", "klipy": "..."}
```
- **Tumblr:** sign in at tumblr.com, open tumblr.com/oauth/apps, "Register application" (any name and a website such as
  `http://localhost`), and copy the **OAuth consumer key** (the long one) as `"tumblr"`.
- **KLIPY:** make a partner account at partner.klipy.com, create an app, and copy its API key as `"klipy"`.
- Without a key that source is skipped, with one line saying so. The order and the web hunt are in `settings.json`
  (`broll_gif_sources`, `gif_hunt`).

## A made voice (optional)
EditKaro can speak a script in a copy of your own voice, or in the ready voice Jahnavi ([your-voice.md](your-voice.md)). The voice model for that is big and never comes by itself:
```bash
python run.py myvoice --get-model           # shows the size and the licence, and stops
python run.py myvoice --get-model --agree   # your yes: fetches it
```
- **Size:** about 5.5 GB for the model and about 5 GB for the programs it runs on. While it is fetched it wants 14 GB free. When it stops in the middle, the same command goes on.
- **Where:** `voice-model` in EditKaro's cache (`~/.cache/editkaro/`), with a Python environment of its own. EditKaro's own packages stay as they are.
- **Every part is checked** after the download: one fixed version of the model and its code, not simply the newest.
- **What it needs:** an NVIDIA card with 4 GB, and Python 3.10 to 3.13. On other computers it doesn't work, and EditKaro says so.
- **Licence:** Apache-2.0, free for every use; one part is CC BY 4.0, which wants its name said.
- **Away again:** delete the folder `voice-model`. Your voice itself is something else: `python run.py myvoice --forget`.

## Check that it works
**The nicest check:** open Claude in the EditKaro folder and say **try the sample**. A made-up recording that comes with EditKaro is edited from start
to end in a few minutes, and Claude tells you whether every mistake in it was found ([usage.md](usage.md), "sample").
```bash
python run.py test --full          # EditKaro's own tests: a tiny drawn video, start to end (about a minute)
python run.py gpu large-v3-turbo   # with an NVIDIA card: the real speech model on it
python run.py gpu                  # what runs on the graphics card here, what doesn't, and why
python run.py gpu --try            # the small models tried on your card now, processor against card (a few seconds each)
python run.py gpu --report         # the same as one text to send, when your card isn't NVIDIA's (no names, no folders)
```
**What the card needs:** its normal driver. The speech model runs on NVIDIA cards only; the video jobs on any make where they are faster; the
picture models on Windows with DirectX 12 (a 25 MB add-on EditKaro installs with the first blur or B-roll search). Nothing else to set up; without a
card everything runs on the processor. Close games and DaVinci Resolve before a long edit: they keep the card for themselves.

## Where things are kept
| What | Where | Size |
|---|---|---|
| EditKaro's private parts | `.venv` inside EditKaro | about 0.6 GB, about 2.5 GB with an NVIDIA card |
| Speech models (shared with ClipKaro) | `~/.cache/huggingface/hub/` (Windows: `C:\Users\<you>\.cache\huggingface\hub`) | 1.7 GB, 3.2 GB with an NVIDIA card |
| EditKaro's models and the B-roll library | `~/.cache/editkaro/` (Windows: `C:\Users\<you>\.cache\editkaro`; `EDITKARO_CACHE` changes it): the library's memory in `library.db`, its downloads in `assets/`, small models in `models/` (the one that finds library moments by meaning, 58 MB, comes by itself the first time the library is searched) | about 1 GB, plus the library (it grows with use) |
| Your projects | `output/` inside EditKaro | a few hundred MB for a clean cut, 2-3 GB for a full edit, plus your exported video (on Linux plus the edit copies: tens of GB per hour of video) |

All parts and their sizes: [requirements.md](requirements.md#disk-space).

### Short of space? Another drive
Ask Claude Code: **"move EditKaro's material to D:"**. It moves the B-roll library (`~/.cache/editkaro`), your projects
(`output/`) and your recordings into one folder there (for example `D:\EditKaro`), checks that every file arrived
before deleting anything, and leaves a link at each old place (a Windows "junction"). Your edits, DaVinci Resolve and
EditKaro go on as before, and new downloads land on the other drive by themselves; nothing in the library's memory
changes (it names its files from its own folder). Then it runs `python run.py access --allow`: Claude's helpers may save their
answers in the new place too, so no edit waits at a permission question while you are away. Your exports follow too: Resolve's Deliver page is set to the
project's `final` folder inside `output/`.
- Instead of links: the environment variables `EDITKARO_CACHE` and `EDITKARO_OUTPUT` point EditKaro at other folders.
  Projects made before still name the old place, so move them with links anyway.
- DaVinci Resolve's own cache (render cache, optimized media): Resolve > Preferences > System > Media Storage, with a
  folder on the other drive at the top; for a project already made, File > Project Settings > Master Settings >
  Working Folders.
- The speech models (`~/.cache/huggingface`) are shared with ClipKaro: move them only with ClipKaro in mind.

## Updating
Ask Claude Code inside the EditKaro folder: **update EditKaro**. Or by hand: `git pull`, then `python install.py`.

## Removing EditKaro
Delete the EditKaro folder (your original videos are never inside it). The speech models are shared with ClipKaro:
keep them if you use ClipKaro.
