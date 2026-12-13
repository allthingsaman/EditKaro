# Plan: an editor that understands (13 December 2026)

A plan only. Nothing here is built yet; nothing in the code, settings or workflow was changed for it. We discuss it,
change it, and build only after your yes.

**Where it stands (13 December 2026):** your three decisions are in ("Your decisions", near the end), and the wording
("How you talk to EditKaro", the last section): you chose (b), "edit this video" asks which edit first. **Phase 1 is
built (1.3.0):** the reader, the plan before the edit, the funny-moments rules, and sounds timed as ClipKaro times
them. **Phase 2 is built (1.4.0):** the critic before you (`critic`, the `editkaro-critic` helper, the repair loop,
its list on the storyboard). **Phase 3 is built (1.5.0):** the researcher (`broll --research`, the
`editkaro-broll-researcher` helper, the subjects' pools, the source maps, Gemini by link with your key, the judges
choosing a subject's places together). Phase 4 is built as 1.6.0 (your face and hands: code watches your hands 10
times a second and your face 5; on doom-team it found your heart, the salute, both hands on your chest, two thumbs ups
and your biggest grin, with nothing false). Next: phase 5, the test.

**The goal, in your words:** give the same demo video (doom-team) to a new Claude window that knows only EditKaro, and
get an edit about as good as the one we finished after seven rounds: the hook found and put first, the vibe read right,
clips that fit both the line and the mood, effects where your hands and face call for them, and mistakes caught before
you see it.

---

## The short version

1. **EditKaro gets eyes on your own recording**, not only on B-roll. Today Claude reads your words and never sees you.
   New: one picture per line of what you say (your face and hands at the moment that matters), plus marks code
   measures for free: a laugh, a big smile, a heart with your hands, a raised voice, a long pause. Claude reads these
   next to the words.
2. **A reader marks every line** (a joke, the punchline, a scene you describe, someone you introduce, a sincere
   moment ...) and **a short plan goes to you before the real work**: what I understood, how I'll edit it, where I'll
   look for clips, what I'm unsure about, and one or two simple questions. You approve or correct it in a minute.
3. **A researcher works like you do**: for each character it first thinks about their filmography (WandaVision first,
   then Infinity War ...), decides what you need (lots of variety or one exact scene), then searches in your order:
   official, fan edits and scene packs, GIFs, pictures. It looks through every source it finds and writes a map of
   it ("0:42 Wanda and Vision laughing on a sofa, cute, close-up"), kept for every later video.
4. **Gemini for B-roll from the internet** (your decision): it watches a YouTube video by its link, with sound,
   without downloading it, and lists what happens when; other internet clips (a fan edit from X or a page) are sent
   to it as a file. That makes the researcher much faster on long fan edits. It costs fractions of a cent per video.
   **Your own recordings are never sent to it.**
5. **A critic watches the edit before you do**: it looks at pictures of the finished edit at every change (the clip,
   the text and the zoom exactly as they will look), with the line under each picture, and lists what's wrong: a grim
   clip under a joke, the wrong character, text over your face, a clip much shorter than its explanation, your face
   gone too long. Fixes are made and checked again (2 rounds at most), and only then does it come to you.
6. **Order of building**: the plan before the edit (with the reader and the line pictures) → the critic → the
   researcher (with Gemini if you want it) → face expressions and hand gestures → the test: doom-team in a new
   window, compared beat by beat with your accepted edit.

---

## Deliverable 1: what EditKaro does today (from the code)

**How it runs.** Claude Code is the editor that decides; Python (`python run.py <step>`) does the work. Every step
reads and writes plain files in `output/<project>/`. Claude reads short text files and picture sheets and writes its
decisions as small JSON files; code turns them into the edit. Skills (`edit-video`, `storyboard`, `broll`, `polish`,
`studio`) say the order; helper agents with their own instructions do one job each, many at once (the take decider,
the B-roll planner, the asset judge, the style analyst).

**The steps of a full edit today:**

| Step | What happens | Who |
|---|---|---|
| ingest | file checks, the words with their times (Hinglish model on the graphics card), sound events (claps, coughs, **laughter**, music: YAMNet) | code |
| takes, cut | repeated lines grouped; Claude keeps the last good take; the clean cut, `review.md` | code + Claude |
| directions and openings | 3 directions (how the edit feels) and 3 openings (as recorded, a later start, a cold open); **you pick** | Claude + you |
| blur | is the room busy? the background blurred (on the graphics card) | code |
| B-roll plan | where clips go, what they show (exact scene or mood), the face check (out of frame, turned away, blurred) | planner helpers |
| search | YouTube (yt-dlp), your links, Wikimedia, TMDB, stock, your meme folder; 1.2.0: fan edits, GIPHY GIFs, quality | code |
| finding the moment | each source cut into shots; each shot scored against words ("a woman in red smiling") by a picture-and-text model (SigLIP 2) | code |
| judging | Claude looks at picture sheets of the best candidates (and, 1.2.0, every shot of a trailer) and picks | judge helpers |
| place, polish | clips on V2 at full quality; zooms, text, sounds, music, effects, logo | code + Claude |
| storyboard | a still of every change (the planned picture: your frame, the zoom, the clip, the text, the logo); **you approve** | code + you |
| export, qa, resolve | Resolve files and the one-click button; technical checks (cuts inside words, clicks, loudness, black frames) | code |

