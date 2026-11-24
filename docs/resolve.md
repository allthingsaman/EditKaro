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

- **The zoom-ins at jump cuts are only in `clean.mp4`.** The Resolve timeline has plain cuts. Add
  zooms in Resolve if you want them.
- **The sound in Resolve is your original sound level.** It is not the evened -14 LUFS of
  `clean.mp4`. Section 8 evens it at the end.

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

### 3.1 On Fedora 43 (your laptop), with davincibox

Resolve is built for a different Linux (Rocky Linux). On Fedora it runs inside a **box**: a small,
separate Linux called **davincibox**. The box holds everything Resolve needs and doesn't change your
Fedora.

Three helpers do this:
- **distrobox** makes and opens the box;
- the **NVIDIA Container Toolkit** lets the box use your NVIDIA card;
- **lshw** lets the setup script see that you have an NVIDIA card.

#### Step 0: check two things (no password needed)

```bash
nvidia-smi              # should name your RTX 3050 and a driver version
mokutil --sb-state      # "SecureBoot disabled" or "enabled"
```

- On 2026-11-17 your laptop showed driver **580.178.04** and **Secure Boot disabled**. Both are
  fine: Resolve 21 needs driver 580.119.02 or newer. Go to Step 1.
- If `nvidia-smi` doesn't work, or Secure Boot is enabled, do [3.1.1](#311-only-if-needed-nvidia-driver-and-secure-boot)
  first.

#### Step 1: download Resolve

1. Open https://www.blackmagicdesign.com/products/davinciresolve in a browser.
2. Click **Download**. Choose **DaVinci Resolve** (the free one, *not* "Studio"), then **Linux**.
3. Blackmagic asks for a short form (name, email, country). Fill it in to start the download.
4. Save the zip file in your **Downloads** folder.

#### Step 2: run these yourself (they need your password)

Claude never runs `sudo` for you. Copy this whole block into a terminal. Type your password when
asked.

```bash
# 1. NVIDIA Container Toolkit: lets the box use your NVIDIA card
curl -s -L https://nvidia.github.io/libnvidia-container/stable/rpm/nvidia-container-toolkit.repo | sudo tee /etc/yum.repos.d/nvidia-container-toolkit.repo
sudo dnf install -y nvidia-container-toolkit
# 2. Describe the card to boxes, now and again after every driver update
sudo systemctl enable --now nvidia-cdi-refresh.path nvidia-cdi-refresh.service
# 3. distrobox makes the box; lshw lets the setup script see the NVIDIA card
sudo dnf install -y distrobox lshw
# 4. Allow your user account to use the graphics card
sudo usermod -aG render,video "$USER"
```

Then **log out and log in again** (or restart). Step 4 only takes effect after that.

#### Step 3: build the box and install Resolve (no password needed)

```bash
# 5. Check: the card is visible to boxes (you should see nvidia.com/gpu=all)
nvidia-ctk cdi list
# 6. Get davincibox
git clone https://github.com/zelikos/davincibox.git ~/davincibox
# 7. Unpack the Resolve download (use the real file name; Tab completes it)
cd ~/Downloads && unzip DaVinci_Resolve_21.2_Linux.zip
chmod +x DaVinci_Resolve_*_Linux.run
# 8. Build the box and install Resolve inside it (takes a while: it downloads the box first)
bash ~/davincibox/setup.sh ~/Downloads/DaVinci_Resolve_21.2_Linux.run
```

What you should see:

- Early on: **"Nvidia GPU detected."** If it says "No NVIDIA GPU detected", stop and see "Setup
  didn't see the NVIDIA card" in the table below.
- A long download (the box), then Resolve's installer. If an installer window opens, accept the
  licence and click through.
- At the end, **DaVinci Resolve** appears in your app menu. Start it from there.

#### 3.1.1 Only if needed: NVIDIA driver and Secure Boot

Skip this part if Step 0 was fine. Otherwise run it yourself, before Step 2:

```bash
# Only if Secure Boot is enabled: do this BEFORE installing the driver
sudo dnf install -y kmodtool akmods mokutil openssl
sudo kmodgenca -a
sudo mokutil --import /etc/pki/akmods/certs/public_key.der
#   -> restart; on the blue "MOK management" screen choose "Enroll MOK", confirm, and type the password you just set

# Only if nvidia-smi doesn't work: the NVIDIA driver from RPM Fusion
sudo dnf install -y https://mirrors.rpmfusion.org/free/fedora/rpmfusion-free-release-$(rpm -E %fedora).noarch.rpm https://mirrors.rpmfusion.org/nonfree/fedora/rpmfusion-nonfree-release-$(rpm -E %fedora).noarch.rpm
sudo dnf install -y akmod-nvidia xorg-x11-drv-nvidia-cuda
#   -> wait 5 minutes (the driver is being built), then restart
```

