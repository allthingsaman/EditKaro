# Vision: what EditKaro does next

Every new piece of work starts here as a **task** and a **spec**, before any code is written. Together they make a
record you can look back on: what was asked, why, how it was built, and what came out different.

```
vision/
  README.md        this page: how it works, and the list of every task
  _template/       task.md and spec.md to copy for a new task
  pending/         tasks not built yet
  done/            tasks built and tested (moved here, never deleted)
```

Each task is a folder named `NNN-short-name` (for example `003-your-links-first`). The number stays the same for life,
including after the folder moves to `done/`.

## task.md and spec.md

- **task.md: what you want.** In your words where possible: what, why (what happened), "done when" (how we know it
  works), the way back. One page. You read this one.
- **spec.md: how it will be built.** What was found online (with links), the code as it is today, which files change
  and how, the tests, the docs to update, the cost and the risks. A fresh Claude Code window builds from it. You can
  skip it.

**A spec is a plan, not a contract.** If the builder finds a better way (a newer library, a simpler design, a fact the
spec got wrong), it takes the better way and writes it under "Changes while building", with why. A change to *what*
the task does (not *how*) needs your yes first (CLAUDE.md, rule 2).

## The life of a task

| Status | What happens |
|---|---|
| **waiting for yes** | You say what you want. Claude researches it and writes task.md and spec.md in `pending/`. |
| **approved** | You read task.md and say yes (or change it). The date and your words go in task.md. |
| **building** | A fresh window: "Build vision/pending/003-your-links-first". It reads that task and spec, builds on `develop` with a commit after every piece, adds tests, runs `python run.py test --full`. |
| **done** | It fills "Result" in task.md (date, commits, what came out different), moves the folder with `git mv` to `done/`, updates the list below and CHANGELOG.md. |
| **dropped** | You decide against it: it moves to `done/` with the reason, so the record stays. |

A task that turns out wrong later gets a new task. A done task is never rewritten, only its "Result" may get a note.

## Why one fresh window per task

A fresh window reads only CLAUDE.md, the task and the spec (a few thousand words), not a long conversation. That uses
much less of your Claude plan, and the work is easier to check. Say: **"Build vision/pending/NNN-name"**.

## A new idea

Tell Claude what you want ("new task: ..."). It takes the next number, writes task.md in your words, researches
online (rule 1), writes spec.md, adds a line to the list below, commits, and waits for your yes.

## The list

| # | Task | Kind | Status |
|---|---|---|---|
| 001 | [The cut catches every fumble](done/001-cut-catches-fumbles/task.md) | default | done |
| 002 | [Names checked early, every name gets a picture](done/002-names-early/task.md) | default | done |
| 003 | [Your links first](done/003-your-links-first/task.md) | default | done |
| 004 | [The hook and the graphics in it](done/004-hook-and-graphics/task.md) | default | done |
| 005 | [An action without words stays](done/005-action-without-words/task.md) | default | done |
| 006 | [Your preferences reach every helper](done/006-preferences-reach-helpers/task.md) | preference | done |
| 007 | [Windows and Resolve fixes](done/007-windows-resolve-fixes/task.md) | bug fix | done |
| 008 | [The critic hears the cut](done/008-critic-hears-the-cut/task.md) | proposed by Claude | done |
| 009 | [A faster full edit](done/009-faster-full-edit/task.md) | proposed by Claude | done (17 Dec; ideas 1-4, 6; idea 5 dropped) |
| 010 | [A B-roll library that remembers](done/010-broll-library/task.md) | default | done (17 Dec 2026, all five phases; search by meaning kept) |
| 011 | [Learning from every video, and smarter searches](done/011-learning-and-smart-search/task.md) | default | done (17 Dec 2026, all five phases) |
| 012 | [B-roll beyond YouTube: GIFs from anywhere, other video sites](done/012-beyond-youtube/task.md) | default | done (17 Dec) |
| 013 | [A README you can see](done/013-visual-readme/task.md) | docs | done (17 Dec); README work needs no task from now on |
| 014 | [EditKaro's material on another drive](done/014-links-to-another-drive/task.md) | bug fix | done (17 Dec, 2.1.1) |
| 015 | A thumbnail, titles and a description that earn the click | default | moved: EK-015 in Vishwakarma-HQ (23 Dec 2026) |

Tasks 001-007 come from your review of the benchmark re-edit (15 Dec 2026, project `fresh-test`: lessons a-s). The
suggested order: 007, 003, 001, 002, 004, 005, 006 (the fixes first, then the biggest gain). 008 and 009 are
Claude's ideas, each waiting for your yes. 010, 011 and 012 are your ideas of 16 Dec 2026 (in phases, one window each). 013 is your idea of 17 Dec 2026, before the next release.

**From 23 Dec 2026 new tasks are written in Vishwakarma-HQ** (the repo next to this one, `EditKaro/tasks/`), with the
tasks of your other projects. 015 was written here first and moved there as EK-015. This folder keeps 001-014 as
they were.