**What Claude can see today:**
- B-roll candidates and whole trailers, as picture sheets (the judge).
- Vlogs, tutorials, games and documentaries, as sheets of a picture every 10 s (`look`). Talking heads are left out
  on purpose: "a talking head looks the same all through: its words are enough". **That is the assumption to change.**
- The storyboard's stills, for you (Claude doesn't review them itself).

**What code measures today, without Claude:** shots, picture-to-words similarity, text on screen, faces and whether
they look good (not their expression), laughter in the sound, loudness, picture quality (1.2.0).

**The gaps behind each miss in your doom-team edit:**

| What a new window would miss | Why, in the code |
|---|---|
| hearts where your hands make a heart; zooms on your smirk | nothing looks at your face or hands for meaning |
| the joke vs the sincere line | the whole video's mood is one line ("Cheeky parody"); lines carry no mark |
| the best fan edits you found | the search is keywords plus picture-word scores; it doesn't plan sources from a filmography, and looks inside one source at a time |
| the mistakes you caught in rounds 2-7 | nobody reviews the finished edit before you; `qa` checks only technical things |
| the ring and the wall of photos | the rules say "only when he asks" |

---

## Deliverable 2: what ClipKaro already solved (from its code)

| ClipKaro file | What it does | Reuse in EditKaro |
|---|---|---|
| `watch.py` | overview sheets: a picture every 10 s, 21 a sheet (7 x 3), 320 x 180 each, the time on each; a red border where the sound jumps (8 dB over the minute around it, the loudest 15 %); the reaction word ("yah kya", "bhaag") on the picture; then close-ups (21 pictures, one a second, mostly before a spot) and 4-a-second sheets for the exact frame. Measured: **about 1,550 Claude tokens a sheet** | the sheet layout, the borders and labels, the close-up idea; its fixed 10 s step is made for gameplay |
| `reactions.py` | the expression on each face: YuNet finds the face (EditKaro has it), a 16 MB expression model (HSEmotion, Apache 2.0, runs with onnxruntime, which EditKaro has) reads happiness and surprise 3 times a second; a strong laugh = happiness 0.95 or more for several readings in a row (a broad smile reaches 0.9) | almost as is: your smiles, laughs and shocked faces as marks on the lines |
| `sound.py` | laughter, applause, music (YAMNet), two people at once; marks like "[laughter ~2 s]" put inside the text the critic reads | EditKaro already has the laughter part; the marker style is the thing to copy |
| `critic.py` | a **blind critic**: 3 runs, each with the clips in another random order and neutral labels; it never sees the reader's reasons or scores (they pull an AI judge's opinion); hard facts from code shown as facts; pass/fail gates and scores, merged by code | the pattern for EditKaro's critic (deliverable 8) |
| `frames.py` | sheets with coloured borders and a dot where the words point at something ("dekho", "itna bada", "look at this") | the "pointing words" list: where you show something, the picture matters |
| `hookfirst.py` | a clip may open on its hook; the jump back gets a flash and a whoosh; honesty judges check that the meaning didn't change | EditKaro has the cold open and the TV beep; the honesty check is worth copying for reordered openings |

**Is a fixed-interval sheet enough for EditKaro? No, for two different reasons:**
- **B-roll sources** (trailers, fan edits) cut every 0.5-2 s: a picture every 10 s misses most shots. EditKaro's
  shot-based sampling (a picture per shot, more in long shots: built in 1.2.0) is the right one here.
- **Your own recording** changes little from second to second, but what matters is tied to **your lines and your
  moments**, not to the clock: one picture per line, taken where it counts (the stressed word, or the strongest smile
  or gesture inside the line), plus extra pictures where code measures something (a laugh, a gesture, a jump in
  loudness), plus one every 20 s as a safety net. Pictures that look the same as the one before are dropped.

That "adaptive" sampling is the improvement: **shots for sources, lines and moments for your recording, the clock only
as a safety net.** Long videos are split into parts (as the take decider already does), each part its own sheets.

---

## Deliverable 3: how EditKaro will see a video

**One limit first, honestly:** AI models (Claude, and Gemini too) are built not to name a real person from their face
alone. So "is this Wanda?" is answered from **where the footage comes from** (a Wanda fan edit, the WandaVision
trailer), **what it shows** (the red costume, the 1950s sitcom set, Vision beside her) and the title, never from the
face by itself. Unsure means "sure": false, as today.

**The options compared:**