#### Known problems and their fixes (Fedora + davincibox)

| What you see | What to do (run it yourself) |
|---|---|
| Setup didn't see the NVIDIA card | Make the box by hand, one line at a time: `distrobox rm -f davincibox` (removes a box made without the card, if any), then `distrobox create -i ghcr.io/zelikos/davincibox:latest --additional-flags "--device nvidia.com/gpu=all" -n davincibox`, then `cd ~/Downloads && ./DaVinci_Resolve_21.2_Linux.run --appimage-extract`, then `distrobox enter davincibox -- setup-davinci squashfs-root/AppRun distrobox`, then `rm -rf squashfs-root` |
| "unresolvable CDI devices nvidia.com/gpu=all" | The card description is out of date (often after a driver update): `sudo systemctl restart nvidia-cdi-refresh.service`, then start Resolve again |
| Resolve says "Unsupported GPU processing mode" | `sudo setsebool -P container_use_devices=true`, then start Resolve again |
| No sound, or Fairlight records silence | `distrobox enter davincibox -- sudo dnf install -y alsa-plugins-pulseaudio`, then restart Resolve |
| Sound broke after a Fedora update | Known on Fedora 43 after a WirePlumber update. Restart the computer; if it stays, tell Claude |
| Resolve stopped using the NVIDIA card after the box restarted | A known open problem. Restart the computer; if it stays, tell Claude |
| Black or invisible screen after an NVIDIA driver update | Seen with one newer driver. Tell Claude the driver version (`nvidia-smi`) |

**Keeping it up to date:**

- **The box's parts:** `distrobox enter davincibox -- sudo dnf update -y`.
- **A new Resolve version:**
  1. First back up your projects. In Resolve's Project Manager, right-click a project →
     **Export Project…**. This saves a `.drp` file.
  2. Run `bash ~/davincibox/setup.sh upgrade`.
  3. Run `setup.sh` again with the new `.run` file, as in Step 3.

### 3.2 On Windows

1. Download **DaVinci Resolve** (free) for **Windows** from
   https://www.blackmagicdesign.com/products/davinciresolve (same form as above).
2. Run the installer. Keep the default choices. Restart if asked.
3. Keep your NVIDIA driver up to date. Resolve 21 asks for the NVIDIA **Studio** driver 581.57 or
   newer.
4. **No edit copies are needed.** On Windows, Resolve reads your phone files directly.
   `python run.py export <project>` points the timeline at your original files.
   - If your recording has a variable frame rate, EditKaro makes copies anyway and tells you why.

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

### The one-click build (after Phase 4, polish)

Once EditKaro has added zooms, text, sound effects and music (`polish`), the surest way in is a script that builds
the whole timeline inside Resolve. `python run.py export <project>` puts it in Resolve's Scripts folder for you
(on Linux: `~/.local/share/DaVinciResolve/Fusion/Scripts/Edit/EditKaro.py`) and writes
`output/<project>/resolve/edit.json`.

1. Open Resolve and make (or open) a project. Go to the **Edit** page.
2. Open the menu **Workspace → Scripts → EditKaro**.
3. Wait a few seconds. A new timeline appears, named after your video:
   - **V1 "You"**: your clips; the **punch-ins** are set in the Inspector (Zoom and Position), so you can change
     or remove any of them;
   - **V2 "B-roll"**: the B-roll (a side picture sits in its box beside you);
   - **V3 "Text"**: the text pop-ups, as see-through pictures;
   - **V4 "Logo"**: your logo;
   - **A1 "Voice"**, **A2 "Music"** (already lowered under your voice), **A3 "Sound effects"**;
   - every marker with its colour, note and length.
4. Workspace → Console shows what it did ("built ...: 92 clips, 38 zooms and boxes set, 18 markers") and anything it
   couldn't place.

It builds from your **latest export**. Running it again makes a second timeline ("... 2"); nothing is deleted. On
Linux, make the edit copies first (4.3) so the clips aren't offline. A script works in the free Resolve when you start
it from inside Resolve, as here.

**The other way, without the script:** File → Import → Timeline → `timeline.xml`, and **tick "Use Sizing
Information"** in the window that appears: then the punch-ins come in as zooms too. (`timeline.otio` brings every
track and marker, but not the zooms.)

### If clips are red or say "Media Offline"

