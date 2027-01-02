---
name: polish
description: EditKaro Phase 4. The finishing touches on an edit, matched to the style card — punch-in zooms on the words that matter, text pop-ups (film titles, names, numbers), sound effects on jokes and reveals, a music bed ducked under the voice, the logo and outro — then a polished preview and a DaVinci Resolve timeline with a one-click build script. Use after the clean cut (Phase 1) and B-roll (Phase 3) when the owner asks to "polish", "finish the edit", add zooms, text, sound effects or music, or a full edit.
---

# Polish (Phase 4)

All commands run from the repo root: `python run.py polish <project> ...`. The full spec: `docs/phase-4-polish.md`.
Claude writes one small plan (`polish.json`); code does everything else (levels, timing, ducking, drawing, the Resolve
files). Claude never watches video: it reads `polish/polish-input.txt` (one line per sentence).

## 0. Before you start
- The project has a clean cut (`timeline.json`); B-roll (Phase 3) is placed if the owner wanted it (`broll --place`).
  **A full edit (2.1.0):** the first time, polish runs on the purple sketch (`broll --sketch`, before any search: the
  full-edit skill, step 3b): plan and build everything as usual (a side picture by its plan id works on the cards),
  for the storyboard before B-roll. After the search and `broll --place`: only `--build` again (no new plan).
- The style card (`styles/<style>/style.json`) sets how much of each: its line is at the top of the input.
- Sounds, music and brand files: settings.json `sounds_folder`, `music_folder`, `brand_folder`, else EditKaro's own
  folders, else ClipKaro's next to EditKaro. The input's MOODS line says which moods have files (1.0.0: a mood the
  folder lacks gets EditKaro's simple built-in sound; `python run.py sounds` shows the folder and each mood's count).
- **The brand (1.0.0)**: which logo, outro and fonts this video gets. `python run.py brand <project>` says it and why.
  With several brands (one folder per channel, as ClipKaro keeps them) and none chosen, the video gets **no** logo or
  outro, never a guessed one: ask the owner once (`python run.py questions <project> --ask "..."`) which channel it is for, then `python run.py brand <project> <name>`.
  His usual one can go in `settings.local.json` `"brand"` (private, wins over settings.json). The brand also goes to
  PostKaro with the post kit, so it posts to the matching accounts.
- **The colours (2.0.0)**: the pop-ups are drawn in the brand's colours (`colours.json` in its folder: background,
  text, accent, accent2), else EditKaro's own (white words, dark box, yellow bar). `python run.py colours <project>`
  says which and from where; a hard-to-read pair is warned about (`! colours:` in the build's report): tell him, never
  change his colours yourself. A brand with no colours: the full-edit skill asks once (`colours --suggest`, `--pick`).

## 1. Input
```
python run.py polish <project>
```
Read `output/<project>/polish/polish-input.txt` in full (about 1 line per sentence; a 30-minute video is ~700
lines). B-roll already on V2 and GIF slots are shown at the end of their line.

## 2. Write `output/<project>/polish.json`
First read `data/editing-playbook.md`: "Universal" (zooms, text, transitions, opening and ending, sound) and the section
the input's `KIND OF VIDEO` line names. When the STYLE line says no card applies (a vlog, a tutorial ...), the
playbook's amounts decide how many punch-ins, pop-ups, sounds and how much music.
```json
{"version": 1,
 "sections": [{"from": "L1", "to": "L40", "name": "hook and intro", "music": null},
              {"from": "L41", "to": "L180", "name": "the story", "music": "chill"}],
 "zooms": [{"anchor": {"line": "L18", "say": "jabda gir jaega"}, "why": "the jaw-drop promise"}],
 "sfx": [{"id": "S01", "anchor": {"line": "L18", "say": "jabda"}, "mood": "shock", "why": "jaw drop"}],
 "text": [{"id": "T01", "anchor": {"line": "L2", "say": "marriage story"}, "text": "Marriage Story (2019)",
           "kind": "film_title", "why": "first mention"}],
 "pip": [],
 "transitions": [{"at": {"line": "L64", "edge": "start"}, "kind": "dip_to_black", "why": "a new part begins"}],
 "brand": {"logo": true, "outro": true},
 "notes": ""}
```
- **Anchors** are `{line, say}`: the exact words as written in that line (code finds them; never seconds).
- **zooms** (punch-ins): the words that land hardest: the thesis, a turn ("lekin", "but"), a punchline, a bold take,
  a reveal. About the card's rate (e.g. 1.1 a minute; never more than its upper range). Code cuts in on the first
  word and holds to the end of the sentence (1-5 s), at the card's zoom, centred on the face. The rest of the video is
  centred too, by `--build` itself (settings `"center_face"`, EK-019): never a zoom to move him to the middle, and
  never a question about it; its line says how many stretches it moved.
- **text**: a film's **title and year** on its first mention (spelled as officially written; the year from
  `plan.json`'s subject, else your knowledge, else leave it out); a person's name and what they are ("Aarti Bajaj,
  film editor") on first mention; numbers (box office, a rating) and very short quotes. About the card's rate; at
  most 48 letters each. 2.0.0: every pop-up and graphic's words in the language of the input's **ON-SCREEN TEXT**
  line (his choice, asked once: English, Hinglish in Roman letters, or Hindi in Devanagari; a film's title as
  officially written); `--check` stops Devanagari letters when he chose Roman letters.
  A `film_title` shows only while that film's B-roll is on screen (1.1.0): write it with the same title as the
  B-roll item's subject, and the build leaves out (and reports) a title whose film never shows near its words.
- **sfx**: only clear jokes, shocks, reveals, fails, hype or money talk, and only moods the MOODS line lists. Fewer is
  better: sounds feel cheap when overused. The sound starts on the anchored word (1.3.0, ClipKaro's timing): for a
  joke anchor the word after the punchline, for a shock the shocking word. Code adds the routine whooshes on B-roll entries itself (as often as the
  card shows).
  2.0.0, the input's **SOUNDS** line: about 3 a minute at most across the video (it says how many of yours fit;
  `--check` stops more), each tied to a joke landing or something seen; never more than 5 in one minute (a NOTE).
  The build leaves routine whooshes out first. A sound the owner asked for (INSTRUCTIONS, his message):
  `"asked": true` (never counted). **Drop then hit:** `"drop": true` on the sound of the video's biggest reveal (once,
  at most twice): the music stops 0.3 s before the hit (`"drop": 0.15-0.5` for another length) and no routine sound
  plays in the gap; with no music there, only the hit. A sound heard again is varied by code: just choose the mood.
- **sections**: the big parts of the video, each with a music mood or `null`. Follow the card: if its channels have
  music under less than 10 % of the speech, use `null` almost everywhere (perhaps the intro or the outro only). A mood
  with no tracks simply plays nothing.
- **pip**: a B-roll picture in a box beside the face, only where he asked for one: `{"plan": "P19", "layout": "side",
  "asked": true}`. Without `"asked"` it stays full screen (EK-019).
- **transitions**: rare: a `dip_to_black` only where a big new part begins.
- **brand**: `false` switches the logo or outro off for this video.
- **effects** (1.1.3, only when the owner asks for one, or a clear love/simp moment he leaves to you): an animation
  over the picture on V5: `{"id": "E01", "kind": "hearts" | "love" | "heartbeat", "anchor": {"line", "say"},
  "where": [x, y] (the spot in the recording's own picture, shares of the width and height), "dur": 1.8}` (hearts:
  out of a heart made with his hands; love: pink edges and hearts bursting out to the sides; heartbeat: a heart
  beating under his hand on his heart). 1.6.0: the input's **YOUR HANDS** line lists where code saw his hands (a
  heart, a hand on his chest, fists at his chest, with their spot): anchor the effect on that line and leave "where"
  out, `--check` takes it from his hands; elsewhere, look at a frame. No B-roll over it. A sound can start with it: an `sfx` item with
  `"start": "E01"`. Vary the kind and the sound when there are several.
