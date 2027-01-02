---
name: edit-video
description: Edit a raw talking-head recording (one long take with mistakes) into a clean first cut, with EditKaro (a full edit, "edit the whole video", is the full-edit skill; plain "edit this video" asks which first). It transcribes the video, finds the retakes, restarts, stutters, "talking to myself" moments and dead air, lets you (Claude) decide which take stays, then builds the edit, checks it, writes a review report and hands it to DaVinci Resolve, where the owner checks, finishes and exports it (a video file only when he asks: "save the video"). Use whenever the user gives a raw video file (or several parts in order) and wants it edited, cleaned up, "the bad takes removed", "the retakes cut", or "a first cut", even if they only say "edit this", "clean this up" or "edit karo". Also for a live stream or a link ("edit this stream", "edit this: https://..."), for the word "autopilot" (no questions, the finished video), "try the sample", and for follow-ups on a project: "keep #12", "remove 3:12-3:15", "part 2 comes after part 1", "make the Resolve copies", "basic mode", "advanced mode".
---

# Edit Video (Phase 1: the clean cut)

**You (Claude) are the editor who decides; the scripts do the mechanics.** You read compact text
(`takes.txt`) and write your decisions (`cut.json`); Python transcribes, finds the problems, cuts,
renders and exports. Everything runs locally and free.

All commands run from the repo root: `python3 run.py ...` on Linux/macOS, `python run.py ...` on
Windows. It always uses the repo's own `.venv`.

**The one rule above all: never lose what the owner said.** Keep every line said only once. When you
are unsure, keep it and mark it `"sure": false`. A wrong removal is worse than a missed one: the owner
deletes a leftover in Resolve in a second, but may never notice a lost line.

## 0. Setup (first time only)
If `.venv/` doesn't exist, run `python install.py` (`python3` on Linux; on a Mac `python3.13 install.py`).
If it prints a command with `sudo` or one the owner must run, show it in ONE block and wait for "done".
**Never run `sudo` yourself.**

## 0a. "Try the sample" (EK-026)
He has no recording ready, or wants to see it work first ("try the sample", "show me how it works", "sample chalao"). A
90-second recording with mistakes made on purpose comes with EditKaro. Edit it as you would edit his video; nothing is asked on
the way, no login, no internet search:
1. `python3 run.py sample` in the background (about a minute on an NVIDIA card; without one a few seconds, because the words came with
   the sample: when it says so, tell him his own videos will take his processor much longer). Meanwhile two lines to him: what it is,
   and that he can watch you decide.
2. Read `output/sample/takes.txt` and decide `cut.json` by step 3's rules, `cut sample --check`, `cut sample`. **Never open
   `sample/expected.json` or `make_sample.py`:** the answers are in there, and the try would be worth nothing.
3. `python3 run.py sample --check` compares the cut with the known answers. A `[!!]` line: look there in takes.txt, correct
   cut.json, cut and check again (at most twice), and tell him honestly what was wrong the first time.
4. `python3 run.py sample --pictures` lays the four pictures that come with it over their words.
5. `export sample`, `qa sample`, then `resolve sample --anyway` (the sample needs no storyboard); Resolve isn't installed, or he wants
   to watch it here: `render sample --anyway` (say where the video is). Skip everything else on the way: the names check, the reading by meaning, the blur question, the storyboards, the critic, `learn`, posting.
6. Tell him in a few lines: how long it was and is, the mistakes that went (each in a few words), the pictures, how long it took. Then
   what a drawing can't show: the room behind him blurred, his gestures, words behind his head, the search for film clips (the moving
   pictures in the README show those). Last line: **now yours:** `edit this video: "<path>"`.
"the sample is not in this copy": say so in one line, offer to update EditKaro, or to use a short video of his own.

