# DaVinci Resolve: a beginner's guide for EditKaro

Written 2026-11-17, for DaVinci Resolve 21 (free version). The latest version on that date was 21.2.

EditKaro removes your retakes and dead air. Then it hands the cut to DaVinci Resolve, where you finish
the video. This guide takes you from installing Resolve to uploading the final file on YouTube. It
assumes you have never used an editing program.

Editing words are explained the first time they appear. Many are also in [glossary.md](glossary.md):
for example **timeline**, **track**, **clip**, **marker**, **codec**, **render**.

**Contents**

1. [What EditKaro gives you](#1-what-editkaro-gives-you)
2. [Is your laptop enough?](#2-is-your-laptop-enough)
3. [Install Resolve](#3-install-resolve)
4. [First start: a project, the frame rate, and (on Linux) the edit copies](#4-first-start)
5. [Bring EditKaro's timeline into Resolve](#5-bring-editkaros-timeline-into-resolve)
6. [The coloured markers](#6-the-coloured-markers)
7. [Basic editing in plain words](#7-basic-editing-in-plain-words)
8. [Make the video for YouTube](#8-make-the-video-for-youtube)
9. [When something goes wrong](#9-when-something-goes-wrong)

---

## 1. What EditKaro gives you

After `cut`, `render` and `export`, the folder `output/<project>/` holds:

| File | What it is | Used in Resolve? |
|---|---|---|
| `clean.mp4` | A preview of the cleaned video. Watch it first. It has small zoom-ins at the jump cuts, and the sound is evened to -14 LUFS (YouTube's usual loudness). | No, it's only for watching |
| `review.md` | The list of everything removed, numbered #1, #2, … The unsure ones come first. | You read it next to Resolve |
| `resolve/timeline.otio` | **The main way into Resolve.** Your cut video as a timeline. | Yes |
| `resolve/timeline.xml` | The second way in (FCP 7 XML), in case the .otio file doesn't come in right. | Only if needed |
| `resolve/removed.otio` | A second timeline with every removed piece in order, 1 second apart. Each has a red marker "#N …". | Only to bring a piece back |
| `resolve/media/` | On Linux: the **edit copies** of your recording, `<name>.dnxhr_sq.mov`. | Yes (on Linux) |

Two things to know:

- **The zoom-ins at jump cuts** (every other piece 8 % closer) are set in the Inspector of those clips (0.12.1), so you
  can change or remove any of them (settings `"jump_zoom_resolve": false`: plain cuts). With the EditKaro button only;
  `timeline.xml` brings them with "Use Sizing Information"; `timeline.otio` has none.
- **The sound in Resolve is your original sound level** (the cleaned voice where it was noisy). EditKaro evens it to
  YouTube's -14 LUFS at the end, when it makes the video to upload (section 8).

---

## 2. Is your laptop enough?

Your laptop (checked 2026-11-17):
- NVIDIA RTX 3050 Laptop with 4 GB of video memory;
- 14 GB of memory (RAM);
- about 42–46 GB free disk space.

Blackmagic's minimum for Resolve 21 **on Linux is 32 GB of memory** and 4 GB of video memory. Your
memory is below that. You chose to try anyway (2026-11-17). So:

- Expect playback to stutter sometimes. Section 9 shows how to make it smoother.
- Save often (Ctrl+S). Resolve may crash on long timelines.
- Stay on the **Edit** and **Deliver** pages. Avoid the **Fusion** page (effects); it uses the most
  memory.
- Keep the timeline at 1080p.
- If it is too much: use **Kdenlive** (the backup, see [editors.md](editors.md)), or Resolve on
  **Windows**. There it asks for 16 GB and reads your phone files directly.

---

## 3. Install Resolve

### 3.1 On Fedora 43 (your laptop): a direct install

Done on your laptop on 24 November 2026 (Resolve 21.2 free, Fedora 43, NVIDIA driver 580, RTX 3050 Laptop GPU).

1. Download **DaVinci Resolve 21.2** (the free one) for Linux from Blackmagic's website, and unzip it in Downloads.
2. In a terminal (these need `sudo`, so you type them yourself):
   ```
   sudo dnf install -y libxcrypt-compat python3.11 python3.11-libs
   cd ~/Downloads/DaVinci_Resolve_21.2
   sudo env SKIP_PACKAGE_CHECK=1 QT_QPA_PLATFORM=offscreen ./DaVinci_Resolve_21.2_Linux.run -i -y -a
   sudo mkdir -p /opt/resolve/libs/old-glib
   sudo mv /opt/resolve/libs/libglib-2.0.so* /opt/resolve/libs/libgio-2.0.so* /opt/resolve/libs/libgmodule-2.0.so* /opt/resolve/libs/old-glib/
   ```
   Why each line: `libxcrypt-compat` is an older system library Resolve still uses; Python 3.11 is for Resolve's
   scripts (EditKaro's one-click build); `SKIP_PACKAGE_CHECK=1` because the installer looks for package names
   Fedora spells differently; `QT_QPA_PLATFORM=offscreen` installs without the installer's window; the last two
   lines move Resolve's own, older copy of GLib aside so Fedora's is used (otherwise Resolve stops right at start).
   If `dnf` complains that a software source fails to load, add `--disablerepo=<its name>` to the first line (on
   your laptop: `--disablerepo=openai-chatgpt`).
3. **Your NVIDIA card:** the laptop shows its picture through the built-in graphics, so Resolve must be told to use
   the NVIDIA card. Claude put a menu entry in `~/.local/share/applications/com.blackmagicdesign.resolve.desktop`
   that starts Resolve with `__NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia` (NVIDIA's "PRIME render
   offload"). It replaces the normal entry in the app menu.
4. Start **DaVinci Resolve** from the app menu.

**After a Resolve update:** run the last two lines of step 2 again (the installer brings its GLib back).
**If a future Fedora breaks the direct install:** davincibox, Resolve in a small box of the Linux it is made for, is
the fallback ([research.md](research.md), section 2).

### 3.2 On Windows

1. Download **DaVinci Resolve** (free) for **Windows** from
   https://www.blackmagicdesign.com/products/davinciresolve (same form as above).
2. Run the installer. Keep the default choices (the folder `C:\Program Files\Blackmagic Design\DaVinci Resolve`, where
   EditKaro looks for it). Installed somewhere else? Write the path of `Resolve.exe` into `settings.json` as
   `"resolve_app"` (0.14.0). Restart if asked. No commands, no password: it is a normal installer.
3. Keep your NVIDIA driver up to date. Resolve 21 asks for the NVIDIA **Studio** driver 581.57 or
   newer.
4. **No edit copies are needed.** On Windows, Resolve reads your phone files directly.
   `python run.py export <project>` points the timeline at your original files.
   - If your recording has a variable frame rate, EditKaro makes copies anyway and tells you why.
   - If your recording was noisy and EditKaro cleaned its voice, the voice track (A1) plays the **cleaned voice**: a
     sound file `output/<project>/resolve/media/voice-part-01.wav` next to your video, linked to the picture so they
     move together (0.14.0; on Linux the edit copies carry the cleaned voice). The way back: settings
     `"resolve_clean_voice": false`.
5. `python run.py resolve <project>` starts Resolve for you (from its own folder, so it stays open when Claude's
   terminal closes).

**Important:** run EditKaro on the **same system you edit on**. A timeline made on Fedora points to
Fedora's folders (`/home/...`), which Windows can't see. If you edit on Windows, run EditKaro on
Windows too.

### 3.3 On a Mac

Resolve 21 needs a Mac with Apple Silicon and macOS 15 or newer. Download it from Blackmagic's site
(link above) or from the Mac App Store ("DaVinci Resolve"). No edit copies are needed.

---

## 4. First start

### 4.1 Make a project

A **project** is Resolve's folder for one video: its timelines, settings and media list.

1. Start Resolve. The **Project Manager** window opens. If a welcome window appears first, click
   through it.
2. Click **New Project** (bottom right). Type a name, for example the movie you're reviewing. Click
   **Create**.
3. Resolve opens. At the very bottom is a row of page buttons: **Media, Cut, Edit, Fusion, Color,
   Fairlight, Deliver**. Click **Edit**. You'll mostly use Edit and Deliver.

### 4.2 Set the frame rate to match your video (do this before anything else)

The **frame rate** is how many pictures per second your video has, for example 30 or 25. The
timeline's frame rate must match your recording, or cuts land in the wrong places. **Resolve fixes
(locks) the project's frame rate once a timeline exists**, so set it first.

**Find your recording's frame rate.** Ask Claude "what frame rate is my recording?". Or run:

```bash
ffprobe -v error -select_streams v:0 -show_entries stream=avg_frame_rate,width,height -of default=nw=1 "path/to/your video.mp4"
```

How to read it:

| `avg_frame_rate` says | Frame rate |
|---|---|
| `30/1` | 30 |
| `30000/1001` | 29.97 |
| `25/1` | 25 |
| `60/1` | 60 |

`width` × `height` gives the picture size: 1920×1080 is "1080p", 1280×720 is "720p".

**Set it in Resolve:**

1. Click the **gear icon** at the bottom right of the Resolve window (Project Settings).
2. Click **Master Settings** on the left.
3. **Timeline resolution:** pick your video's size (for example 1920 x 1080 HD).
4. **Timeline frame rate:** pick your number (for example 30).
5. **Playback frame rate:** pick the same number.
6. Click **Save**.

If Resolve later asks "change the project frame rate to match the clips?", answer **Change** only if
the number is your recording's. If the frame rate is wrong after the import, the simplest fix is a new
project with the right setting.

### 4.3 On Linux only: make the edit copies first

**Why:** the free Resolve on Linux can't read normal phone video. Phones use H.264 or H.265 picture
with AAC sound. Clips would show "Media Offline", or play silent.

EditKaro therefore makes **edit copies**:
- picture in DNxHR SQ (a format Resolve reads easily, at "YouTube-grade" quality);
- PCM sound (plain, uncompressed);
- a constant frame rate.

On Linux, **your final video is made from these copies**, so their quality is the final quality.

**The catch is size.** DNxHR SQ files are big:

| Recording | About |
|---|---|
| 720p, 30 fps | **29 GB per hour** (measured by EditKaro on a test recording) |
| 1080p, 30 fps | **62 GB per hour** (published DNxHR rates) |
| 1080p, 25 fps | 52 GB per hour |

You have about 42–46 GB free. A 20-minute 1080p30 recording needs about 21 GB.

**Steps:**

1. See the sizes for *your* footage. This also shows your free space:
   ```bash
   python3 run.py export <project> --estimate
   ```
   It measures all six formats on a few seconds of your video. Each one has two sizes: "full" and
   "kept parts only".
2. Make the copies (default DNxHR SQ). In the test, a 2 min 38 s, 720p recording took 7 seconds:
   ```bash
   python3 run.py export <project> --make-copies
   ```
3. The copies land in `output/<project>/resolve/media/` as `<name>.dnxhr_sq.mov`. **Don't rename or
   move them**; the timeline looks for them there.

**If there isn't enough space:**

- **Free some space first.** This is the best fix.
- **Or copy only the kept parts:** `python3 run.py export <project> --make-copies --used-only`.
  - It copies the kept parts plus 2 seconds of spare at each end, so you can still move a cut a
    little.
  - It is much smaller.
  - But the removed pieces then point at your original phone files, which Resolve on Linux can't
    play. To bring a removed piece back, use `keep` (section 7.5, way A).
- **Or use a smaller format:** `--codec dnxhr_lb`. It is lower quality, and on Linux that becomes
  your final quality.

**After the video is published**, delete the `resolve/media/` folder to get the space back. You can
always make the copies again.

---

## 5. Bring EditKaro's timeline into Resolve

1. Be on the **Edit** page.
2. Open the menu **File → Import → Timeline…**.
3. Pick `output/<project>/resolve/timeline.otio` and click **Open**.
4. A window with options appears. **Tick "Automatically import source clips into media pool"**. This
   makes Resolve find your video files by itself. Click **OK**.
5. Press **Ctrl+S** to save the project.

**What you should see:**

- The **Media Pool** (the panel at the top left, Resolve's list of your files and timelines) now
  holds your video file(s) and a timeline named after your video.
- The **timeline** (the long area at the bottom) shows:
  - **track V1:** your picture, as a row of pieces (clips) one after another;
  - **track A1:** your sound.
- **Coloured markers** sit on the **ruler** (the time scale above the tracks). Section 6 explains
  them.
- The timeline starts at **00:00:00:00**. So a "clean video" time in `review.md` is the same time in
  Resolve.

**Check that picture and sound are joined.** Click one clip on V1. If the matching sound on A1 lights
up too, they are linked and move together. If not:
1. Click the V1 clip, then Ctrl+click the A1 clip under it.
2. Right-click and choose **Link Clips**.

This matters before you trim (section 7).

### The one-click build: the EditKaro button

The surest way in is a button that builds the whole edit inside Resolve. When Claude finishes an edit it runs
`python run.py resolve <project>`: that puts the edit into the button, **starts Resolve for you** and lists what is
left for you to do. (The button lives in Resolve's Scripts folder; on Linux
`~/.local/share/DaVinciResolve/Fusion/Scripts/Utility/EditKaro.lua`, on Windows
`%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Utility\EditKaro.lua`. It is a Lua script, 0.10.2: every Resolve runs
Lua scripts, while some, like the free Resolve 21.2 on Linux, list no Python scripts at all. Your latest edit is
written inside it, because Resolve may let scripts read no file. If it isn't in the menu or nothing happens: section
9, "The EditKaro script isn't in the menu".)

1. **The first time only: restart Resolve** after the first edit. Resolve looks for scripts only when it starts.
2. Open the menu **Workspace → Scripts → EditKaro** (on any page). You don't need to make a project first.
3. Wait a few seconds. The button (0.11.0):
   - **makes a project named after your video** (the project you had open is saved and left as it was). Clicking
     again later opens that same project and adds new timelines next to the old ones ("v1 my edit (2)"); files already in
     it are not brought in twice. A project you named yourself counts too, in small or capital letters (EK-020).
     `resolve` tells you beforehand which project it opens and what the new timelines are called;
   - builds **"v0 EditKaro - don't touch"**: the edit exactly as EditKaro made it, your "save point";
   - makes a copy, **"v1 my edit"**, and opens it. **Edit v1.** Before a big change, right-click your timeline in the
     media pool → Duplicate Timeline and name it v2: if you go too far, the older one is still there;
   - fills in the **Deliver page**: where your export goes (`output/<project>/final/`) and its name
     (`<project>-final`), in the best format your Resolve can make (8.2). **Look at "Estimated File Size" there before you
     export** (EK-020): `resolve` and the Console say how big the file should be. Much bigger means Resolve did not take the
     quality. Set it there: Video, **Rate Control**: a variable or constant bitrate, then **Bitrate** (4K at 60: 68000 Kb/s,
     or your own `"export_kbps"`). In versions before 21 it is Quality, "Restrict to". A script can't set it for sure: with an
     NVIDIA card, Resolve 21 keeps those two boxes to itself and says nothing.
4. In both timelines:
   - **V1 "You"**: your clips; the **punch-ins** are set in the Inspector (Zoom and Position), so you can change
     or remove any of them;
   - **V2 "B-roll"**: the B-roll (a side picture sits in its box beside you), and purple cards where a picture is still needed;
   - **V3 "Text"**: the text pop-ups, as see-through pictures;
   - **V4 "Logo"**: your logo;
   - **A1 "Voice"** (the cleaned voice when your recording was noisy and Resolve reads your original files, linked to
     its picture), **A2 "Music"** (already lowered under your voice), **A3 "Sound effects"**;
   - every marker with its colour, note and length.

   **Two recordings at once (EK-029):** the second recording gets tracks of its own right above yours, so everything else sits two higher:
   V1 your camera (or the first person), **V2 your screen** (or the second person), **V3 you in the corner** (or the first person's half),
   then B-roll, text, logo, effects, graphics. The view that isn't shown is there too, switched off: select the clip and press **D** (Enable
   Clip) to show it or to hide it. The corner's place and size are in the Inspector (Zoom, Position, Cropping). A2 is the second
   recording's own sound, switched off; music and effects are on A3 and A4. A stretch of your screen that goes closer or has something
   blurred is a small file of its own: the text isn't in it, so nobody can take the blur off there. A recording in several files (EK-036) stays
   on the same two tracks: V2 is empty where your screen was off, and where your camera was off the screen is on V1 too.
5. Workspace → Console shows what it did ("built ...: 92 clips, 38 zooms and boxes set, 18 markers"), what this
   Resolve can save, and anything it couldn't place.

It builds from your **latest edit**; nothing is ever deleted. On Linux, the edit copies come first (4.3): Claude makes
them when you say yes. A script works in the free Resolve when you start it from inside Resolve, as here.

**The other way, without the script:** File → Import → Timeline → `timeline.xml`, and **tick "Use Sizing
Information"** in the window that appears: then the punch-ins come in as zooms too. (`timeline.otio` brings every
track and marker, but not the zooms.)

### If clips are red or say "Media Offline"

**Offline** means Resolve can't find the file at the place the timeline says. Try these in order:

1. **Check the files are still there.** On Linux: `output/<project>/resolve/media/`. On Windows or
   Mac: your original recording (and, for a cleaned voice, `output/<project>/resolve/media/voice-part-NN.wav`: after
   a clean-up, `python run.py export <project>` makes it again).
2. **Relink** (point Resolve at the files again):
   1. In the Media Pool, select the offline clips.
   2. Right-click and choose **Relink Selected Clips…**. In some versions there is a red chain-link
      **Relink** button at the top of the Media Pool instead.
   3. Choose the folder that holds the files.
3. **Try the second file:**
   1. In the Media Pool, right-click the imported timeline → **Delete**.
   2. Do **File → Import → Timeline…** again, this time with `resolve/timeline.xml`.
   - Marker notes should come in. Marker colours may not; that is untested.
4. **Ask EditKaro for plain file paths**, then import `timeline.otio` again:
   - Linux or Mac:
     ```bash
     EDITKARO_OTIO_PATHS=plain python3 run.py export <project>
     ```
   - Windows (PowerShell):
     ```powershell
     $env:EDITKARO_OTIO_PATHS="plain"; python run.py export <project>
     ```
5. **Tell Claude which step worked.** It helps choose the right default
   ([research.md](research.md), open questions).

**Clips play but are silent (Linux)?** The timeline is pointing at your original files, whose AAC
sound can't be read on Linux. Make the edit copies (4.3) and import again.

---

## 6. The coloured markers

A **marker** is a coloured flag at one moment on the timeline, with a name and a note. EditKaro
uses five colours:

| Colour | Means | What to do |
|---|---|---|
| **Red** | Something was removed here (a retake, a false start, dead air). Its name starts with the number from `review.md`, for example "#4 …". | Nothing, unless you want it back (7.5) |
| **Yellow** | **Unsure: please check.** EditKaro wasn't certain about this cut. | Watch it first |
| **Blue** | A GIF or meme could go here (Phase 3). | Add one if you like (7.6) |
| **Purple** | B-roll (other pictures over your voice) is still needed here (Phase 3). Since 0.9.3 a **purple card clip** also sits on V2 at that place, exactly as long as the slot and covering the part of the screen your clip should cover (the whole frame; on a vertical video the band; for a GIF its small box). It says what to add. | Drop your clip on V2 over the card (it replaces it); don't leave a card in the finished video |
| **Green** | Do this by hand (Phase 4): a transition such as a dip to black, which a timeline file can't carry. | Add the transition named in the note |

**Jump between markers:**
- **Shift+↓** (down arrow): next marker.
- **Shift+↑** (up arrow): previous marker.
- If the key only highlights the marker, press it again, or click on the timeline first.

**Read a marker's note:** double-click the marker on the ruler. A window shows its **name** (for
example "#4 G1 take A"), its **colour** and its **notes** (why EditKaro cut there). Close it when
done.

**Check a yellow marker:**
1. Put the playhead (the red line) a few seconds before the marker.
2. Press **Space** to play, and listen.
3. If the cut is fine, right-click the marker and delete it, or change its colour.
4. If not, bring the piece back (7.5).

---

## 7. Basic editing in plain words

### 7.1 The screen

- **Media Pool** (top left): your files and timelines.
- **Viewer** (top middle/right): shows the picture at the playhead.
- **Inspector** (button at the top right): settings of the selected clip, such as size, position and
  volume.
- **Timeline** (bottom): your tracks. V1, V2 … are picture tracks; A1, A2 … are sound tracks. A
  higher picture track covers the ones below it.
- **Playhead**: the red vertical line. It marks "now".

If you get lost, **Ctrl+Z** undoes the last step. Press it as often as you need.

### 7.2 Playing

| Key | Does |
|---|---|
| Space | Play / stop |
| L / K / J | Play forward / stop / play backward (press L or J twice to go faster) |
| ← / → | One frame back / forward |
| ↑ / ↓ | Jump to the previous / next cut |
| Home / End | Start / end of the timeline |
| Shift+Z | Fit the whole timeline on the screen |

You can also click on the ruler to move the playhead there.

### 7.3 Moving a cut (trimming)

**Trimming** means moving where a clip starts or ends. Use it to keep a word EditKaro cut too early,
or to cut a breath it left in.

1. Make sure picture and sound are linked (section 5).
2. Press **T** to pick the **Trim** tool. The toolbar above the timeline also has it.
3. Move the mouse over the edge between two clips on V1. The pointer changes to a bracket.
   - **Drag the left or right side of the edge.** This makes that one clip longer or shorter.
     Everything after it moves along, so no hole opens (editors call this a **ripple** trim).
   - **Drag exactly on the middle of the edge.** This moves the cut point between the two clips. One
     gets longer, the other shorter, and the total length stays the same (a **roll**).
4. The viewer shows the frames on both sides while you drag. Let go when it looks right. Play it to
   check.
5. Press **A** to go back to the normal **Selection** tool. With the Selection tool, dragging an edge
   leaves a hole (a gap) instead.

### 7.4 Deleting a clip and closing the gap

- **Delete a clip and pull everything after it left:** click the clip, right-click, and choose
  **Ripple Delete**.
- **Close an empty space (a gap):** click the empty space so it is highlighted, then press
  **Backspace**.
- **Cut a clip in two at the playhead:** **Ctrl+B** (menu **Timeline → Split Clip**). Then you can
  delete one half.

Keyboard shortcuts for deleting differ between Resolve versions. If a key doesn't do what this guide
says, use the right-click menu; it always works.

### 7.5 Bringing a removed piece back

**Way A: let EditKaro do it.** This is best *before* you start your own edits in Resolve.

1. Run this (or tell Claude "keep #4"):
   ```bash
   python3 run.py keep <project> 4
   ```
2. Then run `python3 run.py cut <project>`, `python3 run.py render <project>` and
   `python3 run.py export <project>`.
3. Import the new `timeline.otio` (section 5).

The new timeline **doesn't include changes you made by hand** in Resolve. Once you've started
editing, use way B.

**Way B: copy it back inside Resolve.**

1. **File → Import → Timeline…** → pick `resolve/removed.otio`. Tick "Automatically import source
   clips…". A second timeline, "<title> (removed pieces)", appears in the Media Pool.
2. Double-click it to open it. Every removed piece sits there in order, 1 second apart, each with a
   red marker named "#N …".
3. Jump to #4 with **Shift+↓**. Click its clip on V1 (with its sound on A1). Press **Ctrl+C**.
4. Open your main timeline: double-click it in the Media Pool.
5. Jump to the red marker **#4** on the main timeline (Shift+↓). It sits exactly where the piece was
   removed.
6. Choose **Edit → Paste Insert**. The piece goes in, and everything after it moves right. Plain
   paste (Ctrl+V) would cover what's already there.
7. Play around it to check.

On Linux, if you made the copies with `--used-only`, the removed pieces point at your original phone
files. Resolve can't play them there. Use way A, or make full copies.

### 7.5b Captions (0.8.0)
EditKaro writes `resolve/captions.srt`. **File > Import > Subtitle**, pick it, then drag it from the Media Pool onto
the timeline: a subtitle track appears above the video, every line editable. To burn them into the picture on export:
Deliver page, Subtitle Settings, "Export Subtitle", "Burn into video". For YouTube, upload the `.srt` instead (viewers
can switch it off).

### 7.5c HDR and Log video (0.9.0)
If `ingest` said your video is **HDR** (HLG or HDR10+), or you recorded in **Log**: the picture looks washed out
(Log) or too bright (HDR) until it is converted to normal video (Rec.709).
1. Color page, select all clips (Ctrl+A in the thumbnails).
2. Effects (top right), search "Color Space Transform", drag it onto the first node.
3. For HDR: Input Color Space Rec.2020 (or Rec.2100), Input Gamma Rec.2100 HLG (or ST2084 for HDR10/HDR10+); Output
   Color Space Rec.709, Output Gamma Gamma 2.4; Tone Mapping: Simple, so bright skies don't clip.
4. For Samsung Log: instead of the transform, use Samsung's official Log-to-Rec.709 LUT (from Samsung's website):
   right-click the node, LUT, then the file you added to Resolve's LUT folder.
Easiest of all: record with HDR off (on the S25: Pro Video, HDR10+ off) for videos you'll edit.

### 7.6 Adding a GIF or meme above your face (at a blue marker)

Blue markers arrive with Phase 3. You can still do this by hand anywhere.

1. **Get the file.** A `.gif` or `.png` works everywhere.
   - On Linux, a meme **video** (`.mp4`) is usually H.264, which the free Resolve can't read. Ask
     Claude to convert it, or run:
     ```bash
     ffmpeg -i meme.mp4 -c:v dnxhd -profile:v dnxhr_sq -pix_fmt yuv422p -c:a pcm_s16le -ar 48000 meme.mov
     ```
2. **Bring it into the Media Pool.** Drag the file from your file manager into the Media Pool. Or
   right-click the Media Pool → **Import Media…**.
3. **Jump to the blue marker** with Shift+↓.
4. **Drag the file from the Media Pool onto track V2**, the row above V1, so it starts at the
   playhead.
   - If there is no V2, drop it in the empty area just above V1; Resolve makes V2.
   - The magnet button (snapping) in the toolbar helps it stick to the playhead.
5. **Make it smaller and move it:** click it, open the **Inspector** (top right), and find
   **Transform**.
   - **Zoom** makes it smaller.
   - **Position X / Y** moves it.
   - A picture on V2 covers your face on V1 where they overlap. Make it small to show both
     (picture-in-picture).
6. **Change how long it shows:** drag its right edge (with the Selection tool, A).
7. **A meme with sound** puts its sound on A2. To make it quieter, click it, then Inspector →
   **Volume**.

---

## 8. Make the video for YouTube

To **render** (export) means to turn the timeline into one finished video file. This happens on the
**Deliver** page (the last button at the bottom). **The EditKaro button has already set it up** (0.11.0): the folder
(`output/<project>/final/`), the file name (`<project>-final`) and the format. Workspace → Console shows what it
chose and everything your Resolve can save.

### 8.1 On Windows or Mac

1. Click **Deliver** at the bottom. Check that your timeline ("v1 my edit", or your latest version) is the one open.
2. The button chose **MP4, H.264**. Check the resolution and frame rate match your timeline.
3. Click **Add to Render Queue**, then **Render All** in the Render Queue on the right.
4. Tell Claude **"done"**: it checks the file and its loudness (a sound that is not at YouTube's -14 LUFS is evened,
   the picture untouched) and gives you `<project>-upload.mp4`. Then it asks about the clean-up.

### 8.2 On Linux (the free version)

**Plainly: the free Resolve on Linux can't make H.264 or H.265 video, or AAC sound.**
- Blackmagic's codec list says making H.264 or H.265 on Linux needs **Studio *and* an NVIDIA card**,
  both together. Your NVIDIA card alone isn't enough.
- Its Quick Export offers only **ProRes 422 HQ**, which is huge: about 50 GB for a 5-minute 4K 60 fps video.

So Resolve makes one big, high-quality file, and EditKaro turns it into the MP4 you upload. **The button picks the
big format by your free disk space** (it needs room for the big file and the MP4): ProRes 422 LT when there is
plenty, then DNxHR SQ, DNxHR LB, ProRes 422 Proxy; when even that doesn't fit, it warns you in the Console: free up
space first (ask Claude "what would a clean-up delete?" for an older project).

1. Click **Deliver**. Check your timeline is open and the format (QuickTime, the codec the button chose).
2. **Audio** tab: keep **Export Audio** ticked (Linear PCM).
3. **Add to Render Queue**, then **Render All**.
4. Tell Claude **"done"**. It runs `python run.py final <project>`: the picture becomes H.264 at YouTube's recommended
   rates (on your NVIDIA card), the sound AAC at -14 LUFS with peaks at most -1 dBTP, and it checks the result:
   `final/<project>-upload.mp4`. Then it asks before cleaning up (the big file can go then).

(Without Claude: `python3 run.py final <project>` in the EditKaro folder does the same. Exported somewhere else?
`python3 run.py final <project> --file "<path to your export>"`.)

### 8.3 Let EditKaro learn from your changes (2.0.0)

After the export, one more click teaches EditKaro how you like your edits:

1. With your finished timeline open ("v1 my edit", or the copy you exported): **Workspace → Scripts → EditKaro save my
   edit**. It reads your timeline and EditKaro's "v0 EditKaro - don't touch" next to it and saves both in a small
   file for EditKaro (in EditKaro's cache folder, `resolve-snapshots`). It changes nothing in Resolve; Workspace →
   Console says what it saved.
2. Tell Claude **"learn from my edit"** (or `python run.py learn <project>`). EditKaro compares the two: the bits of
   your recording you put back or cut more, the zooms you took out or changed, the clips you deleted, swapped, moved
   or trimmed, louder or softer sounds, your notes (markers), and what you added yourself (clips, titles you typed,
   sounds, music).
3. When you did the same thing several times (deleted most sound effects, moved every title a bit earlier ...),
   Claude offers it as a rule, one at a time. Only your yes adds it to `rules.md`, and every later edit follows it. A
   change you made once is listed, never made a rule.

The script comes with the EditKaro button (`export` and `resolve` put it there; not in the Scripts menu yet: restart
Resolve once). Settings `"learn": false` stops the reminders.

---

## 9. When something goes wrong

### Playback stutters or lags

With 14 GB of memory this can happen. Try these in order:

1. **Lower the playback quality:** menu **Playback → Timeline Proxy Resolution → Half** (or
   **Quarter**). This only affects playback; the final video keeps full quality.
2. **Close other programs**, especially the web browser.
3. Keep the timeline at 1080p (Project Settings → Master Settings).
4. Avoid the Fusion page, and avoid heavy effects.
5. Restart Resolve after a long session; memory fills up over time.
6. If Resolve says **"GPU memory full"**: lower the Timeline Proxy Resolution, close other programs
   that use the NVIDIA card, and restart Resolve.

If it is still too slow, edit on Windows, or switch to Kdenlive ([editors.md](editors.md)).

### Resolve crashes

- Press **Ctrl+S** often.
- Resolve also keeps project backups. Look in **Preferences → User → Project Save and Load**; the
  exact options vary by version.
- Before upgrading Resolve, export your projects (**Project Manager → right-click → Export
  Project…**).

### No sound

1. **On Linux, with original phone files:** their AAC sound can't be read. Make the edit copies (4.3).
2. **A track is muted:** look at the left end of track A1. The **M** button must not be lit.
3. **The wrong output device:** in Resolve's **Preferences → System → Video and Audio I/O**, check
   the sound output.
4. **Linux (Fedora):** Resolve plays sound through ALSA, which Fedora's `pipewire-alsa` passes on to PipeWire (it is
   installed on your laptop). If it went missing: `sudo dnf install -y pipewire-alsa`, then restart Resolve. After
   some Fedora sound updates a full restart of the computer helps.

### Lips and sound drift apart (out of sync)

This is almost always a **variable frame rate**. Phones speed up and slow down a little while
recording, and Resolve drifts on such files.

- EditKaro checks every recording for this. When it finds it, it makes constant-frame-rate edit
  copies on every system, Windows included, and says so.
- If you see drift while using your original files, make copies anyway:
  `python3 run.py export <project> --make-copies`.
- Also check that the project frame rate matches the recording (4.2).

### Clips offline (red)

See [section 5, "If clips are red"](#if-clips-are-red-or-say-media-offline).

### The EditKaro script isn't in the menu, or nothing happens when you click it

This happened on your laptop (Fedora 43, the free DaVinci Resolve 21.2, 26 Nov 2026). It took four rounds to find,
so here is the whole story and what to do if it ever comes back, on Linux, Windows or a Mac.

**What we found** (details for Claude: `docs/research.md`, section 15):

| What you see | Why | What EditKaro does about it now |
|---|---|---|
| Workspace → Scripts → Edit says **"No Scripts"** while you are on the **Cut** page | Resolve lists scripts from its "Edit" folder only on the **Edit** page | the script is in the **"Utility"** folder, which Resolve lists on **every** page |
| Even on the Edit page: **"No Scripts"**, though the file is there | this Resolve **doesn't list Python scripts at all** (a Lua test script showed up, a Python one didn't), even though Resolve 21.2 comes with its own Python | the script is **Lua** (`EditKaro.lua`), which every Resolve runs |
| EditKaro is in the menu, you click it, **nothing happens** | inside Resolve, a script **can't read or write files**: Lua's file tools (`io`) are missing, and Resolve's own (`bmd.readfile`) didn't work either | `export` writes your whole plan **inside** the script, so it needs no file |

**If it happens again: check these in order.**

1. **Did you restart Resolve after the first export?** Resolve looks for scripts only when it starts. (After later
   exports no restart is needed: the menu entry stays the same, Resolve reads the file fresh each time you click.)
2. **Is the file there?** It should be:
   - Linux: `~/.local/share/DaVinciResolve/Fusion/Scripts/Utility/EditKaro.lua`
   - Windows: `%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Utility\EditKaro.lua`
     (paste that into the File Explorer address bar)
   - Mac: `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Utility/EditKaro.lua`

   If it's missing, run `python run.py export <project>` again: it puts the script there.
3. **Open the Console first, then click EditKaro.** Workspace → Console (or **F6**), leave it open, then Workspace →
   Scripts → EditKaro. The first line says what the script can see, for example
   `started (Lua 5.1; resolve table, ... io nil)`, and every step and any error follow. **Send Claude a screenshot of
   it.** A line `resolve nil` (and no other way found) means Resolve didn't give the script its connection: tell
   Claude, that is new.
4. **Look in Resolve's own log** when the Console shows nothing: a crashing script writes its error there, with the
   line number (that is how `attempt to index global 'io'` was found). Search it for `EditKaro`:
   - Linux: `~/.local/share/DaVinciResolve/logs/ResolveDebug.txt` (checked on your laptop);
   - Windows and Mac: **Help → Create Diagnostics Log on Desktop** (on a Mac the menu is called **DaVinci Resolve**)
     saves a ZIP of all of Resolve's logs to your desktop; `ResolveDebug.txt` is inside. (Where the log itself lives on
     Windows and Mac wasn't confirmed: a guide names `~/Library/Application Support/Blackmagic Design/DaVinci
     Resolve/Logs` on a Mac. The ZIP always works.)
5. **Test what kinds of script your Resolve runs.** Ask Claude to put two one-line test scripts (one Lua, one
   Python) in the Utility folder, restart Resolve, and look at Workspace → Scripts: the ones listed are the ones it
   runs. (Clicking the Lua test only prints one line in the Console.)
6. **The way that never needs a script:** File → Import → Timeline → `resolve/timeline.xml`, ticking "Automatically
   import source clips into media pool" and **"Use Sizing Information"** (section 5). Everything comes in: cuts with
   their zooms, B-roll and the purple cards, text, sounds, markers. Only the tracks have no names.

**On Windows, think of it the same way.** Nothing above is Linux-only: the menu rules (Utility on every page, a page's
folder only on that page) and the locked-down scripts are Resolve's own, so the Lua script with the plan inside works
the same. Two Windows differences: you don't need edit copies (Resolve on Windows reads phone video directly:
`export <project> --originals`), and Resolve may list Python scripts there (Windows Resolve ships its own Python too):
the Lua one still works. Not yet tried on Windows (0.14.0 was checked by reading and by tests that pretend to be
Windows): a file path with Hindi letters in it (if a clip comes in offline, rename the folder to English letters and
export again), and Resolve giving a file's path back with other slashes or capitals (the button treats
`C:\Users\...` and `c:/users/...` as the same file, so a second click imports nothing twice).

### No coloured markers, or no notes

Try `timeline.xml` instead of `timeline.otio` (section 5), and tell Claude. How markers come into
Resolve on Linux is still on the to-test list.

### Linux-only messages

| Message | Fix (run it yourself) |
|---|---|
| "Unsupported GPU processing mode" | `sudo setsebool -P container_use_devices=true`, then start Resolve again |
| "unresolvable CDI devices" | `sudo systemctl restart nvidia-cdi-refresh.service`, then start Resolve again |
| Resolve doesn't use the NVIDIA card any more | Restart the computer. If it stays, tell Claude |

### Windows-only messages (0.14.0)

| Message | What to do |
|---|---|
| "DaVinci Resolve is not installed" though it is | it is in another folder: write the path of `Resolve.exe` into `settings.json` as `"resolve_app"` |
| The clean-up says "N file(s) could not be deleted: another program has them open" | close Resolve (and any video player), then say "clean up" again: Windows can't delete a file a program has open |
| "... is open in another program (DaVinci Resolve or a video player?)" | the same: close it and run the step again |
| "voice-part-01.wav is open in DaVinci Resolve: it keeps the voice as it was cleaned before" | close Resolve and say "export again": the newly cleaned voice comes in |
| Resolve doesn't start by itself | start it from the Start menu; then Workspace → Scripts → EditKaro as usual |

When you ask for help, give Claude the exact message, and what you clicked just before it.

---

Sources and dates for the facts on this page (codec list, minimum computer, install steps, import
behaviour) are in [research.md](research.md), topics 1–3. Things still to test by hand are in its
section 9.
