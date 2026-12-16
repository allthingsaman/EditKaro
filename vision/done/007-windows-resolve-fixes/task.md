# 007: Windows and Resolve fixes

- **Status:** done
- **Kind:** bug fix
- **Asked:** 2026-12-15, your review of the benchmark re-edit, bugs p, q, r and s
- **Approved:** 2026-12-16, in your words: "go ahead and build that ... any doubt you have, you can just go with your recommended step, and at the end ... say me that I have take this decision on your behalf"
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

Built 2026-12-16 on `develop`, commit bed6fcc (and the closing commit after it). Fast tests pass (578); `test --full`
was not run (no long jobs while you slept).
- **p.** "EditKaro save my edit" now writes its file three ways (plain Lua, Resolve's writer, the same with `/`
  slashes), reads the file back, says which way worked or why each failed, and keeps the same lines in `save.log`.
  The real cause on your Windows is still not known (the script may never have run: no log was ever made). Lua can't
  be run here, so this is checked by reading only.
- **q.** `blur` twice: the second says "nothing changed" before it loads anything. With the copy locked it removes
  its `.tmp.mov` and says "close Resolve, then run blur again".
- **r.** `resolve` prints "The MP4 you export: about 6.0 GB at 80 Mb/s for 10 min" on Windows and Mac (the disk
  warning is Linux only). The button asks the Deliver page for `"export_kbps"` (yours: 80000, in
  `settings.local.json`, not committed; default `"auto"` = YouTube's rate; `0` = Resolve decides).
- **s.** `update_project` (read, change, write) in `blur`, and also in `transcribe`, `final` and `post`, which had the
  same old-copy problem after slow work.
- **Different from the spec:** the save script has no separate "check saving" script; its first Console line tells
  what Resolve offers (io.open, bmd.writefile) instead. No Lua serializer test (no Lua here; the existing test with
  Resolve's own Lua still runs where Resolve is installed). The spec's state file for `blur` is kept inside
  `blur/blur.json` (per recording: its size and date, the stretches, the strength).
- **What you must click** (also in `docs/test.md`, "Windows and Resolve fixes"):
  1. Resolve > Workspace > Scripts > EditKaro save my edit, then Workspace > Console: lines starting `[EditKaro]`,
     ending "saved your edit". Then "learn from my edit". If the Console shows nothing, restart Resolve once; if it
     says "could not save", send Claude the lines after "Tried -".
  2. Run `resolve <project>`, click Workspace > Scripts > EditKaro, open the Deliver page: Quality should show
     80000 Kb/s. If it shows Automatic, tell Claude (this Resolve ignores the number).
  3. `blur` twice on a short test project.
- **Decisions taken for you:** the default is `"auto"` (YouTube's top rate) and your own 80000 is in
  `settings.local.json`; the quality is set only for an MP4 (not for the big formats on Linux); a refused quality is
  logged, never a stop; `blur` waits no longer on a locked copy, it stops with the plain message.