## 0b. "Autopilot": no questions (EK-042)
One word, and he gets the finished video without being asked anything: **"autopilot"** ("edit this video on autopilot: <path>"; the same: "decide everything for me", "don't ask
me anything", "sab khud kar lo"). **A stream goes on autopilot by itself** (his rule, 27 Dec 2026), unless he says "show me the list first" / "ask me" (`stream <stream> --ask`).
A raw video only with the word: `ingest ... --autopilot` (a project that is there: `python3 run.py autopilot <project> --on`; "ask me": `--off`). With the word, "edit this video" means the
**full edit**: don't ask which. Then, in every skill:
1. **Tell him once at the start:** the mode (the line after `tell him:`, EK-048), that nothing will be asked, how long it takes, and that he may leave. Then short progress lines, no questions.
2. **Where a step says "ask him", "show him" or "his yes": decide as he would.** In this order: his words in this message, `CLAUDE.local.md`, `rules.md`, the playbook, the choice the step itself
   recommends. Unsure whether something should go: it stays. Every yes is given without `--note` (`brief --approve`, `storyboard --first --approve`, `storyboard --approve`, `stream --approve`): it is
   stored as EditKaro's own, never as his.
3. **Write down what he would have wanted to know,** when you decide it: `python3 run.py autopilot <project> --decided "<what>" --why "<why, a few plain words>" [--change "<what he says to
   change it>"] --step <plan|scenes|storyboard|...>`. The opening, scenes or lines left out, the direction, the music, a meme that could have gone the other way: about 5 to 12 for a video, not every zoom.
4. **No check is left out** (EK-048: none of this video's mode: basic has no critic, no judge and no stranger, standard one look of each; `--check` knows it). The plan, both storyboards, the critic with its rounds, the look for the fun in the picture (EK-052) and the judge of a gaming video's written jokes (EK-045, both: the polish skill, 2b: one helper each, before the pictures are drawn), the strangers who watch it (EK-053: `critic <project>` prints a line for each; their fun mark has to reach 9.5 too), `together`: all as always; he only doesn't have to answer. You look at the storyboard's pictures
   yourself before you approve it. `python3 run.py autopilot <project> --check` says what is missing, and `render` refuses until nothing is.
5. **What you never decide alone,** also now: deleting something, posting or uploading, anything that costs money, a licence, a login (ask for that as CLAUDE.md says, and go on meanwhile), a rule for the next
   videos, the blur of his room (it stays as it is), the shape of the job (which file belongs to which when two recordings don't fit). Something that can't go on without him: go on with everything else, then one message.
6. **The end:** `render <project>` (autopilot is his wish for the saved video), the files for DaVinci Resolve with `export` (don't open Resolve by yourself), then `python3 run.py autopilot <project> --report`: send
   that message as it is, with the two lines it prints last: the link of the **watch page** (EK-044) and the file for a double click. What it says about him says "you", never "he" (also the reasons you write in
   `"look_first"`, a scene's `"check"` and `--decided`: he reads them on the page).
7. **Then wait for his feedback:** `python3 run.py watch <project> --open` **in the background** (several videos: all their names in one command, in the order to watch them). It opens the page: the video with a
   player, a button for every place to look at, what you decided, the storyboard with a box under every card, one button that sends all of it. The command ends when he sends something, and prints it with the
   moment each line means ("[beat 13, L24 (U13): ...]"). Then:
   - Change **only** what he points at; everything he didn't name stays as it was. Keep his words: `learn <project> --asked "<his words>" --at "Beat 13" --stage storyboard`. A line you don't understand: do the others, then ask him that one, with its time.
   - Build, check (`together`, the critic only for what changed), save the video again. For each point: `python3 run.py watch <project> --done "<time in the new video>" "<what was changed, a few words>"`. Then `watch
     <project> --open` in the background again: the page offers him the new video, with what was done from his feedback in green.
   - What he says about a written joke is kept by code, in his own words, for the next video (EK-045): the command prints what it understood. "praise or refusal?": read his line and run the one command that is right; code wrong: the command it
     names. The same when he praises or refuses one in the chat: `python3 run.py fun --loved --add "<the joke>" --why "<his words>" --moment "<what happened>"` (`--refused`). Only about a joke he named, never a guess.
   - "film line S3, this one: ..." (EK-054) is his click under "Which film line here?": code keeps it and prints what to change (`"item"` in polish.json), or that it is there already. "Not here" is only about this scene. He names a line of his own: `python3 run.py fun <project> --pick S3
     "<film>, <the line>"`. A video that is not on autopilot: show him the open scenes with the storyboard, in one message, and go on.
   - "LOOKS GOOD": offer the posting texts (step 8), nothing else.
   - "FEEDBACK ... (about an older version of the video)": find the moment by its words, not only by its time.
   - His message in the chat counts the same as a note on the page. "My feedback on ... is ready. Read it with ..." comes from the page's button: run the command it names.
   "Show me the finished video" for any saved video: the same command, without autopilot. Settings `"watch_page": false`: only the message.

## 1. Start the project
**"Edit this: <link>" (EK-042).** A link he gives without saying what it is: `python3 run.py stream "<link>" --what` (a second) says whether it is one of his live streams (then "A whole stream" below, 10 to
15 minutes when he names no length) or a normal video (`ingest`). A path on his computer is a raw recording.
**Which edit (1.3.0)?** "just remove the mistakes: <path>", "clean cut: <path>" → this skill. "edit the whole video:
<path>", "full edit: <path>" → the **`full-edit` skill** (it uses this one's steps 1-3 for the clean cut). Only "edit
this video: <path>" ("edit karo", "ye video edit kar do"), without saying which, and no preference in
`CLAUDE.local.md` says which: start `ingest` (step below; both edits need it) and, while it runs, ask once
(AskUserQuestion): "Just take the mistakes out, or the full edit?" with **Just the mistakes out** (the cheapest:
retakes, stumbles and long pauses out, Resolve opens with it) and **The full edit** (a short plan for your yes first,
then clips, zooms, text, sounds; uses more of your Claude plan). The full edit: the `full-edit` skill from its step 2.

**How much work (EK-048)?** Never ask: his word in the message ("basic mode" / "quick" / "save my limit"; "standard mode"; "advanced mode" / "deep" / "best quality") goes behind the command as `--mode basic`
(`ingest` and `stream`; for `pair`: `python run.py mode <project> basic` right after it); no word: the setting decides. `ingest` prints `tell him: Mode: ...`: pass that line on in your first message of a full edit or a
stream (for the clean cut alone it changes nothing: don't mention it). In the middle, or "with the critic after all": the full-edit skill, "The mode". A stream's video keeps the mode of its stream.

The owner says "edit this video: <path>", or gives several files ("part 2 comes after part 1"): pass
them **in recording order**. A link instead of a file (YouTube, a public page) works too: `ingest` downloads it
first. Pick a short name (`--name ramayana-review`).
```
python3 run.py ingest "<file 1>" ["<file 2>" ...] --name <project>
```
It probes the files, checks for a variable frame rate, writes the 16 kHz sound and **transcribes**
(the heavy part: about 1-2 minutes per 10 minutes of video on the NVIDIA GPU, much longer on a CPU).
**Run it in the background** and give a short progress update every few minutes. Run **one heavy job
at a time** (the laptop has 14 GB of memory; a past session crashed it by running several): never
start render, export --make-copies or another ingest while one is running.

**A piece of a long stream or recording (EK-028):** "from 1:02:00 to 1:07:00" → `--from 1:02:00 --to 1:07:00` (a link: only that piece is
fetched). Every time you tell him is the stream's own ("1:03:20 in your 2:31:00 stream"), as `takes` and `questions` print it.

**A gaming video (EK-028):** `ingest` finds a game with his webcam by itself and says it in one line (`-> a gaming video: ...`); pass that
line on to him. "Not a gaming video" / "treat it as a normal video": `gamecam <project> --normal`. The webcam is somewhere else: look at a
picture and give `--box x,y,w,h` (`--round`). `maybe a gaming video`: look at `gamecam.jpg` or a picture yourself; a game without his
webcam: `--no-webcam`. Then the cut works another way: step 2's takes.txt starts with the quiet stretches (Q1 ...); follow "A gaming video"
in `references/deciding-takes.md`.
- **The first gaming video on this computer (EK-049):** `ingest` (or `stream`) says `-> your first gaming video: a first set of ... memes, sounds and pieces of music is collected beside this`. Tell him in
  one sentence (how big, how long, that nothing waits for it) and go on. It also asks for the trend scout (the next point): one helper for both.
- **What people laugh about now (EK-045):** when a step prints `WHAT PEOPLE LAUGH ABOUT NOW: start one editkaro-trend-scout helper`, start that ONE helper in the background, beside the edit, with the `Input:` line it printed and
  nothing more (type not available yet: a general helper with "You are the EditKaro trend scout: read .claude/agents/editkaro-trend-scout.md and do exactly that", then the same line). When it is done: `python run.py fun --popular`
  (it opens every page, compares the dates, keeps what was seen in two places, and has the clips among it fetched). Nothing waits for it: not there when the fun is planned = without it. No web search here: leave it out.
  It is asked for about once a week, before a stream's edit; another game in the same week costs four pages. "What are people laughing about?" / "show me the trends": `python run.py fun --now`. "No trends": settings `"fun_now": false`.
  - Before you plan the fun: `python run.py fun --fill --status`. When it says `ONE LOOK`, look at the sheets it names once and answer with `--right` and `--wrong` (when in doubt: wrong). Never wait for the rest: what is
    not there yet is not offered.
  - "Remove the gaming library" / "take the memes off my computer": `python run.py library --memes --remove` says how much it is; `--yes` only after his yes. His own folder stays, and the next gaming video brings it back.

**A whole stream (EK-030):** "edit this stream, 10 minutes: <link or file>" (no piece named) → `python run.py stream "<link or file>" --to 10` (no length named: `--to 10-15`, the good scenes decide; EK-040)
in the background: enough room first, the stream fetched once (5 to 10 GB for a few hours), its words, a quick look.
Pass on the line with the waiting time at once (about 40 to 60 minutes for a stream of 2.5 hours, on an NVIDIA card). Before that it finds the muted parts and
break screens (EK-034) and leaves them out; `!! only 8:20 ... can be used. Leave this stream out?`: ask him that.
**Several streams or "my channel":** `stream "<channel link>" --list` first: what each has, giveaways left out. Then one stream at a time.
Then it says what comes next, one step at a time:
0. **Entertainment or walkthrough (EK-041)?** By itself every stream becomes a video to laugh at. Only when he says "walkthrough": add `--walkthrough` (`--fun` = back). Don't ask.
1. `stream/read-01.txt` ...: one `editkaro-stream-reader` helper each, **3 or 4 at a time** ("Input: output/<stream>/stream/read-01.txt").
2. `python run.py stream <stream>` checks their scenes and writes `choose-input.txt`: **one** more helper with it.
   **Good gameplay counts too (EK-051):** the readers give each scene a second number (good to watch without a word) and its best seconds; the chooser takes one only for what it does in the story (`does`), or says in `left_out` why not. On
   autopilot, when a scene came in for its gameplay, `stream <stream>` first asks for **one fresh** `editkaro-video-judge` helper ("Input: .../stream/flow-input.txt", **not one word more**: it must not know what it is about), then again
   `stream <stream>`: a scene that breaks the story goes out by itself. It prints a missing link when there is one, also for the other scenes the look stumbled over: look at it, and bring it in (`--take`) only when the link really is that scene. `--approve` waits for this look. "Leave the gameplay out" /
   "as before": settings `"gaming_gameplay": false`.
3. **On autopilot (what a stream does by itself):** `python run.py stream <stream>`, read the list as a viewer, change it if it is no story, then `--approve` without `--note`; go on with 5. Under ten usable
   minutes: the good ones decide, tell him; under five: no video from this stream, say so and why. **"Show me the list first"** (`--ask`): `python run.py stream <stream>`: the list. Show it as it is, or the page with pictures and tick boxes: `stream <stream> --open`
   (background). Pass on both ways: "there are 14 good minutes; you asked for 10", "only 7 are good enough".
4. His change: `--keep 4` (scene 4 stays out), `--take 9`, `--to 15`. His yes: `--approve --note "<his words>"`.
   Nothing is cut before it. EK-034: the list is made from **quick** words; `--approve` first hears the ticked scenes carefully (it says how long, a
   few minutes; run it in the background). While he looks at the list, `stream <stream> --listen` does that ahead.
5. The video is a project of its own (`<stream>-10min`): go on with step 2 on **that** project, or with the full edit. Its cut is tight (short gaps
   go by themselves), its opening for cut.json is printed by `--approve`, and `cut` says whether it is as long as he asked.
   "Another part of the stream instead": `stream <stream> --undo`, change the list, approve again (the old project is kept aside).
   **The opening (EK-052) shows the event itself with his reaction, never him talking about it or waiting for it. Every second of it earns its place** (his words, 31 Dec 2026), by a good movement or by a good line; it has no
   length to reach and none to stay under: never fill it up, never cut something good because it is long. Each part of `--approve`'s opening has `"seen"`: copy it whole into cut.json. A part of your own:
   `{"from": "L12", "to": "L12", "range": [from, to], "seen": "the bridge breaks"}` in seconds of the recording, with or without words. Right after the first `cut`, before B-roll and polish:
   - `python run.py stream <video> --opening`: every part against what was measured, and the strongest moments that are not in it yet. A `PROBLEM`: `--opening --move 2` (onto the event near it), `--move "2=163.0"` (onto that
     second of the recording), `--move "2=out"`; then `cut`. **Look at the moment first** (code only points). The strongest one opens the video; the order they happened in means nothing here; none gives the end away.
   - Then it makes pictures of every part, two a second: ONE fresh `editkaro-video-judge` helper **with the `Input:` line and not one word more**, and the command again. A part in which it sees only somebody who talks or waits gets another
     moment once; the second time it leaves by itself. It also names the seconds in which nothing new is seen: code takes them off and writes cut.json, never into a word (then `cut`; it is not looked at again). It says which words went with
     them: read that line.
   - **It hears nothing.** A part that is there for its line, over a plain picture: `"line": true`: his words stay whole, only the seconds around them go (somebody in the game says it: the whole part stays, so set its range tight by ear). Set it when a stranger would laugh at the line or must know what comes next, not to
     save a part. A part he asked for himself: `"asked": true`, not a second of it is touched.
   - **His words over it:** `cut` and `polish` say which lines stand on screen (hard to hear, or his strongest one) and which words the machine was unsure of. Read them: the right words, or none, go into that part, `"words":
     "Arre yaar, pul gir gaya!"`, `true` or `false`. They come sentence by sentence, each when it is said: write whole sentences with their full stops. When they lie over the very thing the line is about,
     `"words_at": "top"` on that part (or `"left"`, `"right"`, `"bottom"` ...). A line that somebody in the game says never stands there as his. "No words in the opening": settings `"teaser_words": false`.
   - **`two ears hear two lines` (EK-055):** an odd line over the opening was heard again by a second model, and the two differ. Neither is right by itself: read both in what happens there, and write the line that makes sense
     into `"words"`. An aside ("bhai kya hai?") leaves with the empty seconds it lies in; the cut says so, and `"line": true` or its words in `"words"` keep it.
   - "Open it with my lines, like before": settings `"stream_teaser": "words"`. "Keep the parts as long as they were": `"teaser_trim": false`.
   **`SAID AGAIN AND AGAIN`** (top of `takes.txt`, and `cut`: what still plays): one thing said three times or more in half a minute. Keep the best saying, the others go in `"extra_removals"` (whole sentences); is it the joke, or does it grow with
   every time, all of it stays: `"again_ok": ["L204"]`. Decide each one, don't pass over it: a fresh viewer nearly left at two of them.
   **`S7 begins 8 s after something hard in the game ... does a viewer see why?`** (the list, `takes`, `cut`; rare): open the sheet it names (`starts/S7.jpg`, the seconds before the scene). The cause is in it: show it over his first line,
   2 to 4 seconds, up to the moment it hits: plan.json `{"items": [{"id": "P1", "anchor": {"line": "L7", "say": "<his words>"}, "stream": [from, to], "what": "how he got there: ..."}]}` (seconds of the stream; the broll skill, "Another
   moment of his recording"), then `broll <video> --check` and `--place`, nothing is searched. It is not the cause: cut.json `"starts_ok": [7]`.
6. **Another video in the same stream (EK-046)?** Only when it is really there, and the normal answer is no. After `--approve`, beside the edit: `python run.py stream <stream> --more`, and follow what it prints:
   - ONE fresh `editkaro-more-videos` helper; run the command again. It found nothing: done, no question to him.
   - It found something: ONE fresh `editkaro-video-judge` helper **with the `Input:` line it printed and not a word more** (it must not know that one of the ideas is the first video, or what you hope for); run the
     command again. Never write or change these answers yourself; a file it calls wrong goes back to the helper that wrote it.
   - `make`, on autopilot: the first video to its very end (saved, every check made, its message sent). Then the command `autopilot --report` prints, `stream <stream> --video 2 --approve`: a project of its own, a full edit of its
     own, its own message and title. Never two edits at once. His feedback on the first one goes first: finish the step that runs, then his change.
   - `offer`: one line in the first video's message (`--report` writes it). Never made by itself. "Make it too": `stream <stream> --video 2 --approve --note "<his words>"`. It needs the stream's recording: before you offer to delete that, name the open offer.
   - Not on autopilot: tell him in a line or two what it found and why; `stream <stream> --video 2` is its list, with the same `--keep`, `--take`, `--to`, `--open`, `--undo`.
   - A scene may be in both, and a further video may be short: never fill it up, never take a scene away from it because the first one has it.
   - When both are finished, the message and the watch page compare them by what a stranger gave each. "Weaker than your first one: I would not upload it" is passed on as it is; nothing is deleted.
   - "Only one video from this stream": `stream <stream> --videos one`. "Is there more in it?": `--more`. Several streams: each stream's first video before anybody's second.

**Two recordings at once (EK-029):** "these two belong together: <camera>, <screen>", "a podcast: <his camera>, <the guest's>" → instead of
`ingest`: `python run.py pair "<camera>" "<screen>" [--kind tutorial|podcast] [--names "Ram, Sita"]` (the names: the first recording's person first;
ask for them once in a podcast, they are used on the storyboard). It lines both up by their sound and says how sure it is: pass that on in
one line. **`!! I could not line up`:** never guess and never go on; ask him for one moment that is in both ("the clap: when in the camera, when
on the screen?"), then `pair <project> --same "0:42=0:12"`. **In several files (EK-036):** "these belong together: <camera 1>, <camera 2> and <screen 1>,
<screen 2>" → `pair "<camera 1>" "<camera 2>" --with "<screen 1>" "<screen 2>"`, each side in the order recorded (two or more cameras' or screens' names
mixed up: ask which belong together; without `--with` it sorts camera and screen itself when that is clear). Pass on in a line or two what it says:
who was paused, where only one ran, what was left out. `another order`: nothing was made; ask him, then run the command it printed. `!! ... found no place`:
the file and the reason, and the three ways on: one moment (`--same "camera-2.mp4 0:42 = screen-1.mp4 10:12"`), `--leave-out "<file>"`,
`--by-itself "<file>"`; never choose for him. `left out. To keep it: ...`: tell him what lies there. `! the parts of the recording changed`: the
transcript is new, so decide the cut again. Then takes, cut.json and `cut` as with any video: the words are the first
recording's, and both are cut together. `cut` chooses the views; `python run.py views <project>` lists them. **A podcast, and it prints
`! who talks: ... Who talks at 2:15?`:** look at the picture it names (both people while that one voice talks: whose mouth and hands move?)
and at the words (who asks, who answers, who is called by name), then `views <project> --talks "2:15=Ram"`. Ask him only when you can't tell.
**Read its E list** (what was found private on his screen: blurred by itself) and tell him in one line; "leave E2 visible" →
`views <project> --leave E2`. "Show my face at 1:20" → `views <project> --show "1:20-1:26=me"`.

**Only his voice, no picture (EK-032):** a sound file (wav, mp3, m4a, flac), "make a documentary from this voice" → `ingest "<voice.wav>" --name
<name>` as usual (`--vertical` for a vertical video). The kind of video is `documentary` by itself (another kind: project.json `"genre"`). A clean
cut alone would be a dark picture with his voice: offer the full edit in one line (the full-edit skill, step 0c), which gives every second a picture.
Never ask about the blur, his face or his gestures.

Languages: Hindi, Hinglish and English only. A wrong language guess: `transcribe <project> --again --lang hinglish`.

**The kind of video:** while it transcribes (or from the first lines of `takes.txt`), decide what kind of video this
is (`data/editing-playbook.md`, "Which kind of video": talking-head, review, vlog, tutorial, explainer, podcast,
gaming, documentary, short-story) and write it into `output/<project>/project.json` as `"genre"`. Unsure: ask the
owner in one line. Every later step (takes, B-roll, polish) follows the playbook's "Universal" rules and that
section; the movie-review style card applies only to reviews and talking heads.

## 2. Find the problems
```
python3 run.py takes <project>
```
It prints the number of groups and the size of `takes.txt` in tokens.
- **Up to ~15k tokens** (most videos under an hour): read `output/<project>/takes.txt` yourself.
- **Longer**: it also writes `takes-parts/part-NN.txt`. Start one **`editkaro-take-decider`** helper
  agent per part, **all at once** (in one message), each with its part file. Each writes
  `takes-parts/part-NN.json`. Then join them: `python3 run.py cut <project> --merge` (that also checks).

**A part recorded again (1.1.0).** With several files, the top of `takes.txt` may say `[AFTER THE GOODBYE]` (a new
file recorded after his goodbye line) or `[RECORDED AGAIN?]` (a later file says earlier lines again). That is usually
a passage he re-recorded to replace an old one. Read the new file's lines and the old passage, find by meaning where it
belongs (it may be reworded, so similar words alone can mislead), and ask him in one line if unsure (every question
goes through `python3 run.py questions <project> --ask "..." --line L104`: it gives the time in his own recording, "1:41
in your 3:13 video", and says when it was asked already; his reply: `--reply "<his words>"`; passed over = decide
yourself). Then, **before
writing cut.json**, move the new lines right after the old ones: `python3 run.py move <project> L104-L118 --after L25`
(or `--before L20` for a new opening line; `--list` shows the order; `--undo` puts it back). The recording is cut in
the pauses, nothing is transcribed again and `takes` runs again, so the old and new takes now sit side by side as
retakes. Line numbers change: read `takes.txt` again. Decide line by line as a critic: the owner's rule is that the
last take wins, but an old line said only there stays (never lose what he said).

**Story order (EK-021): only when he asks** ("put it in a better order", "arrange it by topic", "story order"; settings `"arrange":
true` = offer it every time). Never offer or do it by yourself. After the clean cut (step 3): `python3 run.py arrange <project>`: it names
the text for one `editkaro-video-reader` helper ("Topics only. Input: ..."), then prints his list. Look at the `CHECK` lines first (a line
that says "as I said before" or "one more thing" where it no longer fits: take those words out in cut.json, or change arrange.json's
`"order"`), run it again, and show him the list as it is. His yes: `arrange <project> --approve --note "<his words>"` (the cut is made
again by itself; line numbers change; a `LOOK` line names a thought now said twice close together). "Recorded order": `arrange
<project> --undo`. A passage recorded again to replace an old one is still `move`, before the takes are decided.

**"Make it 10 minutes" (EK-027): only when he asks for a length.** After the clean cut (step 4's `cut`), before `export`:
`python3 run.py shorten <project> --to 10`, one `editkaro-video-reader` helper with the text it names ("Length only. Input: ..."), then
`python3 run.py shorten <project>`. Read every join it prints for you, mend `PROBLEM`s in read/shorten.json, then show him the list as it
is: what could go, the least important first, with the time in his recording and the length after it. His yes: `shorten <project>
--approve --note "<his words>"` ("keep 2 and 5": with `--keep 2,5`; "take 9 too": `--take 9`). Nothing is cut before it. The full version
stays (a second timeline in Resolve); back: `--undo`. "11:30 is the honest limit" is said as it is. More: the full-edit skill, step 2c.

**The same thought in other words (EK-019, the owner: "sometimes the similar word doesn't repeat, I completely change the
whole sentence").** `takes` compares words; for these it ends with "to read once ...: takes-meaning/read-01.txt". After any
`move`, once per video:
- **up to ~2k tokens** (about 6-8 minutes): read that file yourself and write `read-01.json` next to it, by the part "The same
  thought again" of `.claude/agents/editkaro-take-decider.md`;
- **longer:** start one **`editkaro-take-decider`** helper per `read-NN.txt`, all at once (together with the `takes-parts`
  helpers), each with only its file: "a takes-meaning file: follow 'The same thought again'".
Then `python3 run.py takes <project> --by-meaning`: only the M groups, each take with the words around it. You decide them in
cut.json like the others (after `cut --merge`, when there are parts; joining keeps them): one thought, one line, so the last
one stays (`{"group": "M49", "keep": ["B"], "reason": "both say nobody could beat Ravan; L52 says it whole", "sure": true}`).
**Not too harsh:** the same words about two different things, a point and its example, a joke or a callback: leave them
(`"keep": "all"`, or leave the group out). Unsure: keep all, `"sure": false`. Settings `"retakes_by_meaning": false`: skip this.

**The names, right after `takes` (2.1.0; settings `"names_check": "start"`, the default; `"end"` = only the check in
step 4).** Run `python3 run.py captions <project> --names` (no cut needed): every name and number with its times,
grouped. Read it like a viewer; if something is written wrong (a name's spelling or capital, a number as digits), ask
him once (`questions --ask`, as above), in one line with the list: "Any of these written wrong?", then fix each with `python3 run.py fixword <project>
"wrong" "right" --at <second>` before the plans exist, so nothing built later points at a word that changes. Nothing
wrong or unsure of a name: leave it and say so; ask nothing if the list is clean. Step 4's check stays (it then finds
little). `broll --check` also NOTEs a person or character with no picture planned.
A line `Put right as you told me last time (...)` above the list (EK-033): names he corrected in an earlier video of this game or series; tell
him in one line. When you know the game or the series (its title, his words), write it once: `python3 run.py unclear <project> --game "Lanka
2"` (`--series` for a show), so his corrections of today help the next video.
**A hard recording (a game, bad sound):** don't ask about names on their own: the question goes with the page of unclear words after `cut`.

## 3. Decide: write cut.json
Read `references/deciding-takes.md` first (the rules, with examples), the "Clean cut" section of `rules.md` (the
owner's learned rules, if the file exists: they come first; name the rule in the reason, "rule R1"), and the playbook's
"Pauses, fillers, breaths, retakes" and the section for this kind of video (`data/editing-playbook.md`): keep the
pauses that do a job with `keep_pauses`, never change what was meant. Then write
`output/<project>/cut.json`, deciding **every** group:
```json
{"decisions": [
   {"group": "G7", "keep": ["B"], "reason": "A stops halfway; B is complete", "sure": true},
   {"group": "G9", "remove": ["X"], "reason": "talking to himself: 'ruko, phir se'", "sure": true,
    "said_once_ok": "not for the viewer"},
   {"group": "G12", "keep": "all", "reason": "said twice on purpose, for emphasis", "sure": false}],
 "extra_removals": [{"range": [1.2, 9.8], "reason": "setup chatter before the intro: 'recording on hai?'", "sure": true}],
 "keep_pauses": [{"range": [612.0, 613.4], "reason": "dramatic pause before the reveal"}],
 "notes": "anything the owner should know (one or two sentences)"}
```
Then check it, fix every PROBLEM it prints, and check again until it is clean:
```
python3 run.py cut <project> --check
```
"SAID ONCE" means a removal takes out words not said again nearby (also its first or last two words:
"(start)" / "(end)", answered with `"edge_ok"`; `said_once_ok` does not silence those). `takes` also lists BROKEN and
SAID_AGAIN groups (the new one stays; `"takes_other_words": false` turns them off). An `[A1] ACTION` line in the header of takes.txt is something that happens on screen with no words (a walk-out): the cut keeps it by itself when it ends the video or is after the goodbye; look at its picture (the path is on the line) and write `"trim_actions": ["A1"]` in cut.json if it is only him reaching for the camera, or `keep_pauses` to keep one in the middle of the talk (`"keep_action": false` turns it off). Usually that is your mistake: keep
them. Only when they are truly not for the viewer (talking to himself or to someone in the room,
setup chatter) add `"said_once_ok": "<why>"` to that decision.

## 3a. The words that were hard to hear (EK-033; after `cut`)
`python3 run.py unclear <project>` (settings `"ask_unclear_words"`: 8; `0`, or "no questions about words" in his message = skip it and put
`"ask_unclear_words": 0` into project.json). A clear recording: it says so in one line, nothing to do. Else it prints a list, in seconds:
1. `Put right by itself` / `Put right as you told me last time`: tell him that line with your next message.
2. `THE GAME WRITES IT`: its own subtitle beside what was heard. Plainly the same line: `fixword <project> "<heard>" "<written>" --at <second>`.
   His own words never.
3. `ASK HIM`: read each row in its sentence. Plainly right as it is: `--fine W3,W5` (the next one moves up). **Never answer a row yourself**, and
   never change one with a "no" in it ("nahin", "mat", "don't"). For a row where the sentence and the sound suggest a word, give him one or two
   buttons: `--guess "W1=kam hai / kam thi" "W4=..."`. Only what sounds like it and makes sense there; else no guess.
4. Rows left: `python3 run.py unclear <project> --open` **in the background**, with one line to him: "8 words were hard to hear: press Play and
   correct them, about a minute. No answer = they stay as they were heard." **Go on with the edit at once; never wait for it.** Names you are
   unsure of go into the same message.
5. The page's command ends with `SUBMITTED` and says what changed and what to build again (`next: ...`): do that at the next build, not at once. He answers in the
   chat: `--fix "W1=Jatayu" "W3=not me" "W4=leave"`. He is asked once a video; never open the page a second time by yourself.
A later "that word is wrong" from him: `fixword ... --his` keeps a name for his next video of the same game.

## 4. Build, check, hand it to Resolve
**Resolve first (0.11.0, the owner's rule):** DaVinci Resolve is where the owner checks, finishes and exports every
edit. **Don't save a video file** (`render`: clean.mp4, preview.mp4) unless he asks for one in this message or an
earlier one about this project: "save the video", "save the preview", "render it", "make the video file", "give me the
mp4", "I want to watch it here", "video save karo", "preview bana do", "mp4 de do"; or Resolve isn't installed (then
offer it). settings.json `"save_video": "always"` = every edit gets one (as before 0.11.0). A saved video made before
the purple cards are filled shows the purple cards: say so.
```
python3 run.py cut <project>          # timeline.json + review.md
python3 run.py gamevoice <project>    # only a gaming video (EK-053): the game's characters louder where nobody talks (15 s for 14 minutes; render, qa and Resolve do it by themselves when you forget). His "as it was": --undo
python3 run.py export <project>       # resolve/: timeline.otio, timeline.xml, removed.otio, the button's plan
python3 run.py qa <project>           # FAIL / check / ok (no video saved: the joins on the edit's sound)
python3 run.py resolve <project>      # opens Resolve; the EditKaro button builds the edit there
```
**The background blur, never by yourself (EK-022, the owner, 25 Dec 2026; it replaces "blur a busy room by default").**
He is asked once, when the edit is as he wants it, and before Resolve opens: a clean cut right before `resolve` (it has no
storyboard), a full edit after "approved" (the full-edit skill, step 4.6).
1. **He answered already** ("blur the room", "no blur", in his first message or later): don't ask. A yes: `python3 run.py
   blur <project> --yes` keeps it until the end; a no: `--off`. "Not the scene where I show my room": `--keep-sharp
   "L12-L18"` (lines, or the time in his own recording: `"2:10-2:25"`).
2. **Else** `python3 run.py blur <project> --offer` (a few minutes, alone, in the background). It ends with `ASK HIM`, or
   says why there is nothing to ask (a plain wall, a no, copies made already). A line `! the two outline models differ`
   (only when the better model is here): look at the `blur/CHECK-*.jpg` it names (the recording | today's model | the
   better one). A hand, hair or clothes of his blurred in the last column: `blur <project> --model today`, then `--offer`
   again; you can't tell: show him that picture too. A chair, a bag or the wall: nothing to do.
   `ASK HIM ONCE` about the better outline model (its files are not here yet): put it into the same message, with its terms in plain words
   ("sharper edges, 109 MB once; its makers allow only non-commercial use, so for a video that earns money it is your decision"). Yes: `python3 run.py
   blur --get-model --agree`, then `--offer` again. No: `"background_blur_model": "rvm"` into `settings.local.json`. Never `--agree` without his yes.
3. **Ask him in one short message:** the full paths of `blur/BEFORE.jpg`, `AFTER.jpg` and `EDGE.jpg` (his edge close up, before
   | after; look at them yourself first: if something of him is blurred, say so), the minutes it printed, and "Do you want
   it? A scene can stay sharp: tell me which."
4. **Yes:** `blur <project>` (alone, in the background; the same `differ` line can come for his other recordings in its first
   minutes: look at once), then `polish --build` if the edit is polished (the held last frame),
   `export`, `resolve`. **No:** `blur <project> --off`, tell him the line it prints (how to do it by hand in Resolve), `resolve`.
   **No answer** ("just open it"): `resolve`, nothing blurred.

Tell him to decide before he edits in Resolve: a blur made later comes in a new timeline, without his changes there.
After `keep` brings a clip back, or a full-screen clip is taken away, `blur` again makes only the new part.
"the better outline model is not used" or "part(s) by today's model": it says why. The card was full: ask him to close Resolve
(and games), then `blur <project>` again makes only those parts. A vertical recording or files missing: nothing to do. The way back:
settings `"background_blur": "auto"` (a busy room blurred without asking: `blur --check` after `cut`, `blur` before `export`
when it says so); `"off"`: never, and no question.
**His face in the middle, by itself (EK-019, the owner: "from next time on I didn't have to tell you, because these are
basic knowledge of editing"):** `export` moves the picture when he sat a little to one side (settings `"center_face"`);
nothing to do and nothing to ask. In Resolve it is the clip's Zoom and Position. "Leave the picture as I recorded it":
`"center_face": false`.

Fix any FAIL (it says how) before handing it over. For the version the owner will finish or post, also run
`python3 run.py qa <project> --listen` once (every join heard again by the speech model; with a saved video also the
picture-sound sync; a minute or two on the GPU; a heavy job: alone). Listen to each join it lists (`find` the words)
and fix it with `keep` / `remove` when a word really is cut or a piece of a removed word is left.

**The caption check (1.0.0).** On the version he will post, before `resolve`: `python3 run.py captions <project>`
prints every caption line as viewers will read it, with its recording second, and the rules. Read it like a viewer
and fix only real mistakes: names of films, actors and characters (the title and the B-roll plan help), an English
word written as a Hindi look-alike, amounts and years as digits. Each fix: `python3 run.py fixword <project> "wrong"
"right" --at <second>` (it fixes the transcript, so the captions, review and posting texts all get it). Never guess a
name: list the unsure ones in the report. Then `python3 run.py export <project>` again (it writes
`resolve/captions.srt`). A recording the Hinglish model wrote down gets the house spelling in its captions (nahi,
accha, kyunki); the transcript itself stays as heard (settings `"captions_respell": false` = the old spelling).

**Edit copies (Linux).** The free DaVinci Resolve on Linux can't read normal phone/camera files, so
`export` prints the size of the "edit copies" Resolve needs (DNxHR SQ by default, the owner's choice).
They are big. **Ask before making them**, with the size and the free disk space it printed:
"The copies for Resolve need about 38 GB; you have 46 GB free. Make them now? (Or kept parts only:
about 26 GB, but then removed takes can't be dragged back in Resolve.)" On yes:
`python3 run.py export <project> --make-copies` (add `--used-only` for kept parts only; it cleans a noisy voice first:
`voice`, 0.10.0; report it). It's a heavy job: background, alone. On Windows/macOS no copies are needed
(`export <project> --originals`). `resolve` stops and says so when the copies are missing. Without copies (Windows,
Mac, `--originals`) `export` cleans a noisy voice itself and puts it on A1 (`resolve/media/voice-part-NN.wav`, linked
to the picture; 0.14.0): report the line it prints. Cleaning takes about half the recording's length the first time
(cached after; qa would do it otherwise), so on a noisy recording run that `export` in the background.

**`resolve`** puts the edit into the EditKaro button, chooses how Resolve's Deliver page saves (an MP4 where that
Resolve makes one; the free Resolve on Linux makes none, so the best big format that fits on the disk, which `final`
turns into the MP4 later), starts Resolve (`--no-launch`: the owner starts it) and prints what is left for him: every
purple card (time, length, what goes there), the yellow markers, dips to add by hand. It waits for an approved
storyboard on a full edit (`--anyway` when he says "just open it"). If Resolve isn't installed it prints the download
page: give him the steps for his system (Linux: docs/resolve.md section 3, the sudo block he runs) or offer the saved
video instead. The button (Workspace > Scripts > EditKaro) makes a project named after the video, the timeline
"v0 EditKaro - don't touch" and his working copy "v1 my edit", and fills in the Deliver page (folder
`output/<project>/final/`, name `<project>-final`). If the menu doesn't show EditKaro: restart Resolve once.

**A full edit** (the owner asked for the whole edit, B-roll or polish): the `full-edit` skill (1.3.0: the plan he
approves before the B-roll search, then B-roll, polish and the storyboard before it goes to Resolve). 2.1.0 (vision
009): there `export`, `qa` (and `qa --listen`) and the caption check run before the final storyboard, so a FAIL is
fixed before his yes; after it, `qa` again only when his answers changed the edit, then `resolve`.

## 5. Report to the owner (short, plain words)
- raw length -> clean length, and what was removed (counts by kind), from the top of `review.md`;
- the **unsure** items (yellow markers) and the "please check by watching" list, with the edit's times (he looks
  at them in Resolve); a question about one goes through `questions --ask --line` (the time in his own recording), once;
- **Resolve:** that it is open (or how to open it), the one click (Workspace > Scripts > EditKaro), the two timelines
  (edit "v1 my edit"; duplicate it before a big change, like a save point), and the list `resolve` printed of what is
  left for him (each purple card with its time and what goes there);
- **the export:** on the Deliver page the folder and name are already set. Tell him the file size `resolve` printed: "Estimated File
  Size" there should be near it; much more = Video > Rate Control: a bitrate one, Bitrate: the number `resolve` printed
  (EK-020). Then "Add to Render Queue", "Render All".
  On the free Resolve on Linux it saves a big file (no MP4): EditKaro makes the MP4 from it afterwards;
- the files: `review.md`, the captions (`resolve/captions.srt`; in Resolve File > Import > Subtitle; for YouTube:
  Subtitles > Upload file), and a saved video only if he asked for one;
- how to change anything: "keep #12" brings a removal back; "remove 3:12-3:15" takes something out; "save the video"
  makes a video file here.
Don't paste review.md; point to it.

## 6. Changes after that
| The owner says | You run |
|---|---|
| "keep #12" / "bring back 4 and 7" | `python3 run.py keep <project> 12` (or `4,7`) |
| "remove 3:12 to 3:15" (in the RAW recording) | `python3 run.py remove <project> 3:12-3:15` |
| "remove 1:05-1:08 in the clean video" | find the raw time first: the line in `review.md` / `transcript.txt`, or `python3 run.py find <project> "words"` |
| "part 2 comes after part 1" / wrong order | `python3 run.py ingest "<p1>" "<p2>" --name <project> --force` (re-transcribes; old results are kept aside) |
| "that word is wrong: X should be Y" | `python3 run.py fixword <project> "X" "Y" --his` (his spelling stays letter for letter), then `takes` again if it was in a retake |
| "blur my background" / "the background distracts" | his yes: `python3 run.py blur <project>` (alone, in the background; the add-on is installed by itself the first time; stopped halfway, it goes on where it stopped), then `polish --build` if polished (the held frame), `export`, `resolve`. He wants to see it first: `--offer`. "But not the scene where ...": `--keep-sharp "L12-L18"` before it. Only the parts where he is on screen; `--off` = back |
| "Brand: allthings" / "this one is for my anime channel" | `python3 run.py brand <project> <name>` (`brand` alone lists his brands; `none` = no logo or outro); then `polish --build` again if polished |
| "make the Resolve copies" | step 4, edit copies |
| "save the video" / "render it" / "mp4 de do" / "I want to watch it here" | `python3 run.py render <project>` (clean.mp4, and preview.mp4 when the edit has B-roll or polish; a full edit asks for its storyboard first: `--anyway` on "just render it") |
| "open it in Resolve" / "Resolve link do" | `python3 run.py resolve <project>` |
| "let me review it" / "open the studio" | the `studio` skill: `python3 run.py studio <project>` (a page in the browser; it shows the edit, so it makes its own small video) |
After `keep` / `remove`: `cut`, `export`, `qa`, `resolve` again (one at a time; `render` too if a video was saved).
In Resolve the button then makes new timelines next to the old ones ("v0 ... (2)"): the owner's own changes in his
old "v1" stay there; say so.

When the owner corrects a decision in a way that is a pattern ("never cut my 'toh dosto'"), offer to
add it to his preferences in `CLAUDE.local.md` (private; CLAUDE.md, "My preferences"), in his own words.

## 7. After Resolve: the video to upload, then the clean-up (0.12.0)
The owner finishes and exports in Resolve, maybe days later. EditKaro can't see inside Resolve; it looks for the file.
- **When to look:** when he says "done", "exported", "render ho gaya", and once at the start of every session
  (CLAUDE.md): `python3 run.py final --look` (a second or two; prints nothing when no export waits;
  `final <project> --look` for one project). It says per project: an export is ready, is still being written, or
  was found outside the final folder (then ask him if it is his export, and use `--file "<path>"`).
  Once a day it may also say "new numbers from its viewers" (SH-004): tell him in one line, with the clearest moment, and offer to show it (`viewers <project>`). "What did my viewers do?": the same command; with
  `--comments` read the comments that name a time and tell him in one or two sentences what they mean, without names. A rule comes only from `learn --rules`, with his yes.
  It also says when he wrote feedback on the watch page and nobody has worked on it yet (EK-044; section 0b, 7: ask him in one line whether to start), and makes the page's link work again after a restart.
- **An export is ready:** ask in one line: "I see your export (4:44, 13 GB). Shall I make the video to upload and then
  clean up?" On yes: `python3 run.py final <project>` (a heavy job on a big export: background, alone). It makes
  `final/<project>-upload.mp4` (H.264 at YouTube's rates, sound at -14 LUFS), or uses an MP4 export that is already
  right as it is, and checks it. Report its path, length, size and loudness.
- **Then posting** (step 8), then learning from his edit, and after it the clean-up (PostKaro uploads from the upload
  video, which the clean-up keeps anyway).
- **Learning from his edit (2.0.0):** `final` says whether he saved his finished timeline. Not yet: ask him once, in
  one line, to click **Workspace > Scripts > EditKaro save my edit** in Resolve with his finished timeline open (it
  changes nothing there). Then (or when he says "learn from my edit"): `python3 run.py learn <project>` (seconds; a
  video he calls a test: `--test`, its rules kept aside). Tell him in two or three lines what he changed
  (learn.txt's summary), then offer the **rules to offer one at a time**, each with its reason in plain words ("You
  deleted 4 of 6 sound effects. Rule: fewer sound effects?"). Only after his yes: `learn <project> --add N` (his own
  wording: `--add N --as "..."`). Never add a rule he didn't say yes to; one-offs stay a list (mention only what
  stands out). A rule that clashes with one in `rules.md` or `CLAUDE.local.md`: ask which stays. Rules kept aside
  (`learn --parked`) move into `rules.md` only when he asks (`learn --unpark all`).
- **Who is on screen (EK-035):** for a gaming video or two recordings the report has the part "Who is on screen (you changed 5 places)". Read those
  lines to him as they stand (time, what he did, EditKaro's reason) and ask once: "Is that right, and did I miss one?" A line with
  `!` first (something private can be read again): tell him before anything else, before he uploads. Rules from it are never in "rules to
  offer" of `learn.txt`: when `learn` says "1 rule to offer about who is on screen", run `python run.py learn --rules` and ask the line as it is
  written ("Don't make my face large for a small smile, in gaming videos. Yes or no?"). His yes: `learn --rules --yes N` (no `--as`, unless he says it
  another way); his no: `--no N`. When it says "Claude will watch for it", say that too: code doesn't do it by itself. One change alone is
  never a rule: say so when he asks.
- **The library's new clips (EK-031):** when `final` says that new clips are on no shelf yet, do it now, without asking (Claude reads
  about 150 titles per helper): the broll skill, "Sort my library". One line to him: how many got a shelf, how many stay unsorted.
- **EditKaro's own fixes, noted during the edit (2.1.0, vision 009):** when `output/<project>/later.md` has open lines,
  offer them after the rules, one line each, as new tasks in Vishwakarma-HQ (the studio skill's learning round, step 7).
- **The clean-up, always asked, never on your own:** `python3 run.py cleanup <project>` shows both choices with
  sizes (it deletes nothing). Show him the short version and suggest settings.json `"cleanup"` (default
  `keep_edit`): "Clean up, keep the edit: frees 25 GB (edit copies 19 GB, the saved videos, Resolve's export, B-roll
  only this video used); your upload video and the plan stay. Or delete the whole project except the video?" Only
  after his yes: `cleanup <project> --keep-edit --yes` or `--all --yes`. His recordings are never touched; say that
  the Resolve project then shows missing clips. On Windows ask him to close Resolve first: a file Resolve holds open
  can't be deleted there (the clean-up skips it, finishes the rest and says so; run it again after he closed Resolve).
- He asks for a clean-up before exporting: show the list, and say plainly that the Resolve edit then misses its clips
  until `export --make-copies` runs again.

## 8. Posting: YouTube, Facebook, and a teaser on Instagram (0.13.0)
The owner's plan: the long video goes to **YouTube** (a normal video) and his **Facebook Page** (a normal Page video);
**Instagram** gets a short vertical **teaser** with "full video on YouTube" and the link. Offer it after `final`
("Shall I write the posting texts and make the Instagram teaser?"); on yes:
1. **The texts:** write `output/<project>/final/post-texts.json` (the format is in `python3 run.py post -h`): the
   YouTube title (at most 100 characters; a clear promise, the film's name), a few lines of description, tags, the
   Facebook text, **chapters** by transcript line (`{"at": "L23", "title": ...}`, from `takes.txt` / `transcript.txt`;
   at least 3, each at least 10 s; the first is 0:00 by itself), and the Instagram teaser caption with
   `{youtube_link}` where the link goes. Write in his language (Hinglish in Roman letters unless he says otherwise).
   `python3 run.py post <project> --check` until it prints no PROBLEM; the description gets the chapters and the
   clips' credits (credits.md) by itself.
2. **The teaser, made by ClipKaro** (it is the specialist for vertical clips: face framing, captions, sounds). ClipKaro
   sits next to EditKaro (on the owner's laptop `~/Desktop/Claude_Clipper`). Read its `CLAUDE.md` and its `clip-video`
   skill first, then, in its folder: `python3 run.py fetch "<output/<project>/final/<project>-upload.mp4>"` (a local
   file: it transcribes it), and make **one** clip in **quick** mode: a 15-45 s teaser that makes people want the
   full video: the strongest moment, or 2-3 short moments from different parts joined in the order said (one clip
   with several `ranges`), ending before the payoff is given away. `cut`, then `edit` as its skill says. Don't run
   ClipKaro's own `post` for it: the teaser goes out through EditKaro's post kit. A heavy job (transcription,
   rendering): alone, in the background.
3. `python3 run.py post <project> --teaser "<ClipKaro's edited teaser file>"` writes `final/post.json` and prints
   PostKaro's **"Post it" link**: give it to him. In PostKaro he checks the texts and presses Schedule. PostKaro
   uploads the YouTube video at once (private until its time), holds the Instagram teaser until then, puts the
   video's link where the caption says `{youtube_link}`, and posts the teaser at least 15 minutes after the video.
   Tell him: Instagram doesn't make links in captions clickable; putting the link in his Instagram bio helps.
- Without a teaser (he says "no teaser"): `post <project>` alone (YouTube and Facebook).
- PostKaro not installed: say "install PostKaro too" installs it (ClipKaro's README, step 7).

## Never
- never change the order of what was said; never cut inside a word (the scripts enforce both);
- never run `sudo`, never push, never use `gh`; commit only when asked, locally;
- never commit or upload the owner's footage or anything in `output/`;
- never start a long job (render of a long video, edit copies, re-transcription) the owner didn't ask for,
  except the steps of this workflow he started by asking for an edit;
- never save a video file (`render`) he didn't ask for (0.11.0): Resolve is where the edit is finished;
- never delete anything (`cleanup --yes`) without his yes in this conversation (0.12.0);
- never post anything yourself: PostKaro posts only what he schedules there (0.13.0).
