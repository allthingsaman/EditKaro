# Cutting, pacing and story structure: rules for EditKaro

Research notes for an automated editor of talking-to-camera footage (phone, 16:9, Hindi / Hinglish / English YouTube creators).
Each rule says what to do, when it applies and when it does not, why, how a program could do it, where it comes from, and how sure we are.

"Widely agreed" means two or more independent sources say it.
"One source" means only one source says it, so treat it as a starting value to tune.
"Inference" means no source says it directly: it is my suggestion, built from the sourced rules nearby.

Frame counts are given at 30 fps (1 frame = 33 ms), which is what most phones record.

---

## A. The priority order behind every cut

### 1. Judge every cut by emotion first, then story, then rhythm, and only then by where the eye is.
- **Numbers:** Murch's "rule of six" weights: emotion 51%, story 23%, rhythm 10%, eye-trace 7%, flat screen direction 5%, 3D space 4%. Emotion alone outweighs the other five together.
- **When:** every cut, every genre. When two candidate cuts compete, keep the one that keeps the feeling of the moment, even if it is technically rougher.
- **Why:** getting the higher items right hides problems in the lower ones, but not the other way round ("don't ever give up emotion before story").
- **Automate:** when the plan has to choose between a cleaner cut point and keeping an emotional beat (laugh, voice breaking, long look, punchline pause), score emotion higher. Never let "remove every pause" (a rhythm rule) delete a pause that carries a feeling (rule 11).
- **Source:** StudioBinder, "The Book Every Editor Has to Read: Walter Murch and In the Blink of an Eye" (StudioBinder, PKYeClvvlTw); PremiumBeat "When and where to make the cut"; No Film School "6 rules for good cutting"; Film Riot "6 Rules for Cinematic Editing" (Film Riot, 9_KOfYrxcF4).
- **Confidence:** widely agreed.

### 2. Cut where a thought ends: the natural "blink" point.
- **Numbers:** Murch found the actor blinked "within a few frames" of where he felt the cut should be.
- **When:** any cut inside or between sentences of a talking head. It does not apply to cuts made for comedy timing (rule 12), which follow the joke.
- **Why:** people blink when a thought is complete. A cut at that moment feels like the viewer's own blink, so it is not noticed.
- **Automate:** prefer cut points at sentence ends and clause ends (from the transcript). Where face landmarks are available, measure the blink (eye openness) and nudge the cut to within about 2 to 4 frames of a blink that sits near the end of a thought.
- **Source:** StudioBinder (PKYeClvvlTw); PremiumBeat "When and where to make the cut".
- **Confidence:** widely agreed for the idea. The blink-nudge is one source (Murch).

### 3. Keep the viewer's eye in the same place across a cut.
- **When:** every cut, and more strongly in fast-paced online video. No Film School argues eye-trace matters more online than Murch's 7%, because shots are shorter and screens smaller.
- **Why:** if the eye must jump across the screen at every cut, the viewer loses a moment and feels the cut. A cut from top-right focus to bottom-left focus is jarring.
- **Automate:** track the face centre (or the main point of interest) on both sides of a cut. Penalise cuts where it moves far across the frame. When punching in, scale around the eyes so they stay near the same screen spot. When placing a text pop-up, put it near where the eye already is, not in the opposite corner.
- **Source:** "How to edit SO good your viewers get addicted to your videos" (Learn By Leo, sLgHqZSe2o0); "How To Edit A Talking Head Video (The Actual Principles)" (John Hague, HpZ8JCpOEn8); No Film School "Editing: eye trace".
- **Confidence:** widely agreed.

---

## B. Jump cuts in talking-head video

### 4. Accept jump cuts in YouTube talking heads, but hide the ones that look like mistakes.
- **When:** single-camera talking heads (vlogs, explainers, reviews, tutorials). In documentary-style or "serious" pieces, plain jump cuts are seen as unprofessional and should be covered.
- **Why:** YouTube viewers expect jump cuts and they keep the talk moving. But "way too many" visible jumps are jarring, and an accidental-looking one looks sloppy.
- **Automate:** after cutting pauses and retakes, list every jump cut. For each one, measure how much the head moved between the last frame before and the first frame after (face box position and size). A small, still match can stay as a plain cut or get a smooth cut (rule 8). A medium move needs a punch-in (rule 6). A large move, or several jumps close together, needs B-roll (rule 7).
- **Source:** "Hide Jump Cuts Like a PRO" (Premiere Gal, wVmi89tBORc); Vimeo and Wikipedia on jump cuts (search); PremiumBeat "12 video editing tips for cutting a documentary".
- **Confidence:** widely agreed.

### 5. Make each jump cut tight: the next phrase starts almost where the last one ended.
- **Numbers:** one editor says leave no silence at all and let the last syllable meet the first syllable of the next phrase, then add frames to side B one frame at a time until it sounds clean. Rule 9 gives the gentler default.
- **When:** entertainment, vlogs and fast explainers. Not for emotional, reflective or "hang-out" content (rule 10).
- **Why:** the jump cut exists to remove dead time. Leaving a little silence on each side of every cut adds up, slows the pace and wastes the cut.
- **Automate:** trim each side of a jump cut to the word boundaries from word timestamps, then add back only the small pad from rule 9. Check that the first phoneme of the next word is not clipped: keep its onset plus 1 to 2 frames.
- **Source:** "5 MORE Editing Mistakes YouTubers Do That I Hate..." (HillierSmith, QR8LxximqWI; note: the English subtitles of this video are a machine translation, so the exact wording is rough).
- **Confidence:** one source for "zero gap". The general "tighten every cut" idea is widely agreed (Think Media xCl_zqJdjAc, Frame.io "Tighten your edit").

