---
name: full-edit
description: EditKaro's full edit, start to end (2.0.0). The clean cut; then Claude looks at the owner line by line (the reader; code sees his gestures and laughs) and shows a short plan for his yes (his colours and a reference clip he points at included); 2.1.0: the storyboard before B-roll (the whole plan beat by beat: purple cards where pictures go, the zooms, words, effects, graphics, the cold open and the TV beep, every line he says, a box to answer at each beat and one Submit) for his yes before any clip is searched; then researchers find where each person's and film's footage is, B-roll, polish with moving graphics, a fresh critic that checks pictures of the finished edit and fixes it until it scores 9.5, the storyboard for his yes (naming what came out different from the first), and DaVinci Resolve; his change requests kept for learning. Use when the owner says "edit the whole video: <path>", "full edit: <path>", picks "the full edit" when asked, answers the plan ("yes, start", "theek hai, start karo", "change: ...") or the storyboard before B-roll ("go ahead", "Beat 4: keep my face", answers sent from the page), says "no plan, just edit", or "autopilot" (all of it without a question).
---

# The full edit (2.0.0)

The same path every time, like an editing team: **clean cut → read → the plan, his yes → the whole plan as a storyboard
before B-roll (purple cards where pictures go, the finishing touches on top), his yes → research and B-roll → the
finishing touches again on the real clips → the critic and its fixes → `export` and `qa` (2.1.0: a problem is fixed
before his yes, not after) → the final storyboard, his yes → Resolve.** Each step has its own skill; this one keeps the order and the three checkpoints. All commands run from the
repo root (`python run.py ...`; `python3` on macOS/Linux).

