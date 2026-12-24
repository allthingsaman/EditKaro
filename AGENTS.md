# EditKaro for AI coding agents (other than Claude Code)

EditKaro edits a raw talking-head recording into a clean first cut and a DaVinci Resolve timeline.
It was built for Claude Code (`CLAUDE.md`, `.claude/skills/edit-video/SKILL.md`), but any agent that
can run shell commands, read files and write a JSON file can drive it.

## The workflow (Phase 1)
1. Setup once: `git clone https://github.com/allthingsaman/EditKaro.git EditKaro` (on Windows in `C:\Users\<you>`,
   never in a OneDrive folder), then `py -3.13 install.py` on Windows, `python3 install.py` on Linux, `python3.13
   install.py` on a Mac. Its last lines say whether DaVinci Resolve and PostKaro (the optional posting app,
   https://github.com/allthingsaman/PostKaro) are installed: ask the owner before installing either.
2. `python run.py ingest "<file 1>" ["<file 2>" ...] --name <project>`: files in recording order. It
   transcribes too (heavy: run in the background; one heavy job at a time).
3. `python run.py takes <project>`, then read `output/<project>/takes.txt`.
4. Write `output/<project>/cut.json`, deciding every group. Rules and format:
   `.claude/skills/edit-video/references/deciding-takes.md`. Most important: never remove a line said
   only once; when unsure keep it and set `"sure": false`.
5. `python run.py cut <project> --check` until it prints no PROBLEM, then `cut`, `export`, `qa`. Then the caption
   check: `python run.py captions <project>`; fix only wrong names and numbers with `fixword <project> "wrong" "right"
   --at <second>` (never guess a name), and `export` again. Then `python run.py resolve <project>`: it opens DaVinci
   Resolve, where the owner clicks Workspace > Scripts > EditKaro. A video file (`render`) only when he asks for one.
6. Tell the owner the lengths, the unsure items, what `resolve` printed is left for him, and where `review.md` and
   `resolve/` are. Changes: `keep <project> 12`, `remove <project> 3:12-3:15`.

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
- YouTube asks for a login (`!! YOUTUBE NEEDS A NEW LOGIN FILE`): ask the owner at once, in a message of its own, with the
  steps it prints; then `python run.py login "<the path>"`. Never show or commit what is in that file.
- Run the tests after changing code: `python run.py test` (and `--full`).

Docs: `docs/README.md` (start there), `docs/architecture.md` (how the code works).
