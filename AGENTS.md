# EditKaro for AI coding agents (other than Claude Code)

EditKaro edits a raw talking-head recording into a clean first cut and a DaVinci Resolve timeline.
It was built for Claude Code (`CLAUDE.md`, `.claude/skills/edit-video/SKILL.md`), but any agent that
can run shell commands, read files and write a JSON file can drive it.

## The workflow (Phase 1)
1. Setup once: `python install.py` (`python3` on Linux/macOS; `python3.13` on a Mac).
2. `python run.py ingest "<file 1>" ["<file 2>" ...] --name <project>`: files in recording order. It
   transcribes too (heavy: run in the background; one heavy job at a time).
3. `python run.py takes <project>`, then read `output/<project>/takes.txt`.
4. Write `output/<project>/cut.json`, deciding every group. Rules and format:
   `.claude/skills/edit-video/references/deciding-takes.md`. Most important: never remove a line said
   only once; when unsure keep it and set `"sure": false`.
5. `python run.py cut <project> --check` until it prints no PROBLEM, then `cut`, `render`, `export`, `qa`.
6. Tell the owner the lengths, the unsure items and where `clean.mp4`, `review.md` and
   `resolve/timeline.otio` are. Changes: `keep <project> 12`, `remove <project> 3:12-3:15`.

Long recordings: `takes` also writes `takes-parts/part-NN.txt`. If your agent can run helpers in
parallel, give each one part (instructions: `.claude/agents/editkaro-take-decider.md`) and join the
answers with `python run.py cut <project> --merge`. Otherwise decide the parts one after another into
one cut.json.

## Rules (the owner's)
- Never run `sudo`; give the owner the commands in one block.
- Commit locally only, when asked; never push; no AI co-author lines in commits.
- Never commit or upload anything in `output/` or the owner's footage.
- Hindi, Hinglish and English only.
- Ask before changing how something that works behaves; research before choosing a library.
- Run the tests after changing code: `python run.py test` (and `--full`).

Docs: `docs/README.md` (start there), `docs/architecture.md` (how the code works).
