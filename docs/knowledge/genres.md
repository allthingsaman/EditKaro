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
   - a visual change at least every ~10 s on social [AN-TIPS];
   - punch in to 110-120 % "every few cuts" [1OF10];
   - montage shots of ~1 s [FS-VLOG];
   - text match-cuts starting at ~8 frames and speeding up [MA-JH];
   - re-engage at ~3 min and ~6 min [BEAST].
   Pace should come from the content (new information, emotion, action), not from a timer. Every
   source on pacing says that one steady tempo, fast or slow, loses viewers [NFS-OFF][TIMR][NFS-TRAVEL].
2. **Over-editing is now a recognised mistake.** Experienced editors and critics push back on
   "retention editing" with constant zooms, shakes and sound effects. What holds viewers is being easy
   to follow, with a clear story and visible stakes. Motion belongs only where the frame is static
   [BOG][CUTCON][VM-10].
3. **Visuals must match the words, at the same moment.** Learning research shows that interesting but
   irrelevant clips make people understand less (18 of 19 experiments). Showing the picture at the
   moment the words name it is the strongest effect measured (effect size 1.31) [MAYER]. A
   professional editor's feedback says the same: "do not show stuff that's not related to what I'm
   saying" [BOG].
4. **Second-language viewers benefit from on-screen text.** Adding text to narrated graphics usually
   doesn't help, but the effect reverses when the words are in the viewer's second language [MAYER].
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
   - *Src*: [1OF10] "cut every gap longer than a breath"; [BOG] wants "none" of the gaps, no
     breaths, and a 2-frame cross dissolve on every cut; [GUO] says edX producers remove "umm",
     "uhh" and pauses.
   - *Conf*: widely agreed (the crossfade detail: one source).
2. **Keep purposeful pauses.** Keep the beat before a punchline, the beat after a big claim, and the
   beat before a complex point.
   - *Why*: some silence carries meaning or lets the viewer catch up.
   - *Apply*: don't trim a pause that comes right before a laugh line, a reveal, or a sentence
     starting "but / lekin / par". Cap such a kept pause at about 0.5-0.8 s (derived).
   - *Src*: [TS-EDIT] keep pauses "before a complex step or after an important explanation";
     [CUTSIO] "comedic silence"; [TIMR] "a silence can be really strong".
   - *Conf*: widely agreed.
3. **Keep the last complete take of a repeated line.**
   - *Why*: creators restart sentences on purpose; the 1of10 method is to pause for 2 s, then say
     the whole sentence again.
   - *Apply*: find repeated word sequences separated by a pause and keep the final complete one.
     Cut after the last word of the kept take so the sentence lands.
   - *Src*: [1OF10].
   - *Conf*: one source.
4. **Change the framing on jump cuts.** Alternate between about 100 % and 110-120 % scale "every few
   cuts", and keep bigger punch-ins for emphasis only.
   - *Why*: two shots in a row with the same framing look like a mistake ("match frames"); a size
     change hides the jump. A punch-in also adds intensity.
   - *Apply*: alternate the scale on consecutive talking-head pieces. Use 125-140 % only on emphasis
     lines (derived).
   - *Limits*: never push past the source's real resolution. 4K footage on a 1080p timeline leaves
     room; 1080p phone footage softens above about 115 %.
   - *Src*: [1OF10] "punch in to 110 or 120 percent every few cuts", shoot 4K and edit 1080;
     [VM-10] vary subject size; [NFS-NEISTAT] "Neistat zoom" to intensify a moment; [TS-SR2] "don't
     zoom in too far, or the quality will go down".
   - *Conf*: widely agreed.
5. **Add motion only where the picture is static.** Don't zoom or shake a frame that already
   moves, and use no flashy transitions.
   - *Why*: viewers "do not care" about fancy moves; what they want is easy to follow. Over-editing
     reads as amateur.
   - *Apply*: before adding a zoom or Ken Burns move, measure the motion in the shot (optical flow
     or frame difference). Skip the move if the shot already has motion. Use plain cuts by default.
   - *Src*: [BOG] "whenever there's already motion, you don't really need to add extra motion";
     [CUTCON]; [VM-10] "tacky transitions".
   - *Conf*: widely agreed.
6. **Every cutaway must show exactly what is being said, starting on the word.** If no B-roll
   matches, stay on the face.
   - *Why*: irrelevant visuals pull attention away and lower understanding. A matching visual at the
     same moment is the strongest effect measured.
   - *Apply*: build the B-roll query from the exact noun or claim in the sentence. Put the clip's
     in-point on that word's timestamp. Don't use "generic mood" footage.
   - *Src*: [BOG] (the "medic" zoom was wrong; the clocks on "taking me ages" were right); [MAYER]
     coherence 18 of 19 tests, temporal contiguity effect 1.31; [NFS-NEISTAT] "associative cut".
   - *Conf*: widely agreed.
7. **Zoom into the thing that matters, and put each new element where the eye already is.**
   - *Why*: viewers look at motion and at the centre. If they have to search the frame after a cut,
     they get tired.
   - *Apply*: set the zoom anchor to the subject's box (face, text being read, product), not to the
     frame centre. Place pop-up text near the face or the centre. Keep the next visual element in
     the area of the previous one.
   - *Src*: [BOG]; [NFS-TRAVEL] "a consistent point of interest".
   - *Conf*: widely agreed.
8. **Put the reason to watch in the first two sentences.** Cut every greeting or warm-up before
   it, and put branding and the logo after the hook.
   - *Why*: YouTube's "intro" metric is the share of viewers still watching at 30 s.
   - *Apply*: delete openers such as "hi guys, welcome back". If the strongest line comes later, use
     it as a cold open (see podcasts, rule 6).
   - *Src*: [1OF10]; [YT-15S] "share your channel branding later"; [YT-HOOK] "within the first five
     seconds the viewer knows exactly what this video will be"; [YT-RET].
   - *Conf*: widely agreed.
9. **Re-hook during the video.** Bring in a new question, reveal or turn every few minutes (the
   MrBeast memo places these at about 3 min and 6 min), and keep the back half strong.
   - *Why*: the audience lulls after the first minutes, and "many videos died from weak back
     halves".
   - *Apply*: scan the transcript for stretches over 2-3 min with no new claim or example. Mark them
     for a pattern break: a chapter card, a question on screen, or a B-roll sequence.
   - *Src*: [BEAST].
   - *Conf*: one source.