**Offline** means Resolve can't find the file at the place the timeline says. Try these in order:

1. **Check the files are still there.** On Linux: `output/<project>/resolve/media/`. On Windows or
   Mac: your original recording.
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
| **Purple** | B-roll (other pictures over your voice) is still needed here (Phase 3). | Add it later |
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

To **render** means to turn the timeline into one finished video file. This happens on the
**Deliver** page (the last button at the bottom).

### 8.1 On Windows or Mac

1. Click **Deliver** at the bottom.
2. At the top left (Render Settings), click the **YouTube** preset and choose **1080p**.
3. Set **Filename** and **Location** (Browse).
4. Click **Add to Render Queue** at the bottom of that panel.
5. In the **Render Queue** on the right, click **Render All**.
6. Upload the `.mp4` to YouTube.

### 8.2 On Linux (the free version)

**Plainly: the free Resolve on Linux can't make H.264 or H.265 video.**
- Blackmagic's codec list says making H.264 or H.265 on Linux needs **Studio *and* an NVIDIA card**,
  both together. Your NVIDIA card alone isn't enough.
- The YouTube preset uses H.264, so expect it to be missing or to fail.
- Resolve could make AV1 with an NVIDIA card, but only on cards that have an AV1 encoder (RTX 40
  series and newer). Your RTX 3050 doesn't.

So you make a high-quality `.mov` in Resolve, then turn it into a YouTube MP4 with ffmpeg. That is one
command.

**In Resolve:**

1. Click **Deliver** at the bottom.
2. At the top left, click **Custom Export**.
3. **Video** tab:
   - **Format:** QuickTime
   - **Codec:** DNxHR SQ (or Apple ProRes 422 LT)
   - **Resolution:** the same as your timeline (for example 1920 x 1080)
   - **Frame rate:** the same as your timeline
4. **Audio** tab: keep **Export Audio** ticked. **Codec:** Linear PCM.
5. **File** tab: Filename, for example `my-review-master`. Location: for example your project's
   `output` folder.
6. **Add to Render Queue**, then **Render All** on the right.

**Then, in a terminal, in the folder with that file:**

```bash
ffmpeg -i "my-review-master.mov" -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p -af loudnorm=I=-14:TP=-1.5:LRA=11 -c:a aac -b:a 320k -ar 48000 -movflags +faststart "my-review-youtube.mp4"
```

What the parts mean:

- `-c:v libx264 -preset slow -crf 18`: H.264 picture at very good quality. This is YouTube's
  recommended codec.
- `-pix_fmt yuv420p`: the colour format YouTube expects.
- `-af loudnorm=I=-14:TP=-1.5:LRA=11`: evens the sound to -14 LUFS, the same loudness as
  `clean.mp4`. If you already set the loudness yourself in Resolve, delete this part.
- `-c:a aac -b:a 320k -ar 48000`: AAC sound at 48 kHz, YouTube's recommended sound.
- `-movflags +faststart`: lets YouTube start processing sooner.

It uses the processor (CPU), so a 20-minute video can take a while. To use the NVIDIA card instead
(faster, the same settings EditKaro uses for `clean.mp4`), replace `-c:v libx264 -preset slow -crf 18`
with `-c:v h264_nvenc -preset p6 -tune hq -rc vbr -cq 23 -b:v 0`.

Upload `my-review-youtube.mp4`. You can delete the big `.mov` afterwards.

(YouTube also accepts the DNxHR `.mov` directly, but it is huge, about 62 GB per hour at 1080p30, so
uploading takes much longer.)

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
4. **Linux, inside the box:** run
   `distrobox enter davincibox -- sudo dnf install -y alsa-plugins-pulseaudio`, then restart Resolve.
   After some Fedora sound updates a full restart of the computer helps.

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

### No coloured markers, or no notes

Try `timeline.xml` instead of `timeline.otio` (section 5), and tell Claude. How markers come into
Resolve on Linux is still on the to-test list.

### Linux-only messages

| Message | Fix (run it yourself) |
|---|---|
| "Unsupported GPU processing mode" | `sudo setsebool -P container_use_devices=true`, then start Resolve again |
| "unresolvable CDI devices" | `sudo systemctl restart nvidia-cdi-refresh.service`, then start Resolve again |
| Resolve doesn't use the NVIDIA card any more | Restart the computer. If it stays, tell Claude |

When you ask for help, give Claude the exact message, and what you clicked just before it.

---

Sources and dates for the facts on this page (codec list, minimum computer, install steps, import
behaviour) are in [research.md](research.md), topics 1–3. Things still to test by hand are in its
section 9.
