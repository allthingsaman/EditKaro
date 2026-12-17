# Spec 014: EditKaro's material on another drive

Read [task.md](task.md) first. Built at once (see task.md, "Approved").

## What we know
### Research
- A Windows directory junction (`mklink /J`) points one folder at another, also on another local drive, and needs no
  administrator. Programs that open a path through it reach the files on the other drive; Python's `Path.resolve()` and
  `os.path.realpath()` return where the files really are.
- GitHub's Windows computers keep their temporary folder under a short name (`C:\Users\RUNNER~1\...`), which
  `resolve()` writes out in full: the same mistake as a junction, without one.

### The code today
- `editkaro/library_files.py`, `project_refs()`: looked for the library's folder in the projects' files only under
  `lib.resolve()`. Projects name it as it was given (`C:\Users\<you>\.cache\editkaro\assets\...`), so after the move it
  found none of them: `library --clean` would have offered files a project uses.
- `editkaro/learn.py`, `norm()`: tidied a path's spelling without looking where it leads, so one file under two
  spellings counted as two (on GitHub: 6 failed tests).
- `tests/test_docs.py`: walks `vision/pending/`, which git doesn't keep when empty.
- `editkaro/library.py` keeps paths inside the library relative to its folder: nothing to change there.

## The plan
1. Move each folder with robocopy; compare the number of files and the bytes; rename the old one, make the junction,
   read the files through it, then delete the old one. Nothing deleted unless every check passes.
2. `project_refs()`: the library's folder as given, as an absolute path and where it really is.
3. `norm()`: `os.path.normcase(os.path.realpath(...))`, cached.
4. `vision/pending/.gitkeep`.

## Tests
- `tests/test_library.py`: a project names a library file through a real folder link, another by its real place;
  both are kept.
- The tests of `learn`, the library and the docs run through a folder link (the temporary folder behind a junction):
  the same 6 failures as on GitHub before the fix, none after.

## Docs to update
`docs/installation.md` ("Short of space? Another drive"), CHANGELOG.md (2.1.1), CLAUDE.md, README.md.

## Cost and risk
An hour. Risk: deleting the old copies; only after the checks, and a junction is removed with `rmdir` only.

## Changes while building
None.
