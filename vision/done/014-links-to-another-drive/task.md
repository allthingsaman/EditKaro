# 014: EditKaro's material on another drive

- **Status:** done (17 Dec 2026)
- **Kind:** bug fix
- **Asked:** 2026-12-17, your message: "only 19 GB is free on my main disk C ... move the material from disk C to disk D
  ... make a folder only for EditKaro, where from now on you download EditKaro material only there"
- **Approved:** 2026-12-17, the move itself was your ask. The two fixes were made at once, without waiting for a separate
  yes: the move had made the clean step's safety check blind (it could have offered to delete clips your projects use),
  and GitHub's Windows check failed on the same mistake.
- **Spec:** [spec.md](spec.md)

## What you want
Everything EditKaro downloads or makes lives on D (your edits, the B-roll library, your recordings, the files you send
from your phone), in one folder you won't touch, and keeps working exactly as before.

## Why
C had 19 GB free. After the move, `library --clean` saw 0 of the files your projects use (405 before), and `learn`
would have mistaken your own clips for clips you added. GitHub's Windows check failed on the same mistake (8 tests).

## Done when
- `python run.py library` reads the whole library through the link; `library --clean` sees the files your projects use.
- GitHub's Windows check passes.
- `python run.py test --full` passes; the new test uses a made-up Ramayan library and a real folder link.

## The way back
Move the folders back and delete the links (`rmdir`, never a delete that goes inside). The fixes need no switch: they
only make two spellings of one file count as one.

## Not in this task
- A setting in settings.json for the folders (the environment variables `EDITKARO_CACHE` and `EDITKARO_OUTPUT` exist).
- The speech models (`~/.cache/huggingface`, shared with ClipKaro) stay on C.

## Result
- **The move (17 Dec):** `D:\EditKaro\output` (15.4 GB), `D:\EditKaro\cache` (4.1 GB), `D:\EditKaro\raw` (5.1 GB),
  `D:\EditKaro\from-phone` (12 files); each copied, compared (files and bytes), then a junction left at the old place.
  C went from 19.1 GB to 43.6 GB free. The library's memory needed no change: it names its files from its own folder.
- **The fixes:** `library_files.project_refs` knows the library by every name (as given, and where it really is);
  `learn.norm` compares files by where they really are. Both cases reproduced here by running the tests through a
  folder link (the 6 `learn` failures exactly as on GitHub), then passing. The docs test failed on GitHub because git
  keeps no empty folder: `vision/pending/.gitkeep`.
- Docs: `docs/installation.md`, "Short of space? Another drive".
