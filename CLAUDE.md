# EditKaro

This repo edits a raw talking-head recording (one long take, mistakes and all) into a clean first
cut (or a full edit), and hands it to DaVinci Resolve, where the owner checks, finishes and exports it. When the user gives a raw video (or several parts
in order) and asks to edit it, clean it up, cut the retakes or make a first cut, **use the
`edit-video` skill** (`.claude/skills/edit-video/SKILL.md`) and follow it end to end.

Status: **all five phases are built (0.5.0: the clean cut, the style card, B-roll, polish, the review studio); 0.6.0
adds the first ideas from an AI-editing guide (sound effects before the word, the owner's own files in
`output/<project>/mine/`, edit instructions said while recording, `data/edit_cues.txt`; brand fonts); 0.7.0 the
storyboard; 0.8.0 `qa --listen`, captions, moving pop-ups; 0.9.0 vertical videos, `look`, built-in sounds, `style
--best`; 0.9.1-0.9.3 fixes from the owner's first own video, fan B-roll when nothing official, purple cards in
Resolve; 0.10.0 voice cleanup (`voice`, DPDFNet, chosen by ear); 0.10.2 the one-click button in Lua; 0.11.0 **Resolve
first**: no video saved unless asked, `resolve` opens Resolve, the button makes its own project, "v0"/"v1" timelines and
sets the Deliver page; 0.12.0 `final` (finds the export, makes the upload MP4) and `cleanup` (always asked); 0.12.1 the
jump zoom in Resolve, the finished-file checks in `final`; 0.13.0 `post` (texts, chapters, the Instagram teaser through
ClipKaro, PostKaro 0.11); 0.14.0 Windows (checked by reading and tests; the cleaned voice reaches Resolve without edit
copies; the owner's first real Windows run: `docs/test.md`, "Windows"); 0.14.1 the cleaned voice no longer 5 ms late in
the edit copies; **1.0.0 the first stable version** (2026-12-11, the owner's ask; Windows is his computer now): a real
Windows computer installs and tests it on every change (`.github/workflows/windows-check.yml`), and from ClipKaro: brands
(`run.py brand`), `settings.local.json`, free starter sounds, Hinglish caption spelling and the caption check (`run.py
captions`), YouTube's sign-in check (`editkaro/youtube.py`); no other creators' names on GitHub (style card channels are
channel-1/2/3; `styles/*/sources.json` local only); 1.1.0 `move` (a passage recorded again, often after the goodbye, plays next to
the old one; `takes` points at it; a part can be a stretch of a file), and the owner's review of his first full edit
(titles with their footage, the whole picture over a blur, corner pictures, even voice between takes, his own links as
sources: `docs/knowledge/broll-research.md`); 1.1.1-1.1.5 his later looks at that edit (the TV break after the cold
open, a ring and a wall of photos, clips as long as the words about them, effects over the picture (hearts, love,
heartbeat), his voice down at the end, a song played whole and heard, the background behind him blurred, on the
graphics card); **1.2.0 the second stable version** (2026-12-12, the owner's ask: "grasp all the learning from this
session"): his rules from that edit in the playbook (10a-10c, 12a, 19, 25a, 27a), the planner, the judge and the
skills (every named character a picture; Type A/B clips; face first, about 60 %; change only where he points), and
the logic: a busy room blurred by default (`blur --check`), `broll --place` NOTEs where clips take over from his face,
a saved video and the storyboard show the blur. Next: the owner's first videos on Windows (`docs/test.md`, the open
boxes)** (2026-11-24: the owner asked to build every phase in turn, each tested by Claude on public videos; `docs/test.md`
lists what he tests). The style card: **use the `style-card` skill**.
B-roll ("add B-roll", "show the films I talk about"): **use the `broll` skill**. Polish ("polish it", "add zooms and
text", "finish the edit"): **use the `polish` skill**. Review ("let me review it", "I made changes in the studio", A/B tests,
shorts): **use the `studio` skill**. A full edit's directions and openings, and the storyboard before the long render
("approved", "Beat 7: no zoom", "just render it"): **use the `storyboard` skill**.
**Editing knowledge:** every decision follows `data/editing-playbook.md` ("Universal" and the section for the kind of
video, project.json `"genre"`), after the owner's `rules.md`; the research behind it is in `docs/knowledge/`.

## The owner's standing rules (always)
1. **Research online first.** Before choosing a library or model, or when a problem forces a choice,
   look up the current best options. Then decide, and write down why (`docs/research.md`).
2. **Ask before changing behaviour.** Once something works, any change to what it does needs a short
   plain-words plan first (what changes, why, the way back, the cost). Wait for his yes.
3. **Never run `sudo` yourself.** Give the owner the exact commands in one block; he runs them and
   says "done".
4. **Git: commit locally only.** The owner creates the GitHub repo and pushes himself. Never use `gh`,
   never push, and **never add an AI co-author line** ("Co-Authored-By") to commits.
5. **Do only what was asked.** No long jobs (re-renders, big downloads, edit copies) without his go-ahead.
6. **One heavy job at a time** (14 GB RAM: transcription, rendering, edit copies, model inference).
   Run long steps in the background, with progress updates.
7. **Languages: Hindi, Hinglish and English only.** Never download models or packages for others.
8. **Never lose what he said:** when unsure, keep it and flag it (`"sure": false`).
9. **Warn, never block** (copyright, risky choices): he decides.
10. **Simple words** in every doc and message: he is a creator, not an editor and not a programmer.
11. **No other product or open-source project names in the user docs** as competitors or
    inspiration; comparisons stay in chat. Tools EditKaro actually uses (DaVinci Resolve, ffmpeg, the
    libraries) and the editor comparison in `docs/editors.md` are fine.
12. **Never commit or upload** his footage, his assets, or anything in `output/`.

## Project rules
- **Asked to install / set up this repo?** `python install.py` (`python3` on Linux; on a Mac
  `python3.13 install.py`, Homebrew's default Python is too new). Details: `docs/installation.md`.
  On Windows, keep the folder out of OneDrive-synced folders (videos and edit copies are many GB).
- Run everything through `python run.py <command>` (`python3` on macOS/Linux) from the repo root: it
  uses `.venv`, UTF-8 mode, finds ffmpeg and the NVIDIA libraries.
- Results go to `output/<project>/` (git-ignored). Every step reads and writes plain JSON/text there.
- **Resolve first (the owner, 2026-11-26):** an edit ends in DaVinci Resolve (`python run.py resolve <project>`: it
  opens Resolve; the EditKaro button builds the edit there). **Save a video file (`render`) only when he asks**
  ("save the video", "render it", "mp4 de do"), or when Resolve isn't installed. Way back: settings.json
  `"save_video": "always"`.
- **Exports waiting (0.12.0):** at the start of every session, and when the owner says "done" / "exported", run
  `python run.py final --look` (quiet when nothing waits). When it reports an export ready, ask him in one line
  whether to make the upload video (`final <project>`), then post it, then clean up. **The clean-up is always asked first**
  (`cleanup <project>` lists it; `--keep-edit` / `--all` with `--yes` only after his yes; settings `"cleanup"` is the
  choice you suggest). The edit-video skill, step 7.
- **Posting (0.13.0):** after `final`, offer the posting texts and the Instagram teaser: the long video goes to
  YouTube and his Facebook Page (`post <project>` -> PostKaro's "Post it" link); Instagram gets a short vertical
  teaser made by ClipKaro from the finished video, posted by PostKaro after the YouTube video with its link. The
  edit-video skill, step 8.
- The owner's defaults are in `settings.json` (`docs/usage.md` explains each key).
- **Claude usage matters** (the owner pays for his plan, and ClipKaro already uses a lot): read
  `takes.txt`, not the raw transcript; for long recordings use the `editkaro-take-decider` helpers on
  `takes-parts/`; never paste big files into the chat.
- After changing code: `python run.py test` (fast) and add a test for what changed; `python run.py
  test --full` before telling the owner something works. Record changes in `CHANGELOG.md`.
- Keep the docs (`docs/`, start at `docs/README.md`) in sync with behaviour and options, in simple words.
- Code copied from ClipKaro says so at the top of the file. Don't import across the two repos:
  EditKaro stands alone.
- When the owner asks to add something to his preferences, add it as a new line under "My
  preferences" below, in his own words.

## My preferences
The personal wishes of whoever uses this copy of EditKaro. Claude follows them every time, unless a
message says otherwise. Change them freely, or ask Claude: "add to my preferences: ...".
Examples: "never cut my intro 'Namaste dosto'", "keep pauses shorter", "my videos are in Hinglish".

- My videos are usually in Hinglish (Hindi + English), recorded in one long take.
- I finish my edits in DaVinci Resolve on Windows (it reads my videos directly; edit copies, when needed: DNxHR SQ).
- clean.mp4 gets the jump zoom (a subtle zoom on every other piece).
- I don't say "retake". When a line is repeated, the last one is the one I accepted.
- After a hook from later in the video, the video starts from where it actually starts: on that hard gap, a TV beep
  (colour bars), not a simple whoosh or transition (my example: settings.local.json "cold_open_break").
- When you show a clip at an explanation, match it to the explanation: about 5 seconds of explaining, about 5 seconds
  of clip, not 2. The full line gets the clip ("we have seen in Star Wars ... Darth Vader versus Obi-Wan": the whole
  line), and the clip shows what I explain (Obi-Wan and Darth Vader both).
- If you can't find a video on YouTube for that moment, search a high quality GIF of it (like Vader and Obi-Wan
  clashing their lightsabers, or Joker and Batman).
- Use the links I give you (character-specific references): I find them with effort.
- Text that credits a clip (a film's title) shows only while that clip is on screen; my picks (#1, #2 with the
  character's name) can stay while I talk.
- If we are talking about any specific character name in the video, we should add a B-roll for that.
- If the background is not purely plain, apply the blur filter by default; only when I ask not to add it, don't. Only
  on my videos in which I speak in front of the camera, never on B-roll; it shouldn't blur my body edges.
- My talking-head footage should remain the primary visual. B-roll supports my narration, it doesn't replace my
  presence (my accepted edit: my face about 60 % of the time; not a movie compilation with my voice behind it).
- If I am describing a specific event, action, confrontation or movie scene, show that exact footage. If I am simply
  discussing or introducing a character, choose footage that matches the mood of the video: cute, funny, charming,
  aesthetic or behind-the-scenes (in a playful video, never crying or grim scenes).
- When I explain something funny, my face, expressions and hand movements stay on screen: small pictures around me,
  not a full-screen clip over me.
- Some fumbles are on purpose: when I say so in the video ("that was intentional"), keep them.
- When I ask for a change in a part that also plays in the hook, change only the part I point at; the hook stays as
  it was. Keep what I said was good.
- Don't hold back to official trailers: fan edits, scene packs, ads, behind-the-scenes and the actor's other shows are
  fine (adults only, never a child role). A clip starts and ends on its subject: no "Marvel Studios" logo in it.
- A soundtrack at the end must be heard: about as loud as my voice.