- **A song at the end** (1.1.4): an `sfx` with `"align": "start"` (starts on its word) and `"whole": true` (plays
  whole, at most 20 s), and `"hold_end": {"until": "<its id>"}` holds the last frame until it ends.
- **voice** (1.1.3, only when asked): his voice turned down from a word to the end (or to `"until"`), e.g. under a
  closing meme sound: `{"id": "V01", "anchor": {"line", "say"}, "db": -12}`.
- The full format of both: `docs/phase-4-polish.md`, sections 3.15 and 3.16.
- **graphics** (2.0.0: moving graphics on V6, drawn in his colours and font, placed away from his face by code; the
  input's GRAPHICS line lists the kinds and says when this computer can't draw them, or that they are OFF: then
  none): `{"id": "G01", "kind":
  "rank", "anchor": {"line", "say"}, "words": {"number": "#1", "name": "Bajrang Bali"}, "why"}`.
  Where each fits: `subscribe` / `like` (`"mode": "comment"` for a comment ask) on his ask (a `{cta}`; anchor on
  "subscribe": the click lands just after the word; at most twice a video); `rank` on a `{list_item}` ("number":
  "#3", "name"); `stat` for a number he stresses ("value": "650",
  "suffix": " CR", "label", `"bar"`: 0-1 for a share; EK-020: `"size": 1.5` when the plan says big, his rating); `quote` for a line someone said (at most 90 letters);
  `topic` for a long part ("kicker": "PART 2", "text"; `"until": {"line", "say"}` its last words: it stays in a top
  corner); `divider` where a big new part begins; `title` for the video's own title or a chapter's; `mark` to point at
  something on screen (`"where": [x, y]`, `"shape"`: circle / arrow / underline); `emoji` beside his face on a laugh or
  shock (`"words": {"emoji": "😂"}`), rarely; `behind` (1-3 big words, at most 16 letters, `"words": {"text":
  "RAVAN"}`) behind his head on the video's biggest moment, about once a video, only where his face is on screen
  (`--check` stops it under B-roll; it takes 1.5-2 minutes to draw at 4K). A film's title stays a `text` pop-up (it shows with its footage only),
  and so does a person's name (the owner, 13 Dec 2026: "keep the plain box"): `nametag` only when he asks for one.
  `"dur"` within the kind's range, `"side": "left" | "right"` only to override. 2.1.0: `"colour": "#RRGGBB"` only
  when he asks for a colour ("in the costume's green"): words behind his head drawn in it, any other kind's accent. The click sounds and entry whooshes
  come with them (don't add an sfx for them). Fewer is better: about 1-3 a minute at most, never two at the bottom at
  once (`--check` says so); none over a moment where only his face should speak (a sincere line).
  2.1.0 defaults: a rank, divider, topic, like or subscribe graphic stays out of the hook (the cold open) unless it says
  `"hook": true` (settings `"graphics_in_hook": true` for all); words behind his head of 2+ words are stacked one word a
  line unless `"stack": false` (settings `"stack_words": false`). EK-020: 3 words can't be read with his head in front
  of the middle one (`--check` prints a NOTE): `"split": true` puts them left and right of his head, or use 1-2 words.
- **A vertical video** (the KIND line says VERTICAL): the playbook's "Vertical videos" rules; code places the pop-ups
  in the apps' clear area and turns landscape B-roll into bands away from the face; keep pop-ups short (a few words).
- **THE PICTURE line** (vlog, tutorial, game, documentary): look at the `look/` sheets first; zoom and title what is
  on screen.
- **THE PLAN and the marks** (1.3.0: the plan he approved before the edit, at the top of the input; a `{mark}` at
  the end of a line): the plan comes before the card's amounts. A `{punchline}` gets the punch-in (it snaps in on the
  word) and, when a sound fits, a sound anchored on the **first word after** the punchline (a sound starts on its
  word, at most 0.1 s early: ClipKaro's timing; `"align": "peak"` only for a whoosh or a riser that builds into its
  word); a `{list_item}` its number as text; the plan's `effects` where it says. The playbook's rules 29-35.
