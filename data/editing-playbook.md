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
   or a visible "thinking" moment. Hinglish "matlab / basically / toh / na" are words, not fillers, unless clearly
   empty.
7. **Keep the breath before a sentence**; lower a loud breath rather than delete it.
8. **A line said twice: keep the last complete, fluent take** (right about 95 % of the time); choose an earlier take
   only when it is clearly better (energy, no stumble), and say why. Even a short line said twice in a row that could
   pass for emphasis ("and there is endless possibilities. And there is endless possibilities."): most creators who
   record in one take never say "retake", they just say the line again to get it right, so keep the last (EditKaro's
   first creator works this way). **A fumble the creator calls intentional stays** ("that was intentional", "maine
   jaan-boojh ke bola"): a joke may live in it. The cold open and every later use of that passage come from the cut,
   so they follow it.

### Jump cuts
9. On YouTube talking heads jump cuts are fine if they look deliberate; in documentary or serious pieces, cover them.
   A small head move: plain cut. A medium move: change the framing (punch-in). A big move or several jumps together:
   B-roll, starting a moment *before* the jump.

### B-roll
10. **Show exactly what is said, starting on the word** (never seconds later); if nothing fits, stay on the face.
    Generic "mood" footage and interesting-but-unrelated clips make viewers understand less. **On the explanation,
    not the mention** (the owner, 2026-12-12): "hamne Star Wars mein dekha hai, Darth Vader versus Obi-Wan": the clip
    shows what happened (Darth Vader and Obi-Wan, both), not just "Star Wars", and it plays for that whole half of the
    sentence, from "Star Wars" to "Obi-Wan" (his second word on it: "this full line should contain the same length of
    clip"). Only when the name is the whole point does the clip come on the name alone. Read the whole sentence first;
    never react to a keyword.
10a. **Every character, person or film he names gets a picture** (the owner, 2026-12-12: "if we are talking about any
    specific character name in the video, we should add a B-roll for that"): the first time, at least a short clip or
    a corner picture (on a joke line), even when the line moves on quickly; later mentions only where they explain
    something. A name with nothing findable gets a purple card, never a skip.
10b. **Two kinds of clip** (the owner's "Type A" and "Type B", 2026-12-12). Ask two questions before every clip:
    - **Is he describing a specific event, action or scene?** ("Wanda kills Professor X", "Wanda makes chowmein out of
      Reed Richards", "Thor stops with Odin force"): show **that exact scene**, whatever the video's mood. The words'
      meaning decides the moment: "Loki in his peak form" is Loki on the throne of the multiverse's tree holding its
      branches, not any Loki clip (not him in handcuffs).
    - **Is he only introducing or talking about a person or character?** Show footage that fits **the video's mood**,
      not the character's most dramatic scene. In a playful or parody video (a fan's "my favourite heroines" list):
      smiling, having fun, cute moments, behind-the-scenes, interviews, aesthetic shots, playful interactions; never
      crying or a grim fight under a cheeky line. In a serious video, the other way round.
    - **A joke about someone gets a funny clip of them** (the owner: "Doctor Strange, ghee khatam hai": a short clip of
      Doctor Strange losing or panicking, beaten by Wanda), and **a reference to a well-known moment gets that moment**
      ("Avengers lose without Hawkeye": the end of Infinity War, the heroes sad), short.
10c. **A clip starts and ends on its subject:** no studio logo or title card ("Marvel Studios"), no shot of another
    film or character at its edges; trim inside the scene (the owner, 2026-12-12).
11. **How long:** a quick fact 2-4 s; a process as a chain of 1.5-3 s shots; an emotional or story shot 6-10 s. Never
    under ~1 s unless it is a deliberate flash. **A clip on an explanation lasts the whole explanation** (the owner,
    2026-12-12, twice: a 5 s explanation got a 2 s clip): match the clip to the explaining words (`until`), with a
    stretch that shows it the whole time: a scene, a source that stays on the same thing, or a chain of shots of it.
12a. **Face first** (the owner, 2026-12-12: "my talking-head footage should remain the primary visual ... B-roll is
    supposed to support my narration, not completely replace my presence on screen"). His accepted edit, after one
    version with too many clips and one with too few ("a little bit less than that, a little bit more than now"):
    his face on screen about 60 % of the video (clips 40 %), at most about 55-60 % clips in its busiest minute, no
    run of clips over about 8 s; the face comes back between clips. `broll --place` NOTEs a minute over 60 %, a run
    over 10 s, a face under 50 %. Liking one kind of clip (behind-the-scenes) is never a reason to cover a whole
    explanation with it.
12. **Keep the face** for emotion, jokes' punchlines, strong opinions said to camera, and the verdict. Also where he
    talks with his hands and his expressions carry the joke (the owner: "removing my face reduces the impact"): a
    picture there goes small, in a corner beside his head and away from his hands (`"layout": "corner"`), never full
    screen. A clip of another shape (portrait, square, black bars) is shown whole over a blurred copy of itself,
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
    **A change he asks for a passage that also plays in the cold open changes only the place he points at** (the
    owner, 2026-12-12: "the edit I asked for is only for the Mystique part which comes later ... the hook was fine the
    way it was"): the cold open keeps its own look (`cut.json` opening `"tail"`, `"ring_style_cold_open"`) unless he
    names the hook.
20. **Re-hook** around minutes 3 and 6 of a long video: a new question, a reveal, a turn; keep the back half strong.
21. **End fast:** once the last value is given, only the call to action; no long recap or goodbye. Leave 5-20 s for
    YouTube's end screen (videos of 25 s or more).
22. **Structure:** beats linked by "but" or "therefore", not "and then"; anything that serves no beat goes ("kill your
    darlings"). Chapters for explainers, tutorials, reviews and podcasts: first at 0:00, at least 3, each at least 10 s.

### Sound (what to plan for; code does the levels)
23. **Clean sound beats fancy pictures:** viewers forgive weak pictures long before bad audio.
24. **Music:** only where the kind of video uses it; 15-20 LU under the voice while speaking, 6-10 under in pauses of
    2 s or more, 0-4 under when alone; no lyrics under speech; change it at section changes, end it on a phrase; stop it
    as a key line lands.
25. **Sound effects:** few, each with a reason (a joke, a reveal, a transition); never on top of a key word or the
    punchline itself; set clearly under the voice. Risers only before a real reveal.
25a. **What the owner liked (doom-team, 2026-12-12):** a small animation on a gesture or a "simp" moment (hearts out
    of hands making a heart, a soft pink glow with hearts on "Wanda forever", a beating heart on "what my heart says"),
    1-2 s, with a fitting sound ("awww"); never so many that they feel overdone ("if it over exaggerates, just leave
    it"). A song that ends the video plays whole and **about as loud as the voice** (he couldn't hear it at an
    effect's level), the last frame held until it ends; his voice may drop under a closing joke's sound.

### Picture (to notice and report)
26. **Judge exposure on the face, not the frame:** skin roughly 55-70 IRE for light skin, 40-60 for brown, 25-45 for
    dark; blacks near 0, highlights under 100; skin hue on the skin-tone line, never toward green.
27. **Fix order:** exposure, then white balance (correct part of the way, keep the room's mood), then contrast, then
    saturation; never desaturate to hide a cast. Clipped highlights can't be recovered.
27a. **A busy room behind the talking head is blurred by default** (the owner, 2026-12-12: "if the background is not
    purely plain, then we should apply the blur filter by default, and only when the user asks not to, we don't"):
    `blur --check` measures the room; only his talking clips, never B-roll or a shot with no one in front of the
    camera; his edges, hair and hands stay sharp. A plain wall stays as it is.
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
34. **Sarcasm and asides keep the face:** a corner picture, a quick zoom or a deadpan hold, not a full-screen clip.
    A "contradiction cut" (he says "I'd never ...", the next picture shows it happening) when that footage exists.
    Never explain a joke with text.
35. **Lists and rankings ("my top 6"):** item 1 (or a tease of the best) inside the first 30 s; every item opens the
    same way on screen (its number and name, said and shown, 3-6 s) but with different pictures, and no two items
    start alike; items about the same length, the best a little longer; a short re-hook before the last 2-3 items;
    the last item gets the strongest proof. Each item a chapter.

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
- A name lower third on each person's first close-up. Music only as a sting at segment breaks and very low under the
  outro.

## gaming (let's play, stream highlights)
- Cut anything that doesn't change the story: loading, travel, menus, repeated failures, commentary narrating the
  obvious. Keep comedic silence after a fail and tension pauses.
- The game's own sound plays through scares and cues; the voice comes back after.
- Zoom (120-150 %, 1-3 s) onto what matters (the kill feed, the funny detail) or the facecam on big reactions only.
- Show progress on screen ("Attempt 3"); a shape: cold-open payoff 5-12 s, setup, attempts, turning point, payoff,
  next tease.
- Sound effects quiet and few; heavy hits only at key moments.

## documentary (storytelling)
- Find the story in the material (beginning, middle, end); emotion decides between takes.
- Cover interview cuts with B-roll or a second angle (bare jump cuts look unpolished here); cut on movement.
- Photos come to life with a slow move; names, places and dates as lower thirds.
- Music subtle; stop it as the key line lands; sometimes no music at all. Freeze frames and slow motion only for the
  biggest moment.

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
