# Which editing program: DaVinci Resolve, CapCut or Kdenlive

Written 2026-11-17.

EditKaro does the first, boring part of editing: it removes the retakes and the dead air. You then
finish the video in a real editing program. There you add memes, movie clips and titles, and you
make the final file for YouTube.

This page compares three programs and says which one you chose, and why. Words like timeline,
track, codec and render are explained in [glossary.md](glossary.md).

**Decision (2026-11-17):**
- **DaVinci Resolve (free)** on Fedora 43, installed with davincibox (see [resolve.md](resolve.md)).
- **Kdenlive** is the backup, if Resolve is too heavy for your laptop.
- **CapCut is ruled out.**

---

## The three side by side

| | DaVinci Resolve (free) | CapCut | Kdenlive |
|---|---|---|---|
| **Price** | Free. A paid "Studio" version exists (about US$295, one time; price not checked on Blackmagic's own site) | Free, with a paid "Pro" subscription | Free |
| **Open source?** | No | No | Yes |
| **Windows** | Yes | Yes | Yes |
| **Mac** | Yes (Apple Silicon, macOS 15 or newer) | Yes | Yes |
| **Linux** | **Yes** (officially Rocky Linux 8.6; on Fedora through davincibox) | **No** | Yes |
| **Can it open a timeline made by another program?** | Yes: OTIO, FCP 7 XML, FCPXML, EDL, AAF | No documented way* | Yes: OTIO |
| **Easy for a beginner?** | Hard at first. Many pages and buttons, but very well documented | Very easy | In between |
| **Reads your phone videos on Linux?** | **No** (free version): needs edit copies, which EditKaro makes | n/a (no Linux) | Yes |
| **Computer it asks for** | Linux: **32 GB memory**, graphics card with 4 GB of video memory, NVIDIA driver 580.119.02+ | Not published | No high minimum; much lighter |

\* One outside tutorial mentions an "experimental" EDL import in CapCut's desktop app. CapCut's own
pages don't mention any timeline import. It was not confirmed.

What the table words mean:

- **Timeline import** means opening a cut made in another program. Without it, EditKaro's work can't
  reach the editor.
- **OTIO**, **FCP 7 XML**, **FCPXML**, **EDL** and **AAF** are file types that describe a timeline:
  which clips, in what order, cut where. EditKaro writes OTIO (main) and FCP 7 XML (second).

---

## DaVinci Resolve

**What it is.** A full professional editing program from Blackmagic Design. The free version is
enough for 1080p YouTube videos. (Blackmagic's codec list says writing "4K and above" needs the paid
Studio version. It is unclear whether that includes Ultra HD 3840×2160.) The latest version on
2026-11-17 was 21.2 (4 Nov 2026).

**Good for you:**

- It runs on Linux, Windows and Mac, so you can use it on both of your systems.
- It opens EditKaro's timeline (`timeline.otio`) with the cuts, your picture on track V1, your sound
  on track A1, and coloured markers on the ruler. A marker is a coloured flag at a moment on the
  timeline. EditKaro uses red flags for removed pieces and yellow for "please check".
- It has very good tools for colour, sound and titles, and many free tutorials.

**The catches:**

1. **The free version on Linux can't read phone video.** Phones record H.264 or H.265 picture with
   AAC sound. Blackmagic's own codec list (Resolve 21.1, September 2026) says:
   - H.264 and H.265 are "Studio only" on Linux;
   - AAC sound can't be read on Linux at all, even in Studio.
   So on Linux, EditKaro makes **edit copies** in DNxHR SQ with PCM sound. These are big files that
   Resolve reads easily. On Windows and Mac this isn't needed, because Resolve uses the system's own
   readers there.

2. **The free version on Linux can't write H.264 either.** The codec list says writing H.264 needs
   Studio *and* an NVIDIA card. So on Linux you render a DNxHR or ProRes file from Resolve. Then one
   ffmpeg command turns it into a YouTube-ready MP4 (see [resolve.md](resolve.md), "Make the video
   for YouTube").

3. **It asks for a strong computer.** Blackmagic's minimums for Resolve 21 (readme, 3 Jun 2026):

   | | Linux | Windows | Mac |
   |---|---|---|---|
   | Memory (RAM) | 32 GB | 16 GB (32 GB for the Fusion page) | 8 GB (16 GB for Fusion) |
   | Video memory | 4 GB | 4 GB | Apple Silicon |

   **Your laptop has 14 GB of memory and an RTX 3050 with 4 GB of video memory.** That is below the
   Linux minimum for memory, and exactly at the minimum for video memory. Expect:
   - slower playback;
   - possible crashes on long timelines;
   - trouble on the heavy Fusion page (avoid it).
   [resolve.md](resolve.md) has tips (lower the playback quality, close other programs).

4. **It is a lot to learn.** You will only need two of its pages: **Edit** (cutting and placing
   things) and **Deliver** (making the final file). [resolve.md](resolve.md) covers both in plain
   steps.

**Install route on Fedora 43.** Resolve is made for Rocky Linux. On Fedora it is installed inside a
"box" called davincibox, made with distrobox. Your NVIDIA card is passed into the box with the NVIDIA
Container Toolkit. The steps are in [resolve.md](resolve.md).

---

## CapCut

**What it is.** A popular, easy editor for phones and computers, with many templates and effects.

**Why it is ruled out:**

1. **No Linux version.** CapCut's desktop page lists Windows and macOS only
   ([capcut.com, checked 2026-11-17](https://www.capcut.com/tools/desktop-video-editor)). You edit on
   Fedora.
2. **No way to open a timeline from another program.** CapCut's own pages mention no OTIO, XML, AAF
   or EDL import. So EditKaro's cut could not reach it. You would have to redo every cut by hand,
   which defeats the purpose of EditKaro.

It would still be fine on Windows for a video made from scratch. But it can't take EditKaro's work.

---

## Kdenlive (the backup)

**What it is.** A free, open-source editor made by the KDE community. It runs on Linux, Windows and
Mac. The latest version on 2026-11-17 was **26.08.3** (7 Nov 2026).

**Good for you:**

- **It is much lighter than Resolve.** It is the safe choice if 14 GB of memory turns out to be too
  little for Resolve.
- **It reads phone video (H.264 with AAC sound) directly on Linux**, so no edit copies are needed.
  It uses ffmpeg inside.
- **It opens OTIO timelines.** OTIO import and export were rebuilt in version 25.04 (April 2025).
  They carry clips, gaps, markers and guides. Effects and transitions don't travel between programs.

**The catches:**

- **Fewer polished tools than Resolve** for colour and sound.
- **Moving an OTIO file from Resolve to Kdenlive has one open problem.** A report from 23 Jun 2026
  (KDE bug 503692) says the clips landed only in Kdenlive's bin (its media list), not on the
  timeline. EditKaro's own `timeline.otio` hasn't been tried in Kdenlive yet.
- **Marker colours may not match** Resolve's. This is not tested.

**If you switch to Kdenlive:**
1. Run `python3 run.py export <project> --originals`. Kdenlive reads your original files, so no copies
   are needed.
2. In Kdenlive, use the OTIO import in the **File** menu. Pick `resolve/timeline.otio`. The exact menu
   wording may differ between Kdenlive versions.

These steps are not tested yet. Tell Claude if something doesn't come in right.

---

## Why Resolve (decision of 2026-11-17)

You chose DaVinci Resolve (free) because:

1. **It opens EditKaro's cuts with the markers on the ruler.** In a test on Resolve 21.1 (October
   2026), marker names and colours came through from OTIO, and so did the track layout.
2. **It runs on both of your systems.** On Fedora (through davincibox) and on Windows. On Windows it
   reads your phone files directly.
3. **It is free and widely taught.** Most YouTube editing tutorials use it.
4. **It is the stronger tool for later phases:** B-roll, GIFs and memes on track V2, titles, colour
   and sound work.

You chose it **knowing** that:
- Blackmagic asks for 32 GB of memory on Linux, and your laptop has 14 GB;
- on Linux it needs EditKaro's big edit copies (DNxHR SQ, chosen as YouTube-grade quality);
- the final MP4 needs one extra ffmpeg step.

If Resolve is too slow or crashes on your laptop, switch to **Kdenlive** (above), or edit in Resolve on
**Windows**. There Resolve asks for 16 GB, reads phone files directly, and can write H.264 itself.

Sources and dates for every fact on this page are in [research.md](research.md), topics 1–3.