- **REFERENCE lines** (2.0.0, when he pointed at a moment of another video to copy: `refclip`): his pick for this
  video, after THE PLAN and before the style card's amounts. Copy what its `copy` points say, in EditKaro's own
  means: its graphics as the nearest kind (each `graphic ... (kind)`), its sounds where they fall against the words or
  the graphic ("a whoosh as each title enters"), its pace (cuts, zooms) as far as his recording allows, the look of its
  words in the pop-ups' text. Its colours only when he said "use its colours" (`colours --pick reference`); what it
  says EditKaro can't make is left out, never faked. "Only measured": look at its sheet (`refclip/R1/sheet-1.jpg`).
- **INSTRUCTIONS** (a block in the input, when the owner told the editor something while recording: "yahan zoom
  karo", "screen pe likh dena 50 crore", "add a sound here"): do each one at that place (anchor on the line after it,
  or before it when it points back), even beyond the card's rate; the text exactly as asked. Skip one only when it is
  impossible or against the RULES, and say so in `notes`.

## 2b. A gaming video (EK-028)
The input has a `GAMING VIDEO` line. The game with his small webcam is the normal picture, and calm moments get **nothing**. Read the
playbook's gaming section, then answer these in polish.json (nothing else is needed). "This video is made with his gaming card" (EK-037): he said yes to
these numbers, code keeps them; "without the card in this video" = project.json `"style_by_kind": false`, then `polish --build` again.
```json
{"version": 1, "sections": [], "text": [], "sfx": [], "transitions": [],
 "faces": {"F01": "glide", "F02": "no", "F03": "jump", "H1": {"anchor": {"line": "L33", "say": "maza aa gaya"}, "move": "glide", "s": 2}},
 "zooms": [{"anchor": {"line": "L13", "say": "pehle isko"}, "where": [0.22, 0.45], "scale": 1.35, "why": "the cart he points at"}],
 "attempts": {"X1": true}}
```
- **faces: his face large, 1 to 3 seconds.** Look at `game/faces.jpg` first: a row per reaction (the game there, then his webcam from just
  before it to just after). Answer **every** one marked `?` with a movement (below) only when you see a real laugh, a shock or a cheer about what just
  happened in the game. Teeth while he talks, a cough, wiping his nose, looking at the chat: `"no"`. **A made-up reaction is worse than a
  missed one**: unsure is no. Look where the thing itself happens, too: a move that pushes the shot, the fall or the hit out of the picture is no. The ones marked `no:` say why (another one is too close, his face would cover a line of the game's characters);
  leave them. `the game says meanwhile ...`: that line stays sharp in its place, so it is no reason for "no". Code keeps them to three a minute, 6 seconds apart, and off the fail's title for its first second.
- **How it gets large (EK-030):** `"glide"`: the whole picture moves to his webcam in a third of a second and back (a laugh, a joke, a word to
  the viewers); `"jump"`: there in one picture and gone in one (a scream, a crash, rage); `"creep"`: slowly over 2 to 3 s, there when it happens
  (dread, a stare before it goes wrong); `"large"`: big in the middle over the blurred game, for the one or two strongest moments of the
  video. The input says what code would do (`[code would: glide]`): look, then decide. Not the same one every time.
- **A `maybe` (M01 ...)** is a clear smile, no reaction yet. Leave it out: the storyboard offers it to him with a button ("Make it large" → `"M01":
  "asked"`). Answer it yourself only when the pictures show a real laugh.
- **A dry line** the reader marked `sarcasm`, said with a straight face: `"D1": {"anchor": {...}, "move": "jump", "grey": true, "s": 2}` = his face large
  in black and white. At most once in 3 minutes, and only where it is really funny. None is fine.
- **His own rules (EK-035)** stand in the input: `no: ... (you want it so (your rule R12))` = leave it out, `--check` refuses it; `[he wants his face
  large for a laugh ...]` = `"no"` only when it is no laugh at all; `[always "jump" for this ...]` = code takes that movement whatever you answer
  (`"large"` stays). How long it stays can be his too. `"asked"` goes over all of them.
- **He asks for one himself** ("my face large at 3:24"): `"F02": "asked"` when a reaction is there (it goes over the reasons), else an entry
  of your own (`"H1"`: its words, `"move"`, `"s"` 1 to 6 seconds, `"asked": true`; without that the storyboard says "a strong moment": your choice). "My face too often": more `"no"`. The size: settings `"gaming_face_size"`.
- **zooms: the game closer**, only where his words point at something you can see ("pehle isko", "that car"). Look at the frame
  (`python run.py look <project>`, or the reader's pictures), then give `"where"`: [x, y] of that thing as shares of the picture, and
  `"scale"` 1.2 to 1.5. It lasts as long as the words (1.5 to 4 s; `"s": 1.2` for fewer); his webcam stays as it is. `--check` draws
  `game/closer.jpg` (start, middle, end, a box around what will be seen): the game's camera turns, so look at it, and shorten, move or drop
  a closer picture that loses its thing. Never while the game's characters speak
  (`--check` says so: their words would be cut off). No line like that: no zoom.
- **attempts:** "Attempt 2" shows by itself when the same task comes back after a fail. The input says what was seen; `false`: he does
  something else, `"new"`: the count starts again, `"attempts": false`: none at all.
- **THE STORY JUMPS** (EK-030, a video made from a stream): scenes that lay minutes apart now follow each other. Where a viewer would ask "where
  are we now?", one place card on the first words there: a `topic` graphic, `"words": {"kicker": "Thodi der baad", "text": "Hospital"}`, 3 s.
- **Few, quiet sounds:** at most one a minute, only on something seen, 5 dB quieter than usual. None is fine: the game has its own.
- **What the input leaves out is not part of this video (EK-048: its mode, or his wish):** no block with three ideas = one idea, no judge; "written jokes are plain letters" = no drawn `design`; "NO MUSIC AND NO EFFECTS" = none, whatever
  is said below. `--check` refuses them. One he asks for himself: `"asked": true` on that entry.
- **A video made to entertain (EK-041): every video from a stream, unless he said "walkthrough".** The input's `THE FUN` part then says "There is NO number", and
  has the table "what kind of moment -> three choices" and the best of the shelf. Read `docs/knowledge/gaming.md`, "Entertainment videos". How to work:
  0. **First of all the tone (EK-053).** Read the whole transcript, ask "what does this video live from?", and write it down before you think of one joke:
     `python run.py fun <project> --tone adult roast --why "<one sentence, from what happens in it>" --lines L12 L40` (one to three words; the input lists them), then `python run.py polish <project>` again: the input now begins with it and
     offers first what fits. The jokes are made of THAT: of three ideas for a written joke at least one, and it says `"tone": "adult"` (the strongest word); the strongest moments of the theme get the best clip there is.
     **Cheeky, double-meaning and controversial jokes, clips, songs and sounds are jokes like any other** (his words, 1 January 2027: "don't treat them different like they are some taboo thing to add"): look for them, `fun --find cheeky`. The
     whole rule and how such a joke is made: `docs/knowledge/gaming.md`, "Cheeky, double meanings, controversial". Three limits, always: nobody fully naked, nothing pornographic, nobody under 18 in such a way. "No adult jokes in this one":
     `"adult_humour": false` in its project.json.
  1. Go through the whole transcript once and name the moments: fail, shock, fake sad, chase, waiting, roast, plan, a viewer answered, politics ... Write them down
     with their line before you choose anything.
  1b. **Then by the picture (EK-052; every video made to entertain, not only a thin one).** The best jokes often have nothing to do with what is said: somebody in the game who did nothing, a small message nobody reads, a row of bad luck.
     `python run.py fun <project> --look` makes pictures of the finished cut. Start **one fresh `editkaro-fun-finder`** with exactly the `Input:` line it prints and not one word more (type not available yet: a general helper with "You are the
     EditKaro fun finder: read .claude/agents/editkaro-fun-finder.md and do exactly that", then the same line); make your own list meanwhile. The same command again takes the answer and prints each find with a ready anchor.
     - Join the two lists. Look at the picture itself before you write a joke on a find. Only the picture has it: an entry of its own. Both have something for one place: **one** entry with ideas of both in its `"versions"`; never tell the judge
       which is which, and never prefer the creator's own line because it is his. The better one wins.
     - Every entry says `"from": "picture"` or `"words"` (with several ideas: each idea says it), one from the look also `"seen": "P34"`. He sees later which kind he likes.
     - `comes back`: a running joke (`"running": true`) when the thing is there three times or more and each time adds something: first a name, then a voice, last a place on the end card.
     - No line `JOKES FROM THE PICTURE` in the input: switched off (mode "basic", or his setting); go on without it.
  1c. **Then the film lines (EK-054; the input has the block `FILM LINES`; not there: switched off, go on).** At some moments a friend on the sofa would shout a line from a film. Which one is not chosen out of the long list: a moment is first a **kind** of moment
      (staring, can't wait, hopes crushed ...), every kind has a shelf of lines, and two fresh helpers who see the scene take the one that says what is there.
      - Write `polish/shelves/scenes.json` from your list and the finder's: **every** moment that is funny or could be, each with its anchor, one plain sentence of what is to be seen and who feels what (no joke, no wish), and one to three kinds. The input shows the format and all kinds.
        Name what happens, also the quiet side of it: who looks, who waits, who swallows.
      - `python run.py fun <project> --shelves` makes the pictures and prints two lines. Start **two fresh `editkaro-line-chooser` helpers, both at once,** each with its own `Input:` line and not one word more (type not available yet: a general helper with "You are the EditKaro line chooser: read
        .claude/agents/editkaro-line-chooser.md and do exactly that", then the same line; the rule about what they may not know, below at the strangers, holds here too).
      - The same command again takes both answers and prints each chosen line as an entry for `"fun"`, ready to copy (`"shelf": "S3"` stays on it: that is how he is asked later). Both took the same: it stands. Not the same: **open**, the better one stands there and he is asked on the watch page; nothing waits.
        `no line fits`: a written joke, his large face, or nothing.
      - **One scene can hold two lines** when they are about different people and stand on different seconds: one on who comes in, one on the faces of those who see it. Beside a line stands no written joke of yours about the same thing.
      - A line about his own face wants his face: a `faces` entry first, the line right after it. The strongest one or two of a video can have the faces **beside the clip**: `"with_faces": "right"` or `"left"`, the side the
        one in the clip looks or points to (`"faces_at": -2.0` = their faces from two seconds before the stop; left out: the seconds just before it). Look at the built picture: it works when the faces do what the line says.
      - Look at every chosen line once yourself when the video is built. One that only belongs to the mood, not to the scene, goes out with its reason: `"taken_out": {"S4": "why"}`.
      - Nothing is searched on the internet now. What the shelves miss is fetched once a week, while nobody edits (`fun --shelf --care`, by itself). Only a line **he** names is looked for at once: `python run.py fun <project> --pick S3 "<film>, <the line>"`.
        Is the line in the library already, it is taken from there at once; he wants another clip of it ("not this one, the film's own scene"): the same command with `--again`.
      - A clip whose picture shows only an ear, a back or a wall, and the words are right: `python run.py fun --fill --weak <its id>`. It is offered last, and the care looks for a better copy.
  2. For each: funny by itself? His large face, at most one short sound. Needs help? **One** of the three choices. Look for the clip whose words answer **his** words:
     `python run.py fun --find "<two or three of his words, a feeling, or a kind of moment>"`; the lists in the input are only the first of each feeling.
  3. Then the music: every chase, wait, sneaking part, sad fail and win gets its piece (`"kind": "music", "mood": "chase", "until": ...`), stopped with the moment, dead
     right before a joke (`"until": "U7"`). None under the whole video. He misses it when it isn't there: "lack of soundtrack when the moment come".
  4. The labels: who does the meme speak for? `"label": "Chat"`, `"Me"`, the friend, the character.
  5. Looks: `sad` for a loss played large (with sad music), `tint` red for rage, pink for pride, `bend` or `shake` for shock; a look and a "faces" entry on
     the same reaction work together (the look is drawn over his large face).
  6. Then watch it as a stranger: 20 seconds in which nothing happens get something or go (`cut.json`). Six memes in a minute that are right: fine. A minute without: fine.
  6b. **The second look (EK-052), after the first pass:** `python run.py fun <project> --quiet` lists every stretch without anything that is longer than usual in his earlier videos, with what was seen and measured in it. Go through **each** once
     more: a moment you missed (a new entry), or one line why nothing belongs there: polish.json `"quiet": [{"line": "L45", "why": "Bharat's goodbye: honest, nothing belongs there"}]`. Never a weak thing only to fill it.
     `python run.py fun <project> --count` puts this video's jokes, memes and music beside his earlier ones: no number to reach, but when it has half of theirs, ask yourself what you walked past.
  6c. **Can the line be heard (EK-053)?** `HARD TO HEAR` in `--check`: the game's line just before the joke lies far under their talk, or they talk over it. A joke that needs the line: take over the entry the note offers (the line as words on the
     picture: `{"kind": "words", "who": "game", "text": "<the line, as the game writes it>", "anchor": ..., "after": ..., "s": ...}`), or move the joke behind a line that is heard. A joke that doesn't need it: leave it. All lines:
     `python run.py fun <project> --heard`.
  7. **`WHAT PEOPLE LAUGH ABOUT NOW` (EK-045):** the jokes, phrases and sounds of these weeks, each with how people use it. Read it once before step 2 and keep it in mind; never go looking for a place for one. When a moment is
     already exactly its set-up, use it as people do ("how"), in his voice, unexplained: in a joke, a label, a title, or as its clip from the shelf. Then that entry gets `"now": "N3"` and a `"why"` that says why it fits **this**
     moment (`--check` asks for it, the storyboard shows it). None in the whole video is fine. `OLD BY NOW`: leave them, or use one knowingly as an old one. No block there: the list is switched off or not looked up; go on without.
     `viewers go back to this` beside a kind of moment (or the line `WHAT VIEWERS OF OTHER GAMING VIDEOS WATCH AGAIN`; mostly not there yet) is measured: when two things fit equally well, that one first. A moment without it is not worse; never add
     something because of it.
  8. **Three ideas for every written joke, then a judge (EK-045):** the input has the block `THREE IDEAS FOR A WRITTEN JOKE` (not there: switched off, one idea as before). A `joke`, `freeze`, `black`, `endcard` or a funny `title` gets
     `"happens"` (what a viewer sees there, one plain sentence, without a joke; for you and for later, the judge never reads it) and `"versions"`: three different **ideas**, not three wordings: somebody else in the picture, the thing the words talk about, the best picture with a dry line, what it
     cost, his words from before against now, a line of these weeks where it really fits. Write each one as if it were the only one; a weak third one to fill the list is no idea (two good ones are allowed). What he said about earlier written
     jokes stands in the same block, in his words: learn how they were found, don't write them again. One idea is enough for a running joke, a plain title ("Attempt 2") and what he asked for himself.
     **A joke is for the viewer (EK-052):** the judge has what a viewer has, two pictures and the last words heard, and may answer "I don't get it". So ask it of every idea first: does somebody who came a minute ago understand
     it in two seconds? Never a joke on something only the creator himself would notice (his own name, a word on the screen nobody reads, something from an hour ago), and never one that has to be explained.
     Before anything is drawn, once for the whole video:
     - `python run.py polish <project> --check` until only "nobody chose among the ideas yet" is left (every idea must be one that can be built);
     - `python run.py fun <project> --judge` writes the input and prints a line. Start **one fresh `editkaro-joke-judge`** with exactly that `Input:` line and not one word more: not who wrote them, not which one you like, not how many
       should stay (type not available yet: a general helper with "You are the EditKaro joke judge: read .claude/agents/editkaro-joke-judge.md and do exactly that", then the same line);
     - the same command again takes the answer: what is wrong in it goes back to the same helper, else every moment has its joke or none.
     - **"None"** means the moment stays without one: that is an answer, not a mistake. One more try only where the moment is worth it, with new ideas; a second "none" is the end of it.
     - **"I don't get it"** counts the same. Don't add words that explain the joke: another idea, one the picture and the last words carry, or none.
     - **"the best idea left the judge cold"** (EK-053) is also "none": it took the best of yours and didn't even smile. Same rule: one more try with other ideas where the moment is worth it, never the same one in other words.
     - `--judge --again` (all) or `--judge --again U7 U12`: judged once more by a fresh judge, for a video whose jokes were judged before EK-052 or where he says "I didn't get that one".
     - Then `--check`, `--build`. What was chosen is kept: a rebuild, another order, a corrected letter asks nobody again, and neither does a joke that moved by less than five seconds on the same picture (EK-055). A joke you change after the viewer, or that he asks for, needs no judge: one idea, no `"versions"`.
     A model's taste in jokes is only fairly good: the judge throws out weak ones, it is no proof that the rest is funny. The strangers, and he, still are.
  - Rough words, gaali and politics stay as he said them (his own choice: "I just want to be real"), and may be the best moments of the video. Title and thumbnail text stay clean.
  - A `comment` shows what a viewer really wrote (the stream's chat) or what he read out, in those words; `--check` refuses any other. Never a name.
  - **A written joke is drawn as the thing it talks about (EK-043, his review of 27 Dec 2026: plain words with a border "look very low level of editing"):** `"design": "report"` and `"data": {...}` on a `joke`, `freeze`,
    `black` or `endcard`; the input lists all designs with their data. Ask first: what is this joke about? A bill, a rating, a news line, a missed call? Then the text gets shorter. Somebody's picture from the game goes into
    `tribute`, `wanted` and `award` (`"picture": {"box": [x, y, w, h], "at": -0.4}`: look at the frame first, take the figure close). Not the same design twice in a row; a running joke keeps its own. Nothing fits: leave
    `design` out (a small line and a big one; on a frozen picture quiet wide letters, his favourite). `tribute` only for somebody in the game, never a real person.
  - **Look at what happens to others** (the biker who did nothing, a guard, an animal) and for every best picture worth freezing with a dry line. No rule about how close memes may come: the moment decides, the story stays clear.
  - **Texts that move (EK-043; for a text with `"design": "plain"`, for `words`, and on a computer without the browser):** give a written joke, `words`, a freeze, a black card, a `title` or the `endcard` a `"motion"` and a `"style"`; the input lists all of them with their feeling, and the table of
    moments names one for each kind (`text: swing poster`). The movement says the feeling, so choose it last, when the words stand. Calm ones (`open`, `slide`, `letters`, `float`, `spring`) are the normal case, a big one
    (`swing`, `sides`, `cross`, `corners`, `wave`) is one text in three at most; never the same twice in a row; one style for the jokes of a video and one for its titles, not six.
    `title` = big in the middle (the name after the beep, a place, a jump in time; `"kicker"`, `"bars": true`); `"look": "bars"` = film bars for a hero moment.
    A chapter card (`"design": "title"`) is anchored on the first word of the NEW scene: code lays it over the jump itself (1 Jan 2027; `--check` says so).
    "Calmer texts": `open` and `slide` only. "Only plain text": no `"motion"` and no `"style"`; always so: settings `"text_animations": "simple"`.
  - **A picture that stands is heard as long as it stands (31 Dec 2026).** `--check` names every freeze, black card and written joke that is silent for 1.2 s or more, each on a line of its own with up to three sounds
    of the same feeling that last: take one, or a shorter `"s"` (a clip whose END is the joke: `"begin": 3.5` = it starts at that second of itself; somebody cut out at the waist: `"where": "edge-left"` or `"edge-right"` = he stands on the lower edge). Meant so (the silence is the joke): `"silence": true`, or `"sound": false` for no sound at all. `autopilot --check` says how many are left in
    the edit as it is built, and `render` listens to the saved file once.
  - **A joke never covers what it talks about (1 Jan 2027).** Code keeps his webcam and the game's writing free, and takes the calmer one of a design's usual places (settings `"joke_calm_place"`), and one that doesn't lie on his large face (EK-055; `--build` names the line it moved), but it doesn't know what the joke is about:
    a list on a phone, the feet of a man who hangs upside down. After `--build`, look at each one on `sheet.jpg` with that question; when it lies there, `"where": [x, y]` (shares; the middle of the joke) puts it beside the thing.
  - **A stop waits for the game's line, too (EK-055),** when that is over within 1.6 seconds; `--check` says so. A picture that has to stand still exactly there (the crash itself): `"at_once": true` on that entry.
  - An `endcard`: the last picture, words and a sound. The opening: the funniest exchange whole, with its meme, inside the first 10 seconds.
  - "3 clips of the same person" from `--check` (1 Jan 2027, by the name in the clip's description or by his face): fine as a running joke, else another clip for one of them. It is only a hint: look at them, never swap a clip that says exactly
    what he said.
  - "was in <video> too" from `--check`: take one of those it names, unless this one says exactly what he said.
  - **A joke that goes out leaves a hole (EK-053).** "U2 ... went out and nothing came instead" from `--check`, mostly after a critic or a viewer found it weak: another thing for that moment (a better clip, another idea), or why it is
    funnier alone: polish.json `"taken_out": {"U2": "his own face is the joke"}`. Three clips once went out like that one after the other, and he missed them.
  - "the design "phone" is used 7 times": a drawing that comes too often is seen instead of the joke. A clip everybody knows, or another thing of the scene.
  - `--build`, then look at `polish/fun/sheet.jpg`, then the viewer, as below. `polish/fun-credits.md` also has the credit lines of the music: they go into the description (`post` does it).
- **`(THE SHELF is being filled right now ...)` in the input (EK-049, the first gaming video on a computer):** use what is there, never wait. `(... wait for one look)`: `fun --fill --status`, look at the sheet once,
  answer, then plan.
  "That meme is wrong" (its picture is something else): `fun --fill --wrong <its id>`: never offered again, another one is looked for.
- **fun: memes, jokes, freezes, black cuts (EK-040; the numbers count for a walkthrough and other gaming videos).** The input's `THE FUN` part says how, how many at most, and lists the shelf. Read
  `docs/knowledge/gaming.md`, "The fun", then go through the video scene by scene and ask three questions: What happened? What did he say about
  it? Is it funny already? Then choose where one thing makes it funnier:
  ```json
  "fun": [
   {"id": "U1", "kind": "meme", "item": "<shelf id>", "anchor": {"line": "L48", "say": "nainsaafi"}, "after": 0.3, "why": "the clip says the same"},
   {"id": "U2", "kind": "freeze", "item": "snd-short-bass-hit", "text": "bas ek bag lena tha", "anchor": {"event": "X1"}, "after": 1.2, "why": "..."},
   {"id": "U3", "kind": "words", "anchor": {"line": "L52", "say": "main nahi darta"}, "who": "you"},
   {"id": "U4", "kind": "black", "anchor": {"line": "L60", "say": "lag gayi"}, "s": 1.0}]
  ```
  - A **meme** is there because it says what he just said. Match the shelf's words to his words; nothing fits: no meme. One that fills the
    picture, or in which somebody talks, stops the video while it plays (`"stop": true` does that with any: behind a sticker the game stands still).
    A clip without a sound of its own that stops the video needs `"with": "<a sound's id>"`.
  - **freeze**: the picture stops in black and white and creeps to his face (with `"to": [x, y]` to that point of the game: his webcam stays whole in its place, so a strong `"push"` up to 0.6 is fine), `"text"`: what he thinks. Without an `"item"` it is silent, and that is often
    the funnier one. **black**: the scene ends on its best second. **joke**: a caption of a thought, Hinglish, at most 6 words. **words**: one exchange word by word.
  - The order: it happens, his face large (`faces`), then the one thing. `"after"` counts from the end of the word (or from the event). Two things for one moment is one too many.
  - One running joke for the video (the same freeze or sound at the same kind of fail, `"running": true`, 3 or 4 times) beats ten different ones.
  - Never in a scene where somebody is really sad, never on a line the story needs.
  - After `--build` look at `polish/fun/sheet.jpg` yourself (more than six things: `sheet-01.jpg`, `sheet-02.jpg` ...; a row each: start, middle, end, his words before). Then the **strangers**, together with the critic (EK-053, a
    video made to entertain): `python run.py critic <project>` writes the critic's input and an input for each stranger, and prints an `Input:` line for each.
    - Start **one fresh `editkaro-viewer` helper per printed line, all at once, beside the critic's helper,** with exactly that line and not one word more: not what the video is about, not who wrote the jokes, not which one you like, not what came out last time (a line may name a
      model: start that one on it; type not available yet: a general helper with "You are the EditKaro viewer: read .claude/agents/editkaro-viewer.md and do exactly that", then the same line).
    - **They may not know what anybody thought of this video.** A helper reads the project's CLAUDE.md and your own notes about the creator at its start. When those notes say anything about this video or its jokes, start it as an `Explore` helper on your own model instead (that kind reads neither, and it
      can't write files: ask for the JSON as its last message, and save it yourself where the WRITE line says). The joke judge and the critic the same way.
    - `critic <project> --check` takes all answers. What is wrong in one goes back to the same helper. It prints **both marks** first, "clean edit 9.8, fun 7.1", then what has to go and where the video loses most.
    - **Both marks must reach 9.5.** `OUT, OR SOMETHING BETTER IN ITS PLACE`: most of them got nothing from it. Take it out, or put something else there; "wanted instead" is what they missed, a direction and no order. The same joke in other words is no repair, and a hole it leaves is
      filled only when something good is there. Where they waited: shorten it (`cut.json`) before you put a joke on it. What he asked for himself (`"asked": true`) stays.
    - Never repair for the mark: no joke goes in because it may count, and nothing goes out that he praised. Then `polish --build`, `critic <project> --again`: fresh strangers look once more, twice in the whole edit at most; the command says when nobody looks any more.
    - Under 9.5 at the end: tell him both marks and the three weakest places as they are (the storyboard, `autopilot --report` and the watch page do it too).
    - **He says what he thinks of a joke or a clip** ("the duck at 3:12 doesn't match what I say"): `python run.py fun <project> --said U4 refused --why "<his own words>"` (or `liked`), once for each. `fun <project> --agree` shows how often they met it as he did. What he writes on the watch page is kept by itself.
    - "Let strangers watch it again", a finished video: `python run.py fun <project> --watch`, the helpers, the same command again.
    - How many and how often is the mode's (EK-048): standard has one stranger, once; basic has no critic and no stranger: look at the sheet and the whole edit yourself, as one. Another gaming video, or `"fun_score": false`: `critic` prints `one editkaro-viewer helper (look 1 of
      at most 2 ...)`: it reads the critic's input ("Input: output/<project>/critic/r1/critic-input.txt") and writes `viewer.json`; repair what doesn't land and where it would leave.
  - **Tell him, don't leave it out** (his words, 27 Dec 2026: "I will myself review the video"). What he or a friend said stays, also when it is about a religion or a caste or has a double
    meaning. Name such a place in polish.json: `"look_first": [{"anchor": {"line": "L48", "say": "..."}, "why": "a joke about a religion"}]`. A clip with a child, blood, a religious person or
    another site's sign names itself. All of it stands on top of the storyboard ("Look at this before you upload") and is said again by `final`. What **you** add may be cheeky, have a double meaning or be
    controversial like any other joke (step 0; its three limits hold), and is no hate against people for their religion or caste, no real death, and laughs at no real child who is hurt (a child who acts or plays is fine). A call with a friend stays when it is funny or
    about the game; only private data goes out (a phone number, an address, a password, a bank or account page). Never judge a moment by a site's rules: he knows them. Politics only as a reaction
    to what he said himself.
    `polish/fun-credits.md` says where each clip is from: tell him it is there.
- No music, no words behind him, no hearts, no card for a subscribe button in the middle of a fight, unless he asked.

`--build` lays a moved picture as one clip on V2 ("F01 your face large (glide)"): deleting it in Resolve brings the normal picture back. A `"large"`
one is his face on V5 over a blurred, darker copy of the game on V2: two clips, delete both. Settings `"gaming_face_moves": "large"`: only the
big one, at most two a minute, as before EK-030.

## 2c. A documentary, or only his voice (EK-032)
- **`when`** (graphics): a card with the date and the place, when the story moves to another time or place ("Day 13" · "Kurukshetra"). Only what he
  says; not again for the same place.
- **`years`**: one line of the story's dates or days, made once and coming back further along (`"again": "G2"`, `"now": 13`). Two to four times in a
  video, at the turning points; never beside a `when` card that says the same.
- **Never over a map** (`MP1` ... on V2) or an old picture's own writing: the map has its title, its year and its source line.
- **Only his voice:** no zooms, no effects at his face or hands, no words behind his head (`--build` leaves them out and says so). Still pictures
  move by themselves. Sounds: few; where people die or pray none, and the music down.

## 3. Check, build, preview, export
```
python run.py polish <project> --check     # until it prints no PROBLEM (NOTEs: moods without files are skipped)
                                           # 2.0.0: a NOTE "45 s with nothing new on screen": a punch-in on its
                                           # strongest line, a pop-up or a topic tag there (not over a sincere stretch)
python run.py polish <project> --build     # zooms, V3 text, V4 logo, V6 graphics, A3 sounds, A2 music, style-check.txt
python run.py storyboard <project>         # the stills of every beat: the owner approves first (the storyboard skill)
python run.py export <project>             # Resolve files + resolve/edit.json + the one-click script + captions.srt
python run.py qa <project> --listen        # every join heard again (once, on the final version; GPU, alone)
python run.py resolve <project>            # opens Resolve; the EditKaro button builds it there (0.11.0)
```
A saved video (`render`: clean.mp4 with the zooms, preview.mp4 with everything; long: background) only when the owner
asks for one ("save the video", "render it": the edit-video skill, step 4).
After a change to the cut or the B-roll: `broll --place` (if B-roll), then `polish --build` again (no new plan).

## 4. Report (short, plain words)
What was added (punch-ins, pop-ups, sounds, music or none and why), the style check's `check` lines with their
suggestion, the captions (`resolve/captions.srt` to upload with the video; burned in only for vertical videos when a
video is saved: `render --captions`), and Resolve: **Workspace > Scripts > EditKaro** (its own project, "v1 my edit" to
work on, zooms and side pictures set in the Inspector, the Deliver page set), or File > Import > Timeline
(`timeline.xml`, with "Use Sizing Information" ticked, for the zooms). Say plainly what travels only by hand (dips to
black: green markers) and list what `resolve` printed as left for him.

## Never
- Put anything over a page that proves a fact (EK-025: `PR1` ... on V2): no pop-up, no graphic, no name tag while it is on; the page's own
  line, its source and its date must be read (`polish --check` names what lies over it). No sound on the marker either.
- Put music under the whole video when the card's channels don't; add sounds to every sentence; zoom on every line.
- Use music or sounds the owner hasn't put in their folders (no downloads in this phase).
- Read the whole transcript or watch video yourself: the input file is enough.