10. **Vary the pace on purpose.** Mark the big moments and the quiet ones, speed up toward the big
    ones and relax after.
    - *Why*: "monotonous pacing at any speed will disengage your audience", and random tempo
      changes look amateur.
    - *Apply*: compute cuts and visual changes per 30 s, and check that the curve has peaks at the
      key lines. Avoid a fixed rule like "zoom every N seconds".
    - *Src*: [NFS-OFF]; [TIMR]; [NFS-TRAVEL].
    - *Conf*: widely agreed.
11. **Don't manufacture stakes.**
    - *Why*: tension set up and resolved in one cut feels hollow; character, story and emotion carry
      the video.
    - *Apply*: never add "suspense" text or sound effects to ordinary moments, and keep the
      creator's argument complete.
    - *Src*: [CUTCON]; [BOG] (a clear story, stakes and goal matter more than effects).
    - *Conf*: widely agreed.

## 2. Vlog (day-in-the-life, travel)

1. **Give it a three-part shape.** That means setup or goal, then the problem or journey, then the
   resolution. Open with a timelapse or a preview of a later moment.
   - *Why*: a vlog without an arc is "a list of stuff that happens".
   - *Apply*: find the goal line ("aaj hum ... jaa rahe hain" / "today we're...") and the payoff.
     Put a 3-8 s preview of the payoff at the start (derived length).
   - *Src*: [FS-VLOG]; [TIMR] (beginning, middle, end).
   - *Conf*: widely agreed.
2. **Skip routine the viewer can infer.** Leave out getting ready, walking to the car and parking.
   Cut away mid-sentence once the meaning is clear.
   - *Why*: it shortens the video, speeds the pace, and lets viewers fill the gap.
   - *Apply*: treat stretches with no speech and little new scenery as transit. Compress each to one
     or two shots or a timelapse. End a scene a few words early when the next scene completes the
     thought.
   - *Src*: [FS-VLOG]; [NFS-NEISTAT] the "Neistat cut-off".
   - *Conf*: widely agreed.
3. **Turn long tasks into a fast montage, and drop good shots that slow it down.**
   - *Why*: shots of about 1 s keep the edit moving, and the montage shows progress.
   - *Apply*: for cooking, packing or driving, pick 4-10 visually distinct moments of 0.5-1.5 s
     each, with an action landing on a music beat. Keep the strongest shot of each kind and drop the
     rest.
   - *Src*: [FS-VLOG] "shots that appear for only a second"; [NFS-NEISTAT] the "Neistat montage";
     [TIMR] "kill your darlings".
   - *Conf*: widely agreed.
4. **Carry speech across a change of place.** Start a sentence in one location and finish it in the
   next (J and L cuts).
   - *Why*: the overlapping sound glues the scenes together and hides the jump in place.
   - *Apply*: at a scene change, start the next clip's audio 0.3-1 s early (J-cut), or let this
     clip's audio run over the new picture (L-cut).
   - *Src*: [NFS-NEISTAT] "the continuous thought"; [PB-DOC] J and L cuts.
   - *Conf*: widely agreed.
5. **Layer real sound under B-roll, and use sound to lead into the next scene.** Examples: waves,
   traffic, birds, or rain sound before the downpour shot.
   - *Why*: sound makes viewers feel present and joins shots together better than the shots do.
   - *Apply*: keep each clip's own sound at a low level under the music instead of muting it. Put a
     sound effect or ambience across scene changes.
   - *Src*: [NFS-TRAVEL]; [TIMR] "audio transitions".
   - *Conf*: widely agreed.
6. **Pace in waves.** Start slow, build energy, ease back, then maybe build a second time. Music
   sets the heartbeat; silence can reset attention.
   - *Why*: all-fast tires viewers, and all-slow bores them.
   - *Apply*: choose music sections and shot lengths per story beat, and drop the music for one
     quiet moment.
   - *Src*: [NFS-TRAVEL]; [TIMR].
   - *Conf*: widely agreed.
7. **Land actions on the beat instead of cutting on every beat.** A door closing, a step into
   frame or a raised eyebrow should hit the beat.
   - *Why*: cutting on every beat gets repetitive fast.
   - *Apply*: run beat detection on the music, then nudge cut points so a motion peak in the clip
     lands on a beat.
   - *Src*: [TIMR].
   - *Conf*: one source.
