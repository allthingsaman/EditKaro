# Spec 007: Windows and Resolve fixes

Read [task.md](task.md) first. This spec is a plan, not a contract: a better way found while building wins (write it
under "Changes while building").

## What we know

### Research (2026-12-15)
- **Writing a file from a Resolve script.**
  - Plain Lua `io.open(path, "w")` works in Resolve's Lua scripts. Fusion's `bmd.writefile(path, table)` writes a
    table as a `.setting` file.
  - On his Windows nothing was written, and the cause is not known yet. Candidates:
    - the folder `~/.cache/editkaro/resolve-snapshots` doesn't exist, and `bmd.writefile` doesn't create folders;
    - `~` or `/` isn't expanded on Windows;
    - `bmd.writefile` fails silently.
  - Find the real cause first (step 1 below) before changing the way it writes.
- **The render quality from a script.**
  - Resolve's scripting README (in Resolve's `Developer/Scripting` folder; **not present on his install**, so check
    it on another install or the Blackmagic forum) describes `SetRenderSettings({"VideoQuality": ...})`:
    - `0` = automatic;
    - a number `1..MAX` = the bit rate (in Kb/s, as the Deliver page shows it);
    - or "Least" / "Low" / "Medium" / "High" / "Best".
  - Which of these apply depends on the codec. Newer versions also have `"EncodingProfile"` and `"MultiPassEncode"`.
  - This is from memory of the README and forum posts: **verify on his Resolve with one click** (step 4) before
    relying on it.
- **YouTube's recommended upload bit rates (SDR, H.264; support.google.com/youtube/answer/1722171):**
  - 1080p: 8 Mb/s (24-30 fps), 12 Mb/s (48-60 fps);
  - 1440p: 16 / 24 Mb/s;
  - 4K: 35-45 / 53-68 Mb/s.
  - Use VBR, 4:2:0 and the same frame rate as the recording.
  - His choice, CBR 80,000 Kb/s, is above these, which is fine for upload quality and makes bigger files.

### The code today
- **p:** `editkaro/resolve_save.lua` writes with `bmd.writefile` to `OUT_DIR` = `CACHE/resolve-snapshots`.
  `editkaro/learn.py` reads `*.setting` files there (`read_snapshot` ~277, the glob ~295) and parses Lua tables (~88,
  ~250).
- **q:** `editkaro/bgblur.py` `make()` always joins the pieces and calls `replace_file(tmp, dst)`, even when nothing
  changed. With Resolve holding `dst`, the replace fails and `.tmp.mov` stays.
- **r:**
  - `editkaro/resolve_build.lua` (~168-200) sets only `SetCurrentRenderFormatAndCodec` and
    `SetRenderSettings({SelectAllFrames, TargetDir, CustomName})`.
  - `editkaro/handoff.py` (~14, ~40-49 with the ProRes 422 Proxy rate 0.58, ~245) prints "your disk is nearly full
    ... free Resolve on Linux" on every system.
- **s:** `bgblur.make()` loads project.json at its start and saves that old copy at its end (~668). Any change made
  meanwhile (here `video_name`, from `storyboard --name`) is lost. `turn_off` (~826) reads and saves at once (fine).

## The plan
1. **p, find the cause.**
   - Add a "EditKaro check saving" step to the save script (or a tiny separate script). It prints to Resolve's
     Console: the folder path as Lua sees it, whether the folder exists, whether `bmd.writefile` returns true, and
     whether `io.open` on the same path works.
   - He clicks it once (Workspace > Scripts) and pastes the Console lines, or Claude reads `resolve-build.log` if the
     script also writes there.
2. **p, the fix.**
   - Make the folder (`bmd.createdir`, or create it from Python before Resolve opens: `resolve` already runs first).
   - Write the text with `io.open` (the text from `bmd.writestring(tbl)` if it exists, else a small Lua serializer
     that `learn.py` can read).
   - Read the file back, and print "Saved your edit: <path>" or the reason it failed.
   - Keep `.setting` and the format `learn` reads.
3. **q, skip when unchanged.**
   - Keep a small state file next to the blur copies: the inputs' sizes and times, the strength, the mask settings,
     and the pieces.
   - When all match and the copy exists, print "nothing changed" and stop before joining.
   - When `replace_file` fails, remove the `.tmp`, and print "Resolve is using the blur copy: close Resolve, then run
     blur again" (not a crash).
4. **r, the size and the quality.**
   - handoff.py: show the Linux warning only on Linux. On Windows and Mac, print the MP4's size: kbps x seconds / 8.
   - settings `"export_kbps"`:
     - the default is YouTube's top for the resolution and frame rate (1080p30 8,000; 1080p60 12,000; 1440p 16,000 /
       24,000; 4K30 45,000; 4K60 68,000);
     - his `settings.local.json` gets 80,000 (his choice);
     - `0` leaves it to Resolve.
   - resolve_build.lua: after the codec is set, `SetRenderSettings({VideoQuality = kbps})`. Read the setting back
     (`GetRenderSettings` / the current preset) and log it. If Resolve refuses, log it and carry on (warn, never
     block).
   - He clicks the button once and checks the Deliver page.
5. **s, fresh before saving.** Add `update_project(pdir, changes)` in common.py: read, change, write. Use it in
   `bgblur.make()` and in any other long step that saves project.json after slow work. Grep for
   `save_json(pdir / 'project.json'` and fix each one that saved an old copy.

## Tests
- **Unit tests:**
  - p: the serializer's output is read back by `learn.read_snapshot` (a made-up timeline table);
  - q: a second `make()` with the same inputs returns "nothing changed" without calling ffmpeg (mock it); a failing
    `replace_file` leaves no `.tmp`;
  - r: the size message on Windows (mock `sys.platform`) and the kbps for 1080p30 and 4K60;
  - s: project.json changed during a mocked `make()` keeps both changes.
- **On his computer** (two clicks; tell him exactly what to click):
  - "EditKaro save my edit" → `learn --look` (or the command that lists saved edits) shows it;
  - the button → the Deliver page shows the quality.
- **fresh-test stays untouched:** test the blur on a copy with a short raw stretch, or with mocks.

## Docs to update
- `docs/` on Resolve and saving his edit (find it from `docs/README.md`).
- `docs/usage.md` (`export_kbps`).
- `docs/test.md` (the two clicks).
- CHANGELOG.md.
- `docs/research.md`: the bit-rate choice, with the YouTube source.

## Cost and risk
- **Time:** about 2 hours, plus his two clicks.
- **Risk:** `VideoQuality` behaving differently in his Resolve version. It is logged, never fatal.

## Changes while building
- **p:** the old test ran the script with no `io` at all (as Resolve may), so the fix does not rely on `io.open`: it
  tries `io.open`, `bmd.writefile`, and `bmd.writefile` with `/` slashes, each checked by reading the file back
  (`io` or `bmd.readfile`). A small Lua serializer (the one to read back with `learn`) is used for the `io.open` try.
  No separate check script: the first Console line says what this Resolve has. The folder is made by Python
  (`resolve` and `export` already do it).
- **q:** the check runs before the model and the encoder probe load (the encoder asks ffmpeg), so "nothing changed"
  really takes a second. The state is stored per recording in `blur/blur.json` (`src` size and date, `spans`).
- **r:** `"export_kbps"` is `"auto"` by default (a number or `0` also work); the size line is printed by `resolve`;
  `VideoQuality` is set only for MP4 (not for the big Linux formats). The Python copy of the button
  (`resolve_build.py`) got the same.
- **s:** `update_project` also replaces the old-copy saves in `transcribe`, `final` and `post`.

