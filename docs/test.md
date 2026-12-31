# What you test on your first videos

You decided on 24 November 2026: Claude builds every phase in turn and tests each one itself on public videos
it downloads; you test everything here once you have recorded a raw video. On 11 December 2026 you asked for the first
stable version (1.0.0) to go on GitHub, with Windows as your computer: the boxes still open below are what to check on
your first videos there. Your first full edit (doom-team, 1.1.0-1.2.0) added its own sections, newest first. Your notes under a failed box become the next fixes.

**The marks:**
- ✅ **Claude tested it**: the box is ticked, with how it was tested. Skip it, or glance at the result.
- 👀 **Quick look**: tested, but only on public videos or only by measurement: a short check from you.
- 🧪 **You must test it**: Claude couldn't (your footage, your eyes, DaVinci Resolve on your screen).

**Writing down a problem:** the video, the time (e.g. 3:12), what you saw, what you expected.

---

## Test right now, without your own video

A finished test project is ready: **anurag-films**, a public 5:37 Hinglish conversation with Anurag Kashyap about
break-up films (its video is in `~/Videos/EditKaro tests/`), taken through every phase. It can't test Phase 1's
retakes (a published video has none left), but it tests everything after:

1. **Watch the edit:** `output/anurag-films/preview.mp4`: B-roll (the 3-film montage at 0:06), punch-ins (1:01, 1:57),
   film titles, Manav Kaul's picture in a box (2:03), a dip to black (2:28), purple cards where B-roll is missing.
2. **Read** `todo.md` (what's still missing and why), `credits.md`, `style-check.txt`, and open
   `storyboard/storyboard.html` in your browser (0.7.0: every beat of the edit as a picture; `anurag-sb` is the same
   video with a cold open).
3. **Review it in the studio:** tell Claude "let me review anurag-films" (or `python3 run.py studio anurag-films`):
   play, approve, swap, remove a few things, Apply, Undo.
4. **Open it in Resolve:** Edit page, **Workspace → Scripts → EditKaro** (the edit copies are made). Check the
   punch-ins are centred on his face, the tracks, the markers.
5. Note what feels off under each phase below; those notes become the fixes before the release.

For Phase 1 itself, record 2-3 minutes on your phone: talk about a film, fluff a line, pause, say it again ("ek baar
phir se"). Then "edit this video: <path>".

## EK-035: EditKaro learns when you change who is on screen (your next two edits in Resolve)

How Claude tested it: 29 cases of made-up edits whose changes are known (a gaming video, a tutorial, a podcast), each told once and nothing
else; the whole way from three changes to the offer, the yes and the next video; and a made-up "edited in Resolve" version of your own 10-minute stream video: 4
changes, exactly those 4 told, at the right times. No timeline that you changed yourself exists yet, so that is what is left.
- [ ] 🧪 **A gaming video:** in Resolve change three or more large faces: click the clip and press D, delete it, or drag its end. Make one yourself
  (zoom to your webcam). Cut something out as well. Then **EditKaro save my edit** and "learn from my edit". Is every line true? Is one missing?
- [ ] 🧪 **A tutorial or a podcast:** put the other one on the screen somewhere (switch a clip off or on with D), move your small picture to
  another corner. The same two questions.
- [ ] 👀 **The offer** comes at the third place or in the second video, never from one change. After your yes, the next video's storyboard says "(your
  rule R..)" where it was followed.

## EK-017, phase 1: the search keeps going when YouTube refuses (your next video)

How Claude tested it: a search of 30 made-up places with a pretend YouTube that starts refusing (new tests), the time
estimate on the numbers of your last two searches, and a real search of 12 places on a copy of your last edit (24 Dec): 154
YouTube videos in 65 minutes, never two within 6 seconds, no refusal, no login used.
- [ ] 🧪 **A new login file, now:** YouTube ended the login in both of your files (EditKaro's and ClipKaro's). Make a new one
  in a private window ([user-guide.md](user-guide.md), "YouTube asks you to sign in"; 2 minutes) and paste its path.
- [ ] 👀 **The time it says at the start of the search:** Claude tells you, and at the end how far off it was. About 100 places
  should take under 2 hours; note it if not.
- [ ] 👀 **If YouTube refuses:** you hear it at once, one time, with the steps. The search goes on, and the refused videos are
  tried again by themselves.

## EK-017, phase 2: fewer downloads (your next video)

How Claude tested it: the new rules played over your last edit's search (131 places): about 283 videos instead of 413, and
9 of the 13 clips chosen from those videos still found, the others mostly as the same scene in another upload. A real
search of 20 places was started on 24 Dec and stopped: YouTube refused its first video (it wants a login now, and both
login files are empty). The warning and its steps came at once, and the search went on to another site.
- [ ] 👀 **The search's time:** about 100 places under 2 hours. Claude tells you the first number and how far off it was.
- [ ] 👀 **The clips are as good as before.** A place where a better video was there but not looked at: tell Claude "search
  Beat 7 again", it then looks at every video.
- [ ] 👀 **The final storyboard says nothing about small copies.** If its top line does, the sharp clips are still on their way.

## EK-020, phase 2: Resolve and the helpers (your next edit in Resolve)

How Claude tested it: the button run by Resolve's own script engine against a stand-in Resolve (your project's name in other
capitals, two clicks), and the names read from your real project list. The real Resolve was not opened for it.
- [ ] 🧪 **Click the button twice for one video:** one project, with "v1 my edit" and "v1 my edit (2)". The names are the ones
  `resolve` printed.
- [ ] 🧪 **The Deliver page:** is "Estimated File Size" near the size `resolve` said? If it is much bigger: Video > Rate Control: a
  bitrate one, then the Bitrate `resolve` printed. Tell Claude what the boxes are called in your version, and whether the size
  was right without touching them.
- [ ] 👀 **A long edit alone:** no permission question about a folder of EditKaro stops it.

## EK-020, phase 1: the fixes from your film review (your next video)

How Claude tested it: a test for each of the 13 fixes, the storyboard and the Resolve files built on a copy of your last
edit (the same length, only the mended clips changed), and the new graphics drawn and looked at.
- [ ] 👀 **The final storyboard:** the rating shows its real number, the part bands and names are complete, no clip has
  black bars, and no list badge shows in the teaser.
- [ ] 👀 **The clips' edges** in Resolve: no clip starts or ends on a blink of another shot. Claude tells you when the same
  shot was chosen for two places.
- [ ] 🧪 **A change after the first build:** ask for another word on a text or a graphic, then build again in Resolve: the
  new one shows, and the older timeline still plays its own.
- [ ] 👀 **"My rating, big":** the number is clearly bigger and stops before your face. Three words behind your head stand
  left and right of it.
- [ ] 🧪 **A post on X with only pictures** can't be fetched: X keeps them closed. Right-click the picture, "Copy image
  address", and give Claude that link, or save the picture into `mine/`.

## EK-019, phase 1: your review as defaults, the picture (your next video)

How Claude tested it: 25 new tests on made-up Ramayan plans, the full test run, and the look finder read over your two real
transcripts (nothing changed in them). No real edit was made with these rules yet. Edits you have seen already keep
their look.
- [ ] 👀 **Before B-roll, the first storyboard:** every picture is full screen, and the last part of the video has pictures
  too. The top line says how much of the video shows your face: a number for you, not a rule.
- [ ] 👀 **The hook of a video over 10 minutes** is black and white with "COMING UP" until the TV beep, without asking. A
  shorter video's hook stays in colour. "No black and white in the hook" turns it off for one video.
- [ ] 🧪 **Say a look** ("clean shaven look mein", "uska sadhu vaala look") in your next video: the picture there shows that
  look, or a purple card waits.
- [ ] 👀 **No blocky GIF fills the screen.** When a small GIF was the judge's choice though a video was there, `--place` says so.
- [ ] 🧪 **Ask for a small picture** once ("Beat 7: small, in the corner"): only that one is small.

## EK-019, phase 2: your review as defaults, the words (your next video)

How Claude tested it: 25 new tests on made-up Ramayan lines, the full test run, and the search for repeated thoughts on a copy
of your last edit's recording (24 minutes; the edit itself was not touched): it offers 12 of the 15 repeats that were found
by hand in that edit, and misses 3. No real edit was made with these rules yet.
- [ ] 👀 **A thought you said twice in other words** is there once, the last one. `review.md` lists what went under "the same
  thought said again in other words", with the reason.
- [ ] 👀 **Nothing you meant is gone:** the same words about two different things are both still there. "Keep #12" brings a
  line back; tell Claude which cut was too harsh.
- [ ] 👀 **The plan's times** are the ones in the recording you gave: open it and play that second.
- [ ] 👀 **No question comes twice,** also one you did not answer. `python run.py questions <project>` lists them all.
- [ ] 👂 **"aa raha hai"** keeps its "aa".

## EK-018: the library gives its best (your next video)

How Claude tested it: 40 new tests with made-up clips, and the dry run on copies of your library and your last plan: the old
rules covered 10 of 142 places, 8 of them with the wrong clip; the new ones cover 2, both right. 19 clips of that edit came
from videos the library already had; their titles now bring 16 of them to the judge. No real search was run yet.
- [ ] 👀 **Your next video with B-roll:** no clip shows the wrong person or film, and no cinema-hall clip shows where a better
  copy exists. `--place` says "a better copy, ..., instead of ..." when it found one.
- [ ] 🧪 **Mark a clip yourself:** `python run.py library --low <link or title> --why "filmed in a cinema"`, then
  `python run.py library --low`: it is in the list.

## EK-023: the library as a tree (a minute, and your next video)

How Claude tested it: 40 new tests with made-up clips (two Ramayan series, an anime, a game, a crossover), and on copies of your
library: 1,117 of 2,208 sources sorted, nothing lost, about 130 labels looked at by eye. No real search was run with it yet.
- [ ] 👀 **Look at the tree:** `python run.py library --tree`. A clip in the wrong branch? `python run.py library --put <source>
  "<title (year)>"`.
- [ ] 👀 **Your next video with B-roll:** no clip of a game under a film, and none of the other actor's version.

## EK-024: newer and clearer footage (two minutes, and your next video)

How Claude tested it: 42 new tests with made-up clips, and on copies of your library and your last plan (the numbers are in
`docs/research.md`).
- [ ] 👀 **Look at the pairs:** the pictures in `D:/EditKaro/review-25-dec/3-newer-footage/`: left the clip you had, right the very same
  shot in an official video.
- [ ] 👀 **Your next video with B-roll:** the search says which titles were checked and what is new. A clip marked NEW is really from that
  film, and it is not just an advert with writing.
- [ ] 🧪 **Say "fresh footage"** in a video about a film that just came out.
- [ ] 👀 **How far each character got:** `python run.py library --low`, after two or three videos.

## 2.0.0: equipped before the big test (the big test, then your next video)

