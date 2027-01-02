# Research notes: what was checked, what was chosen, and why

Written 2026-11-17. This page collects the facts EditKaro's design rests on. Each topic says what
was found, where it came from (with a link and a date or version), and what EditKaro chose.

You don't need to read this to use EditKaro. It is here so that you (or Claude, later) can check
why something was done a certain way, and re-check it when programs change.

Words like codec, marker or timeline are explained in [glossary.md](glossary.md).

**Short version**

- The free DaVinci Resolve on Linux can't read normal phone video (H.264/H.265 picture, AAC sound).
  EditKaro therefore makes edit copies in DNxHR SQ with PCM sound on Linux.
- Resolve installs best on Fedora 43 inside a "box" (davincibox). The NVIDIA card reaches the box
  through the NVIDIA Container Toolkit.
- The timeline goes to Resolve as an OTIO file first, and as an FCP 7 XML file second.
- Retakes are found by matching sentences by how they sound. EditKaro does not depend on the speech
  engine writing down every "umm".
- Tenor's GIF service is closed. GIPHY works on a free, rate-limited key.

**Contents**

1. [Free DaVinci Resolve on Linux: which files it can read](#1-free-davinci-resolve-on-linux-which-files-it-can-read)
2. [Installing Resolve on Fedora 43](#2-installing-resolve-on-fedora-43)
3. [Getting the timeline into Resolve: OTIO and FCP 7 XML](#3-getting-the-timeline-into-resolve-otio-and-fcp-7-xml)
4. [Python packages: versions and licences](#4-python-packages-versions-and-licences)
5. [Making the speech engine keep "umm", stutters and false starts](#5-making-the-speech-engine-keep-umm-stutters-and-false-starts)
6. [Matching repeated sentences](#6-matching-repeated-sentences)
7. [GIF services](#7-gif-services)
8. [Sound-event class numbers (YAMNet)](#8-sound-event-class-numbers-yamnet)
9. [Open questions: to test by hand](#9-open-questions-to-test-by-hand)

---

## 1. Free DaVinci Resolve on Linux: which files it can read

### What was found

**Current version.** DaVinci Resolve 21.2 came out on 4 Nov 2026 (updated 9 Nov 2026). Its only
Linux change is an ACES 2.0 fix. Its HE-AAC sound fix is for Windows only.
Source: [newsshooter, 4 Nov 2026](https://www.newsshooter.com/2026/11/04/blackmagic-design-davinci-resolve-21-2/).

**Blackmagic's official codec list.** "DaVinci Resolve 21.1 Supported Formats and Codecs", dated
September 2026, has a "Rocky Linux 8.6 (CUDA)" section. That section is the Linux answer.
Source: [Resolve 21 codec list (PDF)](https://documents.blackmagicdesign.com/SupportNotes/DaVinci_Resolve_21_Supported_Codec_List.pdf).
The Resolve 20 list (July 2025) gives the same Linux answers:
[Resolve 20 codec list (PDF)](https://documents.blackmagicdesign.com/SupportNotes/DaVinci_Resolve_20_Supported_Codec_List.pdf).

What the Linux section says:

| Format | Can Resolve on Linux read it? | Can it write it? |
|---|---|---|
| H.264 (mov, mp4, mkv, mxf) | **Studio (paid) only** | Studio **and** an NVIDIA card only |
| H.265 / HEVC (mov, mp4, mkv, mxf) | **Studio only** | Studio and NVIDIA only |
| Apple ProRes (mov, mkv, mxf) | Yes, every kind (Proxy, LT, 422, HQ, 4444, XQ) | Yes: 422, 422 HQ, 422 LT, 422 Proxy, 4444, 4444 XQ |
| Avid DNxHR (mov, mxf) | Yes | Yes: LB, SQ, HQ, HQX, 444 |
| AV1 (mov, mp4, mkv) | "Yes, GPU accelerated (Nvidia graphics)" | NVIDIA only |
| GIF | Yes | Yes |
| WAV / AIFF (PCM sound) | Yes | WAV: yes |
| **AAC / M4A sound** | **No** (in both free and Studio) | No |
| MP3, FLAC, Opus, AC-3 sound | Yes | MP3 and FLAC only |
| Sound inside mov / mxf / mp4 | "All decodable audio formats listed above" | PCM, MP3, FLAC |

A footnote adds: "Encoding video resolutions >= 4K is only supported with DaVinci Resolve Studio."

So, for your phone recordings:

- **The picture (H.264 or H.265) can't be read by the free version on Linux.** This is confirmed by
  both lists.
- **The sound (AAC) can't be read on Linux at all.** It is confirmed too. A file with AAC sound opens,
  but plays silent.
- **ProRes and DNxHR in a .mov, with PCM sound, can be read.** This is confirmed.

On Windows and macOS, Resolve also reads "most formats natively supported by the operating system"
(same PDF, notes). That is why no copies are needed there.

**Resolve 21's minimum computer** (Blackmagic readme, updated 3 Jun 2026,
[link](https://www.blackmagicdesign.com/us/support/content/readme/2cda7ec076ea4b25aaa007fc68a5cbfc)):

| | Linux | Windows | macOS |
|---|---|---|---|
| System | Rocky Linux 8.6 | Windows 10 Creators Update | macOS 15, Apple Silicon |
| Memory (RAM) | **32 GB** | 16 GB (32 GB with Fusion) | 8 GB (16 GB with Fusion) |
| Graphics card | 4 GB of video memory; CUDA 12.8 or OpenCL 1.2 | 4 GB of video memory | Apple Silicon |
| NVIDIA driver | Studio driver 580.119.02 or newer | Studio driver 581.57 or newer | n/a |

**How big the edit copies get.** ProRes figures are Apple's own targets
([Apple ProRes White Paper, April 2022, appendix](https://www.apple.com/final-cut-pro/docs/Apple_ProRes.pdf)).
Each cell is megabits per second / gigabytes per hour:

| | 1080p 25 fps | 1080p 30 fps | 4K (UHD) 25 fps | 4K (UHD) 30 fps |
|---|---|---|---|---|
| ProRes 422 Proxy | 38 / 17 | 45 / 20 | 151 / 68 | 182 / 82 |
| ProRes 422 LT | 85 / 38 | 102 / 46 | 342 / 154 | 410 / 185 |
| ProRes 422 | 122 / 55 | 147 / 66 | 492 / 221 | 589 / 265 |
| ProRes 422 HQ | 184 / 83 | 220 / 99 | 737 / 332 | 884 / 398 |

DNxHR figures are **worked out, not copied**. The 23.976 fps rates (1080p: LB 34, SQ 110,
HQ 166 Mb/s; UHD: 137, 441, 666 Mb/s) come from
[The Post Flow's cheat sheet (Aug 2026, citing Avid)](https://thepostflow.com/filmmaker-resources/codec-bitrate-cheat-sheet/).
They were scaled to 25 and 30 fps. GB per hour = Mb/s × 0.45. The 30 fps results match a second
table ([thepostflow ?p=7919](https://thepostflow.com/?p=7919)). Avid's own page could not be opened.

| | 1080p 25 fps | 1080p 30 fps | 4K (UHD) 25 fps | 4K (UHD) 30 fps |
|---|---|---|---|---|
| DNxHR LB | ~36 / 16 | ~43 / 19 | ~143 / 64 | ~171 / 77 |
| DNxHR SQ | ~115 / 52 | ~138 / 62 | ~460 / 207 | ~551 / 248 |
| DNxHR HQ (and HQX) | ~173 / 78 | ~208 / 93 | ~694 / 312 | ~833 / 375 |

**Measured by EditKaro (2026-11-17).** A DNxHR SQ edit copy of a 2 min 38 s, 720p, 30 fps test
recording was 1.29 GB. That is about 29 GB per hour at 720p30. It took 7 seconds on your laptop.

### What was chosen, and why

- **On Linux, EditKaro makes edit copies:** DNxHR SQ picture with PCM sound (16-bit, 48 kHz) in a
  .mov, at a constant frame rate. You chose DNxHR SQ on 2026-11-17 as "YouTube-grade": on Linux the
  final video is rendered from these copies, so their quality is the final quality.
- **Other formats stay available** (`--codec`): DNxHR LB/HQ and ProRes Proxy/LT/422.
  `export <project> --estimate` measures all six on your own footage.
- **On Windows and macOS no copies are made**, unless the recording has a variable frame rate.
  Resolve drifts out of sync on that, so it gets constant-frame-rate copies on every system.
- **Never AAC, H.264 or H.265 in the Linux hand-off.**

---

## 2. Installing Resolve on Fedora 43

### What was found

**davincibox** ([github.com/zelikos/davincibox](https://github.com/zelikos/davincibox)) puts
Resolve and the parts it needs in a container (a "box"). The box runs on top of Fedora without
changing Fedora itself.

- **It is maintained.** The latest release, v3.3.0 (14 May 2026), moved the box to Fedora 44 and
  changed how the NVIDIA card is passed in (`--device`, a method called CDI).
- Commits continue to 12 Sep 2026. Since 29 Aug 2026 it is also mirrored at
  [codeberg.org/zelikos/davincibox](https://codeberg.org/zelikos/davincibox) (issue #278); the
  GitHub copy stays.
- 53 issues were open on 2026-11-17.
- The author has no NVIDIA card, so NVIDIA support is tested by users.

**What it needs** (README and `setup.sh`, read 2026-11-17):

- podman, plus distrobox or toolbox. `setup.sh` prefers distrobox when both exist.
- `lshw`, which `setup.sh` uses to spot an NVIDIA card.
- Your user in the `render` and `video` groups.
- For NVIDIA, the NVIDIA Container Toolkit on Fedora itself. You may also need an SELinux setting,
  or Resolve says "Unsupported GPU processing mode".
- With an NVIDIA card, `setup.sh` runs
  `distrobox create -n davincibox --additional-flags "--device nvidia.com/gpu=all" -i ghcr.io/zelikos/davincibox:latest`.

**Supporting facts:**

- Fedora 43 ships distrobox 1.8.2.5
  ([packages.fedoraproject.org](https://packages.fedoraproject.org/pkgs/distrobox/distrobox/)).
  Issue #268 reports that a newer, rewritten distrobox "1.0.0" breaks `setup.sh`. Fedora's is the
  classic one.
- NVIDIA Container Toolkit is at version 1.20.1-1. Since 1.18, a service called
  `nvidia-cdi-refresh` describes the card to containers automatically, at install, after driver
  updates and after each restart. Sources:
  [install guide](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html),
  [CDI guide](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/cdi-support.html).
- The NVIDIA driver comes from RPM Fusion
  ([NVIDIA how-to, edited 14 Nov 2026](https://rpmfusion.org/Howto/NVIDIA);
  [Secure Boot how-to](https://rpmfusion.org/Howto/Secure%20Boot)).
- On Fedora 43, GNOME is Wayland-only, so Resolve runs through XWayland
  ([if-not-true-then-false](https://www.if-not-true-then-false.com/2015/fedora-nvidia-guide/7/)).

**Your laptop on 2026-11-17** (checked with read-only commands):

- NVIDIA RTX 3050 Laptop, 4 GB of video memory. Driver 580.178.04 from RPM Fusion, newer than the
  580.119.02 that Resolve 21 needs.
- Secure Boot is off.
- podman 5.8.9 and toolbox 0.3 are installed. distrobox, lshw and the NVIDIA Container Toolkit are
  not.
- The SELinux setting `container_use_devices` is off.
- 14 GB of memory. About 42–46 GB free on the home drive.

**Known davincibox problems** (open issues, 2026-11-17):

- #258 (Apr 2026): sound broke after a WirePlumber update on Fedora 43.
- #280 (Oct 2026): Fairlight records silence. The fix is `alsa-plugins-pulseaudio` inside the box.
- #154 (pinned): CUDA stops working after the box restarts.
- #239 (Jan 2026): black, invisible screen with NVIDIA driver 590.48 on an RTX 4070.
- #268: "unresolvable CDI devices". The fix is to regenerate the card description.
- #262: spotting the card with lshw is fragile. If `setup.sh` doesn't print "Nvidia GPU detected.",
  use the manual steps.

**Other routes, and why not:**

- **Installing Resolve straight onto Fedora 43** breaks in several known ways:
  - Resolve 20.2.2 crashed on Fedora's Python 3.14
    ([Fedora discussion, Oct 2025](https://discussion.fedoraproject.org/t/davinci-resolve-studio-20-no-start-on-fedora-linux-43/170919)).
  - The installer wrongly reports zlib missing
    ([Apr 2026](https://discussion.fedoraproject.org/t/problem-installing-davinci-resolve/186294)).
  - Resolve's own GLib files have to be moved aside after every update
    ([community guide for Resolve 21](https://techstoriesindia.com/davinci-resolve-21-ubuntu-25-10-install-fix-libpango-g-once-init-leave-pointer/)).
- **A Flatpak installer**, [night199uk/resolve-flatpak](https://github.com/night199uk/resolve-flatpak),
  is very active (commits on 13 Nov 2026). It downloads Resolve from Blackmagic on first run. Its
  NVIDIA behaviour was not checked. It is plan B.

### What was chosen, and why

- **davincibox with distrobox**, the RPM Fusion NVIDIA driver (already installed), and the NVIDIA
  Container Toolkit with CDI. It is the maintained route, and it doesn't fight Fedora's newer system
  parts.
- **You chose Resolve on 2026-11-17 knowing about the 32 GB minimum** (your laptop has 14 GB).
  Kdenlive is the named backup ([editors.md](editors.md)).
- **The install commands are in [resolve.md](resolve.md), in one block for you to run.** Claude never
  runs `sudo` for you.

---

## 3. Getting the timeline into Resolve: OTIO and FCP 7 XML

### What was found

**History.**
- Resolve 18.5 (Apr 2023) added OpenTimelineIO (OTIO) import and export
  ([readme](https://www.blackmagicdesign.com/us/support/content/readme/9576186159cb49dfa8543673859d312d)).
- Resolve 18.6.5 (Feb 2024) added clip markers and compound clips in OTIO, per the release notes
  copied on the [Blackmagic forum](https://forum.blackmagicdesign.com/viewtopic.php?p=1019172).
- No OTIO changes were found in the notes for 19, 20 or 21.x.
- Resolve 21 added FCPXML 12 import and export (21 readme above).

**The best hands-on test found** is a public test report on GitHub
([pull request, 8 Oct 2026](https://github.com/jelloshooter848/ReCut/pull/83)). It used Resolve
21.1.0 free on macOS. Its OTIO writer source was also read.

| Item | What happened when the OTIO file came into Resolve 21.1 |
|---|---|
| Markers on the timeline itself (the Stack) | Became markers on the timeline ruler, with name, length and colour (RED→Red, BLUE→Blue) |
| Marker note | Not read from OTIO's `comment`. Resolve keeps notes in `metadata["Resolve_OTIO"]["Note"]` |
| Tracks | Kept exactly (V1–V3, A1–A3) |
| Gaps | Black |
| Sound crossfade | Came through |
| Drop-frame 29.97 | Read as non-drop. Positions were right; only the time display was wrong |
| Media paths | Online. The paths were written as `file:///` URLs with special characters %-encoded. Spaces were not tested |
| The same test as FCPXML | Worse: doubled sound, and markers missing in the first run |
| The same test as EDL | Media offline, no markers |

**Marker colour names** ([OTIO wiki "Editorial File Format Notes", edited 23 Jun 2026](https://github.com/AcademySoftwareFoundation/OpenTimelineIO/wiki/Editorial-File-Format-Notes)):

- These carry over one-to-one: Blue, Cyan, Green, Yellow, Red, Pink, Purple.
- Lavender↔MAGENTA, Cocoa↔BLACK, Cream↔WHITE.
- Resolve-only colours (Fuchsia, Rose, Sky, Mint, Lemon, Sand) leave Resolve as GREEN.
- **ORANGE comes into Resolve as Green.**
- OTIO's colour names are PINK, RED, ORANGE, YELLOW, GREEN, CYAN, BLUE, PURPLE, MAGENTA, BLACK,
  WHITE (`marker.h` in OTIO 0.18.1).

**How to write a file's location (`target_url`) is not settled.**
- OTIO's own helper `url_utils.url_from_filepath()` (0.18.1) writes `file:///path` *without*
  %-encoding (source code read).
- The macOS test above used %-encoded `file:///` URLs, and the media came online.
- A reply in an Adobe forum claims there should be no `file://` at all
  ([thread](https://community.adobe.com/t5/premiere-pro-beta-discussions/now-in-beta-otio-import-and-export/m-p/14985932)).
- Kdenlive's examples use plain `C:/...` paths
  ([KDE discuss, May 2025](https://discuss.kde.org/t/cant-open-file-when-re-importing-otio-timeline/34746)).
- Nothing was found about Resolve on Linux with spaces or Hindi letters in the path.

**Other import facts:**

- **Relinking.** The import dialog's "Automatically import source clips into media pool" finds the
  media by its stored paths
  (an editing trainer's article, 5 Oct 2024).
  Offline clips can be fixed with Relink.
- **Several timelines in one file.** For FCP 7 XML with several sequences, Resolve asks you to pick
  **one** (Resolve 18.6 manual, seen as a search snippet). For OTIO, nothing was found.
- **FCP 7 XML markers.** No reliable source confirms that Resolve reads marker colours from FCP 7
  XML. One forum post (could not be opened, 403) says timeline markers from Premiere XML do come in.
- **Switched-off (disabled) clips.** Unconfirmed in both formats.
- **Scripting is no longer an option on the free version.** Since 21.1, outside scripting and the
  built-in AI server are Studio only; the free version keeps scripting from its own console only
  ([Digital Production, 8 Sep 2026](https://digitalproduction.com/2026/09/08/resolve-21-1-adds-mcp-and-finally-gets-presets/)).
  So a file is the right way to hand over a timeline.

**Kdenlive as a backup:**
- Latest is 26.08.3 (7 Nov 2026) ([linuxiac](https://linuxiac.com/?p=222640)).
- Its OTIO import and export was rewritten in 25.04.0 (28 Apr 2025). It imports and exports markers
  and guides, handles gaps and colour clips, and does not carry effects or transitions
  ([release notes](https://kdenlive.org/news/releases/25.04.0/)).
- [Bug 503692](https://bugs.kde.org/show_bug.cgi?id=503692) is still open (updated 29 Jul 2026).
  One report (23 Jun 2026) says a Resolve-made OTIO put clips only in Kdenlive's bin, not on the
  timeline.

**EditKaro's own check of the official FCP 7 XML writer** (otio-fcp-adapter 1.0.0, 2026-11-17).
Its output had:
- no marker colour or note;
- a `<pathurl>` that was not a file URL;
- an empty `<format>` (no picture size or sound format);
- a duplicated `<rate>`;
- picture and sound not linked together.

Reading its source agrees: it writes only `<name>`, `<in>` and `<out>` for a marker.

### What was chosen, and why

- **`resolve/timeline.otio` is the main way in.** It holds V1 (picture) and A1 (sound). The timeline
  starts at 00:00:00:00, so its times match `clean.mp4` and `review.md`.
- **Media paths are %-encoded `file:///` URLs.** That is the form a test showed coming online in
  Resolve 21.1. If Resolve shows clips offline, `EDITKARO_OTIO_PATHS=plain` writes plain paths
  instead.
- **Markers sit on the timeline itself (the Stack)**, so they land on the ruler. Each has a colour
  and its note twice: in `comment` and in `metadata["Resolve_OTIO"]["Note"]`. Colours used: red =
  removed, yellow = unsure, blue = GIF slot, purple = B-roll still needed. ORANGE is never used.
- **`resolve/timeline.xml` (FCP 7 XML) is the second way in.** EditKaro writes it itself; it does not
  use otio-fcp-adapter, which is therefore not a dependency. The file carries markers with a
  `<comment>` and a `<color>` element; whether Resolve reads that colour is unconfirmed.
- **`resolve/removed.otio`** is a second timeline with every removed piece in order, 1 s apart. Each
  piece has a red marker named "#N ...", so a piece can be copied back by hand.
- **Restoring a piece:** `python3 run.py keep <project> N` (or telling Claude "keep #N"), then cut,
  render and export again. In Resolve, removed.otio does the same by hand.

---

## 4. Python packages: versions and licences

### What was found

Checked on PyPI on 2026-11-17 (each package's JSON page, `https://pypi.org/pypi/<name>/json`).

| Package | Latest (date) | Licence | Ready-made packages ("wheels") |
|---|---|---|---|
| opentimelineio | 0.18.1 (2025-11-09) | Apache-2.0 | Python 3.9–3.13 only. **None for 3.14** |
| opentimelineio-plugins | 0.18.1 (2025-11-09) | Apache-2.0 | Pulls in otio-fcp-adapter and others |
| otio-fcp-adapter | 1.0.0 (2023-07-07) | Apache-2.0 | Pure Python |
| rapidfuzz | 3.14.6 (2026-08-30) | MIT | Python 3.11+, including 3.14 |
| faster-whisper | 1.2.1 (2025-10-31) | MIT | Pure Python. Its GitHub is active (commit 12 Nov 2026) |
| ctranslate2 (used by faster-whisper) | 4.9.0 (2026-11-10) | MIT | Python 3.9–3.15 |
| onnxruntime | 1.32.0 (2026-11-13) | MIT | Python 3.11–3.14 |
| av (PyAV) | 19.0.2 (2026-10-21) | BSD-3-Clause | Python 3.12+ |
| sherpa-onnx | 2.0.1 (2026-10-26) | Apache-2.0 | Python 3.7–3.15 |
| scenedetect | 0.7.3 (2026-11-08) | BSD-3-Clause | Pure Python; OpenCV is installed separately |
| rapidocr | 3.10.0 (2026-10-08) | Apache-2.0 | Pure Python. The older `rapidocr-onnxruntime` 1.4.4 stops below Python 3.13 |
| open-clip-torch | 4.2.2 (2026-11-10) | MIT (the code; model weights have their own licences) | Needs PyTorch |
| fastembed | 0.9.1 (2026-10-24) | Apache-2.0 | Image model CLIP ViT-B/32 (MIT) in ONNX; no SigLIP ([model list](https://qdrant.github.io/fastembed/examples/Supported_Models/)) |
| crisperwhisper | 2.1.0 (2026-11-10) | MIT code; the model weights are **non-commercial** | see topic 5 |

**OpenTimelineIO and Python 3.14:**
- Issue [#1968](https://github.com/AcademySoftwareFoundation/OpenTimelineIO/issues/1968) "Build wheels
  for python 3.14" is still open; the last request was 29 Oct 2026.
- Python 3.14 was added to OTIO's tests (#2032, closed 13 Sep 2026), and a macOS 3.14 crash was fixed
  (#2041). Neither has been released yet.
- Since 0.17, the core package only reads and writes OTIO's own formats. Other formats (FCP 7 XML and
  so on) are separate packages
  ([0.17.0 release notes](https://github.com/AcademySoftwareFoundation/OpenTimelineIO/releases)).

**otio-fcp-adapter** ([repo](https://github.com/OpenTimelineIO/otio-fcp-adapter), source read):
- Its format name is `fcp_xml`. It registers itself through `plugin_manifest.json` and the entry point
  group `opentimelineio.plugins`.
- It writes markers with name, in and out only. Colour or note go out only if you put them in
  `marker.metadata["fcp_xml"]`.
- It reads `<enabled>` but never writes it.
- Fixes from Oct 2025 and Apr 2026 sit on GitHub and are not on PyPI yet.

**A light image-matching model.**
[onnx-community/siglip2-base-patch16-224-ONNX](https://huggingface.co/onnx-community/siglip2-base-patch16-224-ONNX)
runs on onnxruntime without PyTorch. Its original weights, google/siglip2-base-patch16-224, are
Apache-2.0. With PyTorch, open_clip covers both SigLIP and CLIP.

**Found while building EditKaro (2026-11-17):**
- On your laptop, `pip` built opentimelineio 0.18.1 from source for Python 3.14.8 without trouble.
  It needs a C++ compiler.
- `install.py` now warns on Python 3.14 that this build will happen. If it fails, it suggests Python
  3.13.
- The installed versions are opentimelineio 0.18.1, rapidfuzz 3.14.6 and faster-whisper 1.2.1.

### What was chosen, and why

- **requirements.txt keeps the list short:** faster-whisper, soundfile, numpy, rapidfuzz,
  opentimelineio and yt-dlp. All are MIT, BSD, Apache-2.0 or Unlicense.
- **otio-fcp-adapter is not used** (topic 3).
- **Python 3.14 is allowed, with 3.13 as the fallback.**
- For later phases: scene detection (scenedetect), on-screen text (rapidocr) and image matching
  (ONNX SigLIP2) are the candidates. They are not installed yet.

---

## 5. Making the speech engine keep "umm", stutters and false starts

### What was found

**Priming with a prompt works a little, and can backfire.**

- OpenAI's guide lists "Preserving punctuation, capitalization, and filler words" as a use for a
  prompt. On whisper-1, prompts are limited to 224 tokens
  ([OpenAI docs](https://developers.openai.com/api/docs/guides/speech-to-text)).
- The example prompt "Umm, let me think like, hmm... Okay, here's what I'm, like, thinking." is quoted
  as OpenAI's own in [openai/whisper discussion #1174](https://github.com/openai/whisper/discussions/1174)
  (31 Mar 2023). The current OpenAI page no longer shows it.
- In the same discussion (Apr 2024), one user found long, filler-heavy prompts reliable **only on the
  tiny model**; bigger models kept fewer fillers. One stray space in the prompt shifted the times by
  about 15 s.
- A study on Whisper large-v3 ([arXiv 2503.06924](https://arxiv.org/html/2503.06924v2), Mar 2025):
  - Fillers caught rose from 0.025 to 0.408 with a prompt.
  - The prompts "um, uh" and "include filler words um uh" caused made-up text and loops.
  - The best prompt was "man woman suitcase city um uh".

**How faster-whisper 1.2.1 really uses a prompt** (from its
[source code](https://github.com/SYSTRAN/faster-whisper/blob/v1.2.1/faster_whisper/transcribe.py)):

- In the normal one-after-another mode with `condition_on_previous_text=False`, the prompt is dropped
  after the first window. So **`initial_prompt` only primes the first 30 seconds.**
- **`hotwords`** is placed in front of **every** window, as long as no `prefix` is set.
- The batched mode (`BatchedInferencePipeline`) sends `initial_prompt` with **every** chunk.
- `suppress_tokens` defaults to `[-1]`, which blocks a set of symbols. It does not block words such
  as "um". Setting it empty only lets symbols through.

**Models built for word-for-word ("verbatim") text.**
CrisperWhisper ([GitHub](https://github.com/nyrahealth/CrisperWhisper), updated 11 Nov 2026):
- It writes fillers, repeats, stutters and cut-off words, or a clean version, as you choose. Word
  times are accurate to about 30 ms on read speech.
- Version 2.0 claims "most Whisper languages". It was tested on 10, but only English and German had
  human-checked test sets, and the model page tags only English and German. **Hindi is unconfirmed.**
- **Its weights are for non-commercial research only.** The code is MIT, the paid "Pro" models are
  commercial only, and the older 1.0 weights are CC-BY-NC-4.0.

**Hindi and Hinglish.**
No model was found that writes Hindi or Hinglish word for word, fillers included. The nearest
resources are:
- a Hinglish model, [shunyalabs/zero-stt-hinglish](https://huggingface.co/shunyalabs/zero-stt-hinglish);
- a gated speech corpus with a Hindi word-for-word field,
  [Vaani-Atypical-Speech-Corpus](https://huggingface.co/datasets/ARTPARK-IISc/Vaani-Atypical-Speech-Corpus);
- the DISCO disfluency set (English and Hindi, EMNLP 2023).

### What was chosen, and why

- **EditKaro has a "verbatim" option. It is OFF by default.** When it is on:
  - the Hinglish path primes with `hotwords`, which reach every window;
  - the batched English path uses `initial_prompt`, which reaches every chunk.
- **It stays off until it is measured on your own footage.** EditKaro's rule is: no switch is turned
  on without a measured gain. The study above shows prompts can cause made-up text and loops.
- **Finding retakes does not depend on it.** Retakes are found by matching sentences by how they sound
  (topic 6). That works even when the speech engine tidies away a stutter.
- **CrisperWhisper is not used.** Its licence is non-commercial, and its Hindi support is unknown.

---

## 6. Matching repeated sentences

### What was found

Sources: rapidfuzz 3.14.6 [fuzz docs](https://rapidfuzz.github.io/RapidFuzz/Usage/fuzz.html),
[process docs](https://rapidfuzz.github.io/RapidFuzz/Usage/process.html), and its CHANGELOG.

- **`token_set_ratio`** gives 100 when one sentence's words are all inside the other's, "regardless of
  extra content". It is good for spotting a false start, but too easy to max out for short lines.
- **`partial_ratio`** finds the best place for the shorter text inside the longer one. That place is
  exact only for texts up to 64 characters. `partial_ratio_alignment` says where the match is.
- **Since version 3.0, nothing is cleaned by default (`processor=None`).** Pass
  `processor=utils.default_process` to lowercase and drop punctuation.
- **`process.cdist(...)`** scores every pair at once and returns a number table. `workers=-1` uses
  every core.
- Word-level comparison works too: scorers accept lists of words.
- A fix not yet released (#494) stops a score exactly equal to the cut-off being rejected by rounding.

### What was chosen, and why

**Honestly: EditKaro's retake finder does not use rapidfuzz in the end.**

- Each word is turned into a "sound key", a short code of how the word sounds. Then Python's own
  `difflib` (its matching blocks) lines up two sentences **in order**, much like finding the longest
  common run of words.
- Word order matters for a retake ("aaj main" then "aaj main yeh"), and this in-order match follows
  it.
- **rapidfuzz stays in requirements.txt** for later phases. It is installed, but Phase 1 doesn't use
  it.

**A catch found while building.** Sound keys collide on short words: "kaha" and "ka" both become
"k". So the checks on small words use a second key form that keeps the vowels.

---

## 7. GIF services

### What was found

- **Tenor's service for apps closed on 30 June 2026. This is confirmed.** New sign-ups stopped in
  January 2026. Tenor still works inside Google's own apps.
  Sources: [9to5Google, 30 Jun 2026](https://9to5google.com/2026/06/30/google-tenor-api-gif-updates/),
  [Shacknews](https://www.shacknews.com/article/149852/google-tenor-api-service-discontinued-twitter-discord-whatsapp-bluesky).
- **GIPHY: every key starts as a free "beta" key**, limited to 100 calls an hour and 50 results per
  search ([developers.giphy.com/docs/api](https://developers.giphy.com/docs/api), read 2026-11-17).
  - "Powered By GIPHY" must be shown.
  - A bigger "production" key needs an application, after which GIPHY contacts you about price.
  - No public price list exists.

### What was chosen, and why

- GIFs and memes are a Phase 3 feature, and optional.
- EditKaro will use a free GIPHY beta key (enough for one creator) or your own local folder of GIFs.
- Nothing will depend on Tenor.
- See [assets-and-copyright.md](assets-and-copyright.md) for the copyright side.

---

## 8. Sound-event class numbers (YAMNet)

EditKaro listens for coughs, claps, door knocks and similar sounds with a small sound-event model
(YAMNet). It refers to sounds by number. The numbers were checked against the official class list,
[yamnet_class_map.csv](https://github.com/tensorflow/models/blob/master/research/audioset/yamnet/yamnet_class_map.csv)
(521 classes), on 2026-11-17:

| Number | Sound |
|---|---|
| 13, 15, 16, 17, 18 | Laughter, Giggle, Snicker, Belly laugh, Chuckle |
| 42 / 43 / 44 | Cough / Throat clearing / Sneeze |
| 56 / 57 / 58 | Hands / Finger snapping / Clapping |
| 69 / 70 | Dog / Bark |
| 132 | Music |
| 302 | Vehicle horn |
| 348 / 349 | Door / Doorbell |
| 352 / 353 | Slam / Knock |
| 382 | Alarm |
| 383 / 384 / 385 | Telephone / Telephone bell ringing / Ringtone |
| 428 | Burst, pop |
| 460 / 461 / 462 | Bang / Slap, smack / Whack, thwack |

Number 14 is "Baby laughter". It is not in EditKaro's laughter list.

---

## 9. Open questions: to test by hand

These could not be confirmed from any source. They need a real try on your laptop or in Resolve.
Tick them off in this file as they are tested.

**Resolve on your laptop**
- [ ] Does Resolve 21.x (free, in davincibox) bring `timeline.otio` in with media online? Test with
      %-encoded `file:///` paths that have **spaces and Hindi letters** in them.
- [ ] Do marker colours and notes show on the ruler on Linux, as they did on macOS?
- [ ] Does the timeline really start at 00:00:00:00, so its times match clean.mp4?
- [ ] When `timeline.otio` comes into a new project, does Resolve ask about the frame rate? Does it
      pick it up by itself?
- [ ] Is a 29.97 fps recording shown with the right timecode (drop-frame was read as non-drop in the
      macOS test)?
- [ ] Does Resolve run steadily with 14 GB of memory on a 20–30 minute 1080p timeline?
- [ ] On the Deliver page of free Resolve on Linux, are H.264 and H.265 really missing? The codec
      list says "Studio and NVIDIA", which means both are needed.
- [ ] Does the "≥ 4K is Studio only" footnote block a UHD (3840×2160) render in the free version?
      Your 1080p work isn't affected.
- [ ] Which keys do Ripple Delete and Paste Insert use in Resolve 21 on Linux? Guides disagree.
- [ ] When `removed.otio` is imported next to `timeline.otio`, does Resolve add the media to the Media
      Pool a second time? It would be harmless, but untidy.

**The FCP 7 XML file**
- [ ] Does Resolve read the `<color>` of markers in `timeline.xml`? Does it read `<comment>`?
- [ ] Does a stereo recording on a single sound track in the XML come in as one stereo track, or as
      two mono ones?

**davincibox and the NVIDIA card**
- [ ] Is the SELinux setting `container_use_devices` needed on Fedora 43? distrobox already relaxes
      SELinux labels for its boxes.
- [ ] Does `lshw` spot the NVIDIA card without root, so `setup.sh` prints "Nvidia GPU detected."?
- [ ] Does CUDA keep working after a box restart (issue #154)?

**Speech and matching**
- [ ] Does the "verbatim" option catch more retakes or fillers on your own Hinglish footage, without
      made-up text? Measure before switching it on.
- [ ] Does CrisperWhisper 2.x handle Hindi? Not needed now; its licence rules it out anyway.

**Not needed now, noted for later**
- [ ] Can free Resolve on Linux read AV1 without Studio? Its writing needs an RTX 40-series or newer
      card; your RTX 3050 can't.
- [ ] YouTube accepts DNxHR and ProRes uploads
      ([YouTube help](https://support.google.com/youtube/troubleshooter/2888402)). Is a direct upload
      practical at about 62 GB per hour?

---

## 10. Looking at pictures (Phase 2, 24 November 2026)

### What was found
- **Image-text model.** SigLIP 2 base (google/siglip2-base-patch16-224, Apache-2.0) exists as ONNX files in
  [onnx-community/siglip2-base-patch16-224-ONNX](https://huggingface.co/onnx-community/siglip2-base-patch16-224-ONNX)
  (checked 24 Nov 2026, version `ba1f3b0`), so it runs on onnxruntime (already installed) without PyTorch. Sizes:
  picture half 372 MB (32-bit), 186 MB (16-bit) or **95 MB (8-bit)**; text half 1.13 GB / 565 MB / **283 MB**;
  the word list (`tokenizer.json`, 34 MB, Gemma's, pads to 64 and adds the end token itself; text is lowercased
  first, as its config says). Pictures: 224 x 224, scaled to -1..1 (mean 0.5, sd 0.5).
- **Tried on real frames** (a teacher at a board, three Animal trailer frames, two Taj Mahal photos): 8 pictures
  in 1.0 s on the processor, 8-bit halves. The board and the photos sorted right; a trailer frame of a person
  talking scored as "a person talking to the camera". So the host is found by face fingerprint first, and the
  image-text model only sorts the other shots.
- **Faces:** YuNet `face_detection_yunet_2023mar.onnx` (MIT, 0.2 MB) and SFace `face_recognition_sface_2021dec.onnx`
  (Apache-2.0, 39 MB) from the OpenCV model zoo (also on Hugging Face under `opencv/`), run by OpenCV itself.
  OpenCV's own SFace threshold for "the same person" is 0.363 (cosine).
- **Cuts:** PySceneDetect 0.7.3 (BSD-3) `AdaptiveDetector` (`open_video` moved: 0.7 uses `VideoStreamCv2`).
  On a drawn test video it found every cut within one frame; a meme flash of 0.3 s is kept (`min_scene_len`).
- **Text on screen:** RapidOCR 3.10.0 (Apache-2.0) with its small English models, never enlarging the picture
  (ClipKaro measured 6-40 ms a frame this way). It asks for `opencv-python-headless`, a second OpenCV that clashes
  with `opencv-python`, so `install.py` installs it without dependencies and `requirements.txt` lists its needs.
- **Sound effects:** YAMNet (already used) has classes for them: 453 Whoosh/swoosh/swish, 466 Whip, 454 Thump,
  460 Bang, 461 Slap, 462 Whack, 430 Boom, 420 Explosion, 477 Ding, 476 Ping, 475 Beep, 491 Zing, 200 Chime,
  498 "Sound effect"; 0 Speech, 132 Music ([class map](https://github.com/tensorflow/models/blob/master/research/audioset/yamnet/yamnet_class_map.csv)).
- **Slow zooms:** ORB points on the first and last frame of a shot and a similarity fit (OpenCV) measured a drawn
  3 %-a-second zoom as 3.0 %.

### What was chosen, and why
- SigLIP 2 base, 8-bit picture and text halves (about 410 MB in all, downloaded on first use into
  `~/.cache/editkaro/models`, pinned to one version): small enough for 14 GB, no PyTorch, and the same model serves
  Phase 3 ("Batman in the rain" against trailer frames). The descriptions' fingerprints are cached, so the 283 MB
  text half loads only for new descriptions.
- Faces by YuNet + SFace (the host = the face group seen in at least 3 of the video's 4 quarters with the most
  screen time); cuts by PySceneDetect's adaptive detector; text by RapidOCR (English models; Devanagari titles are
  not read yet); effects and music by YAMNet.
- TransNetV2 (soft cuts) was not added: the reference channels cut hard; to revisit if a channel uses many
  dissolves.

### Sound effects and music under a voice (measured 24 Nov 2026)
- **YAMNet can't hear effects under a voice.** Five real effects (two whooshes, a horror hit, a bell, a boing)
  mixed into a reference channel's voice, 3 dB under it: YAMNet's effect classes scored 0.01-0.03, the same as plain
  speech (99th percentile 0.024). A plain jump in high-pitched energy didn't separate them either (ordinary
  speech jumps as high: 90th percentile 21 dB, the effects 18-31 dB).
- **Splitting the voice off first works.** [demucs-onnx](https://pypi.org/project/demucs-onnx/) 0.3.4 (MIT; numpy
  + onnxruntime, no PyTorch) running the single-file `htdemucs` model (about 300 MB, downloaded once from
  StemSplitio on Hugging Face): in the non-voice part, the effects stood 30-40 dB above its quiet background
  (the slow "heavy" whoosh 10 dB), at their moments. Speed on this laptop: about 2 s of work per second of sound
  on the processor while other work ran; alone, 48 s per minute of sound (0.8x real time). **Memory:** the model's
  working memory peaks at 6.4 GB whatever the length (it works on 7.8 s pieces); switching off onnxruntime's
  memory pool didn't lower it. Whole files at once added the sound itself on top (9 minutes: about 11 GB in all), so
  EditKaro separates one minute at a time (crossfaded over 1 s) and only when 7.5 GB are free.
- **Chosen:** the voice is split off per reference video; an effect is a jump of 12 dB or more over the second
  before, loud enough to hear (-50 dBFS), that dies away again (film sound that keeps playing after a cut is not an
  effect); YAMNet on the non-voice part names its kind; music under the voice and its level (non-voice minus
  voice loudness while words are said) come from the same split. Without the splitter, effects are left
  unmeasured (never guessed).

---

## 11. Driving DaVinci Resolve from a script (for Phase 4, checked 24 Nov 2026)

From Resolve 21.2's own scripting notes (`Developer/Scripting/README.md` and `DaVinciResolveScript.pyi` inside the
installer, last updated 31 Aug 2026):
- **Free vs Studio:** scripts can run *inside* Resolve (Workspace > Console, Workspace > Scripts, render scripts) in
  every version; a program *outside* Resolve can connect ("external scripting", Preferences > System > General)
  only in **Studio**. So EditKaro (free Resolve) hands over a script that you start from Workspace > Scripts:
  one click builds the edit.
- **What a script can do** (Python 3.6+ or Lua): import media (`MediaPool.ImportMedia`); build a timeline and put
  any piece of a clip on any track at any frame (`MediaPool.AppendToTimeline` with `startFrame`, `endFrame`,
  `trackIndex`, `recordFrame`, `mediaType`; `CreateTimelineFromClips`; `ImportTimelineFromFile`); add tracks;
  markers with colour, note and **length** (`Timeline.AddMarker(frame, color, name, note, duration)`); per-clip
  transforms (`TimelineItem.SetProperties`: `ZoomX/ZoomY`, `Pan`, `Tilt`, `RotationAngle`, crops, `Composite`,
  `DynamicZoomEnabled` + `DynamicZoomEase` for a slow zoom on stills); titles and generators at the playhead
  (`InsertTitleIntoTimeline`, `InsertFusionTitleIntoTimeline`); Fusion compositions (`AddFusionComp`,
  `ImportFusionComp`); colour (`SetLUT(node, path)`, `SetCDL`, `ApplyGradeFromDRX`); renders (`AddRenderJob`).
- **Not in the API:** keyframed transforms (an animated zoom) are not set directly; a Fusion composition or a
  pre-rendered clip does that.
- To test on your laptop (the free version on Fedora): that a script placed in Resolve's Scripts folder shows up
  under Workspace > Scripts and builds a small timeline.

## 12. Phase 4: zooms into Resolve, the one-click script, voice cleanup (24 Nov 2026)

**Zooms in a timeline file.** Resolve reads Final Cut 7 XML "Basic Motion" (scale in percent, centre as an offset from
the frame's middle in shares of the frame) when **"Use Sizing Information"** is ticked on import; users report that
fixed sizes come through and animated (keyframed) moves don't reliably (Creative COW threads; the Resolve 9 manual).
Apple's retired FCP XML reference and an Apple developer-list reply: the centre is stored as a share of the canvas
from its middle (0.25 = a quarter of the width to the right). Whether Resolve 21 reads the *vertical* sign the same way
is to check on your laptop (test.md). So EditKaro's punch-ins are **fixed zooms cut in on a word**, written per piece.

**Keyframes from a script:** a Fusion composition on a clip could animate a zoom, but no working script for timeline
clips was found (an unanswered Blackmagic forum question); `TimelineItem.SetProperties` sets fixed values only.

**The one-click script** (Resolve 21.2's own `Developer/Scripting/README.md` and `DaVinciResolveScript.pyi`, read from
the installer): scripts started from Workspace > Scripts get `resolve`, `fusion` and `bmd` already defined; the
per-user Scripts folders are `~/.local/share/DaVinciResolve/Fusion/Scripts` (Linux),
`%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts` (Windows) and
`~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts` (macOS), with a subfolder per page
(`Edit`). Used: `MediaPool.ImportMedia`, `CreateEmptyTimeline(name, '00:00:00:00')`, `AppendToTimeline` with
`startFrame`, `endFrame`, `mediaType` (1 picture, 2 sound), `trackIndex`, `recordFrame`; `Timeline.AddTrack`,
`SetTrackName`, `AddMarker(frame, colour, name, note, duration)`; `TimelineItem.SetProperties({'ZoomX', 'ZoomY', 'Pan',
'Tilt'})` (Zoom 1.0 = 100 %, Pan / Tilt in pixels, -4 to 4 times the frame). Whether `endFrame` counts its own frame
isn't written down, so the script measures it on the first clip and corrects the rest.

**Voice cleanup (optional; not built yet).** A 2026 CPU benchmark (824 speech clips): DeepFilterNet3 PESQ 3.05,
RNNoise 0.2 2.46, ffmpeg `arnndn` 2.15, ffmpeg `afftdn` 2.09, untouched 1.97. DeepFilterNet3 without PyTorch:
`deepfilternet-slim` 0.1.0 (PyPI, MIT, July 2026, 13 MB wheels for Windows, macOS and Linux, any Python from 3.10)
bundles upstream DeepFilterNet's C library (`df_create`, `df_get_frame_length`, `df_process_frame`, `df_set_atten_lim`,
`df_free`) and the DFN3 ONNX model, with no Python wrapper (ctypes needed); `deepfilternet-rs` stops at Python 3.12.
Decision: wait for your first recording; with a clip-on microphone it may not be needed. If it is: DeepFilterNet3 with
listen-first samples (light / strong), the native library checked first.

## 13. Phase 5: the review studio's server (24 Nov 2026)

Starlette 1.10.0 (24 Oct 2026, BSD-3-Clause, Python 3.11+; anything from 0.49.1 has the CVE-2025-62727 fix for Range
headers, and `FileResponse` answers Range requests since 0.39.0), uvicorn 0.54.0 (25 Sep 2026, BSD-3-Clause), httpx
0.28.1 for the tests: the same versions PostKaro runs. The page plays a small copy of the preview: H.264 MP4 where the
browser says it can (`canPlayType`), else VP9 WebM (Fedora's Firefox may not play H.264 files without extra
codecs: the spec's caution, not checked here; asking the browser covers both cases).

## 14. Voice cleanup, chosen by ear (25 Nov 2026)

**The need:** the owner's first own video: a review filmed right outside a cinema, the voice only 5-6 dB above the
crowd (the phone's automatic level made everything loud, -8 LUFS, peaks clipped); his review at home: 35 dB.

**What was looked at** (a research pass on 2025-2026 local models): no local model with one microphone removes people
talking right next to you completely; ordinary cleaners keep any clear voice. Out: Resemble Enhance (English only, its
issues report changed words), Sidon and other generative cleaners (they rebuild the voice and can invent sounds: risky
for Hindi), Meta's denoiser (non-commercial licence), RNNoise / ffmpeg arnndn (weak on voices), GTCRN and SepFormer (16
kHz), music separators (every human voice counts as "vocals"), lip-guided target-speaker models (3-4 GB with PyTorch,
16 kHz: kept for later). In: DeepFilterNet3 (36 MB program, MIT/Apache), DPDFNet-8 48 kHz (Ceva, Dec 2025, Apache-2.0,
15 MB ONNX), MossFormer2_SE_48K (Alibaba ClearerVoice, Apache-2.0, 229 MB ONNX).

**The test** (the theatre recording; clipped peaks repaired, level -6 dB first; times for 2:29 of sound on the laptop's
processor): DeepFilterNet3 19 s, background -16 dB; DPDFNet-8 64 s, background -31 dB; MossFormer2 29 s (+14 s
loading), background -29 dB. All three kept the voice (-1 to -2 dB) and the question asked from behind the camera (-2
to -3 dB). A blind listening test (three letters, the same loudness): the owner found all three acceptable and liked
**B, DPDFNet-8**, best.

**Built (0.10.0):** `editkaro/voice.py` runs Ceva's ONNX model with onnxruntime and numpy (Ceva's own package needs
librosa only for its STFT; the same steps in numpy match its output to 77 dB below the signal), on recordings measured
as noisy (voice less than 15 dB above the background), the cleaned voice set back to its own loudness.

## 15. The one-click script in the owner's Resolve (26 Nov 2026)

**Setup:** Fedora 43, DaVinci Resolve 21.2 (free), installed in `/opt/resolve`; it ships its own Python 3.14.4
(`/opt/resolve/bin/ResolvePython`) and LuaJIT 2.1 (`/opt/resolve/libs/Fusion/fuscript`). Resolve's README
(`/opt/resolve/Developer/Scripting/README.md`): scripts are found when Resolve starts, in `Fusion/Scripts/<folder>`
of the per-user folder (Linux `~/.local/share/DaVinciResolve`, Windows `%APPDATA%\Blackmagic Design\DaVinci
Resolve\Support`, Mac `~/Library/Application Support/Blackmagic Design/DaVinci Resolve`); `Utility` is listed on
every page, `Edit` / `Color` / `Deliver` only on that page, `Comp` / `Tool` on the Fusion page.

**What happened, in order:**
1. `EditKaro.py` in `Scripts/Edit`, the owner on the Cut page: Workspace > Scripts > Edit > "No Scripts".
2. On the Edit page: still "No Scripts". The file was ASCII, parsed with Resolve's own Python, the path map in
   `Fusion/Profiles/Default/Fusion.prefs` was the default (`Scripts:` = `UserPaths:Scripts`), Fusion's script settings
   default (`PythonVersion = 3`), and `ResolveDebug.txt` said nothing.
3. Test scripts in `Utility` (a one-line Lua, a one-line Python, a copy of EditKaro.py), Resolve restarted: **only the
   Lua test was listed.** This Resolve lists no Python scripts. Why is not known (not a missing Python: it ships one).
4. `EditKaro.lua` (the same steps in Lua) in `Utility`: listed; clicked, nothing. `ResolveDebug.txt`:
   `EditKaro.lua:22: attempt to index global 'io' (a nil value)`: **menu scripts get no `io` library** (in `fuscript`
   outside Resolve, `io`, `os`, `dofile`, `loadstring` and `bmd.readfile` / `bmd.writefile` all exist; inside, not).
5. Reading the plan and writing the log with `bmd.readfile` / `bmd.writefile`: no error, no log file, no timeline: the
   script could read no file this way either (`bmd` missing, or its file functions blocked; the Console line that
   would say which wasn't captured).
6. **The plan written inside the installed script** (`local EMBEDDED_PLAN = {...}`, by every `export`): it worked; the
   timeline was built (11 text, 30 on V2 with the 6 purple cards, 32 voice clips, the sound effect, the markers).

**Kept:** the script is Lua, in `Utility`, the plan inside it (a file is still tried second, for a Resolve that allows
it); its first Console line names what it can see (`resolve`, `Resolve`, `fusion`, `app`, `bmd`, `io`); `resolve` is
found as the global, then `Resolve()`, then `fusion:GetResolve()` / `app:GetResolve()`, then `bmd.scriptapp`. The test
runs the script in Resolve's own LuaJIT (`fuscript -l lua`) with a stand-in Resolve and with `io`, `dofile` and `bmd`
taken away (`rawset(_G, ...)`: fuscript keeps each chunk's globals apart, so the stand-in goes into `_G` itself). The
Python script (`resolve_build.py`) stays, for running from a terminal with Resolve Studio.

**Not known yet:** whether Windows and Mac Resolve list Python scripts (both ship their own Python); whether `bmd`
file functions work there; Hindi letters in a media path through Lua's `ImportMedia` on Windows. The Lua script with
the plan inside covers all of these.

## 16. Resolve first: saving, the Deliver page, starting Resolve (26 Nov 2026)

**The owner's rule:** an edit is checked, finished and exported in Resolve; EditKaro saves a video only when asked.

- **The free Resolve on Linux makes no H.264 / H.265 / AAC** (Blackmagic's codec list: H.264/H.265 encoding on Linux
  needs Studio and an NVIDIA card; Linux users and wikis say the same). The owner's Quick Export offered only
  "ProRes 422 HQ" with Linear PCM sound. ProRes 422 HQ at 3840x2160 60 fps is about 1.4 Gbit/s (Apple's white paper:
  707 Mbit/s at 29.97): about 50 GB for his 4:44 edit, with 17 GiB free. So the button picks the format by free space:
  ProRes 422 LT (1.32 bits per pixel per frame), DNxHR SQ (2.33), DNxHR LB (0.74, measured on his edit copies), ProRes
  Proxy (0.58); the MP4 for upload is made afterwards with ffmpeg (0.12.0).
- **What a script inside Resolve can do** (the README and `DaVinciResolveScript.pyi` that ship with 21.2, in
  `/opt/resolve/Developer/Scripting/`): `ProjectManager.CreateProject(name)` (None when the name exists),
  `LoadProject(name)`, `SaveProject()`; `Timeline.DuplicateTimeline(name)`; `Project.GetRenderFormats()` (format ->
  file extension), `GetRenderCodecs(extension)` (description -> codec name), `SetCurrentRenderFormatAndCodec(extension,
  codec name)`, `SetRenderSettings({SelectAllFrames, TargetDir, CustomName, ...})` (the README's own example sets
  `TargetDir` the same way); `MediaPoolItem.GetClipProperty('File Path')`. The free and Studio versions share these
  ("a common superset"); a Studio-only call returns False. Codec names differ between systems, so the button matches
  letters and digits only ("Apple ProRes 422 LT" -> `appleprores422lt` contains `prores422lt`).
- **No way to open a project or run a script when Resolve starts** from outside: no command-line switch is documented
  (`-nogui` is for Studio's scripting), and scripting from outside Resolve is Studio-only. So `resolve` starts Resolve
  and the owner clicks the button once. On Linux it starts Resolve through the desktop launcher
  (`gtk-launch com.blackmagicdesign.resolve`), which on the owner's laptop carries NVIDIA's PRIME switch
  (`__NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia`).
- **Render scripts:** the Deliver page can run a script at the end of a render job (README: "Render Scripts"), which
  could tell EditKaro an export is done; but the owner's Resolve lets scripts write no file (section 15), so EditKaro
  looks for the finished file instead (0.12.0).

## 17. Posting a long video (26 Nov 2026)

- **Instagram** (Meta's IG User Media reference): Reels only, 3 s to 15 min, at most 300 MB, MOV or MP4; 9:16
  recommended (a horizontal video shows with empty space). So the long video doesn't go there; a vertical teaser does
  (the owner's choice), made by ClipKaro.
- **Facebook Page**: Reels are 3-90 s (PostKaro's Reels path). A long video goes to `/{page-id}/videos` with
  `upload_phase` start / transfer / finish (the Page videos reference; on graph-video.facebook.com); scheduled as
  `published=false` with `scheduled_publish_time` (the Page posts docs: 10 minutes to 30 days ahead; PostKaro keeps
  its 29-day limit). Facebook's help: videos up to 240 minutes and 10 GB.
- **YouTube**: over 15 minutes needs a verified (phone) account (YouTube Help 71673; the owner's is). Chapters (YouTube
  Help 9884579): the first timestamp 0:00, at least 3 in ascending order, each at least 10 s.
- **The link before the video is public**: PostKaro uploads a YouTube post at once as private with `publishAt`, so its
  id (and `https://youtu.be/<id>`) is known long before the time; the teaser waits for that and goes out 15 minutes
  after the video's time.


## 18. The background behind you blurred (1.1.5, 12 Dec 2026)

The owner's seventh look: the room behind him pulls the eye away from his face; blur it, but never his edges. Looked up
the current options for cutting a person out of a video, offline, on this laptop (RTX 3050 with 4 GB, 12 threads):

- **Robust Video Matting** (2021; GPL-3.0; ONNX files of 15 MB and 107 MB): made for a person in front of a camera; it
  remembers the frames before, so the outline doesn't flicker; runs on the processor or the graphics card; its own
  advice: look at 256-512 pixels (a quarter of 1080p).
- **MatAnyone 2** (CVPR 2026): very good on hair, but for non-commercial use only (S-Lab licence), it needs a first
  outline drawn by hand or by another model, and at 4K it needs more graphics memory than a 4 GB card has.
- **µMatting** (CVPR 2026, made for 4K): new research code; no licence, speed or memory figures found.
- **NVIDIA's background blur** (what OBS uses: the Maxine video effects): C and C++ only, no Python; using it from a
  script means building a program with Visual Studio. Not worth it when the models above run here.
- Pictures-only cut-out models (one picture at a time) flicker on video.

**Tested on his own recording** (the cut line drawn on the picture; four settings, then nine moments): the small model
at 720p cut his ear and took the dark things behind his hair for hair; the big model (ResNet-50) at 1080p, looking at
480 x 270, followed his hair and ears and left the dark things out; looking closer (0.4) took the backpack beside him
for part of him. Chosen: **the big model, 1080p, 0.25**, about 0.25 s a frame on the processor. The graphics card
would be several times faster: through Windows' own DirectML (`onnxruntime-directml`, 25 MB, a separate package) or
NVIDIA's CUDA (`onnxruntime-gpu` and NVIDIA's libraries, about 1 GB). The owner chose the graphics card. **DirectML**,
because it is 25 MB instead of about 1 GB, works with any make of card (his laptop's RTX 3050 here), and needs no
NVIDIA libraries beside the ones EditKaro already finds for the transcription. Its newest version, 1.24.4 (PyPI, 12 Dec
2026; Microsoft keeps DirectML going but puts new work into Windows ML), is a separate package that replaces
onnxruntime when both are installed, so it goes into its own folder (`~/.cache/editkaro/ort-directml`) that only
the blur puts first on its import path: the sound and picture models keep the venv's onnxruntime 1.32. Measured on
his recording: the model 0.063 s a look instead of 0.249, the outline the same to 4 decimals. The model was then no
longer the slow part (the outline 0.059 s a frame, the blur 0.026, the packing 0.010, all on the processor), so those
run three frames at once beside it: 0.104 s a frame in all (0.135 with one at a time; five at once no faster), the
copy the same to the bit. DirectML's own requirements: memory patterns off, operators one after another.

**On by default when the room isn't plain (1.2.0, the owner's rule; since EK-022 only after his yes, see "The blur only after a yes" at the end).** How to tell a plain wall from a busy room
without a new model: the share of the room (everything but him, his outline from the same model, grown a little) that
is edges, found the classic way (Canny, on the picture at half size and smoothed as the plate is, so phone grain and
soft shadows give none). Tried three edge settings on made-up rooms and his own: at 40/120 a plain wall with heavy
grain and a door frame give 0 %, one poster and a dark cabinet 0.45 %, a shelf of books besides 0.73 %, his room 4.0-4.1
% at four moments (steady); lower settings start to count a door frame. His words are "not purely plain", so a room
counts as busy from 0.3 %: one poster already blurs it. Measured at 8 moments (the median): a few seconds.

**What the model still got wrong, and the fix:** a gold ornament touching his neck was taken for him in about a third
of the frames (it would flicker). His camera doesn't move, so the empty wall is learned from 40 moments of the
recording where he moved aside ("the plate", the classic difference key); within 31 pixels of his outline, whatever
matches that wall is cut away. Deeper inside him nothing is ever cut. A first plate trusted only the plain wall (59 %
of the picture): the phone's stabiliser moves the picture a pixel or two and its exposure drifts, so every detailed
spot looked unsteady. Compared at half size and smoothed, each moment's brightness evened out first, and by the middle
value instead of the average, it trusts 76 % (all of the room except where he always is). The ornament itself was
still untrusted: he stands in front of it most of the time (seen in 1-3 of 40 moments) and its sequins sparkle. With
120 moments (4 minutes, once per recording, kept in `blur/`), a spot seen only 3-5 times trusted when those moments
agree closely (he never matches himself that well while moving; a fixed ornament does), and each spot's own sparkle
widening its match, the plate covers 80 % and the ornament is gone in 16 of 16 checked moments, his neck and shirt
untouched. (A first try marked the never-seen spots as wall and blurred his shoulder: caught on the same check.)

**The rest:** the outline pushed out a little (an unsure edge counts as him), grown 2 pixels and softened 1.5, so his
edges are never in the blur; the wall blurred with his colours kept out of it (no red glow around his shirt); a
stretch with no one in front of the camera (a laptop shot: the model finds the faces on its screen) stays as it is;
the model looks at every other frame (the frames between get the outline of both sides): about 0.21 s a frame on
the processor (80 minutes for the 6 minutes of 4K 60 fps doom-team uses), 0.104 s with the graphics card (40). The phone's frames come a little unevenly (up to 0.15 s off their number in a 10-minute file),
so the copy is laid out by time, as the edit copies are: the picture stays with the voice.

## 19. The B-roll researcher: fan edits, GIFs, quality, looking harder (1.2.0, 12 Dec 2026)

The owner, after his first full edit: "the first option is YouTube official source or fan made edits or anything. Then
GIF is an easy way out"; and "do not select a low-quality clip just because its content is relevant"; and the Thor
moment he knew was in the Doomsday trailer, that the search said wasn't there until every shot was looked at.

**The ladder** (`broll.search_item`): his links and official videos first, as before; when nothing clear was found
(no shot stands out), fan edits and scene packs of the character or actor (`subject.who`, two searches of two videos
each; other creators' reviews and reactions are still left out by their titles; settings `broll_fan_material: false`
skips this step); then GIFs; then pictures; then a purple card. Each step runs only when the one before found nothing
clear, so a video with official clips costs no extra searches.

**GIFs: GIPHY.** Looked up the current options (12 Dec 2026):
- **Tenor's API** (Google): switched off on 30 June 2026. Gone.
- **GIPHY's API**: a free key in a minute (developers.giphy.com), 100 searches an hour (more than any one video
  needs), every GIF also as an MP4, a rating filter, and each GIF's uploader with a "verified" mark: a studio's own
  account (Marvel Entertainment) counts as official through the same list of official channels as YouTube. Chosen.
- **KLIPY** (a newer free API): its free plan puts ads among the results and its terms for use in videos were unclear.
  Not used.

A GIF lasts 2-5 s; EditKaro keeps its MP4 looped to at least 12 s (`library/giphy/<id>.mp4`), so it can cover a whole
explanation. GIFs are mostly 270-480 pixels high: soft full screen in a 4K video. The judge sees the height and prefers
a sharp clip; a GIF is for when no clip has the moment.

**Quality, measured** (`editkaro/quality.py`, once per source on its 360p search copy, a second or two):
- *Height:* the best picture the source has, from YouTube's own list of formats (one look, kept in the library).
- *Sharp or soft:* how much fine detail each frame keeps against itself at half size. A plain sharpness number was
  tried first and failed: dark trailers scored low whatever their real sharpness. Measured this way on the library's
  real sources, sharp ones gave 0.19-0.30; the same sources blown up from half size or less gave under 0.16. Soft
  means under 0.16.
- *A watermark:* edges that stay in one place in a corner (in 70 % of 16 frames spread over the video) while the
  picture changes, after cutting away black bars. A made-up logo inside the picture was found at 0.6-2.3 % of its
  corner; the real trailers and fan edits in the library showed none. A source whose middle stands still too (an
  interview's room) is not judged.
A soft, marked or low (under 720p) source counts half a step less sure than a clean one, so between two right shots
the clean one comes first; a clearly found match keeps its place.

**Looking harder (the Thor lesson).** The matching compares each shot of a trailer with words ("a blond hero with an
axe in lightning"); in a fast trailer full of lightning, the right shot can rank below others. When an exact scene is
not found clearly, the judge now also gets one sheet with every shot of its best official video (or the owner's own
link), in order, each frame labelled with its seconds (up to 5.5 minutes: 80 frames a sheet, long shots every 3 s). On
his Doomsday trailer the sheet shows Thor's charge and Doom stopping it at 93.6-99.3 s, the moment that earlier took a
web search and two hand-made sheets. `broll --look P14` makes the sheet for any item without a new search (when the
creator says "it's in that trailer"); for a scene in no video yet, the broll skill searches the web for which official
video holds it, adds that link to the item, and searches it again: its whole-video sheet follows by itself.

## 20. The editor that understands, phase 1: the reader and the plan (1.3.0, 13 Dec 2026)

The owner's plan (`docs/plans/editor-that-understands.md`, approved 13 Dec 2026: "go with (b), build phase 1").
Online research for the whole plan (video models, Gemini's prices and limits, small local vision models, hand
gestures, speech emotion for Hindi) is in that plan's sources; this phase installs nothing.

**How Claude sees the owner.** The options were picture sheets read by Claude (what EditKaro and ClipKaro already do),
Gemini watching the video, or a small vision model on the laptop. His own recordings stay on his computer (his
decision), and the small models caption a picture but don't judge an edit, so Claude reads sheets. The change is
**what** the sheets show: `look` takes a picture every 10 s and skips talking heads ("its words are enough"); the
reader takes **one picture per line, at the line's loudest word** (stress and expression tend to come together; a
long line one more every 5 s, a laugh its own, the clock every 20 s only where no line is), **cropped to his face and
hands** (YuNet's face box: from 0.6 face heights above it to about 4.2 below, in a 4:5 portrait, so a heart made with
the hands at the chest is in the picture). Measured on doom-team: `look`'s full frames (30 a sheet) show his face
about 50 pixels high, the reader's crops about 95 (21 a sheet, about 1,550 tokens a sheet, as ClipKaro's). doom-team:
80 pictures, 4 sheets, 40 s.

**The marks code measures** (ClipKaro's lesson: the critic and the reader judge better with facts next to the words):
laughter from YAMNet (sounds.json), a pause the viewer hears, words a second against the video's median, "looks away"
or "no face" from the line's picture (the face check's yaw rule). **Loudness is relative**: a clip-on mic and a phone
kept doom-team's lines within about ±2 dB of each other, so the planned "+4 dB louder" never fired; a line is marked
louder when it is among the loudest tenth of the video against the lines within 60 s, and at least 1.5 dB over them.
On doom-team that marks the Wanda part (1:00-1:28), where he gets excited. No model for Hindi sarcasm or tone of
voice exists (searched for the plan), so tone comes from words, face, laugh and loudness together, and "unsure" when
they disagree.

**The plan before the edit** replaces the directions-and-openings question with one message. Its check refuses
editor's words ("density", "narrative", "coverage" ...: the owner is a creator) and more than two extra questions;
its opening is checked as the storyboard checks one; the yes is kept with its fingerprint, so a plan changed after
his yes doesn't count until he says yes again.

**Funny moments, parody and lists** (playbook rules 29-35, `docs/knowledge/cutting.md` section M): one research round
over 22 sources (a comedy TV editor in the editors' guild magazine; editing, sound and creator-tool blogs). Where they
disagreed with EditKaro: a sound on a joke. EditKaro (0.6.0) put a sound's loudest point just before its word, so a
slow sound started early and could give the joke away; the sources say the sound comes as the joke lands or just
after. **ClipKaro had already solved it** (its 2.7: a mood sound starts at most 0.1 s before its moment; the owner:
"Clipkaro already doing that perfectly"), so EditKaro takes ClipKaro's timing (`sound_onset`), whooshes still peak
into their word, and the playbook anchors a joke's sound on the word after the punchline.

## 21. The editor that understands, phase 2: the critic before you (1.4.0, 13 Dec 2026)

The owner's plan (`docs/plans/editor-that-understands.md`, deliverable 8; his go: "yes, commit it and start phase
2"). Nothing new is installed: it reuses the storyboard's stills, YuNet and ClipKaro's blind-critic method.

**What the critic looks at.** A saved video would cost a render, and Gemini may not see his own recordings (his
decision), so the critic reads **pictures drawn like the storyboard's** (his frame with the zoom, the clip full screen
or in its box, the text, the effects, the blur) at every change, near the end of every clip over 3 s (end cards and
logos sit at a clip's edges), at least every 5 s, and as a strip of 6 pictures over 2 s where something moves. Under
each picture: the words said within 1.5 s, so a mood or a wrong name can be judged against the words. doom-team (5:27):
about 140 pictures, 9 sheets, about 3 minutes.

**Blind, as ClipKaro's critic.** ClipKaro's lesson: an AI judge shown the planner's reasons or scores agrees with
them. The critic sees what is on screen as facts (the clip's source title and channel from the asset library, its
layout and length, the text, the zoom, the sound) and the plan the owner approved, never the planner's "what" or the
judges' "why". ClipKaro runs 3 critics and keeps what 2 agree on; EditKaro runs one, and a second fresh one only on
the serious problems that nothing else backs (cheaper: about 30 pictures instead of 140).

**The kind decides how bad, not the critic.** The fixed list (deliverable 8: must / should / could) is in the code;
the critic names the kind. Taste ("could") is never fixed by itself, as the plan's risk note asked ("too many small
complaints").

**Facts code measures.** Your face each minute and runs of clips (as `broll --place` counts them), a joke line under
a full-screen clip and a described scene with too little picture (the reader's marks), the same source stretch twice
(the asset and its offset), a film's title without its clip, text or a small picture over the face (YuNet on the
frame under it), text at the frame's edge, purple cards. **Black or empty** is measured on the clip's own frames, not
the drawn picture (a pop-up over a black clip would hide it): the first rule (average under 14 of 255 and flat)
called doom-team's Vader duel black: a dark scene with only a red lightsaber, whose brightest spots reach 50-64 of 255;
a real black frame stays under 24. So: black when even the brightest 0.1 % (softened) is under 24, empty when the
brightest and darkest spots are within 10. A ring photo over the face is skipped when the ring is a wall of photos
(meant to cover him, 1.1.3).

## 22. The editor that understands, phase 3: the researcher (1.5.0, 13 Dec 2026)

The owner's plan (`docs/plans/editor-that-understands.md`, deliverables 3, 4 and 7; his go: "yes, commit it and start
phase 3"). Nothing is installed: Gemini is reached with plain web calls.

**Gemini, read on its own docs (13 Dec 2026).** Google's docs now lead with the **Interactions API** (`POST
v1beta/interactions`; "now Generally Available and the recommended interface for all new projects"); the older
`generateContent` call is "legacy" but "remains fully supported". A YouTube video goes in as `{"type": "video",
"uri": "https://www.youtube.com/watch?v=..."}`: "in preview and ... available at no charge", public videos only, at most
8 hours of YouTube a day on the free tier, up to 10 videos a request on Gemini 2.5 and later. A JSON answer is asked
with `"response_format": {"type": "text", "mime_type": "application/json", "schema": {...}}`. The docs store each
request by default (1 day on the free tier, 55 days paid); `"store": false` turns that off, and EditKaro always sends
it. Other internet clips go through the Files API (a resumable upload; the docs give 2 GB a file on the free tier), and
EditKaro deletes the file right after its answer. Video is sampled at 1 picture a second, and the docs warn the model
"may miss details in videos with rapid motion or quick scene changes": so Gemini's times are moved to the nearest shot
cut (within 1 s) and the judges still confirm every stretch on its frames before it is used.
- **Plain web calls, not Google's package:** four calls (ask, upload, look, delete) in about 200 lines; one less thing
  to install, update and break on Windows. If the new call shape is refused (a 400 or 404), EditKaro asks once more
  the older way (`generateContent` with `file_data`).
- **The model: `gemini-4-hydrogen`** (settings `"gemini_model"`): the one the video docs use, free on the free tier,
  $1.50 per million input tokens paid; the same price as Gemini 3.8 Flash from 1 January 2027. A 3-minute video is
  roughly 18,000 tokens at the low setting: under 3 cents paid, nothing on the free tier.
- **Privacy:** on the free tier "content used to improve our products" (the pricing page): only public internet
  footage is ever sent. `gemini.allowed()` refuses anything not fetched from YouTube, X or a web link into the asset
  library, whatever asks.
- **No key yet, or "no Gemini":** the judges write the map while they look through the source whole (the 1.2.0
  whole-video sheet, now for every pool source up to 10 minutes): one pass of Claude's eyes gives both the picks and
  the map, so the map costs only its writing.

**One researcher per few subjects.** The plan said one per subject; three subjects a helper keep the same thinking
(each subject its own block) and read the instructions once instead of three times (doom-team has about a dozen
subjects: 4 helpers instead of 12). Subjects are grouped by the actor (a character and the actor herself share one pool:
a fan edit of the actor serves both), else the character, else the film.

**The researcher uses Claude Code's own web search** (WebSearch, WebFetch on the helper): nothing to set up, and it
finds fan edits, scene uploads, GIF pages and X posts the plain YouTube title search misses. Google's search API takes
no new users and ends on 1 January 2027; X has no free search (about $0.005 a post returned): so X posts come only
from links the web search finds or the owner gives.

**How much it fetches.** At most 6 new sources for a subject that needs variety, 3 for exact scenes, 2 for a brief
introduction; past that, a link is fetched only for a place that has no source yet (the smoke test: a researcher
tied 7 of its 8 links to places); sources mapped for an earlier video join for free. The researcher may give 8 links
and 4 YouTube searches a subject, and is told to stop early.

**GIPHY links** (a GIF's page, giphy.com/gifs/<name>-<id>) are fetched by their id from GIPHY's usual file address
(no key needed for a link; the key is for searching).

**Gemini tried for real (13 Dec 2026, the owner's free keys).** Five keys from his other accounts, used from the last
(his order), and the next when one's free limit is used up: a daily limit rests the key until Google's new free day
(midnight in California), a per-minute one about a minute, a refused key a day; each key has its own 8 free hours of
YouTube. Two sources of the small test copy, by their YouTube link:
- a 288 s upload titled as the official Wanda-Thanos clip: 106 stretches in 123 s. It showed the video is mostly other
  footage (Clint, Black Panther, a Tony Stark montage), found the exact moment the plan asked for ("Wanda levitates
  Thanos in red magic and begins ripping his armor apart", 92.9-97.6 s), and marked the title card and the end screen;
- a 157 s Dark Phoenix scene: 42 stretches in 58 s; at the three moments the Claude judge had picked from it, Gemini's
  map says the same (the Phoenix over the Earth, Jean's close-up with glowing cracks twice), and it called Vuk "a
  blonde woman" instead of naming her from a face. The first try of this one got no answer in 5 minutes (Google's
  side): the wait is now 10 minutes, and a source Gemini can't map still goes to the judges.
- So a map costs no Claude usage and about 1-2 minutes; up to 3 are asked at once (`research.GEMINI_AT_ONCE`).

**Google busy, the second model (the focused test, 13 Dec 2026).** In the afternoon gemini-4-hydrogen answered "503:
currently experiencing high demand" for 12 of 31 maps in one spike, and still after waits of 20 s, 1 and 2 minutes.
Busy is about Google, not the key: changing keys doesn't help, waiting sometimes does. The second model,
`gemini-3.8-flash` (in the same key's list; free on the owner's keys, half hydrogen's paid price), answered the same
question about the same video correctly in 18 s against hydrogen's 50 s; it is asked once the waits run out
(settings `"gemini_model_busy"`), and the map says which model made it.

**The focused test's lessons for the pool (13 Dec 2026).** Library sources were ranked by how often their maps name
the person: on a repeat search, long compilations (many stretches naming Jean Grey) pushed out the one scene upload
that held every moment the places wanted. Ranking by fit (each place's best stretch score, summed) brings it back;
the name count only breaks ties. And the words of a stretch are not enough to tie it to a place: "a young woman
dancing" fits a film's dance and the actress's music video alike, so a place about a character in a film takes a
source whose title names the film or the character (or a stretch naming the character).

**TMDB** (the owner's key, for film stills): this network sometimes drops the connection to `api.themoviedb.org`;
TMDB's second address `api.tmdb.org` answers the same, and EditKaro tries it when the first drops.

Sources: [Gemini video understanding](https://ai.google.dev/gemini-api/docs/video-understanding),
[the Interactions API](https://ai.google.dev/gemini-api/docs/interactions),
[structured output](https://ai.google.dev/gemini-api/docs/structured-output),
[pricing](https://ai.google.dev/gemini-api/docs/pricing) (all read 13 Dec 2026; the pages now open on
aistudio.google.com/docs).

## 23. The editor that understands, phase 4: your face and hands (1.6.0, 13 Dec 2026)

The owner's plan (`docs/plans/editor-that-understands.md`, phase 4; his go: "yes, commit it and start phase 4"). The
test he set: on doom-team, does it find the heart he made with his hands and his big laughs, and not much else?

**Why code has to look, not only the reader.** The 1.3.0 reader gets one picture a line, at its loudest word. On
doom-team it saw the crossed arms (L40) and the hand on the chest (L99), but not the heart: his hands rose into two
half-hearts and met at his chest in about half a second (file 215.2-215.6 s), between two loud words. Looking five
times a second along every kept stretch catches it.

**The hands: MediaPipe's hand models, through the OpenCV model zoo, not the `mediapipe` package.** The plan said to
check the package on Windows first (rule 1). PyPI, 13 Dec 2026: `mediapipe` 1.4.0 has a wheel for any Python 3 on
Windows (so 3.13 is fine), but it requires `opencv-contrib-python`, `matplotlib` and `sounddevice`; a second OpenCV
package next to EditKaro's `opencv-python` is the known clash (install.py already warns about the headless one), and
the old `mp.solutions` hands API was removed after 0.10.30 (reports, Oct 2026), so the Python code would follow the
newer Tasks API with its own model file. The OpenCV model zoo publishes the same two MediaPipe hand models converted to
ONNX (Apache 2.0): a palm finder (`palm_detection_mediapipe_2023feb.onnx`, 3.9 MB, 192 x 192) and the 21 points of a
hand (`handpose_estimation_mediapipe_2023feb.onnx`, 4.1 MB, 224 x 224), with a short Python demo of the steps between
them (find the palms, turn each hand upright, read its points, turn them back). They run with onnxruntime, which
EditKaro already has: **nothing new to install**, two small downloads (fixed versions on Hugging Face), the same place
YuNet comes from. The palm finder's table of 2016 anchor points is MediaPipe's usual grid (24 x 24 x 2 and 12 x 12 x 6;
rebuilt in five lines, the same to 3e-8). The demo's int8 versions are left out (the zoo warns they can be wrong).

**No ready-made "heart" exists** in any hand model (MediaPipe's gesture recognizer knows 7: open palm, fist, pointing
up, thumbs up and down, victory, "I love you"): the gestures are rules on the 21 points, written and tested on his
recording (below).

**The face: ClipKaro's expression model, as tested there.** HSEmotion's `enet_b0_8_best_vgaf` (EmotiEffLib, Apache 2.0,
16 MB, a fixed version) on the YuNet face box grown by 12 %: 8 expressions, of which happiness and surprise are used;
ClipKaro's tests set a strong laugh at happiness 0.95 (a broad smile reaches 0.9) and surprise at 0.85 (0.6 caught
people mid-word).

**The rules, set on his recording (13 Dec 2026).** All 327 kept seconds of doom-team at 10 pictures a second (3,277
pictures), each candidate looked at by Claude on its picture. Distances are in face heights (the same in any framing),
bends in degrees (the zoo demo's: about 0 straight, over 90 curled):
- **heart:** two hands on both sides of the face's middle, below the chin, index and middle fingers curled, thumbs
  fairly straight, and, somewhere in that half second, the index tips closer than 0.35. His heart: the hands rose as
  two half-hearts (215.2-215.6 s in the file) and the tips touched for 0.2 s (0.10 and 0.14 apart). The curled pose
  alone fires 8 times in the video (claws on "most powerful", hands that talk); with the touch, only the heart. At 5
  pictures a second the touch would be caught only by luck: hence 10.
- **fists at chest:** two fists (every finger over 130, the thumb bent) at the chest, held 0.8 s: the crossed-arm
  salute only (2.6 s); a double thumbs up looks like two fists until the thumbs are checked.
- **thumbs up:** a straight thumb pointing up, its tip the highest point of the hand, the four fingers curled, the
  thumb stretched at least 0.25 (a real one: 0.27-0.31; a loose fist with the thumb on top: 0.17-0.23) and the thumb
  and fingers inside the picture (hands cut off at the bottom edge were read as thumbs up; the wrist may be outside).
- **hand on chest:** a flat hand (index to ring under 50) at least 0.9 below the chin (talking hands are 0.7-0.9),
  nearly still (under 1 face height a second; talking hands move 1.2-3), fingers across the chest, not straight up
  (pressed together, namaste) or down, held 1 s. Before these: about 100 hits; after: his two real ones.
- **hand on face:** a hand above the chin within the face's width, held 0.4 s (his hand to his forehead).
- **the face:** ClipKaro's thresholds; a face under 60 % of the video's usual face size is not his: the outro shows a
  web page with actresses' photos, and one read happiness 0.96.
- **Speed:** face finding was 45 of the 75 ms a picture; on a half-size picture 8 ms (his face is a third of the
  picture's height). With the expression every 2nd picture, the whole reader step took 2 min 53 s for 5.5 minutes.

**What code leaves to the reader's eyes.** Pointing at the camera and counting on fingers: from the front a finger
pointed at the lens is foreshortened and looks like one held up, and "index out" fired 65 times in the video. The
sound model heard no laughter in doom-team: his laughs there are his face (a grin at 3:07 read 0.98).

Sources: [mediapipe on PyPI](https://pypi.org/project/mediapipe/),
[MediaPipe setup for Python](https://developers.google.com/edge/mediapipe/solutions/setup_python),
[mediapipe issue 6159 (Python 3.13 on Windows)](https://github.com/google-ai-edge/mediapipe/issues/6159),
[the hands API removed](https://www.issoh.co.jp/md/tech/4386),
[opencv/palm_detection_mediapipe](https://huggingface.co/opencv/palm_detection_mediapipe),
[opencv/handpose_estimation_mediapipe](https://huggingface.co/opencv/handpose_estimation_mediapipe),
[MediaPipe gesture recognizer](https://developers.google.com/edge/mediapipe/solutions/vision/gesture_recognizer/python),
[EmotiEffLib](https://github.com/sb-ai-lab/EmotiEffLib) (all read 13 Dec 2026).

## 24. Brand colours (2.0.0, 13 Dec 2026)

**The question.** The plan the owner approved on 13 Dec ("yes, approved, start with the brand colours"): 3-5 colours
with a meaning each, optionally taken from his own room (the AI-editing guide's lesson), used by the pop-ups and the
coming motion graphics.

**What was checked.**
- **Finding a picture's main colours:** k-means is the usual way; in the Lab colour space it matches what people see
  better than in RGB (one write-up found RGB missed a violet that Lab kept; a 2022 IEEE Access paper builds on k-means
  in Lab). Lab costs a conversion, which is nothing for a few thousand pixels. OpenCV (installed) has both.
- **Readable colours:** WCAG 2.x's contrast ratio: words at least 4.5 : 1 against what is behind them, a graphic at
  least 3 : 1 (1.4.11). APCA, its proposed successor, is not a standard yet. On video the box behind the words is what
  keeps them readable, so the words are measured against the box drawn over a middle grey.
- **Roles:** the 60-30-10 idea that design guides apply to channel branding: a calm base, a supporting colour, one
  accent kept for highlights (a subscribe button, a callout); three or four colours in all.
- **ClipKaro** (same owner) already picks a caption accent per project: the strongest non-skin colour in the video,
  pushed bright ("vivid"). EditKaro keeps its skin test and that push.

**The choice.** Four colours (background, text, accent, accent2) in the brand's folder (`colours.json`), else this
video's, else settings, else EditKaro's own (the colours used before, so nothing changes for anyone without them).
Suggestions: k-means in Lab on the logo's own pixels (its plain square left out) or on the room (the face, the body
below it and skin left out), twice: all the pixels (the mood: the box gets a very dark shade of the biggest colour)
and the colourful ones only (the accents). On his recording the first try found no colour at all: cream walls are 60
% of the room and swallowed the blue poster and the red shrine; the second pass found them (accent sky blue, second
accent warm salmon). His three logos gave blue with orange, orange-red with cyan, purple with cyan, all readable.
A hard-to-read pair he chooses is warned about, never changed (his rule 9).

Sources: [Dominant colours with (not just) k-means](https://tatasz.github.io/dominant_colors),
[Color feature based dominant color extraction (IEEE Access 2022)](https://doaj.org/article/0d86c073fa554fce9c5a6f539df55be4),
[WCAG 2.2: Understanding contrast (minimum)](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html),
[MDN: colour contrast](https://developer.mozilla.org/en-US/docs/Web/Accessibility/Understanding_WCAG/Perceivable/Color_contrast),
[Colour theory for motion design](https://lottiefiles.com/blog/tips-and-tutorials/color-theory-for-motion-design),
[the 60-30-10 rule](https://www.sketchplanations.com/60-30-10-colour-rule) (all read 13 Dec 2026).

## 25. The moving graphics' engine (2.0.0, 13 Dec 2026)

**The question.** Moving graphics (a subscribe button rising from below, a title card) as see-through clips on their
own track in Resolve, drawn in the brand's colours and fonts, from templates that code fills in.

**What was checked.**
- **HyperFrames** (HeyGen, Apache 2.0, on npm as `hyperframes`, 0.10.41 on 13 Dec): a web page with a GSAP animation,
  played frame by frame in a headless Chrome. Needs Node 22.19+ (this computer has 26.13). `--format png-sequence`
  writes RGBA pictures (frame_000001.png ...); `mov` gives ProRes 4444 with transparency; Windows is supported. It
  sends usage telemetry, updates itself and installs optional packages on first use unless told not to:
  `HYPERFRAMES_NO_TELEMETRY`, `DO_NOT_TRACK`, `HYPERFRAMES_NO_UPDATE_CHECK`, `HYPERFRAMES_NO_AUTO_INSTALL`,
  `HYPERFRAMES_NO_OPTIONAL_INSTALL`, `HYPERFRAMES_NO_CAPTURE_DOTENV` switch all of that off. No install scripts of its
  own; installed with `--ignore-scripts` anyway, pinned, into EditKaro's cache (119 MB), plus its browser
  (chrome-headless-shell, downloaded once by `browser ensure`). A template's values can't change its size or length,
  so EditKaro writes each graphic's page itself.
- **GSAP** 3.15.1 (the animation library the pages use): free under GSAP's "standard no-charge" license (commercial use
  included); copied next to each page, so a render loads nothing from the internet.
- **Resolve and see-through clips:** EditKaro's hearts (1.1.3) already reach Resolve as a numbered run of PNG pictures
  (the button imports them as one clip) plus a ProRes 4444 .mov for timeline.xml; the engine's picture runs fit the
  same road, so the button needs no change. PNG transparency is "straight" (not premultiplied), which Resolve expects
  of PNG.
- **Pillow** (EditKaro's own drawing) stays the fallback: no browser, but every animation hand-written in Python.

**Measured here.** A 1 s 1080p test: 30 pictures in 13.7 s (10.5 s of it the browser starting). The two templates
at 1080p 30 fps: 102 and 108 pictures in about 11 s each.

**The choice.** HyperFrames for the moving graphics, pinned and quiet; templates in `assets/graphics/` (the motion
rules from the guide's kit: in with an ease-out in about 0.4 s, out with an ease-in in about 0.25 s, letters in under
half a second, at least 60 px from the frame's edge). Without Node or the engine the edit goes on without them.

Sources: [hyperframes on npm](https://www.npmjs.com/package/hyperframes),
[HyperFrames on GitHub](https://github.com/heygen-com/hyperframes) (docs/packages/cli.mdx, docs/guides/gsap-animation.mdx,
read 13 Dec 2026), [HeyGen's HyperFrames overview](https://developers.heygen.com/hyperframes-overview),
[GSAP's standard license](https://gsap.com/standard-license),
[exporting alpha from Resolve](https://blog.frame.io/2024/09/25/insider-tips-export-with-alpha-davinci-resolve/).

**Words behind the head (step 4).** No new model: the outline comes from the same Robust Video Matting model the
background blur uses (section 18), run on each picture of the piece in its zoom, warmed up on the pictures just
before (the model remembers the last few pictures, so its first ones are rough). The words are drawn by the engine
above, then his outline is cut out of them. The colour: the first brand colour with a WCAG contrast of at least 3:1
against the wall where the words sit (3:1 is WCAG's bar for large text). Measured here on 4 s of the owner's
recording at 1080p 30 fps: the words in 15.8 s, the cut-out of 120 pictures in 24.5 s; clean edges at his hair, the
hole following a 1.2x zoom.

## 26. Sound and knowledge (2.0.0, 13 Dec 2026)

**The question.** Step 5 of the approved 2.0.0 plan: "drop then hit", a repeated sound varied, a cap on hits a minute,
the motion and beat numbers in the playbook, a note when about 45 s pass with no visual change, and the plan asking
once in which language the words on screen are. No library to choose: all of it is ffmpeg and numpy, which EditKaro
has. The numbers were checked.

**What was checked.**
- **Drop then hit:** no source gives a standard length for the silence before a hit. An impact-design tool has a
  "gap" control for it ("an effect often employed in contemporary trailers"); a sound designer explains why it works
  (the ear judges a sound against what came just before); games pull the background back during a wind-up. The
  guide's 0.15-0.5 s stays as the range, 0.3 s the default.
- **A repeated sound varied:** game engines randomise pitch and volume for exactly this (Godot: a pitch range and a
  volume offset in dB; a developer settled on 0.95-1.05 for a gunshot). Common practice is about 50-100 cents of pitch
  and 1-3 dB of level. EditKaro takes the small end (about half a semitone, 0.5-1.5 dB, only quieter), so a meme sound
  stays recognisable and the peak limit holds.
- **Hits a minute:** no independent study was found; the guide's sound tool cites 39 motion videos with a median of
  2.5 a minute, and EditKaro's sound research (S3) already said one per 10-15 s at most. Measured on EditKaro's first
  accepted full edit: about 2.4 a minute, at most 4 in one minute. So the cap is on the average (3 a minute) with a
  busy limit of 5 in any minute, not 3 in every minute (that would have cut a sound he kept).
- **A hit before the picture:** the guide's tool says about 80 ms early; practitioner guides say a hair early reads
  better than late, and a film-studies paper puts the noticeable mismatch at about 3 frames (0.1 s). EditKaro's
  approved timing (a sound starts at most 0.1 s before its word; a whoosh peaks 0.15 s before) already sits inside
  this, so no timing changed.
- **How often something changes on screen:** no platform rule. Creator pages range from every 2-4 s (short videos) to
  every 30-45 s or more for a long talking stretch; one glossary warns that a fixed interval leads to over-editing.
  Jump cuts are left out of the count (the same picture of him, a little closer), otherwise the note would never
  speak on his videos. A NOTE only: his face stays the main picture.
- **The language of the words on screen:** no study compares Roman letters and Devanagari for captions; a
  localisation company's survey found more Indian readers faster in Roman letters (31.9 %) than in Devanagari (13.3 %),
  most equally fast. So it is his choice, asked once; not asked yet, the guess follows the recording (Hinglish or
  Hindi: Roman letters, as EditKaro wrote pop-ups before).
- **CC0 sounds:** Kenney's interface sounds (50 files, CC0) and Freesound filtered to CC0 are free sources for more
  starter sounds; nothing was downloaded (EditKaro's starter set stays Mixkit's, free for videos).

**Found while testing: the music bed was out of place (fixed).** When a section's music starts later than 0:00 (a
second section, an outro), the silence before it was lost on the way to the file: the music played from 0:00 and
`bed.wav` came out shorter than the video (music from 20 s in a 120 s video: a 100 s bed, the music heard from 0:00;
music from 0.35 s in a 9.8 s video: a 7.1 s bed). The cause: `adelay` keeps its timestamps, and `sidechaincompress`
and the WAV writer don't turn a timestamp gap back into samples. The fix: `asetpts=N/SR/TB` after `adelay` (the
times counted from the samples). Checked: the bed is as long as the video and each section's music is heard where
its section is (four layouts). `preview.mix` mixes against the voice, which starts at 0:00, so its sounds were always
in place. Test: `tests/test_polish.py`, "music that starts later stays in its place".

**The choice.** All in polish: `thin_sounds` (the cap, routine whooshes first), `"drop"` on an sfx (`apply_drops` on
the bed), `vary_repeats` in `place_sfx` and `write_sfx` (resampled with ffmpeg: `asetrate` then `aresample`, the
pitch moves with the speed, which a 1-2 s sound doesn't mind), `change_times` / `still_stretches` (the note), and
`editkaro/screentext.py` (the language, kept in settings.local.json). Settings: `sounds_per_min`, `vary_repeats`,
`still_note_s`, `screen_text`.

Sources: [Godot AudioStreamRandomizer](https://docs.godotengine.org/en/latest/classes/class_audiostreamrandomizer.html),
[Web Audio API, pitch and the frequency domain](https://www.oreilly.com/library/view/web-audio-api/9781449332679/ch04.html),
[a games developer on pitch variation](https://itch.io/post/12980845),
[Zero-G Impact Designer review](https://musictech.com/2015/05/zero-g-impact-designer-review/),
[the power of silence in sound design](https://krotos.studio/blog/the-power-of-silence-times-when-less-was-more-in-sound-design),
[what makes combat hits feel heavy](https://exputer.com/features/what-makes-combat-hits-feel-heavy-action-games/),
[sound and image mismatch (J-STAGE)](https://www.jstage.jst.go.jp/article/eizogaku/102/0/102_54/_article/-char/en),
[how to sync sound effects](https://morphic.com/resources/how-to/how-to-sync-sound-effects-to-video),
[pattern interrupt (glossary)](https://www.creatoressentials.com/glossary/pattern-interrupt/),
[retention editing past minute 8](https://air.io/en/youtube-hacks/advanced-retention-editing-cutting-patterns-that-keep-viewers-past-minute-8),
[a guide to Hinglish](https://www.milestoneloc.com/guide-to-hinglish-language),
[Kenney UI audio (CC0)](https://www.kenney.nl/assets/ui-audio) (search summaries, 13 Dec 2026).

## 27. The score and the 9.5 rule (2.0.0, 13 Dec 2026)

**The question.** Step 6 of the approved 2.0.0 plan, the owner's rule: an edit scores itself out of 10 and is fixed
until it reaches 9.5; a score per area (the cut, the sound, B-roll, the picture and graphics, the story and the
opening, his rules); a must left caps it at 9.0; at most 3 rounds of fixes, then the honest score. Who gives the
number, how the problems add up, and when to stop. No library to choose.

**What was checked.**
- **Who gives the number:** guidance on AI judges says categories (pass/fail, poor/good/excellent) are more reliable
  than a 1-10 score, which is poorly calibrated (one judge's 7 is another's 5); a 2026 study found 0-10 the scale
  where an AI judge agrees least with people; a small change in the prompt's wording moves the number. A checklist
  added up by a fixed formula can be traced to its items. So the critic keeps choosing a kind from its fixed list
  (must / should / could), never a number, and code adds them up. The critic is not told the score either (it would
  pull its opinion, as the planner's reasons would).
- **How problems add up:** translation quality is scored the same way (MQM): each error has a category and a
  severity, weighted (minor 1, major 5, critical 10 or 25 in common versions), added up and counted per length (per
  1000 words), and a 2024 study found the suggested weights rank systems most stably. EditKaro takes the idea with
  gentler weights for its scale of 10: a must costs 3 points of its area, a should 1, taste nothing; half when the
  critic isn't sure or only one critic saw a must; in a video longer than 10 minutes each costs that much per 10
  minutes (a long video is allowed a few more small problems, as per-length counting does). The score is the six
  areas' average, rounded down to a tenth, and at most 9.0 while a must is left (his rule). So 9.5 means no must and
  at most about three small problems (in up to 10 minutes).
- **When to stop:** the self-refine papers and their follow-ups agree that most of the gain comes in the first 1-3
  rounds and then flattens, while each round costs about the same again; a 2026 paper finds a threshold rule beats a
  fixed number of rounds. His rule is both: stop at 9.5, or after 3 rounds of fixes. Each later round looks only at
  the pictures that changed (about 1.5k tokens a sheet), and stops by itself when nothing changed.

**Measured on a real review.** The 1.4.0 critic's review of an earlier test edit (a fresh window's first try at the
test video, which needed a lot of work: 19 problems left after its rounds, 8 of them musts) would score 5.9 before its
fixes and 6.5 after, with B-roll at 0 (five clips of the wrong character) and his rules at 1 (his face covered on two
punchlines): low, and saying where.

**The choice.** In `critic.py`: `AREAS` (each kind in one area), `score` and `score_line`, `settle` (after every
merge: the score, and whether the rounds are over), rounds up to 1 + `max_fix_rounds` (a later round compares with the
one before it: `before.json`), a second look in every round but the last, `--stop`, a skip costing nothing (it goes
against his plan or words). Four new facts from code so every area is measured: a cut inside a word (as `qa` finds it,
now shared: `qa.cuts_inside_words`), a busy minute of sounds, music less than 6 dB under his voice, a long stretch with
nothing new on screen; and two new kinds for the critic: a retake left in, a slow start. The storyboard shows the
score; `post` warns under 9.5, never stops. Settings: `min_score`, `max_fix_rounds` (project.json for one video).

Sources: [MQM scoring models (arXiv 2405.16969)](https://arxiv.org/html/2405.16969v1),
[LQM, linguistically motivated MQM (arXiv 2604.18490)](https://arxiv.org/pdf/2604.18490),
[NVIDIA: LLM-as-a-judge](https://docs.nvidia.com/nemo-platform/documentation/evaluate-models/metrics/llm-as-a-judge),
[grading scale and human agreement (arXiv 2601.03444)](https://arxiv.org/html/2601.03444v1),
[calibrating scores of an LLM judge (GoDaddy)](https://www.godaddy.com/resources/news/calibrating-scores-of-llm-as-a-judge),
[Self-Refine (arXiv 2303.17651)](https://arxiv.org/pdf/2303.17651),
[optimal stopping of self-refining models (arXiv 2608.10729)](https://arxiv.org/pdf/2608.10729),
[GIER, gap-driven self-refinement (arXiv 2509.00325)](https://arxiv.org/pdf/2509.00325),
[why LLM revision fails (arXiv 2607.28908)](https://arxiv.org/pdf/2607.28908) (search summaries, 13 Dec 2026).

## 28. Learning from his finished edit in Resolve (2.0.0, 13 Dec 2026)

**The question.** Step 7 of the approved 2.0.0 plan: after he finishes an edit in Resolve, compare his "v1" timeline
with EditKaro's "v0" (clips deleted or swapped, zooms, text, sounds, music, the cut) and offer the patterns as rules,
each with his yes. How can EditKaro read his finished timeline on his free Resolve 21 on Windows, reliably?

**What was found.**
- **External scripting is Studio-only now.** Resolve 21.1 moved Python scripting, and scripting from outside Resolve,
  to the Studio version (Puget Systems' note on their benchmark; the Resolve MCP server's notes say the same). Scripts
  run from Resolve's own Workspace > Scripts menu still work in the free version: the EditKaro button (Lua) has run
  on his Resolve 21.2.1 on Windows since 1.1.
- **Exporting a timeline file by hand** (OTIO, FCPXML, EDL) is extra steps for him, and the forum reports that titles
  (Text+), zooms and positions in the Inspector and speed changes don't come through reliably in those files.
- **Resolve 21's script hooks** (a script at the end of a render job) are new; whether the free version runs them is
  untested, and a forum thread reports trouble with the render-end trigger. Not used.
- **The scripting API gives everything needed** from a menu script: each track's clips (`GetItemListInTrack`), where
  each sits (`GetStart`, `GetDuration`), which part of its file it plays (`GetSourceStartFrame`, else
  `GetLeftOffset`), its Inspector values (`GetProperty()`: zoom, position, opacity, volume), its file
  (`GetMediaPoolItem():GetClipProperty("File Path")`), a typed title's words (its Fusion comp's Text+ tool,
  `StyledText`), the markers (`GetMarkers`). Resolve's Lua has no `io`, but `bmd.writefile` writes a Lua table to a
  file (checked here with Resolve's own `fuscript`: CRLF lines, literal tabs in strings, `["end"]` for the reserved
  word, a gap in a list as `[4] = 4`, UTF-8 kept).

**The choice.** A second Lua menu script next to the button, **EditKaro save my edit** (`editkaro/resolve_save.lua`,
installed by `export` and `resolve`): it reads his timeline (the open one, else the newest "v1 my edit") and its pair
"v0 EditKaro - don't touch" (the same "(2)") and writes both with `bmd.writefile` into the cache folder; it changes
nothing. `learn` reads that file with a small reader for Lua tables and compares:
- **through the recording's own time, not timeline places:** every clip of his recording (the file, an edit copy or
  the blurred copy, through their time maps; a part that starts inside a file) becomes a stretch of the recording, so
  the cut is compared as kept stretches (put back: which removal it was; cut more: words, pauses, edges). His cuts
  move everything after them; a clip's expected place in v1 follows the recording (a clip that only moved with a cut
  has not moved), and a moment played twice (a cold open) takes the nearer copy;
- **the other clips paired** by file and expected place: deleted, swapped (one of his at the same place), moved,
  shorter or longer, another moment of the clip, full screen or smaller, turned off, louder or softer; his own clips,
  titles, sounds and music; his markers;
- **patterns, not single changes, become rules:** the same change 2-3 times or to at least half of a kind (one per
  video for music, the logo, the outro, the TV break), the rule and its reason apart; a one-off is listed only. Every
  rule needs his yes (the studio's way), and a rule seen again in a later video says so ("also in"), the road to "after
  2-3 videos it edits the way I want";
- **the test video kept aside:** `--test` writes outside the project folder, nothing goes into the history, and its
  rules are parked until after the test.

Checked on doom-team's own Resolve files (179 clips, a cold open, blurred copies, a passage moved after the goodbye):
the same timeline twice gives no change at all, and a 1 s cut, 3 deleted sounds and every title 0.3 s earlier are found
exactly, with one rule offered (the titles) and no false ones.

Sources: [Resolve API: TimelineItem](https://wheheohu.github.io/bmd_doc/ResolveAPI/resolve_api/TimelineItem),
[Resolve scripting README](https://resolvedevdoc.readthedocs.io/en/latest/readme_resolveapi.html),
[timeline items](https://resolvedevdoc.readthedocs.io/en/latest/API_timeline_items.html),
[Puget Systems: Resolve free 21.1 scripting changes](https://www.pugetsystems.com/blog/2026/09/10/how-davinci-resolve-free-v21-1-scripting-changes-affect-puget-bench/),
[Digital Production: script hooks](https://digitalproduction.com/2026/08/25/blackmagic-adds-script-hooks-and-pre-record/),
[forum: the render-end trigger](https://forum.blackmagicdesign.com/viewtopic.php?p=1142365),
[a Resolve MCP server's notes on external scripting](https://github.com/samuelgursky/davinci-resolve-mcp),
[forum: what OTIO and FCPXML carry](https://forum.blackmagicdesign.com/viewtopic.php?p=1151748) (search summaries and
pages read, 13 Dec 2026).

**Who is on screen (26 Dec 2026, EK-035).** The same file holds enough: each clip's track, whether it is switched off, zoom, position, crop and
opacity. Read again in Resolve's own `Support/Developer/Scripting` (README and CHANGELOG, version 21.2.1): a script gets **one** value of each and
nothing about moving ones, so a picture he moves by hand inside a clip can't be learned (EditKaro's own moves are clips of their own and can), nor what is
inside a compound clip. Choices:
- **What is seen, not which clips changed:** both timelines become stretches of the recording's own time (the highest clip that is on and not
  transparent), then the two are compared. He can switch a clip off, delete it, or lay a copy on top: the viewer sees the same, so it is told the same.
  The clips are known by their file, not by their track's number.
- **Counted by reason, not by kind:** three faces taken out for a smile, a laugh and a shock say nothing in common; three for a smile do. So a finding
  has a `detail`, and the opposite change counts against it (more than a third as often: no offer).
- **A rule that code follows, not only a sentence for the helper:** the faces and the views are chosen by code, so a written rule alone would change
  little. The part code follows is a few words from one table with limits (`viewrules.py`), kept beside the rule in `library.db`.

## 29. A reference clip with notes (2.0.0, 14 Dec 2026)

The owner's ask (the AI-editing guide's idea, `docs/ideas-from-ai-editor-guide-2.md`): "this video, 0:45-1:20: copy its
motion graphics". The style card measures whole channels; this is one moment, and what to copy from it.

**Gemini's video docs, read again (14 Dec 2026).** Clipping and the pictures a second work in the default ("static")
processing only: in the Interactions API a `processing` object on the video part, `{"type": "static", "start_offset":
"45s", "end_offset": "80s", "fps": 4}` (offsets as strings ending in "s"; fps from just above 0 up to 24, Google's
default 1); in generateContent the same as `videoMetadata` (`startOffset`, `endOffset`, `fps`). Clipping is shown on a
YouTube link and on an uploaded file. Low detail is 66 tokens a picture, the default 258; sound 32 tokens a second.

**Why the stretch is downloaded and sent as a file, not the YouTube link with a stretch:** a bug report on Google's forum
(19 Aug 2026, closed in November without an answer) says a YouTube link with a stretch still has its pictures cut but no
longer its sound: the whole video's sound is billed and heard. For a reference, the sounds and their timing are half
of what to copy, so a clipped link can't be trusted. The stretch is downloaded anyway for code to measure (yt-dlp
`--download-sections`, as `assets.piece` does), and the Files API clips nothing by itself: the file *is* the stretch.
It is deleted from Google's side right after, and costs none of the free YouTube hours.

**Pictures a second:** quick graphics (a title that slides in within 0.3 s, a pop) fall between Google's default one
picture a second. EditKaro asks for up to 4 a second on a short stretch, at most 160 pictures (about 41,000 tokens at the
default detail, free on the free tier): 35 s -> 4, 60 s -> 2.7, 3 minutes -> 0.9, never under 0.5.

**What code measures, Gemini doesn't have to guess:** the cuts and the shortest shot (PySceneDetect, as the style card),
zooms and moves per shot (the style card's `motion`), the colours (k-means in Lab, as `colours`, with a readable set of
four drawn the same way as the room's), how loud it is (ffmpeg's EBU R128), the music and the sound effects with their
seconds (YAMNet on the mix: an effect under a voice can be missed, so it is said so). Gemini's answer is a JSON schema:
what to copy (his notes first), every graphic with its second, kind (EditKaro's twelve kinds or "other"), colours, how
it moves and its sound; the look of the words; four colours for a pop-up; the sounds; the music; the pace; the layout;
the transitions; what can't be copied. The answer is tidied (unknown keys out, colour codes checked, a kind EditKaro
lacks -> other).

**Never his own videos** (as 1.5.0): a file on this computer is never sent (it may be his), nor a link from his channel
(settings `"my_channels"`) or one he calls his (`--mine`); then, and when Gemini is off or busy, code measures it and
Claude looks at its picture sheet and writes the same notes (`claude.json`).

**Where the notes go:** the plan he approves says in one line what it copies (brief.json `"reference"`, required when
he gave a reference); the B-roll planner (pace, layout) and polish (graphics, words, sounds, zooms) get REFERENCE lines
after the plan and before the style card's amounts; the colours only on his word (`colours --pick reference`).

Sources: [Gemini video understanding](https://aistudio.google.com/docs/video-understanding) (the Interactions and the
generateContent pages), [forum: clipping YouTube links no longer clips the sound](https://discuss.ai.google.dev/t/videometadata-clipping-on-youtube-urls-no-longer-clips-audio-frames-still-clipped-20x-token-inflation-on-long-videos/178970),
[forum: the Interactions API, static processing and fps](https://discuss.ai.google.dev/t/http-400-with-gemini-3-8-flash-interactions-api-inline-video-static-processing-and-fps-4/190982),
[Google Cloud: video understanding](https://docs.cloud.google.com/gemini/platform/models/capabilities/video-understanding)
(search summaries and pages read, 14 Dec 2026).

## The MP4's bit rate (2.1.0, 16 Dec 2026)
**The choice.** The button asks Resolve's Deliver page for a bit rate (`SetRenderSettings({VideoQuality = <Kb/s>})`;
`0` is automatic, a number is the rate) from settings `"export_kbps"`. The default `"auto"` is the top of YouTube's
recommended upload range for H.264 SDR (support.google.com/youtube/answer/1722171, read 15 Dec 2026): 1080p 8 Mb/s
(24-30 fps) or 12 Mb/s (48-60), 1440p 16 / 24, 4K 35-45 / 53-68. The owner chose 80 Mb/s (above YouTube's advice:
better upload quality, bigger files), kept in his private `settings.local.json`. Not checked here: whether his
Resolve takes `VideoQuality` as a number and whether it makes it constant or variable; the button logs what Resolve
says and he checks the Deliver page (`docs/test.md`, "Windows and Resolve fixes").

**It is not taken (24 Dec 2026, EK-020 phase 2; Resolve 21.2.1, Windows, an NVIDIA card).** After the button, the Deliver page
said "36.7 GB" for 16 minutes: about 300 Mb/s where 80 were asked. Resolve keeps each export's settings in its project
folder (`Batch Renders/*.xml`). Read there: the old data rate (`h264_datarate`) is 0, and the NVIDIA encoder has a list of
its own (`encoder_command_param_map`: rate control, bitrate, preset). Resolve's scripting notes of that version
(27 Nov 2026) name no setting for it, and no way to read the quality back (`GetRenderSettings` is not in them).
- **A preset file** with the right values could be loaded by a script (`ImportRenderPreset`, `LoadRenderPreset`), but its format
  isn't written down anywhere, and a wrong one could change other settings without a word. Not done.
- **So:** the button still asks, and then says plainly what to set and which file size to look for. `resolve` prints the same,
  and `final` says so when an export has more than 1.5 times the rate asked for.

**"Project 2" and "project 3" (the same day).** Resolve's project folder on Windows can't hold two names that differ only in
capitals, and `LoadProject` wants the exact name. A project the owner had named with a capital letter could so be neither made
nor opened. The button now looks through the list of projects for the name in any capitals.

## 30. The B-roll library's memory: SQLite (010, 16 Dec 2026)
**The problem.** Everything the B-roll search learned lived in JSON files: `index.json` (771 sources, 652 KB, read
whole and written whole on every change), a `map.json` next to each mapped source, the shots in `frames.json`. A
deleted folder took its map with it, a clean-up deleted the records too, and two downloads at once could lose a change.

**The choice: SQLite, with the videos and pictures staying files.** One database file, `~/.cache/editkaro/library.db`,
next to the downloads folder (never inside it, so deleting the downloads never touches it).
- SQLite's own guide recommends a database file as an application's file format: one file, safe writes, several
  programs reading and writing at once (sqlite.org/appfileformat.html, sqlite.org/aff_short.html). WAL mode lets
  readers go on while one step writes; one transaction per change (`BEGIN IMMEDIATE`: a second writer waits).
- A December 2026 benchmark (one author's) rewrote a JSON file on every write: 5,000 writes took about 47 s, against
  well under a second for SQLite in WAL mode (blog.brightcoding.dev, "SQLite vs JSON files: 1 million writes").
  It is the same pattern as `index.json`.
- **Nothing to install:** SQLite comes with Python (3.50.4 in EditKaro's `.venv` on the owner's computer, with FTS5
  for the word search of phase 3). Backups use SQLite's own backup API (safe while the file is used).
- **No vector database:** at our size (2,666 moments now, perhaps 30,000 after 50 videos) a plain scan with numpy is
  milliseconds; sqlite-vec would be one more package for nothing (phase 5, only with his yes).
- **Kept readable:** each record stays whole as JSON in its row (every field, also ones added later), with its main
  fields copied into columns for searching. `python run.py library --to-json` writes `index.json` and the maps again.
- **The database stays closed between steps** (opened for each look or change, then closed): on Windows a file held
  open can't be deleted or copied, and a test's temporary folder must be removable.

**Checked on a copy of his library's JSON files (no videos), 16 Dec 2026:** the move brought in 771 sources, 168 uses
(the 2,075 use records were 168 places, each repeated by every `--place` run), 50 maps with 2,666 moments and 327 shot
lists, compared field by field before it was kept. The old code (JSON) and the new (database) gave the same answers
for every record, map, shot list, the whole-source sheets, `library_for` for 58 names and 28 subjects of the test
video's plan, and the researchers' "already in the library" lines. Faster too: a map 3 ms (was 8), finding a person's
mapped sources 0.2 s (was 2.8), the whole index the same (9 ms).

Sources: [SQLite as an application file format](https://sqlite.org/appfileformat.html),
[the short version](https://sqlite.org/aff_short.html), [WAL](https://sqlite.org/wal.html),
[SQLite vs JSON files benchmark](https://www.blog.brightcoding.dev/2026/12/11/sqlite-vs-json-files-1-million-writes-benchmark),
[hybrid search with SQLite](https://simonwillison.net/2024/Oct/4/hybrid-full-text-search-and-vector-search-with-sqlite/)
(read 16 Dec 2026, for the spec of task 010).

## 33. The library first: words, related words and strict names (010 phase 3, 17 Dec 2026)
- **The words: SQLite's FTS5 with BM25, no vectors yet.** The library's moments are indexed by what they show, who is in
  them, their mood, the source's title and the other spellings of the people named; a place asks with its own words
  (names left out: every moment of the person has them). BM25 is FTS5's own ranking, nothing to install. The unicode61
  tokenizer is set to keep Hindi vowel signs inside a word. Meaning-based search came in phase 5 (section 35).
- **Related words in a plain file** (`data/library_words.txt`: `pyaar = love = romantic`), joined with OR at asking time,
  so a moment written with one word is found by a place that uses another. A list the owner can read and add to, like
  `data/search_words.txt`.
- **Names are matched strictly.** The first check on a copy of his library (the test video's plan, 25 of 41 places
  "covered") found 10 wrong hits by eye: a black tank top taken for "Black Widow", the other Thor taken for "Mighty Thor",
  another actress's Jean Grey, a scene of a different film, a crowd shot taken for one person. The fixes are rules, not
  numbers tuned to one video: a name with a colour or a title in it must match whole; a scene of a named film must come
  from a source whose title names that film; a moment naming more than 3 people is a crowd; a source titled with
  another actor of the same character is left out. After them: 17 of 41 places, 4 wrong by eye (see the task's Result).
- **Used before moves a moment down half a point, never out.** Viewers notice a repeated clip; but the best clip for a
  place may be the one used last week. A judge always sees it, with "used in <video> (<date>)".

## 31. The search steps: the broaden / narrow loop (011 phase 4, 17 Dec 2026)

**The problem.** On the test video most of the B-roll day went into searches: the same search in other words, or a
name alone ("Ram", "Ravan"). Nothing judged a search, so nothing said whether to add a word or take one away.

**What was found (read 16 Dec 2026, for the spec):**
- A multi-agent video-search paper (Dec 2025, arxiv.org/html/2602.19040v1) rewrites a query with a memory of how earlier
  queries performed, and calls a query too broad when few results match, then adds context.
- Another paper (arxiv.org/html/2407.12341v2) shows video search results swing on small wording changes: rewording must
  be judged by what comes back, not tried at random.
- The classic loop of related-item search: too many results, add a word; too few, drop one.

**What EditKaro does with it (`editkaro/searchsteps.py`):**
- **The measure is the title.** YouTube always fills its first page, so "how many results" alone cannot say broad or
  narrow. A result counts when its title names every person who must be seen (the actor or another spelling counting
  for the character; a title of another year not naming the film). Many results, few of them naming everyone: too
  broad. Fewer, or none: too narrow. Two that name everyone are enough.
- **One word at a time, once.** Real tries showed why: a place with two people whose titles seldom name both (8 results,
  0-1 naming both) is "too broad" again and again, and each added word only made the next search odder. So one detail
  is added once; after that the search changes names (the actor, another spelling, Hindi letters), then the fan
  editors' words. Too narrow drops the year first, then a detail, the scene word, the film: at most 2 steps, never
  the names alone for an event.
- **Near-repeats are never run:** the same words in another order, a plural, only a "clip" or "HD" added, or a long
  search 80 % the same. The planned one-word steps are exempt (they are meant to be one word away).
- **The score before the download** keeps the downloads to the best 4 results that name a person who must be seen or the
  film: names, fit word in the title, official or fan edit, length (a trailer cuts away; an hour is too long for a
  scene), the mood.
- **No rule is learned from this yet.** A search that worked is a finding (phase 1); remembering it as the first step
  next time is the next phase.

**Checked on real YouTube, titles only, no downloads (17 Dec 2026, 10 places of the test video's plan):** see
Vishwakarma-HQ (EditKaro/tasks/done/011-learning-and-smart-search/task.md), "Result", phase 4.

## 32. GIFs beyond GIPHY: what a program may still use (012 phase 1, 17 Dec 2026)

What is open and closed for finding GIFs and pictures by program (checked 16 Dec 2026, from the spec of task 012):

| Source | Status | Use |
|---|---|---|
| GIPHY API | free beta keys, 100 calls an hour each | yes (today) |
| Tenor API | closed 30 June 2026; its website and media.tenor.com addresses still work | pages, through the page reader |
| KLIPY | Tenor's successor, free key at partner.klipy.com; whether it stays free is disputed | phase 2, if keyed |
| Tumblr API | free key, `/tagged` by tag, about 1,000 calls an hour; fans post film scenes as GIF sets | phase 2 |
| Google Custom Search (images) | closed to new users, ends 1 Jan 2027 | no |
| Bing Image Search | retired 2025 | no |
| Dailymotion public API | no key; `api.dailymotion.com/videos?search=` answers id, title, length, owner | phase 3 |
| Internet Archive `advancedsearch.php` | no key; movies by words, with runtime and licence | phase 3 |
| Brave Search API | image search, needs a card on file | only if wanted later |
| Reddit API | new keys need approval | no |
| X API | paid (his X links still work) | no |

**The page reader (phase 1).** Instead of scraping an image search (against its rules, and blocked), one page is
opened like a share preview: the standard sharing tags (`og:video`, `twitter:player:stream`, `og:image`) and the
`<video>` and `<img>` tags. Built with `urllib` and `html.parser`, nothing to install. Real check, 17 Dec 2026, five
pages one at a time: two Tenor pages worked (MP4s of 0.3 and 2 MB), a GIPHY page worked; two Tumblr post pages
answered 403 (the site refuses programs), so Tumblr stays for the API in phase 2. Imgur was not tried (it could not be
looked up from here). Animated WebP is not read (ffmpeg's WebP decoder does not play animations).

### Phase 2 (17 Dec 2026): Tumblr, KLIPY and the hunt
Real check with the owner's free keys, into a temporary library (not his): about 11 calls in all.
- **KLIPY works on a free key.** `GET api.klipy.com/api/v1/<key>/gifs/search?q=...&per_page=..&customer_id=..` answers
  `data.data[]` with `file.{hd,md,sm,xs}.{gif,webp,mp4,webm}` (url, width, height, size) and `type` (an ad has another
  type: skipped). "hanuman" gave 3 good MP4s of 0.3-0.7 MB (Hanuman with Ram, Hanuman meditating), 3-15 s long.
- **Tumblr's `/v2/tagged` works on the consumer key** (`api_key=`), 20 posts a call, newest first. A tag is one exact
  phrase: "ramayan gif" and "hanuman gif" gave 0 posts, "ramayan 1987" 2; "hanuman" and "ramayana" gave 20. These
  posts come as new-style blocks: the media is in the post's HTML (`<img>` for a GIF; for a video a `<figure data-npf>`
  with the file's address, usually in `trail[]`, the reblogged part). In about 100 posts there was no loose `.gif`
  (the `.gif` addresses seen were blog header pictures, not part of a post), but 4 of 20 posts under "hanuman" held a
  Tumblr-hosted fan video (10-40 s, 0.5-17 MB): kept as clips, cut to 30 s. Fan GIF sets are rarer than expected under
  one broad tag; the character, actor and film tags together (up to 3 a place) are tried.
- **Not run by me:** the hunt's web searches (the helpers' job, Claude usage); its input and answer files are tested
  with made-up data.

### Phase 3 (17 Dec 2026): Dailymotion and the Internet Archive
Real check, one search at a time and one small download from each site into a temporary library (not his, about 10 MB, deleted).
- **Dailymotion's public API works with no key** (`GET api.dailymotion.com/videos?search=&fields=id,title,duration,
  owner.screenname,url&limit=&sort=relevance&family_filter=true`; answers `list[]`, field names with a dot). Three
  Ramayan searches gave 8, 6 and 6 results, all titled with the serial or its characters ("Ramayan Dialogue Status ...",
  "Ram Vs Ravan", "Ramanand Sagar Ramayan || ..."), mostly 30 s to 10 min clips. yt-dlp downloaded a 33 s clip (a 3.3 MB
  360p copy and a 0.4 MB piece). **Its API drops about 1 call in 4 from a program's own name** (connection reset): with
  a browser's name 8 of 8 worked, so that name is used, with up to 3 retries.
- **The Internet Archive's `advancedsearch.php` works with no key** (`q=... AND mediatype:movies`, `fl[]=identifier,
  title,creator,licenseurl,runtime,item_size`, `sort[]=downloads desc`, `output=json`). Every word must be in the item, so
  "Ram Ravan battle Ramayan 1987" found 2 items: the year and scene words are dropped first and, with no answer, the two
  longest words are tried. "Ramayan Ravan" gives 19 serial episodes (Ramanand Sagar's, Creative Commons licences stated).
  `runtime` is missing on many items (then the size decides). yt-dlp reads an item's page (`archive.org/details/<id>`),
  but its copies have no height in their list and are not small (an episode: 150-200 MB), so the copy is the MP4 one
  (`b[ext=mp4]/w`) and an item over 40 minutes is left. A short item (a trailer, 83 s) gave a 6 MB copy and a piece
  of 0.09 MB cut by seconds.

## 34. Rules with a reach: voted, never automatic (011 phase 2, 17 Dec 2026)
- **What we copy.** ExpeL (Zhao et al., AAAI 2024, https://arxiv.org/abs/2308.10144) keeps an agent's lessons as a short
  list in plain words that is edited by four moves: add, edit, vote up, vote down; a lesson that keeps failing is removed.
  Here a "vote up" is a video where a rule was in force and its kind of mistake did not come back (held), a "vote down" is
  a video where it did (broke) or where a later change of his undid what the rule did (a vote against). The moves that
  change the list (add, edit, remove) are offers; only his yes does them. That is the one difference from ExpeL, which
  adds lessons by itself.
- **Why no automatic rules.** A rule is read by every helper from then on, so a wrong one spreads. Patterns are cheap to
  count in code; whether a pattern is a taste (a rule), a one-off or a bug is his to say. So code counts and offers,
  Claude puts the offer in plain words, and a rule is written only after his yes (the project's rule since 2026-11).
- **What counts as a pattern** (a plain number, not tuned on one video): 2 videos, or 3 places of one video; a person
  twice. The reach is the narrowest that holds all the evidence: one genre seen means that genre, several means every
  video, one video means that video. Mistakes the critic fixed never reached him, so they do not count (they are still
  counted for "broke": the rule was in force and the mistake came back).

## 35. Search by meaning: indic-e5-small, joined to the words by rank (010 phase 5, 17 Dec 2026)
- **The model: indic-e5-small v2** (https://huggingface.co/cidcodes/indic-e5-small, MIT licence, 47 M parameters,
  distilled from multilingual-e5-small, 384 numbers per line). It is trained so that romanised and mixed Hinglish lands
  near the same words in Hindi letters, which is how the owner speaks and how the library's moments are written (English,
  Hinglish, Hindi). The model card's own example gave the same answer here: a Hinglish line scored 0.77 against its Hindi
  meaning, 0.68 against its English one, 0.49 against Bengali. EmbeddingGemma (308 M) is stronger in general but six times
  bigger, with no Hinglish numbers. The model covers other Indian languages too; the owner approved the download (rule 7).
- **The int8 ONNX file** (`onnx/model_quantized.onnx`, 53 MB, plus `tokenizer.json`, 5 MB), fixed to one revision of the
  page (`ffd733c5...`) so a changed upload never changes the answers quietly. onnxruntime and tokenizers were already in
  `.venv`: nothing new to install. e5's way: "query: " before a place's words, "passage: " before a moment's, the average
  of the last layer, made length 1, so closeness is a plain dot product. Lines are cut at 128 tokens (a moment is one line).
- **No vector database.** 2,666 moments in his library; numpy compares them all in under a millisecond per place, and
  30,000 (after about 50 videos) in a few. The vectors are kept in the library (`meanings`: a moment, a check of its words
  and the model, 384 numbers as float16, about 1 KB each), so they are made once: 21 s for all 2,666 on a copy of his
  library, 0.0 s after that; the database grew from 2.0 to 4.7 MB. sqlite-vec would be one more package for no gain.
- **Joined by rank, not by adding scores** (Reciprocal Rank Fusion, k = 60, as in SQLite's hybrid search notes:
  https://simonwillison.net/2024/Oct/4/hybrid-full-text-search-and-vector-search-with-sqlite/). Points and closeness are
  on different scales; ranks are not. Each list (the points, the meaning) has an equal say; a tie goes to more points.
- **The first try failed, and was dropped.** Version 1 added meaning to a moment's points (a small bonus) and let a scene in
  other words in from 0.6. On the first 30 made-up requests it found nothing more than words alone (first 20 -> 20, among
  the 3 shown 25 -> 25) and covered one place more with a wrong moment. Meaning alone was strong (24 of 30 first, 29 in its
  top 3): the bonus drowned under the mood and close-shot points, and the "a scene needs a matching word" rule shut it out.
- **Version 2, what is kept:** meaning only reorders the moments that already fit (the person, the mood, long enough, the
  film), so "covered" is the same as with words alone; and the person's single closest moment by meaning (0.5 or more,
  no word in common) goes to the judge for a scene, never covering it. On a practice set the right answers scored
  0.50-0.67 and the best moment when nothing fitted still reached 0.56, so a closeness number alone can never decide.
- **The test, as the spec asked: 30 made-up requests decide.** A second set was written after the first try and before
  version 2 was run (10 new characters, 30 requests: same words, other words, Hinglish, plus 6 with no right moment in the
  library). Words alone against words and meaning: the right moment first 18 -> 23 of 30, among the 3 shown 22 -> 26,
  covered with the right moment 18 -> 19, covered with a wrong one 4 -> 3, no-right-moment places covered 0 -> 0, and no
  request worse. The first set, for reference: 20 -> 21, 25 -> 27, nothing worse. Kept, on by default
  (`"library_meaning"`); the sets are `tests/data/meaning_eval.json` and `meaning_eval_2.json`
  (`python -m tests.test_meaning 2` prints the table).

## The picture model on the graphics card (2026-12-22)
Measured on the owner's laptop (Ryzen 5 5600H, RTX 3050 4 GB, onnxruntime-directml 1.24.4), SigLIP 2 base's picture half:

| File | Where | A picture | Like the original (cosine, 16 trailer frames) |
|---|---|---|---|
| full (fp32, 372 MB) | processor | 0.18 s | 1.000 |
| 8-bit (95 MB), used until 2.1.1 | processor | 0.14 s | 0.63 (lowest 0.53) |
| full (fp32) | card | 0.018 s | 1.000 |
| **half (fp16, 186 MB), used now** | card | **0.007 s** | **1.000** |

- The half-precision file does not load on the processor (an onnxruntime error), so the 8-bit one stays the fallback.
- The 8-bit **text** half is 0.85-0.97 like the full one and picks nearly the same pictures: kept.
- DirectML has no 8-bit support ([NVIDIA's notes](https://nvidia.github.io/Model-Optimizer/pr-preview/pr-1170/deployment/2_onnxruntime.html)),
  so the half-precision file is the one for it. The [CUDA way](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html)
  needs its own matching libraries and only runs on NVIDIA cards; DirectML was already there for the blur.
- Never ask for the card by number: number 0 was the small AMD one inside the processor, which fails on this model.
- The text reader on the card: 0.046 s a picture instead of 0.069, the same words on 102 of 102 frames.

## The graphics card everywhere: which way (2026-12-23, EK-016 step 0)
- **DirectML stays, for now.** Microsoft still supports it, but new work goes into Windows ML
  ([Microsoft](https://learn.microsoft.com/windows/ai/directml)); its Python package is still 1.24.4 (PyPI).
- **NVIDIA's own part (TensorRT for RTX) is the thing to try next.** NVIDIA says it gives over 50 % more than DirectML
  ([NVIDIA](https://developer.nvidia.com/blog/deploy-ai-models-faster-with-windows-ml-on-rtx-pcs)); not measured here yet. It needs an
  RTX 30-series card or newer ([requirements](https://nvidia.github.io/TensorRT-RTX-EP-ABI/prerequisites.html)): the owner's RTX
  3050 is one. It is on PyPI by itself (`onnxruntime-ep-nv-tensorrt-rtx` 0.5.1).
- **Not through Windows ML's Python package yet:** a user reports that it crashes when this NVIDIA part is chosen, while the same
  part works with the plain onnxruntime 1.30 ([report](https://github.com/microsoft/WindowsML/issues/22)).
- The 8-bit models (the search by meaning, the picture model's text half) don't suit DirectML (see the section above): they
  need a full or half-precision file on the card, or stay on the processor.

## The graphics card and steps side by side: measured (2026-12-24, EK-016 phases 2 to 4)
Measured on the owner's laptop (Windows 11, an entry-level RTX 3050 with 4 GB, 6 cores) on a copy of his last edit: a 16-minute
video in 4K 60 fps. The old and the new code did the same steps on the same files, one after the other.

| Step | Before | Now |
|---|---|---|
| `read` (hands, face, a picture per line) | 6 min 13 s | 3 min 39 s |
| `export` (142 clips over their blur, the black-and-white opening) | 4 min 52 s | 3 min 04 s |
| the last checks: `qa --listen`, the storyboard, the captions | 6 min 28 s | 4 min 31 s |
| `critic` (395 pictures of the edit) | 4 min 09 s | 2 min 12 s |
| **together** | **21 min 42 s** | **13 min 26 s** (38 % less) |
| three moving graphics drawn | 2 min 06 s | 1 min 18 s |
| `qa --listen` again, nothing changed at the joins | 4 min 09 s | 2 s |

- **Still DirectML** ([its page](https://onnxruntime.ai/docs/execution-providers/DirectML-ExecutionProvider.html), read again on 24 Dec): one
  question at a time per model, and here two models asked at the same moment crashed Python. So all models share one turn on the card.
- **A small model is not always faster on the card.** A picture for the hand finder: 45 ms on the processor, 21 on the card; the expression 96
  and 62; the sound check 467 and 259. But the hand's shape: 21 and 19, and the voice cleaner 1.1 s and 1.8 s: these two stay on the
  processor. The bar is 1.3 times as fast with the same answers, and every computer tries it for itself.
- **The voice cleaner can't be cut into pieces** to use more cores: even with 20 seconds of run-up the pieces came out different (the
  difference only 24 to 28 dB below his voice). It stays whole.
- **Reading a 4K recording:** the card unpacked it before too, but every picture was copied over, also the ones nobody looks at.
  Keeping them on the card and copying only the wanted ones: 30 to 60 % faster, the same pictures bit for bit.
- **Single pictures of a 4K recording:** 12 of them, four at a time: 4.4 s on the processor, 1.8 s on the card. The spec expected no gain
  there; that is true for small files (they stay on the processor).
- **The biggest saving was not the card:** the storyboard and the critic unpacked his 4K frame for every picture, also under a clip that
  covers it completely. Skipping it: the storyboard's 205 pictures went from 139 s to 29 s, every one the same.
- **Writing on the card** needs a higher quality number for the same picture (NVENC's cq = x264's crf + 3 here), and its files are 1.5 to
  3.7 times as big. Worth it from 1080 lines up (a 4K piece: 5.5 s to 3.2 s), not below.
- **ProRes with a see-through part:** left alone, the writer tries many qualities for every block and nearly always ends at the best one.
  Told to take that one: 18.4 s to 4.3 s for 3 seconds of 4K, the same pictures bit for bit.
- **Moving graphics don't gain from several at once:** the drawing already uses every core (one by one 126 s, three at once 113 s).

## Low quality in the library, and the right person (2026-12-24, EK-018)

- **Can a program see that a clip was filmed in a cinema hall?** Not well enough without a trained model. The geometry of a
  picture filmed off a screen can be measured, but about one clean clip in three is called filmed too
  (https://farid.berkeley.edu/downloads/publications/ih08.pdf, https://link.springer.com/10.1186/s13640-015-0096-z). So
  code uses the title's words, and the rest is a mark: by the owner, or by the judge, who looks at the pictures anyway.
- **A watermark measured in a corner is no proof of a poor clip:** on the owner's library it was also found on 16 official
  uploads (their own logos and title cards). So it makes only an unofficial upload low.
- **Official uploads:** a channel's verified mark and `data/official_channels.txt` are still the best signs
  (https://support.google.com/youtube/answer/3046484).
- **Decided:** a grade from what is measured already, no new model and no new download; strict names in code; the library's own
  titles searched before the internet.

## Newer and clearer footage for the library (2026-12-25, EK-024)

- **How to hear of a studio's new video without opening YouTube's pages?** Three free ways, none needs a login:
  - TMDB keeps the official videos of a film or show, with the day they came out. One question gives the title's date and the list.
  - Every channel has a public feed (`youtube.com/feeds/videos.xml`): its 15 newest videos. With `UULF` and the channel's id it lists the
    long videos only, no Shorts.
  - `youtube.com/oembed` says which channel a video is from. TMDB says "official" about other channels' copies too, so this is asked
    before a video counts.
- **The feeds fail for hours at a time** (December 2025 and again since:
  [Google's forum](https://discuss.ai.google.dev/t/youtube-rss-feed-endpoint-returns-404-errors/113379),
  [n8n](https://community.n8n.io/t/youtube-rss-feed-endpoint-returns-404-errors/241692), [Feeder](https://feeder.co/help/rss/youtube-feeds/)).
  So a feed that does not answer is never "nothing new": yt-dlp's list of the channel is asked once, else the next video asks again.
- **The YouTube Data API was not used:** it needs a key and a Google project from everybody who installs EditKaro.
- **Is it the very same shot?** The library keeps a fingerprint of every shot's pictures already (SigLIP2). Two copies of one shot
  were compared at one shift in time. Measured on 1,500 unofficial moments and 187 official videos of a real library:

| Mean likeness | Pairs whose film was known | Of two different films |
|---|---|---|
| 0.97 and more | 70 | 0 |
| from 0.965 | more | 2 |

  So 0.97 it is, and at least 3 pictures, each near its place in time, none of them a title card. By eye: the weakest match of each of
  the 29 pairs of videos was the same shot; three began or ended on a title card, which the last rule now leaves out. With our own
  list for "official" 21 pairs stay: 203 moments. It takes 13 seconds for the whole library, on the processor (one multiplication
  of two tables: the card would not save anything).
- **Tried for real, small (a copy of the library, 25 Dec 2026):** the check of 37 titles took 10 to 15 seconds. For the newest film one
  new official video fitted a place, but its page said "not available in your country": it is noted and never offered again. For a
  character with only other channels' copies, TMDB's list had only interviews; one search on YouTube brought the studio's own video of
  him, 2.6 MB, and it stood on the judge's sheet beside the library's three.
- **Which new videos are worth fetching?** Of 12 new official videos of the newest film 11 were adverts: a slogan and writing.
  One word shared with a place is not enough for a title that says nothing else; a character's name is.

## A thought said again in other words (2026-12-24, EK-019 phase 2)

- **A newer model for the meaning of a Hinglish sentence?** None found that is small and better. The one already installed
  (indic-e5-small, 58 MB) was trained on Hindi, Hinglish in Roman letters and English
  ([its page](https://huggingface.co/cidcodes/indic-e5-small)). A smaller one is only a base, not trained to compare sentences
  ([InDIM-small](https://huggingface.co/CobuildX-AI/InDIM-small)). EmbeddingGemma 2 (October 2026, 271 million numbers) is several
  times bigger ([Google](https://ai.google.dev/gemma/docs/embeddinggemma)) and gives no Hinglish result; it was **not**
  downloaded or tested.
- **No published bar** for "the same thought" was found, so it was measured on the owner's last long recording (24 minutes),
  where 15 repeated thoughts had been found by hand:

| Way | Found of the 15 |
|---|---|
| the model alone, its best 60 pairs | 5 |
| the word groups `takes` had already | 6 |
| ... and code's guesses (a short list: 7 offers) | 7 |
| **... and one reading by a helper (23 offers)** | **12** |

- **Are the other offers real?** The final cut of that edit, which the owner has seen, also says 18 of the 23 only once. The
  other 5 are still said twice in it; the helper itself marked one as "not sure".
- **The cost of the reading:** one helper, 3 minutes 24 seconds, about 59,000 tokens with its instructions and thinking (the
  page itself is about 5,300).

- **Why the model alone is not enough:** two sentences about the same subject are close in meaning too, and the subtle
  repeats share no word. A reader sees at once that a thought came twice.
- **Decided:** code's guesses with a high bar (few and nearly all real) and one reading of the lines that stay. Everything
  stays an offer.

## When YouTube refuses downloads (2026-12-24, EK-017 phase 1)

- **How much is too much?** The download tool's own pages: a guest gets about 300 videos an hour (about 1,000 page requests),
  a login about 2,000 videos; it advises 5 to 10 seconds between videos
  ([its site notes](https://github.com/yt-dlp/yt-dlp/wiki/Extractors)). So the pace is 6 seconds.
- **YouTube's words for it:** "This content isn't available, try again later" is a limit on the computer or the login, for up
  to an hour. It starts with "Video unavailable", so it must never be read as a gone video.
- **A login file that lives longer:** YouTube changes the login of an open browser tab often. The same notes advise a private
  window: log in, open youtube.com/robots.txt in that tab, export, close the window. They also warn that an account can be
  limited or banned for many downloads, so a login is used only when a video asks for one.
- **Another way to get the videos?** None found: YouTube's own API gives search and details, no video files; no free clips
  service for films was found (23 December 2026).
- **Were good links marked gone in the last search?** Checked on 24 December: all 31 links the library calls gone really are gone,
  private or closed. The loss was in the search itself: a refused link was skipped and never tried again.
- **Decided:** a pace, a rest that stops only YouTube, a line of refused videos tried again at the end, the login per video.
- **Measured with a real search** (24 December, 12 places on the internet, an empty copy of the library): 154 YouTube videos in
  65 minutes without a login, the smallest gap 6.0 seconds, no refusal. The search before the pace was refused from its 5th
  place on. A video took 24.6 seconds (6.4 to fetch, 18.2 to look through its pictures), the estimate said 25.1. The
  whole search took 65 minutes instead of the 20 it said, because the empty copy fetched 122 videos again that the real
  library has on disk; 32 were really new (36 expected).

## Fewer downloads for the same clips (2026-12-24, EK-017 phase 2)

- **When may a place stop?** The rules were played over the search of the last edit: 87 places with videos of their own, 270 such
  videos, 13 clips chosen by the judge from them.

  | Rule | Videos | Chosen clips no longer fetched |
  |---|---|---|
  | every video, as before | 270 | 0 |
  | stop at the first clear match, at least one of its own | 190 | 2 |
  | and a scene known by its title fetched alone | 140 | 4, mostly the same scene in another upload |

- With the pools of people and films that makes about 283 videos instead of 413 for the 131 places: 2.2 a place.
- **Decided:** both rules, each with its own switch, and every video again for a place he asks to search again.
- **Downloads beside the pictures:** most of a video's time is the graphics card looking through its pictures (18 of 25 seconds). A
  download needs the network, not the card, so the next one runs meanwhile. Tested with
  made-up downloads only: the real check (24 December) met a YouTube that wanted a login, so the time saved is still to be
  measured on the next real search.

## Putting a talk in order by topic (2026-12-24, EK-021)

- **How editors do it:** a "paper edit": the transcript is read, the good lines are sorted by subject, and the story is laid out on
  paper before anything is cut ([one editor's way](https://blog.frame.io/2023/10/16/premiere-pro-text-based-editing/),
  [a guide with a template](https://rev.com/blog/how-to-edit-videos-using-transcription)). Our offer is that paper: a short list first, the
  cut after his yes.
- **Who names the topics, a small model or a reader?** Grouping sentences by closeness in meaning is a good cheap baseline, and big
  language models do better on spoken text, with mistakes left
  ([a comparison](https://www.mdpi.com/2076-3417/15/19/10849), [grouping by meaning](https://arxiv.org/abs/2407.12028)). Nothing was
  found on moving a later thought back to its topic. Our own test for "the same thought" (above) says the same: the small model alone
  found 5 of 15. So the reader, which reads every line anyway, names the topics; code does the rest.
- **Tested on the last long recording** (24 minutes, three later parts, ordered by hand on 22 December): one helper, 2 minutes 16
  seconds, about 56,000 tokens with its instructions. Its order agrees 95.5 % with the one made by hand (two lines picked at random play in the
  same order in both; the recorded order: 92.2 %). It brought the same later thoughts to their topics and put the parts recorded after
  the goodbye in nearly the same places. What it needed: to be asked for the playing order too, or the film's ending came in the middle.
- **The decisions go along:** the edit's 74 take decisions and 43 other cuts moved with 23 pieces: the same 3,540 words stayed.

## Making a talk shorter without losing its points (2026-12-25, EK-027)

- **Who does the sums?** A language model alone misses the length: in one study its shortened talks were off by up to 73 percentage points,
  and by 1 to 3 when it only weighed the pieces and plain code chose them ([the study](https://arxiv.org/abs/2507.15202)). A
  second one also picks by weight and length ([picking under a limit](https://arxiv.org/abs/2510.08458)), and a third shows that
  models keep to a length only after correcting themselves ([length control](https://arxiv.org/abs/2501.00233)). So here: a helper weighs,
  code adds up, the order he talked in stays.
- **What goes wrong:** a line that points at something that is gone ("that's why", "the second reason"). So Claude reads the
  words on both sides of every join before he sees the list.
- **Who decides?** In the same study editors wanted to see how important each piece is, and to have the last word. So: a list with a
  reason and a length per row, and his yes.
- **Every length is a real cut.** Adding up seconds is wrong by the pauses that close up around a removed part. The whole cut is built
  in memory for each row instead (0.1 to 0.3 seconds each).
- **Tried on his last long review** (a copy, 16:17 with its hook): for 12 minutes a list of 10 parts, 12:07. For 10 minutes the honest
  answer was 11:06, and 9:42 with two real points gone.

## The blur only after a yes, and only where he is seen (2026-12-25, EK-022 phase 1)

- **What it saves, worked out on three real edits** (his recordings, 4K 60 fps):

  | Edit | He talks | Blurred now | New | All of it, as before |
  |---|---|---|---|---|
  | a 16-minute review | 17.2 min | 11.7 min in 135 parts | about 87 min | about 114 min |
  | a 6-minute list | 6.4 min | 4.9 min in 58 parts | about 38 min | about 45 min |
  | the same list, another edit | 6.2 min | 4.5 min in 58 parts | about 35 min | about 44 min |

  In the review he is seen for only 9.0 minutes. The rest of the 11.7 is the half second kept on each side of every clip, so a
  clip can be moved a little in Resolve without the room turning sharp. Many short clips make many edges.
- **His clips stay in one piece in Resolve.** The parts that are not blurred are packed into the same copy, with the same encoder, so
  the parts are joined without a second encoding. A part without the model takes 0.017 seconds a picture instead of 0.10-0.13.
- **The copy was sometimes one picture ahead of his voice, since 1.1.5.** A phone's pictures don't come at exactly 60 a
  second. The copy was read from the second a stretch starts; when a picture was stamped a hair before that second, it was
  skipped, and the whole stretch played one picture (17 ms) early. Now every stretch is read half a picture earlier and laid out by the
  recording's own clock. Checked on the real recording at 6 places: the old way one picture off at several, the new way at
  none. Copies made before stay as they are.
- **The hardest moment, for the AFTER picture:** of 12 moments spread over what the edit shows of him, and his gestures, the one where the
  model is least sure along his outline. It found real weak spots: faint cuts in a raised forearm, and a piece of his dark hair gone soft in
  front of a dark frame on the wall. Looked at with and without the learned wall at both moments: the wall step makes these cuts, not the
  model (it takes away 1.5 and 1.8 % of his outline; most of it is wall between his neck and the ornaments, rightly, but his hair and arm lose
  a little too). So a better model alone does not mend it: phase 2 has to look at the wall step as well.
- **The minutes said against the minutes taken,** on two 50-second pieces of the review (copies, 9 and 10 parts):

  | Piece | Said by `--offer` | Taken |
  |---|---|---|
  | 32 s of him, 23 s hidden | 4 min 50 s | 4 min 28 s (8 % less) |
  | 28 s of him, 26 s hidden | 3 min 53 s | 4 min 12 s (8 % more) |

  The speed is measured while the offer blurs its 3 seconds, and it moves: 0.128 seconds a picture in the first, 0.098 in the second (other
  work was running on the computer). After the first piece the time for the start, a new part and a packed picture was corrected. A whole
  video has not been timed yet. The offer itself took 2 min 34 s and 2 min 9 s.
- **What a small change costs:** one full-screen clip taken away: 19 seconds, only the part under it was made. One scene named to stay
  sharp: 18 seconds. Nothing changed: under a second.
- **By hand in Resolve** (its installed manual, version 21, read on 25 December 2026): "Defocus Background" needs a mask and keeps the white
  part sharp; Magic Mask is marked Studio only, Power Windows with the tracker are not. Not tried in the free version yet.

## A better outline for the blur, and what the graphics card does in it (2026-12-25, EK-022 phase 2)

**The model.** Three were tried on 10-second pieces of his recordings (RTX 3050 laptop, 4 GB): today's (Robust Video Matting), MatAnyone-E
(ICLR 2027) and SAM2Matting (ECCV 2026). MatAnyone-E won: today's lost his raised hand and arm in front of the black backpack and
kept the backpack instead; the winner's outline is also 2 to 4 times calmer. SAM2Matting was as good and 2.5 times slower.
- It runs as three ONNX files (109 MB) at 1280 x 720 on the onnxruntime EditKaro already has; at 1920 x 1080 hair and fingers looked the
  same and it took twice as long. PyTorch (3.3 GB) was only needed to make the files, and is not needed to run them.
- **It may only be used non-commercially** (S-Lab License 1.0). `editkaro/matanyone.py` is our own code: it knows only what goes into the three graphs
  and what comes out. At first it was off by default and never downloaded. **Changed the same day, the owner's decision** ("I want you to do that", about having the better
  model on GitHub): the switch is on for everybody. The licence, read again on 25 December 2026, allows "redistribution and use for non-commercial purpose in source and
  binary forms, with or without modification", with the licence beside it. So the three files wait on EditKaro's own release page (`blur-model-1`) with that
  licence, never in the repo (109 MB would stay in its history for good, and the repo itself is MIT), and `blur --get-model` says the terms
  and fetches them only after a yes (`--agree`). Each file is checked by its SHA-256.
- Its memory keeps the first picture for the whole recording. So it starts at one good moment (of up to 120 looked at, the one with the least
  room in the outline), and every stretch starts again from there.

**The small cuts in his hair and arm came from the wall step, not from a model.** Until now whatever matched the learned wall within 31 pixels of
the edge was cut away, also where the model was sure. Now the wall only decides where the model itself is unsure (under 0.6 fully, from 0.9 up
never). Pixels of him lost, and of the room kept, per picture (the average; "him" and "the room" = where two other good models agree):

| | hands | both arms up | hair | neck | moment 1 | moment 2 |
|---|---|---|---|---|---|---|
| today's model, before: him lost | 10,122 | 3,217 | 792 | 3,080 | 2,216 | 5,540 |
| today's model, now: him lost | 7,274 | 428 | 200 | 513 | 271 | 78 |
| the better model, before: him lost | 3,364 | 3,497 | 765 | 3,378 | 2,392 | 5,738 |
| the better model, now: him lost | 138 | 74 | 0 | 346 | 0 | 0 |

What it costs: with today's model a sliver of the ornament by his neck can stay sharp (0 to 146 pixels a picture there), and the backpack it
takes for him stays as before or a little more (109,084 instead of 93,290 with both arms up). The better model keeps 0 to 348.

**A hand that comes in from the side.** Found by the check before the long run (below): the better model did not know a hand that was not joined to the
rest of him, and blurred it for about 10 pictures (a sixth of a second). Now a look at every picture (1 to 4 ms, on the processor) asks: is there something of the colour of
skin outside the outline that is not the learned wall? Only then today's model looks too, and what it is sure of is shown to the better one
once. At the two places found: 114,296 pixels left out before, 3,726 after; 80,631 before, 0 after. Without the skin rule it also took the
backpack and the arm of the chair for him (21,920 pixels a picture), so a dark sleeve that is alone in the picture is not given back.

**Tried and left out: his black watch in front of the black backpack.** The idea was to add small patches today's model is sure of when they touch
his arm. In 480 pictures that gave 12 patches of him and 162 of the room.

**Found another way (EK-031, 26 December 2026, `wrist.py`).** Not a model's opinion now but the learned empty room: what lies beside the outline and is not in the
room there, at a wrist the hand finder sees. Tried on 21 pieces of two recordings, 1,367 looks (every second picture), with both outline models:

| | put back | of that his | of that the room |
|---|---|---|---|
| the better model, his last review (20 pieces with raised hands) | 0 | | |
| the better model, black bag behind him (10 s) | 6 | 6 (the watch face) | 0 |
| today's model, all 21 pieces | 3 | 3 (watch, shirt, sleeve) | 0 |

- What had to be ruled out, each seen in a trial picture: the arm's shadow (the same colours, 0.6 to 0.76 of the light; a watch 0.12 or 2.7), a thin line of
  wall along the arm (a watch is at least 14 pixels deep), something hanging behind him that had moved a little, and black before black, where nobody can tell.
- The hand finder's direction of the forearm is off by up to 40 degrees when the hand is bent, so a circle around the wrist, not the narrow oval first planned.
- The hand is not found in every picture: a watch found once is followed for up to 12 looks (0.4 s).
- The time: 5 to 10 ms a look beside the model's 80 (nearly always nothing is found and the hand finder isn't asked). Whole runs of 420 and 192 pictures, four with
  and four without: 2 to 3 % longer.
- One look is left as it was: a lit watch face in front of the wall, 1/30 of a second. Making the rule looser for it let the room in.

**He leaves the picture and comes back** (a made-up clip from his own pictures: he slides out, 4 seconds of empty room, he slides in; then cuts):
nothing of the empty room is kept, he is whole again 0.1 seconds after he comes in. If the better model sees no one for a second, today's model
looks at the same picture; if he is there, that stretch is made by today's.

**What runs on the graphics card, measured** (4K 60 fps, for each picture of the video):

| Step | On the card | On the processor | Used |
|---|---|---|---|
| the model (every second picture) | 40 ms (today's: 32) | 125 (today's) | card |
| reading the recording | 10 | not measured again | card |
| the outline finished, the room blurred, alone | 28 (OpenCV), 15 (a graph of our own, half precision) | 22, three at once | |
| ... inside the whole run | 71 to 74 for everything | 55 for everything | **processor** |
| the room laid over the picture and packed | 17 | 29 | card (new) |

The outline and the blur are faster alone on the card, but the card is full with the model: the whole run gets slower. (Two models running there at the
same moment also ended the program.) They stay on the processor, written again to need 22 ms a picture instead of 62; the picture moved by half a
step of 255 on average. `python run.py gpu` shows the line with both numbers. On another card this can come out differently.
- Laying the room over the picture on the card is tried once per recording with two pictures and compared with the processor's; the processor
  does it when they differ, or without an NVIDIA card.
- **A trap:** closing one of the better model's graphs while today's model was open on the card ended the whole program at today's next picture
  (DirectML 1.24.4). So all graphs stay open to the end (0.34 GB more), and if the card stops, everything is closed before today's is opened again.

**The time.** On a 2:57 copy of a real edit (two recordings, 1:46 blurred in 29 parts, 1:11 packed as recorded): 9 min 1 s said, 9 min 17 s taken,
of it 100 seconds for the two walls, the start and the comparison of both models. A part costs 0.055 s a picture and half a second more; a packed part
0.014 s a picture. For the 16-minute edit (11.7 minutes blurred, 135 parts, four recordings) that gives about 54 minutes; phase 1 needed 87, and the way
before that 114. Worked out, not timed.

## A real page on screen as proof (2026-12-25, EK-025)

**The law, in short.** India (Copyright Act, section 52: criticism, review, reporting) and the USA (fair use) give no number of words
that is always allowed. What counts: only what the point needs, commented on, with its source. So: one or two sentences, the source
and the date always on screen, a note above 320 letters, never a stop.

**Opening the page.** The browser that came with the moving graphics, without a window and with an empty profile, and its own
honest name. Tried: it opens an encyclopedia, a space agency, two big Indian newspapers, a broadcaster and a film chart; five big
sites answered "no" (401 or 403). A browser that pretends to be somebody else would get in more often. Not taken: that is going around a
wall, and he said "if it's blocked or paywalled, tell me".

**Pictures of the page.** One picture of the whole page took about 20 seconds each on a long page (32,000 lines high). One screen at a time:
0.1 to 0.2 seconds, and sharp at any size. A page can move its words while it scrolls (a header that starts to float), so the
words are measured again at every picture, and one more picture with the browser's own mark is compared by code.

**PDFs.** `pypdfium2` (the PDF reader of Chrome; Apache 2.0 / BSD-3): it gives the pictures and the place of every letter. PyMuPDF
does the same, but its licence (AGPL) does not fit a program people may pass on. It works on one page at a time, so the pages of two
PDFs are never read side by side.

**The moving page** is drawn with OpenCV, not as a kind of the moving graphics' engine (the spec's first idea): the page is a very tall
picture and the camera moves over it, which needs cutting out and resizing 60 times a second, no web page. The marker, the shade and the
strip are all it adds. **Written on the graphics card** (6.6 seconds of clip, everything included): 1080p at 30 pictures a second 4.0 to
4.9 s on the card, 5.2 to 5.6 on the processor; 4K at 60: 24.6 to 26.5 against 34.7 to 41.2. The drawing itself stays on the processor: it is
most of the time, but only seconds a video.

## A game with a small webcam: can it be read, and what is dead air (2026-12-25, EK-028 phase 1)

**Tried on** two pieces of one real stream (1080p, 60 pictures a second, 4 and 5 minutes; a round webcam of 320 pixels at the right edge, his
face about 110 pixels high).

**Do the face and expression models read a face that small?** Yes, when the webcam is cut out and enlarged twice.
- The face was found in every picture looked at. Read as it is in the whole picture, characters of the game are found as well, so only the
  webcam's box is looked at.
- The expression model tells a real grin from talk: four real grins gave 0.88 to 1.00 for happiness. Its false friend is a mouth open on
  "ee": 0.66 to 0.91 for up to half a second. So a laugh counts from 0.95 held for 0.4 s; right after a fail screen 0.80 is enough.
- **Shock is hardly ever seen:** in nine minutes surprise went over 0.55 at eight moments, for one or two looks each (0.76 at most). One was
  real (the second after a fail screen); at the highest he wiped his nose. So surprise alone needs 0.85 for 0.3 s; a shorter, weaker one counts only
  when his head jerks at the same moment, or right after a fail screen.
- The hands are found when they are up beside the face; the webcam shows no more of them.

**What is on the screen.** The words of the game (OpenCV's text finder and RapidOCR, already here) say most: a fail screen, a task, a subtitle. The
game's characters are hardly in the transcript, so without the subtitles a cutscene looks like silence. The same line at four looks or more is a
task that stays on the screen, not speech. What the picture shows (SigLIP 2 with seven kinds: a fight, a ride, a menu, a map, a cutscene, loading, a break screen) is right
about a ride and a menu, and unsure between a fight and a cutscene; it only decides rides, menus and break screens.

**First tries that were wrong:** 8 seconds of silence behind a wall in a gunfight is part of the fight. Now 8 s is enough only on a ride or
walk; everything else needs 12 s, and nothing goes where the pictures look like a fight. And an animated film without a face looks like a game
(75 % of the pictures), so a game without a webcam is only a "maybe".

**Speed:** the look takes 59 s for 4 minutes and 75 s for 5 (the picture model, the words and the expression on the graphics card).

**A crash worth knowing:** the picture model through DirectML, used again in a process that has loaded the sound model (YAMNet) in between,
ends the process every time ("access violation"). The look runs in a process of its own, in the order pictures, sound, face.

**One piece of a link:** yt-dlp's `--download-sections "*62-82"` without forced cuts copies the pictures as they are (no new encoding) and starts on the
nearest full picture before; the sound and picture stay together. ffmpeg reads the piece's own start time, so nothing is shifted.

### His face large, and the game closer (phase 2)
**When.** A strong look is only an offer: Claude sees each as a row of five pictures. On the lively 4 minutes code offered one (after the fail
screen; it is real). On the calm 5 minutes: none. The first version turned down two real laughs there, because lines of the game's characters were
on the screen; see "The game's lines" below.

**A start with the head.** After a fail he turned away first and only then made a face, so the expression alone came 1.5 s late. How far his face
moves from one look to the next (8 a second; over 12 % of its own height, for a quarter of a second) finds the beginning. Two looks within
2.5 s after a fail are one reaction.

**How large.** Four ways compared by eye at two moments: 540 pixels (half the height), the same 1.25 times closer inside the circle, 620 pixels, and 540
over the game only darker, not blurred. Half the height and 1.25 times closer won: his eyes and mouth are clear, and his own coloured ring falls
away for a clean white edge. 620 is softer and shows no more. Over a sharp game the eye doesn't know where to look; blurred and a quarter
darker, it does. The size is a setting, for the owner's own eye.

**On which track.** His face with soft edges needs a see-through picture, so it is one on V5 (as the effects are), and the blurred game lies on V2. A
crop in Resolve itself can't make a circle from a script.

**The game's lines** are read 4 times a second around each reaction and each closer picture: the look every 2 seconds (enough for the cut) can miss
a short line. The first version kept his face small while a line was on the screen. In a story game that is nearly always, so most real laughs
stayed small. Now the letters are cut out of the recording (what is brighter than its surroundings and as thin as a letter, inside the box the text
model found) and laid sharp, with a soft dark edge, on the blurred game under his face. The line stands at 88 % of the height, his face ends at 78 %.

**A line of one or two words** ("Sita?") was skipped at first, because a game's own signs are that short too. It counts when it stands exactly where, and
is as big as, at least three longer lines of the same recording.

**The last check** (8 minutes nobody had built on: a hospital, a chase, a motel). His reactions were written down by eye first, two looks a second: 4 strong
ones, 2 small ones. Code offered 6: all 4 strong ones and 2 wrong ones (his hands at his face, pointing while he talks), both turned down when
looked at. The 2 small smiles were missed. The check also found the two faults above (his face hid two short lines, a closer
picture cut one off); they were corrected afterwards, so for them this piece is no longer an honest test. And it called 8 seconds of a chase a
quiet ride: the look by eye kept them.

## A whole stream becomes a video, and how a face gets large (2026-12-25, EK-030)
**What edited gaming videos do** was measured, because written guides hardly say it: [knowledge/gaming.md](knowledge/gaming.md) (eight videos, and one stream with
the video made from it). A model that watches a video called nearly every movement of the face "instant"; code that looks at every picture found
three kinds. So: measure movements, don't ask a model for them.

**Finding the good parts.** Studies of stream highlights use the chat's speed, the voice and the webcam ([moments from the
chat](https://www.microsoft.com/en-us/research/uploads/prod/2020/02/icde20lightor.pdf), [chat, webcam and game](https://etheses.whiterose.ac.uk/id/eprint/32406/));
the chat of a finished stream can't be fetched. Loudness alone tells kept from dropped 70 % of the time, words 53 %, so code only points and
helpers that read the whole stream choose.

**Checked on the pair** (a stream of 2 h 26 min, its video of 16 minutes, 25 Dec 2026). The helpers had only its words and what code heard, no pictures:
- Their strength for each half minute tells kept from dropped 0.79 of the time (1.0 = always, 0.5 = a coin), loudness 0.73 there.
- Of what EditKaro chose, the professional used 79 % (by chance: 24 %). Both use one game's story, and end at the same landing, 40 seconds apart.
- The professional shows short bits of many scenes (about half of each), EditKaro longer ones of fewer. After this the readers were told to mark more
  that can go inside a scene.

**The quick look** (`streamscan.py`): 2 h 34 min of 1080p at 60 pictures a second in about 6 minutes: small grey pictures from the
processor, one larger picture every 4 seconds from the graphics card, side by side; his face twice a second, read on the card in 3 minutes. The careful look of EK-028 (a quarter
of the length) then runs only on the chosen parts.

**Writing down the words faster?** (26 Dec 2026) They take the longest: 1 h 44 min for 2 h 34 min of stream. The speech model hears each short piece on its own;
faster-whisper can also hear several at once. Tried on ten minutes of his stream, same model, same settings: 144 s instead of 340 s with four at once,
slower again with eight (the 4 GB card is full). But 348 words instead of 440, and what was missing were real sentences the slow way was sure of. Not
taken: "never lose what he said" comes before speed. Later the same day another way was found: the next part.

**The moving picture.** DaVinci Resolve's scripts still can't set a moving zoom on the Edit page (its manual, version 21.2.1), so the moved stretch is drawn into a
clip of its own: about 1.5 s of work for a second of it. In the recording's own colours (YUV): through RGB the shade can change by a step where the clip begins.

## What makes a gaming video funny (2026-12-26, EK-040)
**Written guides sell "meme packs" and say nothing about when to use one,** so the channels themselves were the source: eight popular Hindi gaming
videos (0.9 to 13 million views), watched second by second by helpers, with every added thing written down. YouTube also shows which seconds viewers
replay most. The numbers and the rules are in [knowledge/gaming.md](knowledge/gaming.md), "The fun". Three things surprised:
- Two of the eight add nothing, and one of them is the most watched. The rule "is this second funny already?" comes from there.
- The most replayed seconds are often **silences**: all sound gone after a fail, the face large.
- A meme works when it **says again what the player just said**, not when it is only a funny picture.

**The video waits for a meme.** A meme with its own words would cover his. The studied videos stop the game for it, and so does EditKaro: a "stop" is put in
where the finished video and the Resolve files are built, as the TV beep after the opening is. The edit's own times never change, so captions, B-roll and
his changes stay where they are.

**Drawn with what is there.** A joke, a popping word or an emoji is drawn with Pillow and OpenCV, which EditKaro has anyway. The browser engine that makes the moving
graphics is not needed for them, so the fun also works when Node.js is not installed.

**The shelf is a file with links, not a download pack.** Each meme is fetched from where it was found, looked at and listened to once, and its source is
written down. Left out on purpose: religion, caste, politics, tragedies, anything sexual, anybody under 18, clips with another channel's sign on them.

## The words of a long stream: two listens (2026-12-26, EK-034)
**The idea.** Of 2 h 34 min of stream about 20 minutes reach the video. Only those need every word. For choosing them, words that are good enough will do.

**Measured** on ten minutes with much talk and ten loud minutes with game voices, on a 4 GB laptop card with other work beside it. "Lost": a sentence today's way is
sure of, of which less than half was heard. Today's way isn't the truth either: in noise it makes up sentences, and they count as lost here.

| Ten minutes of | today's careful way | quick, one hearing | quick, what was jumped over heard once more (taken) | quick, several at once |
|---|---|---|---|---|
| much talk (138 sure sentences) | 489 s, 1,151 words | 86 s, 1,072 words, 29 lost | 182 s, 1,130 words, 23 lost | 22 to 25 s, 62 to 111 lost |
| loud, with game voices (102) | 603 s, 856 words | 83 s, 592 words, 39 lost | 145 s, 640 words, 35 lost | not tried |
- **The model:** a turbo-size Hinglish model from the maker of today's large one ([the converted copy](https://huggingface.co/abhayhadez/anchor-hinglish-apex-ct2),
  Apache 2.0, 0.8 GB; [the original](https://huggingface.co/Oriserve/Whisper-Hindi2Hinglish-Apex)).
- **Full windows.** A Whisper model always hears 30 seconds, full or empty. Pieces of speech joined to windows of up to 28 s (over pauses of up to 3 s) are what
  makes it fast, more than the smaller model.
- **Several at once** is faster still, but loses twice as many sentences: that way writes each window down once and never looks back.
- **What was jumped over is heard once more, alone.** In a long window the model skips a sentence now and then, mostly an English one between Hindi ones.

**The whole stream:** 2 h 34 min, of which 2 h 12 min are no break screen: 31 minutes for the words and 2 for the look before, on a computer that was busy with other
work all the time (the careful way: 1 h 44 min). Then four readers read the first 1 h 36 min from the quick words, without knowing the earlier result. All 13 scenes of the finished
video were found again, 11 of them to 95 % or more, one to 80 %, one to 66 %; none of the ten strongest was missing. Of ten other scenes eight were told as the same event;
two small jokes were missed.

**Look before you listen.** On 12 streams (22 h 28 min) 2 h 25 min have no sound or show a break screen. Found from the sound and YouTube's own preview pictures (one every
10 seconds) in 5 min 16 s for all of them together, with no video fetched. Muted parts are pure silence; a quiet game never is. A screen that stands still with him talking is a menu,
and stays.

**Cleaning the voice first?** 33 pieces from 11 streams: the cleaned sound gave fewer words (1,376 against 1,521) and was better once. So the stream is heard as it is.

## Two recordings of the same moment (2026-12-26, EK-029)

**Lining up by sound.** The usual tools find one shift for a whole file. That is not enough: two recorders run at slightly different
speeds, so a shift that is right at the start is wrong an hour later. Written here with numpy, no new package: 28 pieces of the second
sound are looked for in the first one (how the loudness of ten pitches goes up and down, so a dull or noisy microphone doesn't
matter), the pieces that agree give the shift and the speed, and the sound itself, sample by sample, checks the start, the middle and the end.

| Tried with a real voice (92 seconds, or 15 minutes made of it) | Found |
|---|---|
| 0.4 s, 3.2 s and 90 s apart, 11 minutes apart in 15 minutes | to a tenth of a millisecond, 0.6 to 4 s of work |
| a dull microphone with an echo; noise twice as loud as the voice | to a tenth of a millisecond |
| one clock 0.01 % slower | shift and speed both right, 0.1 ms off at most |
| one clock 0.1 % faster (more than real ones differ) | 2 ms off, a twentieth of a picture |
| noise four times louder than the voice; another voice; no sound | refused, with the reason and one question |

**Who talks.** With a microphone each, the louder one. With one for both, the first try used no new model: the mouth that moves
with the sound is the one that talks. On a real talk that was right only 72 % and 52 % of the time (they sit half turned away, nod,
laugh and move while they listen). The small models made for finding the speaker have free code, but were taught on film scenes
whose terms say nothing clear about videos that earn money, and none says anything about Hindi. So the question is split in two:

- **When does the other one talk?** The two voices say it. A small voice model (WeSpeaker ResNet34-LM, 26 MB, CC BY 4.0, from its makers'
  page, checked by its fingerprint) turns every half second into a voice print, and the prints fall into two groups. It compares voices, not
  words, so the language matters little (tried here on English only).
- **Whose voice is which?** Whose picture moves with that voice, over the whole talk. When that isn't clearly one of the two, one question
  with a picture ("Who talks at 2:15?"), never a guess.

| Tried on a real talk of 5:20, one microphone, two people half turned away | Right |
|---|---|
| only the mouths | guest 72 %, host 52 % |
| the voices, after one answer | guest 99 %, host 100 % of the moments written down by hand (3 minutes 20) |

The faces pointed at the right person there too, but not clearly enough (2.2 to 2.6 times the noise, 3 are needed), so EditKaro asks.
The voice model takes 77 ms for 16 pieces on the graphics card and 419 ms on the processor; looking at both cameras and all voices took 55 s.

**Reading the screen.** The text reader EditKaro already has (for captions in other videos) reads a page once when it changes, not every
picture. What looks like an e-mail address, a phone or card number, a key or a one-time code is blurred; only its first letters are written down.

**Lone facts that decided the rest.** Many screen recorders write pictures at uneven times, and DaVinci Resolve drifts on such files: they are copied
once with an even beat. A view shorter than two seconds reads as a mistake, so three is the aim. A page that just opened is read first,
so his face waits eight seconds there.

## A documentary from a voice alone (2026-12-26, EK-032)

**Old pictures.** Which archives give away their pictures, and let a program ask without a key?

| Archive | What it has | Taken? |
|---|---|---|
| Wikimedia Commons | everything, in a dozen licences | yes: public domain, CC0, CC BY, CC BY-SA. It only hands out a few widths (1280, 1920, 3840); any other is an error |
| The Cleveland Museum of Art | many Indian paintings, CC0, one answer with everything in it | yes |
| The Metropolitan Museum of Art | very large, CC0; its search answers numbers only, one more question for each picture | yes, few questions at a time |
| The Rijksmuseum | very large; open to all without a key since 2025 | only when the others had little |

Tried live with ten places of a made-up plan about old Indian stories: a fitting picture for all ten, from the museums and Commons. For Indian
stories the paintings are better than any stock clip, and they carry a year, so the judge can say "painted about 1,000 years later".

**Where borders of the past come from.** No drawing by hand and no picture from the web: a wrong border in a history video is the mistake viewers
write about. Cliopatria (made by historians for research, CC BY 4.0) has 13,246 shapes of 1,644 states up to 2024, each with the years it
held. Its edges are rough at the coast, so a state is cut at the real coastline. Of two states he may talk about, one can be missing or disputed: then
the map shows the places only.

**Today's map and India.** The usual free world map (Natural Earth, public domain) draws disputed borders as they are held, which cuts India's
north. The same makers have a file for India's point of view: checked with seven places in Jammu and Kashmir, Ladakh and Arunachal Pradesh, all
inside India, none claimed by a neighbour in that file. The program checks them again before every map of today and refuses to draw otherwise.
India's law: publishing a map of India that doesn't match the Survey of India's can be punished (Criminal Law Amendment Act 1961, section 2, as
changed in 1990; read 26 Dec 2026).

**Drawn by a browser or by Python?** The plan was a browser page, like the other moving graphics. A map has up to 100,000 points and is seen
for ten seconds: in the browser each picture of it is a photo of the page. Drawn in Python once, larger than the picture, and only moved
and blended after that, a frame takes 0.02 to 0.05 seconds at 1080p. Also no Node.js needed.

**Size.** The map files are 88 MB to fetch, once, and 45 MB packed. They are fetched only when a video has its first map, never at the install.

**A voice without a picture.** Every later step (the cut, Resolve, the export) wants a video. Teaching all of them "there is none" would touch
dozens of places. So the voice is laid, sample for sample, under a plain dark video of the same length, and only the steps that look for a face are told.

## Unclear words: which ones to ask about (2026-12-26, EK-033)
**The model's own doubt is a weak sign.** For every word it says how sure it is. A study of nine speech models
([arXiv 2503.15124](https://arxiv.org/html/2503.15124v1)) found for Whisper: of the words it doubted, about half were really wrong, and only about half of the
wrong ones were doubted. Marking them did not help 36 people to correct faster, and 10 of them found it irritating. So: never show all doubted words, ask
little, and always play the sound. It also writes with confidence where nobody speaks ([arXiv 2501.11378](https://arxiv.org/html/2501.11378v1)).

**When is a recording hard to hear?** Measured on what is here (the share of words with a doubt under 0.45 that the viewer hears):

| Recording | Doubted words |
|---|---|
| talking videos with a clear voice | 2.1 to 3.9 of 100 |
| two videos made from a live stream with a loud game | 16.4 and 17.1 of 100 |

The line is 8: below it nothing is asked. Two more things were seen there: small words ("hai", "to") are most of the doubted ones and change little, and the first
word after a pause is doubted in 36 of 100 cases (others: 15) though it is mostly right. Neither counts. What is left of the 10-minute stream video: 31 places,
8 of them in lines the game writes on the screen itself. The other 23 are ranked by where a viewer meets the word; the first 8 are asked.

**Does a second model help?** The idea: where two models hear the same, nobody needs to be asked. Tried on those 31 places (182 seconds of sound, each
line heard from 5 seconds before, one fixed reading):

| Second model | The same | Something else | Nothing |
|---|---|---|---|
| Apex, the small Hinglish one EditKaro has for streams ([its page](https://huggingface.co/abhayhadez/anchor-hinglish-apex-ct2), Apache 2.0, 0.8 GB) | 5 | 9 | 17 |

One in six, and the plan said: under one in three, don't use it. The places left over are the really hard ones (a shout, the game on top), and there a second
model is lost too. So the ranking alone chooses. `--listen` still does it: what it hears becomes a guess on the page.
- On the processor it took 24 to 285 seconds a place on a busy computer. On the graphics card it was not measured.
- With the model's usual retries (it reads a hard place again and again, a little more at random each time) one noisy place took over five minutes and gave
  another answer each time: one fixed reading instead.
- In pure noise it writes a loop in Hindi letters ("जाज जाज जाज"). It is a model that writes English letters, so that means "nothing heard".
- Looked at and not taken: [capsbro](https://huggingface.co/nikh360pro/capsbro-hinglish-ct2) (Apache 2.0, 1.6 GB more to download for the same idea).
  No study was found that measures two models against each other for Hindi mixed with English.

**A correction must reach everything.** The plans point at words ("say": "phir Chatayo ne"), so a corrected word keeps what was heard before (`"was"`), and a plan
that still says the old word finds its place. An everyday word is never replaced by itself, not even by a name he corrected ("call" for a Cal): the list of
everyday words is `data/ordinary_words.txt`.

## Every make of graphics card (2026-12-26, EK-038)
Tried on a laptop with two chips: an RTX 3050 and the small AMD Radeon inside its Ryzen 5 5600H. Everything below is the small one against the processor, one
right after the other, on a computer that was busy all the time: read the numbers as "about".

**Which way to run the models.** DirectML stays. Microsoft says it "continues to be supported" and puts new work into Windows ML
([its page](https://learn.microsoft.com/windows/ai/directml), [Windows ML](https://learn.microsoft.com/windows/ai/new-windows-ml/overview)). Windows ML would need another
package and another way to choose a chip; DirectML is already here for the blur and runs on every make with DirectX 12. A chip is chosen by its number, and the number is
found by its maker (`get_ep_devices` in onnxruntime, else Windows' own order): on this laptop number 0 is the small chip, on another one it is not.

| Model | Processor | Small AMD chip | |
|---|---|---|---|
| you apart from the room | 966 ms | 284 ms | card |
| what a picture shows (the full model there, the small one here) | 1,198 ms | 542 ms | card |
| words on a picture | 1,180 ms | 560 ms | card, the same words |
| whose voice it is | 864 ms | 158 ms | card |
| laughs, claps and music | 1,494 ms | 991 ms | card |
| your expression | 297 ms | 208 ms | card |
| where your hands are | 149 to 178 ms | 122 to 136 ms | on the edge: once yes, once no |
| the shape of your hands | 104 ms | 97 ms | processor |
| the voice cleaned | 2,860 ms | 3,830 ms | processor |
| the better outline model | - | 884 ms a picture, 39 s to open | too slow (0.3 s is the limit) |

- **The text reader has a setting for the chip's number, but hands it on in a form onnxruntime refuses,** and then goes on with the processor without a word. Only the
  trial's time showed it. The number is now put in where it asks for it.
- **A crash in one program.** A model tried on the chip while another one worked there ended Python without a message. So the first trial of a model runs in a program of its own.

**Writing a video.** Every encoder was asked for the same clip at several quality steps and compared with the processor's (SSIM, file size, time).

| 120 pictures in 4K | Processor | Small AMD chip |
|---|---|---|
| a saved video | 17.2 s | 4.7 s |
| the upload video | 15.3 s | 5.6 s |
| the blurred copy | 17.4 s | 5.8 s |
| small videos | 7.2 s | 4.1 s |
| a saved video in 1080p | 8.2 s | 7.1 s: not enough, stays on the processor |

- **A fixed quality step (`-rc cqp`) is the one that works.** The encoder's own "quality at most this many bits" way with its look-ahead took 33 s and came out worse (SSIM
  0.942 against 0.977). A key picture every 250 instead of every 30 makes the files 8 % smaller.
- On drawn, noisy pictures its files came out 1.6 to 1.7 times as big: then the processor writes. That is why it is tried on a real recording.

**Reading a video.** Plain reading on the chip copies every picture over and gains nothing (4K 60 fps: 8.1 s both ways). Left on the chip, with only the wanted pictures copied:
3.7 s, the same pictures bit for bit. 1080p is no faster either way.

**Intel** is asked the way ffmpeg's page says ([QSV](https://ffmpeg.org/ffmpeg-codecs.html#QSV-Encoders): `global_quality` alone is its "intelligent constant quality"); nobody here has one.
**Linux:** reading through [VAAPI](https://ffmpeg.org/ffmpeg.html#Advanced-Video-options). Its VAAPI encoders take only pictures that are already on the chip, so each of the jobs
that write would need another step in its picture filters, and nobody here could run it: not built. Intel's and AMD's own encoders take ordinary pictures there too and are tried.

### How the words are heard on other cards
The speech engine EditKaro uses knows NVIDIA cards only. ffmpeg 8 and later has another one inside, [whisper.cpp](https://github.com/ggml-org/whisper.cpp), which runs on any make through
Vulkan. It does run on the AMD chip. The exam: three minutes of a real Hinglish recording, the same speech model (large-v3-turbo) on both, compared word by word (by sound) with the words of
the big Hinglish model.

| | The processor, as today | whisper.cpp on the AMD chip |
|---|---|---|
| words heard, of 607 | 595 | 233 |
| words wrong (another spelling counts too) | 18.5 % | 78.6 % |
| the start of a word: the middle case, and what 9 of 10 stay under | 0.02 s, 0.10 s | 0.16 s, 7.6 s |
| time for the three minutes | 6 min 21 s | 7 min 04 s |

- **It fails every part of the exam:** at most 1 word in 100 more wrong, at least 1.5 times as fast, no start more than 0.2 s off. So the words stay with the processor, and nothing is downloaded.
- **It is the way of hearing, not only the chip.** The first minute the same way without the chip: 132 of 225 words heard (59 % wrong; today's way 18 %). ffmpeg's filter takes the first
  guess for every word, can't be told that the video is Hinglish, and doesn't hear a skipped sentence again, as EditKaro does. Whole sentences go missing in a full 30 seconds.
- **Taking only its words and timing them ourselves** (the plan's second try) doesn't help when the words are missing.
- **What could change it:** whisper.cpp itself, called by us, with several guesses and a prompt. It has no ready Windows build with Vulkan from its makers
  ([releases](https://github.com/ggml-org/whisper.cpp/releases)), so EditKaro would have to build and check its own. On this small chip one 30-second window took 45 to 55 seconds, so it could
  only pay off on a real graphics card.

## Two recordings at once, when one comes in parts (2026-12-26, EK-036)

**Looked for again before building:** a ready library that lines up many files of two devices. There is one new small one for whole files (one shift
for each, no pauses, no check at the end of a file), a method for many cameras of one event that needs every file to overlap with most others, and
video editors do it file by file and leave what they can't place at the end of the timeline. None of those looked at finds a pause inside a file or
asks when it is not sure. So: no new package, the search of EK-029, and the bookkeeping around it written here (`lineup.py`).

**How it works.** About 100 windows of every file are looked for in every file of the other side, closer together near its start and its end. Windows
that agree lie on a line: one line, both ran on; two lines one after another, one was paused in between, and which one the difference tells. Every
stretch is then checked to the sample at its start, middle and end, and over its whole length: at least 60 % of the seconds with talk must sound the same.

| Tried with a real voice (92 seconds, another echo, noise 15 dB under the voice) | Found |
|---|---|
| how alike the right place is, and a wrong one | 0.94 to 0.97 (with loud noise 0.4 to 0.7); a wrong one 0.0, one in a hundred up to 0.6 for 3 seconds |
| the sample in 2 camera files and 3 screen files, 12 dB softer, dull, its clock 0.02 % off | every stretch within 3.3 ms at its start and end |
| one pause of 7 s, of 0.6 s, three pauses, on either side | every part to a tenth of a millisecond; the place within 0.04 s, in a silence known to 2 s |
| 14 s in common | lined up |
| 9 s in common, another part of the same talk | not lined up, asked about |

**Lone facts that decided the rest.**
- Three seconds of a wrong place can sound alike by chance, so no short match counts by itself: a stretch needs 12 s of sound that agrees. Only at a
  file's edge, where the neighbour already tells the place, 2.5 s are enough, with the sound itself as the proof at two or more moments.
- A window that lies over a pause fits a little on both lines and pulls the place away from where it is: the search goes from the start of the last
  window before to the end of the first one after.
- Where music or noise lies over the pause neither line fits. Then no place is taken, a moment just before or after it is asked for.
- When the camera was the one paused, the screen's stretch runs over the whole unsure bit: a word said there is heard once, and never lost.

## Stream videos made for entertainment (2026-12-27, EK-041)
**Watching with a free model.** Google's Gemini watches a public YouTube video by its link, with sound, and writes down what the editor added. 24 videos (4.3 hours) took a few minutes, five at a time. The newest models
answered "busy" all day; an older small one (`gemini-3-flash-preview`) answers in 30 to 90 seconds. Checked against pictures in three videos: 35 of 39 things were there as written (18 of 18, 9 of 10, 8 of 11), up to a second and a half late. The four wrong ones: two that were not there, two described wrongly. Good enough to count kinds of moments, never to copy one detail. It names sounds without words badly (a
metal pipe became a boxing bell), so a sound without words keeps the title its page gives it. For a video that doesn't exist it invents a list: the length is asked from YouTube first.

**No creator gives his own pack away,** and what is sold as a "meme pack" sits behind link shorteners or installers. So single files from open lists, one every few seconds, each looked at before it is used.

**Music.** The free video libraries forbid automatic downloads or want an account. One composer's catalogue is open, sorted by mood, and free to use when his line is in the description (CC BY 4.0): 59 pieces in 9 moods.
Levels: guides say 18 to 24 dB under a voice. That is a quiet bed, and he asked for the opposite. The first try (the loudest part 12 dB under his words) was measured in a finished video: 15 to 16 dB under on average, still quiet. Now the loudest part lies 9 dB under his words and 3 dB in his pauses: 11 to 15 dB under on average. The loudness is taken from the stretch that plays (a piece that grows starts 15 dB softer than its loudest part).

**A saved chat** comes with yt-dlp as a subtitle file (`live_chat`). His old streams have none or one message: the replay was off. So a comment on screen can also be one he read out, and nothing else.

**The looks** are drawn over the finished picture, 60 frames a second in full HD: 8 seconds for a look of 4 seconds with OpenCV's 8-bit operations (40 seconds with plain number arrays).

## What people laugh about now (2026-12-29, EK-045)
**Where it can be read.** Looked at again on 29 December: the official interface for search trends still takes only invited testers and leaves out the list of the day; the public list of the day's searches in India has news, cricket and politics,
hardly a joke, so only its lines about games are used. A video's top 150 comments come in 6 to 8 seconds without a login.

**What viewers write, measured:** 3,583 comments under 26 new videos of ten gaming channels. Counting words that several people wrote gives mostly requests ("next part", "please reply"). Two things help: the same count under ten older videos (2,700 phrases people
always write, left out), and the rule that at least two channels' viewers must write it. What is left is about twenty lines, four or five of them jokes. So comments are a second place for something, seldom the first; the best-liked short ones show how people joke now.

**What editors use, measured:** the picture-and-sound AI needed 30 seconds to 3 minutes for most videos of 6 to 40 minutes, 6 to 7 minutes for two (it was busy and was asked again). So videos over 35 minutes are left out, and the first look took about half an hour, beside other work. Its words are mostly right, the names it gives often not.

**Does the page really say so?** 35 pages an earlier helper had named, for 18 things: 34 opened for a program, 32 say their own day, and every day it had written was right (one was the day of a change, not of the first print). Does the page name the thing? Seen on 35 of 41 right pairs of
thing and page (the others are Hindi pages that call it something else), and on 6 % of the wrong ones. So one of a thing's pages has to name it, not each.

**The cost.** The helper before this one searched freely: 197 pages, 320,000 tokens. Now it gets what code saw, may open 14 pages, and stops when it has enough.

## Can a model say which joke is funny? (2026-12-29, EK-045)
**Only fairly well.** A study of 2026 gave five large models ten written jokes for the same moment and compared their choice with the one people had liked best: right in 13 to 18 of 100 cases, blind guessing gives 10 (arxiv.org/html/2604.08757v1). They
agree with each other more than with people, and they like what stands early in the list. Other work says the same about the order: mix it, or show every order. Nobody was found who measured whether three ideas and a judge make a video funnier.

**So what is it good for?** For what is easier than "the funniest of ten good ones": to throw out a joke that says the obvious once more, explains itself or doesn't belong to the moment. That is all the judge is used for:
- each idea is judged by itself first, "none" is an answer like any other, and it isn't told how many should stay;
- the order is mixed by code, and evenly: among every three moments each of the writer's ideas stands once in every place. One letter taken nearly every time is told as a habit;
- it doesn't know the writer, nor which idea came first, nor what the owner likes. Two models of the same family share their taste, so a "yes" of the judge is weak; its "no" is worth more;
- the owner and the real viewers decide. What he praises or refuses is kept in his words.

**What it costs, measured.** 18 moments with 54 ideas: 46,939 tokens in one helper, everything counted (its fixed start too), and 34 seconds. The input was 15,000 letters and four picture pages of 1008 x 1550, drawn in 8 seconds. The eight finished stream videos have
28 to 46 written jokes and titles, 37 on average: about twice that input, but the fixed start only once, so about 60,000 tokens for a video (counted, not measured). Writing two more ideas for each joke is about 3,000 to 5,000 more.

**The first check, with a copy of a finished video.** Nine moments had one idea of the finished video among two weak ones made up for the check, nine had only weak ones. The judge took the video's own joke nine times of nine (the two the owner had praised by name among them),
and said "none" nine times of nine. That is less than it sounds: the weak ones were weak on purpose, and the same kind of model wrote the good ones, the weak ones and the judgement. It shows that the judge throws out what only says the obvious, not that it knows what people laugh at.

## Is it funny? Three strangers, and a mark that code adds up (2027-01-01, EK-053)
**What went wrong.** The critic gave a stream's video 9.8 of 10, and its owner found it weak. The critic had done its job: it looks for mistakes, and there were hardly any. The one stranger beside it gave 7.5 and called nearly every joke fitting.
Looking at what that stranger had read showed why: behind every clip stood the editor's own reason for it, and the reader's marks ("the joke lands here"). It was the same fault as with the joke judge on 31 December 2026: with the writer's explanation it kept 27 jokes of 27.

**What others measured** (read on 1 January 2027):
- A model's marks differ from people's in a steady way, so a bare "7 of 10" says little; comparing and correcting against people's own verdicts helps ([arXiv 2508.12792](https://arxiv.org/abs/2508.12792)).
- Small judgements with reasons, put together by a formula, give a stable order, where one funniness mark does not. Agreement with people stays moderate (alpha 0.41 to 0.43) ([arXiv 2604.19786](https://arxiv.org/abs/2604.19786)).
- The wording of the question swings a judge between letting everything pass and nothing. Asking first what speaks against a joke, then what speaks for it, steadies it ([AACL 2026, long 126](https://aclanthology.org/2026.aacl-long.126/)).
- Models like what is new and clever; people laugh at what they know from themselves. And models give weak answers, which people find not funny at all, too good a mark ([arXiv 2511.09133](https://arxiv.org/abs/2511.09133)).
- A model likes its own kind of writing a little better; thinking before the verdict makes that smaller ([arXiv 2504.03846](https://arxiv.org/abs/2504.03846)).
- Does it help to say "you are 19 and live in meme pages"? Mixed: hardly any effect in one study ([arXiv 2502.20356](https://arxiv.org/abs/2502.20356)), some in another ([arXiv 2601.03103](https://arxiv.org/abs/2601.03103)). So it is measured here, not believed.

**So:** no marks from a helper, only four words (`laughed`, `smiled`, `nothing`, `lost`) for each added thing, first with what a friend who isn't laughing would say against it; three different people; nothing in their input about why a thing is there; and code that adds up, in the open.

**The formula** (`editkaro/funscore.py`; 10 points). Set once, on 1 January 2027, by two finished videos: one its owner had just refused, one he had liked. It is never turned until a video passes.

| Part | Points | How | Why |
|---|---|---|---|
| the jokes | 3.5 | laughed 1, smiled 0.6, nothing 0, lost -0.3; the **average** over all added jokes and all strangers; full points at 0.7 | a weak joke pulls it down. `lost` costs more than `nothing`: it pulls the viewer out of the video. 0.7 is a bit more than a smile from everybody, every time |
| how often | 2 | the same worth, added up and divided by the minutes; full points at 2 a minute | the average alone could not tell the two videos apart (0.28 and 0.31): in the one he liked people laughed more often. A joke nobody laughs at adds nothing here and lowers the average, so filling up never helps |
| no waiting | 2 | the seconds they waited, averaged; nothing left at 25 % of the video | |
| staying | 2 | the share of the video they saw before they would leave | |
| sending | 0.5 | how many would send it to a friend | none of six said yes, in both videos: it says little so far, so it weighs little |

The first values (jokes 5 with full points at 0.8, waiting 2 with nothing left at 15 %, staying 1.5, sending 1.5) gave the liked video 3.6 and the refused one 2.8: the order was right, the scale was of no use.

**What goes out:** what more than half of them met with `nothing` or `lost`; with one stranger, what he did.

**Measured with real answers** (1 January 2027, three fresh strangers for each video, all on the model of the main session; each of the six read about 100,000 to 125,000 tokens and took two to three minutes):

| | the video he refused | a video he liked |
|---|---|---|
| fun, of 10 | **4.1** | **5.8** |
| the critic ("clean edit") | 9.8 | 9.9 |
| the one stranger of before | 7.5 | not asked |
| jokes and clips; worth of each on average | 31; 0.28 | 51; 0.31 |
| laughed / smiled / nothing / lost | 11 / 27 / 52 / 3 | 16 / 54 / 78 / 5 |
| worth a minute | 1.2 | 1.5 |
| waited, each | 107 s of 7:31 | 70 s of 10:21 |

- **Five jokes he had refused by name:** they met four as he did (three of them with no smile from anybody), without being told. The fifth made all three smile.
- **They agree with each other where it matters:** 17 of 31 things got nothing from at least two of the three, and the same three or four stretches were named as boring by all of them.
- **What they can't know:** what this one viewer finds funny. One refused joke of five was missed, so the mark is a help, and the owner decides.
- **These two looks were made without the lines of the game's characters:** the input said "no words" where only the game spoke. Since the same day the lines are in it, so a later mark can come out a little different for that reason alone. The scale was not turned again.

**A judge must not know the verdict.** Helpers started from a session read its notes: one of them listed which videos the owner had liked. So these strangers were started as a kind of helper that reads no notes and no project page, got only the input's path, and gave their answer as text.

## Which film line for this moment? (2027-01-01, EK-054)

**The question.** In a gaming video the best clip is often a film line a friend would shout at that second. The library has 800 clips, and the editor took one out of the whole pile. The owner named two lines he would have put, and neither was even looked for:
"it's like searching a pin in the desert".

**What was tried before anything was built.** Ten scenes of one of his videos, 38 clips on a page, three to five for each kind of moment; he ticked which ones fit (35 answers of 38: 13 yes, 22 no). Then four fresh helpers chose for the same scenes without knowing his answers.

| | first choice is one of his (8 scenes) | first or second |
|---|---|---|
| a shelf of 3 to 5 lines for the kind of moment | 6 and 7 | 8 and 8 |
| all 38 lines in one pile | 4 and 3 | 5 and 4 |
| by chance, from the shelf | 3.6 | |

- **The step between is what helps:** first the kind of moment, then the line. So every clip stands on shelves, and a helper never sees the pile.
- **They don't say "none" by themselves:** in both scenes where he wanted no clip, all four named one. So a helper must say for each line whether it says what is *here*, or only belongs to the mood; the second counts as none.
- **The line he liked most was about the faces of those who look, and no helper found it.** So they see the faces large, and are asked first whose joke it is.
- **Where clips come from matters more than who chooses:** 7 of 13 from pages that only publish such short lines were right, 4 of 20 of the ones that were thought up and searched for. Such a page's titles mostly are the line, so a shelf fills without a search.
- **Small numbers.** One video, one person, ten scenes. What counts is whether he keeps the lines in the next video: fewer than half kept, and this is looked at again before anything more is built.

**Chosen:** shelves, and two helpers for every scene. What both take stands. What they don't agree on is asked, on the page he watches anyway, with the clips to play.

### The care of the shelves (2027-01-02, EK-054, second part)
- **Is it the same clip?** Words alone are not enough: half of the pairs with the same line were two films. Pictures settle it: one every half second, made small, compared in both directions. 30 real pairs of the same scene: 0.83 and more of one is found in the other; different scenes: 0. The line is at 0.8.
- **A clearer copy.** More lines in the file say nothing: two of the first seven "clear" copies were the old scene, small, inside a tall meme. So the scene's own size is measured (our picture is searched in theirs at several sizes). After that 5 of 12 came in, and all five were right.
- **An end card.** No ready tool was found for it. Gemini named one in 3 of 80 clips where somebody was still talking, so code must see it too: a picture that stands still, and no voice.
- **Helpers and "none".** Research of 2026 says the same as our ten scenes: models rarely say "nothing fits" unless a wrong pick has a price (arxiv.org/abs/2609.17686) and "none" stands among the answers (arxiv.org/abs/2312.09300); and it must be tested where nothing fits (aclanthology.org/2026.aacl-short.24). Tried on 36
  scenes of a finished video with two fresh helpers, before and after one change of their text: empty by both 1, then 3; weak lines 6, then 3; good lines lost: none.
- **How long it takes:** 12 clearer copies searched in 6.5 minutes, 15 new lines fetched in 2.5. Gemini's free questions are the narrow part: about 20 a day, so 60 clips a week get their look, not all 560 at once.

## What do real viewers watch again? (2026-12-30, EK-045)
**What the curve is.** Under a video with enough viewers YouTube shows how often each part was watched again: 100 points, 1 = the most. How it is made is not published. Someone who took the page apart says: a count for each hundredth of the video, divided by the largest; the smooth line is only
drawn (priyavr.at/blog/reversing-most-replayed). Research uses it as it is: 31,892 videos with at least 50,000 views in one collection (papers.neurips.cc, "Mr. HiSum", 2023), 500 talking videos in another, where neither people nor models could say well from the video alone where the peaks lie: people were
no better than guessing (arxiv.org/abs/2309.06102). Nothing was found about replays and humour. Comments that name a time are known to come late in live chats (aclanthology.org/W17-4501); here they name the second themselves.

**Who has one, measured.** 39 of 57 gaming videos. The youngest was five days old, the one with the fewest views had 58,000. Of the 18 without one, 13 had fewer than 110,000 views and three were not three days old; but one was of 2023 and had 12 million. So a video without a curve is
asked again later, and only one with a curve is watched from start to end.

**How exact is it?** The curve was laid over the seconds 1,527 people name in the comments of 33 videos, a source of its own. It is highest within 2 seconds of them: neither late nor early. Half of that is left 7 to 9 seconds away, hardly anything 16 to 20 seconds away. A point is 4 to 15 seconds
wide. So: a moment, yes; which of two things in the same 10 seconds, no.

**A fair number.**
- Each second is divided by the curve just around it (8 points to each side), then ranked among all seconds of the same video; 4 points at both ends are left out. Any second against all others: 50. Other widths (5 or 12 points, 3 or 6 at the ends, 2 or 10 seconds) moved the numbers by 1 to 4.
- The error is taken over whole videos (what is the number without this video?), because the things in one video hang together. It is compared with moving all things of a video round it together, and the larger one counts. In 150 made-up worlds where nothing was special, nothing was called clear.
- **Everything editors add stands at 59 ± 1**, in the first 19 videos and again in the 15 new ones. With "clearly above 50" alone 12 of the 18 kinds with enough examples would get the mark, and it would order nothing. So a kind also has to stand clearly above everything else that was added.

**What held and what didn't.** The rule and the guesses were written down before the 15 new videos were fetched. A meme that fills the picture: 66, then 72. A sticker: 54, then 53. Money jokes: 50, then 51. But a fail: 72, then 59; a meme sound: 67, then 53; a meme over the game: 56, then 70. Numbers from 20 to
50 places move by 10 or more. That is why the line is three times the error, and why so little is shown.

**What it can't say.** Whether people go back because of the meme or because of the moment it answers (inside the same kind of moment, full-picture memes still stand about 6 higher); anything about the first and last seconds; whether a joke that nobody watches twice was bad. The kinds of moments come from a model
that watched the videos: right most of the time, not always.

## More music, and is it any good? (2026-12-30, EK-045)
**Worn out, measured.** Eight finished stream videos played 16 to 29 pieces each, out of 59, all by one maker: every piece in 2.8 videos on average, the ones for a cool entrance in 3.4. The list of the editor often had only one to four left of a mood, once none. And "his last three videos" were
three versions of the same video, because each version is a folder of its own.

**Where free music comes from.** Open archives with a file for everybody and a licence at each piece: CC BY (free, also in a video that earns money, when the maker is named) and CC0 (free without a word). Left out: "share alike" and "no commercial use", pieces put up by somebody who is not the maker, two archives' words that
don't agree, recordings of people in temples and streets (the one who recorded gives his licence, the ones who sing were not asked), films' songs. The makers' own pages were read where they answer. One open archive gave about ten large files, then asked for ten minutes of rest; with one file a minute after that rest it gave the last forty without a word.

**The same piece under another name?** The notes that sound, four pictures a second, 12 numbers each, laid over the other piece at every shift. The first try compared the pictures as they are: copies 0.90 to 0.99, but two different drum pieces over one low note had 0.82. When that which sounds all the time is taken away
first, copies (saved again, a minute out of the middle, quieter, as a small file) have 0.70 to 0.99 and 17,205 pairs of different pieces at most 0.31 when both are longer than 40 seconds, and up to 0.41 with a shorter one. The line is 0.5. The shorter a piece, the higher a chance likeness. A copy that is played higher or faster is not recognised.

**The tempo** from where the sound gets louder: of 53 pieces whose beat is known 30 were right, 14 exactly half or double, 9 wrong. So the list says "about", and the maker's own number is taken where there is one. **A voice** in it: the sound model found one in at most 2 % of any piece, so the limit of 10 % has never thrown out a
good one; it was not tried on songs.

**Does a piece fit its mood?** Nobody listened yet, so three things were laid side by side: what its maker says, its title, and what a model hears that gets the sound.
- One model answered confidently and wrongly (a lonely trumpet: "triumphant brass and drums"). Asked about ten pieces with one clear instrument, another one had nine right. Only that one was used.
- It would have put 87 of 135 of the new pieces in the same mood (two answers of nine allowed; guessing gives 22 %), and 15 of 20 of the ones that were there before. Where it said "wrong for that" against its maker's words the piece stayed out (four pieces); where maker and ears agreed on another mood, the piece moved (six).
- 33 pieces, most of them from small games, have only a title to go by. There the ears decide: 16 landed in another mood than their title promised (a "Victory" that is a slow guitar and a sad cello). The mood of these 33 is the least sure.
- The sound model that comes with EditKaro is no judge of moods: its numbers are tiny for every tune. It only gives a question mark in `fun --music`.

**As loud as the others:** twelve seconds of each piece built the way a video does it: the old ones -17.4 (from -23.0 to -17.0), the new ones -17.3 (from -20.9 to -17.0).

**The editor's input** grew from about 11,140 to about 11,400 tokens with 186 pieces instead of 59: five of each mood are named, in at most 44 letters each.

## Your own voice, and a ready one (2026-12-31, EK-047)
**The question.** Which model speaks Hindi, Hinglish and English in a copy of somebody's voice, may be used for adverts, and runs on a card with 4 GB?

**Kept: [Maya 2 Native](https://huggingface.co/maya-research/maya2-native)** (release 1.0, 25 October 2026; Apache-2.0; its part Mimi is CC BY 4.0 and wants its credit). It made the voice of the demo video, and the owner chose it and the ready voice Jahnavi by ear. Its page names Linux and a card with 12 GB. What makes it fit:
- The language part is loaded in 8 bits (a little over 3 GB), its table of words stays in the computer's memory, the part that draws the sound runs in 16 bits. About 30 seconds to load.
- Four tries of a line at once. When a long line doesn't fit, two at once, then one.
- It needs 3 to 10 clean seconds of the person and the exact words in them, Hindi in Devanagari. **The feeling comes from that clip:** so there is one clip for each feeling. (Marks like "[laughs]" exist; the makers call them "best effort".)

**Measured with the ready voice** (an RTX 3050 with 4 GB, 15 lines in Hinglish of 4 to 11 seconds, 60 tries): all 15 chosen tries were heard word for word by the speech model, which did not know the text. 8 minutes in all: 15 to 37 seconds a line for the four tries, the rest is loading and listening.
The same lines in English, and one more: 12 of 12 word for word.
The card was as good as full (3.7 of 4 GB). So nothing else may use it, and EditKaro looks first.

**Finding the lines in a recording.** The speech model writes the recording down, and code looks for the cheapest way through each line's words, by their sound: "video" and "वीडियो", "edit karo" and "EditKaro" and "5" and "paanch" are the same. Words in between are allowed, a word that is missing or another one costs.
Tried on a recording put together from the ready voice (a fumble, a line said twice, a line left out, free talk, a noisy room): all ten lines that were there were found, the missing one was named.
- One trap: "main chai banane ki cheez deti hoon" sounds a little like the permission. So each important word of line 0 has to be heard at its own place in the line, and a "no" near it is a no.
- The words of a clip have to be exact. In a whole recording the speech model leaves out a small word now and then ("na"). So a clip whose words differ from its line is heard once more, alone, and the nearer text stays. 18 of 19 clips then held exactly their words; in the last one
  the second listen heard "I've finished" for "I finish".
- Another: the model writes the same English word once in English letters and once in Devanagari, and numbers as digits. `data/loan_words.txt` and a table of numbers put that right.

**Is it the same person?** The small model that tells the two speakers of a podcast apart (26 MB, Apache-2.0, in use since EK-029) makes a voice print of each line; two prints of one voice are much nearer to each other than two of different people, also when one line is angry and one is calm.
In the trial the lines of a second voice were left out, and the permission of one voice gave nothing for the lines of the other. It stops mistakes and other speakers. It does not stop somebody who imitates a voice or plays a recording of it.

**Later, if somebody is not happy with it** (read about on 30 December, not tried; none of them says how much of a 4 GB card it needs):
| Model | What speaks for it | Licence | Open |
|---|---|---|---|
| [ZONOS3-Mini](https://huggingface.co/Zyphra/ZONOS3-Mini) (November 2026) | 43 languages with Hindi, a copy without the words of the clip, feelings can be set | Apache-2.0 | Linux in its papers, nothing about Hinglish |
| [Chatterbox Multilingual V3, Hindi](https://huggingface.co/ResembleAI/Chatterbox-Multilingual-hi) (June 2026) | trained further for Hindi, a control for how strong the feeling is | MIT | 3.2 GB: tight; nothing about mixed sentences |
| [Indic-Mio](https://huggingface.co/SPRINGLab/Indic-Mio) (May 2026) | small (1.2 GB), sentences in two languages, six feelings | Apache-2.0 | the copy may be less alike |

## Moving graphics on the graphics card: measured, and left where they are (2026-12-31, EK-050)
**The question.** The moving graphics (a name, a number, a list, a quote) are drawn by a hidden browser, picture by picture. A 3D scene of the same engine took 31 seconds on the NVIDIA card instead of 10 minutes on the small chip in the processor.
Do our flat graphics gain too?

**Measured** on the owner's laptop (an RTX 3050 with 4 GB, 6 cores): ten graphics, eight of them from his finished videos (a band, a comment button, a rank, a number, a title, big words, a line of years, a small tag), a quote in Hindi and an emoji
with a soft shadow. 1,722 pictures, eight graphics in 4K and two in full HD. Each one was drawn today's way, twice on the card, and today's way again.
A run beside another busy program was thrown away and made again.

| | first time | second time | the computer's memory | the card's memory | work for the processor |
|---|---|---|---|---|---|
| as today (the processor) | 211.5 s | 212.1 s | 2.6 GB | none | 437 s, all cores added up |
| on the card | 215.0 s | 214.4 s | 2.4 GB | 1.9 GB | 425 s |
| on the card, with the engine's experimental fast capture | 172.3 s | 174.1 s | 2.5 GB | 2.7 GB | 336 s |

- **The card alone saves nothing** (1.4 % slower). The engine's log says why. Of the 23 seconds of a 4K graphic about 10 pass before the first picture: it opens up to five browsers and tries itself. After that one 4K picture takes 178 ms from the page to the file
  without the card and 176 with it: a flat page is quickly drawn, and handing the finished picture over as a PNG file is the work.
- **The fast capture** hands the picture over in another way, and only works on a card. 18 % less time in all: from 10 to 30 % for eight of the ten, nothing for the two with a soft shadow around a shape, which it can't draw (it goes back to the usual way by itself).
  The bar was a quarter, set before measuring. In minutes: the 14 graphics of one 4K video take 5, it would save one. For that EditKaro would depend on a part its makers call experimental, and that doesn't check its own pictures when several browsers draw.
- **The pictures are the same to the eye.** Laid over black, grey and white and compared one by one: 0.05 of 255 steps apart on average, the see-through part 0.04. The worst single pixel is 235 steps apart, on an edge one pixel wide
  (five of the ten were looked at with the differences made ten times stronger); never more than 0.6 % of a picture is more than 8 steps apart (a soft shadow). Drawn twice the same way, 1,717 of 1,722 pictures are equal bit for bit on the processor, 1,693 on the card. The fast capture's pictures are the card's.
- **Decided:** nothing changes, so there is no new setting. `python run.py gpu` lists the moving graphics under "Drawing" with this result, and `timing` says "processor: moving graphics". Worth another look when the engine's fast capture is no longer experimental
  (0.10.82 was the newest version on 30 December; EditKaro stays with 0.10.41, the one it was tested with), or for graphics in 3D.
- **How the card is asked,** for whoever tries again: the engine's option `--browser-gpu` alone takes the small chip in the processor; with the variable `SHIM_MCCOMPAT=0x800000001`, let through by `HYPERFRAMES_CHROME_ENV_PASSTHROUGH`, it takes the NVIDIA card.
  The fast capture is `--experimental-fast-capture`. Another make of card was not tried.
- Maps are not part of this: they are drawn by EditKaro's own code, without the browser. The drawn jokes of gaming videos open a browser of their own; that one was not measured.

## Can code say that a joke stands in the wrong place? (2027-01-01)
**The question.** In two stream videos a critic and a viewer named three kinds of wrong places: the video stopped while his face was still coming closer, a clip stopped the video just before (or in the middle of) a crash, and his face was made
large where he felt nothing. Which of them can `polish --check` name by itself, without crying wolf?

**Measured** on both videos (also as they were before they were mended) and on eight older finished gaming videos: 386 stops and 38 large faces that an editor had chosen by hand.

| | the known places | what a rule would have said |
|---|---|---|
| a stop while his face is on its way to large | 1 | **1 of 1, and nothing else** in ten videos. It is in: `polish --check` |
| a stop just before something loud or strong in the game | 2 | none of the two (the crash went under the talking), and 63 of the 386 stops that nobody minded: 16 % false alarms. Left out |
| a large face on which nothing is felt (no laugh, no smile, no shock, no loud voice) | 3 | 1 of 3, and about ten good ones: a dry line, a sigh, "I'm not playing any more" measure like nothing at all. One of the three known ones has a big measured laugh (the friend was funny, not the moment). Left out |

- **Why the crash can't be measured.** A car game is loud and moves all the time, and at a crash everybody talks: the microphone's sound and the game's are one track. And half a second before is sometimes exactly right: a joke that says "now watch this" was the first laugh of
  one of the videos. So it stays a question for whoever looks at the pictures: the editor, the critic and the viewer.

## The first set of memes, sounds and music (2026-12-29, EK-049)
**What a gaming video really uses.** The owner's eight finished stream videos used 294 different things of his library, 628 times: 132 clips that fill the picture, 93 sounds, 59 pieces of music, a few cut-out clips and stickers. The
famous ones came again and again. So a small set of the right ones beats a big one: 150 names, every kind of moment covered at least twice.

**A list of names, not a pack of files.** Files of films and songs can't be part of an open repo, and nobody gives a good pack away. So the list says what a thing is called, what is said in it and what to search for, and every
computer finds its own copy. Looked at on 29 December: a video search finds nearly every Hindi meme under its own words; a clip service with a free key has English ones with their sound and few Hindi ones; an open sound library answers ten times
a day without an account. The first is the way, the other two help out.

**Is it the right clip?** Its title says so too often: remakes, talk about it, lists of a hundred memes. So the words said in it are compared with the words of the list, by their sound ("zyada", "jyaada" and the same word in Hindi letters are one).
Tried with 220 clips whose words were known, each heard alone by the quick speech model, as Hindi and then as English (heard together, joined to one long sound, 66 came out empty):

| At least this much alike | Right clips kept | Wrong clips let in |
|---|---|---|
| 56 % | 83 % | 3.1 % |
| 65 % | 80 % | 0.5 % |
| **74 %** | **78 %** | **0 %** |
| 80 % | 73 % | 0 % |

So 74 % is right, 56 % only when its name stands in the title too, and a line of fewer than eight letters must be clearer (22 of 100 wrong ones passed there at 56 %). Shouts ("get out!"), laughing and singing are not heard: these need one look,
and so do memes without words. A sound without words is taken by its title and its length, when nobody talks over it (1 of 60 known ones was wrongly refused).

**The music** comes from an open archive, by its exact title and length, with its maker's line and licence (free to use when he is named). The archive's search was "too busy" all day; its plain list of files by name answered every time. After some forty big files in an hour and a half it said "too
many" and asked for ten minutes: so its files come last and a few seconds apart, and after one such answer it gets a quarter of an hour of rest.

**What is popular now** is looked up by a helper with a web search. The end of a year is easy: every newspaper has its list. Two places with a date of the last 60 days sort out what one page alone calls "viral". 16 came through, and 10 of them were found as the right clip.

**The real trial** (an empty library, 90 seconds of a gaming recording): 144 of 150 there, 14 of them after one look, 143 right when every clip was looked at in pictures (the sounds were only named by a sound model, not heard: one, a booing crowd, stays doubtful); 105 MB. The first go took
53 minutes beside the edit, with a pause of three minutes that the video site asked for, and brought 140, 131 of them right. What was wrong showed where the checks were too soft; they were made stricter, and two more goes (22 minutes) brought the rest. The same trial with an ordinary talking video fetched nothing.

## The text animations creators use (2026-12-27, EK-043)
**Twelve presets of a phone editing app, read as text.** XML, 1920 x 1080, 30 or 60 pictures a second, 1 to 2.5 seconds each. Every text is two copies on top of each other (a coloured one, one with a thick edge), moved by 2 to 5
key moments with curves (`cubicBezier`, `elastic`), with motion blur, a glow and a long shadow. No official description of the format was found; an open project that plays such files explains the curves. The files can't be
played by EditKaro and don't belong into the repo; positions, times and curves were measured and written as tables of its own (`textmotion.MOVES`).

**What makes them look professional** is not the way but three small things: the text overshoots and comes to rest (a spring), it is blurred while it is fast, and it leaves faster than it comes.

**Motion blur** is the average of the pictures in between, 60 % of a frame long, one picture every 9 pixels of way (4 to 22). A fixed number (6) showed separate copies of a fast word. Drawn with OpenCV only where the text is:
0.4 to 5 seconds for a text of 2.4 seconds in full HD; a browser or a second program wasn't needed.

**Readable first.** In the presets a text moves for up to 80 % of its time. Here coming and going together get 40 % at most, a single word of an exchange 45 % for coming.

**Jokes as drawn things: why a browser after all** (the owner's review the same evening: moving words with a border still "look very low level of editing"). A report, a bill or a garland needs layout, shadows, clean small
letters and Hindi joined right: that is what a web page does best, and the browser is here since 2.0.0 (moving graphics). But one page a graphic was too slow: the engine of the moving graphics needed 147 seconds for one text of
2.6 seconds at 60 pictures a second (on a busy computer). So `assets/jokes/draw.mjs` opens one browser for all jokes of a video, four pages at once, photographs only the piece of the picture the joke is ever seen in, and every
second picture while it only creeps: all 28 designs of that evening in 69 seconds on the same busy computer. GSAP moves them (already here with the graphics engine).
**Eight more fonts,** all under the SIL Open Font Licence (`assets/fonts/README.md`): one family with every weight and width for most things, a tall one for shouts, and one each for bills, handwriting, chalk, shop signs, awards and
Hindi. Two letters in one graphic at most.

**Fonts of the first styles.** The presets only name theirs, and some cost money. Bangers (SIL Open Font Licence) and Luckiest Guy (Apache 2.0) look alike and may be given on with a program.

## The game under the room's talk (2027-01-01, EK-053)
**The need:** a clip answers a line of the game, and the viewer never heard the line: "the game sound is too low", "and we are also talking over it".

**Can the game be taken out of the sound?** Not by left and right: the four streams here are mono (the difference of the two sides lies at -78 to -140 dB, the sound at -23 to -44). A program that separates voices from music doesn't help, because the game's
characters are voices too. So where nobody in the room talks the game is lifted, and under somebody's words nothing is; those lines are written on the picture.

**How far.** In four finished videos from two streams the characters speak 13 to 28 dB under the room. Lifted to 5 dB under it (films keep 4 to 7 between two voices). 11 dB under was still "too low" to the owner, so more than 9 is called hard to hear.

**Who talks.** The room: the transcript, and every sound of 0.3 seconds or more that is nearly as loud as they are (laughs nobody wrote down). The game: its subtitles, and the speech finder of the transcription. That one was deaf to the quiet game for up
to a minute after loud talk; given each stretch between the room's words by itself, every stretch brought to the same loudness first, it finds the lines.

**No breathing.** One amount for a whole dialogue, slowly moving; its pauses are lifted as much as its words. Of a bang only the bang itself is held down, or the words beside it are lost.

**Two traps.** ffmpeg makes one channel of decimal samples 3 dB louder than the mean of two: both are read, always. And a WAV of a three-hour stream is 2 GB, nearly all silence: the kept file is FLAC, and Resolve's WAV is written with gaps that take no room
on the disk (686 MB long, 164 MB there; the same samples).
