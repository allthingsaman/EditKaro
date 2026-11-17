# Installation

EditKaro works on **Windows, macOS and Linux**. Setting it up takes about 10-30 minutes, mostly
downloads, and you do it once. (It follows the same steps as ClipKaro; if ClipKaro already runs on
your computer, most of this is done, and the speech models are shared, so they are not downloaded again.)

DaVinci Resolve is installed separately: [resolve.md](resolve.md).

## The easiest way: let Claude Code do it
1. Get [Claude Code](https://claude.com/claude-code) and sign in.
2. Open it in the folder where EditKaro should go and type: **install this repo** (with the link to
   your EditKaro repository, once you have put it on GitHub), or, if the folder is already there,
   open Claude Code inside it and type **install this repo**.
3. Claude checks your computer and installs what's missing. **It finds an NVIDIA graphics card by
   itself** and sets it up. Anything that needs your password (`sudo` on Linux), it gives you to run
   yourself, in one block: run it, then say "done".
4. When it says "Setup complete", start Claude Code inside the EditKaro folder and say
   `edit this video: <path>`.

The rest of this page is the same setup by hand.

## What gets installed
| | What | Why |
|---|---|---|
| 1 | **Claude Code** (or another AI helper: [AGENTS.md](../AGENTS.md)) | the editor that decides which take stays |
| 2 | **Python 3.10-3.14** (**3.12 or 3.13 recommended**) | the language EditKaro is written in |
| 3 | **ffmpeg** with **libx264** and **libass** (and DNxHR/ProRes, which full builds have) | cutting, rendering and the edit copies |
| 4 | **Node.js 20+** (optional) | helps download public test videos from YouTube |
| 5 | **Git** | downloads and updates EditKaro |
| 6 | **NVIDIA driver** (only with an NVIDIA card) | fast transcription (10x or more) |
| 7 | **EditKaro itself**: `python install.py` | sets up everything else inside EditKaro's own folder |

**Python versions (as of November 2026):**
- 3.12 or 3.13: everything installs from ready-made packages. **Use one of these.**
- 3.14: works, but the timeline library (OpenTimelineIO) has no ready-made package for 3.14 yet, so pip
  builds it on your computer, which needs a C++ compiler and cmake. On Fedora that worked out of the
  box (it's how it was tested); on Windows and Mac it usually fails: use 3.13.
- 3.15 (what `brew install python` gives on a Mac now): too new for the speech engine. `install.py`
  stops early and tells you what to do.

---

## Windows 10 and 11
Open **Terminal** (Start → type "Terminal") and run, one by one:
```powershell
winget install -e --id Python.Python.3.13
winget install -e --id Gyan.FFmpeg
winget install -e --id Git.Git
winget install -e --id OpenJS.NodeJS.LTS
```
**Close the window and open a new one** (new programs only show up in new windows). EditKaro also
finds ffmpeg by itself right after winget installs it, even in an old window.

Then download EditKaro and set it up. A new Terminal starts in `C:\Users\<you>`, which is a good
place. **Don't put EditKaro in Documents, Desktop or any folder OneDrive backs up**: your videos'
results and the edit copies are many GB and would fill your OneDrive and slow everything down.
```powershell
git clone <your EditKaro repository link> EditKaro
cd EditKaro
py -3.13 install.py
```
After that, `python run.py ...` works with any Python: EditKaro uses its own.

If `python` opens the Microsoft Store: Settings → Apps → Advanced app settings → App execution aliases
→ switch off the two "python" entries.

**NVIDIA card?** Install or update its driver with the NVIDIA App first; `install.py` then sets it up.

On Windows, DaVinci Resolve opens your phone and camera videos directly: no edit copies are needed
(`export --originals`, or settings `"resolve_copies": "no"`).

## macOS
Install [Homebrew](https://brew.sh) if needed, then:
```bash
brew install python@3.13 ffmpeg-full git node
git clone <your EditKaro repository link> EditKaro
cd EditKaro
python3.13 install.py
```
Two Mac details (November 2026):
- **`python@3.13`, not `python`:** `brew install python` gives 3.15, too new for the speech engine.
  Only install.py needs `python3.13`; afterwards `python3 run.py ...` works.
- **`ffmpeg-full`, not `ffmpeg`:** Homebrew's plain ffmpeg has no libass. `ffmpeg-full` has
  everything; Homebrew keeps it off the PATH, and EditKaro finds it by itself.

Macs have no NVIDIA card, so transcription runs on the processor: it works, but slowly (for Hindi, 1-4
times the video's length). Apple Silicon (M1 or newer) is the Mac to use.

## Linux
Type `python3` wherever the docs say `python`.

### Fedora (your laptop)
Fedora's own ffmpeg (`ffmpeg-free`) has no libx264. Use the full ffmpeg from RPM Fusion. Run these
yourself (they need your password):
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
Wait 5-10 minutes until `modinfo -F version nvidia` prints a version, then restart. With **Secure
Boot** on, sign the driver first (the steps are in [resolve.md](resolve.md), Fedora section, step 0).
Use only one source for the NVIDIA driver; don't mix them. (DaVinci Resolve 21 wants driver
580.119.02 or newer.)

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
git clone <your EditKaro repository link> EditKaro
cd EditKaro
python3 install.py
```

---

## What `install.py` does
```
python install.py            # everything; an NVIDIA card is found and set up by itself
python install.py --cpu      # skip the NVIDIA part
python install.py --models   # also download the speech models now (useful without an NVIDIA card)
```
1. **Checks your tools**: Python, ffmpeg (with libx264, libass, DNxHR and ProRes), Node.js. If
   something is missing it prints an `[X]` line with the exact command for **your** system.
2. **Sets up EditKaro's private parts** in a `.venv` folder: the speech engine (faster-whisper), the
   timeline library (OpenTimelineIO), a few helpers.
3. **Looks for an NVIDIA card.** If it finds one, it installs NVIDIA's helper files into `.venv` (about
   1.5-2.5 GB; reused from pip's cache if ClipKaro got them already), runs a quick GPU test, and makes
   sure the speech models are there.
4. Warns if the folder is inside OneDrive (Windows).

It changes nothing outside the EditKaro folder, except the downloaded models (below). **You can run
it again any time**; finished work is skipped, and a broken download continues where it stopped.

A good run on your Fedora laptop looks like this:
```
== EditKaro setup ==
[ok] Python 3.14.8
[ok] ffmpeg
[ok] ffprobe
[ok] ffmpeg has libx264, libass, DNxHR and ProRes
[ok] node v24.22.2 (helps YouTube downloads)
[ok] Python packages (yt-dlp up to date)
[ok] NVIDIA GPU found (1): setting up GPU transcription
[ok] GPU: 1 NVIDIA GPU(s) ready for transcription ("tiny" ran on the GPU)
Setup complete.
```

## Check that it works
```bash
python run.py test --full          # EditKaro's own tests: a tiny drawn video, start to end (about a minute)
python run.py gpu large-v3-turbo   # with an NVIDIA card: the real speech model on it
```

## Where things are kept
| What | Where | Size |
|---|---|---|
| EditKaro's private parts | `.venv` inside EditKaro | about 1 GB, about 3 GB with an NVIDIA card |
| Speech models (shared with ClipKaro) | `~/.cache/huggingface/hub/` | 0.6-3 GB |
| The sound-event model (YAMNet) | `~/.cache/editkaro/models/` (`EDITKARO_CACHE` changes it) | 16 MB |
| Your projects | `output/` inside EditKaro | a few hundred MB per video, plus the edit copies (tens of GB per hour of video) |

## Updating
Ask Claude Code inside the EditKaro folder: **update EditKaro**. Or by hand: `git pull`, then
`python install.py`.

## Removing EditKaro
Delete the EditKaro folder (your original videos are never inside it). The speech models are shared
with ClipKaro: keep them if you use ClipKaro.
