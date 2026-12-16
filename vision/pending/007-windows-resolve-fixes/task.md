# 007: Windows and Resolve fixes

- **Status:** waiting for yes
- **Kind:** bug fix
- **Asked:** 2026-12-15, your review of the benchmark re-edit, bugs p, q, r and s
- **Approved:**
- **Spec:** [spec.md](spec.md)

## What you want
- **p.** "EditKaro save my edit" in Resolve really saves your edit on Windows. If it can't, the Console says why.
- **q.** `blur` does nothing when nothing changed. When Resolve holds the file, it cleans up after itself and says
  "close Resolve, then run blur again", instead of leaving a half-made file.
- **r.**
  - On Windows and Mac, `resolve` tells you the size of the MP4 you'll export, not the Linux warning about a full
    disk.
  - The EditKaro button sets the MP4's quality on the Deliver page (you set CBR 80,000 Kb/s by hand).
- **s.** `blur` no longer erases the video's name from project.json.

## Why
In the benchmark re-edit:
- "Save my edit" saved nothing: the saved-edits folder is empty on your computer, and Resolve's log was last written
  on 12 Dec.
- `blur` left a `.tmp.mov` while Resolve was open.
- The Deliver page had no quality set.
- The storyboard lost its name after `blur` ran.

## Done when
- p: one click on "EditKaro save my edit" in your Resolve writes a file that `learn` reads, or the Console prints the
  reason. This needs one click from you.
- q: `blur` twice in a row: the second run says "nothing changed" in a second. With the file locked, no `.tmp` is
  left behind.
- r: on Windows, `resolve` prints the MP4's size (for example "about 6 GB at 80 Mb/s for 10 minutes"). After the
  button runs, the Deliver page shows that quality. This needs one click from you.
- s: a test where project.json changes while `blur` runs: both changes are kept.
- `python run.py test --full` passes.

## The way back
- r: settings `"export_kbps": 0` leaves the quality to Resolve, as before.
- The others are plain fixes: the previous commit.

## Not in this task
Learning rules from a saved edit (`learn` already does that once p works).

## Result