8. **Give static shots slight movement when they sit next to handheld shots, and animate stills.**
   - *Why*: a locked-off shot between moving shots "looks like garbage" (the source's words).
   - *Apply*: if a shot's motion is near zero and its neighbours move, add a slow 3-5 % push or
     drift (derived amount).
   - *Src*: [NFS-TRAVEL]; [PB-DOC] Ken Burns.
   - *Conf*: widely agreed for stills; one source for video.
9. **Use in-camera transitions as cut points.** Examples: the camera set down or picked up, or a
   hand over the lens.
   - *Why*: they are natural, invisible joins.
   - *Apply*: detect frames that go dark or blur fully and cut there.
   - *Src*: [NFS-NEISTAT].
   - *Conf*: one source.
10. **At a new place, establish it, then move closer.** Go from a wide view to the action to the
    details.
    - *Why*: viewers need to know where they are before the details mean anything.
    - *Apply*: when the GPS, scenery or light changes, start the scene with the widest clear shot
      available.
    - *Src*: [MC-INT] (an optional wide shot to establish the place, said of interviews). Travel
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
   - *Src*: [TS-EDIT]; [CUTSIO].
   - *Conf*: widely agreed.
3. **Speed up slow manual steps instead of deleting them.** Fit the screen clip to the length of
   the sentence that explains it.
   - *Why*: viewers can still see the process, but faster; the slow part "gets boring very, very
     quickly".
   - *Apply*: if a screen action outlasts its narration, retime it to the narration's length.
     Cap the speed-up at about 4-8x so the steps stay readable (derived).
   - *Src*: [SR3] (rate-stretch the clip to match the narration); [EPID-UNBOX] speed up slow
     sections.
   - *Conf*: widely agreed.
4. **Never leave the full desktop on screen while talking about a small control.** Zoom to the
   area being discussed with an animated zoom, not a hard cut.
   - *Why*: small UI is unreadable on phones, and a busy screen confuses viewers. An animated zoom
     shows where the close-up sits in the whole screen.
   - *Apply*: build the zoom box from the cursor position, click events, and the words in the
     narration matched against OCR. Ease in and out over about 0.3-0.6 s (derived). Choose the
     largest zoom that keeps source pixels at or above output pixels.
   - *Src*: [SR3]; [TS-SR2] "animate your zoom"; [BOG] (zoom to the main subject).
   - *Conf*: widely agreed.
5. **Highlight the item being discussed** with a box, an arrow or highlighted text, and move the
   box as the narration moves down a list. Keep it sparing.
   - *Why*: signalling helps people learn (26 of 28 tests; visual signals 11 of 12), most of all
     when used sparingly.
   - *Apply*: when the narration names a word visible on screen (by OCR), draw a rectangle on it
     while it is spoken. Use at most one active highlight at a time.
   - *Src*: [SR3]; [MAYER] signalling; [BOG] (text highlighting praised).
   - *Conf*: widely agreed.
6. **Don't make the cursor teleport.** Avoid cuts in the middle of a mouse move. If the cursor
   wanders, freeze the frame.
   - *Why*: the eye follows the cursor, and a jump makes viewers search the screen.
   - *Apply*: move cut points to moments when the cursor is still. Hold a freeze-frame over
     narration when the cursor wanders without purpose.
   - *Src*: [BOG] ("freeze the clip so the cursor doesn't move").
   - *Conf*: one source.
7. **Add chapters and step titles.**
   - *Why*: tutorial viewers watched only 2-3 min of a tutorial, whatever its length. They rewatch
     and skim, so they need signposts.
   - *Apply*: at each step change, write a chapter timestamp and show a short title card or corner
     label ("Step 3: Export").
   - *Src*: [GUO] ("for tutorials, add support for rewatching and skimming"); [YT-CHAP].
   - *Conf*: widely agreed.
8. **Use only cuts, fades and dips to black or white.** The default length is about 1 s, and every
   effect needs a purpose.
   - *Why*: decorative transitions distract from the content.
   - *Src*: [TS-SR2]; [VM-10].
   - *Conf*: widely agreed.
9. **Check the captions** for technical terms, names, punctuation and timing.
   - *Why*: speech recognition gets product and command names wrong.
   - *Apply*: build a glossary from on-screen OCR text and fix caption words to match it.
   - *Src*: [TS-EDIT]; [YT-CAP].
   - *Conf*: one source each.
10. **Remove noise, keep the level steady, and keep music well under the voice.**
    - *Src*: [TS-SR2]; [VM-10].
    - *Conf*: widely agreed.

## 4. Educational / explainer (graphics, diagrams, chapters)

1. **Break the content into chunks under 6 min.** Use chapters, or separate videos for long
   lectures.
   - *Why*: median engagement was at most 6 min whatever the video's length (6.9 million sessions).
     Segmenting helped in 7 of 7 tests.
   - *Apply*: put chapter boundaries at topic shifts. In a long video, add a recap or title card at
     each boundary.
   - *Src*: [GUO]; [MAYER] segmenting.
   - *Conf*: widely agreed.
2. **Delete interesting but irrelevant material.** That covers side facts, decorative clips and
   background music under dense explanation.
   - *Why*: excluding it improved learning in 18 of 19 tests (effect 0.86). Short video clips of
     lightning added to a lightning lesson made learning worse.
   - *Apply*: in explainer segments, use only B-roll that depicts the mechanism being explained.
     Keep music very low or off while a process is explained.
   - *Src*: [MAYER] coherence.
   - *Conf*: widely agreed (a research review).
3. **Show each graphic at the same moment the words describe it.** Not before, not after.
   - *Why*: this was the largest effect in the review (8 of 8 tests, effect 1.31).
   - *Apply*: put each graphic's in-point at the timestamp of its key word. Hold it until the
     explanation ends.
   - *Src*: [MAYER] temporal contiguity.
   - *Conf*: widely agreed (a research review).
4. **Put labels next to the part they name**, not in a caption bar at the bottom.
   - *Why*: 9 of 9 tests, effect 0.82.
   - *Apply*: anchor the label to the diagram part or object box, and draw a leader line if needed.
   - *Src*: [MAYER] spatial contiguity.
   - *Conf*: widely agreed (a research review).
5. **Signal the structure.** Show an outline at the start and a heading per part, highlight key
   items, and add stress or pointer words ("first, second").
   - *Why*: 26 of 28 tests, effect 0.70.
   - *Apply*: generate an agenda card from the chapters, a section title at each chapter, and a
     highlight on the key term the first time it is said.
   - *Src*: [MAYER] signalling.
   - *Conf*: widely agreed (a research review).
6. **Over graphics, show keywords rather than the full narration.** But keep captions for
   second-language viewers.
   - *Why*: full on-screen text over narrated graphics barely helps (effect 0.10). The effect fades
     or reverses when the text is short, the pace is slow, or the language is the viewer's second
     language.
   - *Apply*: diagram labels get 1-4 keywords. Keep subtitles in their own zone for Hinglish and
     English audiences.
   - *Src*: [MAYER] redundancy and its boundary conditions.
   - *Conf*: one source (a research review).
7. **Define key terms before the process.** For example, a 5-10 s "what is X" card before "how X
   works".
   - *Why*: 10 of 10 tests, effect 0.78.
   - *Apply*: when a new technical term is followed by a multi-step explanation, insert a short
     definition card at its first mention.
   - *Src*: [MAYER] pre-training.
   - *Conf*: one source (a research review).
8. **Mix the presenter's face with the visuals.** Use the face for opinion, stories and emphasis,
   and graphics for processes.
   - *Why*: slides mixed with the instructor's head beat slides alone. A static talking head alone
     doesn't necessarily help (4 of 7 tests, effect 0.19).
   - *Apply*: alternate between face and graphics, and return to the face at transitions and jokes.
   - *Src*: [GUO]; [MAYER] image principle.
   - *Conf*: widely agreed.
9. **Don't slow the speaker down.** Remove fillers and pauses instead.
   - *Why*: engagement rose up to 2x with faster, more energetic speakers. A rate of 254 words per
     minute was still easy to follow because the visuals carried the same information.
   - *Apply*: never time-stretch speech slower; tighten gaps as in section 1.
   - *Src*: [GUO].
   - *Conf*: one source.
10. **Keep the picture moving with the explanation** (Khan-style drawing, building diagrams). Don't
    hold static slides.
    - *Why*: continuous visual flow engaged viewers more than slides or code screencasts.
    - *Apply*: reveal diagram parts step by step on the matching words, and animate stills slowly.
    - *Src*: [GUO]; [PB-DOC].
    - *Conf*: widely agreed.
11. **Use a human voice, not a synthetic one**, if EditKaro ever adds voice-over.
    - *Why*: 6 of 7 tests.
    - *Src*: [MAYER] voice principle.
    - *Conf*: one source.

## 5. Podcast / interview (1-3 people, 1-3 cameras)

1. **Fix everything before cutting.** Sync all angles to the master audio. Correct each angle's
   framing, level and colour. Set the audio chain per mic (compressor, EQ, light noise reduction,
   peak control).
   - *Why*: every clip, short and timeline made later inherits the fixes, and audio fixes are easy
     to forget once cutting starts.
   - *Apply*: sync by audio cross-correlation. Apply the crop and rotation per angle once, and match
     angles to one colour reference.
   - *Src*: [RYAN]; [THINK-POD]; [SPOT-POD] (colour temperature match, sync check).
   - *Conf*: widely agreed.
2. **Keep the camera on the active speaker**, and switch to the wide or two-shot when both talk,
   overlap or laugh together.
   - *Why*: viewers want to see who is talking; the wide covers cross-talk.
   - *Apply*: run voice activity per mic (or diarization), and map overlap to the wide.
   - *Src*: [RYAN] (automatic multicam, wide "if we're both talking"); [DESC-POD].
   - *Conf*: widely agreed.
3. **Don't chase every word.** Ignore short interjections ("yeah", "haan", "right"), hold a
   listener's shot for a few seconds, and cut a little before or after a question/answer
   boundary, not exactly on it.
   - *Why*: chasing makes the edit restless, and cuts exactly on the boundary look stilted.
   - *Apply*: ignore speaking turns shorter than about 1-1.5 s. Use a minimum shot length of about
     2-3 s. Offset each speaker cut by 0.2-0.5 s from the voice change (all derived numbers;
     the source says "a few seconds").
   - *Src*: [MC-INT] "do not 'chase' the person speaking".
   - *Conf*: one source read (search snippets from other podcast guides agree).
4. **Use reaction shots on purpose.** Cut to the listener's face after a strong line, step back
   1-2 s to catch the reaction starting, and use reactions to hide cuts in the speaker's audio.
   - *Why*: reactions make a moment land, and they also cover removed speech.
   - *Apply*: score listener frames for expression change (smile, laugh, raised brows). After
     punchlines or surprising claims, insert a 1-3 s reaction. Lay reaction cutaways over cuts
     inside a long answer.
   - *Src*: [FIO-REAL]; [MC-INT] ("noddies" cover removed sections); [PB-DOC] (cover filler cuts
     with a second angle).
   - *Conf*: widely agreed.
5. **Never sit on one shot all episode.** With one camera, make virtual angles by cropping
   (wide / medium / close).
   - *Why*: a fixed grid makes every edit "glaringly obvious".
   - *Apply*: on a single 4K wide, alternate the crops at speaker changes and on emphasis.
   - *Src*: [DESC-POD]; [1OF10] punch-ins.
   - *Conf*: widely agreed.
6. **Open with a 15-40 s teaser of the best moment, labelled "coming up".** Then open on the wide
   shot to show the room, then the introductions. Skip long intros.
   - *Why*: the teaser hooks the viewer; the wide shot orients them.
   - *Apply*: pick the strongest self-contained quote and place it at 0:00 with a small "coming up"
     label. Show the wide for the first few seconds after the teaser.
   - *Src*: [THINK-POD]; [RYAN] (teaser in front, extra wide shots at the start); [DESC-POD] (cold
     open, no long intro); [MC-INT] (establishing shot, then the two-shot, then the guest's close-up
     with a name key).
   - *Conf*: widely agreed.
7. **Show a name lower-third on each person's first close-up**, and show it again after long gaps
   (30-45 min).
   - *Why*: viewers forget who is who.
   - *Src*: [MC-INT]; [PB-DOC].
   - *Conf*: widely agreed.
8. **Remove dead air at topic changes and the warm-up chat**, but keep laughs and natural beats.
   - *Src*: [SPOT-POD]; [RYAN] (trim to the "big finger point" that starts the show).
   - *Conf*: widely agreed.
9. **Mark segment and ad breaks with the show's logo sting and a short music bump.** Keep music
   very low (about -25 dB in his mix) under the outro.
   - *Why*: it gives a consistent rhythm across episodes.
   - *Apply*: use a channel template with the sting, bump and outro.
   - *Src*: [RYAN].
   - *Conf*: one source.
10. **Make clips from one self-contained moment.** Give each a single focus, keep it under about
    60 s, and burn in captions. Long guest monologues and hot takes make the best clips.
    - *Src*: [THINK-POD] ("a moment that stands alone ... not more than about a minute", captions);
      [DESC-POD] ("singular focus", burned-in subtitles); [RYAN] (4-10 teasers per episode).
    - *Conf*: widely agreed.
11. **Check sync over the whole episode, not just the start.**
    - *Why*: long recordings drift, and phone recordings with a variable frame rate drift most.
    - *Apply*: re-check the sync offset at 25 %, 50 % and 75 % of the episode. Convert phone files
      to a constant frame rate first.
    - *Src*: [SPOT-POD]; forum threads on variable frame rate (search snippets only).
    - *Conf*: one source read.

## 6. Gaming / let's play / stream highlights

1. **Cut anything that doesn't change the story.** That means loading, travel, menu housekeeping,
   repeated failure loops, filler cutscenes and commentary that narrates the obvious. Trim to the
   last bit of the voice waveform.
   - *Why*: "unnecessary dead space can really kill the video's pacing".
   - *Apply*: treat no voice plus low game novelty (repeated frames, menu screens by OCR) as a cut.
     Ripple-delete it, keeping the tail of the last word.
   - *Src*: [FINZAR]; [CUTSIO] ("cut anything that doesn't change the story state").
   - *Conf*: widely agreed.
2. **Keep comedic silence after a fail and tension pauses.** Keep loading only if it builds
   anticipation, and keep repeat attempts only when something new is learned.
   - *Src*: [CUTSIO].
   - *Conf*: one source (vendor).
3. **Watch each funny bit three times and cut it if it no longer works.**
   - *Why*: what feels funny while recording often isn't on later viewings.
   - *Apply*: ask Claude to rank the jokes and drop the weakest; test whether the flow improves
     without them.
   - *Src*: [FINZAR].
   - *Conf*: one source.
4. **Let the game sound play through jump scares and audio cues, then bring the voice back.** Lower
   the game sound under speech, especially during explanations.
   - *Why*: the game sound is the payoff at scares, and commentary is the payoff elsewhere.
   - *Apply*: keep separate mic and game tracks (or separate them). Duck the game under voice, but
     lift the ducking at loud game events.
   - *Src*: [CUTSIO].
   - *Conf*: one source.
5. **Zoom or track onto what matters.** That means the kill feed, on-screen text, the player
   character or the funny detail. Zoom the facecam only on big reactions.
   - *Why*: zooms tell viewers what to focus on; constant zooms numb them.
   - *Apply*: detect HUD events (kill feed by OCR, sudden explosions or flashes) and face-reaction
     peaks, then zoom 120-150 % for 1-3 s with easing (derived amounts).
   - *Src*: [FINZAR]; [CUTSIO].
   - *Conf*: widely agreed.
6. **Structure a highlight episode in segments.** One template:
   - cold-open payoff, 5-12 s;
   - setup, 30-60 s;
   - attempts montage, 2-6 min;
   - turning point, 30-90 s;
   - payoff, 30-120 s;
   - outro and next tease, 10-25 s.
   The total is 8-20 min.
   - *Src*: [CUTSIO].
   - *Conf*: one source (vendor).
7. **Show progress on screen** ("Attempt 3", "Day 2"), and restate the goal after big failures.
   - *Src*: [CUTSIO].
   - *Conf*: one source.
8. **Caption the punchlines with a pop animation.** He scales the text from 75-80 % to 120 % to
   115 % over frames 1, 4 and 7, in a bold font with a black stroke and shadow, near the centre.
   - *Src*: [FINZAR].
   - *Conf*: one source.
9. **Put a sound effect on transitions, and keep sound effects quiet (never in the red).** Save
   heavy hits for the few key moments.
   - *Src*: [FINZAR] ("one of the biggest mistakes ... sound effects way too loud").
   - *Conf*: one source read.
10. **Keep music low under gameplay and commentary, and use licensed tracks only.** He uses about
    -16 dB clip gain.
    - *Src*: [FINZAR].
    - *Conf*: one source.

## 7. Product review / unboxing

1. **Show the product and say its price at the start.** Use a hero shot or the box held up, and
   don't put a vlog before the review.
   - *Why*: review viewers come to decide whether to buy, and price decides whether they stay.
     Skipping ahead hurts the video's recommendations.
   - *Apply*: move the first product shot and the sentence with the price into the first 15 s, and
     cut preamble that isn't about the product.
   - *Src*: [THINK-REV]; [EPID-UNBOX] ("introduce the product verbally and physically").
   - *Conf*: widely agreed.
2. **Follow the order viewers expect:** price, then key features, then pros, then cons and deal
   breakers, then the verdict, including who it is for and who it isn't for.
   - *Apply*: check that the transcript has each part, flag a missing "cons" or verdict to the
     creator, and use the parts as chapter titles.
   - *Src*: [THINK-REV].
   - *Conf*: one source.
3. **Cover every feature mentioned with a close-up of that exact part, and show the product in
   use.**
   - *Why*: viewers want to see what you are talking about, and seeing it used is the payoff.
   - *Apply*: map each feature noun ("port", "camera bump", "hinge") to the closest shot of that
     part from the creator's B-roll (object detection plus Claude matching). If none exists, list
     it as a missing shot.
   - *Src*: [THINK-REV] ("if you're talking about the mic jack ... a closeup of that mic jack");
     [EPID-UNBOX].
   - *Conf*: widely agreed.
4. **Tighten long physical actions** (tape, peeling film) with jump cuts or a speed-up, but keep
   the crinkle and click sounds.
   - *Why*: "not every single second of footage is essential", while unboxing sounds are part of
     the appeal.
   - *Src*: [EPID-UNBOX].
   - *Conf*: one source.
5. **Put specs and price callouts on screen next to the product**, not in a corner.
   - *Why*: labels next to the object they describe help understanding.
   - *Src*: [EPID-UNBOX] (title cards, lower thirds, subtitles); [MAYER] spatial contiguity.
   - *Conf*: widely agreed.
6. **End on a hero shot and the verdict.** The source suggests 5-10 min in total.
   - *Src*: [EPID-UNBOX].
   - *Conf*: one source.
7. **Stay honest.** Keep the cons, and make sure the thumbnail and title promise what the video
   shows.
   - *Why*: YouTube reads a weak intro as a mismatch between title, thumbnail and content.
   - *Src*: [THINK-REV]; [SPOT-POD] ("don't make any promises ... you don't deliver"); [YT-RET].
   - *Conf*: widely agreed.
8. **Pull a sharp product frame for the thumbnail.**
   - *Apply*: pick the sharpest, best-lit frame of the product (a sharpness measure plus product
     detection).
   - *Src*: [THINK-REV].
   - *Conf*: one source.

## 8. Documentary / storytelling

1. **Transcribe every interview and work from the transcript.** Find quotes by search, sort them
   into a story order, and treat that as the paper edit.
   - *Src*: [PB-DOC]; [TIMR] ("spotting", then an assembly in story order).
   - *Conf*: widely agreed.
2. **Find the story already in the material, with a beginning, middle and end.** Link beats with
   "but" or "therefore", not "and then".
   - *Apply*: have Claude outline the beats and flag any joined by plain sequence ("and then").
   - *Src*: [PB-DOC] (construct a narrative). The but/therefore rule was seen only as search
     snippets.
   - *Conf*: widely agreed.
3. **When choices conflict, cut for emotion first.** The order is emotion (51 %), story, rhythm,
   eye-trace, the flat screen, then 3-D space.
   - *Apply*: when choosing between takes, prefer the one with the stronger feeling even if the
     framing or continuity is worse.
   - *Src*: [NFS-MURCH] (Walter Murch's Rule of Six).
   - *Conf*: one source (a classic).
4. **Hide interview cuts under B-roll or a second angle, and cut on movement.**
   - *Why*: bare jump cuts look unpolished in documentaries.
   - *Src*: [PB-DOC]; [VM-10].
   - *Conf*: widely agreed.
5. **Bring still photos to life.** Push or rise into the final framing over about 7-8 frames with
   an ease-out, while a blur clears from about 30 to 0, plus a camera or projector tick sound. A
   slow Ken Burns move also works.
   - *Src*: [MA-JH]; [PB-DOC].
   - *Conf*: widely agreed (the specific recipe: one source).
6. **Make a key word stick by match-cutting pages that contain it**, with the word centred. Start
   at about 8 frames per page, speed up, and add a tick on each cut.
   - *Src*: [MA-JH].
   - *Conf*: one source.
7. **Keep music subtle, and stop it as the key line lands.** Cut the music as the key line lands,
   cut to a silent reaction, then start a new cue on the cut. Sometimes withhold music completely.
   - *Why*: a cue that runs through the moment "softens the punch".
   - *Src*: [FIO-REAL]; [PB-DOC].
   - *Conf*: widely agreed.
8. **Stretch big moments with interview bite → reaction → bite.** Use percussion hits on reaction
   cuts, and keep freeze-frames and slow motion for the biggest moments only.
   - *Src*: [FIO-REAL].
   - *Conf*: one source.
9. **Show lower thirds with names, places and dates**, and repeat them when a person returns after
   a long gap.
   - *Src*: [PB-DOC].
   - *Conf*: one source.
10. **Kill your darlings.** Remove scenes you love that don't serve the story.
    - *Src*: [PB-DOC]; [TIMR].
    - *Conf*: widely agreed.
11. **Optionally, add texture for a tactile look**: paper, film grain, light leaks on transitions.
    It is a style choice, so offer it, don't default to it.
    - *Src*: [MA-JH].
    - *Conf*: one source.

## 9. Short motivational / story videos

1. **Hook within the first seconds.** That means a question, a striking line or the payoff shown
   first.
   - *Src*: [AN-TIPS] ("the first five seconds"); [YT-HOOK].
   - *Conf*: widely agreed.
2. **One emotional idea per video, one focus per clip.**
   - *Src*: [AN-TIPS]; [DESC-POD].
   - *Conf*: widely agreed.
3. **Build the sound first** (voice, music, a few sound effects), then lay pictures on it.
   - *Why*: timing problems show up at once, and the pace is set before any pictures go in.
   - *Apply*: choose the music by the speech's energy curve, then cut to it.
   - *Src*: [TIMR].
   - *Conf*: one source.
4. **Shape the music to the arc.** Build toward the payoff, cut the music on the key line, use
   silence for the turn, and resolve at the end.
   - *Src*: [FIO-REAL]; [TIMR].
   - *Conf*: widely agreed.
5. **Match cut speed to the mood.** Serious or sad stories get slower, gentler cuts; frenetic
   cutting feels insincere.
   - *Src*: [AN-TIPS]; [NFS-OFF].
   - *Conf*: widely agreed.
6. **On social, change the picture at least every ~10 s.**
   - *Src*: [AN-TIPS].
   - *Conf*: one source.
7. **Show, don't tell.** Use faces, body language and place rather than extra words.
   - *Src*: [AN-TIPS].
   - *Conf*: one source.
8. **For vertical versions:** 1080×1920, under about 60 s, captions burned in, large and centred.
   - *Src*: [THINK-POD]; [DESC-POD].
   - *Conf*: widely agreed.
9. **Use contrast or surprise once.** A freeze-frame, a sudden silence or an unexpected cut snaps
   attention back, but only once or twice per piece.
   - *Src*: [TIMR].
   - *Conf*: one source.
10. **Never fake stakes or conflict.**
    - *Src*: [CUTCON].
    - *Conf*: one source.

---

## 10. The professional workflow

| Stage | What a pro does | What EditKaro can do |
|---|---|---|
| Organise | Use a folder template per project; name angles (Host / Guest / Wide); back up to two places; transcribe everything. [PB-DOC][RYAN][THINK-POD] | Check every file (resolution, frame rate, variable or constant frame rate, HDR or SDR, audio channels). Convert variable-frame-rate phone files to constant (seen only in forum snippets). Transcribe with word timings. |
| Prepare | Sync; fix framing, colour and audio per source before cutting. [RYAN][SPOT-POD] | Sync by audio; colour-match angles; set the voice chain once. |
| Selects / spotting | Cut out the junk and keep usable clips. Some editors stack timelines ("pancake") to drag selects across. [TIMR][NFS-TRAVEL] | Claude marks keep or drop per take from the transcript and shot quality. |
| Assembly | Put the selects in rough story order with temp music, then play end to end to find gaps and missing shots. It is long and rough: no effects, no colour. [FIO-STAGES][TIMR] | Build the beat outline from the genre's structure (sections 1-9); list missing shots for the creator. |
| Rough cut | Rework story and flow; most of the hard work happens here. [FIO-STAGES] | Reorder and tighten; settle the hook and ending. |
| Fine cut | Tighten gaps and breaths, add J and L cuts, check that B-roll matches the words, remove flash frames. [BOG][PB-DOC][VM-10] | Run the tightening rules; place B-roll on word timestamps; add the 2-frame audio crossfades. |
| Picture lock | Freeze the edit so colour and sound can start; changes after the lock are costly. [FIO-STAGES] | Lock the clip list before the colour and mix stages so they don't need redoing. |
| Colour | Correct first (exposure, white balance), then grade the look; match all shots. [SPOT-POD][RYAN] (the "correct, then grade" order: snippets only) | Auto white balance and exposure match per scene; one channel look applied last. |
| Sound mix | Dialogue first; music "lower than feels right", raised only in gaps; sound effects not too loud. Export to about -14 LUFS integrated, or -12 to -14 ([FIO-LOUD]); some mixers use -16 LUFS for dialogue-led work [FINCHLEY], with a -1 dBTP true-peak ceiling (snippets). YouTube turns loud uploads down. [VM-10][FINZAR][FIO-LOUD] | Duck music under speech; measure loudness and normalise once at the end. |
| Export | Use YouTube's recommended settings (section 11). | Fixed export preset. |

**Review passes.** Watch the whole cut once per purpose.
- **Pass 1, story** (normal speed, no stopping): is it clear what the video is about by 0:30? Is
  each section necessary? Are there any repeats? [BOG][BEAST]
- **Pass 2, pacing:** flat stretches, tempo changes without a reason, and the back half going weak.
  [NFS-OFF][BEAST]
- **Pass 3, eye-trace and visuals:** does each B-roll match its words? Does each zoom centre on the
  subject? Can the viewer find the next element without searching? [BOG][MAYER]
- **Pass 4, audio:** level jumps, clicks at cuts, music over speech, sync drift late in the video,
  sound effects too loud. [VM-10][FINZAR][SPOT-POD]
- **Pass 5, text:** typos, names, technical terms, reading time, one consistent font, enough
  contrast, all parts of a graphic leaving together. [VM-10][TS-EDIT]
- **Pass 6, technical:** zoom in on every cut to look for flash frames; check dissolves have enough
  handle and no ghost frames. [VM-10]
- **Final**: export, then watch the exported file on a different screen, with speakers rather than
  headphones, section by section. If possible, have a second person watch. [PB-QC]

## 11. YouTube specifics

**The first 30 seconds**
- YouTube's "intro" figure is the share of viewers still watching at 30 s.
  - A weak intro usually means the title or thumbnail doesn't match the opening. YouTube's advice
    is to check that match and to try different opening styles. [YT-RET][YT-RET2]
- State the topic within about 5 s. Use a question, a preview of the payoff, or a cold open.
  [YT-HOOK]
- Put branding later; "a flashy intro ... is not the star of the video". [YT-15S]
- The first minute must show that the thumbnail's promise will be met. [BEAST]

**Reading the retention graph, and what editors change**
- **Dips** (viewers skip or leave): open the dip and find the cause, such as a slow setup, a
  repeat, an off-topic stretch or an ad that isn't woven in. Fix that pattern in the next edit.
  [YT-RET][BEAST]
  - The memo's woven-in brand deals dipped far less than a classic ad read. [BEAST]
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
  explainers, chapters double as the skimming aid. [GUO]

**End screens** [YT-END]
- They go in the last 5-20 s of the video, and the video must be at least 25 s long.
- Up to 4 elements on 16:9.
- Plan the final 20 s while editing and leave room for the elements.
- Watermarks and card teasers are hidden during the end screen, and viewers can hide end screens.
- The memo says endings must be abrupt to protect retention. [BEAST]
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
| Music drowns the voice; levels jump between clips | Music "lower than feels right", raised in gaps; dialogue levelled; loudness measured | [VM-10][FIO-LOUD] |
| Audio out of sync (or drifting late in the video) | Check sync through the whole video; fix the frame rate first | [VM-10][SPOT-POD] |
| Clicks and breaths at cuts; long gaps | Tight gaps, no breaths, 2-frame audio crossfades | [BOG][1OF10] |
| Jump cuts between two near-identical frames | Change shot size or angle, or cover with B-roll | [VM-10][PB-DOC][1OF10] |
| Flash frames; dissolves that run out of handle; ghost frames | Zoom into every cut; dissolve only between fully established shots | [VM-10] |
| Cube spins, wipes, a different transition each time | Cuts and dissolves by default; effects only with a reason | [VM-10][TS-SR2] |
| Many fonts, poor contrast, typos, text gone too fast or staying too long | One or two fonts, strong contrast, readable timing, proofreading | [VM-10] |
| Parts of a graphic fading out at different times ("staggered outs") | Same out-point for all layers | [VM-10] |
| Zooms and shakes everywhere; zooms into empty corners | Motion only on static frames; zoom centred on the subject | [BOG][CUTCON] |
| Decorative B-roll unrelated to the words | B-roll that shows the exact thing said, on the word | [BOG][MAYER] |
| One tempo all through; random speed changes | Planned peaks and valleys with a reason for each change | [NFS-OFF][TIMR] |
| Long intro or logo before the hook | Hook in the first seconds, branding later | [YT-15S][1OF10] |
| Keeping every nice shot | Kill your darlings; drop shots that slow the edit | [PB-DOC][FS-VLOG][TIMR] |
| Shots with different colour side by side | Correct, then grade, then match angles | [SPOT-POD] |
| A static shot next to handheld shots | Add matching movement | [NFS-TRAVEL] |
| A promise in the title or thumbnail that the video doesn't keep | Make the opening deliver the promise | [YT-RET][SPOT-POD][BEAST] |
| Polishing the first 30 s for two days | Assembly first, then refine | [TIMR] |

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
   - *Src*: [RYAN] (the same folder and project template every episode, an assets bin with logo
     animation, outro and theme music, a sponsor graphic); [THINK-POD] (caption style saved as a
     style); [FINZAR] (the same text settings and zoom presets "all the time").
   - *Conf*: widely agreed.
   - *Apply*: EditKaro keeps a per-channel profile file read by every genre playbook, so a vlog
     and a review from the same creator look related.
2. **Keep the cutting rhythm consistent** (the same gap tightness, punch-in amounts and B-roll
   density), while each genre keeps its own structure.
   - *Apply (derived)*: learn these numbers from the creator's accepted edits and past retention,
     then hold them steady.
3. **Repeat signature elements on purpose**, such as a sting at segment breaks, a recurring outro
   line, or a texture style.
   - *Src*: [RYAN]; [MA-JH] (take one or two elements you like from a style and make them your own,
     rather than copying a whole style); [NFS-NEISTAT] (a signature music and cut style is part of
     the brand).
   - *Conf*: widely agreed.
4. **Review the style every few months against what performs**, and change one element at a time
   (derived; vendor guides seen as snippets say the same).

---

## Sources read

Web pages (fetched and read):
- [YT-ENC] YouTube Help, "YouTube recommended upload encoding settings": https://support.google.com/youtube/answer/1722171
- [YT-RET] YouTube Help, "Measure key moments for audience retention": https://support.google.com/youtube/answer/9314415
- [YT-RET2] YouTube Help, audience retention report: https://support.google.com/youtube/answer/1715160
- [YT-CHAP] YouTube Help, "Video chapters": https://support.google.com/youtube/answer/9884579
- [YT-END] YouTube Help, "Add end screens to videos": https://support.google.com/youtube/answer/6388789
- [YT-CAP] YouTube Help, "Add subtitles & captions": https://support.google.com/youtube/answer/2734796
- [YT-15S] YouTube Official Blog, "YouTube Creator Playbook tips: the first 15 seconds": https://blog.youtube/creator-and-artist-stories/youtube-creator-playbook-tips-first-15
- [YT-HOOK] YouTube Official Blog, "Four tips to hook your viewers": https://blog.youtube/creator-and-artist-stories/four-tips-to-hook-your-viewers-on/
- [FIO-STAGES] Frame.io Workflow Guide, "Editing stages": https://workflow.frame.io/guide/editing-stages
- [FIO-LOUD] Frame.io Workflow Guide, "Loudness for YouTube": https://workflow.frame.io/guide/loudness-for-youtube
- [FIO-REAL] Frame.io Insider, reality-TV editing techniques (reactions, stings, bites): https://blog.frame.io/2017/10/25/4-reality-tv-editing-techniques/
- [MAYER] R. E. Mayer, "Research-Based Principles for Designing Multimedia Instruction" (tests and effect sizes, after Mayer 2021): https://www.unh.edu/teaching-learning-resource-hub/sites/default/files/media/2023-06/itow-research-based-principles-for-designing-multimedia-instruction-mayer.pdf
- [GUO] Guo, Kim, Rubin (2014), "How Video Production Affects Student Engagement: An Empirical Study of MOOC Videos", ACM L@S: https://www.cs.rochester.edu/hci/pubs/pdfs/edX-MOOC-video-production-and-engagement_LAS-2014.pdf
- [BEAST] Summary of the leaked "How to succeed in MrBeast production" memo: https://www.alexanderjarvis.com/memo-how-to-succeed-in-mrbeast-production/ (a secondary summary of a leaked document)
- [PB-DOC] PremiumBeat, video editing tips for cutting a documentary: https://www.premiumbeat.com/blog/12-video-editing-tips-cutting-documentary/
- [PB-QC] PremiumBeat, final-draft quality check tips: https://www.premiumbeat.com/blog/video-editing-final-draft-checklist
- [VM-10] Videomaker, "Top 10 Editing Mistakes to Avoid": https://www.videomaker.com/article/c3/15706-top-10-editing-mistakes-to-avoid
- [NFS-TRAVEL] No Film School, "5 Editing Techniques You Can Use to Make Better Travel Videos": https://nofilmschool.com/editing-techniques-better-travel-videos
- [NFS-OFF] No Film School, "Why Your Edit Feels Off (And How to Fix It)": https://nofilmschool.com/why-your-edit-feels-off
- [NFS-NEISTAT] No Film School, 7 storytelling techniques of Casey Neistat: https://nofilmschool.com/2016/08/7-storytelling-techniques-you-can-learn-filmmaker-youtube-star-casey-neistat
- [NFS-MURCH] No Film School, Walter Murch's 6 rules for cutting: https://nofilmschool.com/2016/11/6-rules-good-cutting-according-oscar-winning-editor-walter-murch
- [FS-VLOG] Fstoppers, "Tips for Structuring Great Vlog Content": https://fstoppers.com/originals/tips-structuring-great-vlog-content-133011
- [MC-INT] Media College, "Editing Interviews": https://mediacollege.com/video/interviews/editing.html
- [DESC-POD] Descript, adding video to your podcast, common mistakes: https://www.descript.com/blog/article/adding-video-to-your-podcast-avoid-these-common-mistakes
- [SPOT-POD] Spotify for Creators, "How to edit your video podcast like a pro": https://creators.spotify.com/resources/video-podcast-editing
- [TS-SR2] TechSmith Academy, "Screen Recording Basics: Video Editing, Part 2": https://www.techsmith.com/learn/tutorials/academy/screen-recording-basics-video-editing-part-2/
- [TS-EDIT] TechSmith, editing a screen recording without re-recording: https://techsmith.com/blog/how-to-edit-screen-recording/
- [1OF10] 1of10, talking-head video guide: https://1of10.com/blog/talking-head-video/
- [EPID-UNBOX] Epidemic Sound, "How to make a great unboxing video: 20 top tips": https://epidemicsound.com/blog/unboxing-videos
- [CUTSIO] Cutsio blog, editing let's-play videos faster (vendor): https://cutsio.com/blog/how-to-edit-lets-play-videos-faster
- [AN-TIPS] Audio Network, video editing tips to keep the audience hooked: https://blog.audionetwork.com/the-edit/production/video-editing-tips
- [FINCHLEY] Finchley, podcast microphone guide (only its takeaways on -16 LUFS and ducking were used): https://www.finchley.co.uk/finchley-learning/visual-podcast/video-execution-of-a-professional-podcast-the-post-production-guide-editing-considerations

YouTube videos (English subtitles read, not the videos themselves):
- [BOG] "How to edit for retention (feedback to a video editor)" (BogXD, 6RkyyjQKYIA)
- [CUTCON] "The Terrible Truth About Retention Editing" (Cutting Concepts, nlWcTZwKsas)
- [THINK-POD] "How To EDIT and EXPORT Video Podcasts (Beginner's Guide)" (Think Media, YX8HT0sZ9Lo)
- [RYAN] "How to Edit a Professional Multi-Cam Video Podcast in Adobe Premiere Pro - UNDER 30 MIN" (Ryan Snaadt, ygXsn1HR3sM); the first ~27 minutes of a 41-minute video were read
- [MA-JH] "How To Edit A Documentary Like Johnny Harris" (Motion Array Tutorials, nZrPVUzYHKE)
- [THINK-REV] "How to Create a Product Review Video (That Actually Gets Views!)" (Think Media, 8SiRTLIXSzE)
- [SR3] "3 TIPS for editing SCREEN RECORDINGS in Premiere Pro - how to make interesting screencasts" (channel not shown by search, Wvesv9hc7Ig)
- [FINZAR] "How to Edit a Gaming Video (For Beginners)" (finzar, lYj7Mouw-dc)
- [TIMR] "The ONLY 5 Editing Secrets You Need to Tell Any Story" (Tim Runia, dhpazqW_OaU)

Seen only as search-result snippets and not counted as read: the YouTube loudness of about
-14 LUFS and the -1 dBTP ceiling; music under dialogue at about -18 to -25 dB; the 30-degree
rule; the South Park "but / therefore" rule; variable frame rate and sync drift in phone footage
(Adobe and Apple forum threads); vendor style-guide pages. Two Hindi-language videos (by Abhay PS
Rajawat) were not used: their English subtitles failed to download (HTTP 429).