**His way of working (the owner, 2026-12-14):** editing is a matter of taste, so he sees the edit before it is made,
not after. Ask what you're unsure of in simple words (he is a creator, not an editor). Show him where everything goes
(the storyboard before B-roll) before anything is searched, and the real pictures (the final storyboard) before
Resolve; change it by beat number until he says yes. He answers on the page itself (a box under each beat, one
button), or in the chat. A change he asks for that goes against his own words at that place (he
asks for Ravan's clip where he talks about Hanuman): say so in one line, with what you'd show instead and that the
critic would mark it wrong, then do what he decides (warn, never block). Every change he asks for (at the plan, the
storyboards, after Resolve): `python run.py learn <project> --asked "<his words>" --at "Beat 4" --stage "first
storyboard"` (`--at`: "L34", "Beat 7" or a time; `--stage`: plan, first storyboard (its beats), storyboard, after
resolve): kept in the project (never on GitHub) for the learning round when he wraps up (`studio <project>
--corrections`, the studio skill's learning round: rules only from patterns or his "always", each with his yes). Only
when he says a change should be EditKaro's default for everyone does it go into the code or the playbook (ask first:
rule 2).

**During an edit, only this video's files (2.1.0, vision 009):** his rules already wait for the wrap-up; so do fixes to
EditKaro itself. While a video is being edited, change only `output/<project>/` (and the library, through EditKaro's
own commands). A bug or a missing feature in EditKaro (its code, skills, helpers, the playbook): don't fix it now.
Add a line to `output/<project>/later.md` (`- <what>; where: <command or file>; his words: "<...>"` when he said
something), tell him in one line ("Noted for after this edit: ..."), and go around it with this video's own files. After
the wrap-up its lines become vision tasks (the studio skill's learning round). **The exception:** the edit can't go on
(a crash with no way around): ask him in one line, "EditKaro has a bug here: fix it now (about N minutes) or go around
it?", and do what he says (a fix now gets its own test and commit, and a line in `later.md` saying it was fixed).

**A question is asked once, with the time in his own recording (EK-019, all the way through, in every skill):** before
you ask him anything, `python run.py questions <project>` (what was asked in this video, his answers). A new one goes
through it: `questions <project> --ask "sarcasm or praise?" --line L63 --stage plan` prints how to ask it ("At 1:41 in
your 3:13 video ("wah, kya VFX hai"): sarcasm or praise?": he can play that; the cut's or the edit's time he can't), or
`ALREADY ASKED` with his words: then don't ask. When he replies: `questions <project> --reply "<his words>"`. A question
he passed over is done too: decide yourself, say in one line what you chose. (`brief --check` writes the plan's
questions down by itself and `brief --approve --note` keeps his answer.)

**Before a long stretch without him (EK-020):** `python run.py access` once, right after the project is made (a second; quiet
when all is well). It names a folder where a helper would stop at a permission question nobody sees while he is away. Ask him
once, before he leaves: "May I allow EditKaro's own folders, so no helper has to stop?", and on his yes `access --allow`.
Never add any other folder with it.

**Autopilot (EK-042):** he said "autopilot" (or "decide everything for me"), or the video is made from a stream: `python run.py autopilot <project>` says "on". Then the edit-video skill's section 0b counts for every
step here: the same steps, the same checks, both storyboards made and looked at by you, and no question. Approve without `--note`, write your decisions down (`autopilot <project> --decided`), save the video, send
`autopilot <project> --report` with the link it prints, then wait for his feedback on that page: `watch <project> --open` in the background (EK-044; section 0b, points 6 and 7).

**The mode (EK-048): one word says how much work goes in.** "basic mode", "quick", "save my limit", "low on usage" = `basic`; "standard mode" = `standard`; "advanced mode", "deep", "best quality" =
`advanced`. He says nothing: the setting `"mode"` decides (`ingest` writes it into the project). His word: `ingest ... --mode basic`, or at any time `python run.py mode <project> basic`. "Quick B-roll" is
no mode (only the row in the table below), and "only the mistakes out" isn't one either: that is the clean cut.
- **Your first message names it,** in one line of his language: the line `ingest` prints after `tell him:` (which mode, what it leaves out, the word that brings it back). `python run.py mode <project>` shows it
  again, with every switch and who decided it.
- **The commands know the mode: do what they print and ask for,** not what you remember from a bigger edit. "No researchers in this video": start none. A block that is not in an input (three ideas for a joke,
  music, looks): it is not part of this video. `mode <project>` says `critic no`: leave step 4.3 out.
- **A wish is stronger than the mode:** "basic, but with the critic" = basic and project.json `"critic": true`; the same for `"proof_cards"`, `"research": "deep"`, `"broll_only": "all"`, `"joke_versions": 3`,
  `"viewer_looks": 1`, `"strangers": 3`, `"fun_from_picture"`, `"film_shelves"`, `"joke_designs"`, `"gaming_music_looks"`. One single thing he asks for in a mode without it (a clip where nobody is named, one song): make it, with `"asked": true` on that entry.
- **Changed in the middle:** only the steps still to come follow the new word; what is done stays, and nothing is searched or built again because of it. `mode` prints what is half done.
- **The same in every mode:** the clean cut, the sound and its loudness, private things out, the automatic checks (`qa`, captions), the plan and the storyboards for his yes, Resolve.

## 0. What he said with his request
Never lose a wish: once the project exists, put every wish he gave, word for word, into
`output/<project>/project.json` `"wishes"` (a list). The reader and the plan read them first. Then:

| He says | Where it goes |
|---|---|
| "the film is Ramayana (2026)" | project.json `"film"` |
| "Brand: allthings" | `python run.py brand <project> allthings` |
| "my colours: from my logo" / "from my room" / "accent #E63946" | `python run.py colours <project> --pick logo` / `--pick room` / `--accent "#E63946"` (2.0.0; kept for the brand) |
| "words on screen in Hinglish" / "in English" / "in Hindi" | `python run.py brief <project> --screen-text hinglish` / `english` / `hindi` (2.0.0; kept for every video; "for this video only": add `--this-video`) |
| "Hanuman: https://...", "links: ..." | project.json `"references"`: `[{"for": "Hanuman", "url": "..."}]` |
| "this video, 0:45-1:20: copy its motion graphics" (a link, or a video on his computer) | 2.0.0: `python run.py refclip <project> <link or file> --from 0:45 --to 1:20 --notes "<his words>"` (after the project exists; in the background: it downloads only that stretch; add `--mine` when he says it is his own video). It prints the notes; Gemini watched it unless the notes say "not described yet": then look at its sheet (`refclip/R1/sheet-1.jpg`, a few pictures) and write `refclip/R1/claude.json` (the same keys: summary, copy, graphics, text_style, colours, sounds, music, pace, layout, transitions, cannot), then `refclip <project> --check R1`. The plan's `reference` says what the edit copies |
| "use its colours" | `python run.py colours <project> --pick reference --this-video` (2.0.0; without `--this-video`: for the brand, only when he says so) |
| "cold open", "start as recorded", "open with the war scene line" | the plan's `opening` |
| "no black and white in the hook" / "make the hook black and white with COMING UP" | `"look": {"style": "none"}` / `{"style": "bw", "label": "COMING UP"}` on the plan's `opening` (EK-019: a video over 10 minutes gets it by itself, and the plan says so; settings `"teaser_look": "none"` for every video) |
| "put it in story order" / "arrange it by topic" / "put the later parts where they belong" (EK-021; never by yourself) | project.json `"arrange": true` before `read`; step 2b. "Use the recorded order": `arrange <project> --undo` |
| "make it 10 minutes" / "keep it under 8" / "10 minute mein" (EK-027; only a length for the finished video, in his own message; never by yourself) | after the clean cut: `python run.py shorten <project> --to 10`; step 2c. "The full length after all": `shorten <project> --no`, after his yes `--undo` |
| "keep my face most of the time" / "more clips" | the plan's `face_share` (about 0.7 / 0.45): only when he says so; there is no share to keep to by itself (EK-019) |
| "small pictures beside me" / "Beat 7: small, in the corner" | `"asked": true` with `"layout": "corner"` on those places in plan.json (`"asked": true` on a `pip` in polish.json); for every video: settings `"corner_pictures": true` |
| a mood ("it's a funny parody"), "cute and behind-the-scenes clips" / "real movie scenes", "fast and punchy" / "relaxed" | the plan (`mood`, `how`, `direction`) |
| "no music", "no sound effects", "no clips on my jokes", "B-roll only where I name someone" | the plan's `direction` (music none, sfx none, broll less) and `how` |
| "no blur" / "blur the room behind me" (EK-022: then he is not asked at the end) | `python run.py blur <project> --off` / `--yes` |
| "blur it, but not the scene where I show my room" | `python run.py blur <project> --keep-sharp "L12-L18"` (after `cut`; its lines, or its time in his recording), with `--yes` in the same command when he wants the blur |
| "and save the video" | `render` at the end (edit-video, step 4) |
| "show me the finished video" / "open the watch page" (EK-044) | `python run.py watch <project> --open` in the background: what he sends comes back as lines with their moments (edit-video, 0b, point 7) |
| "autopilot" / "decide everything for me" / "ask me nothing" (EK-042) | `python run.py autopilot <project> --on`; "ask me again": `--off` |
| "no plan, just edit" (or settings `"plan_first": false`) | skip steps 2-3: the storyboard skill's step 1 (directions and openings), as before 1.3.0 |
| "basic mode" / "quick" / "save my limit" / "advanced mode" / "best quality" (EK-048) | `python run.py mode <project> basic` / `advanced` ("The mode", above) |
| "no critic" (or settings `"critic": false`) | skip the critic (step 4.3): straight to the storyboard |
| "fix it until 9" / "only one round of fixes" (or settings `"min_score"`, `"max_fix_rounds"`) | project.json `"min_score": 9` / `"max_fix_rounds": 1` (2.0.0, this video); "enough, show me" during the rounds: `critic <project> --stop` |
| "quick B-roll" / "research deeply" (or settings `"research"`) | project.json `"research": "quick"` (the plain search, no researchers, no library first) / `"deep"` (researchers, in every mode) |
| "B-roll only for the films and people I name" (EK-048) | project.json `"broll_only": "named"` before the planner; back: `"all"` |
| "fresh footage" / "check for new clips" | project.json `"fresh": true` (EK-024: every title is checked for new official clips at the search, whatever its date) |
| "no Gemini" (or settings `"gemini": false`) | project.json `"gemini": false`: the judges map the sources from their sheets alone |
| "no motion graphics" (or settings `"graphics": false`) | project.json `"graphics": false`: no moving graphics in this video (2.0.0); the plain text pop-ups stay |
| "no gesture effects" (or settings `"gestures": false`) | project.json `"gestures": false`: code doesn't look at his face and hands (1.6.0); the reader's pictures alone |
| "no proof cards" (or settings `"proof_cards": false`, EK-025) | project.json `"proof_cards": false`: no green cards for the facts he states, no search for sources; the boxes stay |
| "no maps" / "no old pictures first" (or settings `"maps": false` / `"history_first": false`, EK-032) | leave `maps.json` out / the setting in `settings.local.json`, for every video |
| "Beat 7: https://..." / a path to his own picture or PDF (EK-025) | `python run.py proof <project> --link "Beat 7" "<link or path>"` (his answers from the page do this by themselves; `--final`: a beat of the final storyboard) |
| "set up Gemini" | tell him where keys.json is (`python -c "from editkaro.common import CACHE; print(CACHE / 'keys.json')"`) and to paste `"gemini": "<his key>"` into it himself (aistudio.google.com > Get API key; several keys: a list in the order of use); never ask for the key in the chat. He names a file of his keys instead: copy only the ones he names with a small script, never printing a value |

## 0a. Two recordings at once (EK-029)
A tutorial (his camera and his screen) or a podcast (a camera for each person): `pair` instead of `ingest` (the edit-video skill, step 1). Below
stays the same path, with these differences:
- **In several files, or paused (EK-036):** the inputs say `WHAT WAS RECORDED WHEN`. Where his camera was off the screen is the only picture: no
  punch-in, no blurred room, no B-roll over it because "his face is missing"; where the screen was off his face is right.
- **The views are code's:** `cut` chooses them, `polish --build` again with the reader's marks (a joke, a sincere line: his face). Never lay his
  screen or the other camera as B-roll. The kind of video is `tutorial` or `podcast`: follow that section of the playbook.
- **B-roll:** in a tutorial only where his face is full screen (the plan's input says when) and the thing isn't on his screen; in a podcast few.
- **Polish:** punch-ins only where the first recording is full screen (the input says when); code goes closer on the screen itself. In a podcast a
  name for each person the first time they are seen.
- **The storyboard** has a beat for every change of view, with its reason, and the E list (what is blurred on his screen).
- **His own rules (EK-035):** the ones he said yes to after an earlier video (his corner, no side by side when both laugh ...) are followed by `cut`
  and `polish --build` by themselves; the storyboard names each ("(your rule R12)"). What he asks for in this video is stronger.
- **The critic** gets three more kinds: `private_seen` (always a must: `views <project> --hide "1:20-1:30=x,y,w,h"`), `wrong_view` and `covers_work`
  (`views <project> --show` or `--corner`).

## 0b. A gaming video (EK-028)
`ingest` says `-> a gaming video: ...` when the recording is a game with his webcam in it (the edit-video skill, step 1; not right:
`gamecam <project> --normal` or `--box`). Everything below stays the same path, with these differences:
- **The cut:** the quiet stretches of takes.txt (`references/deciding-takes.md`, "A gaming video"); follow the playbook's gaming section.
- **The reader** gets the whole game with his webcam larger under it, and lines about the game: fail screens, loud moments, tasks, what the
  characters say, his measured reactions. The plan is about what happens in the game, not about films he names.
- **B-roll only where he asks for it,** or names another game, a film or a person and it helps to see it. None is normal: then no
  researchers, no search, and no purple cards.
- **Polish** (its skill, "2b. A gaming video"): the picture glides, jumps or creeps to his webcam for 1 to 3 seconds on real reactions only, the game closer on what he
  points at, "Attempt 3" when he tries again, few and quiet sounds. Look at `game/faces.jpg` yourself before you answer.
- **His gaming card (EK-037):** where he said yes to lines of it (`style gaming`), the plan says so in one line and polish follows it; your preferences for
  him (CLAUDE.local.md) and what he says for this video are stronger. "Without the card": project.json `"style_by_kind": false`.
- **The critic** gets four more kinds (a made-up reaction, a missed one, a cut inside a fight or a line of the game, a long empty stretch).
  When it calls a large face made up: that face goes back to `"no"`, without a second opinion.
- **The fun (EK-040),** polish.json `"fun"` (the polish skill, "2b", its part about the fun): memes, written jokes, words, freezes in grey, black cuts and sounds, from the shelf (`python run.py fun`); after the build
  look at `polish/fun/sheet.jpg`. Beside the critic, strangers watch the edit (the `editkaro-viewer` helpers whose `Input:` lines `critic <project>` prints): a video made to entertain has two marks, "clean edit" and "fun",
  and both must reach 9.5 (EK-053; the polish skill, 2b); repair what nobody laughed at and where they waited. "No memes in this one": project.json `"gaming_fun": false`.
- **Made to entertain (EK-041):** a video from a stream has no number of memes: the moment decides, and it has music at its moments, labels, looks, viewers' comments and
  an ending card (the polish skill, 2b, "A video made to entertain"); besides his words, one helper who hears nothing looks for the fun in the picture (`fun <project> --look`), and the long
  quiet stretches get a second look (`--quiet`; both EK-052). He says "walkthrough": project.json `"gaming_kind": "walkthrough"` (`stream <stream> --walkthrough`
  before the helpers read it), edited with the numbers of before. "More fun, like the streams" for another gaming video: `"gaming_kind": "entertainment"`.
- **Nothing is blurred:** his room is only in the small webcam, so the question about the blur is not asked.
- **A whole stream (EK-030),** "edit this stream, 10 minutes": first the edit-video skill's "A whole stream": the list of scenes and his yes
  (that list **is** the first half of the plan: don't ask for the story again). Then everything here on the project it makes
  (`<stream>-10min`); project.json `"stream"` has the title, the story, each scene with why it was chosen, and the opening. The opening for
  cut.json is printed by `stream --approve`; look at its moments before you take it over, and after the cut run `stream <video> --opening` (EK-052: the event itself is seen in every
  part, the edit-video skill, "The opening").

## 0c. A documentary, or only his voice (EK-032)
`ingest "<voice.wav>" --name <name>` takes a recording that is only a voice (wav, mp3, m4a, flac; `--vertical` for a vertical video): it says
`only a voice, no picture of you`, the picture is plain dark until the pictures are there, and the kind of video is `documentary`. A
documentary with his face in it: project.json `"genre": "documentary"`. Everything below stays the same path, with these differences:
- **The cut:** a story teller's pauses up to 1.2 s stay; the "talking to myself" parts and the retakes go as always.
- **The reader** gets no pictures of him (a voice alone), and marks when and where things happen (`when`).
- **Maps, before the planner** (step 3b.2): `python run.py map <project>` lists the dates and places he says. Where the viewer must know *where*
  (a story that moves, a state that grows, a place he can't picture; about 2 or 3 in 10 minutes, none is fine too), write
  `output/<project>/maps.json` (how: the top of `editkaro/maps.py`). **Every thing on a map has a source**: old borders from `map --find
  "<name>"`, a place or a way from a page that says it (search the web, copy its sentence word for word). Nothing sure: no map, or only the
  place without a border. Then `map <project>` until no PROBLEM, look at each picture in `maps/` yourself, and go on with `broll --plan`.
  The first time it asks for its files: `map --get` (88 MB, once): say so in the plan, his yes to the plan is the yes to it.
- **A map of today shows India with all of Jammu and Kashmir, Ladakh and Arunachal Pradesh**; code refuses any other outline. Never add a map
  from anywhere else (a picture from the web with another border): with India on it, only EditKaro's own.
- **The planner** fills every second (a voice alone) and asks for old pictures first; no researchers for people nobody filmed: `broll
  <project>` looks in the museums and Wikimedia Commons by itself, films and serials only for film characters he names.
- **Prophets, the Sikh Gurus and others whom believers do not picture** never get a picture by our choice; the storyboard before B-roll
  asks him once.
- **Polish:** no zooms on him; `when` cards and one `years` line that comes back (the polish skill); a film scene gets its name and year on
  screen. Where people die or pray: no joke, no sound effect, the music down.
- **The critic** gets `map_wrong`, `film_not_named` and red cards for seconds without a picture.
- **The description** gets one line per picture whose licence asks for it, and the maps' line (`credits.md` has them; `post` puts them in).
- Tell him once: YouTube does not pay for videos that are only pictures scrolling by without a story of their own
  (https://support.google.com/youtube/answer/1311392); his own voice telling his own text is what makes the difference.

## 1. The clean cut
The edit-video skill, steps 1-3: `ingest` (background), the kind of video, `takes`, the reading for thoughts said twice
(`takes --by-meaning`, EK-019), cut.json, `cut --check`, `cut`.
Not `export` or `resolve` yet.
Then the names (2.1.0): `python run.py captions <project> --names`, the edit-video skill's step after `takes`: fix wrong
names and numbers with `fixword` before the reader and the plans (settings `"names_check": "end"` skips it).
Then the words that were hard to hear (EK-033): `python run.py unclear <project>`, the edit-video skill's step 3a: its page opens in the background
and the reader starts at once. His answers may come at any time: they reach the plans by themselves; build again where `next:` says so,
with your next build.

## 2. The reader: EditKaro looks at him
```
python run.py read <project>
```
A picture of him per line (face and hands, at the line's loudest word), and the marks code measures (laughter,
louder, a pause, fast/slow, looks away), in `read/read-input.txt` (or `read/parts/read-part-NN.txt`) with
`read/sheet-NN.jpg`. 1.6.0: code also looks at his hands 10 times a second and his face 5 (a heart with both hands,
fists at his chest, thumbs up, a hand resting on his chest, a hand on his face; a laugh, a big smile): marks on the
lines and a pink picture at each gesture; about 0.4 s per second of recording the first time (a 10-minute video: about
4 minutes; in the background), then only new stretches after a change to the cut. About 1.5k Claude tokens a sheet. Start one
**`editkaro-video-reader`** helper per part, all at once (prompt: "Input: output/<project>/read/read-input.txt").
If the helper type isn't available yet: a general helper with "You are the EditKaro video reader. Read
.claude/agents/editkaro-video-reader.md; everything after its front matter is your instructions. Input: <path>". Then
```
python run.py read <project> --check     # joins the parts; until no PROBLEM; prints a short summary
```

## 2b. Story order (EK-021): only when he asked for it
project.json `"arrange": true` (or settings): the reader names the topics too. Then
```
python run.py arrange <project>          # arrange.json and his list; nothing changes
```
A long video (several parts), or asked after the reading: it writes `read/topics-input.txt` (text only) for one more
`editkaro-video-reader` helper ("Topics only. Input: ..."); run it again after that. Read the lines for you: a `CHECK` line says "as I
said before", "one more thing" or "but" where it may no longer fit: change arrange.json's `"order"` (keep that line where it was), or
note the words to take out in cut.json after his yes. `"opening"` there is 3-6 short lines, a trailer: when it is the best opening,
use it as the plan's `opening`. Run the command again after a change (it checks). The plan message shows the list by itself. After his
yes: `brief --approve`, then **`python run.py arrange <project> --approve --note "<his words>"`** (every decision goes along, the cut
is made again, line numbers change; brief.json and reader.json are renumbered), then go on with step 3's last lines. He says yes to
the plan but not to the order: leave it out. A `LOOK` line: a thought now said twice close together: decide it in cut.json.

## 2c. "Make it 10 minutes" (EK-027): only when he asked for a length
Together with step 2 (its helper can run beside the reader's; after `read --check` run `shorten` again, so it knows the jokes):
```
python run.py shorten <project> --to 10    # says how long it is now; writes read/shorten-input.txt (text only)
```
Start one **`editkaro-video-reader`** helper ("Length only. Input: output/<project>/read/shorten-input.txt"), then
`python run.py shorten <project>`: a `PROBLEM` is mended in read/shorten.json (by you). It prints his list, then lines for you:
- **Read every join it prints** (the words before || the words after). Does the talk go on? A hole, a "but" with nothing before it, a
  "second" without a first (`CHECK`): change that stretch's edges in read/shorten.json, or `--keep` that number, and run it again.
- **Would you, as an editor, let this go?** A line he was proud of, the best joke, a wish of his: put it under `must_stay`.
- "11:30 is the honest limit": say it as it is. Never talk him into losing a real point.

The plan message shows the list by itself (`brief --check`). Or the page with a tick box a row, in the background:
`python run.py shorten <project> --open`; it ends when he presses a button. **His answer:** "keep 2 and 5" -> `--approve --keep 2,5`;
"take 12 too" -> `--approve --take 12`; "yes" -> `python run.py shorten <project> --approve --note "<his words>"`. No answer about the
list, only about the plan: ask once; nothing goes without his yes (`broll` waits for it). When he also asked for story order: `brief
--approve`, then `shorten --approve`, then `arrange --approve`.
After it everything goes on with the short version. The full one stays: a second timeline in Resolve ("full version - only the
mistakes out"), without B-roll. "Polish the full one too": `python run.py shorten <project> --full` makes a second project; tell him
first what it costs (it prints it): the clips for the extra minutes, then polish, the critic and the storyboard once more.
"Bring 5 back" later: `shorten <project> --approve --keep 5`, then `broll --check`, `--place` and `polish --build`.

## 3. The plan, and his yes (before anything expensive)
Read `read/reader.json` (small), his wishes, `CLAUDE.local.md`, and `data/editing-playbook.md`: "Opening, middle,
ending", "Funny moments, parody and lists" and the section for this kind of video. Write `output/<project>/brief.json`:
```json
{"version": 1,
 "understood": "A review of Ramayana (2026) by an excited fan: the war and Hanuman are great, the songs drag. Your verdict: watch it in a theatre.",
 "mood": "informative",
 "direction": {"name": "Lively fan review", "what": "short pauses, the trailer's scenes when you describe them, the names on screen, music only at the start and the end",
               "pace": "tight", "zooms": "card", "text": "card", "sfx": "few", "music": "intro_outro", "broll": "card"},
 "opening": {"kind": "cold_open", "from": "L88", "to": "L90", "what": "open with your boldest line about the war scene, then your real start"},
 "how": ["When you describe a scene (Hanuman's leap): that exact scene from the trailer.",
         "When you introduce an actor: a calm clip of them in the film, their name on screen.",
         "Your jokes keep your face: a zoom on the punchline, a small sound after it."],
 "effects": [{"line": "L95", "what": "your rating on screen", "why": "you give a thumbs up with both hands"}],
 "sources": [{"who": "Ram (Ranbir Kapoor)", "where": "the official trailers first, then the teaser and the song videos"}],
 "unsure": [{"line": "L63", "question": "'wah, kya VFX hai': sarcasm or praise? (I'll treat it as sarcasm: your face, no clip)"}],
 "questions": [],
 "marks": []}
```
- **Plain words**, as he talks (Hinglish where he used it). Never an editor's word ("density", "visual language",
  "narrative", "coverage": `--check` refuses them).
- **A hook ends on a clean line** (`brief --check` WARNs on a filler or a broken-off end and names a better line). "Keep the
  fumble" at a hook's end means the mumble right after its last words: the cut's opening `"tail": [from, to]` (up to 1.5 s).
- **He reads it in a minute** (about 15 lines): `understood` 1-2 sentences; each point one short line (`--check` counts
  the letters). The details (every person, every scene) belong to the planners, not to the message: name the main
  people; more than 6 sources are kept for the planners and named in one line.
- `mood`: funny, playful, serious, emotional, informative, inspiring, angry, calm, hype. `direction`: as the storyboard
  skill's directions (pace tight / normal / loose; zooms, text, sfx none / few / card / more; music none / intro_outro
  / card / more; broll less / card / more). `opening`: as the storyboard skill's openings (as_recorded, start_at,
  cold_open: from the reader's `hooks`, playbook rule 19). Several hook lines, like a trailer: `"parts": [{"from": "L88",
  "to": "L88"}, {"from": "L40", "to": "L40", "say": "<the exact words to play, a piece of the line>"}]` instead of
  `from`/`to`, in the order they play: as many as the opening needs; 3-40 s, a longer video up to 8 % of it (at most
  90 s).
- `face_share`: **leave it out** unless he asked for more of his face or more clips (EK-019; the owner: "There is no strict
  rule for that. If in video the references and b-roll is required, we should use that"). B-roll goes where his words need
  it, full screen, to the end of the video; the share it came to is a number on the storyboard.
- `how`: 1-5 short points: what each kind of line gets (the reader's marks), in his words.
- `sources`: per person or film, where the clips will come from (his links first, then what you know of their films
  and shows, official, fan edits, GIFs), one line each.
- `unsure`: at most 3, each a question with what you'll do if he says nothing. `questions`: at most 2, only when truly
  unclear: "Should the video feel funny, serious, or emotional?", "Show more of you, or more clips?", "Funny
  behind-the-scenes clips, or real movie scenes?", "Fast and punchy, or relaxed?"
- `marks`: changes to the reader's line marks (`{"line": "L34", "mark": "sarcasm", "note": "..."}`, or `"none"`),
  from his answers.
- `reference` (2.0.0, needed when he gave a reference clip: `python run.py refclip <project>` shows its notes): one
  sentence, at most 200 letters, what this edit copies from it, in his words ("Titles slide in on a yellow bar with a
  whoosh, a zoom on every punchline, like your clip"). Only what EditKaro can make (its notes say what it can't).
```
python run.py brief <project> --check    # until no PROBLEM; it prints the plan message
```
1.6.0: a `NOTE` names a heart with his hands or a hand on his chest code saw where the plan has no effect ("an effect
(hearts) there?"): add it to `effects` when the reader confirmed the gesture, or leave it (a hint, never a must).
**His colours (2.0.0), once per brand:** `python run.py colours <project>` (a second). When every colour comes from
"EditKaro" (his brand has no colours yet), run `python run.py colours <project> --suggest` (seconds: his logo and his
room) and read `colours/choices.png`. With several brands and none named for this video, the brand is asked first
(the polish skill, step 0): put "Which channel is this video for?" in the same call.
**His YouTube login, while he is here:** `python run.py login` (a second). Only when a file is there and no login is left in
it: "No login is left in your YouTube file. Make a new one now, so the B-roll search doesn't wait for you later?" (**I'll
make it now** / **Go on without it**) in the same call, with the steps it prints above the plan; with 4 questions already, as
a line under the plan. No file at all: don't ask, most videos need none.
**The words' language (2.0.0), once:** when `brief --check` ends with an ASK ONCE line, add "Which language for the
words on screen (pop-ups and graphics)?" (**English** / **Hinglish in Roman letters** / **Hindi in Devanagari
letters**, the one it recommends first) to the same call. His answer: `brief <project> --screen-text
english|hinglish|hindi` (kept in settings.local.json: never asked again). No answer: the guess from the recording,
asked
again with his next video, never twice in this one.
Show the printed message **as it is**, then ask in ONE AskUserQuestion call: "Does this plan look right?" (**Yes, start
editing** (Recommended) / **Change something**: he types what) plus `questions`, if any, plus (when asked for above)
"Your colours for the text and graphics?" (**From your logo** / **From your room** / **EditKaro's own (yellow)**, each
with its codes, and the picture's full path so he can open it) and the words' language. At most 4 questions in the
call: the plan, the colours, the language, then `questions` (decide the rest yourself and say it in `unsure`). His
colours answer: `colours <project> --pick
logo|room|editkaro` (after `brand <project> <name>` when he named the channel): kept for the brand, never asked again
for it. No answer: EditKaro's own, asked again with his next video. The colours, the channel and any other question that
is not in brief.json go through `questions --ask` first (above). His plan answer:

| He says | You do |
|---|---|
| "yes", "yes, start", "theek hai, start karo", "you decide" | `python run.py brief <project> --approve --note "<his words>"`, then `python run.py cut <project>` (the opening is part of the cut) |
| "change: open with the Hanuman line", "1:35 is just a joke", "Ram: only trailer clips", "use this for Sita: https://..." | `questions <project> --reply "<his words>"`, then change brief.json (and `references`; an `unsure` or a question he has now seen comes out: `--check` refuses it), `brief --check`; a small change: say in one line what changed, then `--approve --note "<his words>"`; a big one (another mood or opening): show the plan again and ask again |
| "always do this" | offer it for his preferences (`CLAUDE.local.md`), in his words |

Nothing is blurred now (EK-022): he is asked once, at the end (step 4.6). Only with settings `"background_blur": "auto"`:
`python run.py blur <project> --check` here, and `blur` before `export` when it says so. His face is put in the middle of the
picture by code when he sat a little to one side (settings `"center_face"`): never ask him about it.

## 3b. The storyboard before B-roll: the whole plan, his yes (2.1.0, before any search)
He sees the whole edit as planned, beat by beat, before anything is searched: where each picture goes (a purple card
saying what it will show), and everything else as it will be (zooms, words on screen, effects, moving graphics,
sounds, music, the cold open and the TV beep), with every line he says under the pictures (so he can also fix a word
written wrong). He knows nothing is searched yet: he wants to see what you plan to put there.
1. **The video's name:** `python run.py storyboard <project> --name "<2-4 words: what the video is>"` (from
   reader.json's `video.about`: "Ramayana review", "Hanuman's best scenes"). The pages are then called
   "<name>: storyboard before B-roll" and "<name>: final storyboard (with B-roll)".
2. **The planner** (a documentary: its maps first, 0c): the `broll` skill, step 1 (`broll <project> --plan`, the `editkaro-broll-planner` helpers,
   `broll <project> --check`). Its input starts with THE PLAN and every line's `{mark}`: the planner follows them (a
   `{scene}` gets that scene, an `{intro}` a clip in the video's mood, a `{punchline}` keeps his face).
3. **The sketch:** `python run.py broll <project> --sketch` (seconds, no search): every planned picture as a purple
   card in its place (what it will show, how long, where: full screen; a corner, a ring or a pile of photos
   only when he asked), laid out by the same rules as the clips will be; GIF slots as blue markers.
4. **The finishing plan, on top of it:** the `polish` skill, steps 1-3 up to `polish <project> --build` (zooms, words
   on screen, sounds, music, the plan's effects, moving graphics, the logo, the outro). `pip` works on the cards (they
   carry the plan's ids). Not `export`, `render` or `resolve`: they refuse a sketch.
   **Proof cards (EK-025):** the lines the reader marked `fact` get a green card by themselves (`broll --check` adds the places
   `PR1`, `PR2` ... to plan.json: never write or change those there; `python run.py proof <project>` lists them, `--skip PR2`
   takes one out). Nothing goes on top of them: no pop-up, no zoom. No facts, no cards.
5. **The page:** `python run.py storyboard <project> --first` (seconds), then **in the background**
   `python run.py storyboard <project> --first --open`: it opens his browser on the page (only on this computer, with
   a key) and ends by itself when he presses **Send my changes** or **Looks good, go ahead**, printing his answers
   (you're told when it ends). In the chat, 3-4 lines: what it shows (how many beats and pictures to find, the
   opening, the effects and graphics, anything you're unsure of), that he can write under any beat and press one
   button at the end, or answer here; with green proof cards: that he can paste a link or a file's path in a card's lower box, press
   "No proof here" or write his feedback in the upper one, and that you look for the ones he leaves empty. Ask nothing else while the page waits. If he answers in the chat instead, stop
   the page (its task) and go on from his words.
6. **His answers** (`python run.py storyboard <project> --first --replies`: one line per answer, with the beat, its
   line and ids; the file is `storyboard/first-replies.json`):
   - **Looks good, nothing written:** `python run.py storyboard <project> --first --approve --note "looks good (page)"`.
   - **A link or a file in a box** (`| his link: ...`, EK-025) is put in its place by the page itself: read what it printed (his
     link searched first at that place, his file in `mine/`, a proof card's source). Nothing to do, except a beat where no
     picture was planned: add a place there, then `proof <project> --link <its id> "<the link>"`.
   - **Answers:** do each at its beat only (the storyboard skill's change table): a word written wrong ("L12 says
     Raavan, not Ravan") -> `fixword <project> "wrong" "right" --at <second> --his`; another picture, his face instead, a
     pile with the people he names -> that item in plan.json (`what`, `look_for`), `broll --check`, `broll --sketch`;
     a zoom, words on screen, a sound, an effect or a graphic -> polish.json, `polish --check`, `polish --build`; the
     opening or the TV beep -> brief.json / cut.json, `cut`, then `broll --sketch` and `polish --build`. Record each
     (`learn --asked "<his words>" --at "Beat 4" --stage "first storyboard"`). A change against his own words there:
     say so in one line (above), then do what he decides. A wish EditKaro can't make yet: say so plainly and offer the
     nearest it can.
   - Then `storyboard <project> --first` and `--first --open` again, and say in the chat only what changed. Answers
     sent with **Looks good, go ahead** are small notes: make them, then `--first --approve` without asking again
     (a big change, another opening or many pictures: show it again).
   The search and the researchers wait for this yes (`broll` stops with a message; `--anyway` when he says "just find
   the clips"; settings `"first_storyboard": false` skips this step, as before 2.1.0).

## 3c. The pages that prove his facts (EK-025; only with green cards; beside the researchers; in basic mode only for a link he gave)
After his yes to that storyboard. It needs no graphics card and little of anything: run it while the researchers search.
1. `python run.py proof <project> --search` writes `proof/search-input.txt`: every fact he gave no link for. **ONE**
   `editkaro-fact-finder` helper for all of them (prompt: "Input: output/<project>/proof/search-input.txt"; type not available
   yet: a general helper with "You are the EditKaro fact finder. Read .claude/agents/editkaro-fact-finder.md; everything after
   its front matter is your instructions."). Then `proof <project> --check` until no PROBLEM. Nothing to search: skip this. Also on
   "quick B-roll" (it is one helper).
2. `python run.py proof <project> --make` (about 15 s a page) opens each page, marks the sentence, compares the numbers and makes
   the clips. **Read every line it prints:**
   - `ready`: nothing to do. A `NOTE the marked words are small` (a PDF in a vertical video, EK-031): `--quote` with fewer words of the same
     sentence, those with the number or the name. A `NOTE where is it from?`: ask him, then `--label PR1 "<site or paper, date>"`.
   - `the words are not on the page`: one of the sentences it names says the fact? `--quote PR1 "<that sentence, as it is there>"`. None
     does: say so; never a sentence that only looks like it.
   - `!! THE NUMBERS DIFFER`: his number and the page's. Never choose for him, never touch his words. Another sentence of the same
     page may have the very number he means (dollars and rupees, one weekend and the whole run): `--quote`.
   - A blocked page of the search gives way to its next one by itself (EK-031, up to 5 pages a fact); `tried first: ...` names them.
   - `!! none of these 4 pages can be shown` / `!! ... Nothing is shown there` (blocked, paid, a login, a robot check, cookies): never go
     around it, never look for a copy of that article elsewhere. His own link is never swapped.
3. **One message to him for all that is open**, in a few lines, and go on without waiting: each fact with his words, both numbers or
   the reason, and what he can answer: "show it" (`--show PR3`), "leave it out" (`--skip PR3`), a link or a file (`--link PR3 "..."`),
   "save it as a PDF" when the page is one he can read himself. **Every page that was tried stands in that message, with why** (his ask of
   25 Dec 2026: "so I don't end up sending the same one"). `--link` says `NOT TAKEN: I already tried this page` for one of them: tell him
   at once, in one line; `--again` only when he then says so. A PDF of that very page is welcome: its sentence is marked by itself. A plain card with the source's name (`--card`) or a page without a
   marked line (`--plain`): only when he asks for it.
4. `broll --place` puts the clips on V2 by itself, and says `NOTE PR3: his face stays` for the others. They are also at the top of the
   final storyboard and in `todo.md`. After an answer: the command, then `broll --place` and `polish --build`.

## 4. B-roll, polish, the critic, export and qa, the storyboard, Resolve
1. **B-roll:** the `broll` skill from step 1b (the planner ran in 3b); `broll --place` swaps every purple card for
   the clip found (or a purple "still needed" card).
   **EK-017 phase 2, no waiting for the sharp clips:** after the judges, `broll <project> --place --draft` (the search's small
   copies stand in), then `broll <project> --sharp` **in the background** while polish and the critic (steps 2-3) run. A
   `--place` after a fix: with `--draft` too while `--sharp` still runs. Before step 4: `--sharp` once more, until it says every clip
   is its sharp one. "Soft" or "low quality" about a stand-in is no finding.
   **His list, at once (2.1.0, the owner):** no third search for a place still needed. Right after `--place`, while
   polish and the critic run, tell him in a few lines what you want (`todo.md`: what, where, how long, one line
   each). His files: into `output/<project>/mine/` named after the place (two of his GIFs for one place: join them
   into one `P7.mp4`; a GIF repeats for as long as its slot), then `--place`. "Not found" / "skip it": that item's
   `"none_found": true` in plan.json, then `--place` (the judge's unsure match goes in, or his face stays). The critic
   never scores his own files or those places (his words: "I tried my best ... exclude this out of your rating").
   **The researchers (1.5.0)**, between the planner and the search, unless "quick B-roll" (the broll skill, step 1b). Run the command in
   every mode: in basic and standard it says `no researchers in this video` and asks the library alone (EK-048), then go on with the search:
   `broll <project> --research`, one `editkaro-broll-researcher` helper per file (all at once: they search the web
   for each person's best footage), `broll <project> --research --check`; then the search gathers each subject's
   pool, maps its sources (Gemini when on), and the judges choose a subject's places together.
   **2.1.0, the library first (vision 010 phase 3):** `--research` asks the B-roll library before any researcher runs: a
   person whose places all have a good library moment gets no researcher, a covered place goes to the judge with library
   moments and no internet search, and after the judges `broll <project> --turned-down` searches at once the places whose
   library moments they turned down (then judges for the new sheets). `broll <project> --research --dry` lists what the
   library covers without running anything. `"library_first": false` = as before. EK-018: a low-quality library clip never
   covers a place (a better copy is searched first); when he gives clips filmed in a cinema hall, mark them with `python
   run.py library --low <link> --why "filmed in a cinema"`. EK-024: the search also checks the video's titles for newer official
   footage and searches an official clip for characters that have none (the broll skill, "Newer and clearer footage"): give him the
   lines it prints in one sentence. Its moments are also ordered by
   meaning (vision 010 phase 5; the first search fetches a 58 MB model once; `"library_meaning": false` = words alone).
   **2.1.0:** every place has a `need` (the planner writes it; `broll --check` fills the rest from the reader's marks and
   the plan) and the search goes step by step from it (`broll <project> --steps` lists them without searching); a place
   left empty says why on its card and in `todo.md`.
   **EK-017:** the search prints how long it will take (and again every 10 places or 10 minutes): give him
   that number. Watch its output for a line starting with `!!` (Monitor). `!! YOUTUBE NEEDS A NEW LOGIN FILE`: ask him at
   once in a message of its own he can't miss (`## 🔑 YouTube needs your login (2 minutes)`, the steps it prints, last the
   question "Paste the path of the new file here?"); then `python run.py login "<path>"`. The search goes on meanwhile and
   tries the refused videos again by itself (the broll skill, step 2; CLAUDE.md, "When YouTube asks for a login").
   **The GIF hunt (2.1.0, vision 012 phase 2):** after the search, before the judges (the broll skill, step 2b):
   `broll <project> --hunt`; when it writes `broll/hunt/hunt-NN.txt` (places still empty), one
   `editkaro-broll-researcher` helper per file (all at once: at most 2 web searches a place, 10 a video), `--hunt
   --check`, `--hunt` again (it fetches the pages and makes new judge sheets). Skipped on "no GIF hunt" (settings
   `"gif_hunt": false`), on "quick B-roll", and in a video without researchers (EK-048: the command says so).
2. **Polish:** after 3b the finishing plan exists: only `polish <project> --build` again (it fits the real clips;
   change polish.json only where a clip changed what he sees). Without 3b: the `polish` skill (THE PLAN and the marks
   are in its input too: zooms on punchlines, the plan's
   effects, sounds after the joke). 1.6.0: an effect at a line where code saw his hands needs no "where": `polish
   --check` takes it from his hands (its YOUR HANDS line). 2.0.0: moving graphics (the subscribe button on his
   `{cta}`, a rank badge on a `{list_item}`, a name tag, a topic tag for a long part ...: the polish skill's
   "graphics"); `--build` draws them (about 15 s each at 1080p, 45 s at 4K; kept when nothing changed). When the
   input's GRAPHICS line says NOT AVAILABLE, plan none and tell him in the report how to switch them on (Node.js
   22.19+ from nodejs.org, then "set up the graphics": `python run.py graphics --setup`, about 270 MB once).
3. **The critic (1.4.0)**, unless he said "no critic" or the mode has none (`mode <project>`: `critic no`, EK-048): a fresh helper looks at
   pictures of the finished edit before he does (no render), with the words said under each, and is never told why
   anything was chosen.
   ```
   python run.py critic <project>            # about 3 minutes for 5 minutes of video; about 1.5k tokens a sheet
   ```
   Start one **`editkaro-critic`** helper per part, all at once, always fresh (prompt: the input's path; one part:
   "Input: output/<project>/critic/r1/critic-input.txt"). If the helper type isn't available yet: a general helper
   with "You are the EditKaro critic. Read .claude/agents/editkaro-critic.md; everything after its front matter is
   your instructions. Input: <path>. Read only the input, its sheets, data/editing-playbook.md and CLAUDE.local.md;
   run no commands." Never tell it the planner's or the judges' reasons, or what you expect it to find.
   ```
   python run.py critic <project> --check    # until no PROBLEM; then it lists what to fix and what goes to him
   ```
   - **A second look** when `--check` says a serious problem waits for one: `critic <project> --second`, one more
     fresh helper on `critic/r1/second-input.txt`, then `--check` again. Two critics agree (or code measured it), or
     it goes to his list. Put right already, because it was plainly wrong? No second look then: `critic <project> --again` goes on, and that round's
     fresh helper sees it as it is now (gone = fixed; still there = two critics saw it). It refuses only while one that waits is unchanged.
   - **Fix** each TO FIX line at its ids only, as the storyboard skill's change table does: another candidate, or
     the trim in `picks.json` ("in"/"out": "start P12 1 s later"), `"removed_by_you": true`, the clip after the
     line (its anchor), `"until"` for a clip as long as its words, the text, zoom or sound in `polish.json`.
     Then `broll --place` and `polish --build`. A fix that goes against the approved plan, his words or a clip he
     praised: don't make it: `critic <project> --skip X3 --why "<why>"` (it goes to his list).
     Put right although the rounds are over: `critic <project> --fixed X1 --why "<what is different now>"` (off "not sure"; the storyboard says so).
   - **The score and the 9.5 rule (2.0.0, his rule):** every `--check` prints a SCORE out of 10 for six areas (the
     cut, the sound, B-roll, the picture and graphics, the story and the opening, his rules), added up by code from
     what is still open; a must left keeps it at 9.0 at most. Under 9.5 (settings `"min_score"`) it says what to fix:
     fix it, then `critic <project> --again` (only the pictures that changed, with their neighbours), one fresh
     helper, `--check`; repeat while it says so (three rounds of fixes in advanced mode, one in standard: `"max_fix_rounds"`). It stops by
     itself at 9.5 (with no must left), when nothing changed, or after the last round, with the honest score; what is
     still open goes to his list. Never tell a critic the score or what you fixed (blind, always fresh). He says
     "enough, show me": `critic <project> --stop --why "he said: enough, show me"`. Stopped for another reason: say that one, never that he said it.
   - Nothing to tell him yet: the storyboard page shows the score and his list at the top ("I'm not sure about
     these", by beat).
4. **Export and qa, before he sees it (2.1.0, vision 009):** `broll <project> --sharp` first (every clip its sharp one); after the critic's last round (or after polish, with no
   critic), the edit-video skill's step 4 checks, on the edit he is about to see: `python run.py export <project>`
   (the Resolve files; never the edit copies here: on Linux they wait for his yes after the storyboard), then **`python run.py
   together <project>`** (EK-016: `qa --listen`, the caption check and the final storyboard's pictures at the same time, never next
   to another heavy job; it prints each one's result). A misheard word: `fixword`, then `export` and `storyboard` again.
   A FAIL is fixed before the storyboard (it says how; then `broll --place` / `polish --build` if B-roll or polish changed,
   then `export` and `together` again: joins heard before are not heard twice), so his yes is for an edit that already passed. qa's
   "check" lines go in the message that sends the page (one line each, with their beat); anything you still have to ask
   him goes there too, once, through `questions --ask --line` (the time in his own recording).
5. **The final storyboard:** the `storyboard` skill, sections 2-3 (its pictures are already made by step 4, else `storyboard <project>`; then
   `storyboard <project> --open` in the background, as in 3b; "approved", "Beat 7: no zoom", "just open it"). In your message,
   name the critic's score and its list in a line or two (how many, the serious ones); under 9.5, say so plainly and
   what needs him; qa's "check" lines (step 4); and what came out different from the storyboard before B-roll (the
   page lists it at the top: a picture with no good clip found yet, one left out, one new), so he sees only what's new
   to him.
6. **The question about the blur, then Resolve.** EK-022: while he looks at the final storyboard, run `python run.py blur
   <project> --offer` in the background (alone; a few minutes; it says so when there is nothing to ask). After "approved", and
   only then, ask him as the edit-video skill says (step 4, "The background blur": the two pictures, the edge, the minutes,
   "Do you want it?"). Yes: `blur`, `polish --build`, `export`; no: `blur <project> --off` and the line it prints. His yes to
   the storyboard still counts after the blur. If his answers on the storyboard changed what is on screen, the minutes changed
   too: `--offer` again. "Just open it": no question, no blur. "The two outline models differ": the edit-video skill, step 4.
   **Resolve:** after his yes, `qa <project>` again only when his answers changed the edit (a clip, a zoom, a word, the
   cut: `resolve` makes the Resolve files again by itself when the timeline changed since `export`; `qa --listen`
   again only when the cut changed), then `resolve <project>` and the report (the edit-video skill, steps 4-5). He said
   "looks good" and nothing changed: straight to `resolve`.

## Never
- Start the B-roll search, downloads or polish before his yes to the plan (unless "no plan, just edit"); start the
  research, search or downloads before his yes to the storyboard before B-roll (unless "just find the clips" or
  settings `"first_storyboard": false`).
- Ask more than "Does this plan look right?" and two more questions (besides the colours and the words' language,
  each asked once); ask what you can decide.
- Change a part of the plan he didn't point at.
- Blur the room before his yes, or let Resolve open before the question was asked (step 4.6).
- Change EditKaro's code, skills, helpers or playbook during an edit: a line in `later.md` instead (unless the edit
  can't go on and he says "fix it now").
- Make a "could fix" (taste) yourself, or a fix the critic's list leaves to him; start a critic round `--check` didn't
  ask for (after 9.5, or after the last round); `--skip` a fix only to raise the score (only what goes against the
  approved plan, his words or a clip he praised).