| | Claude reads picture sheets (today) | Gemini watches the video | A small vision model on your laptop |
|---|---|---|---|
| What it sees | 20-80 chosen pictures per sheet | the whole video at 1 picture a second (can be set up to 24), **with the sound** | single pictures |
| Motion and sound | no (pictures only) | yes | no |
| Fast trailer cuts | yes, when sheets are made per shot | can miss them (Google's own page says so) | per picture |
| Timestamps | exact (each picture is labelled) | "MM:SS", about right; to be checked | exact |
| Cost | about 1,550 Claude tokens a sheet, from your Claude plan | a 3-minute YouTube video at low detail is about 18,000 tokens: about $0.002 (Gemini 2.5 Flash-Lite) to $0.014 (Gemini 3.8 Flash; $0.027 from 1 Jan 2027). By YouTube link: in preview and free of charge; free tier up to 8 hours of YouTube a day | free |
| Privacy | stays with Claude, as today | free tier: Google may use what you send to improve its products; paid tier: no | stays on the laptop |
| Hardware | none | none | your 4 GB graphics card, shared with transcription and the blur (one heavy job at a time) |
| Quality of understanding | very good (it's Claude) | very good, and it hears tone of voice | weak to fair (2-4 B parameter models: they caption a picture, they don't judge an edit) |
| Work to add | small (sheets exist) | medium (a key, a small client, checking its timestamps) | medium-large (a 2-4 GB download, testing which one works on 4 GB) |

**Recommendation: three layers, cheapest first.**
1. **Signals, always, free, on the laptop:** shots; picture-word scores for moods ("smiling", "laughing", "crying",
   "fighting", "close-up", "red carpet", "behind the scenes") with the SigLIP model EditKaro already has; faces and
   expressions (ClipKaro's model); hands (a hand-landmark model, deliverable 5); laughter and loudness. These don't
   decide anything: they choose **which pictures Claude looks at** and become marks next to the words.
2. **Claude's eyes, always:** adaptive sheets, read by Claude helpers for every decision that needs judgement.
3. **Gemini, with your key, for B-roll from the internet only** (your decision): for long sources (a 10-minute fan
   compilation, a scene upload, an interview), it watches a YouTube video by its link (public videos only) and returns
   a list of moments with times and descriptions; a clip from elsewhere (X, a page) is sent to it as a file. EditKaro
   then cuts a small sheet around each moment it names and Claude confirms the frame. **Your own recordings are never
   sent to Gemini**, also when you start an edit from a link to your video. On the free tier Google may use what it is
   sent to improve its products: that is only public internet footage. No key, or `"gemini": false`: everything
   works as without it, by Claude's sheets alone.

A small local vision model is left for later: SigLIP already does the cheap filtering, and the small models aren't
good enough to replace Claude's judgement. If Claude usage ever becomes the problem, we test one (Qwen3-VL 2B or
Moondream 2 fit 4 GB) on 50 of your frames against Claude's answers first.

---

## Deliverable 4: the researcher (how it searches like you)

**One researcher per subject, not per clip.** Wanda appears in 8 places of doom-team; one researcher for Wanda plans
all 8, so the clips vary and none repeats.

**Its steps:**

1. **Who and what.** From the B-roll plan: each character with the actor (`"Wanda Maximoff (Elizabeth Olsen)"`), each
   film or show, each real person; for each, where they appear in the video, how many seconds, and what each moment
   needs: an **exact scene** ("Wanda kills Professor X") or **a mood** ("Wanda being cute, the video is playful").
2. **The filmography and a source plan** (your first step: "which movie gives the best Wanda clips"): from Claude's
   own knowledge, TMDB's list of a person's films and shows (EditKaro already has the TMDB key slot), and a web search
   for anything newer than Claude's knowledge (a new trailer). It writes, for example:
   - Wanda as a character: 1 WandaVision (most variety: every sitcom era, outfits, cute moments with Vision),
     2 Infinity War (Wanda and Vision, the fight), 3 Multiverse of Madness (dark: only for the exact scenes you
     describe), 4 Age of Ultron.
   - Elizabeth Olsen as herself: interviews, behind the scenes, red carpets, laughing on set.
   - Which of these fit the mood: WandaVision and behind-the-scenes for a playful video; Multiverse of Madness for
     the Professor X scene only.
3. **How much it needs decides where it looks:**
   - **lots of variety** (a whole video or many minutes about one character): fan edits and compilations first
     ("Wanda Maximoff MCU fan edit", "WandaVision cute moments edit"): one fan edit holds dozens of scenes, outfits
     and expressions;
   - **one exact scene**: the official clip or trailer, a scene upload ("... scene 4K"), then a GIF of that scene;
   - **someone introduced briefly**: one good mood clip (behind the scenes, an interview laugh).
4. **The search, in your order, without wasting time:** official → fan edits, scene packs, compilations,
   behind-the-scenes → GIFs → pictures. Not a strict ladder: a known great fan edit goes first. It stops early when
   it has enough good material. Where each part comes from:
   - YouTube: yt-dlp search, as today (other creators' reviews and reactions still never);
   - GIFs: GIPHY (built in 1.2.0); and GIF pages a web search finds, downloaded by link (EditKaro already fetches a
     picture or video from a link);
   - pictures: Wikimedia, TMDB, and picture links a web search finds. (Google's image search API takes no new users
     and ends on 1 January 2027; a paid image search, Brave's, is possible later if web search isn't enough.)
   - X: there is no free way to search it (X charges about $0.005 for every post a search returns and has no free
     plan for new developers). So X stays as today: posts you link, or posts the web search finds, downloaded by link.
5. **Looking inside every source, once, kept forever** (the "source map"): code cuts it into shots and scores moods;
   Claude (or Gemini, by link) looks at all of it and writes a map: each stretch with its time, who is in it, what
   happens, the mood (cute, funny, aesthetic, romantic, fight, sad), close or wide, and quality (height, sharp, a
   logo). Maps live in the asset library next to the source: the next video about Wanda starts with them. (In 1.2.0
   the judge already sees every shot of one trailer; this makes it every source, written down.)
6. **Choosing** (today's judge, upgraded to a "selector"): for each place in the edit, the best stretch from the maps:
   the exact scene where you describe one; for a mood, varied stretches (never the same shot twice in a video), the
   right length for your explanation, the cleanest quality.
7. **Telling you what it couldn't find**, with the search links (1.2.0) and what it tried.

**With yt-dlp, as today:** searching is cheap (titles); a source is downloaded once at 360p to look inside; only the
pieces used are downloaded again at full quality. Fan edits are short, so the whole one is fine.

---

## Deliverable 5: reading the mood, line by line

**Two levels.**

**The whole video** (one paragraph in the plan you approve): what it is about, the main joke or point, the mood
(playful, parody, serious, emotional, angry, informative), who it's for, the energy. From: all the words, your title
if you give one, how often you laugh, how fast and loud you talk, a few pictures of your face across the video, and
anything you say about it ("aaj ka video thoda mazedaar hai").

**Every line** gets a mark, with the evidence for it:

| Mark | Example from doom-team | What the edit does with it |
|---|---|---|
| specific scene | "Wanda ne Professor X ko maar diya" | that exact scene, for the whole explanation |
| introduces someone | "first member, Wanda" | a mood clip in the video's mood; her name on screen |
| joke setup / punchline | "beauty bhi honi chahiye" | your face stays; a punch-in on the punchline; a sound or a small picture after the beat, never on top of it |
| sarcasm / cheeky aside | "Thor ki phati hui hai" | your face; a corner picture or a meme, not a full-screen clip |
| sincere / emotional | (a heartfelt line) | your face, no clip, a slower pace |
| explanation | "Mystique koi bhi ban sakti hai" | a clip for the whole explanation, showing what's explained |
| list item | "#3: Clea" | the number on screen |
| hook candidate | the Mystique bit | offered as the opening |
| gesture moment | a heart with your hands | an effect (hearts), no clip over it |

**The evidence, written next to each line by code** (as ClipKaro does for its critic), so the reader judges with more
than the words:
- `[laughter 1.2 s]` (YAMNet, already measured), `[louder +6 dB]`, `[pause 0.8 s before]`, `[fast]`;
- `[big smile]`, `[laughing face]`, `[surprised face]` (ClipKaro's expression model);
- `[hands: heart]`, `[pointing at camera]`, `[hands on chest]`, `[facepalm]` (a hand-landmark model, MediaPipe's,
  Apache 2.0; it gives the 21 points of each hand; a heart is two hands with thumbs and index fingers touching, a
  rule we write and test on your recording, as no ready-made "heart" gesture exists);
- `[looks away]`, `[shows something]` (the face check EditKaro has; ClipKaro's pointing words);
- the picture of that line on the reader's sheet.

**Why not a model that hears sarcasm?** None good enough exists for Hindi and Hinglish (searched: the open ones are
trained on English and other languages; Hindi sarcasm has a dataset, no model). So tone comes from the words, the
laugh, the face and the loudness together. When the marks disagree, the line is marked "unsure" and treated as
neutral: never a wrong guess, and you can correct it in the plan.

**Your preferences** (`CLAUDE.local.md`, `rules.md`) come first, as now.

**Editing knowledge to add first** (one research round, before building): how comedy and parody are cut (cut right
after the punchline, hold the beat for the laugh, speed a reaction up or slow a moment down to exaggerate it, a music
drop before a punchline, a sound effect's timing), how list videos ("my top 6") are paced, and when an editor shows
nothing extra. EditKaro's playbook already has "protect the beat after the punchline"; this round fills the rest
with numbers.

---

## Deliverable 6: the plan you approve before the edit

**When:** after the words, the clean cut and the reading (all cheap: a few minutes), **before** the B-roll search,
the downloads and the polish (the expensive part). It replaces today's "pick a direction, pick an opening" question
with one plain message that covers both.

**What you see** (in the chat; about 15 lines; your words, Hinglish where you used it):

> **What I understood:** a playful parody. You pick six Marvel women for Doctor Doom's team, and the joke is that
> you only pick women. Funniest moments: the Mystique bit (0:42) and "beauty bhi honi chahiye" (1:10).
>
> **How I'll edit it:**
> - Open with the Mystique joke, then the TV beep, then your real start.
> - Your face stays on screen most of the time (about 60 %). When you introduce a heroine: her cute and fun moments,
>   her name on screen. When you describe a scene (Wanda and Professor X, 1:57): that exact scene.
> - Your jokes keep your face, with a zoom on the punchline and a small sound after it.
> - Hearts at 2:10, where you make a heart with your hands.
>
> **Where I'll look for clips:** Wanda: WandaVision fan edits, then Infinity War. Jean Grey: Sophie Turner and
> Famke Janssen scenes, Sadie Sink behind the scenes. (all six listed)
>
> **I'm not sure about:** "Thor ki phati hui hai" (1:35): a joke, or do you want the trailer scene there?

Then **one question, with choices** (the recommendation first): "Does this plan look right?" → *Yes, start editing* /
*Change something* (you type what). Only when something is truly unclear, **at most two more**, in plain words:
- "Should the video feel funny, serious, or emotional?"
- "Show more of you, or more clips?"
- "Funny behind-the-scenes clips, or real movie scenes?"
- "Fast and punchy, or relaxed?"

Never "B-roll density", "visual language" or "narrative hierarchy".

**After your answer:** the plan is saved (`brief.json`); every later step (researcher, planner, selector,
polish, critic) reads it. Your corrections are saved with it; one that sounds like a rule for every video ("never
put clips over my jokes") is offered for your preferences, as today.

**The two later checkpoints stay:** the storyboard before Resolve (now after the critic's fixes), and Resolve
itself.

---

## Deliverable 7: who does what (the helpers)

Seven separate agents would cost a lot and pass information badly between each other. Most "stages" are already
steps of code or of the main conversation. **New: three helper types. Upgraded: two.**

| Stage (your list) | Who does it | New or existing |
|---|---|---|
| 1. Understanding the video | **reader** helpers, one per part of the recording, all at once: the words with the marks and the line pictures → a mark per line, the hook candidates, the gesture moments | **new** (`editkaro-video-reader`) |
| 2. The creative plan | the main conversation (it talks to you): the plan from the readers' notes; your approval | the main Claude, a new step in a skill |
| 3. Research | **researcher** helpers, one per subject, all at once: filmography, source plan, web search, links, then the source maps | **new** (`editkaro-researcher`) |
| 4. Choosing B-roll | the **planner** (where and what: now also reads the plan and the line marks) and the **selector** (which stretch: today's judge, now picking from source maps and checking repeats) | **upgraded** |
| 5. Editing | code: cut, place, polish, export (the main Claude writes the polish plan, as today) | existing |
| 6. Critique | the **critic** helper: blind, fresh, sees the finished pictures and the plan, never the editor's reasons | **new** (`editkaro-critic`) |
| 7. Final review | code's checks (qa, loudness, face share, black frames) + the critic again on what changed + you on the storyboard | existing + the critic |

A small new skill, **`full-edit`**, puts them in order with the checkpoints (the existing skills stay as its parts),
so a new window always follows the same path: understand → plan → **your yes** → research → place → polish → critic →
fix → storyboard → **your yes** → Resolve.

---

## Deliverable 8: the critic (EditKaro reviews its own edit)

**What it looks at:** the edit **as it will look**, not the plan. EditKaro can already draw the finished picture at
any second without rendering (the storyboard's stills: your frame with the zoom, the clip in full or in its box, the
text, the logo, the blur). New:
- a **review sheet** per stretch: a picture at every change and one every few seconds between, each with its time
  and **the words said there** printed under it;
- moving things (an effect, a ring of photos building up, a fast run of clips) get a short strip of 6-8 pictures
  over 2 seconds;
- **facts from code**, so the critic doesn't have to guess them: face share in each minute, the longest run of clips,
  a clip shorter than its explanation, the same source stretch used twice, a title on screen without its clip, text
  over the face (the face's box against the text's box), black or empty frames, the song's loudness at the end,
  `qa`'s results.

**What it checks** (a fixed list, each problem with its beat and time):

| Must fix | Should fix | Could fix (taste: listed for you) |
|---|---|---|
| the wrong character or film | a clip's mood against the line (grim under a joke) | a zoom that feels random |
| a black or empty screen, a purple card left | the same shot twice, two very similar clips in a row | a sound that may be too much |
| text over your face, text cut off | your face gone more than about 10 s | a place where an effect would help |
| your face covered on a punchline | a clip much shorter than its explanation | |
| a clip with a studio logo or another film at its edge | a watermark over the subject | |
| the hook giving away the ending | a title shown without its clip | |

**How it stays honest** (ClipKaro's lessons): it never sees the planner's or the judge's reasons (they pull its
opinion); it sees the approved plan and your rules; long videos are split into parts; for a "must fix" two critics
must agree (or one, plus a code fact).

**The repair loop:**
1. The critic writes `review/fixes.json`: beat, problem, how bad, a suggested fix ("use C3", "drop it", "3 s
   shorter", "no sound here").
2. The main Claude applies them with the existing steps (the plan, the judges' picks, the polish plan), then
   `broll --place` and `polish --build` (seconds: nothing is downloaded unless a new clip is needed).
3. Only the changed stretches get new pictures; the critic checks only those.
4. **At most 2 rounds.** Anything still open goes to you as "I'm not sure about these" with times, next to the
   storyboard. (1.7.0, the owner's rule: a score out of 10 per area; fixed until it reaches 9.5, at most 3 rounds of
   fixes: `docs/usage.md`, "critic".)

No full render for any of this: stills and short strips only. (A saved video, as today, only when you ask.)

---

## Deliverable 9: the order to build it

Each phase is useful by itself and is tested before the next starts. Times are rough: a "session" is one long
working session with Claude; machine time is on your laptop.

### Phase 1: the plan before the edit (with the reader and the line pictures): built in 1.3.0
(As built: `read` and `brief`, the `editkaro-video-reader` helper, the `full-edit` skill, the plan saved as
`brief.json` in the project folder; playbook rules 29-35 from the research round; and, from the owner during the
build, ClipKaro's sound timing.)
- **Builds:** the line-anchored picture sheets of your recording (one per line, at its strongest moment; extra ones
  at laughs and loud spots; one every 20 s as a net); the marks code already can make (laughter, loudness, pauses,
  speed, looking away); the reader helper; the plan message and its simple questions; `brief.json` read by the
  planner and polish.
- **Why first:** it decides everything after it, costs little, and stops wasted work when the direction is wrong.
- **Reuses:** EditKaro's `look` sheets, `sounds.json`, the face check; ClipKaro's sheet layout and markers; the
  storyboard's direction step (replaced).
- **New installs:** none.
- **Complexity:** medium. **Time:** 1-2 sessions.
- **Risk:** the reader over-marks jokes; tested against your own reading of doom-team.
- **Test:** a new window on doom-team: does the plan say "playful parody", offer the Mystique or "beauty" opening,
  mark the Professor X line as a scene and the Wanda introduction as a mood clip? You grade the plan.

### Phase 2: the critic before you: built in 1.4.0
(As built: `critic`, its pictures and facts, the `editkaro-critic` helper, `--second`, `--skip`, `--again`; the
review is `critic/fixes.json`, not `review/fixes.json` (`review.md` is the clean cut's); a small picture over the face
is measured too, not only text.)
- **Builds:** review sheets of the finished pictures with the words; the code facts; the critic helper; the repair
  loop (2 rounds).
- **Reuses:** the storyboard's stills, `face_first`, `qa`; ClipKaro's blind-critic method.
- **New installs:** none. **Complexity:** medium. **Time:** 1 session.
- **Risk:** too many small complaints: the must/should/could split, and taste goes to you, not into fixes.
- **Test:** a copy of doom-team's edit with 8 mistakes put in on purpose (a crying clip under a joke, text over the
  face, the wrong character, a 1 s clip on a 6 s explanation, a logo, a repeat, a black frame, a face gone 15 s): it
  must find at least 6, and nothing serious that isn't there.

### Phase 3: the researcher: built in 1.5.0
(As built: `broll --research` and `--research --check`; one `editkaro-broll-researcher` helper per 3 subjects, not
per subject (the same thinking, the instructions read once); subjects grouped by the actor; the maps kept as
`map.json` next to each source in the asset library; the selector is the judge, given a subject's places in one file
with its unmapped sources shown whole, writing their maps when Gemini didn't; Gemini by plain web calls (the
Interactions API), model `gemini-4-hydrogen`; your free keys set up on 13 Dec 2026 (5 Gemini keys used in turn, 3
GIPHY, TMDB) and Gemini tried on two sources (docs/research.md, section 22). The test with and without Gemini runs in
phase 5, with everything built: your choice.)
- **Builds:** the researcher helper (filmography, source plan, how much is needed, web search for fan edits, scene
  packs, GIF and picture pages); source maps in the asset library; the selector choosing from maps, with no repeats;
  **Gemini** for internet B-roll (a key in `keys.json`; YouTube by link, other internet clips as a file; never your
  recordings; `"gemini": false` switches it off).
- **Reuses:** yt-dlp search and downloads, the link fetcher (YouTube, X, pages, pictures), shots and SigLIP, the
  whole-video sheets and quality checks from 1.2.0, GIPHY.
- **New installs:** with Gemini, Google's small Python package (`google-genai`, a few MB) or plain web calls. None
  without it.
- **Complexity:** large. **Time:** 2-3 sessions.
- **Risks:** fan edits mix characters (each stretch checked by costume and context; unsure → not used); web pages
  change; more Claude usage (the maps are kept, so a second video about the same people costs much less).
- **Test:** doom-team **without your 11 links**: how many places get a clip you would accept (you mark them on the
  storyboard), how many purple cards, how long it took, how many tokens. Compared with and without Gemini.

### Phase 4: your face and hands
- **Builds:** expressions (ClipKaro's 16 MB model: smile, laugh, surprise) and hand gestures (MediaPipe's hand
  points: heart, pointing, hands on chest, facepalm) as marks on the lines; effect suggestions in the plan ("hearts at
  2:10?") and in the storyboard (a ring or a wall of photos where you list several faces).
- **Reuses:** YuNet (EditKaro has it), ClipKaro's `reactions.py`.
- **New installs:** the expression model (16 MB, downloaded once); the `mediapipe` package and its hand model (to be
  checked on Windows first: rule 1).
- **Complexity:** small-medium. **Time:** 1 session.
- **Risk:** false gestures (hands near the face): a gesture must hold for about half a second, and it is only a
  suggestion.
- **Test:** doom-team: does it find the heart you made with your hands and your big laughs, and not much else?
- **Built (1.6.0, 13 Dec 2026):** as planned, with one change: not the `mediapipe` package (on Windows it brings a
  second OpenCV that clashes with EditKaro's) but MediaPipe's own two hand models as the OpenCV model zoo converted
  them, run with what EditKaro already has. Hands 10 times a second (your heart lasted half a second, your fingers
  touched for 0.2 s), the face 5. Pointing and counting on fingers stay with the reader's eyes (from the front they
  look alike to code). **The test:** it finds the heart (only that one), the crossed-arm salute, both hands on your
  chest, two thumbs ups and your biggest grin, nothing false; the three gestures you chose effects for are all found,
  on the right lines (`docs/test.md`, 1.6.0).

### Phase 5: the test you asked for
- doom-team edited from scratch in a new window, with nothing from this session, then compared with "v1 my edit
  (9)": the opening, every clip (right subject? right mood? as good?), the effects, face share, the mistakes the
  critic caught. A score card in `docs/test.md`; the differences become the next fixes. Run after phases 1-2, and
  again after 3-4.
- **Machine time:** about 1.5-2 hours (transcription, the blur, the searches). **Claude usage:** one full edit.

### Later (only if needed)
- a small vision model on the laptop (if Claude usage gets too high);
- a paid image search (Brave's), if web search finds too few pictures;
- learning from your Resolve changes: after you finish, EditKaro reads your "v1 my edit" back, compares it with its
  own "v0", and turns what you changed into rules.

---

## What it costs you

- **Claude usage:** a full edit of a 10-minute video today uses the take reading, the planner, about 20 judge sheets
  and the polish plan. The new steps add: the reader (about 6 sheets + the words), the plan, the researcher (most of
  the new cost: about 10 subjects, a few sheets each; less once the maps exist), the critic (about 4 sheets a round, 2
  rounds). **Roughly double today's usage for a full edit** (you said yes), less for later videos about the same
  people. Every new part has a switch (the table in "How you talk to EditKaro", part 7), and a clean cut alone stays
  as cheap as today.
- **Gemini:** pennies a video on the paid tier; YouTube links free on the free tier (up to 8 hours a day).
- **Laptop time:** a few extra minutes for the marks and the source maps; Gemini saves downloads.

---

## Your decisions (13 December 2026)

1. **The order:** as recommended: the plan before the edit (with the reader and the line pictures) → the critic →
   the researcher → your face and hands → the test on doom-team.
2. **Gemini:** for YouTube videos and the other B-roll taken from the internet; **never your own recordings**.
3. **Claude usage:** about double per full edit is fine, as long as every new part can be switched off (part 7 of
   the next section).

---

## How you talk to EditKaro (for your review)

This is how you, or any creator who installs EditKaro, will use it in Claude Code. Open Claude Code in the EditKaro
folder and write in your own words: English, Hindi or Hinglish ("ye video edit kar do" works too). The phrases below
are the ones the skills and `BE-SMART-USER.md` will name. **Change any wording you like**: I'll put your words in
the skills, the guide and the docs. Everything marked *new* comes with this plan; the rest works today.

### 1. Start an edit

| You write | What happens |
|---|---|
| "edit this video: C:\Videos\doom.mp4" | **Just the mistakes out** (the clean cut, as today): retakes, stumbles, long pauses. Resolve opens with it. The cheapest. |
| "edit the whole video: C:\Videos\doom.mp4" | **The full edit**, *new path*: EditKaro understands the video → shows you a short plan → **your yes** → researches and finds the clips → B-roll, zooms, text, sounds, effects → the critic checks it and fixes what's wrong → the storyboard → **your yes** → Resolve. |
| "edit the whole video, part 1 first: (path) (path)" | Several files, in the order you recorded them. |
| "edit the whole video: https://youtu.be/..." | A link instead of a file: EditKaro downloads it first, then the same as above (YouTube works today; other links, such as Google Drive, to be tested). A link to your own video is still your recording: it is never sent to Gemini. |
| "the last file is a part I recorded again" | Played in its place, next to the old take (`move`, 1.1.0; EditKaro also notices it by itself). |

### 2. Everything in one message (fewer questions back)

Every item is optional: what you leave out, EditKaro works out or asks once in the plan. For example:

> edit the whole video: C:\Videos\doom.mp4
> It's a funny parody: if I were Doctor Doom, which 6 heroines I'd pick. Brand: allthings. Cold open.
> Keep my face most of the time, cute and behind-the-scenes clips.
> Links: Wanda https://..., Clea https://...

| What you can add | Examples |
|---|---|
| What the video is, its mood (*new*: the plan uses it) | "it's a funny parody" · "a serious review" · "an emotional story" |
| The film or topic | "the film is Doomsday (2026)" |
| Which channel | "Brand: allthings" |
| The opening | "cold open" · "start as recorded" · "open with the Mystique joke" |
| You or the clips (*new*) | "keep my face most of the time" · "more clips" |
| Which clips (*new*) | "cute and behind-the-scenes clips" · "real movie scenes" |
| The pace (*new*) | "fast and punchy" · "relaxed" |
| Your links (official, fan edits, GIFs, X posts) | "Wanda: https://..." · "links: https://... https://..." (or files in `output/<project>/mine/`) |
| What not to do | "no music" · "no blur" · "no sound effects" · "no clips on my jokes" |
| How much B-roll | "B-roll only where I name someone" |
| How deep to search (*new*) | "quick B-roll" · "research deeply" |
| Skip a new part (*new*) | "no plan, just edit" · "no critic" · "no Gemini" |
| A video file here too | "and save the video" |

### 3. The plan before the edit (*new*)

A few minutes after you start (the words, the clean cut and the reading are quick), the plan comes: about 15 lines
(what I understood, how I'll edit it, where I'll look for clips, what I'm not sure about), then "Does this plan look
right?"

| You write | What happens |
|---|---|
| "yes" · "yes, start" · "theek hai, start karo" | The research and the edit begin; nothing more is asked until the storyboard. |
| "change: open with the beauty line" | The plan is changed, one line says what changed, and the work starts (a big change: the plan is shown again). |
| "1:35 is just a joke, no clip there" | Answers a "not sure" point. |
| "Wanda: only WandaVision clips" · "use this for Clea: https://..." | Changes where it looks. |
| "always do this" (after a change) | Offered for your preferences, as today. |

### 4. While it works

| You write | What happens |
|---|---|
| "how far is it?" | Which step, what's done, roughly how long is left. |
| "skip the rest of the search, use what you found" | It stops searching; what wasn't found becomes purple cards. |

### 5. The storyboard (as today, now after the critic)

It comes with the critic's short list, "I'm not sure about these", with times.

| You write | What happens |
|---|---|
| "approved" | Resolve opens with the edit. |
| "Beat 7: no zoom" · "Beat 12: another clip" · "Beat 12: use C3" | Only that beat changes; nothing is searched again unless needed. |
| "Beat 5: use 0:42 of https://..." | Your clip at that beat. |
| "it's in that trailer, at 1:33" | It looks through every shot of that video again (`--look`, 1.2.0). |
| "just open it" | Resolve without approving the storyboard. |

### 6. Fixes, Resolve and after (as today)

"keep #12" · "remove 3:12 to 3:15" · "that word is wrong: X should be Y" · "open it in Resolve" · "save the video" /
"mp4 de do" · "done" / "exported" · "post it" / "no teaser" · "clean up, keep the edit" · "delete the whole project"
· "add to my preferences: ...".

### 7. Switches: for one video, or for every video (*new*)

Say it in the message for **one video**; put it in `settings.local.json` (your private settings), or say "add to my
preferences: ...", for **every video**.

| Part | For one video, say | For every video | Normally |
|---|---|---|---|
| The plan before the edit | "no plan, just edit" | `"plan_first": false` | on for a full edit |
| The critic | "no critic" | `"critic": false` | on |
| The research | "quick B-roll" (today's search) · "research deeply" | `"research": "quick"` / `"deep"` | deep |
| Gemini | "no Gemini" | `"gemini": false` | on once a key is set |
| Your face and hands (effects from gestures) | "no gesture effects" | `"gestures": false` | on |

"edit this video" (the clean cut) uses none of these: it stays as cheap as today.

### 8. Keys, once (free)

| Key | What for | How |
|---|---|---|
| GIPHY | GIFs of a scene | developers.giphy.com → an API key → into `keys.json` as `"giphy"` (built in 1.2.0) |
| TMDB | the researcher's filmographies, film stills | themoviedb.org → settings → API → into `keys.json` as `"tmdb"` (the slot exists) |
| Gemini (*new*) | watching internet B-roll | aistudio.google.com → "Get API key" → into `keys.json` as `"gemini"`. Say "set up Gemini" and Claude shows you where the file is; you paste the key in yourself, so it never goes into the chat |

`keys.json` sits in `C:\Users\<you>\.cache\editkaro\`, outside the EditKaro folder: it never goes to GitHub. Without
a key, that source is skipped and everything else works.

### 9. What you decided (13 December 2026: "yes, go with (b), build phase 1")
(b): "edit this video" alone asks once, "Just take the mistakes out, or the full edit?". The rest as written above.
The questions were:

1. **The start words:** "edit this video" = just the mistakes out, "edit the whole video" = the full edit. Keep them,
   or other words (for example "clean cut: (path)" and "full edit: (path)")?
2. **When someone writes only "edit this video"** (a new creator won't know there are two kinds): (a) the clean cut,
   as today, or (b) one question first: "Just take the mistakes out, or the full edit?" (my recommendation: (b); a
   new creator otherwise gets less than they wanted, or uses more of their plan than they meant to).
3. **The plan's yes:** are "yes" / "theek hai, start karo" and "change: ..." the words you'd use?
4. **The switch words and names** in part 7.
5. Anything you'd say that isn't here: write it the way you'd say it, and it goes in.

---

## Sources (checked 12-13 December 2026)

- Gemini video understanding (input ways, YouTube links in preview and free, public only, 8 hours a day on the free
  tier, 10 videos a request, 1 picture a second by default and up to 24, start and end offsets, about 100 tokens a
  second at low detail and 300 at default, MM:SS times, may miss fast motion, 2 GB / 20 GB file limits):
  [Google AI Studio docs, video understanding](https://ai.google.dev/gemini-api/docs/video-understanding)
- Gemini prices (2.5 Flash-Lite $0.10, 3.1 Flash-Lite $0.25, 3.5 Flash-Lite $0.30, 3.8 Flash $0.75 to 31 Dec 2026
  then $1.50 per million input tokens; free tier "used to improve our products: yes", paid "no"):
  [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing)
- Small vision models on a 4 GB card (Qwen3-VL 2B about 1.9 GB, Moondream 2 about 1.7 GB, Gemma 3 4B int4 about
  2.6 GB; numbers from guides, not tested here):
  [vision models locally](https://insiderllm.com/guides/vision-models-locally/),
  [4 GB VRAM guide](https://lmsa.app/blog/running-local-ai-on-a-4gb-vram-gpu-in-2026-the-real-world-guide-that-actually-works/),
  [small VLM frame sampling benchmark](https://arxiv.org/pdf/2509.14769)
- Google's Custom Search JSON API (no new customers, ends 1 January 2027):
  [Google's overview](https://developers.google.com/custom-search/v1/overview),
  [Brave's guide to the shutdown](https://brave.com/learn/google-api-shutdown/)
- Brave Search API with image results: [Brave's announcement](https://brave.com/brave-search-api-update),
  [Brave Search API](https://brave.com/api)
- X API pay-per-use: [X API pricing](https://docs.x.com/x-api/getting-started/pricing),
  [the change from the $200 plan](https://opentermsarchive.org/en/memos/x-replaces-its-dollar200-entry-level-api-plan-with-a-pay-per-use-model/)
- Hand points and gestures: [MediaPipe gesture recognizer for Python](https://developers.google.com/edge/mediapipe/solutions/vision/gesture_recognizer/python)
- Tone of voice and Hindi: [KuralHub](https://github.com/aaivu/KuralHub/releases),
  [EmoBox / emotion2vec](https://arxiv.org/html/2406.07162v1)
- Comedy, parody and list editing: 22 sources (a comedy TV editor in the editors' guild magazine; editing, sound and
  creator-tool blogs), described in `docs/knowledge/cutting.md`, section M
- ClipKaro's code (read, not its docs): `clipper/watch.py`, `reactions.py`, `sound.py`, `critic.py`, `frames.py`,
  `hookfirst.py`; EditKaro's: `look.py`, `vision.py`, `moments.py`, `facecheck.py`, `sound.py`, `storyboard.py`.
