# EditKaro

This repo edits a raw talking-head recording (one long take, mistakes and all) into a clean first
cut (or a full edit), and hands it to DaVinci Resolve, where the owner checks, finishes and exports it. When the user gives a raw video (or several parts
in order) and asks to edit it, clean it up, cut the retakes or make a first cut, **use the
`edit-video` skill** (`.claude/skills/edit-video/SKILL.md`) and follow it end to end. **A full edit** ("edit the whole
video: <path>", "full edit"): **use the `full-edit` skill** (1.5.0: the clean cut, the reader, a short plan for his yes,
2.1.0: the storyboard before B-roll (the whole plan, purple cards where pictures go) for his yes before any search, the researchers and B-roll,
polish, the critic, the last storyboard, Resolve). A documentary, or only his voice without a picture: the same skill, step 0c (EK-032). Only "edit this video" without saying which: ask once, "Just take the
mistakes out, or the full edit?" (the edit-video skill, step 1).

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
skills (every named character a picture; Type A/B clips; face first, about 60 % (no rule any more since EK-019); change only where he points), and
the logic: a busy room blurred by default (`blur --check`; since EK-022 only after his yes, `blur --offer`), `broll --place` NOTEs where clips take over from his face,
a saved video and the storyboard show the blur; **1.3.0 the editor that understands, phase 1** (the owner's plan,
`docs/plans/editor-that-understands.md`): the reader (`read`: a picture of him per line, marks code measures, the
`editkaro-video-reader` helper), the plan he approves before the expensive part (`brief`, the `full-edit` skill),
the playbook's funny-moments, parody and list rules (29-35), sounds timed as ClipKaro does; **1.4.0 phase 2, the critic
before he sees it** (`critic`: pictures of the finished edit with his words, facts from code, the blind
`editkaro-critic` helper, a must backed by code or a second critic, at most 2 rounds of fixes, his list on the
storyboard; `"critic": false` / "no critic"); **1.5.0 phase 3, the researcher** (`broll --research`: the
`editkaro-broll-researcher` helpers, 3 subjects each, filmography, how much is needed, a web search in his order;
each subject's pool, source maps kept in the asset library (Gemini by link with keys.json `"gemini"`, never his
recordings; else the judges map what they look through whole); the judges choose a subject's places together;
`"research": "quick"` / "quick B-roll", `"gemini": false` / "no Gemini"); **1.6.0 phase 4, his face and hands**
(`gestures`, run by `read`: his hands 10 times a second, his face 5, with MediaPipe's hand models through the OpenCV
model zoo and ClipKaro's expression model, nothing new to install; a heart with both hands, fists at the chest, thumbs
up, a hand resting on the chest, a hand on the face, a laugh, a big smile, as marks and pink pictures for the reader;
the plan's effect NOTEs; polish takes an effect's "where" from his hands; `"gestures": false` / "no gesture effects"); 1.6.1 the examples
made neutral (made-up Ramayan ones) before the test; **2.0.0 the third stable version** (2026-12-14, the owner's ask,
before the test; built on the `develop` branch and merged into `main`; new work on `develop` again, a commit after every
piece, merged only when he asks; never push; `docs/ideas-from-ai-editor-guide-2.md` section 4), equipped: brand colours
(`colours`), moving graphics on V6 (`graphics`, 12 kinds with words behind his head; Node.js 22.19+, set up by `install.py`;
`"graphics": false` / "no motion graphics"), fewer and better sounds (about 3 a minute, drop then hit, a repeat varied), the
critic's score and his 9.5 rule (`min_score`, `max_fix_rounds`), learning from his finished edit in Resolve (`learn`, the
"EditKaro save my edit" script; rules only with his yes; never from his old doom-team edit), a reference clip to copy
from (`refclip`: Gemini watches only the stretch, never his own videos); **2.1.0 the fourth stable version** (2026-12-17, the owner's ask; merged into `main` and tagged; new work on
`develop` again, a commit after every piece, merged only when he asks; 2.1.1 the same day: his material moved to
`D:\EditKaro` behind junctions, and one file under two spellings counted as one in `library --clean` and `learn`,
vision 014): he
sees the edit before it is made (the storyboard before B-roll, before any search: the whole plan with purple cards,
`broll --sketch` and `storyboard --first`; both storyboards answered on the page, a box per beat and one Submit,
`--open`; named after the video; the final one names what came out different), a pile of photos (`"ring_style": "pile"`), a change against his own words said plainly,
his asks kept for learning (`learn --asked`), the search steps (vision 011 phase 4: a `need` per place, one search at a time judged by the titles, `broll --steps`, `"search_steps": false` = as before; phase 5: every search remembered in the library, what worked is step 1 next time, what failed is skipped, `library --searches`, `"search_memory": false`; phase 2: rules with a reach, `learn --rules`: patterns of 2 videos or 3 places, offers with evidence and the narrowest reach, votes against, held and broke; only his yes writes a rule), lessons at every step (vision 011 phase 3: a LESSONS part per helper, by reach and step; CHECK AGAIN for the critic; `"lessons_to_helpers"`), the B-roll library's memory in one database (012 phase 1: a GIF on any page, via the page reader; GIFs beside the videos for short and mood places; phase 2: Tumblr's fan GIFs and KLIPY with his free keys, `"broll_gif_sources"`, and the GIF hunt `broll --hunt`, `"gif_hunt"`; phase 3: Dailymotion and the Internet Archive as video sites, no keys, `"broll_video_sites"`; vision 010 phase 1:
`~/.cache/editkaro/library.db`, `python run.py library`; deleting downloads never forgets what was learned; the tests
never open it; phase 2: the files list, `library --check/--space/--clean/--keep`, a deleted clip fetched again and
checked, a gone video only by the site's own words; phase 3: the library first (`libraryfirst.py`: a covered place goes to the judge with library moments and no internet search, a covered person needs no researcher, `broll --research --dry`, `--turned-down`, `"library_first"`); vision 011 phase 1: every video's mistakes and good choices kept across videos there, `learn --findings`,
`learn --progress`; vision 010 phase 4: each clip's story kept (line, layout, why, approved, replaced, removed, in the final edit), `library --history`, patterns of 3 shown as hints, never rules, `"history_hints"`; vision 010 phase 5: the library's moments found by meaning too (`meaning.py`, indic-e5-small, 58 MB once; only the order of moments that fit, and a scene in other words to the judge, never covering; `"library_meaning"`); vision 009, a faster full edit: `export`, `qa` and the
caption check before the final storyboard, EditKaro's own fixes wait in `output/<project>/later.md` during an edit,
3 B-roll downloads at a time with a back-off (`downloads.py`, `"downloads_at_once"`), the researchers' links checked
at once (`"check_links"`), effects and the held last frame kept between polish builds (`"rebuild_all"`)). EK-016 phase 1 (23 Dec 2026, on `develop`): the stopwatch (`timing`: every command's time, card or processor, in `output/<project>/timing.jsonl`), `gpu` lists what runs on the graphics card and why not, `card.py` the one place a step asks for the card. EK-018 (24 Dec 2026, on `develop`): low-quality library clips never cover a place (`library --low`, `lowquality.py`, `"library_low_last"`), a place is covered only by the right person in the right film, and the library's own videos are found by their titles. EK-019 phase 1 (24 Dec 2026, on `develop`): his review's picture rules as defaults (`pictures.py`, `teaser.py`; `"face_share_rule"`, `"corner_pictures"`, `"teaser_look"`; `need.look`, `no_video`); phase 2 (24 Dec 2026), the words: a thought said again in other words is offered (`thoughts.py`, `takes --by-meaning`, one reading by the take-decider helper, the M groups; `"retakes_by_meaning"`), times in his own recording ("1:41 in your 3:13 video"), a question asked once (`questions`), "aa" is a word. EK-017 phase 1 (24 Dec 2026, on `develop`): the B-roll search at a steady pace (`"download_pace_s"`), a refused video tried again at the end (`youtube.py`, `downloads.py`), the login only for a video that asks, one `!!` warning, `python run.py login`, the time said at the start (`estimate.py`); phase 2 (the same day), fewer downloads: a place stops at its first clear match (`"stop_at_clear_match"`), a scene known by its title is fetched alone (`"scene_links"`), the next videos are fetched while the card looks at this one, `broll --place --draft` / `--sharp` (`standins.py`: small copies stand in so polish and the critic start sooner). EK-020 (24 Dec 2026, on `develop`): fixes from his film review: the last look at every clip's edges (`clipedges.py`), the button finds his project whatever its capitals, what to set for the export's quality on Resolve 21, `python run.py access` (folders a helper may write to without a question). EK-021 (24 Dec 2026, on `develop`): "Story order" (`arrange`, `--approve`, `--undo`; `arrange.py`, `data/order_words.txt`, the reader's `topics`): only when he asks (`"arrange": false`), his yes to a short list first. EK-016 phases 2 to 4 (24 Dec 2026, on `develop`): small models try themselves on the card once (`gpu --try`, `"models_gpu"`), a 4K recording read with its pictures kept on the card (`"video_gpu"`), no frame of his drawn under a full-screen clip, `python run.py together <project>` (the last checks at once, `together.py`, `"steps_together"`), a join heard once; the reader, export, checks and critic 38 % faster on his last edit. EK-022 (25 Dec 2026, on `develop`, for 2.3.0): the blur only after his yes and only where he is seen (`blur --offer`, `seen.py`), the wall step never cuts what the model is sure of, a better outline model, the default since his review of 25 Dec 2026 (`matanyone.py`, `"background_blur_model": "matanyone-e"`, non-commercial: its files come only after a yes to the licence, `blur --get-model --agree`, never in the repo; `blur --model today|better`, `blur/CHECK-*.jpg`). EK-023 (25 Dec 2026, for 2.3.0): the B-roll library sorted by type, franchise, title and character (`library --tree`, `--dry`, `--undo`, `--put`; `librarytree.py`, `data/franchises.txt`, the plan's `subject.franchise` and `subject.medium`), a place's own branch first, never another version of the character, thin branches listed; `"library_tree"`. **2.2.0 the fifth stable version** (24 Dec 2026, his yes; merged into `main` and tagged; new work on `develop` again, a commit after every piece, merged only when he asks). The test was made on 2.0.0 (15 Dec, project `fresh-test`, a fresh window; his review became vision 001-008).
EK-024 (25 Dec 2026, for 2.3.0): newer and clearer footage. A video's titles are checked for new official videos at the B-roll search
(`fresh.py`: TMDB and the studios' feeds, 7 days for a new title, 30 for others, `"library_fresh"`; "fresh footage": `broll --fresh`,
`library --fresh <title>`), a character without an official clip is searched again in every video (`"library_climb"`, steps in `library
--low`), the very same shot in an official video comes first (`sameshot.py`, `library --clearer`, `--not-same`; the old clip stays), his
links keep the names he gave them for (`linknames.py`, `library --who`); "official" = `data/official_channels.txt` alone.
EK-028 (25 Dec 2026, on `develop`, for 2.3.0): a gaming video with his webcam is seen by itself (`gamecam`, `ingest --from --to` for a piece of a stream), silence is cut only where nothing happens in the game (`gamescan.py`, `gamecut.py`, the Q list), his face is read in the webcam only (`gaming.py`), and polish has three views (`gameviews.py`: `"faces"`, `"where"`, `"attempts"`; `"gaming": false`, `"gaming_quiet_s"`, `"gaming_face_size"`).
EK-030 (25 Dec 2026, on `develop`, for 2.3.0): a whole live stream becomes a video ("edit this stream, 10 minutes": `stream <link> --to 10`,
`stream.py`, `streamscan.py`, the `editkaro-stream-reader` helpers: scenes, then one story in the order it happened; his yes to a list with tick boxes; the
video is its own project `<stream>-10min`, cut tight, `"gaming_pace"`), and his face gets large by the whole picture moving to his webcam (`facemoves.py`: glide, jump,
creep; the big one in the middle at most twice; a "maybe" smile with a button; `"gaming_face_moves"`; `docs/knowledge/gaming.md`).
EK-027 (25 Dec 2026, for 2.3.0): `shorten`, "make it N minutes", only when he asks: a list first, his yes, the full version stays
(`shorten <project> --to 10`, `--approve --keep 2,5`, `--undo`). EK-026 (25 Dec 2026): the Code tab guide (`docs/code-tab.md`) and "try the
sample" (`sample`; the edit-video skill, step 0a; in the repo since his yes of 25 Dec 2026).
EK-031 (25 Dec 2026, for 2.3.0), from his review: a blocked proof page gives way to the next of up to 4 (`proof/tried.json`, `triedpages.py`; every page
tried is told, and a pasted one is recognised, `--again`), a proof page in a vertical video is laid out narrow, and "sort my library":
`library --sort-titles`, the `editkaro-library-sorter` helper reads the titles code can't sort, `--take` checks and shelves them
(`sorttitles.py`, `--undo`; fan dubs and reactions are the last choice; `final` says when 30 new clips wait), and a watch the outline model
leaves out at the wrist stays sharp in the blur, never the room (`wrist.py`, `"blur_keep_wrist"`).
Next: his next new video on 2.5.0 (measured from start to end with `timing`); his gaming card (EK-037: `style gaming --add` for the videos of EK-030, then his yes to its lines); his changes
in Resolve on an edit become rules (small ones left alone); the owner's first videos on Windows (`docs/test.md`, the open boxes)** (2026-11-24: the owner asked to build every phase in turn, each tested by Claude on public videos; `docs/test.md`
lists what he tests). The style card: **use the `style-card` skill**.
EK-025 (25 Dec 2026, on `develop`): proof cards. The reader marks the facts he states (`fact`), `proof` keeps about one a minute and the
storyboard before B-roll shows a green card for each ("No proof here" is one click), with two named boxes at every beat, his feedback and his link or file; after his yes the `editkaro-fact-finder`
helper looks for the ones without a link, and `capture` makes the real page a moving clip, the line marked, the site and the date always
seen (`proof.py`, `capture.py`, `proofpages.py`, `proofclip.py`; `"proof_cards": false`). Only what the page really says: never draw,
complete or go around a wall; a number that differs is shown to him first.
EK-029 (26 Dec 2026, for 2.3.0): two recordings at once ("these two belong together: <camera>, <screen>"): a tutorial or a podcast. `pair` lines
them up by their sound (start, middle and end must agree within a picture, else it asks for one moment that is in both, never a guess;
`alongside.py`), the cut goes through both, `views` chooses which is seen (`twoviews.py`; tutorial: `screenlook.py`, private things on the
screen blurred by themselves; podcast: `whotalks.py`), `sidebyside.py` draws it; the second one on V2 in Resolve, switched off where it isn't
shown; `"auto_views": false`. One file each, or several (EK-036).
**2.3.0 the sixth stable version, the first big release** (26 Dec 2026, his yes; EK-022 to EK-031 and the demo video, `docs/media/make_demo_video.py`; merged
into `main` and tagged; new work on `develop` again, a commit after every piece, merged only when he asks). EK-039 (a desktop app) is on hold.
EK-040 (26 Dec 2026, on `develop`): the fun of a gaming video (`fun.py`, `fundraw.py`; polish.json `"fun"`): memes, jokes, words, freezes in grey, black cuts, sounds from a shelf
(`python run.py fun`, his own folder `"fun_folder"` first), learned from eight videos (`docs/knowledge/gaming.md`, "The fun"); a full-picture or talking one stops the video while it
plays (`timeline.json` `"stops"`, put in where the preview and the Resolve files are built); the `editkaro-viewer` helper watches as a stranger; a stream becomes 10 to 15 minutes
when he names no length; `"gaming_fun": false` / "no memes in this one".
EK-034 (26 Dec 2026, on `develop`): a stream is looked at before it is listened to (`quicklook.py`: muted parts and break screens left out, a channel's link with `--list`), then
heard twice (`quickwords.py`: all of it quickly for choosing, the ticked scenes carefully at `--approve` or `--listen`; `takes` and `cut` refuse quick words; `"stream_words"`),
and the words of another copy are fitted (`--words`). 2 h 34 min of stream: 33 minutes instead of 1 h 44 min.
EK-035 (26 Dec 2026, on `develop`): `learn` also compares who is on screen (`viewlearn.py`: his large face in a gaming video, which of two recordings, the small picture's
corner; by the recording's own time, each change told once with EditKaro's reason); a finding has a `detail` ("smile", "corner:top left"), the third place or the
second video gives an offer in plain words, and after his yes code follows it in the next video of that kind (`viewrules.py`, `rulefacts.view_rules`; the storyboard
says "(your rule R12)"); `"learn_views": false`.
EK-032 (26 Dec 2026, on `develop`): a documentary, also from a voice alone (`ingest "<voice.wav>"`; `voiceonly.py`: a plain dark carrier video, every second a picture,
red cards for holes, `"voice_only"`); museums and Wikimedia Commons first (`oldsources.py`, year and credit lines, `data/faith_words.txt`: no picture of a prophet or a Guru
by our choice, `"history_first"`); the graphics `when` and `years` (`whenwhere.py`, only what he says); maps with a source for everything (`maps.py`, `mapdata.py`,
`mapdraw.py`, `output/<project>/maps.json`, `python run.py map`; India's outline checked before every map of today, `"maps"`).
EK-033 (26 Dec 2026, on `develop`): `unclear`, the words that were hard to hear (`unclear.py`): after `cut`, only in a recording where 8 of 100 words or more were unsure, at most 8
rows on a page with sounds (`--open` in the background, `--fix` in the chat; the edit never waits, no answer = as heard; `"ask_unclear_words"`); a corrected word is `"fixed"` and
reaches everything (`fixword.py`: `put`, `reach`, `still`, `keep_fixed`), "not me" = `"caption": false`; his names kept a game or series (`heardnames.py`, table `heard_names` in
library.db, `unclear --game`, `--undo`, `--forget`, `"remember_names"`); a "no" and an everyday word (`data/ordinary_words.txt`) never changed by itself. A second model
hears the places only with `--listen` (it settled 5 of 31).
EK-037 (26 Dec 2026, on `develop`): gaming has a style card of its own (`style gaming --add "<link>"` for single videos; `gamestyle.py` measures every frame, `stylekinds.py` makes the
table: now / these videos / what would change); only lines he says yes to (`--confirm 1,3,4`) and only videos begun after it follow it (`stylekinds.in_use`, asked by `gameviews`, `facemoves`,
`fun` through `look_of`); too few examples = "too few to tell"; his words, rules, preferences and settings are stronger; `--compare <project>` shows a stretch twice; `"style_by_kind": false`.
Podcasts left out (he makes none): their place is `KINDS` in `stylekinds.py`.
EK-038 (27 Dec 2026, on `develop`): every make of graphics card. `chips.py` knows the chips and holds one table per make (the NVIDIA row is compared letter by letter with
`tests/data/card-nvidia.json`: never change it), `"card": "auto"` (NVIDIA first), and on AMD or Intel every step tries itself once (`trials.py` for video jobs,
`modeltrials.py` for models, each in a program of its own; answers in `card.json`); the words stay on the processor there (tried, failed: `docs/research.md`);
`gpu --report` is the text a user with another card sends.
EK-036 (27 Dec 2026, on `develop`): two recordings at once when one comes in parts ("these belong together: <camera 1>, <camera 2> and <screen 1>,
<screen 2>"): `pair ... --with ...`, every file lined up by itself (`lineup.py`, `inparts.py`, project.json `together.map`), a pause inside a file found,
where only the second one ran and he talks it is a part of the video, a file without a place is asked about (`--same`, `--leave-out`, `--by-itself`,
`--keep`), a wrong order said and nothing made.
EK-041 (27 Dec 2026, on `develop`): a stream's video is made to entertain unless he says "walkthrough" (`fun.entertaining`, project.json `"gaming_kind"`, `"gaming_entertainment"`): no numbers, the moment
decides (`data/fun_moments.json` = the table in `docs/knowledge/gaming.md`, "Entertainment videos"; a test keeps them the same); music at a moment (`"mood"`, `"until"`; A2, `funscene.py`), looks (V6 clips of the whole
picture, `bend` never his face alone), labels, a comment only when really written or read out and never a name (`chat.py`), `endcard`; every joke has a sound. Nothing he said
goes out because it is delicate (his words, 27 Dec 2026): `lookfirst.py` names the place on top of the storyboard and after `final` (a scene's `"check"`, a meme's marks, polish.json `"look_first"`); EditKaro itself never adds
sexual pictures or sounds, a real child who is hurt or laughed at, a real death, or hate against a religion or a caste. Calls with friends stay; out goes only private data (numbers, addresses, passwords, accounts).
Never bring up a site's rules: he knows them (27 Dec 2026). The memes, sounds and music are in library.db (`funlib.py`,
`library --memes`), new ones slowly and looked at by Gemini (`funfetch.py`), once a week (`funfresh.py`, `fun --fresh`, `"fun_fresh"`); web addresses only in `fun/sources.json`, never here. A walkthrough and other gaming videos: as EK-040.
EK-042 (27 Dec 2026, on `develop`): **"autopilot"** (his word for "decide everything for me"): no questions, every check, the saved video and one message (`autopilot.py`; the edit-video skill, 0b;
project.json `"autopilot"`, `ingest --autopilot`); a stream does it by itself (`"autopilot": "streams"`; `stream --ask` = "show me the list first"); a yes without `--note` is stored as EditKaro's own
(`"by": "autopilot"`), `render` refuses while a check is missing. Never decided alone: deleting, posting, money, licences, logins, rules, the blur.
EK-043 (27 Dec 2026, on `develop`): texts that move as creators' do (`textmotion.py`: twelve movements as tables of numbers, six styles, motion blur; polish.json `"motion"`, `"style"` on a joke, words, freeze, black, title,
endcard), a new kind `title` (`"kicker"`, `"bars": true`) and the look `bars`; a text without them is drawn exactly as before; the moments table names one for each moment (`"text"`). Since his review the same evening a written joke is drawn as the thing it talks about (`jokes.py`, `assets/jokes`,
29 designs: `"design"`, `"data"`; `fun --designs`), names on memes are yellow tags, and no rule says how close memes may come; `"design": "plain"`, `"text_animations": "simple"` = as before
(not `text_motion`, the pop-ups' own switch).
**2.4.0 the seventh stable version** (28 Dec 2026: EK-032 to EK-038, EK-040 to EK-043; prepared on `develop`, the merge into `main`, the tag and the push are his part; new work on `develop` again). Autopilot on a raw video is
new and not tried on a real one: the README says so until he did.
EK-044 (28 Dec 2026, on `develop`): **the watch page** (`watchpage.py`, `web/watch/`, `python run.py watch`): a video made on autopilot ends there (`autopilot --report` puts it on): a player with an
editor's keys, a button for every place to look at, what was decided, the storyboard with a box under every card (`beats` = each card's second in the finished video), one button for all notes. Claude waits with
`watch <project> --open` in the background, changes only what he points at, then `--done "<time>" "<what>"` and `--open` again (the edit-video skill, 0b, 7). The program behind the link lives on its own (port 8700 to
8709, a fixed key in the cache); after a restart `final --look` starts it again, and `output/watch.html` opens by a double click; nobody waits = Claude opens with his words in the box (`"claude_app"`);
`"watch_page": false`. He likes things to check as links he can click.
EK-046 (29 Dec 2026, on `develop`): `morevideos.py`, `stream <stream> --more`, `"stream_videos"`: `docs/knowledge/gaming.md`, "From a stream to a video", and the edit-video skill. (Not explained here on purpose: the helpers read this file too.)
EK-051 (29 Dec 2026, on `develop`): `gameplay.py`, `"gaming_gameplay"` (false = as before, letter by letter): the same two places. (Not explained here either: the helpers read this file. And no job text ever names a scene of his streams.)
EK-049 (29 Dec 2026, on `develop`): **the gaming library comes with the first gaming video**, never with the setup or another kind of video (`funfill.beside`, from `gamecam.py` and `stream.py`; a library that has something in it is left alone).
`data/fun_starter.json` has 159 names, the words said in each and what to search for (never a file, an address or anybody's site); `funstart.py` (free of EditKaro, for ClipKaro too) finds each and keeps a meme only when its words are heard in it;
one helper looks up what is popular now (EK-045's trend scout; `fun --popular`); `fun --fill` (`--status`, `--right`, `--wrong`: the one look), `library --memes --remove` (`--yes` only after his yes; the next gaming
video brings it back), `"fun_starter": false`. Everything in `~/.cache/editkaro/fun/start.json`.
EK-045 (29 Dec 2026, on `develop`): **humour that stays current**, for a video made to entertain only. Phase 1: `fun --now` (`funnow.py`; `funlook.py` = code's weekly look: channels in `fun/sources.json`, viewers' words without names, Gemini's
lists, sounds, searches; started by `final --look` and a stream); one `editkaro-trend-scout` helper before a stream (14 pages at most; its clips feed the library too), code opens every page and takes its own date; two places apart, 60 days =
no longer rising, 30 days unseen = old, a use that is only guessed = it waits (`"waits"`), the editor never gets it. A trend only where the moment fits, never forced, none is fine: polish.json `"now": "N3"` with its `"why"`, told on the storyboard; `"fun_now": false` = the editor's input as before.
Phase 2: `funjokes.py`, `fun <project> --judge`, `fun --loved`, `"joke_versions"`: the polish skill, 2b, step 8. (Not explained here on purpose: the helpers read this file too.) Phase 3: `funreplay.py`, `fun --replays`, `"fun_replays"`: `docs/usage.md`.
EK-048 (30 Dec 2026, on `develop`): `modes.py`, `"mode"`, `python run.py mode`: how much work goes into a video; `docs/usage.md`, "mode", and the full-edit skill, "The mode". A new switch of a mode goes into its table, never into a check.
EK-047 (31 Dec 2026, on `develop`), first part: **"make my voice"** = `python run.py myvoice "<recording>"` (`myvoice.py`; the page to read from is `docs/your-voice.md`; only he says "yes, that's me", and `--get-model --agree` and `--forget --yes` are his yes too), and `say.py` speaks written lines in it or by "Jahnavi", the one ready voice: `docs/usage.md`, "myvoice" and "say".
EK-050 (31 Dec 2026, on `develop`): moving graphics stay on the processor: measured, no faster on the card (212 s and 215 s for ten; `card.DRAWN`, `docs/research.md`); no setting, nothing else changed.
EK-052 (31 Dec 2026, on `develop`): `opening.py`, `funseen.py`, `"stream_teaser"`, `"teaser_words"`, `"joke_stranger"`, `"fun_from_picture"`, `stream <video> --opening`, `fun <project> --look | --quiet | --count`: the edit-video skill ("The opening") and the polish skill, 2b (steps 1b, 6b and 8). (Not explained here on purpose: the helpers read this file too.)
Small faults (31 Dec 2026, on `develop`): `funquiet.py` (no silent place under a standing picture: `polish --check`, `autopilot --check`, `render`), a stream's opening has no length in numbers, every second earns its place (`opening.py`, `trimmed`, `"teaser_trim"`, `"line": true`: the edit-video skill, "The opening"), `fixword` keeps the line numbers, the critic and the viewer see the opening as it plays. (Not explained more here: the helpers read this file too.)
SH-004, second part (31 Dec 2026, on `develop`): `viewers.py`, `python run.py viewers`, `"learn_viewers"`: `docs/usage.md`, "viewers". (Not explained here on purpose: the helpers read this file too.)
Small faults (1 Jan 2027, on `develop`): what changes a picture or a time has the setting `"new"` = only videos begun from 1 January 2027 on (`common.for_new`: `"stop_at_joins"`, `"title_at_join"`, `"teaser_pages"`, `"meme_bright_start"`, `"joke_calm_place"`, `"captions_neighbours"`), new hints for the editor (`scenestart.py`, `saidagain.py`, `funwho.py`, `funplace.on_the_way`), plan.json `"stream"` (`streamclip.py`), `critic --stop --why`: the edit-video, polish, broll and full-edit skills. (Not explained more here: the helpers read this file too.)
EK-053 (1 Jan 2027, on `develop`): `strangers.py`, `funscore.py`, `funtone.py`, `funmend.py`, `gamevoice.py`, `gameheard.py`, `"fun_score"`, `"strangers"`, `"adult_humour"`, `"game_voice"`, `fun <project> --watch | --score | --said | --agree | --tone | --heard`, `python run.py gamevoice`: the polish skill, 2b, and `docs/usage.md`, "gamevoice" and "critic". (Not explained here on purpose: the helpers read this file too.)
EK-054 (1 Jan 2027, on `develop`), first part: `funshelves.py`, `data/fun_kinds.json`, `"film_shelves"`, `"ask_film_lines"`, `"adult_humour": "18+"`, `fun --shelf`, `fun <project> --shelves | --pick | --scene`: the polish skill, 2b, step 1c, and `docs/usage.md`. (Not explained here on purpose: the helpers read this file too.)
EK-054 (2 Jan 2027, on `develop`), second part: `funsame.py`, `funcare.py`, `"shelf_care"`, `fun --shelf --care | --undo`, `fun --fill --weak`: the same two places. (Not explained here on purpose: the helpers read this file too.)
EK-055 (2 Jan 2027, on `develop`): `hearagain.py`, `"joke_off_face"`, `"stop_after_game_line"`, `"teaser_hear_twice"`, `"teaser_small_words"`, `fun --forget-version`, `fixword --as-written`: the edit-video and polish skills, and `docs/usage.md`. (Not explained here on purpose: the helpers read this file too.)
**2.5.0 the eighth stable version** (28 Dec 2026, his ask: EK-044; prepared on `develop`, the merge into `main`, the tag and the push are his part; new work on `develop` again).
B-roll ("add B-roll", "show the films I talk about"): **use the `broll` skill**. Polish ("polish it", "add zooms and
text", "finish the edit"): **use the `polish` skill**. Review ("let me review it", "I made changes in the studio", A/B tests,
shorts): **use the `studio` skill**. The storyboard before Resolve ("approved", "Beat 7: no zoom", "just open it"), and the
old directions and openings when the plan is off: **use the `storyboard` skill**.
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
- **New work starts in Vishwakarma-HQ (the owner, 2026-12-23; before that in `vision/`, 2026-12-16):** the tasks of
  all his projects live in one public repo, cloned next to this folder (`../Vishwakarma-HQ`,
  github.com/allthingsaman/Vishwakarma-HQ). Pull it and read its `HOW-WE-WORK.md` first: it wins over these lines.
  - Every new feature or fix is first a task and a spec in `../Vishwakarma-HQ/EditKaro/tasks/pending/NNN-name/`,
    from its `_templates/` (not README work: showing features in the README needs no task, the owner, 2026-12-17;
    its pictures: `docs/media/make_demos.py`):
    - `task.md`: what he wants, in his words, and "done when";
    - `spec.md`: the research online and the plan.
  - Claude writes both, adds a line to `../Vishwakarma-HQ/EditKaro/README.md`, runs `python check.py` there, commits
    there (never pushes), then waits for his yes. That repo is public: no keys, no other creators', channels' or
    tools' names, never the test video's subject (names go in a `private/` folder there, which git ignores).
  - It is built in a fresh window opened in this folder ("Build EK-NNN"), one task (or phase) per window, on
    `develop`.
  - The spec is a plan, not a contract: a better way found while building wins, written under "Changes while
    building".
  - Done: fill "Result", `git mv` to `tasks/done/` there, update the list there and `CHANGELOG.md` here.
  - "vision 001" to "vision 014" in these docs and skills are the tasks EK-001 to EK-014 there; `vision/` here keeps only
    a page that points there (18 Dec 2026).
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
  `python run.py final --look` (quiet when nothing waits; it also names feedback he wrote on the watch page, EK-044: ask him in one line whether to start). When it reports an export ready, ask him in one line
  whether to make the upload video (`final <project>`), then post it, then clean up. **The clean-up is always asked first**
  (`cleanup <project>` lists it; `--keep-edit` / `--all` with `--yes` only after his yes; settings `"cleanup"` is the
  choice you suggest). The edit-video skill, step 7.
- **When YouTube asks for a login, ask him so he can't miss it (the owner, 2026-12-24).** For every command that fetches
  from YouTube (B-roll, a style card, his links, a reference clip, a recording given as a link): on
  `!! YOUTUBE NEEDS A NEW LOGIN FILE`, "confirm you're not a bot" or "did not accept the login", send at once a message
  of its own, never a line inside a progress update:
  - the heading `## 🔑 YouTube needs your login (2 minutes)`, one sentence on what happened, the numbered steps the command
    printed, and as the last line the question: "Paste the path of the new file here?" Also a push notification when
    you have that tool (no file names or paths in it).
  - Go on with everything that doesn't need it. Use the question box (AskUserQuestion: **I'll make it now** / **Go on
    without it**) only when nothing else is left to do, or when he is there anyway (the plan): it stops the work until
    he answers.
  - His path: `python run.py login "<path>"`. "Same place" / "it's in Downloads": the newest `www.youtube.com_cookies*.txt`
    where his last one was. Never print, read out or commit what is in the file.
  - Before a long search: `python run.py login` (a second). Ask only when a file is there with no login left in it. No file
    at all: don't ask, most videos need none. Ask once, not again and again.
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
- When the owner asks to add something to his preferences, add it as a new line in `CLAUDE.local.md` (private,
  git-ignored; make it from "My preferences" below the first time), in his own words. A lesson that would help every
  creator goes into the playbook too (ask him first: rule 2).

## My preferences
The personal wishes of whoever uses this copy of EditKaro live in **`CLAUDE.local.md`** in this folder (private: on
this computer only, never on GitHub; Claude Code reads it by itself every session). Claude follows them every time,
unless a message says otherwise, and they come before EditKaro's defaults. Ask Claude: "add to my preferences: ...",
and it adds a line there in your words (making the file the first time). Examples: "never cut my intro 'Namaste
dosto'", "keep pauses shorter", "my videos are in Hinglish", "I finish my edits in DaVinci Resolve on Windows".

**What EditKaro already knows** (its defaults for everyone, learned from its first creator's edits: the playbook's
rules 8, 10-12a, 17, 19, 25a, 27a and 27b, the B-roll planner and judge): a repeated line keeps its last take, and a fumble
called intentional stays; **(EK-019)** one thought, one line: said again in other words, the last one stays, but the same words
about two different things both stay; a question is asked once, with the time in the creator's own recording; Hindi "aa" is
a word; every named character or person gets a picture; a described scene gets that exact scene, a
person only introduced gets footage in the video's mood; a clip lasts as long as its explanation; **(EK-019, his review
of 23 Dec 2026)** as much B-roll as the words need, to the end of the video, with no strict share for the face; B-roll
is full screen, a small picture only where he asks for one; a look he names (clean-shaven, a costume) is what the
picture shows; a small GIF never fills the screen when a video of the moment exists; a hook in a video over 10
minutes looks like a teaser (black and white, "COMING UP") until the TV beep; the face sits in the middle of the picture
by itself; the search goes the creator's links, official videos,
fan edits and scene packs, then GIFs; an official clip that came out since is offered beside the library's, and takes over only when it
is the same scene and clearer (EK-024); a clip starts and ends on its subject; a film's title shows only with its clip;
the room behind the speaker is blurred only after a yes, asked once
when the edit is approved (EK-022); a song at the end is heard; a change touches only the part pointed at;
a fact stated is offered the real page that proves it, and a page that is blocked is told, never rebuilt (EK-025): the next good page is
taken, and all that were tried are named, so none is sent twice (EK-031); the few words that were
hard to hear are asked once, on a page where each one can be played, and nothing waits for the answer (EK-033).
