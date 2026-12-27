# EditKaro's editing playbook

The rules Claude follows on every edit, for any kind of video. Short and actionable; the reasons and sources are in
`docs/knowledge/` (cutting, genres, picture, sound; researched 24 Nov 2026). Numbers are starting points: the
owner's preferences (`CLAUDE.local.md`) and rules (`rules.md`) come first, then a style card that fits the video, then
this playbook.

**"The owner, 2026-12-12"** marks a rule learned from EditKaro's first creator, over seven review rounds of his first
full edit (`docs/knowledge/broll-research.md`, section 6). They are EditKaro's defaults for every creator now; anyone's
own preferences come first.

**How to use it:** read "Universal", then the section for this video's kind (project.json `"genre"`, set at the start;
see "Which kind of video"). Mixed videos are normal (a review vlog, a podcast with a screen share): follow the playbook
of each part.

---

## Which kind of video

Decide from the first lines and what the video shows; write it into project.json as `"genre"`. One of:

| genre | Signs |
|---|---|
| `talking-head` | one person talking to camera, steady shot, opinions or commentary |
| `review` | a film, show, product or game judged ("review", ratings, a verdict, a price) |
| `vlog` | many places, walking or handheld, daily life or travel, speech under half the time |
| `tutorial` | a screen recording or hands doing steps, "first / next / click", a result to reach |
| `explainer` | teaching a topic: diagrams, steps of a process, many technical terms |
| `podcast` | 2-3 people talking, turn-taking, fixed cameras |
| `gaming` | a game on screen with commentary, a webcam box |
| `documentary` | a story told with interviews, archive, places and dates, narration |
| `short-story` | under ~3 minutes, one emotional arc, music-led |

The movie-review style card (three Hindi movie-review channels) fits `review` and `talking-head` videos; for the others,
the numbers below apply.

---

## Universal

### What decides a cut
1. **Emotion first, then story, then rhythm, then where the eye is** (the classic film-editing order). When a cleaner cut would lose a
   feeling (a laugh, a voice breaking, a punchline's beat), keep the feeling.
2. **Never change what someone meant.** No join that drops a "not" or an "if", strengthens a claim or glues half
   sentences from different topics. Check every join against the original words.
3. **Pace is new information, not cut count.** Something new every ~10-15 s. Cut repeats and restatements first; keep
   the clearest version of a point said twice. Fast cutting doesn't fix a slow story (even the fastest channels slowed
   down).

### Pauses, fillers, breaths, retakes
4. **Tightness depends on the kind of video** (see each kind): a sentence pause of about 0.15-0.4 s (tight:
   entertainment, explainers; loose: vlogs, podcasts, emotional talk), a comma pause about half that, a paragraph or
   topic break longer. *Today the clean cut shortens every pause over 0.6 s and keeps 0.25 s around the words
   (settings `max_pause`, `pad`, for all videos); a per-video tightness setting is proposed, not built.* Until then,
   loosen a video with `keep_pauses`.
5. **Keep a pause that does a job** (`keep_pauses` in cut.json): before a reveal or punchline, after a big claim, a
   question left hanging, a feeling, after a dense explanation. 0.5-1.5 s, never cut to nothing.
6. **Remove most "um / uh", not all**: only where there is clean silence on both sides; keep one glued to the next word
   or a visible "thinking" moment. Hindi "aa" ("aa raha hai") is a word, never an "uhh".
   Hinglish "matlab / basically / toh / na" are words, not fillers, unless clearly
   empty.
