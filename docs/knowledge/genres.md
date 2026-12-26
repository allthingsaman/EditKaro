# Genre playbooks and the professional workflow (research for EditKaro)

Researched 2026-11-24. Plain-English rules for editing each kind of video, then the workflow, the
YouTube-specific facts and an amateur-vs-pro checklist.

How to read a rule:
- **Rule** (do this).
- *Why*: one line.
- *Apply*: what an automated editor can detect and change.
- *Src*: source keys in [brackets]. The full list is at the end ("Sources read").
- *Conf*: "widely agreed" (two or more independent sources) or "one source".
  "derived" means my own inference from the sources, with no direct source.

## 0. Findings first

1. **No source gives a measured cut rate per genre.** I searched for one and found none. The only
   numbers anyone gives are rules of thumb:
   - a visual change at least every ~10 s on social [HOOK-TIPS];
   - punch in to 110-120 % "every few cuts" [TH-GUIDE];
   - montage shots of ~1 s [VLOG-STRUCT];
   - text match-cuts starting at ~8 frames and speeding up [DOC-STYLE];
   - re-engage at ~3 min and ~6 min [BIG-MEMO].
   Pace should come from the content (new information, emotion, action), not from a timer. Every
   source on pacing says that one steady tempo, fast or slow, loses viewers [EDIT-OFF][STORY-5][TRAVEL-EDIT].
2. **Over-editing is now a recognised mistake.** Experienced editors and critics push back on
   "retention editing" with constant zooms, shakes and sound effects. What holds viewers is being easy
   to follow, with a clear story and visible stakes. Motion belongs only where the frame is static
   [RET-FEEDBACK][RET-TRUTH][MISTAKES-10].
3. **Visuals must match the words, at the same moment.** Learning research shows that interesting but
   irrelevant clips make people understand less (18 of 19 experiments). Showing the picture at the
   moment the words name it is the strongest effect measured (effect size 1.31) [LEARN-RES]. A
   professional editor's feedback says the same: "do not show stuff that's not related to what I'm
   saying" [RET-FEEDBACK].
4. **Second-language viewers benefit from on-screen text.** Adding text to narrated graphics usually
   doesn't help, but the effect reverses when the words are in the viewer's second language [LEARN-RES].
   That matters for Hindi/Hinglish/English audiences and supports always-on captions.
5. **Phone footage needs two technical fixes before editing.** Phones record variable frame rate
   (seen in forum threads only), which makes sound drift out of sync. Phones also often record HDR,
   while YouTube's SDR standard is BT.709 [YT-ENC].

## 0b. Picking the playbook (derived)

None of the sources covers this. It is a starting point for automatic genre detection.

| Signal | Likely genre |
|---|---|
| One face, mostly facing the camera, steady shot, speech above 80 % of the time | talking head / commentary |
| Many locations, walking or handheld movement, outdoor light, speech below 50 % | vlog / travel |
| A screen recording (UI text by OCR, a cursor), voice-over without a face, or a small face box | tutorial |
| Diagrams or slides, many technical nouns, "first / second / step" | educational / explainer |
| 2-3 faces, turn-taking between voices, fixed cameras | podcast / interview |
| A game HUD, game sound beside a mic, a webcam box | gaming / stream |
| A product in hand, close-ups, words like "price, battery, camera, unboxing" | product review |
| Archive stills, maps, interviews with several people, narration | documentary |
| Under 3 min, music-led, one emotional arc, stock or B-roll heavy | short motivational / story |

Mixed videos are normal: a review vlog, say, or a podcast with screen shares. Choose a playbook per
**segment**, not per video.

---

## 1. Talking head / commentary / opinion

1. **Cut every gap longer than a breath.** That covers pauses, restarts, "um", and the dead air
   before a retake. Then add a short audio crossfade at every cut.
   - *Why*: dead air is where talking-head viewers leave, and a hard audio cut clicks.
   - *Apply*: use word timestamps and silence detection to remove gaps above a per-creator
     threshold. In the Resolve timeline, put a 2-frame audio cross-dissolve on every speech cut.
     None of the sources gives a gap threshold in seconds, so tune it per creator.
   - *Src*: [TH-GUIDE] "cut every gap longer than a breath"; [RET-FEEDBACK] wants "none" of the gaps, no
     breaths, and a 2-frame cross dissolve on every cut; [MOOC-STUDY] says edX producers remove "umm",
     "uhh" and pauses.
   - *Conf*: widely agreed (the crossfade detail: one source).
2. **Keep purposeful pauses.** Keep the beat before a punchline, the beat after a big claim, and the
   beat before a complex point.
   - *Why*: some silence carries meaning or lets the viewer catch up.
   - *Apply*: don't trim a pause that comes right before a laugh line, a reveal, or a sentence
     starting "but / lekin / par". Cap such a kept pause at about 0.5-0.8 s (derived).
   - *Src*: [SCREEN-2] keep pauses "before a complex step or after an important explanation";
     [LETSPLAY] "comedic silence"; [STORY-5] "a silence can be really strong".
   - *Conf*: widely agreed.
3. **Keep the last complete take of a repeated line.**
   - *Why*: creators restart sentences on purpose; one talking-head guide's method is to pause for 2 s, then say
     the whole sentence again.
   - *Apply*: find repeated word sequences separated by a pause and keep the final complete one.
     Cut after the last word of the kept take so the sentence lands.
   - *Src*: [TH-GUIDE].
   - *Conf*: one source.
4. **Change the framing on jump cuts.** Alternate between about 100 % and 110-120 % scale "every few
   cuts", and keep bigger punch-ins for emphasis only.
   - *Why*: two shots in a row with the same framing look like a mistake ("match frames"); a size
     change hides the jump. A punch-in also adds intensity.
   - *Apply*: alternate the scale on consecutive talking-head pieces. Use 125-140 % only on emphasis
     lines (derived).
   - *Limits*: never push past the source's real resolution. 4K footage on a 1080p timeline leaves
     room; 1080p phone footage softens above about 115 %.
   - *Src*: [TH-GUIDE] "punch in to 110 or 120 percent every few cuts", shoot 4K and edit 1080;
     [MISTAKES-10] vary subject size; [VLOG-STORY] the vlogger's quick zoom to intensify a moment; [SCREEN-1] "don't
     zoom in too far, or the quality will go down".
   - *Conf*: widely agreed.
5. **Add motion only where the picture is static.** Don't zoom or shake a frame that already
   moves, and use no flashy transitions.
   - *Why*: viewers "do not care" about fancy moves; what they want is easy to follow. Over-editing
     reads as amateur.
   - *Apply*: before adding a zoom or a slow pan-and-zoom move, measure the motion in the shot (optical flow
     or frame difference). Skip the move if the shot already has motion. Use plain cuts by default.
   - *Src*: [RET-FEEDBACK] "whenever there's already motion, you don't really need to add extra motion";
     [RET-TRUTH]; [MISTAKES-10] "tacky transitions".
   - *Conf*: widely agreed.
