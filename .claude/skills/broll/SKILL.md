---
name: broll
description: EditKaro Phase 3. Add B-roll to a clean cut — clips of the film being reviewed, films and people the owner names, pictures, stock shots, face covers and GIF slots — on track V2 of the Resolve timeline, with purple markers and a to-do list for anything not found (never guessing). Use after the clean cut (Phase 1) when the owner asks for B-roll, "add clips", "show the films I talk about", "cover where I look down", or a full edit.
---

# B-roll (Phase 3)

All commands run from the repo root: `python run.py broll <project> ...`. The full spec: `docs/phase-3-broll.md`;
where assets come from and their terms: `docs/assets-and-copyright.md`. Claude never watches video: it reads one line
per sentence (the planner) and contact sheets (the judge).

- **His preferences (2.1.0):** code puts the bullets of `CLAUDE.local.md` into the planner's input, every judge file
  (and the take decider's parts) as a `YOUR PREFERENCES` block; the helpers follow it before the playbook. Settings
  `"preferences_to_helpers": false` leaves it out.

## 0. Before you start
- **The kind of video** (project.json `"genre"`; `data/editing-playbook.md`): the planner follows the playbook's
  B-roll rules and that kind's section; the movie-review style card applies only to reviews and talking heads.
- The project has a clean cut (`timeline.json`): if not, run Phase 1 first (the `edit-video` skill).
- **Where the picture decides** (vlog, tutorial, gaming, documentary, explainer; the input's THE PICTURE line):
  `python run.py look <project>` and read `look/sheet-*.jpg` (with `look/index.txt`) before planning, and tell the
  planner helpers to read them too.
- **The film being reviewed:** `project.json` → `"film": {"title": "...", "year": 2026}`. If the transcript doesn't
  make it clear, ask the owner once (every question goes through `python run.py questions <project> --ask "..."`, with
  `--line L63` when it is about a moment: it gives the time in his own recording and says when it was asked already),
  then write it into project.json.
- The style card (`styles/movie-review/style.json`): used when present; without it, built-in defaults (say so).
- **A file YOU make for `mine/`** (a crop, a join of two clips): always write where it came from next to it, in
  `mine/P8.source.txt` (its link; a title when the library doesn't know the link; `licence: ...` at the end only when you read it on
  the picture's own page), so `credits.md` stays right.
- **Another moment of his recording (gaming videos):** he talks about something that happened earlier or later in the stream, or a scene begins after what it is about: `"stream": [from, to]` on a plan item (the stream's own seconds, also of
  a part that is not in the video; with `id`, `anchor` and `what`, nothing else). `--place` makes the clip: the game of those seconds, his webcam of the words, no sound of its own. Never cut one by hand with ffmpeg. Look at the seconds
  first (`look`, or the sheet in `starts/`), and end it on the thing itself. For the thing he talks about right now, never as decoration.
- **The owner's own files** (`output/<project>/mine/`): a file named after a marker (`P8.mp4`, `P8.jpg`, `G3.gif`)
  fills that marker over anything found, with no judge; other files (best named in speaking order:
  `01-website.mp4`, `02-dashboard.png`) are listed for the planner as YOUR FILES. GIFs become mp4 copies.
- **The owner's own links (1.1.0):** links he gives (a fan edit, a scene pack, an ad, a post on X) go into
  project.json `"references"`: `[{"for": "Dara Singh", "url": "..."}]` (`"for"`: the person, film or item). The
  planner puts them on items as `"sources"`; the search looks inside them first, and the judge sees them marked.
  2.1.0: a reference also reaches every place of that person by itself at search time (whole-word match on the item's
  subject, else its words), also when added after the plan; each of his links is always in the judge's first 4; a new
  or changed link makes `broll` search those places again (it says "a new link for X: N places searched again";
  `broll --check` says it first). Don't copy references into plan.json by hand any more.
  For items already planned, add `"sources"` to them in plan.json yourself and search those items again
  (`--again P7,P8`). How he searches and judges quality: `docs/knowledge/broll-research.md`.
- **B-roll is full screen (EK-019;** the owner: "Use full screen for that. That would make video look more premium"**).**
  `broll --check` turns a small picture (`"layout": "corner"`) full screen and says which; on a joke or a sincere line it
  also says that the clip would hide his face: put it right after the line, or leave it out. He asked for a small one
  ("Beat 7: small, in the corner")? `"asked": true` on that item. Settings `"corner_pictures": true`: as before.
- **B-roll to the end (EK-019;** the owner: "You used less b-roll as we are going to the end of the video"**).** `--check` and
  `--place` count the pictures in each quarter of the video. `NOTE the end is thin`: read the lines after that time
  yourself and plan the missing ones (a film, a person, a scene he names), before the search; after `--place` it can also
  mean that nothing was found there: say so to him.
- Free keys (optional, `~/.cache/editkaro/keys.json`): `tmdb` (film stills and posters), `pexels` or `pixabay`
  (stock video), `giphy` (1.2.0: GIFs when no video has the moment; developers.giphy.com, "Create an API key", free,
  100 searches an hour). Without them those sources are skipped. A service may have several keys (a list in the
  order of use; 1.5.0): a used-up key rests and the next is used. Ask the owner the first time a key would help.

**The owner's rules for clips (1.2.0, the playbook's 10a-10c and 12a):** every character or person he names gets a
picture; a described event gets that exact scene, a person he only introduces gets footage in the video's mood
(playful video: smiling, fun, behind-the-scenes); as much B-roll as the words need, full screen, to the end of the
video (no share of his face to keep to); a clip starts and ends on its subject (no studio logo). The planner and the judges have these rules.

## 1. Plan
```
python run.py broll <project> --plan
```
It checks where the face could be covered (`broll/face.json`) and writes the planner's input:
`broll/plan-input.txt`, or `broll/parts/plan-part-NN.txt` for long videos. Start one **`editkaro-broll-planner`**
helper per part, all at once (prompt: the input file's path; for one part: "Input: output/<project>/broll/plan-input.txt").
If the helper type isn't available yet: a general helper with "You are the EditKaro B-roll planner. Read
.claude/agents/editkaro-broll-planner.md; everything after its front matter is your instructions. Input: <path>".
Then:
```
python run.py broll <project> --check
```
until it prints no PROBLEM (fix plan.json: a `say` not found in its line, a missing field).
**A full edit (2.1.0):** now the storyboard before B-roll (the full-edit skill, step 3b): `python run.py broll
<project> --sketch` lays every planned picture out as a purple card in its place (no search; the same layout rules as
the clips), polish builds on top, and `storyboard <project> --first` shows it all. The research and the search below
wait for his "go ahead" (`broll` stops with a message until `storyboard <project> --first --approve`; `--anyway` when
he says "just find the clips"). `broll --place` later swaps every card for the clip found.

## 1b. Research (1.5.0; skip on "quick B-roll" or settings `"research": "quick"`)
```
python run.py broll <project> --research
```
**`no researchers in this video` (EK-048, basic and standard mode, or `"research": "library"`):** the command asked the library alone; no helper, no `--research --check`, no GIF hunt: go on with
the search (step 2), which goes the library first, then each place's own steps. Otherwise:
It groups the plan's places by subject (a character with the actor, a film, a person) and writes
`broll/research/research-NN.txt` (3 subjects a file). Start one **`editkaro-broll-researcher`** helper per file, all
at once (prompt: its path). Each thinks about the subject's films and shows first, decides how much the video needs
(lots of variety, one exact scene, a brief introduction), searches the web in the owner's order (official, fan edits,
scene packs, compilations, behind the scenes, GIFs, pictures) and writes `research-NN.json`: its best links, YouTube
searches for code, and what each place should look like. If the helper type isn't available yet: a general helper with
"You are the EditKaro B-roll researcher. Read .claude/agents/editkaro-broll-researcher.md; everything after its front
matter is your instructions. Input: <path>". Then:
```
python run.py broll <project> --research --check
```
until it prints no PROBLEM (fix the JSON: a search page instead of a video, a place of another subject). `--research
--again` writes new inputs (after a new plan; an unchanged input keeps its answer by itself). 2.1.0 (vision 009): with no
PROBLEM left it looks at every link at once (4 at a time, no download; settings `"check_links": false` = as before): a
link the site calls gone is dropped from its subject (kept under `"dropped_links"` with why, marked gone in the
library), a very long one is named (`NOTE long: ...`: a big download for its small copy; replace it in the JSON when a
shorter one shows the same); what it learns is kept, so the search asks nothing more about it.

**Searches remembered (2.1.0, vision 011 phase 5; settings `"search_memory": false` = nothing remembered).** Every B-roll
search is a row in the library (`queries`: words, site, step, results, how many titles named everyone, kept, which
clips it found, whether picked, used and still in his final edit). The next video tries the searches that worked for
the same people and the same kind of place first (step 1; the specific search still runs after), never runs one that
failed for them (a year later it may), and the researchers' `ALREADY IN YOUR LIBRARY` part lists both, 4 lines a person.
`python run.py library --searches [--person NAME]` lists them; `broll <project> --steps` shows step 1 and the skipped
ones for each place. The test video's searches are kept but never used.

**Each clip's story (2.1.0, vision 010 phase 4; settings `"history_hints": false` = no hints).** `--place` keeps, for every
clip, where it went (edit and source seconds), under which line, in which layout, and the judge's reason; the storyboard answers,
the critic's flags and `learn` add what happened to it (approved, replaced or removed by him, in his final edit), as linked
findings. `python run.py library --history <video or person>` shows it. When he did the same thing 3 or more times in earlier
videos of this kind, the planner's and the judge's input have one "FROM YOUR EARLIER VIDEOS" line: a hint, never a rule; read it,
weigh it, never follow it blindly, and one earlier "no" is nothing.

**The library first (2.1.0, vision 010 phase 3; settings `"library_first": false` = as before).** `--research` asks the
B-roll library first (`editkaro/libraryfirst.py`): a person whose places all have a good library moment gets no
researcher (it says so; its answer is `broll/research/research-library.json`), and the other inputs say `ALREADY IN YOUR
LIBRARY` (earlier research, sources by mood, gone ones, the places already covered). `python run.py broll <project>
--research --dry` shows, with no helper and no download, what the library covers place by place, how many researcher
helpers and internet searches that saves. `--research --check` also keeps the answers in the library for later videos.
The search then sends a covered place to the judge with its best 2-3 library moments and no internet search
(`finds.json`: `library_only`). **After the judges' answers:** `python run.py broll <project> --turned-down` searches,
right away, every place whose library moments the judges turned down (their reasons are kept in the library), and writes
new sheets for those places only: start judges for the new `judge-NN.txt`, then `--place`. Never skip this step when
`--place` says the judges turned library moments down: a place the library could not fill must still get the normal
search. A library source gone from the internet with nothing left here is never offered; `--place` notes which source
replaced it.
**Its best clips, and the right person (EK-018; `"library_low_last": false` = low clips count like any other).** A
low-quality library clip (under 480 lines, soft, another channel's watermark, filmed in a cinema hall) never covers a place:
a better copy is searched first, and it comes last on the judge's sheet, marked. When he says a clip is poor or came from a
cinema hall, mark it at once: `python run.py library --low <source, title or link> --why "filmed in a cinema"` (`--not-low`
takes it back; `library --low` lists them). When `--place` prints "a better copy, ..., instead of ...", tell him in one line.
**Its own branch first (EK-023; `"library_tree": false` = everything at once, as before).** The library is sorted by type, franchise and
title (`python run.py library --tree`; `--dry` writes nothing; new clips are sorted by themselves once it ran). A place that names a
title gets that title's clips first, then its franchise's, and goes wider when they have nothing good; the judge's line says `of
<title>` or `ANOTHER FRANCHISE`. When he says a clip belongs to another film or game, put it right: `python run.py library --put
<source or title> "<title (year), franchise or type>"` (his word always wins). For a video about a game or an anime the plan's
`subject.medium` says so (the planner writes it). **"Sort my library", or `final` says that new clips wait (EK-031):** `python run.py library
--sort-titles` writes the clips no code could sort in packets; start one fresh `editkaro-library-sorter` helper per packet (all at once, at
most 6; prompt: "Input: output/library-sort/packet-01.txt"; type not available yet: a general helper with "You are the EditKaro library
sorter. Read .claude/agents/editkaro-library-sorter.md; everything after its front matter is your job. Input: ..."), then `library
--sort-titles --take`. An answer that is `NOT TAKEN` says why: put that file right, or ask its helper again. Tell him the numbers in one line
(on shelves, of no film, not sure), and the way back (`--sort-titles --undo`). Never during an edit: it changes nothing for the video that
runs now. The end of `--tree` lists who has too few or only poor clips: tell him when his
next video is about one of them.
**Newer and clearer footage (EK-024; `"library_fresh": false`, `"library_climb": false` = as before; both off on "quick B-roll").** At
the first search of a video its titles are checked for official videos that came out since the last check (7 days for a new title, 30
for others: TMDB's list and the studios' own feeds, no video page). What fits a covered place joins the judge's sheet beside the
library's clips, marked `NEW, out <date>`; the search prints what was found, tell him in one line. **He says "fresh footage"** (or "check
for new clips"): write project.json `"fresh": true` before the search; for a video that was searched already, `python run.py broll
<project> --fresh` (`--dry` first: what it would fetch), then judges for the new `judge-NN.txt`, then `--place`. A character
whose best clip is not official is searched again in every video that names it (`library --low` says how far each one got). A clearer
clip replaces an old one only when it is the very same shot (the pictures match, or the judge wrote `"same_scene": true`); nothing is
deleted: `python run.py library --not-same <source>` takes a wrong pair back, `library --clearer [--dry|--undo]` does the whole
library. "Which clip did I give for Hanuman?": his links keep their names; a nameless one gets it with `python run.py library --who
<link> "Hanuman (Dara Singh) in Ramayan (1987)"`.
**By meaning too (2.1.0, vision 010 phase 5; `"library_meaning": false` = words alone).** The library moments that fit
are ordered half by points, half by closeness in meaning (`editkaro/meaning.py`, a 58 MB model fetched once); a scene
described in other words can reach the judge `(by meaning alone)` but never covers a place, so its internet search runs.
Nothing to do: the judge reads `meaning 0.62` as a hint for the order only.

**The need of every place (2.1.0, vision 011 phase 4).** `--check` writes a `need` on every place that wants footage
(`kind` exact / intro / mood, `must` who must be seen, `doing`, `in` the film, `mood`, `nice`, `free`): the planner's own
where it wrote one, else made by code from the reader's mark, `clip_kind`, `subject.who`, `what` and `also_ok`.
`python run.py broll <project> --steps` lists each place's need and its search steps (no search): look at it when a
place's `must` is wrong (a person missing from it makes the search look for the wrong names), and change `need` in
`plan.json` (the planner's own wins over code's guess). A badly made need is a PROBLEM. **A look he names (EK-019)** is the
need's `look` ("clean-shaven", "in his monk costume"): the search asks for it and the judge must see it. Read the places
whose line names a look: missing there (two places on the line, or two looks in it) = write `need.look` yourself.

## 2. Search (long: in the background, one heavy job at a time)
```
python run.py broll <project>
```
**The search steps (2.1.0):** for a place that wants footage of a film, a character or a person, the YouTube part of
the ladder runs **step by step from the need** (`editkaro/searchsteps.py`, docs/phase-3-broll.md 3.4a): one specific
search (the people, the film, the year, one scene word), one detail more when too broad or less when too narrow
(measured from the titles: how many name everyone who must be seen; 2 are enough and stop the search), then the
planner's own words, other names (the actor, another spelling, Hindi letters), fan words; never a search almost the same
as one tried; at most 6 a place (`"search_steps_max"`); each result scored from its title before any download. A place
left with nothing gets a **diagnosis** on its card and in `todo.md`; `finds.json` keeps each step. `"search_steps":
false` = the searches as before. Words: `data/search_words.txt`.
**3 downloads at a time (2.1.0, vision 009):** the small copies of a step's chosen results, a subject's links, the GIFs
and `--place`'s pieces are fetched 3 at a time (`editkaro/downloads.py`; two of one video never at once). A network, not
a heavy job: still not while a transcription or render runs. Settings `"downloads_at_once": 1` = one at a time.
**A steady pace, and when YouTube refuses (EK-017):** one YouTube video starts every 6 s (`"download_pace_s"`; 0 = no pace).
Refused ("too many requests", its sign-in check): YouTube rests (1, 2, then 5 min), and the search goes on with the other
places, other sites, GIFs and the library. The refused videos are tried again at the end, or as soon as a new login file
is there, and their places are searched again. A refused video is never "gone". `--place` waits the rest out instead.
**Fewer videos (EK-017 phase 2):** a place takes one video at a time, the best title first, and stops at its first clear match
(`"stop_at_clear_match"`); a video whose title names the exact scene is fetched alone (`"scene_links"`), and the judge gets every
shot of it when no moment is clear. A place stopped too early (the judge turned its clips down, or he wants another): `--again
P6` looks at every video. The next videos are fetched while the card looks at this one.
For every item, **the ladder** (1.2.0, the owner: "the first option is YouTube official source or fan made edits or
anything. Then GIF is an easy way out"): his links (`sources`), official trailers and scenes on YouTube; nothing clear
yet: fan edits and scene packs of the character or actor (`subject.who`; other creators' reviews and reactions are
always skipped); still nothing clear: GIFs from GIPHY (with the `giphy` key); then Wikimedia Commons pictures, TMDB
stills, stock clips (2.1.0, vision 012 phase 3: when YouTube's steps give too few clips naming the person or the film, the search steps go on at Dailymotion, then, for old material (a film or serial from 2000 or before, or one the researcher names with `"site"`), at the Internet Archive; no keys; settings `"broll_video_sites"`, `["youtube"]` = as before; their clips are library sources `dm:<id>` and `ia:<identifier>`, credited with the site and the uploader); a GIF slot: the owner's meme folder, else GIPHY. 2.1.0 (vision 012): a link to a GIF page (Tenor,
Imgur, a blog) or a `.gif` file is read by the page reader (`assets.page_media`) and kept as an MP4; a place of 5 s or
less, or a mood / reaction place, gets GIFs on the judge's sheet beside the videos (`"gif_alongside": false` = after). Each source's frames are fingerprinted once (the
asset library), the best moments found, and each found video's quality measured once (its height, sharp or soft, a
watermark's corner: the judge reads it; a soft or marked source ranks a little behind a clean one). It writes
`broll/finds.json`, contact sheets and `broll/judge-NN.txt`; an exact scene not clearly found also gets a sheet of
**every shot** of its best official or linked video (at most 5.5 minutes), so the judge finds a moment the matching
missed. **Tell the owner how long:** the search prints it first (`-> the search: about 1 h 10 min for 57 places ...`;
`broll <project> --steps` prints the same without searching), corrects it every 10 places or 10
minutes, and says at the end how far off it was. Give him that number, never one of your own.
**With the research (1.5.0):** each subject gets a pool first: sources mapped for an earlier video (the asset
library), then the researcher's links (YouTube, X posts, GIPHY GIFs, other video pages), then its YouTube searches
(at most 6 new sources for "variety", 3 for "exact", 2 for "brief"). Every pool source gets a **map** (each stretch:
seconds, who, what, the mood, close or wide), kept for every later video (010: in the library's database,
`~/.cache/editkaro/library.db`, with every source's record and uses; `python run.py library` shows it; never read or
edit `index.json` or `map.json` by hand, they are the old files): **Gemini** makes it when
keys.json has a `"gemini"` key and it isn't switched off (YouTube by link, other internet clips as a file; never his
recordings); otherwise the judges write it while they look through the source whole. Each place of the subject then
gets the map's best stretches among its candidates, and the pool's sources as `W1`, `W2` ...
An interrupted search goes on where it stopped; a search with nothing new keeps the judges' answers.
**The login warning (EK-017; the owner: "when YouTube start refusing ... show me some warning ... so I can give you the
new set of cookies"):** run the search in the background and watch its output for a line starting with `!!` (Monitor), so
he hears of it while it runs, not after. `!! YOUTUBE NEEDS A NEW LOGIN FILE`: ask him at once, in a message of its own he
can't miss (CLAUDE.md, "When YouTube asks for a login"): the heading `## 🔑 YouTube needs your login (2 minutes)`, what
happened, which file, the numbered steps it prints, and last the question "Paste the path of the new file here?"; a push
notification too when you have that tool. Don't stop the search, and no question box while it runs (it would hold the
other work). When the search is over and videos are still refused, ask with AskUserQuestion: **I'll make it now** / **Go
on without them**. When he gives a path: `python run.py login "<path>"` checks it (names of its entries only; never print
or read out its values) and puts it in place; the running search finds it by itself. `!! YOUTUBE REFUSES FOR NOW`: one line to him, nothing for him to do. A line `! no login is left
in your YouTube login file` at the start: tell him a new one now saves time later. At the end `YouTube still refuses N
videos for N places`: tell him, go on with the judges, and run `broll <project>` again in an hour or after a new login
file: it tries just these.
`--again` (or `--again P6,P8`) searches again, e.g. after a better search phrase in plan.json; the judges then look
again (the candidates are renumbered). 1.1.0: with a list (or when only some items' `what` changed), the judges'
answers about every other item stay (`broll/judge-00-kept.json`) and the new sheets hold only the items searched
again: start judges only for the new judge-NN.txt files. An item whose `search` or `look_for` changed but not its
`what` is not searched again by itself: name it in `--again`.
**Any material, when no official clip has it** (the owner, 1.1.0): fan uploads of a scene, fan edits, compilations,
music videos and photoshoots are fine. The search keeps a video only when its title names the item's subject, word
for word, so for fan material give the subject the short name such uploads use ("Hanuman", "Lankesh",
"Janaki"), not the film's full title. Pictures of real people: only from their adult years; glamorous is fine,
nudity never. **When the film itself has nothing** (not out digitally yet, a role only teased), use the actor's other
films and shows (the owner, 2026-12-12: "any previous shows or movies of these actors"; for example Baahubali for Prabhas when
Adipurush has nothing yet); the pop-up still names the character he talks about. Never a role where the actor plays a
child, under a glamour line.

## 2b. The GIF hunt (2.1.0, vision 012 phase 2; skip when settings `"gif_hunt": false`, or "hunt" is not in `"broll_gif_sources"`)
The search (step 2) already tried GIPHY, Tumblr's fan GIFs and KLIPY (each with its key in keys.json; a source without
its key is skipped with one line: docs/installation.md) in the order of `"broll_gif_sources"`. A place still empty
after all of that (no clip and no GIF) is the hunt's:
```
python run.py broll <project> --hunt
```
It says "no place is empty" (nothing more to do), or writes `broll/hunt/hunt-NN.txt` (up to 5 places each: what each needs,
its GIF words, what was already tried, and **its number of web searches: 2 a place, 10 in all**). Start one
**`editkaro-broll-researcher`** helper per file, all at once (prompt: "You are the EditKaro B-roll researcher doing a
GIF hunt. Read .claude/agents/editkaro-broll-researcher.md, the part 'The GIF hunt'. Your input: <path>."). Each writes
`hunt-NN.json`. Then:
```
python run.py broll <project> --hunt --check     # fix the JSON until it prints no PROBLEM
python run.py broll <project> --hunt             # opens each page like a browser, keeps the GIFs, new judge sheets
```
The last command adds each GIF it found to its place and makes new `broll/judge-NN.txt` for those places only (the other
answers stay): start judges only for the new files. A place the hunt found nothing for keeps its purple card. Never run
more web searches than the numbers allow: they are the owner's Claude usage.

## 3. Judge
**First, when he is about to leave you alone with it (EK-020):** `python run.py access`. When it names a folder, a helper would
stop there at a permission question: ask him now, and on his yes `python run.py access --allow`.
One **`editkaro-asset-judge`** helper per `broll/judge-NN.txt`, all at once (prompt: its path). Each writes
`broll/judge-NN.json`. **Never lower the bar:** a wrong film or character is worse than a purple marker.
1.5.0: a researched subject's places come in one file (`SUBJECT ...` at its top) with its unmapped sources shown
whole (`WHOLE W3`): the judge chooses them together (never the same stretch twice, varied moods) and writes each
whole source's map; `--place` keeps those maps in the library.

**He says the moment is in a video you have** ("Hanuman's leap is in the Adipurush teaser"; the judge said none):
`python run.py broll <project> --look P14` (no new search): a sheet of every shot of that item's best official or
linked video, with seconds; one judge for `broll/judge-look-NN.txt`; its answer replaces the old one; then `--place`.
Never tell him a moment isn't there before every shot was looked at.

**Where is it? (a scene not found in any video you have)**: before a purple card on a must-have scene, find out
where it is: a web search for the scene ("Adipurush trailer Bajrang leaps over the sea"),
which official video holds it and at what time (news pages and fan sites name the trailer and the second). Add that
video's link to the item's `"sources"` in plan.json and run `--again <item>`: its whole-video sheet follows by itself.
Tell the owner in one line where it was found.

**No clip shows that moment** (the judge says none, or only a part of the explanation; the owner, 2026-12-12: "if you
couldn't find a video on YouTube, search a high quality GIF" of that moment, Ram and Ravan's arrows meeting, say): first
look at the scene uploads the search kept but ranked low (dark scenes rank below bright trailer shots; give a good one
to the item as `"sources"` and search it again), then look for a GIF of that exact moment (the search's GIF step does
it by itself with the `giphy` key; without one, or when its GIFs miss: on the web, official accounts first, the biggest
version, at least 480p; look at its frames before using it). Put it in
`output/<project>/mine/<item>.gif` (it loops for the whole explanation), tell the owner where it came from and its
size, and run `--place`. A GIF is mostly 480p: soft full screen in a 4K video, so say so.
**A small GIF (EK-019):** a found GIF under 480 lines never fills the screen while a video is on the judge's sheet: it comes
after the videos, marked `SMALL GIF (270 lines)`, and the judge may pick it only with `"no_video": "<why>"`. Without that,
`--place` leaves a purple card and says so (`NOTE P8: a small GIF ...`): look at the sheet, then in its `judge-NN.json`
take the video or write the `no_video` reason, and place again.

## 4. Place, export, check, hand to Resolve
```
python run.py broll <project> --place
python run.py storyboard <project>    # unless polish comes next: the stills, approved by the owner (storyboard skill)
python run.py export <project>        # V2 in timeline.otio/.xml, markers with lengths, candidates.otio
python run.py qa <project>
python run.py resolve <project>       # opens Resolve; the EditKaro button builds it there (0.11.0)
```
A saved video (`render`: clean.mp4 and preview.mp4 with the B-roll and purple cards) only when the owner asks for one
("save the video", "render it": the edit-video skill, step 4).
**In a full edit, polish without waiting (EK-017 phase 2):** `broll <project> --place --draft` lays the search's small copies on V2
at once (the same seconds), then **in the background** `broll <project> --sharp` fetches the sharp clips and puts them in their
places, while polish and the critic work. Before `export`: `--sharp` once more (seconds when all are there); it names a clip it
could not fetch. `export`, `render` and `resolve` refuse while a small copy is left.
After a change to the clean cut (`keep`, `remove`, `cut`): `broll <project> --place` again (no new search).
**The edges of every clip (EK-020; settings `"clip_edges": false` = off).** `--place` checks the first and last 0.45 s of
every clip and moves or shortens the ones that start or end on a flash of another shot or a black frame by itself.
Read its lines: `NOTE the same shot twice: P3 (0:47.5) and P160 (15:21.2)`: choose another moment for the weaker place
(another candidate or trim in its `judge-NN.json`, then `--place`), unless the repeat is meant; a clip it could not
mend: the same. Look once at `broll/all-clips-01.jpg` ... (first, middle, last picture of every clip) before you report.

## 5. Report (short, plain words)
How many placed, how much of the video his face is on screen (a number it prints, no rule: he says when it is too much or
too little; `NOTE face first` lines come only with settings `"face_share_rule": true`), how many still needed (purple), GIF slots (blue), the must-haves not found, and where:
`preview.mp4`, `todo.md`, `credits.md`. For each one still needed, `todo.md` names the file to drop into `mine/`
(then `broll --place`) and, for a film, a person or a GIF slot, ready search links (YouTube, GIPHY, X, Google
Images: he finds the rarest clips himself; his link back to you, `--again`); for things and places (never a real
film or person) a ready prompt for an AI video tool. Warn once about copyright (studio clips can get a Content ID claim;
`credits.md` has the description text). Never claim more than was placed.
2.1.0 (the owner): this list is his, at once, in a few lines (what you want, where, how long); no further search
for those places. His files go into `mine/`; his "not found": the item's `"none_found": true` in plan.json, then
`--place` (the judge's unsure match goes in, or his face stays, no purple card); the critic never scores either.

**The pages of his facts (EK-025)** are no B-roll: places of the type `proof` (`PR1` ...) come from `python run.py proof <project>`
(the full-edit skill, step 3c), are never searched, judged or swapped here, and are never purple. `--place` puts their clips on V2 and
says which are missing (`NOTE PR3: his face stays`). `mine/PR1.mp4` or `mine/PR1.jpg` goes in instead, like for any place. A PDF he
gives for an ordinary place becomes a page there too. "Show the page that says it" without a full edit: `python run.py capture
"<link or file>" --quote "<the words>" --project <project>` makes the clip, to drop into `mine/` under the place's name.

**A documentary (EK-032):** the maps of `maps.json` (`MP1` ..., type `map`) are places like those pages: drawn by EditKaro from their sources,
never searched, judged or swapped; `NOTE MP2: no map there: ...` says why one is missing (`python run.py map <project>` shows it again). Places
that show a person, an artwork, a place or a thing look for **old pictures** first (Wikimedia Commons and three museums), then free old footage, stock,
and YouTube only when nothing was found; the judge reads their year and what the source says about them. **A voice alone:** every second needs a
picture. `broll --check` lists `NO PICTURE 0:25-0:31`: plan one there; what `--place` still couldn't fill is a red card on the storyboard.

## Never
- Place a weak or unsure match: it gets a purple marker and goes into `candidates.otio` instead.
- Use clips from other creators' reviews or reactions; download a whole film; upload anything.
- Read the whole transcript yourself or watch video: the planner input and the sheets are enough.