7. **Keep the breath before a sentence**; lower a loud breath rather than delete it.
8. **A line said twice: keep the last complete, fluent take** (right about 95 % of the time); choose an earlier take
   only when it is clearly better (energy, no stumble), and say why. Even a short line said twice in a row that could
   pass for emphasis ("aur yahi hai asli Hanuman. Aur yahi hai asli Hanuman."): most creators who
   record in one take never say "retake", they just say the line again to get it right, so keep the last (EditKaro's
   first creator works this way). **A fumble the creator calls intentional stays** ("that was intentional", "maine
   jaan-boojh ke bola"): a joke may live in it. The cold open and every later use of that passage come from the cut,
   so they follow it.
8a. **One thought, one line** (the owner, 2026-12-23: "sometimes the similar word doesn't repeat, I completely change the
   whole sentence"): a thought said again in other words within a minute or two is a retake too; the last one stays, an
   earlier one only when it says more or lands better. **The same words in two different contexts both stay** ("you are
   becoming too harsh on cuts"): a point and its example, a callback, a joke, the same praise for two people. Unsure: keep.

### Jump cuts
9. On YouTube talking heads jump cuts are fine if they look deliberate; in documentary or serious pieces, cover them.
   A small head move: plain cut. A medium move: change the framing (punch-in). A big move or several jumps together:
   B-roll, starting a moment *before* the jump.

### B-roll
10. **Show exactly what is said, starting on the word** (never seconds later); if nothing fits, stay on the face.
    Generic "mood" footage and interesting-but-unrelated clips make viewers understand less. **On the explanation,
    not the mention** (the owner, 2026-12-12): in "Ramayan mein dekha hai, Ram versus Ravan" the clip shows what
    happened (Ram and Ravan, both), not just "Ramayan", and it plays for that whole half of the sentence, from
    "Ramayan" to "Ravan" (his word on it: "this full line should contain the same length of clip"). Only when the name is the whole point does the clip come on the name alone. Read the whole sentence first;
    never react to a keyword.
10a. **Every character, person or film he names gets a picture** (the owner, 2026-12-12: "if we are talking about any
    specific character name in the video, we should add a B-roll for that"): the first time, at least a short clip
    (on a joke line right after the punchline), even when the line moves on quickly; later mentions only where they explain
    something. A name with nothing findable gets a purple card, never a skip.
10b. **Two kinds of clip** (the owner's "Type A" and "Type B", 2026-12-12). Ask two questions before every clip:
    - **Is he describing a specific event, action or scene?** ("Hanuman burns Lanka with his tail", "Hanuman flies
      back with the whole mountain", "Ravan lifts Mount Kailash"): show **that exact scene**, whatever the video's mood.
      The words' meaning decides the moment: "Ravan in his peak form" is Ravan on his golden throne in Lanka's court,
      not any Ravan clip (not him falling in the war).
    - **Is he only introducing or talking about a person or character?** Show footage that fits **the video's mood**,
      not the character's most dramatic scene. In a playful or parody video (a fan's "my favourite characters" list):
      smiling, having fun, cute moments, behind-the-scenes, interviews, aesthetic shots, playful interactions; never
      crying or a grim fight under a cheeky line. In a serious video, the other way round.
    - **A joke about someone gets a funny clip of them** (a joke about Kumbhkaran's sleep: a short clip of him snoring
      through the drums beaten to wake him), and **a reference to a well-known moment gets that moment** ("Lanka jal
      gayi": Lanka burning), short.
    - **A look he names is part of the picture** (the owner, 2026-12-23): "clean shaven look mein" needs the clean-shaven
      look, a costume that costume; the same person in another look is the wrong picture.
    - **A small, low-quality GIF is never full screen when a video of the moment exists** (the owner, 2026-12-23).
10c. **A clip starts and ends on its subject:** no studio logo or title card (a studio's name on black), no shot of another
    film or character at its edges; trim inside the scene (the owner, 2026-12-12).
10d. **A fact gets the page that proves it** (EK-025, the owner, 2026-12-25), when the viewer could ask "is that true?": money, a record, a
   date, a law, "they said ...". Not on an opinion, a joke or what everybody knows; about one a minute. The real page, never a drawn or
   typed one: it comes in on the fact's first word, the sentence is marked within about 2.5 s, and stays until it is read (4.5-9 s).
   The source's name and date are on screen the whole time. The official source beats a newspaper, a newspaper beats a blog. When the page
   says another number, he hears both before the edit is made. No page to show: his face, and he is told why.
11. **How long:** a quick fact 2-4 s; a process as a chain of 1.5-3 s shots; an emotional or story shot 6-10 s. Never
    under ~1 s unless it is a deliberate flash. **A clip on an explanation lasts the whole explanation** (the owner,
    2026-12-12, twice: a 5 s explanation got a 2 s clip): match the clip to the explaining words (`until`), with a
    stretch that shows it the whole time: a scene, a source that stays on the same thing, or a chain of shots of it.
12a. **As much B-roll as the video needs, full screen, to the end.** No strict share for the face (the owner,
    2026-12-23: "There is no strict rule for that. If in video the references and b-roll is required, we should use
    that"; editing guides name anything from 20 to 70 % B-roll and agree only that a clip supports the words). A review
    or a story full of scenes may be mostly clips; a podcast or a sincere talk may need none. The share is a number to
    look at (`broll --place`, the storyboard), never a reason to leave a picture out; a clip that has nothing to do with
    the words is the fault, not a long run of clips that fit. (Settings `"face_share_rule": true`: the earlier rule, his
    face about 60 % and at most about 60 % clips in a minute.)
    - **Full screen** ("Use full screen for that. That would make video look more premium"): a small picture beside the
      face, a ring or a pile of photos only when he asks for it.
    - **To the end** ("You used less b-roll as we are going to the end of the video"): the last part gets pictures like
      the first; it is where a plan runs dry, not where the words do.
12. **Keep the face** for emotion, jokes' punchlines, strong opinions said to camera, and the verdict. Also where he
    talks with his hands and his expressions carry the joke (the owner: "removing my face reduces the impact"): a
    picture there comes right after the line, full screen, or not at all. A clip of another shape (portrait, square, black bars) is shown whole over a blurred copy of itself,
    never cropped and never with his face or black bars around it (export does this: settings `broll_fit`).
13. Let real B-roll keep its own sound quietly under the voice (15-20 dB below); voice continues over it (L-cut), and
    comes back a few frames before the face returns (J-cut).

### Zooms and motion
14. **Every zoom has a reason:** a jump cut, an important line, a section start. Never at random; no two emphasis zooms
    within ~5-10 s.
15. **Punch-in 110-120 %** (more only on 4K sources: a 1080p source softens above ~115-120 %), centred on the eyes;
    alternate two framings (wide / close), don't escalate in-in-in.
16. **Motion only where the picture is still:** slow moves on photos and static shots, never on footage that already
    moves. Ease every move.

### Text and transitions
17. **Text on screen long enough to read twice** (lower thirds 3-6 s; at least max(1 s, 0.3 s per word)); starts on the
    word it shows; at most ~3 things on screen at once (face + one text + one graphic); one or two fonts; off the face.
    **A film or show title names the footage on screen:** it comes and goes with that clip, never over the talking
    head (the owner, 2026-12-12; polish does this: settings `titles_follow_footage`).
18. **A plain cut by default.** A dissolve (~1 s) only for a change of time or place; a dip to black only between big
    sections; no wipes, spins or transition packs.

### Opening, middle, ending
19. **The first 30 seconds keep the title's promise** (YouTube's intro figure is viewers left at 30 s). Say what the
    video is about within 10-15 s; cut greetings and warm-up before the hook; don't open by restating the title or with
    the most basic point; branding after the hook. A strong later line can open the video (a cold open). **After a
    cold open, a TV break** before the real start (the owner, 2026-12-12: "on that hard gap we just cannot add a simple
    whoosh or a simple transition"): colour bars and a beep, 1 s; never a zoom, a whoosh or a sliver of the next take.
    **Until that beep it looks like a teaser** when the video is longer than 10 minutes (the owner, 2026-12-23: "it looks like
    that it is just a teaser for what is coming after the beep"): black and white, "COMING UP" at the top (code does it;
    `"look": {"style": "none"}` on the opening = plain).
    **A change he asks for a passage that also plays in the cold open changes only the place he points at** (the
    owner, 2026-12-12: "the edit I asked for is only for the Hanuman part which comes later ... the hook was fine the
    way it was"): the cold open keeps its own look (`cut.json` opening `"tail"`, `"ring_style_cold_open"`) unless he
    names the hook.
20. **Re-hook** around minutes 3 and 6 of a long video: a new question, a reveal, a turn; keep the back half strong.
21. **End fast:** once the last value is given, only the call to action; no long recap or goodbye. Leave 5-20 s for
    YouTube's end screen (videos of 25 s or more).
21a. **Making it shorter (only when the creator asks for a length; EK-027), in this order:** what is said twice; side stories; one
    example of several, the weaker ones; details few viewers need; slow ways into a topic. Whole stretches, not many small snips: the talk before and
    after must read as if nothing was there. Never first: a point said only once, a punchline, a sincere moment, the verdict. If the
    length needs those, say what it would cost and let the creator decide.
22. **Structure:** beats linked by "but" or "therefore", not "and then"; anything that serves no beat goes ("kill your
    darlings"). Chapters for explainers, tutorials, reviews and podcasts: first at 0:00, at least 3, each at least 10 s.

### Sound (what to plan for; code does the levels)
23. **Clean sound beats fancy pictures:** viewers forgive weak pictures long before bad audio.
24. **Music:** only where the kind of video uses it; 15-20 LU under the voice while speaking, 6-10 under in pauses of
    2 s or more, 0-4 under when alone; no lyrics under speech; change it at section changes, end it on a phrase; stop it
    as a key line lands.
25. **Sound effects:** few, each with a reason (a joke, a reveal, a transition); never on top of a key word or the
    punchline itself; set clearly under the voice. Risers only before a real reveal. How many and when: rules 38-40.
25a. **What the owner liked (his first full edit, 2026-12-12):** a small animation on a gesture or a "simp" moment
    (hearts out of hands making a heart, a soft pink glow with hearts on a line of love for a character ("Janaki
    forever!"), a beating heart where he lays a hand on his chest),
    1-2 s, with a fitting sound ("awww"); never so many that they feel overdone ("if it over exaggerates, just leave
    it"). A song that ends the video plays whole and **about as loud as the voice** (he couldn't hear it at an
    effect's level), the last frame held until it ends; his voice may drop under a closing joke's sound.

### Picture (to notice and report)
26. **Judge exposure on the face, not the frame:** skin roughly 55-70 IRE for light skin, 40-60 for brown, 25-45 for
    dark; blacks near 0, highlights under 100; skin hue on the skin-tone line, never toward green.
27. **Fix order:** exposure, then white balance (correct part of the way, keep the room's mood), then contrast, then
    saturation; never desaturate to hide a cast. Clipped highlights can't be recovered.
27a. **The room behind the talking head is blurred only after his yes** (EK-022, the owner, 2026-12-25; from 1.2.0 to
    2.2.0 a busy room was blurred by itself): a finished edit is asked about once, when it is approved and before
    Resolve opens, with one moment before and after and the minutes (`blur --offer`). Only where he is on screen, never
    B-roll, a shot with no one in front of the camera, or a scene he names; his edges, hair and hands stay sharp ("nothing
    from body, hair, or something got blur"): a small piece of the room left sharp is the smaller mistake. A plain wall is
    not asked about.
27b. **His face in the middle of the picture, by itself** (the owner, 2026-12-23: "these are basic knowledge of editing"):
    a recording a little to one side is moved by code (settings `"center_face"`), one small steady zoom for the whole
    recording. Never ask him about it. Clearly at the side the whole time is on purpose, and stays.
28. **Phone footage:** HDR (HLG / HDR10+) must be tone-mapped to SDR Rec.709, Samsung Log converted with Samsung's LUT
    or a Colour Space Transform, variable frame rate made constant. Free Resolve can't remove noise or flicker (Studio
    only): that happens before Resolve, or not at all.

### Funny moments, parody and lists (1.3.0; `docs/knowledge/cutting.md`, section M)
29. **Plan around the reader's marks** (`{setup}`, `{punchline}`, `{sarcasm}` at the end of a line, approved with the
    plan), not around every playful line. A few big laughs beat many small ones: not every joke gets a zoom and a
    sound.
30. **Setup to punchline: tight, and his face on the punchline.** Nothing between the setup and the punchline (no
    clip, no text that gives it away); never leave his face before the punchline is fully said; a pop-up never shows
    the punchline's words before he says them. "Two frames can make the difference between funny and not funny."
31. **After the punchline, move on.** Its natural beat stays (`keep_pauses` only when the joke needs a pause); no
    added pause. An awkward or cringe beat is the exception: 1-2 s of silence before any sound.
32. **A punch-in on a punchline snaps in** on the word (rule 15's size) and holds 3-4 s or to the end of the sentence;
    on the payoff, never on a fixed beat, not every joke the same way. A serious line gets a slow push instead.
33. **A joke's sound comes as it lands, never before:** a sound starts on the word it is anchored on, at most 0.1 s
    early (ClipKaro's timing; the owner, 2026-12-13: "Clipkaro already doing that perfectly"). For a joke, anchor it
    on the first word after the punchline, so it plays in the beat and the punchline's last words stay clear; a shock
    or a reveal on its own word. One sound per gag. Only whooshes and risers build up into their word (`"align": "peak"`, rule 25). Test:
    take half of them out; if it's as funny, they weren't needed.
34. **Sarcasm and asides keep the face:** a quick zoom or a deadpan hold, no clip on the line (one right after it at most).
    A "contradiction cut" (he says "I'd never ...", the next picture shows it happening) when that footage exists.
    Never explain a joke with text.
35. **Lists and rankings ("my top 5"):** item 1 (or a tease of the best) inside the first 30 s; every item opens the
    same way on screen (its number and name, said and shown, 3-6 s) but with different pictures, and no two items
    start alike; items about the same length, the best a little longer; a short re-hook before the last 2-3 items;
    the last item gets the strongest proof. Each item a chapter.

### Moving graphics, pace and sound design (2.0.0; `docs/knowledge/cutting.md` section N, `sound.md` S2-S5)
36. **How a graphic moves:** it comes in with an ease-out (fast, then settling) in about 0.4 s and leaves with an
    ease-in in about 0.25 s; letters or items arrive one after another, all within half a second; not every graphic
    with the same move or from the same side; its words at least 60 px from the frame's edge (at 1080p). EditKaro's
    graphics already move this way (`assets/graphics/`): choose the kind and the words, never the motion.
37. **When it comes, and the pace:** a graphic lands 0.2-0.6 s before its word (code: each kind's lead), so it is
    there as he says it. One card for a topic that lasts the topic (a `topic` tag) beats many quick flashes. On a long
    talking stretch, something new on screen at least every 30-45 s (a punch-in, a pop-up, a picture, a graphic; jump
    cuts don't count): `polish --check` notes 45 s without one (settings `still_note_s`). Not where only his face
    should speak (a sincere stretch): there the stillness is the point.
38. **Sound timing:** a hit lands on the picture change or up to about 2 frames (80 ms) before it, never after (a
    late sound feels disconnected; viewers notice a gap of about 0.1 s); a whoosh starts 0.2-0.6 s before and is
    loudest on the change. Code does this: a sound starts on its word, at most 0.1 s early; a whoosh peaks 0.15 s
    before its word (rule 33).
39. **Drop then hit:** before the video's biggest reveal, the music stops for 0.15-0.5 s, then the hit lands in the
    silence (`"drop": true` on that sound: code stops the music and keeps routine sounds out of the gap). Once or
    twice a video; on every reveal it stops working. With no music under that moment, the drop is his own pause.
40. **How many:** about 2-3 designed sounds a minute at most across the video (a study of 39 motion videos: a median
    of 2.5 a minute), each tied to a joke landing or to something seen; busier minutes and quiet ones, never more than
    about 5 in one minute. Code keeps the video under 3 a minute (settings `sounds_per_min`): routine whooshes go
    first; more of Claude's own is a `--check` PROBLEM; a sound the owner asked for is never counted (`"asked": true`).
    The same sound heard again is played slightly higher or lower and a little quieter by code, so it never sounds
    copied. More sounds: only ones free to use (public domain, CC0: for example Kenney's interface sounds; Freesound
    filtered to CC0) or his own; never a download without his yes.
41. **The language of the words on screen** (pop-ups, graphics) is his choice, asked once with the first plan
    (English, Hinglish in Roman letters, or Hindi in Devanagari) and kept: the polish input's ON-SCREEN TEXT line says
    it. A film's title as officially written; captions follow what he said, not this.

### The amateur tells to avoid
Music drowning the voice; clicks or silence holes at cuts; two near-identical framings across a jump; random zooms
and shakes; decorative B-roll unrelated to the words; many fonts, typos, text too fast; one tempo all through; a long
intro before the hook; keeping every nice shot; shots of different colour side by side; a title promise the video
doesn't keep.

---

## talking-head (commentary, opinion)
- Tightness: **tight** (sentence pauses ~0.2-0.3 s). Cut every gap longer than a breath except purposeful pauses.
- Change something on screen every 20-40 s at most (a framing, a B-roll, a text), always with a reason.
- Punch-ins on jump cuts (alternate) and on the main claim; B-roll only for things named.
- No manufactured stakes: no "suspense" text or sounds on ordinary moments.

## review (film, show, product, game)
- The style card applies (movie reviews). Name the thing and why it matters in the first 15 s; product: show it and
  say the price early.
- Order viewers expect: what it is, the good, the bad, the verdict (who it is for and who it isn't). Keep the cons.
- Every named film, person or feature gets its picture on the word (official trailer, the exact part of the product).
- Title the film or product on first mention (name + year). End on the verdict, face on screen.

## vlog (day-in-the-life, travel)
- Tightness: **loose** (keep natural pauses and laughs; viewers came to spend time with the person).
- A three-part shape: goal, journey or problem, payoff; a 3-8 s preview of the payoff at the start.
- Skip routine the viewer can infer (getting ready, walking to the car); long tasks become a montage of 0.5-1.5 s
  shots, actions landing on music beats.
- Carry a sentence across a change of place (J/L cuts); keep each place's real sound under the music.
- Pace in waves; one quiet moment without music. Few zooms and pop-ups.

## tutorial (screen recording, how-to)
- Show the finished result in the first seconds, then teach.
- Cut setup, failed attempts, loading and searching for buttons; speed up slow manual steps (at most ~4-8x) instead of
  deleting them.
- Zoom (animated, ~0.3-0.6 s ease) to the area being discussed; never talk about a small control on a full desktop;
  one highlight box at a time on the thing named.
- Don't cut while the cursor moves; chapters and step titles ("Step 3: Export"); check captions for product terms.
- Blur private information (emails, keys, notifications).
- **Two recordings, his camera and his screen (EK-029).** The screen while he works on it or points at it ("yahan click karo"), he small in
  one free corner, the same one for the whole chapter. His face full screen for the opening, the result, an opinion, a joke and the goodbye. A
  view stays at least about 3 seconds, and the change falls on a cut or the start of a sentence. What he points at is never under him, a
  pop-up or a graphic.

## explainer (educational)
- Show each graphic or picture at the moment its words describe it; label parts next to the part, not in a bar.
- Cut interesting-but-irrelevant material and music under dense explanation.
- Chunks under ~6 minutes (chapters); an outline at the start, a heading per part; define a key term before its
  process.
- Mix the face (opinion, stories, emphasis) with visuals (processes). Never slow the speaker down; tighten gaps.
- Keywords on screen, not full sentences over graphics; keep captions (second-language viewers benefit).

## podcast (interview, 2-3 people)
- Tightness: **loose** (keep laughs and natural beats; remove dead air at topic changes and the warm-up chat).
- Stay on the active speaker; the wide shot when both talk or laugh; ignore "haan / yeah / right" interjections;
  hold shots at least ~2-3 s; offset the camera change from the voice change by a few frames.
- Reaction shots after a strong line or a laugh (1-3 s); reactions also cover cuts in a long answer.
- Open with a 15-40 s teaser of the best moment ("coming up"), then the wide shot, then the introductions.
- **Two cameras (EK-029).** Both side by side in the first seconds, when both laugh and in quick back and forth; else whoever talks. The
  one who listens only for a real laugh or surprise, about 2 seconds, never over the end of an answer.
- A name lower third on each person's first close-up. Music only as a sting at segment breaks and very low under the
  outro.

## gaming (let's play, stream highlights)
- **The game decides what is dead air (EK-028).** His silence in a fight, before a fall or in a cutscene is part of the video. Cut only
  where nothing is said and nothing happens: loading, a menu or map left open, a break screen, the middle of a long ride. The start and
  end of a ride stay, so the viewer knows where he went.
- Cut what doesn't change the story: repeated failures, commentary narrating the obvious. Keep comedic silence after a fail and tension
  pauses.
- **Live talk is not a script.** "chalo chalo chalo", a shout said three times, a question asked again: no retakes. Take out only a sentence
  he clearly starts again.
- What the game's characters say is the story: never cut into a line of theirs, never cover one.
- The game's own sound plays through scares and cues; the voice comes back after. Game and voice are one sound: a soft fade at each cut,
  at a quiet moment.
- **Three views (EK-028):** the game with his webcam where it is (normal), his face large for 1-3 s on a big reaction (a real laugh, a
  shock, just after a fail), the game closer (120-150 %) on what he points at. Never before the fail's title was read; a line of the game's
  characters stays readable, and a closer picture never cuts one off. A made-up reaction is worse than a missed one. A calm moment gets nothing.
- **How his face gets large (EK-030, measured in edited videos):** the whole picture moves to his webcam, the game stays in it. A laugh or a
  joke: it glides (a third of a second). A scream, a crash, rage: it jumps. Dread, a stare before it goes wrong: it creeps for 2-3 s and is there
  when it happens. His face big in the middle over the blurred game only for the one or two strongest moments. At most three a
  minute, 6 s apart; two laughs close together are one. Vary them: the same movement every time looks like a machine.
- A dry line said with a straight face may go black and white, at most once in 3 minutes.
- A large face from a small webcam is soft: at most about half the picture's height.
- **His gaming card wins (EK-037)** over the numbers here, line by line, where he said yes to one (`style gaming`; the input says "made with his gaming
  card"). Code keeps these numbers; which moments deserve one stays your choice.
- **The fun (EK-040, measured in eight very popular videos):** few things, on the right second. It happens, about a second passes, his face gets large, and
  then at most one thing more. A meme says again what he just said (0.7 to 2.6 s, the video waits). Silence, or a grey frozen picture with what he thinks,
  right after a fail or an embarrassing sentence is the strongest of all. One running joke (3 to 5 times, always the same) beats ten different ones.
  A moment that is funny by itself is left alone, the setup and the waiting stay whole, nothing in a sad scene.
- **Made to entertain (EK-041; every video from a stream, unless he says "walkthrough"):** no number of memes, more or none, the moment decides. Name the kind of
  moment first (fail, fake sad, chase, waiting, roast ...), then one of its three usual choices (docs/knowledge/gaming.md, "Entertainment videos"). A meme speaks for
  somebody (label "Chat", "Me"). Music comes and goes with its moment, never under the whole video. A joke has a sound, unless the silence is the joke. Nothing over his
  words or before his own reaction. Gaali, politics and delicate jokes stay as he said them; a delicate one is named on the storyboard (polish.json "look_first"). 20 seconds with nothing get something, or go.
- **A video from a whole stream (EK-030):** one game, one story, in the order it happened (only the opening peeks ahead); a setup stays with its
  payoff; the strongest scene is in; it ends right after the payoff, no goodbye. Loud is a hint, not a reason. Inside a scene about half
  stays: driving, looting, a second explanation go when both sides still make sense. Short gaps with nothing said and nothing happening go too.
- Show progress on screen ("Attempt 3"); a shape: cold-open payoff 5-12 s, setup, attempts, turning point, payoff,
  next tease.
- Sound effects quiet and few; heavy hits only at key moments.

## documentary (storytelling)
- Find the story in the material (beginning, middle, end); emotion decides between takes.
- Cover interview cuts with B-roll or a second angle (bare jump cuts look unpolished here); cut on movement.
- Photos come to life with a slow move; names, places and dates as lower thirds.
- Music subtle; stop it as the key line lands; sometimes no music at all. Freeze frames and slow motion only for the
  biggest moment.
- **Only a voice (EK-032):** the pictures are the video: one per thought, 3-9 s, no second without one; the kinds mixed (a painting, the place
  today, a page, a map, an object), at most three of one kind in a row; each still moves slowly, towards what the words are about.
- **Old pictures first,** from museums and Wikimedia Commons, with the year they were made when it is not the story's own time; a film or serial
  scene only when nothing old shows it, with its name and year on screen. Never a prophet's or a Guru's picture by our choice.
- **Maps where the viewer must know where** (2-3 in 10 minutes): every border, place and way with a source, "about" when it is not exact, no border when
  nobody knows; India's outline only from EditKaro's own file.
- A card for the first time a year or a place comes up; one line of years or days that comes back further along. Only what he says.
- War, death and prayer: no joke, no sound effect, the music down.

## Vertical videos (Shorts, Reels; any kind, 9:16)
- The first 1-2 seconds decide: open on the hook line or the payoff, never a greeting; one idea per video, under ~60 s.
- Captions burned in (they play muted): short chunks, high enough to clear the apps' buttons and names (EditKaro
  does this by default for vertical videos).
- Keep everything inside the clear area: about x 90-930 and y 200-1560 on 1080 x 1920 (the right edge has the
  buttons, the bottom the names and captions, the top a bar). Pop-ups go high up and centred.
- Keep the face on screen: a landscape clip becomes a band across the half away from the face (not a full-screen
  cover), unless the clip is the point (then full screen, briefly).
- Faster than landscape: something changes every 2-4 s (a punch-in, a band, a caption beat); no dips to black, no
  long music intros; end on the payoff, no outro card longer than 2-3 s.

## short-story (short motivational or story video)
- Hook within the first seconds; one emotional idea; build the sound first (voice, music), then the pictures.
- Shape the music to the arc; silence for the turn; slower, gentler cuts for serious stories.
- Change the picture at least every ~10 s; one surprise (a freeze, a sudden silence) at most once or twice.
- Vertical versions: 1080x1920, under ~60 s, captions burned in.