6. **Every cutaway must show exactly what is being said, starting on the word.** If no B-roll
   matches, stay on the face.
   - *Why*: irrelevant visuals pull attention away and lower understanding. A matching visual at the
     same moment is the strongest effect measured.
   - *Apply*: build the B-roll query from the exact noun or claim in the sentence. Put the clip's
     in-point on that word's timestamp. Don't use "generic mood" footage.
   - *Src*: [RET-FEEDBACK] (the "medic" zoom was wrong; the clocks on "taking me ages" were right); [LEARN-RES]
     coherence 18 of 19 tests, temporal contiguity effect 1.31; [VLOG-STORY] "associative cut".
   - *Conf*: widely agreed.
7. **Zoom into the thing that matters, and put each new element where the eye already is.**
   - *Why*: viewers look at motion and at the centre. If they have to search the frame after a cut,
     they get tired.
   - *Apply*: set the zoom anchor to the subject's box (face, text being read, product), not to the
     frame centre. Place pop-up text near the face or the centre. Keep the next visual element in
     the area of the previous one.
   - *Src*: [RET-FEEDBACK]; [TRAVEL-EDIT] "a consistent point of interest".
   - *Conf*: widely agreed.
8. **Put the reason to watch in the first two sentences.** Cut every greeting or warm-up before
   it, and put branding and the logo after the hook.
   - *Why*: YouTube's "intro" metric is the share of viewers still watching at 30 s.
   - *Apply*: delete openers such as "hi guys, welcome back". If the strongest line comes later, use
     it as a cold open (see podcasts, rule 6).
   - *Src*: [TH-GUIDE]; [YT-15S] "share your channel branding later"; [YT-HOOK] "within the first five
     seconds the viewer knows exactly what this video will be"; [YT-RET].
   - *Conf*: widely agreed.