### 6. Use a punch-in (scale up) on the clip after a jump cut, then punch back out at a later jump.
- **Numbers:** common punch-in scale is 110% to 120%. A quick emphasis "pop" is about 8% to 15% larger. A digital punch-in is lossless only while the source has spare pixels: 4K footage in a 1080p timeline can go to about 200% without losing detail. 1080p footage loses sharpness as soon as it is scaled up.
- **When:** single-camera jump cuts where the head moved a little. Also to stress an important line (zoom in "when I say something important"). Do not escalate in-in-in: alternate between two framings ("cut-in, cut-back").
- **Why:** a change of shot size makes the jump read as a deliberate camera change. A cut between two nearly identical framings is what jars (Murch's bee-hive point; the 30-degree rule). So the size change must be clearly visible, not 103%.
- **Automate:** keep two framings, wide (100%) and close (about 115%, more if the source is 4K). Switch framing at jump cuts, centred on the eyes (rule 3). Read the source resolution first and cap the zoom at what it can take sharply. A small sideways shift of the subject during the punch-in adds variety, but keep it small so the eye does not jump.
- **Source:** Premiere Gal (wVmi89tBORc); Think Media "How to Edit Talking Head Videos" (xCl_zqJdjAc, "crop in and crop out"); vidIQ "4 Editing Secrets Small Channels Learn Too Late" (hY4pybwOUq0, "cut-in, cut-back"); Learn By Leo (sLgHqZSe2o0); percentages from editing-tool tutorials (Submagic, Cursa, Pippit, found by search); 200% from Adobe and Apple community forums (search); 30-degree rule (Wikipedia, StudioBinder).
- **Confidence:** widely agreed that punch-ins hide jump cuts. The 110–120% figure is widely repeated but comes from tutorials, not a standard. A "20% size change" rule exists only as practitioner lore (one blog).

### 7. Cover a run of jump cuts with B-roll, and start the B-roll slightly before the jump cut.
- **When:** when several jump cuts sit close together, when the head moved a lot, or when the speaker restarted a sentence.
- **Why:** if the B-roll starts exactly at the audio jump, the visual cut and the audio jump happen together and the viewer feels the cut. If the B-roll is already on screen when the audio jumps, it is very hard to notice.
- **Automate:** place the B-roll in-point a few hundred milliseconds to a word before the audio edit, and its out-point after the jump, ideally at a sentence end. The B-roll must match the words (rule 23).
- **Source:** Premiere Gal (wVmi89tBORc); Think Media (xCl_zqJdjAc); PremiumBeat "5 tips for editing interview soundbites".
- **Confidence:** widely agreed for covering with B-roll. "Start it before the jump" is one source.

### 8. Use a smooth (morph) cut only when the head is in nearly the same place and moving the same way, and keep it short.
- **Numbers:** about 8 to 10 frames (270 to 330 ms). Default transition lengths of half a second to one second are too long for talking heads. In DaVinci Resolve the tool is "Smooth Cut". Another source gives 4 to 8 frames.
- **When:** small pauses removed mid-thought, with the head still on both sides. It fails with large head turns, gestures, big facial expressions, or a head moving in opposite directions on the two sides of the cut.
- **Why:** it blends the frames so the jump disappears. When it fails, it makes a visible warp, which is worse than a plain jump cut.
- **Automate:** allow a smooth cut only when the face-box difference across the cut is very small and the head motion has the same direction on both sides. Otherwise choose a punch-in or B-roll. Roll the cut point a few frames forward or back to find the best match. Do not use it to hide edits that change the speaker's meaning.
- **Source:** ProVideo Coalition "The literal invisible cut: mastering the fluid morph"; Think Media (xCl_zqJdjAc, the "flow" effect); Princeton "Editing remote interviews" (search).
- **Confidence:** widely agreed on when it works. 8–10 frames is one source.

---

## C. Pauses, breaths, "um / uh", false starts and retakes

### 9. Shorten the pause between sentences to about 1/3 second, and the pause at a comma to about half that.
- **Numbers:** about 330 ms (10 frames at 30 fps) between sentences for most English speakers. A comma pause is about half a sentence pause (about 150 to 170 ms). Tight entertainment style can go lower, down to almost zero (rule 5). In natural read speech, sentence pauses run roughly 200 to 1000 ms, and paragraph pauses are longer than sentence pauses.
- **When:** the default for every genre except emotional or deliberate beats (rules 10 to 12).
- **Why:** when the video cut makes the next sentence "crash" into the last one, there is no breathing room. A short, regular gap sounds like fluent speech.
- **Automate:** do not set one fixed gap. Measure this speaker's own pauses first (from word timestamps), then shrink long pauses to a target in the 150 to 400 ms range, with the target set by the style dial. Keep paragraph or topic breaks longer than sentence breaks. Speakers and languages differ in natural tempo, so calibrate per speaker, including for Hindi and Hinglish.
- **Source:** Larry Jordan "FCP X: Better Dialog Editing"; speech-research summaries of sentence-boundary pauses (search); Stivers et al. 2009, PNAS (gaps between turns differ between languages, within about 250 ms of the cross-language mean; search).
- **Confidence:** one source for the 1/3-second figure. Widely agreed that some gap should stay.

### 10. Let the style decide how many pauses to cut: "companionship" videos keep more air, "entertainment" videos keep less.
- **Numbers:** a 26-minute talk-in-the-car video with only 17 cuts (one cut every 90 seconds on average) works for its audience. MrBeast-style videos cut constantly.
- **When:** pick the style per video: vlog, hang-out, podcast, emotional story = looser; listicle, fast explainer, entertainment = tighter.
- **Why:** removing every pause is "the most important thing for entertainment, but it takes away from authenticity". Viewers who come to feel they are spending time with someone leave when the edit feels hyper.
- **Automate:** expose a single "tightness" setting that scales the pause target from rule 9 and the cut density. Let Claude choose it from the genre and the speaker's energy.
- **Source:** Learn By Leo (sLgHqZSe2o0); SoundGirls "How to avoid over-editing podcasts"; Pacific Content "Editing, um, dialogue".
- **Confidence:** widely agreed.

### 11. Keep a pause where it does a job: before a reveal, after a punchline, at a feeling, or after a dense stretch.
- **When:** dramatic beats, emotional moments, a question left hanging, a punchline. Also after a long, dense explanation, add an intentional pause so people can digest it.
- **Why:** cutting every pause cuts out the emotion and the rhythm. One editor's side-by-side of a film scene with and without pauses shows the tight version loses its feeling.
- **Automate:** mark protected pauses before cutting. Signals: the next words are a punchline or reveal; a laugh follows; the voice pitch or loudness drops sharply (emotion); a question is followed by silence; the line ends a section. Cap protected pauses (for example at 1.0 to 1.5 s; inference), and never remove them entirely.
- **Source:** John Hague (HpZ8JCpOEn8); SoundGirls "How to avoid over-editing podcasts"; Pacific Content "Editing, um, dialogue".
- **Confidence:** widely agreed. The cap value is an inference.

### 12. In comedy, protect the beat after the punchline and show the reaction.
- **Numbers:** "just a few extra frames added or trimmed can be the difference between a joke landing or not."
- **When:** jokes, banter, podcasts with a laugh. Sources disagree on how long: one says the pause after a joke must be long enough, another warns that an unneeded pause kills comedy. So keep a short beat, not a long one.
- **Why:** the audience needs a moment to get the joke, and a reaction shot (or the speaker's own grin) helps it land.
- **Automate:** do not tighten the gap right after a punchline down to the default. Keep the laugh or the reaction in full. In multi-camera footage, cut to the listener's reaction at the punchline. Cut away once the reaction peaks, so the moment does not go slack.
- **Source:** PremiumBeat "How to edit comedy scenes for maximum laughs"; Descript "Learn how to edit a comedy clip and make your jokes land".
- **Confidence:** widely agreed on keeping the beat and reaction. Exact length depends on the joke.

### 13. Remove most "um / uh" fillers, but not all, and only where they come out cleanly.
- **Numbers:** "a couple of 'ums'" is fine. "Every other word" is too many.
- **When:** remove fillers between thoughts. Keep them when a speaker is visibly thinking before an answer, when removal would clip the next word (a fast speaker), or in conversational podcasts where they are part of the voice.
- **Why:** removing fillers makes the speaker sound sharper ("more intelligent"), but removing every one makes people "sound scripted" or robotic, and fillers often sit right against the next word, so cutting them breaks rhythm.
- **Automate:** detect fillers from the transcript (for Hindi and Hinglish this includes words like "matlab", "basically", "toh", "na" used as fillers, which needs care). Remove a filler only when there is a clear gap of silence or low level on both sides. When it is glued to the next word, either keep it or cut it with a short crossfade (rule 16). Then re-check the gap length with rule 9.
- **Source:** SoundGirls "How to avoid over-editing podcasts"; Pacific Content "Editing, um, dialogue"; Frame.io "5 Essential Strategies to Cut the Fat"; Descript "Fine edits" (do not one-click remove fillers on conversational shows); Premiere Gal (wVmi89tBORc, the "um" glued to the next word).
- **Confidence:** widely agreed.

### 14. Keep the breath before a sentence. Lower loud breaths instead of deleting them.
- **When:** every speech edit. Remove only long, loud breaths, mostly at the start of a sentence.
- **Why:** listeners do not notice breaths, but they notice at once when breaths are missing. A deleted breath makes an edit sound sharp.
- **Automate:** when trimming before a sentence, keep the breath that leads into it. Detect breaths (short broadband noise without voicing) and turn loud ones down (for example by 6 to 10 dB; inference) rather than cut them. If a cut needs a breath, reuse one that already follows a word end in the same take.
- **Source:** Larry Jordan "FCP X: Better Dialog Editing"; SoundGirls "How to avoid over-editing podcasts"; Pacific Content "Editing, um, dialogue"; Sound On Sound podcast dialogue editing (search).
- **Confidence:** widely agreed. The dB value is an inference.

### 15. When a line was said more than once, keep the last complete, fluent take.
- **Numbers:** one creator finds the last take is the best "95% of the time".
- **When:** creators who restart lines after mistakes (very common with phone-recorded talking heads).
- **Why:** people repeat until they get it right. Skipping straight to the last good take is fast and nearly always correct.
- **Automate:** find groups of near-identical phrases (same opening words or high text overlap) that are close in time. Keep the last one that is complete and has no stumble. Drop earlier ones, and also drop fragments that stop mid-sentence. Flag cases where an earlier take sounds clearly better (more energy, no stumble) for Claude to choose. Never join pieces of different takes in a way that changes what the person meant.
- **Source:** Think Media (xCl_zqJdjAc); PremiumBeat "5 tips for editing interview soundbites" (no putting words in people's mouths); Pacific Content (keep the original meaning).
- **Confidence:** one source for "last take is best". Widely agreed on keeping meaning.

### 16. Make every audio cut inaudible: cut in quiet "valleys", add a very short crossfade, and match loudness across the cut.
- **Numbers:** a 2-frame (about 66 ms) audio crossfade on every speech cut.
- **When:** every speech cut.
- **Why:** cuts inside a waveform click and pop. The end of a sentence is often quieter than the next start, and that loudness jump draws more attention than the picture jump.
- **Automate:** snap each cut to the nearest low-energy point between words or syllables. Put a 2-frame crossfade on all speech cuts. Measure loudness just before and just after each cut and even them out with short gain changes. Fill any silence with the take's own room tone, never digital silence. Check that the pitch and tone of voice match on both sides (a mismatched intonation is heard at once).
- **Source:** Premiere Gal (wVmi89tBORc); PremiumBeat "5 tips for editing interview soundbites"; Descript "Fine edits"; Pacific Content "Editing, um, dialogue".
- **Confidence:** widely agreed.

---

## D. J-cuts, L-cuts and cutting on action

### 17. Use L-cuts in conversation and when going into B-roll; use J-cuts to pull the viewer into the next shot or section.
- **Numbers:** sources suggest an audio lead or lag of about 3 to 12 frames (100 to 400 ms) for a dialogue split edit, starting small and adjusting by ear. For B-roll, the speaker's voice simply continues over it.
- **When:** podcasts and interviews (hear a line while seeing the listener), going from talking head into B-roll and back, and opening a new section (start its sound a moment early).
- **Why:** split edits keep the flow and act as "a cushion to get to the next place". Cutting picture and sound at the same instant on every cut gives a choppy, "staccato" feel. Murch criticises cutting picture on every line ("Dragnet" style).
- **Automate:** when returning from B-roll to the face, let the speaker's voice start a few frames before the face returns (J). When leaving the face for B-roll, keep the voice running over the B-roll (L). Bring in natural sound of the B-roll quietly under the voice. In two-person podcasts, offset the camera change from the speaker change by a few frames rather than cutting exactly at the first syllable (inference from Murch).
- **Source:** Adobe "J-cut and L-cut"; Hollyland "How to use B-roll in an interview documentary"; StudioBinder (PKYeClvvlTw, Dragnet); PremiumBeat "When and where to make the cut"; University of Missouri page (3 to 12 frames, search only).
- **Confidence:** widely agreed on use. The frame numbers come from secondary sources.

### 18. Cut on action: change shot in the middle of a movement, not before it.
- **Numbers:** overlap the movement by about 2 to 5 frames across the cut (editors Dmytryk: 3 to 5 frames; Pepperman: 2 to 3 frames). A shot shorter than about 8 frames does not register with viewers.
- **When:** multi-camera footage, cutting between angles, and in talking heads cutting on a gesture, a head turn, a glance off-camera or a shift in the seat.
- **Why:** the eye follows the movement across the cut, so the cut goes unnoticed. A cut too early in a movement gives a "mental hiccup".
- **Automate:** detect motion peaks (hand, head) from pose or optical flow. When a cut must happen near one, place it a few frames into the movement. Never create a shot shorter than about 8 frames (270 ms) except as a deliberate flash.
- **Source:** Wikipedia "Cutting on action" and a Flinders University thesis citing Dmytryk and Pepperman (search); PremiumBeat "12 video editing tips for cutting a documentary".
- **Confidence:** widely agreed on the idea. Frame numbers are one academic source quoting older books.

---

## E. Pacing

### 19. Measure pace by how often new information arrives, not by how many cuts there are.
- **Numbers:** viewers benefit from something new about every 10 to 15 seconds.
- **When:** all genres, especially explainers and reviews.
- **Why:** "It's not the cutting speed, it's the speed at which you introduce progressive novel information." Fast cuts without a reason do not improve retention. "Fast cuts and lots of graphics won't fix a bad story."
- **Automate:** from the transcript, mark each new idea, step or fact. Find stretches longer than about 15 to 20 seconds with no new information (repetition, rambling, restating). Cut or shorten those first, before adding any visual effect.
- **Source:** VidPros "Retention editing: what you can learn from Mario Joos"; Descript "Advice for video editors from YouTube video editors" (Dan Hinz, Jeremy Shuback).
- **Confidence:** widely agreed for the idea. "10 to 15 seconds" is one source.

### 20. Do not let one plain talking-head framing run too long; change something every 20 to 40 seconds at most.
- **Numbers:** about 20 to 40 seconds of continuous talking head before some visual relief (one source). Holding one shot for 10 seconds is fine "if it's interesting for 10 seconds".
- **When:** explainers, reviews, tutorials. Much looser for hang-out vlogs and podcasts (rule 10).
- **Why:** a change in what we see grabs attention, and "three different things to look at in a minute" is boring. But too much change becomes "visual mush" and confuses.
- **Automate:** track time since the last visual change (cut to new framing, B-roll, graphic, text). When it passes a genre threshold, add a change at the next sentence boundary that has a reason (key word, new point). Never shorten shots only to raise the cut count.
- **Source:** Hollyland "How to use B-roll in an interview documentary"; Learn By Leo (sLgHqZSe2o0); vidIQ (hY4pybwOUq0).
- **Confidence:** widely agreed for "vary it, but with reason". The 20–40 s number is one source.

### 21. Do not copy ultra-fast "overstimulation" pacing; even the fastest channel slowed down.
- **Numbers:** a one-minute sample of an older MrBeast video had 38 cuts (about 1.6 s per shot); a newer one had 23 cuts (about 2.6 s per shot). Hollywood's average shot fell from about 12 s (1930) to about 2.5 s (mid-2010s). Directors differ widely: Herzog about 21 s, Spielberg about 7 s, Scorsese about 5 s, Nolan about 3.5 s.
- **When:** as a ceiling on cut density for general YouTube content. Talking-head YouTube runs far slower than these numbers, because the speech carries it.
- **Why:** MrBeast: "I've slowed down our videos, focused on story telling, let scenes breathe... lets get rid of the ultra fast paced/overstim era of content. It doesn't even work."
- **Automate:** set per-genre ranges for average shot length and check the finished plan against them. Flag plans that are much faster than the range.
- **Source:** Tubefilter "MrBeast editing style: number of cuts per video" (2024); FlowingData / NYFA on James Cutting's shot-length research (search); No Film School "Editing: eye trace" (Stephen Follows data).
- **Confidence:** widely agreed that faster is not better by itself. The numbers are from single samples.

### 22. Vary the rhythm across the video: fastest at the start, change speed between sections, and never keep one speed throughout.
- **Numbers:** be fast in the first minute and trim slow scripts hardest there. One editor changes music (or the section of the song) 2 to 3 times in the first minute. The MrBeast guide splits a video into minute 0–1, 1–3, 3–6 and 6–end, each with its own job, and calls minutes 3–6 the next most important after the first minute.
- **When:** all long-form videos.
- **Why:** "If it's all going slowly or if it's speeding along like a bullet train, you're making for a boring video." Identical cut timings feel mechanical.
- **Automate:** give the planner a pace curve: tightest in the hook, a deliberate change at each section boundary (new music section, new framing, a graphic), and a re-engagement moment around minute 3. Vary shot lengths inside a sequence instead of repeating the same length.
- **Source:** John Hague (HpZ8JCpOEn8); Simon Willison's notes on "How to succeed in MrBeast production"; search summaries of the same guide; Hollyland (vary cut lengths).
- **Confidence:** widely agreed for variation. The minute splits are one source.

---

## F. B-roll

### 23. Put B-roll on the exact words it shows, and make it add something the words do not say.
- **When:** whenever the speaker names a thing, place, person, action, number or result that can be shown. Better still: B-roll that carries the feeling of a key word ("terrifying" shown as a long, nervous stare, not a generic stadium).
- **Why:** "Bad editors repeat, great editors extend." B-roll used as "wallpaper" or generic "coverage" adds nothing. Wrong-context stock footage can look like an infomercial.
- **Automate:** mark anchor words in the transcript (nouns, actions, numbers, strong emotional words). Start the B-roll on or just before the anchor word, never seconds later. Prefer footage the creator shot (screen recordings, product shots) over stock. Reject B-roll that only repeats the literal word when a more specific image is available.
- **Source:** Inside The Edit "How to Edit B-Roll Like a Pro" (Inside The Edit, jN3TIBIQlac); John Hague (HpZ8JCpOEn8); Premiere Gal (wVmi89tBORc); Descript "Advice for video editors" (Jeanette Moreland); PremiumBeat documentary tips; Hollyland.
- **Confidence:** widely agreed.

### 24. Hold a B-roll shot about 2 to 4 seconds for quick facts, 6 to 10 seconds or more for emotional or story-carrying shots.
- **Numbers:** quick factual cutaways 2 to 4 s; emotional or narrative B-roll 6 to 10 s or longer; source clips under 5 s rarely cut cleanly. Another guide gives establishing shots 2 to 4 s, details 1.5 to 3 s, cutaways 2 to 5 s.
- **When:** B-roll over speech. A process shown step by step (cooking, unboxing, setup) is a chain of shots ("sequential B-roll") and can run longer as a mini-sequence. A single illustrative shot should be short.
- **Why:** too short and the viewer cannot read it; too long and it becomes wallpaper.
- **Automate:** set the length from the type: a single illustration is the length of its phrase, 2 to 4 s; a process chain is several shots of 1.5 to 3 s each in order; never use a piece of footage shorter than about 1 s unless it is a deliberate flash. Vary lengths inside a chain.
- **Source:** Hollyland "How to use B-roll in an interview documentary"; search summary of B-roll guides; Inside The Edit (jN3TIBIQlac, sequential vs illustrative).
- **Confidence:** widely agreed on "a few seconds". Exact numbers are one source each.

### 25. Do not cover the face during emotional moments, and do not turn the talk into a slideshow.
- **When:** a laugh, the voice breaking, a confession, a strong opinion said to camera, the punchline of a joke. Also: do not cut to B-roll so often that the person "loses presence".
- **Why:** in those moments the face is the content. Covering it removes the emotion, which ranks first (rule 1).
- **Automate:** mark emotional peaks (laughter, pitch and loudness changes, strong-opinion words, the creator's direct address to camera) as "face only" zones where no B-roll or full-screen graphic may go. Keep a minimum share of time on the face (inference: for example, at least half of a talking-head video).
- **Source:** Hollyland; PremiumBeat "12 video editing tips for cutting a documentary" (lingering on the interview in emotional moments); Creative Cow forum (search).
- **Confidence:** widely agreed. The share is an inference.

### 26. Let B-roll carry its own quiet natural sound, and avoid jumping in and out of silent B-roll.
- **When:** any B-roll with real sound (street, kitchen, product clicks).
- **Why:** "Completely silent B-roll feels dead to the ear." Jumping from interview to silent B-roll and back is "visual whiplash".
- **Automate:** mix the B-roll's own sound low under the voice (well below speech; inference: 15 to 20 dB under). Use J and L cuts on its edges (rule 17).
- **Source:** Hollyland.
- **Confidence:** one source.

---

## G. Punch-ins, zooms and motion

### 27. Tie every zoom to a reason: a jump cut, an important line, or a change of topic. Never zoom at random.
- **When:** talking heads. Fast "pop" zooms (one frame) for sudden emphasis; slow push-ins for building tension or a serious point.
- **Why:** "random zooms without clear intent" mark amateur work. Constant zooms make viewers dizzy and tired.
- **Automate:** allow a zoom only at (a) a jump cut (rule 6), (b) a sentence with an emphasis signal (stressed words, a number, the main claim, a punchline), or (c) a section start. Use a slow push-in (for example, 100% to about 110% over several seconds; inference from the 110–125% tutorial range) for building moments, and a hard cut to the close framing for emphasis. Keep a minimum gap between zooms (inference: no two emphasis zooms within about 5 to 10 s).
- **Source:** Premiere Gal (wVmi89tBORc); Learn By Leo (sLgHqZSe2o0); Tasty Edits "Red flags of amateur video editors" (search); zoom tutorials (Submagic, Cursa, search).
- **Confidence:** widely agreed for "with reason". The spacing number is an inference.

### 28. Use slow movement on still images and flat shots, and ease every animated move.
- **When:** photos, screenshots, graphics, and very static B-roll.
- **Why:** a still on screen is boring; slow scale or position change keeps it alive. Linear, jerky moves feel robotic.
- **Automate:** add a slow scale or pan (Ken Burns) to every still. Use ease-in and ease-out on all keyframes. Point the move at the part of the image that matters (rule 33).
- **Source:** Learn By Leo (sLgHqZSe2o0); John Hague (HpZ8JCpOEn8, "think smooth"); PremiumBeat documentary tips (Ken Burns on photos); FireCut tutorial (search).
- **Confidence:** widely agreed.

---

## H. Hook, first 30 seconds and retention

### 29. Make the first 30 seconds keep the promise of the title and thumbnail, and get to the point within the first 10 to 15 seconds.
- **Numbers:** YouTube's own "Intro" figure is the share of viewers still watching after the first 30 seconds. One editor: if viewers stay through the first 5 seconds, they usually stay for the first minute. Another: the topic and plan should be clear within the first 10 seconds. A clear value statement within 15 seconds is said to lift one-minute retention by about 18% (one source, unverified).
- **When:** every long-form YouTube video.
- **Why:** this is where most viewers leave. YouTube says a high intro figure can mean the first 30 seconds matched what the title and thumbnail promised.
- **Automate:** check what the first 15 seconds of the planned edit say. Move the strongest line, the question, or the result to the very start if the raw video starts with greetings or context. Cut channel greetings ("hey guys, welcome back, my name is...") out of the opening or move them later.
- **Source:** YouTube Help "Measure key moments for audience retention" (search); Descript "Advice for video editors" (Shuback, Moreland); VidPros on Mario Joos; John Hague (HpZ8JCpOEn8, the "Hey guys, Dr. Dave here" opening replaced by "How do braces actually work?").
- **Confidence:** widely agreed.

### 30. Do not open by restating the title or with the most basic point.
- **When:** the hook and the first section.
- **Why:** a hook that only repeats the title adds nothing, so viewers skip ahead. Opening with the most obvious point makes viewers assume the rest is boring too; one creator moved his fourth tip to the front and fixed a big early drop.
- **Automate:** compare the first spoken lines with the title. If they mostly repeat it, look for a more interesting opening line later in the footage (a metaphor, a surprising fact, a result, a strong opinion) and open with that. In list videos, consider opening with the strongest item.
- **Source:** George Blackman "5 retention-killing YouTube mistakes"; John Hague (HpZ8JCpOEn8).
- **Confidence:** widely agreed in spirit. The specific examples are one source.

### 31. Give the opening a visual hook as well as a spoken one.
- **When:** the first seconds of a long-form video. YouTube plays videos silently when people hover over them, so the first frames must catch the eye without sound.
- **Why:** a visual hook is the attention grab before the viewer even hears anything. It does not need to be flashy: a scene change, a different angle or a striking B-roll shot is enough.
- **Automate:** in the first 3 to 5 seconds, prefer the most visually interesting frames available (the result, the product, an action shot), or put a strong B-roll shot under the opening line. Avoid starting on a static, low-energy frame.
- **Source:** vidIQ (hY4pybwOUq0); Descript "Advice for video editors" (use a visual hook early).
- **Confidence:** widely agreed.

### 32. Cut quickly once the last value is delivered; the outro is only the call to action.
- **Numbers:** retention can collapse in the final 15 seconds. A small drop in the last 5 to 20 seconds, where end screens appear, is normal; a drop starting a minute before the end is a problem.
- **When:** the ending of every video.
- **Why:** phrases like "to recap", "in summary", a music change or an energy drop tell viewers they can leave. "Your outro should be your call to action and nothing more."
- **Automate:** after the final point, keep at most a short call to action and the end-screen time. Remove long summaries and goodbye rambles, and move any key payoff before the wrap-up phrases.
- **Source:** George Blackman "5 retention-killing YouTube mistakes"; AIR Media-Tech "How to read your YouTube retention graph" (search).
- **Confidence:** widely agreed.

---

## I. Structure

### 33. Plant early, pay off later, and cut whatever does not move the story.
- **When:** every video with a message: explainers, reviews, story vlogs.
- **Why:** set-ups in the first act should pay off ("Chekhov's gun"). Moments that do not serve the main story distract, however good they are ("kill your darlings").
- **Automate:** have Claude write the video's story in one line plus its main beats. Each segment must serve a beat. Tangents that serve no beat are cut or moved to the end. Check that every promise made in the hook is answered somewhere and that the answer is not cut.
- **Source:** John Hague (HpZ8JCpOEn8); Film Riot (9_KOfYrxcF4); PremiumBeat documentary tips; Frame.io "5 Essential Strategies to Cut the Fat".
- **Confidence:** widely agreed.

### 34. Link the beats with "but" and "therefore", not "and then".
- **When:** the order of segments in story vlogs, explainers and documentary-style videos.
- **Why:** cause and effect between beats keeps viewers curious. "And then" beats feel like a list. Editors use it as a check: tell the whole story with a "but" or "so" between each sentence.
- **Automate:** after ordering the segments, ask Claude to write the link between each pair. Where the only honest link is "and then", consider reordering, shortening or cutting that segment.
- **Source:** Splice World "But, therefore" (editor Joe Peeler); No Film School on Tony Zhou's video essay (search).
- **Confidence:** widely agreed as a writing rule; one source applies it to editing.

### 35. When a point is clear after one sentence, cut the rest of its explanation; and do not repeat a point.
- **When:** explainers, list videos, interviews with several people saying the same thing.
- **Why:** retention dips where the point was already made and the speaker keeps going. If several people make the same point, use the best one.
- **Automate:** find adjacent sentences that restate the same idea (high meaning overlap). Keep the clearest one. Use the best take of a repeated point, not all of them.
- **Source:** George Blackman ("too much too soon"); Frame.io "5 Essential Strategies to Cut the Fat" (Ron Dawson).
- **Confidence:** widely agreed.

### 36. Aim for a cut that feels "a bit too fast", then put back the beats you miss.
- **When:** the final tightening pass.
- **Why:** editors grow attached to footage. Cutting a little past the comfortable point and restoring only what is missed gives better rhythm.
- **Automate:** make the first plan tight, then run a review pass where Claude reads the planned transcript in order and restores pauses or lines only where meaning or feeling is lost.
- **Source:** Frame.io "5 Essential Strategies to Cut the Fat" (Sofi Marshall).
- **Confidence:** one source.

### 37. Split the video into clear sections, and add YouTube chapters that follow them.
- **Numbers:** YouTube chapters need a first timestamp at 0:00, at least three timestamps in ascending order, and each chapter at least 10 seconds long. In a study of 6.9 million sessions of online course videos, engagement dropped sharply after about 6 minutes, so lessons are best split into chunks under 6 minutes.
- **When:** explainers, tutorials, reviews, podcasts. Short vlogs do not need chapters.
- **Why:** sections show viewers where they are, and they give the editor natural places to change music, framing or pace.
- **Automate:** take the planned sections, write a short title for each and output chapter timestamps that meet YouTube's rules. Use section boundaries as the points for pace changes (rule 22).
- **Source:** YouTube Help "Video chapters" (search); Guo, Kim and Rubin 2014, "How video production affects student engagement" (search); VidPros on Mario Joos (chapter markers as orientation).
- **Confidence:** widely agreed. The 6-minute number comes from course videos and may not carry over to entertainment.

---

## J. Transitions, on-screen text and captions

### 38. Use a straight cut by default. Use a dissolve only to show time passing or a change of place.
- **Numbers:** a short dissolve of about 1 second keeps attention on the moment rather than on the time jump.
- **When:** straight cuts inside a scene, between sentences and between camera angles. Dissolves between scenes or days. Never put a dissolve on every jump cut.
- **Why:** dissolves inside a real-time conversation make viewers think something was cut out. "Please stop using most transitions": a cut, a simple whoosh or a light leak is best "99% of the time". A dip to black inside a sentence is jarring.
- **Automate:** default every edit to a cut. Allow a dissolve only where the plan marks a change of time or place. Limit flashy transitions to a few section changes per video.
- **Source:** NYFA, MasterClass, Adobe on dissolves (search); John Hague (HpZ8JCpOEn8); Premiere Gal (wVmi89tBORc); Princeton "Editing remote interviews" (search).
- **Confidence:** widely agreed.

### 39. Show at most about three on-screen elements at a time, keep text small and classy, and keep titles and subtitles clearly different.
- **When:** text pop-ups, lower thirds, graphics.
- **Why:** too many elements overwhelm the viewer. Oversized text "treats viewers like kids". A clear visual hierarchy tells viewers what to read first.
- **Automate:** limit simultaneous overlays to three (face + one text + one graphic). Use two text styles (title and body) with clearly different size and weight, from one brand style. Keep text off the face and the mouth.
- **Source:** John Hague (HpZ8JCpOEn8); Frame.io "How to make lower third titles that don't suck".
- **Confidence:** widely agreed.

### 40. Keep text on screen long enough to read twice; use pop-up text for key words, not for everything.
- **Numbers:** lower thirds about 3 to 6 seconds, or the time it takes to read the text twice. Subtitle reading speed: about 160 to 180 words per minute, about 0.3 s per word minimum (a 4-word caption about 1.2 s). Netflix sets a minimum caption time of 5/6 second (about 833 ms). One editor keeps on-screen captions to 3 words or fewer at a time and uses them only for words that matter.
- **When:** text pop-ups and lower thirds always. Burned-in full captions are a separate choice (many viewers watch muted), but they should still follow the reading-speed limits.
- **Why:** text that leaves before it is read is noise. Captions used only to fill space "can quickly become obnoxious" and take the place of a better visual.
- **Automate:** set each text item's duration to max(1.0 s, 0.3 s × words) and at least twice the reading time for lower thirds; cap simple pop-ups at about 3 to 4 seconds. Time pop-ups to start on the spoken word they show. Animate text in and out (or give it a small sound) so it never just appears.
- **Source:** Frame.io "How to make lower third titles that don't suck"; BBC / Ofcom subtitle speeds and Netflix timing via search summaries; Learn By Leo (sLgHqZSe2o0); Epidemic Sound and Riverside on lower thirds (search).
- **Confidence:** widely agreed on read-twice and reading speed. "3 words at a time" is one source.

---

## K. Genre notes

### 41. Podcasts: stay on the active speaker, go wide when people talk over each other, and do not switch for every "yeah".
- **When:** two- or more-person podcasts and interviews.
- **Why:** switching on every short reply makes the episode feel restless; never changing shot is dull. Reactions are strongest at a punchline, a surprise or a laugh. Murch warns against cutting mechanically on each line.
- **Automate:** switch to the speaker only when a turn lasts more than a minimum length (inference: about 1.5 to 2 s). Ignore backchannel words ("haan", "yeah", "right"). Use the wide shot when voices overlap. Cut to the listener at laughs and strong reactions. Offset camera changes from speech starts with J/L cuts (rule 17).
- **Source:** B&H "A guide for editing your video podcast" and Descript on video podcasts (search summaries); StudioBinder (PKYeClvvlTw, Dragnet); Finchley podcast post-production (cut on dialogue and reactions).
- **Confidence:** widely agreed. The minimum turn length is an inference.

### 42. Tutorials and screen recordings: first remove restarts, slips and waiting; zoom only to help viewers find the spot.
- **When:** software tutorials, how-tos with screen capture.
- **Why:** dead time (loading, searching, mistakes) loses viewers, and zooms that do not reduce what the viewer must scan are just motion.
- **Automate:** cut loading waits and idle cursor time; keep one clear action per shot; add a zoom on the area of the click or text being discussed and hold it until the action is done; avoid cursor jumps at cut points.
- **Source:** TechSmith screen-recording guides, Clueso, CapCut zoom guide (search summaries).
- **Confidence:** widely agreed (vendor sources).

### 43. Hang-out vlogs and personal stories: cut boring parts, then stop; heavy effects break the feeling.
- **When:** "spend time with me" vlogs, travel diaries, personal stories, reflective talks.
- **Why:** these viewers want authenticity, not stimulation. "A disruption of what the viewer came to the video for is the best way to make them stop watching."
- **Automate:** set the tightness low (rule 10), keep natural pauses and laughs, limit zooms and pop-ups, use B-roll mostly for places and events actually mentioned.
- **Source:** Learn By Leo (sLgHqZSe2o0); MrBeast's "let scenes breathe" (Tubefilter).
- **Confidence:** widely agreed.

---

## L. Amateur habits versus professional habits

### 44. Do not "mistake fatigue for finesse": every effect, sound effect and zoom needs a reason.
- **When:** every pass of the edit.
- **Why:** stacked effects, constant zooms, loud sound effects and transition packs are the commonest amateur marks. "Ask whether you should do something, not just whether you can." Viewers forgive weaker pictures long before they forgive bad audio.
- **Automate:** give the planner a budget per minute for zooms, pop-ups and sound effects by genre, and require each item to point to a reason in the transcript (emphasis word, new section, joke, jump cut). Mix sound effects clearly below speech. Prioritise clean audio and pace over decoration.
- **Source:** Taylor Gunn "Retention editing isn't what you think" (search snippet; article paywalled); Tasty Edits (search); Descript "Advice for video editors" (Hayden Hillier-Smith, Dan Hinz); John Hague (HpZ8JCpOEn8, "your sound effects are too loud").
- **Confidence:** widely agreed. The budget values need tuning on real videos.

### 45. Give a cue when something appears or changes: graphics move in, or a small sound explains them.
- **When:** every graphic, text pop-up and B-roll insert.
- **Why:** things that "magically appear" break immersion. An entry animation or a soft sound (a shutter, a pop) explains how it got there. Use risers and hits sparingly, only when something important really follows, or they lose their effect.
- **Automate:** every overlay gets an entry and exit animation (short and eased) or a matching soft sound, not both loud. Allow a riser only before a real reveal.
- **Source:** Learn By Leo (sLgHqZSe2o0); John Hague (HpZ8JCpOEn8).
- **Confidence:** widely agreed.

### 46. Never change what the speaker meant.
- **When:** every cut that joins words from different places, removes a "not", or merges takes.
- **Why:** editing can put words in people's mouths. Editors treat keeping the original meaning as "an absolute must". One source says invisible morph cuts that hide removed words should be used only where the person can review the edit.
- **Automate:** after planning cuts, have Claude compare the meaning of the edited transcript with the original for every joined sentence. Block joins that reverse or strengthen a claim, drop a negation or a condition, or join half-sentences from different topics.
- **Source:** Pacific Content "Editing, um, dialogue"; PremiumBeat "5 tips for editing interview soundbites"; ProVideo Coalition "The literal invisible cut".
- **Confidence:** widely agreed.

---

## Where the sources disagree (choose with a setting, not a fixed rule)

- **Gap between sentences:** zero gap with syllables touching (HillierSmith) versus about 1/3 second (Larry Jordan) versus "keep pauses for authenticity" (Learn By Leo, podcast editors). This is the "tightness" dial in rule 10.
- **Pause after a joke:** "hold the beat" versus "the unnecessary pause is the enemy of comedy". Keep a short beat and the reaction, then move on.
- **Jump cuts:** fine and expected on YouTube (Premiere Gal, Vimeo) versus "unprofessional" in documentary (PremiumBeat). Decide by genre.
- **Moving the subject sideways during a punch-in:** adds variety (Premiere Gal) but moves the eye (eye-trace rule). Keep the shift small.

## Sources actually read

Web pages read in full (through the fetch tool):
- No Film School, "6 'Rules' for Good Cutting According to Walter Murch": https://nofilmschool.com/2016/11/6-rules-good-cutting-according-oscar-winning-editor-walter-murch
- No Film School, "Editing: eye trace and the rule of six": https://nofilmschool.com/2018/08/editing-eye-trace-mind-rule-six-incorrect
- PremiumBeat, "When and where to make the cut (Murch)": https://www.premiumbeat.com/blog/when-and-where-to-make-the-cut-inspired-by-walter-murchs-in-the-blink-of-an-eye/
- PremiumBeat, "Mastering zoom and punch-in": https://www.premiumbeat.com/blog/mastering-zoom-and-punch-in
- PremiumBeat, "5 tips for editing interview soundbites": https://www.premiumbeat.com/blog/5-tips-editing-interview-soundbites/
- PremiumBeat, "12 video editing tips for cutting a documentary": https://www.premiumbeat.com/blog/12-video-editing-tips-cutting-documentary/
- PremiumBeat, "How to edit comedy scenes for maximum laughs": https://www.premiumbeat.com/blog/how-to-edit-comedy-scenes-for-maximum-laughs
- Frame.io Insider, "5 Essential Strategies to Cut the Fat and Tighten Your Edit": https://blog.frame.io/2017/07/24/tighten-your-edit/
- Frame.io Insider, "How to Make Lower Third Titles That Don't Suck": https://blog.frame.io/?p=3992
- Adobe, "J-cut and L-cut": https://www.adobe.com/creativecloud/video/discover/j-cut-and-l-cut
- Larry Jordan, "FCP X: Better Dialog Editing": https://larryjordan.com/articles/fcp-x-better-dialog-editing/2
- Pacific Content, "Editing, um, dialogue": https://pacific-content.com/editing-um-dialogue/
- SoundGirls, "How to Avoid Over-Editing Podcasts": https://soundgirls.org/how-to-avoid-over-editing-podcasts/
- Descript, "Fine edits: techniques to make your podcast sound pro": https://www.descript.com/blog/article/fine-edits-techniques-shortcuts-to-make-your-podcast-sound-pro
- Descript, "Learn how to edit a comedy clip": https://descript.com/blog/article/learn-how-to-edit-a-comedy-clip-and-make-your-jokes-land
- Descript, "Advice for video editors from YouTube video editors": https://descript.com/blog/article/advice-for-video-editors-from-youtube-video-editors
- ProVideo Coalition, "The literal invisible cut: mastering the fluid morph": https://www.provideocoalition.com/the-literal-invisible-cut-mastering-the-fluid-morph/
- Hollyland, "How to use B-roll in an interview documentary": https://store.hollyland.com/blogs/creator-hub/use-b-roll-in-an-interview-documentary
- VidPros, "Retention editing: what you can learn from Mario Joos": https://vidpros.com/retention-editing-what-you-can-learn-from-mario-joos/
- George Blackman, "5 retention-killing YouTube mistakes": https://georgeblackman.substack.com/p/5-retention-killing-youtube-mistakes
- Tubefilter, "MrBeast editing style: number of cuts per video": https://tubefilter.com/2024/03/04/mrbeast-editing-style-number-of-cuts-per-video/
- Simon Willison, notes on "How to succeed in MrBeast production": https://simonwillison.net/2024/Sep/15/how-to-succeed-in-mrbeast-production/
- Finchley, "Video engineering in podcast post-production: when to cut": https://www.finchley.co.uk/finchley-learning/video-engineering-in-a-professional-podcast-post-production-cutting-when-to-cut-and-why (little detail)

YouTube videos (English subtitles only):
- "Hide Jump Cuts Like a PRO" (Premiere Gal, wVmi89tBORc)
- "How to Edit Talking Head Videos: 5 Video Editing Tips & Tricks" (Think Media, xCl_zqJdjAc)
- "How to edit SO good your viewers get addicted to your videos" (Learn By Leo, sLgHqZSe2o0)
- "How To Edit A Talking Head Video (The Actual Principles)" (John Hague, HpZ8JCpOEn8)
- "The Book Every Editor Has to Read: Walter Murch and In the Blink of an Eye" (StudioBinder, PKYeClvvlTw)
- "How to Edit B-Roll Like a Pro" (Inside The Edit, jN3TIBIQlac)
- "4 Editing Secrets Small Channels Learn Too Late" (vidIQ, hY4pybwOUq0)
- "5 MORE Editing Mistakes YouTubers Do That I Hate..." (HillierSmith, QR8LxximqWI; machine-translated subtitles)
- "6 Rules for Cinematic Editing" (Film Riot, 9_KOfYrxcF4)

Seen only in search-result summaries (used for a few numbers, marked "search" above): YouTube Help on audience retention key moments and on video chapters; James Cutting's shot-length research (FlowingData, NYFA); Stivers et al. 2009 (PubMed abstract); BBC / Ofcom / Netflix subtitle timing; the University of Missouri J/L-cut page; the Flinders University thesis on cutting on action; Guo, Kim and Rubin 2014; AIR Media-Tech on retention graphs; Tasty Edits and Taylor Gunn on over-editing; Adobe and Apple forum threads on 4K punch-ins; zoom tutorials from editing-tool vendors; TechSmith and Clueso on screen recordings; B&H on video podcasts.