How Claude tested it: tests for every part (over 100 new; `python run.py test --full` draws real graphics), your look
at the graphics engine in Resolve (13 Dec: "The movement is good ... no black boxes and it all plays smoothly"), words
behind your head tried on 4 s of your own recording, the score worked out on an earlier critic's review, `learn` checked
on a Resolve edit with known changes (found exactly, no false ones), and a reference clip tried on a public tutorial
(Gemini's seconds matched the pictures within a second). Most of it you see for the first time in the big test.
- [ ] 🧪 **The big test:** in a fresh Claude Code window, "edit the whole video: (the doom-team recording)" as a new
  project. Every part below should show up by itself. What you change in Resolve afterwards becomes the next rules
  (small changes are left alone).
- [ ] 🧪 **Your colours:** the plan asks once per brand (from your logo, from your room, EditKaro's yellow). Do the
  pop-ups look like your channel? (Your logos gave: allthings blue and orange, animethings orange-red and cyan,
  gamingthings purple and cyan.)
- [ ] 🧪 **Moving graphics** in Resolve (V6 "Graphics"): the subscribe button where you ask for it (the click heard), a
  rank badge on a list's number, a topic tag on a long part. Off your face? In your colours? "no motion graphics"
  leaves them out of one video.
- [ ] 👀 **Words behind your head**, at most once, on the biggest moment: you stand in front of the words, your edges
  clean?
- [ ] 👂 **Sounds:** about 3 a minute at most, none that grates; a reveal with "drop then hit" (the music stops just
  before it); a sound heard again not exactly the same.
- [ ] 👀 **The score:** the storyboard shows the critic's score out of 10 and what it couldn't fix. Does the number
  match how good the edit feels?
- [ ] 🧪 **Learning from your edit:** after you finish the big test's edit in Resolve, **Workspace > Scripts >
  EditKaro save my edit**, then say "learn from my edit": Claude offers the changes you made again and again as rules,
  one by one; only your yes adds them.
- [ ] 🧪 **A reference clip:** on a later video, "this video, 0:45-1:20: copy its motion graphics" (a YouTube link).
  The plan says in one line what it copies; does the edit feel like that moment?
- [ ] 🧪 **The install:** `python install.py` again: it ends with "[ok] moving graphics engine" (Node.js 22.19+).

## 1.6.0: your face and hands (doom-team, then your next video)

How Claude tested it: 20 new tests (made-up hands for every gesture and the things that look like one: curled hands
that never touch, a loose fist, a hand cut off by the picture's edge, a flat hand that talks, hands pressed together,
a photo of a face on a screen behind you; the hold; the lines a gesture spans; only new stretches measured after a
change to the cut; polish's "where"; the plan's suggestion). Then your own doom-team recording, all 5.5 minutes, on a
scratch copy (`output/hands-test`; your doom-team folder is untouched): the hand points 10 times a second, looked at
by Claude on the pictures, and the rules set on what was really there.
- **What it finds** (with the line it puts the mark on):

| Time | Mark | What you did |
|---|---|---|
| 0:40 | thumbs up (L15) | a thumbs up by your face ("like dena to banta hai") |
| 0:50 | hand on chest (L21-22) | your hand on your heart |
| 1:26 | fists at chest (L39-40) | the crossed-arm salute, held into "Wanda forever" |
| 2:00 | **hands: heart** (L49) | **the heart with your hands** (your fingers touched for 0.2 s) |
| 3:07 | laughing face (L75) | your biggest grin |
| 3:53 | thumbs up, both hands (L86) | two thumbs up |
| 4:19 | hand on chest (L99) | "apne dil ki bhi sunna" |

  The three gestures you chose effects for in your accepted edit (hearts, love, heartbeat) are all there, on the
  right lines. No false ones after the rules were set; on the way, Claude saw and fixed these: a photo of an actress on
  your outro screen read as "happy" (faces smaller than yours are now left out), hands cut off at the bottom of the
  picture read as thumbs up, a loose fist read as a thumbs up (the thumb must be stretched), talking hands and hands
  pressed together read as a hand on the chest (it must rest low and still, fingers across the chest).
- **What it leaves to Claude's eyes:** pointing at the camera and counting on fingers (from the front, code can't tell
  them apart), and a raised hand. The sound model heard no laughter in doom-team: your laughs here are your face.
- **Time:** the whole reader step, pictures included, took 2 min 53 s for 5.5 minutes of recording.
- [ ] 👀 **The pink pictures:** `output/hands-test/read/sheet-02.jpg` shows "L39 fists at chest" and "L49 heart". Is
  that the moment you meant?
- [ ] 🧪 **Your next full edit:** the plan should offer hearts where you make a heart with your hands, and the hearts
  should come out of your hands. "no gesture effects" turns it off for one video.
- [ ] 🧪 **The big test, at the end:** doom-team edited again from scratch in a fresh window, with every phase.

## 1.5.0: the researcher (a small copy of doom-team; the big test once every phase is built)

How Claude tested it: 31 new tests (the subjects, the researchers' inputs and the check of their answers, the pools
and their limits, the maps kept, cleaned and moved to the shot cuts, the stretches a place gets from the maps, Gemini:
only internet sources, never your recordings, the free YouTube hours, a YouTube link, a clip sent as a file and
deleted after, the older call, several keys in turn; the judges' sheets by subject, their maps, a W pick placed). Then a real run on a
small copy of doom-team (`output/research-smoke`; your own doom-team is untouched), **without any of your links**, 2
subjects, 5 places: Wanda lifting Thanos (Endgame) and 4 Jean Grey places (Dark Phoenix: two close-ups in the fire,
the Phoenix over the Earth, the fight with Vuk).
- **The researcher** (3 minutes) ranked the films, found 4 uploads of the Wanda-Thanos fight and 8 Jean Grey sources
  (Fox's final trailer, 5 scene uploads, an "all scenes" compilation, a GIF), and left out Fox's own "Sophie Turner
  fire" GIF because it is from X-Men: Apocalypse. Its answer passed the check the first time.
- **The search** (20 minutes: 9 new sources downloaded and fingerprinted) and **the judges** (8 minutes, two at once):
  **all 5 places got a clip, all sure, no purple card**, each Jean Grey place from a different moment: her close-up in
  the Phoenix fire, the Phoenix flying over the Earth (the film's last shot), her face with fiery cracks, her fire
  between her and Vuk. Wanda: the official Hindi clip of the fight. The judges caught on their own: the "all scenes"
  compilation is X-Men: Apocalypse for its first 164 s (turned down), a stretch of Jean as a child (marked unusable),
  a subscribe intro, end cards and an end-screen poster (marked unusable), and that the first Endgame trailer has no
  Wanda-Thanos fight.
- **The maps:** 7 of the 9 sources are mapped (25 to 67 stretches each) and kept. A next video about Jean Grey starts
  with 4 of them, and the maps alone already point at the judges' choices for all 4 places.
- **What it cost:** the researcher about 91k tokens for 2 subjects (before its web budget was tightened: at most 4
  searches and 2 opened pages a subject now), the judges about 60k and 102k. **Without Gemini, the maps are the
  expensive part**: the judges look through every source whole and write its map. With Gemini they only confirm.

- **Your keys** (13 Dec 2026, from your pen drive; only the ones you named were copied, none shown in the chat): 5
  Gemini keys used from the last (6, 5, 4, 3, 2; the next when one's free limit is used up), 3 GIPHY keys, TMDB key 2.
  All work. **Gemini tried for real** on two of the test's YouTube sources: about 1-2 minutes each, no Claude usage.
  On the Dark Phoenix scene it said the same as the Claude judge at the 3 moments the judge had picked; an upload
  titled "Wanda vs Thanos" turned out to be mostly other Endgame footage, and Gemini found the exact moment the plan
  asked for in it ("Wanda levitates Thanos ... ripping his armor apart") and marked the end screen unusable.
- **The focused test** (13 Dec 2026, your go; `output/research-focus`, a copy): 15 doom-team places of 4 people, **none
  of your links** (round 7 used them at 9 of the 15), the hints in the plan taken out ("from his link ...", your review
  notes), Gemini on. About 3 hours (Google was overloaded for a while), Claude: researchers 89k tokens, judges 237k.
  **13 of 15 placed, 2 purple.** Compared with your accepted round 7, picture by picture:
  - as good or better (5): Wanda lifting Thanos (better: her magic holding him, round 7 showed Thanos alone), the
    sitcom kitchen, Sansa under the white tree (the very same shot, found without your link), Clea in purple, Charlize
    in Dior's gold gown;
  - fine, a bit weaker (5): the two cute sitcom moments (black-and-white scenes, not her smile to the camera), Jean in
    the Phoenix energy, the jet flying into the Phoenix fire over the Earth, Hailee on the Oscars red carpet (filmed
    upright);
  - weaker (3): the Scarlet Witch crown (dark, the crown unclear), Jean's close-up in the fire, Jean and Vuk (a street
    instead);
  - purple (2): Mary in Sinners and Kate Bishop smiling (only weak shots were offered).
  **What it found, fixed and tested:** (1) Gemini said "too busy" for 12 of 31 maps: it now waits and asks again, then
  asks a second model (Gemini 3.8 Flash), and one failed map never stops the search; (2) the best Jean Grey video (the
  one with every moment) was pushed out of the pool by long compilations: library videos are now chosen by how well
  their maps fit the places, and on this test's maps it gets back in with the Vuk fight; (3) Mary's place was offered
  Hailee's music video and Kate's place the Sinners dance: a place about a character in a film now gets that film's
  or that character's stretches (on this test's maps: Mary dancing in Sinners for Mary, Kate excited and drawing her
  bow for Kate); (4) your link for doom-team came back labelled as "your link" in the copy: it no longer does.
  **Kept for the final re-edit:** doom-team's old plan never says which character a clip shows (the planner writes it
  now); a repeat search downloads new sources instead of reusing the video's pool; an X-Men: Apocalypse clip still
  takes a Jean Grey slot (its title names her; the judges turned it down); the researchers did 5-6 web searches where
  4 are allowed.
- [x] ✅ **Your YouTube login file had run out** (YouTube asked for its check once, during the Sinners search): you
  exported it again (13 Dec, D:\Downloads); Claude put it in EditKaro's folder and a YouTube download worked with it.
- [ ] 🧪 **The big test, at the end** (your choice: once phases 4 and 5 are built, everything tested at once): doom-team
  without your 11 links, with and without Gemini, compared with your accepted edit and the edit before these phases.
- [ ] 👀 **The 5 clips it found:** `python run.py storyboard research-smoke` (or ask Claude to show you the stills).
  Would you use them?
- [ ] 🧪 **Your next full edit:** the researchers run by themselves; "quick B-roll" turns them off for one video.

## 1.4.0: the critic before you (a copy of doom-team, then your next video)

How Claude tested it: 3 new tests (where the pictures go; what code measures and the words on screen, never the
planner's reasons; the review's check, the merge, the second look, a skip, round 2 and the storyboard's list). Then a
copy of doom-team's edit (`output/doom-team-b`; your own doom-team is untouched) with **8 mistakes put in on
purpose**: a grim clip (Jean Grey's death scene) in the corner under the "poora indradhanush" joke, "TEAM DOOM" over
your face, Sadie Sink smiling under "Saamne Thor hai", the Professor X scene cut to a 1 s clip, a red "MARVEL
STUDIOS" card at the start of Kate Bishop's clip, Wanda's Scarlet Witch shot used twice, a clip starting on black,
and 19 s of clips without your face. A fresh critic (told nothing about them) **found all 8**: code measured 5 (the
critic agreed with each), its own eyes found the grim clip, Sadie Sink under Thor and the logo, and a second fresh
critic agreed on the two serious ones. With the 8 undone, round 2 looked only at the 32 pictures around them (not
140) and marked all 8 fixed.

It also found **19 problems in your accepted edit** (round 7; 8 of them "must": two critics agreed, or code
measured it). They went to the list for you, not into fixes. Some
are clearly real (Claude checked the pictures): Vision on screen while the "#1 Scarlet Witch" card shows (0:47), the
"#2 Jean Grey · Sadie Sink" card over Sophie Turner (2:03), shirtless Thor at "yah hai Darcy Lewis" (4:13), Kat
Dennings' ring photo over your forehead as the punch-in starts (3:04), the Vader duel too dark to see Vader or
Obi-Wan (0:12). Some are taste: clips over the "Thor ki bhi phati hui hai" and "ghi khatam hai" jokes, Hailee
Steinfeld in another film at "Hawkeye type ka luck factor", Sadie Sink in a kitchen at the multiverse fight. One it
wasn't sure of: the cold open's first clip may be Emma Frost, not Mystique (2:56).

- [x] 👀 **Grade the critic** on those 19: `python run.py critic doom-team-b --status` (or ask Claude to read them to
  you). Which are real problems to you, which are fine? Your answers tune what it calls a problem.
  **Your answer (2026-12-13):** approved: "you did a pretty good job there". Vision under the Scarlet Witch card, the
  Jean Grey card over another actress, the Vader and Obi-Wan duel too dark, and the others are real problems to you.
  For the big test: the critic's list as it is.
- [ ] 👀 **The pictures it saw:** open `output/doom-team-b/critic/r1/sheet-02.jpg`. Is the edit readable at that size,
  with the words under each picture?
- [ ] 🧪 **Your next full edit:** after polish, Claude runs the critic and fixes what it finds before the storyboard.
  Does the storyboard's "I'm not sure about these" list help, or is it noise?
- [ ] 🧪 **"no critic"**: straight from polish to the storyboard.

## 1.3.0: the plan before the edit (doom-team, then your next video)

How Claude tested it: 10 new tests (the marks, the pictures and their crop, the reader's input and check on a small
video, a long video's parts joined, the plan's rules and length, its message and your yes, the planners' inputs) and
the new sound timing; 351 tests in all. On doom-team: `read` made 80 pictures of you on 4 sheets in 40 s; a fresh helper (none of
this session's notes, and told not to open the old edit) read them as the reader and wrote `read/reader.json`:
**playful**, a list of six counted 1 to 6, the **Mystique bit (L69-L71) as the first opening** (the cold open you
accepted), Professor X (L32) as an exact **scene**, Wanda's first mention (L20) as a **mood** clip, "Wanda forever"
(L40) and "apne dil ki bhi sunna" (L99) as effect moments, 3 questions (L49, L82, the camera left running at the end).
It marked 30 of 69 lines (6 of them list numbers, 7 scenes): a little many, to watch. It used about 110k tokens in
all (the playbook and its instructions included). A second fresh helper then wrote the plan (`brief.json`, not
approved: your old edit is untouched). Its first plan was right but 29 lines long; the check now keeps it to about 15,
and the helper shortened it.

- [x] 👀 **Grade the plan for doom-team:** open `output/doom-team/read/plan.md` (the message you would have seen). Does
  "what I understood" get the video and its joke? Is the opening right? Would you change "how I'll edit it"?
  **Your answer (2026-12-13):** each of the plan's three guesses was right; go ahead with them. 3:34 "Vah koi gaali
  nahin dega" is a joke: the video promises a strong team for Doctor Doom, but you pick heroines as a simp, and Kate
  Bishop has no powers at all, so it is funny and ironic (the plan asked whether it heard you right: the reader saw a
  joke about Kate Bishop, not the whole irony). 1:59 "for the obvious reason": a wink, a quick zoom on you is good.
  5:18, the camera left running after "bye bye": a funny end tag, keep it short. Asking you where it isn't sure is
  what you wanted (editing is a matter of taste); its guess beside each question let you just say yes.
- [ ] 👀 **The pictures of you:** open `output/doom-team/read/sheet-01.jpg`. Can you see your face and hands in each?
- [ ] 🧪 **The question:** on your next video say only "edit this video: (path)". Does Claude start and ask "Just take
  the mistakes out, or the full edit?" once?
- [ ] 🧪 **Everything in one message:** "edit the whole video: (path)", with the mood, "cold open", "keep my face most
  of the time" and a link. Does the plan follow what you wrote? Answer "change: ..." once: is only that part changed?
- [ ] 🧪 **Nothing expensive before your yes:** no clip search or download starts until you say "yes, start".
- [ ] 👂 **The sounds** (ClipKaro's timing) on your next polished video: does a joke's sound come as it lands, not
  before? Not right: settings `"sound_onset": "peak"` brings back the old timing; tell Claude.
- [ ] 👀 **"no plan, just edit"**: the old two choices (the direction and the opening) instead of the plan.

For the big test later (a new window edits doom-team from scratch, phase 5 of the plan): tell it not to open
`docs/plans/` (the plan uses doom-team as its example), this file (`docs/test.md`), `docs/research.md`, or doom-team's
old edit files and its copy `doom-team-b`.

## 1.2.0: your seventh look and the rules from it (doom-team, then your next video)

In Resolve, click the EditKaro button again: work in **"v1 my edit (9)"**.
- [ ] 🧪 **The room behind you is blurred** in every clip where you talk to the camera (not the clips from films, not
  the laptop clip at the end): your hair, ears, glasses and fingers sharp, the ornament by your neck soft with the wall.
  Two frames to compare: `output/doom-team/blur/final-check-1.jpg` and `final-check-2.jpg`.
- [ ] 🧪 **The song at the end (5:34) is heard**, about as loud as your voice.
- [ ] 🧪 **1:57, Sophie Turner** from the Game of Thrones Season 7 trailer again (the one you liked).
- [ ] 🧪 **Your next video** (the room is no longer blurred by itself: EK-022, at the end of this page). Every character you name gets a picture, the exact
  scene when you describe one, a cheerful clip when you only introduce someone (in a fun video), and your face stays
  on screen about 60 % of the time (no rule any more since 23 December 2026, EK-019). Note where it gets one of these wrong.
- [ ] 🧪 **The B-roll researcher, your next video** (first make the free GIPHY key: developers.giphy.com, "Create an
  API key", then put it in `~/.cache/editkaro/keys.json` as `"giphy": "..."`, or give it to Claude): where no
  official clip has a character's moment, a fan edit or scene pack of that character comes next, then a GIF. Note
  any clip that looks soft or has a channel's logo over the subject.
- [ ] 🧪 **"It IS in that trailer":** when Claude says a moment wasn't found and you know where it is, say so; Claude
  runs `broll --look <item>` (a sheet of every shot of that trailer) instead of searching by hand.
- [ ] 🧪 **`todo.md`** has search links (YouTube, GIPHY, X, Google Images) for each purple card: click one, and send
  Claude the link you like.
- [ ] 🧪 **Your preferences are in `CLAUDE.local.md`** now (only on this computer): say "add to my preferences: ..."
  once and check the new line lands there. On a new computer, copy that file too.
- [x] ✅ **Thor, looked for harder:** on your Doomsday trailer, the new sheet of every shot shows Thor's charge and Doom
  stopping it at 93.6-99.3 s, on one picture (the moment that took a web search and two hand-made sheets before).
- [x] ✅ **The blur on the graphics card:** 6:10 of talking clips in 34 minutes (80 on the processor), the picture
  the same to the bit as the processor's; a stopped run went on where it stopped.
- [x] ✅ **Face first check:** your accepted edit (40 % clips, 57 % in its busiest minute, 8 s the longest run) gets no
  note; a made-up edit with 80 % clips in a minute, or 15 s of clips in a row, does.

## Your third look: clips as long as your words (1.1.2, doom-team)

Click the EditKaro button again (new "(4)" timelines).
- [ ] 👀 **"Hamne Star Wars mein dekha hai, Darth Vader versus Obi-Wan"**: one clip with both of them for that whole
  half of the line; then **"hamne Batman mein dekha hai, Joker versus Batman"**: Batman and the Joker for the other
  half.
- [ ] 👀 **Every clip on an explanation lasts until you finish explaining it** (Civil War, Batman v Superman, Jean
  Grey, Dormammu, Mystique ...), showing what you explain the whole time.

## Your second look in Resolve (1.1.1, doom-team)

The fixes from what you saw in Resolve on 12 December 2026. Click the EditKaro button again (new "(3)" timelines).
- [ ] 🧪 **The start has your picture** from the first frame: the full-screen X-Men: First Class clip (Raven changing
  her face in Erik's bed) over "Yaar aap apni team mein Mystique ko lo", then your face.
- [ ] 🧪 **The ring of actresses** on "endless possibilities ... kya kya bana sakte ho": photos appear one by one from
  the top-left, down, along the bottom and up to the top-right, and stay.
- [ ] 🧪 **The TV break** after the hook: colour bars and your beep for 1 s, then the video from its start; no zoom
  flash before it.
- [ ] 🧪 **No picture or title stays 5 s:** every photo and every yellow title is as long as its clip.
- [ ] 👀 **Your links, for the whole explanation:** Wanda & Vision (Wanda), the Calvin Klein shoot and the fan trailer
  (Sadie Sink), the Clea scene pack and the Charlize edit (Clea), the Mystique compilation, the Marvel heroines edit,
  Kat Dennings in Shifting Gears.

## Your review of the first full edit (1.1.0, doom-team)

The fixes from your review of 12 December 2026, on the same video. Open it with the EditKaro button (new timelines
"(2)" next to your old ones).
- [ ] 🧪 **The Mystique part** (the cold open and again at about 3:00): your face and hands stay; the shape-shift
  small at the top right, then the photos of the faces she could become in the bottom corners, taking turns.
- [ ] 🧪 **No blank or black-barred screen:** a trailer with black bars or a portrait photo full screen now shows the
  whole picture over a blurred copy of itself.
- [ ] 🧪 **Lines said twice:** only the last try stays ("endless possibilities", "vaapas topic par aate hain"),
  in the cold open too.
- [ ] 🧪 **Yellow titles** show only while that film's clip is on screen.
- [ ] 🧪 **The voice level** where two takes meet: even now? In Resolve each changed clip shows its volume in the
  Inspector (Audio).
- [ ] 👀 **Your links used:** the Clea scene pack, the Mystique compilation, your Kat Dennings post on X, where they
  showed the moment better (`credits.md` marks each one "the owner's link").

## Before you start

- **Record a raw video** on the Galaxy S25 (Pro Video: 4K, 24 fps, shutter 1/50, 1x lens, HDR10+ off; a clip-on
  microphone if you have one). Talk as you normally do; when you fluff a line, pause and say it again ("ek baar
  phir se" helps). A movie review of 10-20 minutes is ideal: it tests every phase.
- **DaVinci Resolve 21.2** is installed directly on Fedora (24 November). Start it once from the app menu.
- `python3 install.py` once in the EditKaro folder (Phase 2 added OpenCV, the scene finder and the text reader; Phase 5
  the small web server for the review studio).

---

## Phase 1: the clean cut

- [ ] 🧪 **Your retakes are found.** "Edit this video: <path>". In `review.md`, every line you said twice keeps
  only the better take; nothing you said once is missing. Listen to `clean.mp4` start to end.
- [ ] 🧪 **Pauses and "um".** Long pauses are shortened, "um/uh" between sentences gone, no word cut in half.
- [ ] 🧪 **Your changes.** "Keep #3" brings a removed piece back; "remove 3:12 to 3:15" takes a stretch out.
- [ ] 🧪 **Edit instructions while recording (0.6.0).** In your test recording, say two or three things to your
  editor, e.g. "yahan zoom karna", "yahan pe meri website ka screenshot dikhana", "screen pe likh dena 50 crore", and
  once something similar *to the viewer* ("main aapko yahan dikhana chahta hun"). Check: the instructions are cut out
  of `clean.mp4`, the one for the viewer stays, and after B-roll and polish each is done at its place (or, for your
  own website, asked for in `todo.md`). *Claude tested it on made-up lines in `tests/` (Hindi in both scripts and
  English); never on a real recording.* Missing a phrase you use? Add it to `data/edit_cues.txt`.
- [ ] 🧪 **Resolve opens the timeline.** In Resolve: File > Import > Timeline > `resolve/timeline.otio` (and the
  edit copies on Linux). The clips are online, the coloured markers have their notes, it plays smoothly on this
  laptop.

## Phase 2: the style card

What it is: EditKaro measured how your three favourite movie-review channels edit their reviews (how often the picture
changes, how much of the time the face is on screen, how soon a named film appears, memes, zooms, text, sound
effects, music) and wrote it as a card: `styles/movie-review/style.md`. Later phases edit your videos in that style.
It runs when you ask ("make the style card", "add <channel> to the style card"); you never have to run it per video.

- [ ] 👀 **Does the card feel like those channels?** Read `styles/movie-review/style.md` (or say "show me the style
  card"). If something feels off ("they use fewer memes than that"), say so: Claude records your change with your
  reason. When it feels right, say "the card is right" (`--confirm`).
- [ ] 🧪 **A channel you'd add or drop.** "Add <channel> to the style card" shows you the channel first and measures
  only after your yes.

## Phase 3: B-roll

What it is: when you name a film, a person or a place, the viewer sees it. A short piece of the film's official
trailer or a licensed scene, a picture or a stock shot covers your face for 1-4 s while you keep talking (track V2
in Resolve). Where your face doesn't look good (turned away, out of frame, blurred), something fitting covers it.
Jokes get a GIF slot (a blue marker: you add the GIF, or EditKaro takes one from your meme folder when one clearly
fits). **Nothing is guessed:** when the right picture isn't found, a purple marker and a line in `todo.md` say what
to add and why; a likely match the judge wasn't sure of waits in `resolve/candidates.otio`. It runs when you ask
("add B-roll"), after the clean cut.

**How Claude tested it (24 Nov 2026):** a public 5:37 Hinglish conversation with Anurag Kashyap about films on
break-ups (output/anurag-films): the clean cut, then the plan (25 items: films, people, a disclaimer card), the
search, two judges, placing, the preview, the Resolve files and the quality check. **12 placed, all from the right
film or the right person** (checked frame by frame in the preview); 5 likely matches wait in candidates.otio; 8 not
found (the documentary he quotes isn't on YouTube; no free photos of Aarti Bajaj or Abhishek Upmanyu). The trial
found and fixed: official trailers of other films coming back for a search (now a result must name the film, and
no other year), licensed clip channels counted as unofficial, B-roll dropped when it touched its neighbour, the
to-do list not saying why, and long placeholder cards.

- [x] ✅ **Only the right film.** Official trailers of other films ("Regretting You" for The Roses, The Roses (2025)
  for The War of the Roses (1989)) no longer come back; the judges rejected the rest (a Malayalam film also called
  "Marriage Story", the wrong couple in The Roses' trailer, a photo of someone else). *Tested on the trial and in
  `tests/`.*
- [ ] 👀 **The right moment.** Watch `preview.mp4` of your own video: at least 7 in 10 of the B-roll pieces fit what
  you say at that moment (the trial: 12 of 12 from the right film; whether each fits the line is your call).
- [x] ✅ **Nothing guessed.** Every purple marker has its `todo.md` line with the reason (nothing found, the judge's
  reason for rejecting, or "a likely match waits"); the placeholder card in the preview says what to add.
- [x] ✅ **Names said quickly.** Three films named in a row get a quick montage, 1 s each (the trial: Marriage Story,
  Blue Valentine, Kramer vs. Kramer at 0:06-0:10).
- [ ] 🧪 **In Resolve:** the B-roll sits on V2 at full quality, the purple markers have their length and note, and
  `candidates.otio` imports. *Claude checked the files (they read back, 50 + 12 clips, 18 markers); not opened
  in Resolve.*
- [x] 👀 **Letterboxed trailers** keep their black bands (a widescreen trailer in your 16:9 video, as review channels
  show them). Say so if you'd rather have them zoomed to fill the frame (the sides are then cut off). *Your answer
  (review, 12 December 2026): the whole picture over a blurred copy of itself, no black bars (1.1.0, `broll_fit`).*
- [ ] 👀 **Watermarks:** licensed clip channels (Movieclips) put a small logo in a corner; the judge notes it.
  Acceptable for you?
- [ ] 🧪 **Face covers.** Where you look down at notes or turn away for more than a second, B-roll covers it when
  something fitting was found. *The trial was a two-camera interview, so the face check found the guest's shots,
  not real problems: it needs your own single-camera video.*
- [ ] 🧪 **Your meme folder** (optional): set `"meme_folder"` in settings.json (one folder per emotion: `facepalm/`,
  `shocked/` ...). A GIF slot is filled from it only when a file clearly fits. *The trial had no jokes that needed
  a GIF.*
- [ ] 🧪 **Your own files (0.6.0).** Pick a purple marker from `todo.md` (say P8), put a picture or clip of yours
  into `output/<project>/mine/` named `P8.jpg` (or `P8.mp4`), and run `broll <project> --place` (or tell Claude
  "I put my files in"). It is placed at that marker, credited as your own file, and the purple marker is gone.
  *Claude tested it on the trial project (a made picture as `mine/P24.png`: placed, credited, export and qa fine; then
  taken out again) and with a GIF in `tests/`.* Also try a file named `01-something.mp4` before the B-roll plan: the
  planner should put it where your words talk about it.
- [ ] 👀 **Prompts for an AI video tool** in `todo.md` (0.6.0): only for things and places, never a real film or
  person. Would you use them? *On the trial, none of the 13 missing items qualified (films, people, a disclaimer card),
  which is right.*
- [x] ✅ **After a change.** `broll --place` again puts everything back with no new search (the trial: placed four
  times); a re-cut moves the B-roll with its words (`tests/`).
- [x] ✅ **Credits.** `credits.md` lists every clip and picture with its source, the stretch used and its licence,
  and a line for your video description naming the films ("Marriage Story (2019), Blue Valentine (2010) ...").
- [ ] 👀 **Free keys** (optional): with a TMDB key (film stills, posters) and a Pexels or Pixabay key (stock video),
  more items are found. The trial ran without them.
- Not built yet: **inserts** (a film clip playing with its own sound between two of your lines) and **eyes closed**
  in the face check.

## Phase 4: polish

What it is: the finishing touches, as much as your style card shows. **Punch-ins**: the picture cuts closer to your face
on the words that land hardest (about once a minute at up to 127 %, like your three reference channels).
**Text pop-ups**: a film's title and year when you first name it, people's names, numbers. **Sound effects** on clear
jokes and reveals (from your sounds folder), **music** under your voice where a section calls for it (from your music
folder; these channels barely use music, so usually none), your **logo** in a corner and your **outro** at the end. It
all comes into Resolve with one click: **Workspace > Scripts > EditKaro**. It runs when you ask ("polish it", "finish
the edit"), after the B-roll.

**How Claude tested it (24 Nov 2026):** the same Anurag Kashyap conversation (output/anurag-films): Claude wrote the plan
(7 punch-ins, 13 pop-ups, 2 sounds, one dip to black, a side picture, no music), then build, preview, export and the
quality check (all ok: the preview at -14.0 LUFS, peaks -1.5 dB; no sound louder than the voice); frames checked at
every pop-up, punch-in, the side picture, the dip and the logo. The music bed was tried with a made-up track under
his real voice: 12 dB lower while he speaks. A tiny made-up video runs the whole chain in the start-to-end test.

- [x] ✅ **Punch-ins centred on your face**, cut in on the word, held to the sentence's end, never past 120 % on 1080p
  footage (150 % on 4K), never hidden under full-screen B-roll. *Frames checked; `tests/`.*
- [ ] 👀 **Do the punch-ins feel right?** Watch `preview.mp4` of your video: on the right words, not too many, not too
  strong. Say "fewer zooms" or "gentler zooms" (`max_zoom` in settings.json) if not.
- [x] ✅ **Text pop-ups** in the lower left (right when your face is there), inside the safe area, Hindi letters drawn
  correctly, the card's length (3.7 s). *Frames checked; a Hindi word in `tests/`.*
- [ ] 👀 **The pop-up look** (white bold text on a dark box with a yellow bar): yours? A different colour or place is
  easy to change.
- [ ] 🧪 **Your brand font (0.6.0, optional).** Put your font file (`.ttf` or `.otf`) into the brand folder's
  `fonts/` (today the brand folder is ClipKaro's: `Claude_Clipper/brand/fonts/`), run `polish <project> --build` and
  `render`: the pop-ups use it; Hindi text keeps Poppins if your font has no Hindi letters. *Tested in `tests/` with
  the two fonts EditKaro ships.*
- [x] ✅ **Sound effects (0.6.0)** land with their loudest point 0.15 s *before* the word, set by loudness (whooshes
  11 dB under your voice, the rest 6-8 dB), turned down 6 dB where they overlap your words, never two within half a
  second, never louder than your voice. *`tests/` and qa; the trial's preview: -14.0 LUFS, peaks -1.7 dBFS.*
- [ ] 👀 **Listen to the 2 sound effects** in the trial's `preview.mp4` (and later in yours): can you hear them, and
  does every word stay clear? Too loud or too soft: say so; the levels are one line each to change.
- [ ] 👀 **The voice sounds natural (0.6.0).** The final loudness is now one fixed gain plus a limiter, and the voice
  gets a light low cut and compressor: no pumping, no thin or boomy sound in `clean.mp4`.
- [ ] 🧪 **Music** from your own folder (`music/<mood>/`, or ClipKaro's): quiet under your voice. *Tested with a made-up
  track only: your folders are empty, and the card says these channels barely use music.*
- [x] ✅ **Logo** (ClipKaro's `brand/logo.png` was found by itself): bottom right, 70 % visible, a plain background
  made see-through. **Outro:** put `brand/outro.mp4` there to try it (none yet; tested with a made-up one).
- [ ] 🧪 **The one-click build in Resolve.** Open Resolve, Edit page, **Workspace > Scripts > EditKaro**: a new timeline
  with V1 You, V2 B-roll, V3 Text, V4 Logo, A1 Voice, A2 Music, A3 Sound effects; the punch-ins in the Inspector
  (Zoom, Position); every marker. *Tested against a stand-in for Resolve's scripting API, not in Resolve itself.*
  Check especially: the zoomed pieces are centred on your face (if they sit too high or low, tell Claude: the up/down
  direction of Resolve's Position is the one guess here), and the text and logo pictures cover the whole video
  length.
- [ ] 🧪 **The XML way:** File > Import > Timeline > `timeline.xml` with "Use Sizing Information" ticked: are the
  punch-ins there?
- [ ] 🧪 **Green markers** ("do this by hand"): a dip to black at each, added with Resolve's Dip to Color transition.
- [ ] 👀 **The style check** (`style-check.txt`): do its suggestions make sense to you?
- Not built yet: **split screens** (side pictures are), the little "pop" animation on text, **voice cleanup**
  (optional: if your recording has fan or traffic noise, say so; research.md, section 12).

## The storyboard (0.7.0)

- [x] ✅ **Directions and openings.** On the trial copy (`anurag-sb`): Claude's three directions (tight and punchy,
  calm conversation, film essay) and three openings (as recorded, two cold opens) passed the check; the pick wrote the
  direction and the opening; `cut` placed the cold open ("jabda gir jaega zamin mein", 4.7 s). *Also `tests/`.*
- [ ] 🧪 **Choosing.** On your video, say "edit the whole video": Claude asks two questions (direction, opening),
  its recommendation first. Do the three directions really differ? Is a cold open you'd use among the openings?
- [x] ✅ **The storyboard page** is made in seconds (33 beats of the trial in about 10 s), each still drawn from the
  video with its B-roll, title, logo, zoom, or the purple card where a picture is missing. *Looked at by Claude.*
- [ ] 👀 **Open the page** (`output/anurag-sb/storyboard/storyboard.html` in your browser): can you tell what will
  happen at each beat? Is anything too small or confusing?
- [ ] 🧪 **Changing by beat number.** "Beat 7: no zoom", "Beat 12: another clip", then "approved": the change is made,
  a new storyboard comes, and only then the render.
- [x] ✅ **Render waits for "approved"**, and runs at once with "just render it" (`render --anyway`) or settings
  `"storyboard": false`. A change after the approval asks for a new storyboard. *`tests/` and the start-to-end test.*
- [ ] 👀 **The cold open in the video.** Watch the start of `output/anurag-sb/preview.mp4` (a copy of the test
  project with a cold open): "jabda gir jaega zamin mein" plays first (over purple "still needed" cards, because those
  films weren't found), a short dip, then the video from its start. *Claude checked its length (4.7 s longer), the
  frames, export and qa.*
- [ ] 🧪 **The cold open in Resolve:** `python3 run.py export anurag-sb` (this points the one-click script at the copy),
  then Workspace > Scripts > EditKaro: the same line first, then the video; every clip, title and marker after it
  4.7 s later. (`python3 run.py export anurag-films` points it back.)

## Checking the finished file and captions (0.8.0)

- [x] ✅ **Picture and sound in sync.** `qa --listen` on the trial: 8 pieces spread over the video matched against the
  recording, sound 0 ms and picture 0 frames off. *Also `tests/`.*
- [ ] 👀 **The joins heard again** (`qa --listen`, a few minutes on the graphics card). On the trial (a published
  two-person interview) 9 of 49 joins were listed as places to listen; most look like words the first transcript had
  missed (the second hearing was better), not cut problems. On your single-speaker recording: are the listed places
  real (a word cut short), or noise? Tell Claude which, so the check can be tuned.
- [x] ✅ **The voice's level where takes meet** (every `qa`): a jump of 6 dB or more where a retake meets the next is
  listed. *Made-up sound in `tests/`; the trial has no retakes, so nothing was listed.*
- [x] ✅ **Captions files:** `clean.srt`, `preview.srt` (with the cold open first) and `resolve/captions.srt`, broken at
  pauses, sentence ends and commas, at most 2 lines of 42 letters. *The trial: 115 cues.*
- [ ] 🧪 **Upload the `.srt` with a video on YouTube** (Subtitles > Upload file) and **import it in Resolve** (File >
  Import > Subtitle): do the lines read well and sit at the right times?
- [ ] 👀 **The pop-ups' motion** (a fade in with a small slide up, a fade out): the trial's `preview.mp4` was made
  before this; open its storyboard, say "approved" (or "just render it"), and watch the new one. Too much or too
  little? `"text_motion": false` turns it off.

## Vertical videos and the footage (0.9.0)

- [x] ✅ **A vertical video from start to end** (a made-up 9:16 video in `tests/`): a landscape picture became a band
  with the video around it, the pop-up inside the apps' clear area, captions burned in, qa passed.
- [ ] 🧪 **Your own vertical video** (record 1-2 minutes in 9:16 on the S25): "edit this video" with B-roll and
  polish. Does the band sit well (away from your face)? Are the pop-ups and captions clear of the app's buttons when
  you upload it as a Short? `"vertical_broll": "full"` gives the whole frame instead.
- [x] ✅ **Contact sheets of the footage** (`look`): a picture every 10 s with the words said there. *`tests/`.*
- [ ] 👀 **A vlog or tutorial of yours:** Claude should say it looked at the sheets, and its B-roll and zooms should
  follow what is on screen.
- [x] ✅ **HDR noticed at ingest** (HLG, HDR10+). *`tests/`; Log can't be told from the file.*
- [ ] 🧪 **If you ever record in HDR or Log:** the steps in [resolve.md](resolve.md) ("HDR and Log video") make it
  look normal?
- [x] ✅ **Built-in sound effects** (a ding, a boom, a whoosh ... made by code) are used only when no sounds folder has
  files. *`tests/`.*
- [ ] 👀 **Listen to them** (`~/.cache/editkaro/sounds-builtin/`): good enough as a fallback?
- [x] ✅ **The most-viewed videos for a style card** (`style movie-review --list --best`): channel-1's most-viewed
  long videos of its latest 30 came back with their views (1.7 M, 2x its middle video ...). *Listing only; nothing was
  measured or changed.*

## Phase 5: the review studio

What it is: a page on your own laptop (it opens in your browser; nothing goes on the internet) with every decision
EditKaro made: removals and retakes, B-roll, GIF slots, sounds, punch-ins, text, music. **Play** each one, then
**Approve**, **Swap** (another take, another clip, another sound) or **Remove** it; mark a stretch and "Remove this";
"Show something here" for a picture you want. **Apply** writes your changes and builds the video again (a quick 540p
preview; "Full render" when you're done); **Undo** is one click. Every change is remembered: tell Claude "I made
changes in the studio" and it proposes rules (with the evidence); you approve each, and later videos follow them.
`python run.py studio <project>`, or tell Claude "let me review it".

**How Claude tested it (24 Nov 2026):** on the Anurag Kashyap project, through the real server and its API (the same
requests the page sends): 57 decisions listed; three changes applied (approve an unsure retake, remove a sound, edit a
pop-up), the rebuild ran cut, B-roll, polish, render, export and qa (all ok), the changes were in the video; **Undo**
brought everything back exactly. The safety rules, Range requests (jumping around in the video), every kind of change,
conflicts, the "said only once" warning, rules, A/B tests and the hand-off are in `tests/`; the start-to-end test runs
the studio on a made-up video.

- [x] ✅ **Every decision is listed**, unsure ones first, with the right candidates to swap to. *The trial project.*
- [x] ✅ **Apply and Undo** change the right files, build the video again and come back exactly. *The trial project and
  `tests/`.*
- [ ] 🧪 **The page in your browser.** Claude couldn't open a browser here, so the page's look and feel is untested:
  does it open from the link, does the video play (Chrome: an MP4 copy; Fedora's Firefox: a WebM copy is made instead),
  do the thumbnail strip and its coloured marks line up with the video, do the keys work (Space, A, S, R, J, K)?
- [ ] 🧪 **Review one of your own videos** end to end: approve, swap and remove a few of each kind; mark a stretch and
  remove it; wish for a B-roll; Apply; check the preview; Undo once; Full render.
- [ ] 🧪 **"Said only once":** remove a stretch with a line you said only there: the page asks first.
- [ ] 🧪 **One round of learning:** after a review, tell Claude "I made changes in the studio": it should propose only
  real patterns (2-3 times, or your "always"), each with its evidence; approve one; `rules.md` has it; the next plan
  names it ("rule R1").
- [ ] 🧪 **A blind A/B test:** `python run.py studio <project> --abtest punch-ins --a jump_zoom=true --b
  jump_zoom=false`, then the "A/B tests" tab: judge each excerpt; which was which shows only at the end.
- [ ] 🧪 **Shorts with ClipKaro:** "Make shorts" (or `studio <project> --shorts --final "<your final video>"`): the
  command it prints works in your ClipKaro folder.
- Not built yet: **YouTube retention** (waits for PostKaro to read it back; the `retention.json` format is in the spec),
  dragging a B-roll's edges on the strip (trim with numbers instead), keeping a shortened pause from the page.

## Resolve first (0.11.0)

What it is: EditKaro no longer saves a video by itself. It builds the edit, checks it and opens DaVinci Resolve; one
click on **Workspace > Scripts > EditKaro** builds it there, in its own project, with two timelines ("v0 EditKaro -
don't touch" and "v1 my edit") and the Deliver page already set. Ask "save the video" when you want a file here.

**How Claude tested it (26 Nov 2026):** the button (both the Lua one your Resolve runs and the Python one) against a
stand-in Resolve: the project made and opened again, nothing imported twice, both timelines, the Deliver page with
and without MP4; the choice by free space for your 4:44 4K edit; a made-up video from start to end without a saved
video (qa, look, resolve) and then with one.

- [x] ✅ **No video unless asked; the checks still work.** *The start-to-end test.*
- [ ] 🧪 **The button in your Resolve:** run `resolve` on a project (or tell Claude "open it in Resolve"), click
  Workspace > Scripts > EditKaro: is a project named after the video made, are "v0 ..." and "v1 my edit" there with
  v1 open? Workspace > Console: what does "this Resolve can save" list? (Claude needs that line once.)
- [ ] 🧪 **The Deliver page:** open it after the click: are the folder (`output/<project>/final`) and the name set,
  and which format is chosen?
- [ ] 🧪 **A second click** (after Claude changes something): the same project opens, "(2)" timelines are added, and
  your own changes in the old v1 are still there.
- [ ] 🧪 **"Save the video"**: Claude makes clean.mp4 / preview.mp4 only then.

## Your export and the clean-up (0.12.0)

What it is: after you export in Resolve, tell Claude "done". It finds your export, makes the video to upload
(`final/<project>-upload.mp4`: H.264, sound at YouTube's loudness) and asks whether to clean up: "keep the edit" (the
big files go, the edit can be built again) or "delete the whole project" (only the final video stays).

**How Claude tested it (26 Nov 2026):** a made-up export like the free Resolve on Linux makes (DNxHR, PCM sound)
became an H.264 + AAC MP4 at -14 LUFS of the same length; an MP4 that is already right is used as it is; a half-written
file is left alone; an export saved elsewhere is found by its name. The clean-up on a made-up project: the right files
go, the final video, the plan files and B-roll another project uses stay, a linked folder loses only its link, an
export not yet checked is never deleted. On your Ramayana project, only the list (nothing deleted): "keep the edit"
would free 25 GB.

- [x] ✅ **The upload MP4 from a Linux export; nothing deleted without --yes.** *The tests above.*
- [ ] 🧪 **Your first real export:** export from the Deliver page the button set up, then say "done": does Claude find
  it, make `<project>-upload.mp4`, and does it play and sound right (compare with Resolve)?
- [ ] 🧪 **Days later, in a new chat:** export, close Claude, start a new chat: does Claude notice the export?
- [ ] 🧪 **The clean-up:** say "clean up, keep the edit" on a finished video: the list and sizes first, then only after
  your yes; your recordings and the upload video still there; how much space came back?

## Posting: YouTube, Facebook, the Instagram teaser (0.13.0, PostKaro 0.11.0)

What it is: after "done", "post it": Claude writes the texts (chapters, tags, the clips' credits), makes a vertical
teaser with ClipKaro, and gives you PostKaro's "Post it" link. YouTube and your Facebook Page get the long video;
Instagram gets the teaser after the YouTube video is public, with its link.

**How Claude tested it (26 Nov 2026):** EditKaro: the texts against YouTube's rules, chapters from transcript lines,
the credits, the post kit. PostKaro: the kit (a long video for YouTube + Facebook only, a teaser for Instagram only),
the long-video rules, the teaser waiting for the YouTube upload, getting its link and moving to 15 minutes after it,
the teaser failing plainly when the video fails, and Facebook's chunked Page-video upload against a stand-in Facebook.
**Not tested against the real platforms** (that would post): the first real long video is the test.

- [x] ✅ **The texts, the kit, the order and the link.** *The tests above.*
- [ ] 🧪 **The first real long video:** schedule it in PostKaro a day ahead. On YouTube Studio: a normal video
  (not a Short), private with the publish time, chapters showing, tags set. On Facebook (Meta Business Suite >
  Scheduled): a normal video, not a Reel.
- [ ] 🧪 **The teaser:** in PostKaro, does its caption show the youtu.be link after the YouTube upload, and its time
  15 minutes after the video? Does it go out on Instagram then?


## Windows (0.14.0; checked on a real Windows computer in 1.0.0)

What it is: EditKaro on Windows 10/11. It was built on Linux; for Windows every step was read and fixed, and tests that
pretend to be Windows were added (`tests/test_windows.py`). **Since 1.0.0 a real Windows computer runs it on every
change** (below). What it can't do is the rest of this list: your first run with Resolve. Do it in order; when
something fails, copy the exact message to Claude.

**The Windows check (1.0.0, 11 Dec 2026).** GitHub lends a fresh Windows computer (no NVIDIA card, no Resolve) to
`.github/workflows/windows-check.yml` on every change. It installs exactly as [installation.md](installation.md) says
(winget's ffmpeg 9.1, Python 3.13, `py -3.13 install.py`), runs all of EditKaro's tests (243; 5 are for Linux only),
and puts a spoken test video (made with Windows' own voice) in `C:\Users\...\वीडियो टेस्ट\raw files\मेरा video 1.mp4`
through `ingest`, `transcribe` and `takes`: 33 words heard, its retake found. What its first runs found, all fixed:
1. `install.py` said winget's ffmpeg had no libass (ffmpeg 9 lists its filters differently).
2. Hindi letters on pictures came out unjoined (Windows' Pillow can't join them): Hindi text is now drawn by ffmpeg's
   libass in the same font and size (pop-ups, B-roll cards, storyboard labels). Checked by its picture.
3. **"Clean up everything" could delete the final video** when Windows wrote the same folder in two ways (a short
   `RUNNER~1` name and the long one). The clean-up now compares one spelling, and never deletes the final video or a
   folder holding it, whatever the spelling (a test on Linux makes the same mistake with a link to the folder).
4. Tests that only failed because of how they were written (slashes, quoting, short folder names, ffmpeg 9 removing
   `-vsync` and reading grey frames differently).
The edit copies made by ffmpeg 9.1 are the same picture as on Linux (the check measures it).

- [x] ✅ **Install, every test, ingest/transcribe/takes from a Hindi folder, Hindi text drawn joined: on a real Windows
  computer** (no NVIDIA card, no Resolve, no microphone recording: those are below).

**How Claude tested it (26 Nov 2026):** 34 tests that pretend to be Windows: the install checks (Python 3.13 yes,
3.14 stops early, a console that can't print Hindi letters, OneDrive, long paths, ffmpeg found after winget), file
URLs with `C:\`, spaces, Hindi letters and network shares (and back, for qa), names Windows refuses, Resolve found in
Program Files or where you said, `tasklist` in any language, Resolve started from its own folder, the plan inside the
Lua button with Windows paths and Hindi letters (run by Resolve's own Lua), a file Resolve holds open during the
clean-up, a junction folder, exports on a OneDrive Desktop. The cleaned voice on A1 was also run start to end on a
tiny video here (`export --originals` + `qa`).

- [x] ✅ **The Windows steps, by reading and the tests above.**
- [ ] 👀 **Install on your computer:** in a new Terminal, `py -3.13 install.py` in `C:\Users\<you>\EditKaro`. Every line
  `[ok]` (or `[!]` only for things you don't have, like an NVIDIA card)? Then `python run.py test`: all ok? (The
  Windows check does exactly this; yours adds your own Windows and your folders.)
- [ ] 🧪 **NVIDIA card (if you have one):** install.py says "NVIDIA GPU found" and "ran on the GPU"; then
  `python run.py gpu large-v3-turbo`. A message about a missing `.dll`: send it to Claude.
- [ ] 🧪 **Resolve found:** install.py says `[ok] DaVinci Resolve (C:\Program Files\...\Resolve.exe)` and puts the
  button in `%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Utility\EditKaro.lua`.
- [ ] 🧪 **A first edit:** a short phone recording, with a space in its file name (and once with Hindi letters in the
  folder or file name). "edit this video: <path>". Does `ingest` work, does Claude get to the cut?
- [ ] 🧪 **Resolve opens by itself** (`resolve <project>`), and stays open after Claude's command ends. Restart it once,
  then Workspace → Scripts → EditKaro: the project, "v0" and "v1" timelines, every clip online (none red), the jump
  zooms, the markers. A second click: nothing imported twice (the media pool shows each file once).
- [ ] 🧪 **A noisy recording** (outside, with traffic): Claude's export says "the voice track (A1) plays the cleaned
  voice". In Resolve: does A1 sound clean, in sync with your lips, and do picture and sound move together when you
  drag a clip (they are linked)? If one moves alone: select both, right-click → Link Clips, and tell Claude.
- [ ] 🧪 **Export from the Deliver page the button set** (H.264 MP4 in `output\<project>\final\`), then "done": does
  Claude find it and make `<project>-upload.mp4` without re-making the picture?
- [ ] 🧪 **Clean-up with Resolve still open:** say "clean up, keep the edit". Does it finish and list the files Resolve
  holds? Close Resolve, say it again: are they gone?
- [ ] 🧪 **The review studio** (`studio <project>`): does the page open in your browser and play the video?

## 1.0.0: brands, sound effects, captions, YouTube's sign-in check

How Claude tested it: tests for each (243 in all, on Linux and on the Windows check); the brands on ClipKaro's three
brand folders (`brand` lists allthings, animethings and gamingthings; a video with no brand named gets none, with a
note); the Hinglish spelling on the ramayana demo's captions ("Accha", "nahi", "kyunki"); the starter sounds downloaded
on the Windows check (33 of 33); a YouTube search through the new sign-in handling (no login sent, as YouTube didn't ask).

- [ ] 🧪 **Your brand on a video:** say "Brand: allthings" (or `python run.py brand <project> allthings`) before
  polish. In Resolve: the right logo in its corner, round if it is a profile picture? A video with no brand named: no
  logo, and Claude asked you once?
- [ ] 👀 **The caption check:** before Resolve, Claude reads every caption line and fixes names and numbers. Open
  `resolve/captions.srt`: film and actor names right, years as digits, "nahi" / "accha" the way you'd type them?
- [ ] 👀 **The starter sounds** (`python run.py sounds`): do the moods sound right for your videos? Delete any you
  dislike; they don't come back.
- [ ] 🧪 **YouTube's sign-in check** (only if B-roll or a style card stops with "confirm you're not a bot"): export the
  cookies file as [user-guide.md](user-guide.md) says, put it in the EditKaro folder, and say "try again".
- [ ] 👀 **Your private settings:** anything only yours (your usual brand, where Resolve is) in `settings.local.json`;
  it stays when you update EditKaro.

## Windows and Resolve fixes (2.1.0, two clicks)
- [ ] 🧪 **Save my edit.** In Resolve, with your finished timeline open: Workspace > Scripts > EditKaro save my edit,
  then Workspace > Console. You should see lines starting `[EditKaro]`, ending with "saved your edit ...". Then in
  Claude: "learn from my edit" (or `python run.py learn <project> --look`): does it list the edit?
  - Nothing at all in the Console: the script is not in the menu yet. Close Resolve, run `python run.py resolve
    <project>` and open Resolve again.
  - "could not save ...": copy the lines after "Tried -" to Claude; they say which of the three ways failed and why.
  - The same lines are in the file `save.log` in `%USERPROFILE%\.cache\editkaro\resolve-snapshots`.
- [ ] 🧪 **The quality on the Deliver page.** Run `python run.py resolve <project>`: it prints "The MP4 you export:
  about ... GB at 80 Mb/s for ... min". Click Workspace > Scripts > EditKaro, go to the Deliver page: does it say H.264
  MP4, and does Quality show 80000 Kb/s (the Console also says what Resolve answered)? If Quality shows Automatic, set
  it by hand as before and tell Claude: this Resolve ignores the number.
- [ ] 🧪 **blur twice** (with a short test project): the second `python run.py blur <project>` says "nothing changed"
  in a second. With Resolve holding the blurred copy, it says "close Resolve, then run blur again" and leaves no
  `.tmp.mov` in `resolve\media`.

## The stopwatch and the graphics card (EK-016 phase 1)
- [x] ✅ **On a minute of a real recording (a copy):** `ingest`, `takes`, `cut`, `gestures`, `blur --test`, `qa` and `captions` each
  left their line in `timing.jsonl`, two run side by side too; the same gestures, blur stills and picture
  fingerprints as the code before, to the bit.
- [ ] 👀 **The list:** `python run.py gpu`. Does it name your card, and are the reasons in the last column clear?
- [ ] 🧪 **Your next edit:** when it is done, ask "where did the time go?" (`python run.py timing <project>`). Do the minutes match
  what you remember? This table is what the next phases (more on the card, steps side by side) are measured against.

## The graphics card and steps side by side (EK-016 phases 2 to 4)
- [x] ✅ **On a copy of your last edit, the old and the new code:** the reader, the export, the last checks and the critic took 21 min 42 s before and
  13 min 26 s now (38 % less). The 242 pictures of you, the storyboard's 205, the critic's 395, the 12 black-and-white clips and the Resolve
  timeline came out the same, bit for bit; your hands and face the same in all 7,031 pictures compared.
- [ ] 🧪 **Your next edit from start to end:** ask "where did the time go?" (`python run.py timing <project>`) and compare with the 4 to 5 hours of
  before.
- [ ] 👀 **The laptop while it works:** several things run at once now. Too hot or too loud? Say so: settings `"steps_together": false`.
- [ ] 👀 **A game or Resolve open during an edit:** EditKaro should leave the card alone and only be slower.

## Story order (EK-021)
- [x] ✅ **On a copy of a real 24-minute recording in four parts:** the offer came close to the order made by hand; after the yes every kept word was
  still there; `--undo` gave back exactly the same clips.
- [ ] 🧪 **On your next video recorded in parts:** say "put it in story order" with your request. Is the list in the plan short and clear? Would you
  have chosen the same order?
- [ ] 👀 **The joins, by ear:** after your yes, listen to the places where a later thought starts. Does the voice jump (another day, another room)?
- [ ] 👀 **A video you did not ask it for** keeps your order.

## Make it 10 minutes (EK-027)
- [x] ✅ **On a copy of your last long review (16:17 with its hook):** the list for 12 minutes came to 12:07 with ten parts; for 10 minutes it said
  "11:06 is the honest limit". `--undo` gave back exactly the same cut.
- [x] ✅ **The new joins heard again by the speech model** (the 12-minute version, nine places): the words on both sides came out as they
  should, no clicks. At one of them the voice gets 7 dB louder: the next part is from another recording.
- [ ] 🧪 **On your next long video:** say "make it 10 minutes" in the first message. Is the list short and clear? Would you have let the
  same parts go? "Keep 2 and 5" is all you need to say.
- [ ] 👀 **The page** (`python run.py shorten <project> --open`): tick and untick; the length at the bottom changes as you do.
- [ ] 🧪 **In Resolve:** one click gives "v0", "v1 my edit" (open) and "full version - only the mistakes out". Tried only on a stand-in, not in
  the real Resolve yet.
- [ ] 👀 **The new joins, by ear:** does the talk go on as if nothing was there?

## Try the sample (EK-026)
- [ ] 👀 **The voice, by ear:** `D:/EditKaro/sample-for-your-yes/`, the three voice files. A computer speaks, and no computer can say whether it sounds
  right to you. EditKaro's own speech model understood every line of it, that is all that was measured.
- [ ] 👀 **The recording, its finished edit, and the table of sources and licences** in the same folder. The files come into EditKaro only after your yes.
- [ ] 🧪 **"Try the sample"** in a new session: is the edit there in a few minutes, and does Claude say what a drawing can't show?
- [ ] 🧪 **The same in DaVinci Resolve:** one click, the pictures on V2 over the words they belong to. Not opened for this test.
- [ ] 🧪 **On another computer, without an NVIDIA card:** how long does it take there? On your computer's processor: see the changelog.
- [ ] 👀 **The Code tab guide** ([code-tab.md](code-tab.md)) with somebody who has never seen EditKaro: where do they stop?

## After your review of 25 December 2026
- [x] ✅ **The better blur model on another computer:** asked first, fetched only after a yes, a wrong or missing file thrown away, today's model meanwhile
  (tests, and once with the real 109 MB from a folder). **Not yet from the real page:** its files must be put on EditKaro's release page first.
- [x] ✅ **The storyboard's two boxes** and "No proof here": clicked in a real browser, sent, and the card was gone from the plan.
- [ ] 👀 **On your next full edit:** do you see at once where your feedback goes, on a green card too?

## Four fixes from your review (EK-031)
- [x] ✅ **A blocked proof page:** made-up facts whose first page refuses: the next page was taken, and when none worked all were named (tests, with a
  real browser on made-up pages).
- [x] ✅ **A proof page in a vertical video:** the same pages before and now; the marked words at least as large as the captions.
- [x] ✅ **The titles a person understands,** on a copy of your library: 1,091 clips on no shelf before, 402 after (one of them with a moment you can use);
  nothing lost, and the way back brought everything back.
- [x] ✅ **Your watch in the blur:** two short pieces blurred for real, with and without the step, compared picture by picture.
- [ ] 👀 **Look** at `D:/EditKaro/review-26-dec/2-four-fixes/` (its README.txt says what is what). In the slow clip: does the watch flicker?
- [ ] 🧪 **Your next video with facts:** paste a paid article's link at a green card. Are you told at once, and is a link you try twice recognised?
- [ ] 🧪 **After your next video,** when `final` says that new clips wait: say "sort my library" and look at a branch you know with `library --tree`.
- [ ] 👀 **Your next blurred video:** is your watch whole wherever your hand is raised? A whole video was not blurred with the new step.

## The blur only when you say yes (EK-022 phase 1)
- [x] ✅ **On two 50-second copies of your last edit:** the parts under full-screen clips stayed as recorded, your clips stayed whole, and the
  copy had exactly as many pictures as the recording. 35 pictures compared, at every edge between a blurred and a sharp part: all of them the right
  one. The minutes: 4 min 50 s said, 4 min 28 s taken; 3 min 53 s said, 4 min 12 s taken. A whole video was not blurred for this test.
- [ ] 👀 **The question, on your next full edit:** after "approved" and before Resolve opens, do you get one BEFORE and one AFTER picture, the minutes, and
  one question? Is anything of your hair, hands or body blurred in the AFTER? (The better model is switched on on your computer since phase 2.)
- [x] ✅ **Phase 2, the better model, on a 2:57 copy of your last edit** (two recordings, 48 parts): 9 min 1 s said, 9 min 17 s taken; every
  picture there (10,648, no drift; 7 of them one picture off, where the phone's clock is uneven); looked at by eye at 18 moments spread over it: hair, hands, ears and shirt whole.
- [x] ✅ **You leave the picture and come back** (a made-up clip from your own pictures): nothing of the empty room is kept, you are whole
  again a tenth of a second after you come in.
- [x] ✅ **When the better model can't:** the card full, the card stopping in the middle, its files missing, a vertical recording: today's model did it
  each time and one line said why. The next run made only those parts again. (Full and stopping were made up for the test.)
- [ ] 👀 **Compare the pictures** in `D:/EditKaro/tools/blur-question/`: `1-` and `2-` are the way before, `3-` and `4-` the same two moments
  now. Look at your forearm in `3-EDGE.jpg` and your hair in `4-EDGE.jpg`.
- [ ] 🧪 **With DaVinci Resolve open while it blurs:** not tried. It needs room on the graphics card; when there is none, today's model does it
  and one line says so.
- [ ] 🧪 **After a yes, in Resolve:** your clips in one piece on V1, the room blurred wherever you are on screen, your lips with your voice. Take one
  full-screen clip away: the room under it is sharp. That is meant.
- [ ] 🧪 **"Blur it, but not the scene where ...":** is that scene sharp from its start to its end?
- [ ] 🧪 **Could the blur be added after you edited by hand?** Not tried, because it needs Resolve open. Until it is: **decide before you edit
  by hand.** The test, on a copy (never on your real project):
  1. Tell Claude: "make the black-and-white copy for the Resolve test". It makes a full-length grey copy of your shortest recording
     of a finished edit (the normal blurred copy holds only the parts the edit uses, so it can't stand in for the whole recording).
  2. In Resolve's Project Manager, right-click that project, **Duplicate**, and open the copy.
  3. Move one cut and change one zoom on V1 on a clip from that recording, so you can see whether they stay.
  4. In the media pool, right-click that recording, **Replace Selected Clip**, and choose the grey copy. (A script does the same with
     `ReplaceClip`.)
  5. Look: every clip of that recording should be black and white. Is your cut still where you put it, is the zoom there, do your lips
     fit your voice at the start, in the middle and at the end?
  6. Tell Claude what you saw, and delete the project copy. If everything stayed, EditKaro can get a second button, "add blur".
- [ ] 🧪 **After a no:** try the line Claude gives you in your free Resolve: a Power Window around you, tracked, and "Defocus Background" on the
  same node. It comes from Resolve's manual; nobody has tried it in the free version yet.

## Proof cards and real pages (EK-025)
- [x] ✅ **A made-up review with four facts, from the storyboard to the clips:** two real pages found, marked and placed; one number that
  differed from the source's, told before anything was made; one site that refuses, told, nothing shown. Four pages took 27 seconds.
- [x] ✅ **By eye:** an encyclopedia, a space agency, a government PDF, a made-up photo of a form, wide and vertical.
- [ ] 👀 **The samples** in `D:/EditKaro/review-25-dec/4-proof-cards/`: is the text readable, is the speed right, is the marker the way you like it?
- [ ] 🧪 **Your next video with facts in it:** does the storyboard before B-roll have green cards at the right facts, and none at an opinion?
  Too many or too few? (About one a minute.)
- [ ] 🧪 **Paste a link at one green card and a PDF's path at another** (right-click the file, "Copy as path"), press the button, and say "go ahead".
  Are both in the final storyboard, with the right line marked?
- [ ] 👀 **The names behind the pages:** where you left the box empty, is the page EditKaro found a source you trust?
- [ ] 🧪 **In Resolve:** the page clips on V2, nothing on top of them, and the sources in `credits.md`.

## A live stream becomes a YouTube video (EK-030)
- [x] ✅ **Your own stream of 20 December (2 h 34 min), from start to end:** fetched, its words written down, read by six helpers, 104 scenes, a
  list of 15 with one story ("We Only Had to Pick Up One Bag"), cut to 10:34, your face large at six moments, saved as a video.
  The list was approved by Claude for this test, because you were away.
- [x] ✅ **Against a professional:** on a stream whose edited video exists, 79 % of what EditKaro chose the editor had used too (by chance it
  would be 24 %), the same story and the same ending. Only words and sound were compared, not the pictures.
- [ ] 👀 **The draft and its list:** `D:/EditKaro/review-26-dec/1-stream-to-video/`. Would you have chosen the same scenes? Is it funny? Do you miss one?
- [ ] 👀 **How your face gets large:** the three short clips there (glide, jump, creep). Too fast, too slow, too large? One word changes it.
- [ ] 🧪 **Your next stream:** "edit this stream, 10 minutes: <link>". The first message says how long it takes (about 40 to 60 minutes for a stream of
  2.5 hours). Tick the scenes on the page.
- [x] ✅ **Two listens (EK-034), tried on a copy of the same stream:** the words of a stream of 2 h 34 min in 33 minutes instead of 1 h 44 min. All 13 scenes
  of your first video were found again, and the ten strongest too. Two small jokes were missed.
- [ ] 👀 **Captions of a video from a stream:** its words were heard twice. Is every line right, at the first and last second of a scene too?
- [ ] 👀 **The storyboard of a gaming video:** the green "Make it large" button at a small smile.
- [ ] 🧪 **In Resolve:** a moved picture is one clip on V2 ("F01 your face large (glide)"). Delete it, and the normal picture is back. Not opened for this
  test.

## Another video from the same stream (EK-046)
- [x] ✅ **Your first videos stay the same:** for your eight streams, what the helper that chooses reads is letter for letter what it was, and every scene of your eight lists is still ticked.
- [x] ✅ **Your eight streams, looked at again:** each of them holds one video. Five had no second idea at all, three had one that the judge turned down.
- [x] ✅ **It can say yes:** a made-up stream with two stories got two videos, with one scene in both. Each became a project of its own; neither was edited, there is no recording behind it.
- [ ] 👀 **The page about your eight streams:** `D:/EditKaro/review-29-dec/more-videos.html`: the next best idea of each one, and why it is no second video. Do you miss one?
- [ ] 🧪 **A stream with two stories:** the first one that really gives you two videos. Would you have made the second one too?

## The fun in a gaming video (EK-040)
- [x] ✅ **The rules,** on made-up videos: never over your words, 4 seconds between two, the same one once, the length and place of every freeze, meme and black
  cut, and the captions, the chapters and the Resolve file still on time after a stop.
- [ ] 👀 **Is it funny?** Every meme, joke, freeze and sound has a row on the storyboard (U1, U2 ...). Which one would you never use? Say "never use this meme again".
- [ ] 👀 **Too much, or too little?** The most it may use is a little more than edited gaming videos do, because you want them as funny as they can be.
- [ ] 🧪 **In Resolve:** a meme that fills the picture, a freeze and a black cut are clips on V1, between two pieces of the game: delete one with
  Shift+Delete, and the gap closes. Jokes, words and emojis are clips on V6.
- [ ] 👀 **YouTube's claims:** many memes are short pieces of films. `polish/fun-credits.md` says where each one is from.

## Autopilot (EK-042)
- [x] ✅ **The rules,** on made-up videos: a question becomes a written decision, a yes it gave itself is never stored as yours, the video is refused while a check is missing or older than the edit.
- [ ] 🧪 **A stream from the link to the finished video,** without one question: the proof video is the first. Was there a question after all?
- [ ] 🧪 **One of your raw videos with the word "autopilot".** Which of its decisions would you have made another way? Say it: that is how it gets better.
- [ ] 👀 **The message at the end:** does it say what you want to know, and is it short enough?

## The watch page (EK-044)
- [x] ✅ **The page in a real browser** (with no window): the player's keys, the places, the storyboard's cards, one button for all notes, what you typed is still there after a reload, the file without the program.
- [x] ✅ **Your eight stream videos** stand on it, every card plays from its place in the finished video.
- [ ] 👀 **Send one real note** while Claude waits: does it start by itself, and does the new video come back with your point in green?
- [ ] 👀 **Send one with no Claude waiting:** does Claude open where you use it (VS Code), with your words in the box? If it opens in the wrong place: settings `"claude_app"`.

## What your viewers did (SH-004)
- [x] ✅ **Your nine long videos on YouTube** are in the list. The eight stream videos are matched to their projects by their length alone (within 0.02 s), and each says "too few to tell" (31 Dec 2026: 0 to 62 plays).
- [x] ✅ **Made-up viewers, counted one by one** (1,200, 5,000 and 30,000 of them, 40 videos each): where nothing happens, less than one false alarm in five videos.
- [ ] 👀 **The first video with 1,000 plays:** does what stands under "They went back to" and "They left here" make sense to you when you click the times?
- [ ] 👀 **Three such videos:** is the first rule it offers one you would say yes to?

## A video made to entertain (EK-041)
- [x] ✅ **The rules,** on made-up videos: a joke without a sound is refused, two things at once too, music ends with its moment, a comment nobody wrote is refused, a walkthrough is edited as before.
- [x] ✅ **The looks and the music** on a copy of one of your stream videos: your colours stay, the music lies 11 to 15 dB under your voice on average and comes up in your pauses.
- [ ] 👀 **The library's page:** `python run.py library --memes --open`. Which ones would you never use? "Never use this meme again", with its name.
- [ ] 👀 **The music:** loud enough, too loud, the wrong mood? Say it with the time.
- [x] ✅ **Texts that move (EK-043):** each of the twelve comes in, rests in its place and leaves; none leaves the picture; a text without a movement is drawn exactly as before.
- [ ] 👀 **The sample film of the moving texts:** which ones do you like, which would you never use? Say it with the name on the picture ("never swing").
- [ ] 👀 **"Look at this before you upload"** on top of the storyboard of your next stream video: does it name the places you would want to look at, and not too many?
- [ ] 👀 **One video in the new way** beside its old version: is it funnier, or only louder?
- [ ] 🧪 **Your chat:** the saved chat of your old streams is nearly empty. Switch "live chat replay" on in YouTube's stream settings, then comments can be shown from the next stream on.

## The gaming library comes with the first gaming video (EK-049)
- [x] ✅ **An empty library, a talking video:** nothing was fetched. **Then a gaming one:** the first set started by itself, after 53 minutes 140 of 150 were there (131 right), after two more goes with stricter checks 144 (143 right), and 10 that are popular now (105 MB).
- [x] ✅ **Away and back:** "remove the gaming library" showed the size, deleted only after a yes, and the next gaming video brought the files back.
- [x] ✅ **Your own library** has the same 644 things and the same files as before.
- [ ] 🧪 **On another computer** (or in a fresh copy): is the first gaming video there as fast as before, and which meme of the first set is not funny to you?

## Humour that stays current (EK-045)
- [x] ✅ **The weekly look,** with your ten channels: 26 new videos, about 3,600 comments and the sounds played most, read in about half an hour beside everything else; no viewer's name is kept.
- [x] ✅ **The first real list** (29 December): 27 things, 17 of them for the editor, 1 old by now, 9 wait because nobody said how they are used (or because of what the line was about). One was refused: seen in one place only.
- [x] ✅ **Switched off** (`"fun_now": false`), and for every video that isn't made to entertain, the editor's input is the one of before, letter by letter.
- [ ] 👀 **The list with your own eyes:** "show me the trends" (`python run.py fun --now`). Is one in it that nobody says any more? Is one missing that everybody says?
- [ ] 🧪 **Your next stream video:** the storyboard says at each trend why it fits there. Does it fit?
- [x] ✅ **Three ideas and a judge,** with a copy of one of your finished videos: 18 moments, 54 ideas. It kept both jokes you had praised by name and the seven others of your video, and refused all nine moments that had only weak ideas (made weak on purpose, so an easy test). Switched off, everything is as before, letter by letter.
- [x] ✅ **What viewers watch again,** read for real: 57 gaming videos of other people asked, 39 have a curve, 34 can be read, 15 of them new that night. The rule was written down before the new ones came. Clear so far: one thing, a meme that fills the picture.
- [x] ✅ **Switched off or nothing clear** (`"fun_replays": false`): the editor's input of nine of your stream videos is the one of before, letter by letter. With today's numbers it is one line longer.
- [ ] 👀 **The numbers with your own eyes:** `python run.py fun --replays`. Does it fit what you feel when you watch such videos?
- [ ] 👀 **The jokes you praised so far:** `python run.py fun --loved`. There are two, both from 27 December. Is one missing?
- [x] ✅ **More music:** 186 pieces instead of 59, by eleven makers instead of one, each with its page, its licence and its maker's line. Each one plays, is no copy of another one, comes out as loud as the old ones, and a model listened to it.
- [ ] 👀 **The new music with your own ears:** "show me the music" (`python run.py library --memes --open`, then "Music"). Nobody has heard it yet. One you don't like: "never use <its name> again".
- [ ] 👀 **Which joke is funnier?** Open the page `jokes-old-or-new.html`: moments of your videos, each twice, with two different jokes. Choose with the arrow keys, then "Send to Claude". It tells you whether the new way of writing jokes won; if not, it is changed again.
- [ ] 🧪 **On the watch page:** write "very good" or "not funny" at a written joke. Does Claude tell you that it was kept, and rightly?

## Two recordings at once (EK-029)
- [x] ✅ **Lined up from start to end,** with recordings EditKaro made itself: a tutorial of 1:32 (the sample and a drawn screen; the video is 53
  seconds) and a podcast of 5:20 (a free talk cut into two cameras, one started 6.3 seconds later and ran 0.02 % fast; the video is 4:51). Both are
  exactly in time at the start, in the middle and at the end.
- [x] ✅ **Refused, never guessed:** the screen of another moment, a screen without sound, and another conversation of the same two
  people with the same microphone. After "0:10 is 0:14.2" the silent screen was lined up.
- [x] ✅ **Who talks,** one microphone for two people: EditKaro asked once ("Who talks at 2:15?"); after the answer 99 % and 100 % of the moments
  written down by hand were right.
- [ ] 👀 **The samples** in `D:/EditKaro/review-26-dec/3-tutorial-and-podcast/`: are the views calm enough, is your corner the right size, is the closer
  picture close enough?
- [ ] 🧪 **Your own tutorial:** your camera and your screen of the same few minutes ("these two belong together: ..."). Let the screen
  recorder record your microphone, clap once at the start. Do your lips fit your voice at the start and at the end? Is anything
  private still readable?
- [ ] 🧪 **Your own podcast:** two cameras, best with a microphone each. Is it the right person when somebody talks?
- [x] ✅ **In several files (EK-036),** made by EditKaro itself: the sample cut into two camera files and three screen files, another loudness and a clock
  0.02 % off: every file in time within 4 thousandths of a second at its start and end. One and three pauses on either side: found within a picture.
- [ ] 🧪 **Your own in several files:** two camera files and two or three screen files ("these belong together: ... and ..."), or pause the screen recorder
  once. Is everything in time after each change of file and after the pause? Is anything missing that you said?
- [ ] 🧪 **In Resolve:** the second recording on V2, right above your camera. Select a switched-off clip and press **D**: is it seen, in time and in its
  corner? Is the closer picture in the right place? (Checked by reading and by tests only: Resolve was not opened.)

## Documentaries: your voice, and the pictures tell the story (EK-032)
- [x] ✅ **From start to end with a made-up voice of 60 seconds:** cut, plan, storyboard before B-roll, pictures, a map, polish, critic, export, a saved
  video. Every second had a picture, and the quality check found nothing to fix. (A made-up voice is a hum, no words: the words were written by hand.)
- [x] ✅ **Old pictures, live:** ten places about old Indian stories, a fitting picture for all ten, each with its year and its licence.
- [x] ✅ **Maps:** the Ottoman Empire over five years, India's places wide and vertical, an old kingdom in Sri Lanka. A way without a source and a place without
  a sentence were refused, with the reason.
- [x] ✅ **India's outline:** all of Jammu and Kashmir, Ladakh and Arunachal Pradesh inside, checked before every map of today. Another outline is refused.
- [x] ✅ **Your other videos:** a normal video with a face went through the old and the new EditKaro, from the cut to Resolve: the same edit, every picture the same.
- [ ] 👀 **India's outline with your own eyes,** once: the first map of today, next to the Survey of India's map (https://surveyofindia.gov.in).
- [ ] 🧪 **Your first documentary:** "make a documentary from this voice: <file>". Do the pictures change at the right words? Is a picture ever on for too long?
- [ ] 👀 **The date cards and the line of days:** often enough, too often, readable on a phone?
- [ ] 👀 **The credits** in the video's description: one line for each picture that needs one, and the maps' line.
- [ ] 🧪 **In Resolve:** the pictures on V2 above a plain dark clip on V1, your voice on A1. Not opened for this test.

## Words that were hard to hear (EK-033)
- [x] ✅ **The list for your stream's 10-minute video** (a copy): 17 of 100 words were hard to hear, in three clear recordings of yours 2 to 4 (those get
  no list). 31 doubtful places became 8 questions; 8 more are lines the game writes on the screen itself, so nobody asks you.
- [x] ✅ **An answer goes everywhere** (a made-up video): captions, transcript, words on screen, joke texts, plans, title and YouTube texts. It stays
  when the words are written down again. No answer changes nothing.
- [x] ✅ **The page,** clicked through in a real browser: play, write, Enter, "Not me", close and open again, Send. It opens only with its own link, plays only its
  own sounds, and fits a phone.
- [x] ✅ **A second video from the same stream** (a copy of yours): the 8 moments answered in the first one were not asked again.
- [ ] 👀 **Are they the right words?** Say "ask me the unclear words" on your next stream video. Of the 8 rows, how many were really wrong?
  (At least 6 is the aim.) Is the line long enough to know what you said?
- [ ] 🧪 **The next video of the same game:** is a name you corrected right by itself, and were you told? Is any word changed that was right?
- [ ] 🧪 **"Not me":** press it where a character of the game talks. Is the line gone from the captions, and are your own lines still there?

## Three modes: basic, standard, advanced (EK-048)
- [x] ✅ **Advanced is what EditKaro did before:** on copies of a finished film review and a finished stream video, the code before and the code now read the same thing, letter by letter, without a mode and
  in advanced mode: the planner's page, the page for the jokes and music, the rounds of repairs, the checks autopilot asks for.
- [x] ✅ **What each mode switches,** on the same two copies: `python run.py mode <project>` shows it. Nothing was edited for this test.
- [ ] 🧪 **A video in basic mode:** "edit the whole video in basic mode: (path)". Is the first message clear about what is left out? Does the video still look good enough to upload?
- [ ] 🧪 **A video in standard mode:** do you miss anything you had before?
- [ ] 🧪 **"Go on in basic mode"** in the middle of an edit: is everything that was done still there, and does only the rest get smaller?
- [ ] 👀 **How much each mode uses:** `/usage` before and after a video. (Measured numbers come with the next part of this task.)

## Your own voice (EK-047, first part)
- [x] ✅ **From a recording to a voice, start to end,** with a made-up recording: the ready voice read the lines, with a fumble, a line said twice, one left out, and free talk in a noisy room. Ten of ten lines found, the missing one named; that line alone in
  a second recording was enough. The sample, the yes, three new lines, "forget my voice" (its sounds in another folder went too, the recordings stayed).
- [x] ✅ **Permission:** without line 0 nothing is copied. With line 0 by another voice nothing is copied. Lines of a second voice are left out and named.
- [x] ✅ **The ready voice Jahnavi:** 15 lines in Hinglish and 12 in English, every word heard as written. A whole recording in English went through as well.
- [ ] 🧪 **Your recording:** read [your-voice.md](your-voice.md) into your phone (about five minutes, no other help) and say "make my voice: (path)". Was the page clear? Were all lines found?
- [ ] 👀 **The sample: is that you?** Three sentences in three feelings. Does the excited one sound excited, the serious one serious?
- [ ] 👀 **Against the copy in the demo video:** the same sentence twice, nobody says which is which. Which one is more you?
- [ ] 👀 **"How you talk"** (`output/my-voice/how-you-talk.md`): is that how you talk? Which word is wrong?
- [ ] 👀 **Jahnavi through EditKaro:** does she sound as she did when you chose her?
- [ ] 🧪 **A computer without the voice model:** `python run.py myvoice --get-model`, then with `--agree`. The code of the model was really fetched and checked; the two large parts (the programs and the model, about 10 GB) were not, because this computer has them already.