9. **Re-hook during the video.** Bring in a new question, reveal or turn every few minutes (a very
   large channel's leaked memo places these at about 3 min and 6 min), and keep the back half strong.
   - *Why*: the audience lulls after the first minutes, and "many videos died from weak back
     halves".
   - *Apply*: scan the transcript for stretches over 2-3 min with no new claim or example. Mark them
     for a pattern break: a chapter card, a question on screen, or a B-roll sequence.
   - *Src*: [BIG-MEMO].
   - *Conf*: one source.
10. **Vary the pace on purpose.** Mark the big moments and the quiet ones, speed up toward the big
    ones and relax after.
    - *Why*: "monotonous pacing at any speed will disengage your audience", and random tempo
      changes look amateur.
    - *Apply*: compute cuts and visual changes per 30 s, and check that the curve has peaks at the
      key lines. Avoid a fixed rule like "zoom every N seconds".
    - *Src*: [EDIT-OFF]; [STORY-5]; [TRAVEL-EDIT].
    - *Conf*: widely agreed.
11. **Don't manufacture stakes.**
    - *Why*: tension set up and resolved in one cut feels hollow; character, story and emotion carry
      the video.
    - *Apply*: never add "suspense" text or sound effects to ordinary moments, and keep the
      creator's argument complete.
    - *Src*: [RET-TRUTH]; [RET-FEEDBACK] (a clear story, stakes and goal matter more than effects).
    - *Conf*: widely agreed.

## 2. Vlog (day-in-the-life, travel)

1. **Give it a three-part shape.** That means setup or goal, then the problem or journey, then the
   resolution. Open with a timelapse or a preview of a later moment.
   - *Why*: a vlog without an arc is "a list of stuff that happens".
   - *Apply*: find the goal line ("aaj hum ... jaa rahe hain" / "today we're...") and the payoff.
     Put a 3-8 s preview of the payoff at the start (derived length).
   - *Src*: [VLOG-STRUCT]; [STORY-5] (beginning, middle, end).
   - *Conf*: widely agreed.
2. **Skip routine the viewer can infer.** Leave out getting ready, walking to the car and parking.
   Cut away mid-sentence once the meaning is clear.
   - *Why*: it shortens the video, speeds the pace, and lets viewers fill the gap.
   - *Apply*: treat stretches with no speech and little new scenery as transit. Compress each to one
     or two shots or a timelapse. End a scene a few words early when the next scene completes the
     thought.
   - *Src*: [VLOG-STRUCT]; [VLOG-STORY] the vlogger's "cut-off".
   - *Conf*: widely agreed.
3. **Turn long tasks into a fast montage, and drop good shots that slow it down.**
   - *Why*: shots of about 1 s keep the edit moving, and the montage shows progress.
   - *Apply*: for cooking, packing or driving, pick 4-10 visually distinct moments of 0.5-1.5 s
     each, with an action landing on a music beat. Keep the strongest shot of each kind and drop the
     rest.
   - *Src*: [VLOG-STRUCT] "shots that appear for only a second"; [VLOG-STORY] the vlogger's quick montage;
     [STORY-5] "kill your darlings".
   - *Conf*: widely agreed.
4. **Carry speech across a change of place.** Start a sentence in one location and finish it in the
   next (J and L cuts).
   - *Why*: the overlapping sound glues the scenes together and hides the jump in place.
   - *Apply*: at a scene change, start the next clip's audio 0.3-1 s early (J-cut), or let this
     clip's audio run over the new picture (L-cut).
   - *Src*: [VLOG-STORY] "the continuous thought"; [DOC-TIPS] J and L cuts.
   - *Conf*: widely agreed.
5. **Layer real sound under B-roll, and use sound to lead into the next scene.** Examples: waves,
   traffic, birds, or rain sound before the downpour shot.
   - *Why*: sound makes viewers feel present and joins shots together better than the shots do.
   - *Apply*: keep each clip's own sound at a low level under the music instead of muting it. Put a
     sound effect or ambience across scene changes.
   - *Src*: [TRAVEL-EDIT]; [STORY-5] "audio transitions".
   - *Conf*: widely agreed.
6. **Pace in waves.** Start slow, build energy, ease back, then maybe build a second time. Music
   sets the heartbeat; silence can reset attention.
   - *Why*: all-fast tires viewers, and all-slow bores them.
   - *Apply*: choose music sections and shot lengths per story beat, and drop the music for one
     quiet moment.
   - *Src*: [TRAVEL-EDIT]; [STORY-5].
   - *Conf*: widely agreed.
7. **Land actions on the beat instead of cutting on every beat.** A door closing, a step into
   frame or a raised eyebrow should hit the beat.
   - *Why*: cutting on every beat gets repetitive fast.
   - *Apply*: run beat detection on the music, then nudge cut points so a motion peak in the clip
     lands on a beat.
   - *Src*: [STORY-5].
   - *Conf*: one source.
8. **Give static shots slight movement when they sit next to handheld shots, and animate stills.**
   - *Why*: a locked-off shot between moving shots "looks like garbage" (the source's words).
   - *Apply*: if a shot's motion is near zero and its neighbours move, add a slow 3-5 % push or
     drift (derived amount).
   - *Src*: [TRAVEL-EDIT]; [DOC-TIPS] a slow pan and zoom on photos.
   - *Conf*: widely agreed for stills; one source for video.
9. **Use in-camera transitions as cut points.** Examples: the camera set down or picked up, or a
   hand over the lens.
   - *Why*: they are natural, invisible joins.
   - *Apply*: detect frames that go dark or blur fully and cut there.
   - *Src*: [VLOG-STORY].
   - *Conf*: one source.
10. **At a new place, establish it, then move closer.** Go from a wide view to the action to the
    details.
    - *Why*: viewers need to know where they are before the details mean anything.
    - *Apply*: when the GPS, scenery or light changes, start the scene with the widest clear shot
      available.
    - *Src*: [INTERVIEWS] (an optional wide shot to establish the place, said of interviews). Travel
      guides say the same but were seen only as search snippets.
    - *Conf*: one source read.

## 3. Tutorial and screen recording

1. **Show the finished result in the first seconds, then teach.**
   - *Why*: the viewer sees what they will be able to make, which is the reason to stay.
   - *Apply*: take a 3-6 s clip of the end state (final design, working app) and put it first,
     with a title.
   - *Src*: [YT-15S] "a sneak peek of what the finished product will be"; [YT-HOOK].
   - *Conf*: widely agreed.
2. **Cut setup, private information, failed attempts, long loading screens and pauses spent
   searching for controls.**
   - *Why*: none of it helps the viewer learn; it only costs them time.
   - *Apply*: treat a frozen screen with no speech as dead time: cut it, or speed it up if the
     viewer needs to see that time passed. OCR the screen for emails, keys, phone numbers and
     notifications, then blur them.
   - *Src*: [SCREEN-2]; [LETSPLAY].
   - *Conf*: widely agreed.
3. **Speed up slow manual steps instead of deleting them.** Fit the screen clip to the length of
   the sentence that explains it.
   - *Why*: viewers can still see the process, but faster; the slow part "gets boring very, very
     quickly".
   - *Apply*: if a screen action outlasts its narration, retime it to the narration's length.
     Cap the speed-up at about 4-8x so the steps stay readable (derived).
   - *Src*: [SCREEN-TIPS] (rate-stretch the clip to match the narration); [UNBOX] speed up slow
     sections.
   - *Conf*: widely agreed.
4. **Never leave the full desktop on screen while talking about a small control.** Zoom to the
   area being discussed with an animated zoom, not a hard cut.
   - *Why*: small UI is unreadable on phones, and a busy screen confuses viewers. An animated zoom
     shows where the close-up sits in the whole screen.
   - *Apply*: build the zoom box from the cursor position, click events, and the words in the
     narration matched against OCR. Ease in and out over about 0.3-0.6 s (derived). Choose the
     largest zoom that keeps source pixels at or above output pixels.
   - *Src*: [SCREEN-TIPS]; [SCREEN-1] "animate your zoom"; [RET-FEEDBACK] (zoom to the main subject).
   - *Conf*: widely agreed.
5. **Highlight the item being discussed** with a box, an arrow or highlighted text, and move the
   box as the narration moves down a list. Keep it sparing.
   - *Why*: signalling helps people learn (26 of 28 tests; visual signals 11 of 12), most of all
     when used sparingly.
   - *Apply*: when the narration names a word visible on screen (by OCR), draw a rectangle on it
     while it is spoken. Use at most one active highlight at a time.
   - *Src*: [SCREEN-TIPS]; [LEARN-RES] signalling; [RET-FEEDBACK] (text highlighting praised).
   - *Conf*: widely agreed.
6. **Don't make the cursor teleport.** Avoid cuts in the middle of a mouse move. If the cursor
   wanders, freeze the frame.
   - *Why*: the eye follows the cursor, and a jump makes viewers search the screen.
   - *Apply*: move cut points to moments when the cursor is still. Hold a freeze-frame over
     narration when the cursor wanders without purpose.
   - *Src*: [RET-FEEDBACK] ("freeze the clip so the cursor doesn't move").
   - *Conf*: one source.
7. **Add chapters and step titles.**
   - *Why*: tutorial viewers watched only 2-3 min of a tutorial, whatever its length. They rewatch
     and skim, so they need signposts.
   - *Apply*: at each step change, write a chapter timestamp and show a short title card or corner
     label ("Step 3: Export").
   - *Src*: [MOOC-STUDY] ("for tutorials, add support for rewatching and skimming"); [YT-CHAP].
   - *Conf*: widely agreed.
8. **Use only cuts, fades and dips to black or white.** The default length is about 1 s, and every
   effect needs a purpose.
   - *Why*: decorative transitions distract from the content.
   - *Src*: [SCREEN-1]; [MISTAKES-10].
   - *Conf*: widely agreed.
9. **Check the captions** for technical terms, names, punctuation and timing.
   - *Why*: speech recognition gets product and command names wrong.
   - *Apply*: build a glossary from on-screen OCR text and fix caption words to match it.
   - *Src*: [SCREEN-2]; [YT-CAP].
   - *Conf*: one source each.
10. **Remove noise, keep the level steady, and keep music well under the voice.**
    - *Src*: [SCREEN-1]; [MISTAKES-10].
    - *Conf*: widely agreed.

## 4. Educational / explainer (graphics, diagrams, chapters)

1. **Break the content into chunks under 6 min.** Use chapters, or separate videos for long
   lectures.
   - *Why*: median engagement was at most 6 min whatever the video's length (6.9 million sessions).
     Segmenting helped in 7 of 7 tests.
   - *Apply*: put chapter boundaries at topic shifts. In a long video, add a recap or title card at
     each boundary.
   - *Src*: [MOOC-STUDY]; [LEARN-RES] segmenting.
   - *Conf*: widely agreed.
2. **Delete interesting but irrelevant material.** That covers side facts, decorative clips and
   background music under dense explanation.
   - *Why*: excluding it improved learning in 18 of 19 tests (effect 0.86). Short video clips of
     lightning added to a lightning lesson made learning worse.
   - *Apply*: in explainer segments, use only B-roll that depicts the mechanism being explained.
     Keep music very low or off while a process is explained.
   - *Src*: [LEARN-RES] coherence.
   - *Conf*: widely agreed (a research review).
3. **Show each graphic at the same moment the words describe it.** Not before, not after.
   - *Why*: this was the largest effect in the review (8 of 8 tests, effect 1.31).
   - *Apply*: put each graphic's in-point at the timestamp of its key word. Hold it until the
     explanation ends.
   - *Src*: [LEARN-RES] temporal contiguity.
   - *Conf*: widely agreed (a research review).
4. **Put labels next to the part they name**, not in a caption bar at the bottom.
   - *Why*: 9 of 9 tests, effect 0.82.
   - *Apply*: anchor the label to the diagram part or object box, and draw a leader line if needed.
   - *Src*: [LEARN-RES] spatial contiguity.
   - *Conf*: widely agreed (a research review).
5. **Signal the structure.** Show an outline at the start and a heading per part, highlight key
   items, and add stress or pointer words ("first, second").
   - *Why*: 26 of 28 tests, effect 0.70.
   - *Apply*: generate an agenda card from the chapters, a section title at each chapter, and a
     highlight on the key term the first time it is said.
   - *Src*: [LEARN-RES] signalling.
   - *Conf*: widely agreed (a research review).
6. **Over graphics, show keywords rather than the full narration.** But keep captions for
   second-language viewers.
   - *Why*: full on-screen text over narrated graphics barely helps (effect 0.10). The effect fades
     or reverses when the text is short, the pace is slow, or the language is the viewer's second
     language.
   - *Apply*: diagram labels get 1-4 keywords. Keep subtitles in their own zone for Hinglish and
     English audiences.
   - *Src*: [LEARN-RES] redundancy and its boundary conditions.
   - *Conf*: one source (a research review).
7. **Define key terms before the process.** For example, a 5-10 s "what is X" card before "how X
   works".
   - *Why*: 10 of 10 tests, effect 0.78.
   - *Apply*: when a new technical term is followed by a multi-step explanation, insert a short
     definition card at its first mention.
   - *Src*: [LEARN-RES] pre-training.
   - *Conf*: one source (a research review).
8. **Mix the presenter's face with the visuals.** Use the face for opinion, stories and emphasis,
   and graphics for processes.
   - *Why*: slides mixed with the instructor's head beat slides alone. A static talking head alone
     doesn't necessarily help (4 of 7 tests, effect 0.19).
   - *Apply*: alternate between face and graphics, and return to the face at transitions and jokes.
   - *Src*: [MOOC-STUDY]; [LEARN-RES] image principle.
   - *Conf*: widely agreed.
9. **Don't slow the speaker down.** Remove fillers and pauses instead.
   - *Why*: engagement rose up to 2x with faster, more energetic speakers. A rate of 254 words per
     minute was still easy to follow because the visuals carried the same information.
   - *Apply*: never time-stretch speech slower; tighten gaps as in section 1.
   - *Src*: [MOOC-STUDY].
   - *Conf*: one source.
10. **Keep the picture moving with the explanation** (drawing on screen while explaining, building diagrams). Don't
    hold static slides.
    - *Why*: continuous visual flow engaged viewers more than slides or code screencasts.
    - *Apply*: reveal diagram parts step by step on the matching words, and animate stills slowly.
    - *Src*: [MOOC-STUDY]; [DOC-TIPS].
    - *Conf*: widely agreed.
11. **Use a human voice, not a synthetic one**, if EditKaro ever adds voice-over.
    - *Why*: 6 of 7 tests.
    - *Src*: [LEARN-RES] voice principle.
    - *Conf*: one source.

## 5. Podcast / interview (1-3 people, 1-3 cameras)

1. **Fix everything before cutting.** Sync all angles to the master audio. Correct each angle's
   framing, level and colour. Set the audio chain per mic (compressor, EQ, light noise reduction,
   peak control).
   - *Why*: every clip, short and timeline made later inherits the fixes, and audio fixes are easy
     to forget once cutting starts.
   - *Apply*: sync by audio cross-correlation. Apply the crop and rotation per angle once, and match
     angles to one colour reference.
   - *Src*: [MULTICAM]; [POD-EXPORT]; [POD-EDIT] (colour temperature match, sync check).
   - *Conf*: widely agreed.
2. **Keep the camera on the active speaker**, and switch to the wide or two-shot when both talk,
   overlap or laugh together.
   - *Why*: viewers want to see who is talking; the wide covers cross-talk.
   - *Apply*: run voice activity per mic (or diarization), and map overlap to the wide.
   - *Src*: [MULTICAM] (automatic multicam, wide "if we're both talking"); [POD-VIDEO].
   - *Conf*: widely agreed.
3. **Don't chase every word.** Ignore short interjections ("yeah", "haan", "right"), hold a
   listener's shot for a few seconds, and cut a little before or after a question/answer
   boundary, not exactly on it.
   - *Why*: chasing makes the edit restless, and cuts exactly on the boundary look stilted.
   - *Apply*: ignore speaking turns shorter than about 1-1.5 s. Use a minimum shot length of about
     2-3 s. Offset each speaker cut by 0.2-0.5 s from the voice change (all derived numbers;
     the source says "a few seconds").
   - *Src*: [INTERVIEWS] "do not 'chase' the person speaking".
   - *Conf*: one source read (search snippets from other podcast guides agree).
4. **Use reaction shots on purpose.** Cut to the listener's face after a strong line, step back
   1-2 s to catch the reaction starting, and use reactions to hide cuts in the speaker's audio.
   - *Why*: reactions make a moment land, and they also cover removed speech.
   - *Apply*: score listener frames for expression change (smile, laugh, raised brows). After
     punchlines or surprising claims, insert a 1-3 s reaction. Lay reaction cutaways over cuts
     inside a long answer.
   - *Src*: [REALITY-TV]; [INTERVIEWS] ("noddies" cover removed sections); [DOC-TIPS] (cover filler cuts
     with a second angle).
   - *Conf*: widely agreed.
5. **Never sit on one shot all episode.** With one camera, make virtual angles by cropping
   (wide / medium / close).
   - *Why*: a fixed grid makes every edit "glaringly obvious".
   - *Apply*: on a single 4K wide, alternate the crops at speaker changes and on emphasis.
   - *Src*: [POD-VIDEO]; [TH-GUIDE] punch-ins.
   - *Conf*: widely agreed.
6. **Open with a 15-40 s teaser of the best moment, labelled "coming up".** Then open on the wide
   shot to show the room, then the introductions. Skip long intros.
   - *Why*: the teaser hooks the viewer; the wide shot orients them.
   - *Apply*: pick the strongest self-contained quote and place it at 0:00 with a small "coming up"
     label. Show the wide for the first few seconds after the teaser.
   - *Src*: [POD-EXPORT]; [MULTICAM] (teaser in front, extra wide shots at the start); [POD-VIDEO] (cold
     open, no long intro); [INTERVIEWS] (establishing shot, then the two-shot, then the guest's close-up
     with a name key).
   - *Conf*: widely agreed.
7. **Show a name lower-third on each person's first close-up**, and show it again after long gaps
   (30-45 min).
   - *Why*: viewers forget who is who.
   - *Src*: [INTERVIEWS]; [DOC-TIPS].
   - *Conf*: widely agreed.
8. **Remove dead air at topic changes and the warm-up chat**, but keep laughs and natural beats.
   - *Src*: [POD-EDIT]; [MULTICAM] (trim to the "big finger point" that starts the show).
   - *Conf*: widely agreed.
9. **Mark segment and ad breaks with the show's logo sting and a short music bump.** Keep music
   very low (about -25 dB in his mix) under the outro.
   - *Why*: it gives a consistent rhythm across episodes.
   - *Apply*: use a channel template with the sting, bump and outro.
   - *Src*: [MULTICAM].
   - *Conf*: one source.
10. **Make clips from one self-contained moment.** Give each a single focus, keep it under about
    60 s, and burn in captions. Long guest monologues and hot takes make the best clips.
    - *Src*: [POD-EXPORT] ("a moment that stands alone ... not more than about a minute", captions);
      [POD-VIDEO] ("singular focus", burned-in subtitles); [MULTICAM] (4-10 teasers per episode).
    - *Conf*: widely agreed.
11. **Check sync over the whole episode, not just the start.**
    - *Why*: long recordings drift, and phone recordings with a variable frame rate drift most.
    - *Apply*: re-check the sync offset at 25 %, 50 % and 75 % of the episode. Convert phone files
      to a constant frame rate first.
    - *Src*: [POD-EDIT]; forum threads on variable frame rate (search snippets only).
    - *Conf*: one source read.

## 6. Gaming / let's play / stream highlights

1. **Cut anything that doesn't change the story.** That means loading, travel, menu housekeeping,
   repeated failure loops, filler cutscenes and commentary that narrates the obvious. Trim to the
   last bit of the voice waveform.
   - *Why*: "unnecessary dead space can really kill the video's pacing".
   - *Apply*: treat no voice plus low game novelty (repeated frames, menu screens by OCR) as a cut.
     Ripple-delete it, keeping the tail of the last word.
   - *Src*: [GAMING]; [LETSPLAY] ("cut anything that doesn't change the story state").
   - *Conf*: widely agreed.
2. **Keep comedic silence after a fail and tension pauses.** Keep loading only if it builds
   anticipation, and keep repeat attempts only when something new is learned.
   - *Src*: [LETSPLAY].
   - *Conf*: one source (vendor).
3. **Watch each funny bit three times and cut it if it no longer works.**
   - *Why*: what feels funny while recording often isn't on later viewings.
   - *Apply*: ask Claude to rank the jokes and drop the weakest; test whether the flow improves
     without them.
   - *Src*: [GAMING].
   - *Conf*: one source.
4. **Let the game sound play through jump scares and audio cues, then bring the voice back.** Lower
   the game sound under speech, especially during explanations.
   - *Why*: the game sound is the payoff at scares, and commentary is the payoff elsewhere.
   - *Apply*: keep separate mic and game tracks (or separate them). Duck the game under voice, but
     lift the ducking at loud game events.
   - *Src*: [LETSPLAY].
   - *Conf*: one source.
5. **Zoom or track onto what matters.** That means the kill feed, on-screen text, the player
   character or the funny detail. Zoom the facecam only on big reactions.
   - *Why*: zooms tell viewers what to focus on; constant zooms numb them.
   - *Apply*: detect HUD events (kill feed by OCR, sudden explosions or flashes) and face-reaction
     peaks, then zoom 120-150 % for 1-3 s with easing (derived amounts).
   - *Src*: [GAMING]; [LETSPLAY].
   - *Conf*: widely agreed.
6. **Structure a highlight episode in segments.** One template:
   - cold-open payoff, 5-12 s;
   - setup, 30-60 s;
   - attempts montage, 2-6 min;
   - turning point, 30-90 s;
   - payoff, 30-120 s;
   - outro and next tease, 10-25 s.
   The total is 8-20 min.
   - *Src*: [LETSPLAY].
   - *Conf*: one source (vendor).
7. **Show progress on screen** ("Attempt 3", "Day 2"), and restate the goal after big failures.
   - *Src*: [LETSPLAY].
   - *Conf*: one source.
8. **Caption the punchlines with a pop animation.** He scales the text from 75-80 % to 120 % to
   115 % over frames 1, 4 and 7, in a bold font with a black stroke and shadow, near the centre.
   - *Src*: [GAMING].
   - *Conf*: one source.
9. **Put a sound effect on transitions, and keep sound effects quiet (never in the red).** Save
   heavy hits for the few key moments.
   - *Src*: [GAMING] ("one of the biggest mistakes ... sound effects way too loud").
   - *Conf*: one source read.
10. **Keep music low under gameplay and commentary, and use licensed tracks only.** He uses about
    -16 dB clip gain.
    - *Src*: [GAMING].
    - *Conf*: one source.

## 7. Product review / unboxing

1. **Show the product and say its price at the start.** Use a hero shot or the box held up, and
   don't put a vlog before the review.
   - *Why*: review viewers come to decide whether to buy, and price decides whether they stay.
     Skipping ahead hurts the video's recommendations.
   - *Apply*: move the first product shot and the sentence with the price into the first 15 s, and
     cut preamble that isn't about the product.
   - *Src*: [REVIEW-VID]; [UNBOX] ("introduce the product verbally and physically").
   - *Conf*: widely agreed.
2. **Follow the order viewers expect:** price, then key features, then pros, then cons and deal
   breakers, then the verdict, including who it is for and who it isn't for.
   - *Apply*: check that the transcript has each part, flag a missing "cons" or verdict to the
     creator, and use the parts as chapter titles.
   - *Src*: [REVIEW-VID].
   - *Conf*: one source.
3. **Cover every feature mentioned with a close-up of that exact part, and show the product in
   use.**
   - *Why*: viewers want to see what you are talking about, and seeing it used is the payoff.
   - *Apply*: map each feature noun ("port", "camera bump", "hinge") to the closest shot of that
     part from the creator's B-roll (object detection plus Claude matching). If none exists, list
     it as a missing shot.
   - *Src*: [REVIEW-VID] ("if you're talking about the mic jack ... a closeup of that mic jack");
     [UNBOX].
   - *Conf*: widely agreed.
4. **Tighten long physical actions** (tape, peeling film) with jump cuts or a speed-up, but keep
   the crinkle and click sounds.
   - *Why*: "not every single second of footage is essential", while unboxing sounds are part of
     the appeal.
   - *Src*: [UNBOX].
   - *Conf*: one source.
5. **Put specs and price callouts on screen next to the product**, not in a corner.
   - *Why*: labels next to the object they describe help understanding.
   - *Src*: [UNBOX] (title cards, lower thirds, subtitles); [LEARN-RES] spatial contiguity.
   - *Conf*: widely agreed.
6. **End on a hero shot and the verdict.** The source suggests 5-10 min in total.
   - *Src*: [UNBOX].
   - *Conf*: one source.
7. **Stay honest.** Keep the cons, and make sure the thumbnail and title promise what the video
   shows.
   - *Why*: YouTube reads a weak intro as a mismatch between title, thumbnail and content.
   - *Src*: [REVIEW-VID]; [POD-EDIT] ("don't make any promises ... you don't deliver"); [YT-RET].
   - *Conf*: widely agreed.
8. **Pull a sharp product frame for the thumbnail.**
   - *Apply*: pick the sharpest, best-lit frame of the product (a sharpness measure plus product
     detection).
   - *Src*: [REVIEW-VID].
   - *Conf*: one source.

## 8. Documentary / storytelling

1. **Transcribe every interview and work from the transcript.** Find quotes by search, sort them
   into a story order, and treat that as the paper edit.
   - *Src*: [DOC-TIPS]; [STORY-5] ("spotting", then an assembly in story order).
   - *Conf*: widely agreed.
2. **Find the story already in the material, with a beginning, middle and end.** Link beats with
   "but" or "therefore", not "and then".
   - *Apply*: have Claude outline the beats and flag any joined by plain sequence ("and then").
   - *Src*: [DOC-TIPS] (construct a narrative). The but/therefore rule was seen only as search
     snippets.
   - *Conf*: widely agreed.
3. **When choices conflict, cut for emotion first.** The order is emotion (51 %), story, rhythm,
   eye-trace, the flat screen, then 3-D space.
   - *Apply*: when choosing between takes, prefer the one with the stronger feeling even if the
     framing or continuity is worse.
   - *Src*: [CUT-RULES] (the "rule of six" from a classic film-editing book).
   - *Conf*: one source (a classic).
4. **Hide interview cuts under B-roll or a second angle, and cut on movement.**
   - *Why*: bare jump cuts look unpolished in documentaries.
   - *Src*: [DOC-TIPS]; [MISTAKES-10].
   - *Conf*: widely agreed.
5. **Bring still photos to life.** Push or rise into the final framing over about 7-8 frames with
   an ease-out, while a blur clears from about 30 to 0, plus a camera or projector tick sound. A
   slow pan-and-zoom move also works.
   - *Src*: [DOC-STYLE]; [DOC-TIPS].
   - *Conf*: widely agreed (the specific recipe: one source).
6. **Make a key word stick by match-cutting pages that contain it**, with the word centred. Start
   at about 8 frames per page, speed up, and add a tick on each cut.
   - *Src*: [DOC-STYLE].
   - *Conf*: one source.
7. **Keep music subtle, and stop it as the key line lands.** Cut the music as the key line lands,
   cut to a silent reaction, then start a new cue on the cut. Sometimes withhold music completely.
   - *Why*: a cue that runs through the moment "softens the punch".
   - *Src*: [REALITY-TV]; [DOC-TIPS].
   - *Conf*: widely agreed.
8. **Stretch big moments with interview bite → reaction → bite.** Use percussion hits on reaction
   cuts, and keep freeze-frames and slow motion for the biggest moments only.
   - *Src*: [REALITY-TV].
   - *Conf*: one source.
9. **Show lower thirds with names, places and dates**, and repeat them when a person returns after
   a long gap.
   - *Src*: [DOC-TIPS].
   - *Conf*: one source.
10. **Kill your darlings.** Remove scenes you love that don't serve the story.
    - *Src*: [DOC-TIPS]; [STORY-5].
    - *Conf*: widely agreed.
11. **Optionally, add texture for a tactile look**: paper, film grain, light leaks on transitions.
    It is a style choice, so offer it, don't default to it.
    - *Src*: [DOC-STYLE].
    - *Conf*: one source.
9. **A voice alone: the pictures are the video (EK-032).** One picture per thought, 3 to 9 seconds each, no second without one. Change the
   kind of picture (a painting, the place today, a page, a map, an object); at most three of one kind in a row. A picture stays longer
   on a sentence that is felt, shorter in a list of events.
   - *Apply*: `broll --check` lists the seconds without a picture; `--place` fills the short ones.
   - *Src*: the owner (EK-032); [DOC-TIPS].
   - *Conf*: widely agreed.
10. **Be honest about time.** A painting made centuries later is fine, but say when it was made; a scene of a film or serial gets its name on
    screen; a border or a date that is not certain says "about". Nothing on a map without a source.
    - *Why*: one picture taken for real that is not costs the trust in all the others.
    - *Src*: the owner (EK-032: "how careful to be with the borders"); the practice of history films.
    - *Conf*: widely agreed.
11. **Dates and places only where the viewer would get lost:** the first time a place or a year comes up, a jump in time. One line of years or
    days that comes back further along tells the order better than ten cards.
    - *Src*: the owner (EK-032).
    - *Conf*: one source.
12. **War, death and faith keep their weight:** no joke, no sound effect, the music down or gone, and never a picture of a prophet or a Guru.
    - *Src*: the owner (EK-032).
    - *Conf*: one source.

## 9. Short motivational / story videos

1. **Hook within the first seconds.** That means a question, a striking line or the payoff shown
   first.
   - *Src*: [HOOK-TIPS] ("the first five seconds"); [YT-HOOK].
   - *Conf*: widely agreed.
2. **One emotional idea per video, one focus per clip.**
   - *Src*: [HOOK-TIPS]; [POD-VIDEO].
   - *Conf*: widely agreed.
3. **Build the sound first** (voice, music, a few sound effects), then lay pictures on it.
   - *Why*: timing problems show up at once, and the pace is set before any pictures go in.
   - *Apply*: choose the music by the speech's energy curve, then cut to it.
   - *Src*: [STORY-5].
   - *Conf*: one source.
4. **Shape the music to the arc.** Build toward the payoff, cut the music on the key line, use
   silence for the turn, and resolve at the end.
   - *Src*: [REALITY-TV]; [STORY-5].
   - *Conf*: widely agreed.
5. **Match cut speed to the mood.** Serious or sad stories get slower, gentler cuts; frenetic
   cutting feels insincere.
   - *Src*: [HOOK-TIPS]; [EDIT-OFF].
   - *Conf*: widely agreed.
6. **On social, change the picture at least every ~10 s.**
   - *Src*: [HOOK-TIPS].
   - *Conf*: one source.
7. **Show, don't tell.** Use faces, body language and place rather than extra words.
   - *Src*: [HOOK-TIPS].
   - *Conf*: one source.
8. **For vertical versions:** 1080×1920, under about 60 s, captions burned in, large and centred.
   - *Src*: [POD-EXPORT]; [POD-VIDEO].
   - *Conf*: widely agreed.
9. **Use contrast or surprise once.** A freeze-frame, a sudden silence or an unexpected cut snaps
   attention back, but only once or twice per piece.
   - *Src*: [STORY-5].
   - *Conf*: one source.
10. **Never fake stakes or conflict.**
    - *Src*: [RET-TRUTH].
    - *Conf*: one source.

---

## 10. The professional workflow

| Stage | What a pro does | What EditKaro can do |
|---|---|---|
| Organise | Use a folder template per project; name angles (Host / Guest / Wide); back up to two places; transcribe everything. [DOC-TIPS][MULTICAM][POD-EXPORT] | Check every file (resolution, frame rate, variable or constant frame rate, HDR or SDR, audio channels). Convert variable-frame-rate phone files to constant (seen only in forum snippets). Transcribe with word timings. |
| Prepare | Sync; fix framing, colour and audio per source before cutting. [MULTICAM][POD-EDIT] | Sync by audio; colour-match angles; set the voice chain once. |
| Selects / spotting | Cut out the junk and keep usable clips. Some editors stack timelines ("pancake") to drag selects across. [STORY-5][TRAVEL-EDIT] | Claude marks keep or drop per take from the transcript and shot quality. |
| Assembly | Put the selects in rough story order with temp music, then play end to end to find gaps and missing shots. It is long and rough: no effects, no colour. [WF-STAGES][STORY-5] | Build the beat outline from the genre's structure (sections 1-9); list missing shots for the creator. |
| Rough cut | Rework story and flow; most of the hard work happens here. [WF-STAGES] | Reorder and tighten; settle the hook and ending. |
| Fine cut | Tighten gaps and breaths, add J and L cuts, check that B-roll matches the words, remove flash frames. [RET-FEEDBACK][DOC-TIPS][MISTAKES-10] | Run the tightening rules; place B-roll on word timestamps; add the 2-frame audio crossfades. |
| Picture lock | Freeze the edit so colour and sound can start; changes after the lock are costly. [WF-STAGES] | Lock the clip list before the colour and mix stages so they don't need redoing. |
| Colour | Correct first (exposure, white balance), then grade the look; match all shots. [POD-EDIT][MULTICAM] (the "correct, then grade" order: snippets only) | Auto white balance and exposure match per scene; one channel look applied last. |
| Sound mix | Dialogue first; music "lower than feels right", raised only in gaps; sound effects not too loud. Export to about -14 LUFS integrated, or -12 to -14 ([WF-LOUD]); some mixers use -16 LUFS for dialogue-led work [POD-MIC], with a -1 dBTP true-peak ceiling (snippets). YouTube turns loud uploads down. [MISTAKES-10][GAMING][WF-LOUD] | Duck music under speech; measure loudness and normalise once at the end. |
| Export | Use YouTube's recommended settings (section 11). | Fixed export preset. |

**Review passes.** Watch the whole cut once per purpose.
- **Pass 1, story** (normal speed, no stopping): is it clear what the video is about by 0:30? Is
  each section necessary? Are there any repeats? [RET-FEEDBACK][BIG-MEMO]
- **Pass 2, pacing:** flat stretches, tempo changes without a reason, and the back half going weak.
  [EDIT-OFF][BIG-MEMO]
- **Pass 3, eye-trace and visuals:** does each B-roll match its words? Does each zoom centre on the
  subject? Can the viewer find the next element without searching? [RET-FEEDBACK][LEARN-RES]
- **Pass 4, audio:** level jumps, clicks at cuts, music over speech, sync drift late in the video,
  sound effects too loud. [MISTAKES-10][GAMING][POD-EDIT]
- **Pass 5, text:** typos, names, technical terms, reading time, one consistent font, enough
  contrast, all parts of a graphic leaving together. [MISTAKES-10][SCREEN-2]
- **Pass 6, technical:** zoom in on every cut to look for flash frames; check dissolves have enough
  handle and no ghost frames. [MISTAKES-10]
- **Final**: export, then watch the exported file on a different screen, with speakers rather than
  headphones, section by section. If possible, have a second person watch. [QC-LIST]

## 11. YouTube specifics

**The first 30 seconds**
- YouTube's "intro" figure is the share of viewers still watching at 30 s.
  - A weak intro usually means the title or thumbnail doesn't match the opening. YouTube's advice
    is to check that match and to try different opening styles. [YT-RET][YT-RET2]
- State the topic within about 5 s. Use a question, a preview of the payoff, or a cold open.
  [YT-HOOK]
- Put branding later; "a flashy intro ... is not the star of the video". [YT-15S]
- The first minute must show that the thumbnail's promise will be met. [BIG-MEMO]

**Reading the retention graph, and what editors change**
- **Dips** (viewers skip or leave): open the dip and find the cause, such as a slow setup, a
  repeat, an off-topic stretch or an ad that isn't woven in. Fix that pattern in the next edit.
  [YT-RET][BIG-MEMO]
  - The memo's woven-in brand deals dipped far less than a classic ad read. [BIG-MEMO]
- **Spikes** (rewatched or shared): either the best part or a confusing part. Watch it before
  copying the approach. [YT-RET2]
- **Top moments late in the video:** move strong content earlier next time, because the audience
  shrinks over the video. [YT-RET]
- **Gradual decline** is normal. A flat stretch means people watched all of it. [YT-RET2]
- Key moments appear only for videos of 60 s or longer with 100 or more views. The "typical
  retention" comparison uses your 10 latest videos of similar length. [YT-RET][YT-RET2]
- *Apply (derived)*: EditKaro could import a past video's retention curve, line up its dips with
  that video's edit decisions (long gaps, missing B-roll, a talk-only stretch), and learn the
  creator's own tightness and B-roll density from it.

**Chapters** [YT-CHAP]
- The first timestamp must be 00:00.
- At least 3 timestamps, in ascending order.
- Each chapter at least 10 s long.
- Manual chapters override automatic ones. Chapters are unavailable when the channel has active
  strikes or the content may be inappropriate for some viewers.
- *Apply*: write the chapter list from the topic segments and enforce the rules. For tutorials and
  explainers, chapters double as the skimming aid. [MOOC-STUDY]

**End screens** [YT-END]
- They go in the last 5-20 s of the video, and the video must be at least 25 s long.
- Up to 4 elements on 16:9.
- Plan the final 20 s while editing and leave room for the elements.
- Watermarks and card teasers are hidden during the end screen, and viewers can hide end screens.
- The memo says endings must be abrupt to protect retention. [BIG-MEMO]
- *Reconcile (derived)*: end the content fast, then use a 10-20 s outro that is itself a reason to
  click: a tease of the next video, with the end-screen boxes over it. Don't use dead black frames.

**Captions** [YT-CAP]
- You can upload a caption file, auto-sync a transcript, or type captions.
- Automatic captions come only in the video's default language.
- Auto-sync is "not recommended" for videos over an hour long or with poor audio.
- Include non-speech cues such as [laughs] or [music].
- *Apply*: EditKaro already has word timings, so export an .srt alongside any burned-in captions.

**Export settings** (YouTube's recommendations) [YT-ENC]
- **Container:** MP4, no edit lists, moov atom at the front ("fast start").
- **Video:** H.264, progressive, High Profile, 2 consecutive B-frames, closed GOP of half the frame
  rate, CABAC, variable bitrate, 4:2:0.
- **Frame rate:** the same as recorded; deinterlace interlaced footage.
- **SDR bitrates:**
  - 1080p: 8 Mbps at 24/25/30 fps, 12 Mbps at 48/50/60 fps;
  - 1440p: 16 / 24 Mbps;
  - 4K: 35-45 / 53-68 Mbps;
  - "No bitrate limit is required" (the numbers are recommendations, so higher is fine).
- **Colour (SDR):** BT.709 primaries, transfer and matrix. Untagged files are treated as BT.709.
  BT.2020 without an HDR transfer is converted to BT.709 8-bit, and full range becomes limited
  range.
- **Audio:** AAC-LC (or Opus), 48 kHz, stereo 384 kbps (mono 128, 5.1 512).
- *ffmpeg mapping (derived, check before use)*:
  `-c:v libx264 -profile:v high -pix_fmt yuv420p -bf 2 -g <fps/2> -flags +cgop -coder 1 -b:v 8M (or CRF ~18) -color_primaries bt709 -color_trc bt709 -colorspace bt709 -movflags +faststart -c:a aac -b:a 384k -ar 48000`.
  Convert phone HDR (HLG / Dolby Vision) to SDR BT.709 on purpose; don't just tag it.

## 12. Amateur vs professional checklist

| Amateur tell | What a pro does | Src |
|---|---|---|
| Music drowns the voice; levels jump between clips | Music "lower than feels right", raised in gaps; dialogue levelled; loudness measured | [MISTAKES-10][WF-LOUD] |
| Audio out of sync (or drifting late in the video) | Check sync through the whole video; fix the frame rate first | [MISTAKES-10][POD-EDIT] |
| Clicks and breaths at cuts; long gaps | Tight gaps, no breaths, 2-frame audio crossfades | [RET-FEEDBACK][TH-GUIDE] |
| Jump cuts between two near-identical frames | Change shot size or angle, or cover with B-roll | [MISTAKES-10][DOC-TIPS][TH-GUIDE] |
| Flash frames; dissolves that run out of handle; ghost frames | Zoom into every cut; dissolve only between fully established shots | [MISTAKES-10] |
| Cube spins, wipes, a different transition each time | Cuts and dissolves by default; effects only with a reason | [MISTAKES-10][SCREEN-1] |
| Many fonts, poor contrast, typos, text gone too fast or staying too long | One or two fonts, strong contrast, readable timing, proofreading | [MISTAKES-10] |
| Parts of a graphic fading out at different times ("staggered outs") | Same out-point for all layers | [MISTAKES-10] |
| Zooms and shakes everywhere; zooms into empty corners | Motion only on static frames; zoom centred on the subject | [RET-FEEDBACK][RET-TRUTH] |
| Decorative B-roll unrelated to the words | B-roll that shows the exact thing said, on the word | [RET-FEEDBACK][LEARN-RES] |
| One tempo all through; random speed changes | Planned peaks and valleys with a reason for each change | [EDIT-OFF][STORY-5] |
| Long intro or logo before the hook | Hook in the first seconds, branding later | [YT-15S][TH-GUIDE] |
| Keeping every nice shot | Kill your darlings; drop shots that slow the edit | [DOC-TIPS][VLOG-STRUCT][STORY-5] |
| Shots with different colour side by side | Correct, then grade, then match angles | [POD-EDIT] |
| A static shot next to handheld shots | Add matching movement | [TRAVEL-EDIT] |
| A promise in the title or thumbnail that the video doesn't keep | Make the opening deliver the promise | [YT-RET][POD-EDIT][BIG-MEMO] |
| Polishing the first 30 s for two days | Assembly first, then refine | [STORY-5] |

## 13. Keeping one style across a channel

1. **Write the style down once and reuse it every time.** Record these in a channel profile:
   - fonts (one or two);
   - caption style (the source saves it as a named style);
   - brand colours;
   - lower-third and sponsor-strip presets;
   - text pop animation values;
   - zoom amounts;
   - the sound-effect set and levels;
   - music moods;
   - the logo sting, intro and outro;
   - the end-screen layout.
   - *Src*: [MULTICAM] (the same folder and project template every episode, an assets bin with logo
     animation, outro and theme music, a sponsor graphic); [POD-EXPORT] (caption style saved as a
     style); [GAMING] (the same text settings and zoom presets "all the time").
   - *Conf*: widely agreed.
   - *Apply*: EditKaro keeps a per-channel profile file read by every genre playbook, so a vlog
     and a review from the same creator look related.
2. **Keep the cutting rhythm consistent** (the same gap tightness, punch-in amounts and B-roll
   density), while each genre keeps its own structure.
   - *Apply (derived)*: learn these numbers from the creator's accepted edits and past retention,
     then hold them steady.
3. **Repeat signature elements on purpose**, such as a sting at segment breaks, a recurring outro
   line, or a texture style.
   - *Src*: [MULTICAM]; [DOC-STYLE] (take one or two elements you like from a style and make them your own,
     rather than copying a whole style); [VLOG-STORY] (a signature music and cut style is part of
     the brand).
   - *Conf*: widely agreed.
4. **Review the style every few months against what performs**, and change one element at a time
   (derived; vendor guides seen as snippets say the same).

---

## Sources read

Each source is described without its name (the owner's rule: no other creators' names on GitHub). The YouTube Help
and YouTube blog pages are the platform's own.

Web pages (fetched and read):
- [YT-ENC] YouTube Help, "YouTube recommended upload encoding settings": https://support.google.com/youtube/answer/1722171
- [YT-RET] YouTube Help, "Measure key moments for audience retention": https://support.google.com/youtube/answer/9314415
- [YT-RET2] YouTube Help, audience retention report: https://support.google.com/youtube/answer/1715160
- [YT-CHAP] YouTube Help, "Video chapters": https://support.google.com/youtube/answer/9884579
- [YT-END] YouTube Help, "Add end screens to videos": https://support.google.com/youtube/answer/6388789
- [YT-CAP] YouTube Help, "Add subtitles & captions": https://support.google.com/youtube/answer/2734796
- [YT-15S] YouTube Official Blog, "YouTube Creator Playbook tips: the first 15 seconds": https://blog.youtube/creator-and-artist-stories/youtube-creator-playbook-tips-first-15
- [YT-HOOK] YouTube Official Blog, "Four tips to hook your viewers": https://blog.youtube/creator-and-artist-stories/four-tips-to-hook-your-viewers-on/
- [WF-STAGES] a post-production workflow guide: the stages of an edit
- [WF-LOUD] the same workflow guide: loudness for YouTube
- [REALITY-TV] an editing blog: reality-TV editing techniques (reactions, stings, bites)
- [LEARN-RES] learning research: research-based principles for multimedia teaching, with tests and effect sizes (2021)
- [MOOC-STUDY] a 2014 study of how video production affects student engagement in online-course videos
- [BIG-MEMO] a secondary summary of the leaked production memo of a very large YouTube channel
- [DOC-TIPS] an editing blog: tips for cutting a documentary
- [QC-LIST] the same editing blog: tips for the final quality check
- [MISTAKES-10] a video-making magazine: the top 10 editing mistakes to avoid
- [TRAVEL-EDIT] a film-school website: editing techniques for better travel videos
- [EDIT-OFF] the same film-school website: why an edit feels off, and how to fix it
- [VLOG-STORY] the same film-school website: a well-known daily vlogger's storytelling techniques
- [CUT-RULES] the same film-school website: a classic film-editing book's six rules for cutting
- [VLOG-STRUCT] a photo and video website: structuring vlog content
- [INTERVIEWS] a media-training website: editing interviews
- [POD-VIDEO] an editing tool's blog: common mistakes when adding video to a podcast
- [POD-EDIT] a podcast platform's guide: editing a video podcast
- [SCREEN-1] a screen-recording tool's lessons: screen-recording basics, video editing part 2
- [SCREEN-2] the same tool's blog: editing a screen recording without recording it again
- [TH-GUIDE] a YouTube strategy company's guide to talking-head videos
- [UNBOX] a music library's blog: tips for a great unboxing video
- [LETSPLAY] an editing tool's blog: editing let's-play videos faster (a vendor)
- [HOOK-TIPS] another music library's blog: editing tips to keep the audience hooked
- [POD-MIC] a podcast studio's guide (only its points on -16 LUFS and ducking were used)

YouTube videos (English subtitles read, not the videos themselves):
- [RET-FEEDBACK] a YouTuber's feedback to their video editor on editing for retention
- [RET-TRUTH] an editing channel on the problems with retention editing
- [POD-EXPORT] a creator-coaching channel: editing and exporting video podcasts (a beginner's guide)
- [MULTICAM] a podcast editor's multi-camera video podcast edit; the first ~27 minutes of a 41-minute video were read
- [DOC-STYLE] an editing-tutorial channel: editing a documentary in a well-known explainer journalist's style
- [REVIEW-VID] the same creator-coaching channel: making a product review video that gets views
- [SCREEN-TIPS] three tips for editing screen recordings (the channel was not shown by search)
- [GAMING] a beginner's guide to editing a gaming video
- [STORY-5] an editor's five editing secrets for telling any story

Seen only as search-result snippets and not counted as read: the YouTube loudness of about
-14 LUFS and the -1 dBTP ceiling; music under dialogue at about -18 to -25 dB; the 30-degree
rule; the "but / therefore" rule from TV comedy writing; variable frame rate and sync drift in
phone footage (editing-software forum threads); vendor style-guide pages. Two Hindi-language
videos were not used: their English subtitles failed to download (HTTP 429).
