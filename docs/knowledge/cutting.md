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
- **Numbers:** The "rule of six" from a classic film-editing book weights: emotion 51%, story 23%, rhythm 10%, eye-trace 7%, flat screen direction 5%, 3D space 4%. Emotion alone outweighs the other five together.
- **When:** every cut, every genre. When two candidate cuts compete, keep the one that keeps the feeling of the moment, even if it is technically rougher.
- **Why:** getting the higher items right hides problems in the lower ones, but not the other way round ("don't ever give up emotion before story").
- **Automate:** when the plan has to choose between a cleaner cut point and keeping an emotional beat (laugh, voice breaking, long look, punchline pause), score emotion higher. Never let "remove every pause" (a rhythm rule) delete a pause that carries a feeling (rule 11).
- **Source:** a film-school channel's video on a classic film-editing book; an editing blog on when to cut; a film-making blog's six cutting rules; a film-making channel's video on six rules for cinematic editing.
- **Confidence:** widely agreed.

### 2. Cut where a thought ends: the natural "blink" point.
- **Numbers:** The book's author found the actor blinked "within a few frames" of where he felt the cut should be.
- **When:** any cut inside or between sentences of a talking head. It does not apply to cuts made for comedy timing (rule 12), which follow the joke.
- **Why:** people blink when a thought is complete. A cut at that moment feels like the viewer's own blink, so it is not noticed.
- **Automate:** prefer cut points at sentence ends and clause ends (from the transcript). Where face landmarks are available, measure the blink (eye openness) and nudge the cut to within about 2 to 4 frames of a blink that sits near the end of a thought.
- **Source:** a film-school channel's video on a classic film-editing book; an editing blog on when to cut.
- **Confidence:** widely agreed for the idea. The blink-nudge is one source (the book's author).

### 3. Keep the viewer's eye in the same place across a cut.
- **When:** every cut, and more strongly in fast-paced online video. A film-making blog argues eye-trace matters more online than the book's 7%, because shots are shorter and screens smaller.
- **Why:** if the eye must jump across the screen at every cut, the viewer loses a moment and feels the cut. A cut from top-right focus to bottom-left focus is jarring.
- **Automate:** track the face centre (or the main point of interest) on both sides of a cut. Penalise cuts where it moves far across the frame. When punching in, scale around the eyes so they stay near the same screen spot. When placing a text pop-up, put it near where the eye already is, not in the opposite corner.
- **Source:** a retention-editing tutorial; a talking-head editing tutorial; a film-making blog on eye-trace.
- **Confidence:** widely agreed.

---

## B. Jump cuts in talking-head video

### 4. Accept jump cuts in YouTube talking heads, but hide the ones that look like mistakes.
- **When:** single-camera talking heads (vlogs, explainers, reviews, tutorials). In documentary-style or "serious" pieces, plain jump cuts are seen as unprofessional and should be covered.
- **Why:** YouTube viewers expect jump cuts and they keep the talk moving. But "way too many" visible jumps are jarring, and an accidental-looking one looks sloppy.
- **Automate:** after cutting pauses and retakes, list every jump cut. For each one, measure how much the head moved between the last frame before and the first frame after (face box position and size). A small, still match can stay as a plain cut or get a smooth cut (rule 8). A medium move needs a punch-in (rule 6). A large move, or several jumps close together, needs B-roll (rule 7).
- **Source:** a tutorial on hiding jump cuts; a video-hosting site's guide and an encyclopedia article on jump cuts (search); an editing blog's documentary-cutting tips.
- **Confidence:** widely agreed.

### 5. Make each jump cut tight: the next phrase starts almost where the last one ended.
- **Numbers:** one editor says leave no silence at all and let the last syllable meet the first syllable of the next phrase, then add frames to side B one frame at a time until it sounds clean. Rule 9 gives the gentler default.
- **When:** entertainment, vlogs and fast explainers. Not for emotional, reflective or "hang-out" content (rule 10).
- **Why:** the jump cut exists to remove dead time. Leaving a little silence on each side of every cut adds up, slows the pace and wastes the cut.
- **Automate:** trim each side of a jump cut to the word boundaries from word timestamps, then add back only the small pad from rule 9. Check that the first phoneme of the next word is not clipped: keep its onset plus 1 to 2 frames.
- **Source:** a video on editing mistakes YouTubers make (note: the English subtitles of this video are a machine translation, so the exact wording is rough).
- **Confidence:** one source for "zero gap". The general "tighten every cut" idea is widely agreed (a creator-advice channel's talking-head tutorial, a video-review company's blog on tightening an edit).

### 6. Use a punch-in (scale up) on the clip after a jump cut, then punch back out at a later jump.
- **Numbers:** common punch-in scale is 110% to 120%. A quick emphasis "pop" is about 8% to 15% larger. A digital punch-in is lossless only while the source has spare pixels: 4K footage in a 1080p timeline can go to about 200% without losing detail. 1080p footage loses sharpness as soon as it is scaled up.
- **When:** single-camera jump cuts where the head moved a little. Also to stress an important line (zoom in "when I say something important"). Do not escalate in-in-in: alternate between two framings ("cut-in, cut-back").
- **Why:** a change of shot size makes the jump read as a deliberate camera change. A cut between two nearly identical framings is what jars (the classic film-editing book's bee-hive point; the 30-degree rule). So the size change must be clearly visible, not 103%.
- **Automate:** keep two framings, wide (100%) and close (about 115%, more if the source is 4K). Switch framing at jump cuts, centred on the eyes (rule 3). Read the source resolution first and cap the zoom at what it can take sharply. A small sideways shift of the subject during the punch-in adds variety, but keep it small so the eye does not jump.
- **Source:** a tutorial on hiding jump cuts; a creator-advice channel's talking-head tutorial ("crop in and crop out"); a YouTube-growth channel's video on editing secrets ("cut-in, cut-back"); a retention-editing tutorial; percentages from editing-tool tutorials (found by search); 200% from software-maker and user forums (search); 30-degree rule (an encyclopedia article, a film-school channel's video on a classic film-editing book).
- **Confidence:** widely agreed that punch-ins hide jump cuts. The 110–120% figure is widely repeated but comes from tutorials, not a standard. A "20% size change" rule exists only as practitioner lore (one blog).

### 7. Cover a run of jump cuts with B-roll, and start the B-roll slightly before the jump cut.
- **When:** when several jump cuts sit close together, when the head moved a lot, or when the speaker restarted a sentence.
- **Why:** if the B-roll starts exactly at the audio jump, the visual cut and the audio jump happen together and the viewer feels the cut. If the B-roll is already on screen when the audio jumps, it is very hard to notice.
- **Automate:** place the B-roll in-point a few hundred milliseconds to a word before the audio edit, and its out-point after the jump, ideally at a sentence end. The B-roll must match the words (rule 23).
- **Source:** a tutorial on hiding jump cuts; a creator-advice channel's talking-head tutorial; an editing blog's interview-soundbite tips.
- **Confidence:** widely agreed for covering with B-roll. "Start it before the jump" is one source.

### 8. Use a smooth (morph) cut only when the head is in nearly the same place and moving the same way, and keep it short.
- **Numbers:** about 8 to 10 frames (270 to 330 ms). Default transition lengths of half a second to one second are too long for talking heads. In DaVinci Resolve the tool is "Smooth Cut". Another source gives 4 to 8 frames.
- **When:** small pauses removed mid-thought, with the head still on both sides. It fails with large head turns, gestures, big facial expressions, or a head moving in opposite directions on the two sides of the cut.
- **Why:** it blends the frames so the jump disappears. When it fails, it makes a visible warp, which is worse than a plain jump cut.
- **Automate:** allow a smooth cut only when the face-box difference across the cut is very small and the head motion has the same direction on both sides. Otherwise choose a punch-in or B-roll. Roll the cut point a few frames forward or back to find the best match. Do not use it to hide edits that change the speaker's meaning.
- **Source:** a post-production news site's piece on the invisible morph cut; a creator-advice channel's talking-head tutorial (the "flow" effect); a university page on editing remote interviews (search).
- **Confidence:** widely agreed on when it works. 8–10 frames is one source.

---

## C. Pauses, breaths, "um / uh", false starts and retakes

### 9. Shorten the pause between sentences to about 1/3 second, and the pause at a comma to about half that.
- **Numbers:** about 330 ms (10 frames at 30 fps) between sentences for most English speakers. A comma pause is about half a sentence pause (about 150 to 170 ms). Tight entertainment style can go lower, down to almost zero (rule 5). In natural read speech, sentence pauses run roughly 200 to 1000 ms, and paragraph pauses are longer than sentence pauses.
- **When:** the default for every genre except emotional or deliberate beats (rules 10 to 12).
- **Why:** when the video cut makes the next sentence "crash" into the last one, there is no breathing room. A short, regular gap sounds like fluent speech.
- **Automate:** do not set one fixed gap. Measure this speaker's own pauses first (from word timestamps), then shrink long pauses to a target in the 150 to 400 ms range, with the target set by the style dial. Keep paragraph or topic breaks longer than sentence breaks. Speakers and languages differ in natural tempo, so calibrate per speaker, including for Hindi and Hinglish.
- **Source:** an editing trainer's article on better dialogue editing in video-editing software; speech-research summaries of sentence-boundary pauses (search); a 2009 cross-language study of turn-taking (gaps between turns differ between languages, within about 250 ms of the cross-language mean; search).
- **Confidence:** one source for the 1/3-second figure. Widely agreed that some gap should stay.

### 10. Let the style decide how many pauses to cut: "companionship" videos keep more air, "entertainment" videos keep less.
- **Numbers:** a 26-minute talk-in-the-car video with only 17 cuts (one cut every 90 seconds on average) works for its audience. Videos in the style of a very large YouTube channel cut constantly.
- **When:** pick the style per video: vlog, hang-out, podcast, emotional story = looser; listicle, fast explainer, entertainment = tighter.
- **Why:** removing every pause is "the most important thing for entertainment, but it takes away from authenticity". Viewers who come to feel they are spending time with someone leave when the edit feels hyper.
- **Automate:** expose a single "tightness" setting that scales the pause target from rule 9 and the cut density. Let Claude choose it from the genre and the speaker's energy.
- **Source:** a retention-editing tutorial; an audio-community article on avoiding over-editing podcasts; a podcast-production company's article on editing dialogue.
- **Confidence:** widely agreed.

### 11. Keep a pause where it does a job: before a reveal, after a punchline, at a feeling, or after a dense stretch.
- **When:** dramatic beats, emotional moments, a question left hanging, a punchline. Also after a long, dense explanation, add an intentional pause so people can digest it.
- **Why:** cutting every pause cuts out the emotion and the rhythm. One editor's side-by-side of a film scene with and without pauses shows the tight version loses its feeling.
- **Automate:** mark protected pauses before cutting. Signals: the next words are a punchline or reveal; a laugh follows; the voice pitch or loudness drops sharply (emotion); a question is followed by silence; the line ends a section. Cap protected pauses (for example at 1.0 to 1.5 s; inference), and never remove them entirely.
- **Source:** a talking-head editing tutorial; an audio-community article on avoiding over-editing podcasts; a podcast-production company's article on editing dialogue.
- **Confidence:** widely agreed. The cap value is an inference.

### 12. In comedy, protect the beat after the punchline and show the reaction.
- **Numbers:** "just a few extra frames added or trimmed can be the difference between a joke landing or not."
- **When:** jokes, banter, podcasts with a laugh. Sources disagree on how long: one says the pause after a joke must be long enough, another warns that an unneeded pause kills comedy. So keep a short beat, not a long one.
- **Why:** the audience needs a moment to get the joke, and a reaction shot (or the speaker's own grin) helps it land.
- **Automate:** do not tighten the gap right after a punchline down to the default. Keep the laugh or the reaction in full. In multi-camera footage, cut to the listener's reaction at the punchline. Cut away once the reaction peaks, so the moment does not go slack.
- **Source:** an editing blog on editing comedy; an editing-software company's guide to editing a comedy clip and making jokes land.
- **Confidence:** widely agreed on keeping the beat and reaction. Exact length depends on the joke.

### 13. Remove most "um / uh" fillers, but not all, and only where they come out cleanly.
- **Numbers:** "a couple of 'ums'" is fine. "Every other word" is too many.
- **When:** remove fillers between thoughts. Keep them when a speaker is visibly thinking before an answer, when removal would clip the next word (a fast speaker), or in conversational podcasts where they are part of the voice.
- **Why:** removing fillers makes the speaker sound sharper ("more intelligent"), but removing every one makes people "sound scripted" or robotic, and fillers often sit right against the next word, so cutting them breaks rhythm.
- **Automate:** detect fillers from the transcript (for Hindi and Hinglish this includes words like "matlab", "basically", "toh", "na" used as fillers, which needs care). Remove a filler only when there is a clear gap of silence or low level on both sides. When it is glued to the next word, either keep it or cut it with a short crossfade (rule 16). Then re-check the gap length with rule 9.
- **Source:** an audio-community article on avoiding over-editing podcasts; a podcast-production company's article on editing dialogue; a video-review company's blog on five ways to cut the fat; an editing-software company's guide to fine edits (do not one-click remove fillers on conversational shows); a tutorial on hiding jump cuts (the "um" glued to the next word).
- **Confidence:** widely agreed.

### 14. Keep the breath before a sentence. Lower loud breaths instead of deleting them.
- **When:** every speech edit. Remove only long, loud breaths, mostly at the start of a sentence.
- **Why:** listeners do not notice breaths, but they notice at once when breaths are missing. A deleted breath makes an edit sound sharp.
- **Automate:** when trimming before a sentence, keep the breath that leads into it. Detect breaths (short broadband noise without voicing) and turn loud ones down (for example by 6 to 10 dB; inference) rather than cut them. If a cut needs a breath, reuse one that already follows a word end in the same take.
- **Source:** an editing trainer's article on better dialogue editing in video-editing software; an audio-community article on avoiding over-editing podcasts; a podcast-production company's article on editing dialogue; a recording-magazine piece on podcast dialogue editing (search).
- **Confidence:** widely agreed. The dB value is an inference.

### 15. When a line was said more than once, keep the last complete, fluent take.
- **Numbers:** one creator finds the last take is the best "95% of the time".
- **When:** creators who restart lines after mistakes (very common with phone-recorded talking heads).
- **Why:** people repeat until they get it right. Skipping straight to the last good take is fast and nearly always correct.
- **Automate:** find groups of near-identical phrases (same opening words or high text overlap) that are close in time. Keep the last one that is complete and has no stumble. Drop earlier ones, and also drop fragments that stop mid-sentence. Flag cases where an earlier take sounds clearly better (more energy, no stumble) for Claude to choose. Never join pieces of different takes in a way that changes what the person meant.
- **Source:** a creator-advice channel's talking-head tutorial; an editing blog's interview-soundbite tips (no putting words in people's mouths); a podcast-production company's article on editing dialogue (keep the original meaning).
- **Confidence:** one source for "last take is best". Widely agreed on keeping meaning.

### 16. Make every audio cut inaudible: cut in quiet "valleys", add a very short crossfade, and match loudness across the cut.
- **Numbers:** a 2-frame (about 66 ms) audio crossfade on every speech cut.
- **When:** every speech cut.
- **Why:** cuts inside a waveform click and pop. The end of a sentence is often quieter than the next start, and that loudness jump draws more attention than the picture jump.
- **Automate:** snap each cut to the nearest low-energy point between words or syllables. Put a 2-frame crossfade on all speech cuts. Measure loudness just before and just after each cut and even them out with short gain changes. Fill any silence with the take's own room tone, never digital silence. Check that the pitch and tone of voice match on both sides (a mismatched intonation is heard at once).
- **Source:** a tutorial on hiding jump cuts; an editing blog's interview-soundbite tips; an editing-software company's guide to fine edits; a podcast-production company's article on editing dialogue.
- **Confidence:** widely agreed.

---

## D. J-cuts, L-cuts and cutting on action

### 17. Use L-cuts in conversation and when going into B-roll; use J-cuts to pull the viewer into the next shot or section.
- **Numbers:** sources suggest an audio lead or lag of about 3 to 12 frames (100 to 400 ms) for a dialogue split edit, starting small and adjusting by ear. For B-roll, the speaker's voice simply continues over it.
- **When:** podcasts and interviews (hear a line while seeing the listener), going from talking head into B-roll and back, and opening a new section (start its sound a moment early).
- **Why:** split edits keep the flow and act as "a cushion to get to the next place". Cutting picture and sound at the same instant on every cut gives a choppy, "staccato" feel. The classic film-editing book criticises cutting picture on every line (the style of an old TV police drama).
- **Automate:** when returning from B-roll to the face, let the speaker's voice start a few frames before the face returns (J). When leaving the face for B-roll, keep the voice running over the B-roll (L). Bring in natural sound of the B-roll quietly under the voice. In two-person podcasts, offset the camera change from the speaker change by a few frames rather than cutting exactly at the first syllable (inference from the classic film-editing book).
- **Source:** a software maker's guide to J-cuts and L-cuts; a camera-gear company's blog on B-roll in interview documentaries; a film-school channel's video on a classic film-editing book (the old-TV-police-drama point); an editing blog on when to cut; a university page (3 to 12 frames, search only).
- **Confidence:** widely agreed on use. The frame numbers come from secondary sources.

### 18. Cut on action: change shot in the middle of a movement, not before it.
- **Numbers:** overlap the movement by about 2 to 5 frames across the cut (one editor: 3 to 5 frames; another: 2 to 3 frames). A shot shorter than about 8 frames does not register with viewers.
- **When:** multi-camera footage, cutting between angles, and in talking heads cutting on a gesture, a head turn, a glance off-camera or a shift in the seat.
- **Why:** the eye follows the movement across the cut, so the cut goes unnoticed. A cut too early in a movement gives a "mental hiccup".
- **Automate:** detect motion peaks (hand, head) from pose or optical flow. When a cut must happen near one, place it a few frames into the movement. Never create a shot shorter than about 8 frames (270 ms) except as a deliberate flash.
- **Source:** an encyclopedia article on cutting on action and a university thesis citing two older editing books (search); an editing blog's documentary-cutting tips.
- **Confidence:** widely agreed on the idea. Frame numbers are one academic source quoting older books.

---

## E. Pacing

### 19. Measure pace by how often new information arrives, not by how many cuts there are.
- **Numbers:** viewers benefit from something new about every 10 to 15 seconds.
- **When:** all genres, especially explainers and reviews.
- **Why:** "It's not the cutting speed, it's the speed at which you introduce progressive novel information." Fast cuts without a reason do not improve retention. "Fast cuts and lots of graphics won't fix a bad story."
- **Automate:** from the transcript, mark each new idea, step or fact. Find stretches longer than about 15 to 20 seconds with no new information (repetition, rambling, restating). Cut or shorten those first, before adding any visual effect.
- **Source:** an editing blog's piece on retention editing by a well-known YouTube editor; an editing-software company's roundup of advice from YouTube video editors (two of the editors).
- **Confidence:** widely agreed for the idea. "10 to 15 seconds" is one source.

### 20. Do not let one plain talking-head framing run too long; change something every 20 to 40 seconds at most.
- **Numbers:** about 20 to 40 seconds of continuous talking head before some visual relief (one source). Holding one shot for 10 seconds is fine "if it's interesting for 10 seconds".
- **When:** explainers, reviews, tutorials. Much looser for hang-out vlogs and podcasts (rule 10).
- **Why:** a change in what we see grabs attention, and "three different things to look at in a minute" is boring. But too much change becomes "visual mush" and confuses.
- **Automate:** track time since the last visual change (cut to new framing, B-roll, graphic, text). When it passes a genre threshold, add a change at the next sentence boundary that has a reason (key word, new point). Never shorten shots only to raise the cut count.
- **Source:** a camera-gear company's blog on B-roll in interview documentaries; a retention-editing tutorial; a YouTube-growth channel's video on editing secrets.
- **Confidence:** widely agreed for "vary it, but with reason". The 20–40 s number is one source.

### 21. Do not copy ultra-fast "overstimulation" pacing; even the fastest channel slowed down.
- **Numbers:** a one-minute sample of an older video from a very large YouTube channel had 38 cuts (about 1.6 s per shot); a newer one had 23 cuts (about 2.6 s per shot). Hollywood's average shot fell from about 12 s (1930) to about 2.5 s (mid-2010s). Directors differ widely: one director about 21 s, another about 7 s, another about 5 s, another about 3.5 s.
- **When:** as a ceiling on cut density for general YouTube content. Talking-head YouTube runs far slower than these numbers, because the speech carries it.
- **Why:** The channel's owner: "I've slowed down our videos, focused on story telling, let scenes breathe... lets get rid of the ultra fast paced/overstim era of content. It doesn't even work."
- **Automate:** set per-genre ranges for average shot length and check the finished plan against them. Flag plans that are much faster than the range.
- **Source:** an article counting a very large channel's cuts (2024); a data blog and a film school on a researcher's shot-length research (search); a film-making blog on eye-trace (a film-data analyst's numbers).
- **Confidence:** widely agreed that faster is not better by itself. The numbers are from single samples.

### 22. Vary the rhythm across the video: fastest at the start, change speed between sections, and never keep one speed throughout.
- **Numbers:** be fast in the first minute and trim slow scripts hardest there. One editor changes music (or the section of the song) 2 to 3 times in the first minute. The very large channel's leaked production guide splits a video into minute 0–1, 1–3, 3–6 and 6–end, each with its own job, and calls minutes 3–6 the next most important after the first minute.
- **When:** all long-form videos.
- **Why:** "If it's all going slowly or if it's speeding along like a bullet train, you're making for a boring video." Identical cut timings feel mechanical.
- **Automate:** give the planner a pace curve: tightest in the hook, a deliberate change at each section boundary (new music section, new framing, a graphic), and a re-engagement moment around minute 3. Vary shot lengths inside a sequence instead of repeating the same length.
- **Source:** a talking-head editing tutorial; a developer's notes on a very large YouTube channel's leaked production guide; search summaries of the same guide; a camera-gear company's blog on B-roll in interview documentaries (vary cut lengths).
- **Confidence:** widely agreed for variation. The minute splits are one source.

---

## F. B-roll

### 23. Put B-roll on the exact words it shows, and make it add something the words do not say.
- **When:** whenever the speaker names a thing, place, person, action, number or result that can be shown. Better still: B-roll that carries the feeling of a key word ("terrifying" shown as a long, nervous stare, not a generic stadium).
- **Why:** "Bad editors repeat, great editors extend." B-roll used as "wallpaper" or generic "coverage" adds nothing. Wrong-context stock footage can look like an infomercial.
- **Automate:** mark anchor words in the transcript (nouns, actions, numbers, strong emotional words). Start the B-roll on or just before the anchor word, never seconds later. Prefer footage the creator shot (screen recordings, product shots) over stock. Reject B-roll that only repeats the literal word when a more specific image is available.
- **Source:** a B-roll editing tutorial; a talking-head editing tutorial; a tutorial on hiding jump cuts; an editing-software company's roundup of advice from YouTube video editors (one of the editors); an editing blog's documentary-cutting tips; a camera-gear company's blog on B-roll in interview documentaries.
- **Confidence:** widely agreed.

### 24. Hold a B-roll shot about 2 to 4 seconds for quick facts, 6 to 10 seconds or more for emotional or story-carrying shots.
- **Numbers:** quick factual cutaways 2 to 4 s; emotional or narrative B-roll 6 to 10 s or longer; source clips under 5 s rarely cut cleanly. Another guide gives establishing shots 2 to 4 s, details 1.5 to 3 s, cutaways 2 to 5 s.
- **When:** B-roll over speech. A process shown step by step (cooking, unboxing, setup) is a chain of shots ("sequential B-roll") and can run longer as a mini-sequence. A single illustrative shot should be short.
- **Why:** too short and the viewer cannot read it; too long and it becomes wallpaper.
- **Automate:** set the length from the type: a single illustration is the length of its phrase, 2 to 4 s; a process chain is several shots of 1.5 to 3 s each in order; never use a piece of footage shorter than about 1 s unless it is a deliberate flash. Vary lengths inside a chain.
- **Source:** a camera-gear company's blog on B-roll in interview documentaries; search summary of B-roll guides; a B-roll editing tutorial (sequential vs illustrative).
- **Confidence:** widely agreed on "a few seconds". Exact numbers are one source each.

### 25. Do not cover the face during emotional moments, and do not turn the talk into a slideshow.
- **When:** a laugh, the voice breaking, a confession, a strong opinion said to camera, the punchline of a joke. Also: do not cut to B-roll so often that the person "loses presence".
- **Why:** in those moments the face is the content. Covering it removes the emotion, which ranks first (rule 1).
- **Automate:** mark emotional peaks (laughter, pitch and loudness changes, strong-opinion words, the creator's direct address to camera) as "face only" zones where no B-roll or full-screen graphic may go. Keep a minimum share of time on the face (inference: for example, at least half of a talking-head video).
- **Source:** a camera-gear company's blog on B-roll in interview documentaries; an editing blog's documentary-cutting tips (lingering on the interview in emotional moments); an editing forum (search).
- **Confidence:** widely agreed. The share is an inference.

### 26. Let B-roll carry its own quiet natural sound, and avoid jumping in and out of silent B-roll.
- **When:** any B-roll with real sound (street, kitchen, product clicks).
- **Why:** "Completely silent B-roll feels dead to the ear." Jumping from interview to silent B-roll and back is "visual whiplash".
- **Automate:** mix the B-roll's own sound low under the voice (well below speech; inference: 15 to 20 dB under). Use J and L cuts on its edges (rule 17).
- **Source:** a camera-gear company's blog on B-roll in interview documentaries.
- **Confidence:** one source.

---

## G. Punch-ins, zooms and motion

### 27. Tie every zoom to a reason: a jump cut, an important line, or a change of topic. Never zoom at random.
- **When:** talking heads. Fast "pop" zooms (one frame) for sudden emphasis; slow push-ins for building tension or a serious point.
- **Why:** "random zooms without clear intent" mark amateur work. Constant zooms make viewers dizzy and tired.
- **Automate:** allow a zoom only at (a) a jump cut (rule 6), (b) a sentence with an emphasis signal (stressed words, a number, the main claim, a punchline), or (c) a section start. Use a slow push-in (for example, 100% to about 110% over several seconds; inference from the 110–125% tutorial range) for building moments, and a hard cut to the close framing for emphasis. Keep a minimum gap between zooms (inference: no two emphasis zooms within about 5 to 10 s).
- **Source:** a tutorial on hiding jump cuts; a retention-editing tutorial; an editing-tips video on amateur red flags (search); zoom tutorials (editing-tool tutorials, search).
- **Confidence:** widely agreed for "with reason". The spacing number is an inference.

### 28. Use slow movement on still images and flat shots, and ease every animated move.
- **When:** photos, screenshots, graphics, and very static B-roll.
- **Why:** a still on screen is boring; slow scale or position change keeps it alive. Linear, jerky moves feel robotic.
- **Automate:** add a slow scale or pan to every still. Use ease-in and ease-out on all keyframes. Point the move at the part of the image that matters (rule 33).
- **Source:** a retention-editing tutorial; a talking-head editing tutorial ("think smooth"); an editing blog's documentary-cutting tips (a slow pan and zoom on photos); an editing-tool tutorial (search).
- **Confidence:** widely agreed.

---

## H. Hook, first 30 seconds and retention

### 29. Make the first 30 seconds keep the promise of the title and thumbnail, and get to the point within the first 10 to 15 seconds.
- **Numbers:** YouTube's own "Intro" figure is the share of viewers still watching after the first 30 seconds. One editor: if viewers stay through the first 5 seconds, they usually stay for the first minute. Another: the topic and plan should be clear within the first 10 seconds. A clear value statement within 15 seconds is said to lift one-minute retention by about 18% (one source, unverified).
- **When:** every long-form YouTube video.
- **Why:** this is where most viewers leave. YouTube says a high intro figure can mean the first 30 seconds matched what the title and thumbnail promised.
- **Automate:** check what the first 15 seconds of the planned edit say. Move the strongest line, the question, or the result to the very start if the raw video starts with greetings or context. Cut channel greetings ("hey guys, welcome back, my name is...") out of the opening or move them later.
- **Source:** YouTube Help "Measure key moments for audience retention" (search); an editing-software company's roundup of advice from YouTube video editors (two of the editors); an editing blog's piece on retention editing by a well-known YouTube editor; a talking-head editing tutorial (the "Hey guys, [name] here" opening replaced by "How do braces actually work?").
- **Confidence:** widely agreed.

### 30. Do not open by restating the title or with the most basic point.
- **When:** the hook and the first section.
- **Why:** a hook that only repeats the title adds nothing, so viewers skip ahead. Opening with the most obvious point makes viewers assume the rest is boring too; one creator moved his fourth tip to the front and fixed a big early drop.
- **Automate:** compare the first spoken lines with the title. If they mostly repeat it, look for a more interesting opening line later in the footage (a metaphor, a surprising fact, a result, a strong opinion) and open with that. In list videos, consider opening with the strongest item.
- **Source:** a YouTube-retention article on five retention-killing mistakes; a talking-head editing tutorial.
- **Confidence:** widely agreed in spirit. The specific examples are one source.

### 31. Give the opening a visual hook as well as a spoken one.
- **When:** the first seconds of a long-form video. YouTube plays videos silently when people hover over them, so the first frames must catch the eye without sound.
- **Why:** a visual hook is the attention grab before the viewer even hears anything. It does not need to be flashy: a scene change, a different angle or a striking B-roll shot is enough.
- **Automate:** in the first 3 to 5 seconds, prefer the most visually interesting frames available (the result, the product, an action shot), or put a strong B-roll shot under the opening line. Avoid starting on a static, low-energy frame.
- **Source:** a YouTube-growth channel's video on editing secrets; an editing-software company's roundup of advice from YouTube video editors (use a visual hook early).
- **Confidence:** widely agreed.

### 32. Cut quickly once the last value is delivered; the outro is only the call to action.
- **Numbers:** retention can collapse in the final 15 seconds. A small drop in the last 5 to 20 seconds, where end screens appear, is normal; a drop starting a minute before the end is a problem.
- **When:** the ending of every video.
- **Why:** phrases like "to recap", "in summary", a music change or an energy drop tell viewers they can leave. "Your outro should be your call to action and nothing more."
- **Automate:** after the final point, keep at most a short call to action and the end-screen time. Remove long summaries and goodbye rambles, and move any key payoff before the wrap-up phrases.
- **Source:** a YouTube-retention article on five retention-killing mistakes; a YouTube-services company's guide to reading the retention graph (search).
- **Confidence:** widely agreed.

---

## I. Structure

### 33. Plant early, pay off later, and cut whatever does not move the story.
- **When:** every video with a message: explainers, reviews, story vlogs.
- **Why:** set-ups in the first act should pay off (a classic storytelling rule). Moments that do not serve the main story distract, however good they are ("kill your darlings").
- **Automate:** have Claude write the video's story in one line plus its main beats. Each segment must serve a beat. Tangents that serve no beat are cut or moved to the end. Check that every promise made in the hook is answered somewhere and that the answer is not cut.
- **Source:** a talking-head editing tutorial; a film-making channel's video on six rules for cinematic editing; an editing blog's documentary-cutting tips; a video-review company's blog on five ways to cut the fat.
- **Confidence:** widely agreed.

### 34. Link the beats with "but" and "therefore", not "and then".
- **When:** the order of segments in story vlogs, explainers and documentary-style videos.
- **Why:** cause and effect between beats keeps viewers curious. "And then" beats feel like a list. Editors use it as a check: tell the whole story with a "but" or "so" between each sentence.
- **Automate:** after ordering the segments, ask Claude to write the link between each pair. Where the only honest link is "and then", consider reordering, shortening or cutting that segment.
- **Source:** an editing-software blog's piece on the "but / therefore" rule (by a film editor); a film-making blog on a video essay about it (search).
- **Confidence:** widely agreed as a writing rule; one source applies it to editing.

### 35. When a point is clear after one sentence, cut the rest of its explanation; and do not repeat a point.
- **When:** explainers, list videos, interviews with several people saying the same thing.
- **Why:** retention dips where the point was already made and the speaker keeps going. If several people make the same point, use the best one.
- **Automate:** find adjacent sentences that restate the same idea (high meaning overlap). Keep the clearest one. Use the best take of a repeated point, not all of them.
- **Source:** a YouTube-retention article on five retention-killing mistakes ("too much too soon"); a video-review company's blog on five ways to cut the fat (one of its writers).
- **Confidence:** widely agreed.

### 36. Aim for a cut that feels "a bit too fast", then put back the beats you miss.
- **When:** the final tightening pass.
- **Why:** editors grow attached to footage. Cutting a little past the comfortable point and restoring only what is missed gives better rhythm.
- **Automate:** make the first plan tight, then run a review pass where Claude reads the planned transcript in order and restores pauses or lines only where meaning or feeling is lost.
- **Source:** a video-review company's blog on five ways to cut the fat (one of its writers).
- **Confidence:** one source.

### 37. Split the video into clear sections, and add YouTube chapters that follow them.
- **Numbers:** YouTube chapters need a first timestamp at 0:00, at least three timestamps in ascending order, and each chapter at least 10 seconds long. In a study of 6.9 million sessions of online course videos, engagement dropped sharply after about 6 minutes, so lessons are best split into chunks under 6 minutes.
- **When:** explainers, tutorials, reviews, podcasts. Short vlogs do not need chapters.
- **Why:** sections show viewers where they are, and they give the editor natural places to change music, framing or pace.
- **Automate:** take the planned sections, write a short title for each and output chapter timestamps that meet YouTube's rules. Use section boundaries as the points for pace changes (rule 22).
- **Source:** YouTube Help "Video chapters" (search); a 2014 study of how video production affects student engagement (search); an editing blog's piece on retention editing by a well-known YouTube editor (chapter markers as orientation).
- **Confidence:** widely agreed. The 6-minute number comes from course videos and may not carry over to entertainment.

---

## J. Transitions, on-screen text and captions

### 38. Use a straight cut by default. Use a dissolve only to show time passing or a change of place.
- **Numbers:** a short dissolve of about 1 second keeps attention on the moment rather than on the time jump.
- **When:** straight cuts inside a scene, between sentences and between camera angles. Dissolves between scenes or days. Never put a dissolve on every jump cut.
- **Why:** dissolves inside a real-time conversation make viewers think something was cut out. "Please stop using most transitions": a cut, a simple whoosh or a light leak is best "99% of the time". A dip to black inside a sentence is jarring.
- **Automate:** default every edit to a cut. Allow a dissolve only where the plan marks a change of time or place. Limit flashy transitions to a few section changes per video.
- **Source:** film-school, online-class and software-maker pages on dissolves (search); a talking-head editing tutorial; a tutorial on hiding jump cuts; a university page on editing remote interviews (search).
- **Confidence:** widely agreed.

### 39. Show at most about three on-screen elements at a time, keep text small and classy, and keep titles and subtitles clearly different.
- **When:** text pop-ups, lower thirds, graphics.
- **Why:** too many elements overwhelm the viewer. Oversized text "treats viewers like kids". A clear visual hierarchy tells viewers what to read first.
- **Automate:** limit simultaneous overlays to three (face + one text + one graphic). Use two text styles (title and body) with clearly different size and weight, from one brand style. Keep text off the face and the mouth.
- **Source:** a talking-head editing tutorial; a video-review company's blog on lower-third titles.
- **Confidence:** widely agreed.

### 40. Keep text on screen long enough to read twice; use pop-up text for key words, not for everything.
- **Numbers:** lower thirds about 3 to 6 seconds, or the time it takes to read the text twice. Subtitle reading speed: about 160 to 180 words per minute, about 0.3 s per word minimum (a 4-word caption about 1.2 s). A streaming service's subtitle guideline sets a minimum caption time of 5/6 second (about 833 ms). One editor keeps on-screen captions to 3 words or fewer at a time and uses them only for words that matter.
- **When:** text pop-ups and lower thirds always. Burned-in full captions are a separate choice (many viewers watch muted), but they should still follow the reading-speed limits.
- **Why:** text that leaves before it is read is noise. Captions used only to fill space "can quickly become obnoxious" and take the place of a better visual.
- **Automate:** set each text item's duration to max(1.0 s, 0.3 s × words) and at least twice the reading time for lower thirds; cap simple pop-ups at about 3 to 4 seconds. Time pop-ups to start on the spoken word they show. Animate text in and out (or give it a small sound) so it never just appears.
- **Source:** a video-review company's blog on lower-third titles; broadcast and streaming subtitle guidelines via search summaries; a retention-editing tutorial; a music-licensing company and a recording-software company on lower thirds (search).
- **Confidence:** widely agreed on read-twice and reading speed. "3 words at a time" is one source.

---

## K. Genre notes

### 41. Podcasts: stay on the active speaker, go wide when people talk over each other, and do not switch for every "yeah".
- **When:** two- or more-person podcasts and interviews.
- **Why:** switching on every short reply makes the episode feel restless; never changing shot is dull. Reactions are strongest at a punchline, a surprise or a laugh. The classic film-editing book warns against cutting mechanically on each line.
- **Automate:** switch to the speaker only when a turn lasts more than a minimum length (inference: about 1.5 to 2 s). Ignore backchannel words ("haan", "yeah", "right"). Use the wide shot when voices overlap. Cut to the listener at laughs and strong reactions. Offset camera changes from speech starts with J/L cuts (rule 17).
- **Source:** a camera-store guide to editing a video podcast and an editing-software company's page on video podcasts (search summaries); a film-school channel's video on a classic film-editing book (the old-TV-police-drama point); a podcast-production company's post on post-production (cut on dialogue and reactions).
- **Confidence:** widely agreed. The minimum turn length is an inference.

### 42. Tutorials and screen recordings: first remove restarts, slips and waiting; zoom only to help viewers find the spot.
- **When:** software tutorials, how-tos with screen capture.
- **Why:** dead time (loading, searching, mistakes) loses viewers, and zooms that do not reduce what the viewer must scan are just motion.
- **Automate:** cut loading waits and idle cursor time; keep one clear action per shot; add a zoom on the area of the click or text being discussed and hold it until the action is done; avoid cursor jumps at cut points.
- **Source:** screen-recording software guides, a tutorial-video tool and an editing-app zoom guide (search summaries).
- **Confidence:** widely agreed (vendor sources).

### 43. Hang-out vlogs and personal stories: cut boring parts, then stop; heavy effects break the feeling.
- **When:** "spend time with me" vlogs, travel diaries, personal stories, reflective talks.
- **Why:** these viewers want authenticity, not stimulation. "A disruption of what the viewer came to the video for is the best way to make them stop watching."
- **Automate:** set the tightness low (rule 10), keep natural pauses and laughs, limit zooms and pop-ups, use B-roll mostly for places and events actually mentioned.
- **Source:** a retention-editing tutorial; a very large channel's "let scenes breathe" (the same article counting its cuts).
- **Confidence:** widely agreed.

---

## L. Amateur habits versus professional habits

### 44. Do not "mistake fatigue for finesse": every effect, sound effect and zoom needs a reason.
- **When:** every pass of the edit.
- **Why:** stacked effects, constant zooms, loud sound effects and transition packs are the commonest amateur marks. "Ask whether you should do something, not just whether you can." Viewers forgive weaker pictures long before they forgive bad audio.
- **Automate:** give the planner a budget per minute for zooms, pop-ups and sound effects by genre, and require each item to point to a reason in the transcript (emphasis word, new section, joke, jump cut). Mix sound effects clearly below speech. Prioritise clean audio and pace over decoration.
- **Source:** a retention-editing article (search snippet; article paywalled); an editing-tips video on amateur red flags (search); an editing-software company's roundup of advice from YouTube video editors (two of the editors); a talking-head editing tutorial ("your sound effects are too loud").
- **Confidence:** widely agreed. The budget values need tuning on real videos.

### 45. Give a cue when something appears or changes: graphics move in, or a small sound explains them.
- **When:** every graphic, text pop-up and B-roll insert.
- **Why:** things that "magically appear" break immersion. An entry animation or a soft sound (a shutter, a pop) explains how it got there. Use risers and hits sparingly, only when something important really follows, or they lose their effect.
- **Automate:** every overlay gets an entry and exit animation (short and eased) or a matching soft sound, not both loud. Allow a riser only before a real reveal.
- **Source:** a retention-editing tutorial; a talking-head editing tutorial.
- **Confidence:** widely agreed.

### 46. Never change what the speaker meant.
- **When:** every cut that joins words from different places, removes a "not", or merges takes.
- **Why:** editing can put words in people's mouths. Editors treat keeping the original meaning as "an absolute must". One source says invisible morph cuts that hide removed words should be used only where the person can review the edit.
- **Automate:** after planning cuts, have Claude compare the meaning of the edited transcript with the original for every joined sentence. Block joins that reverse or strengthen a claim, drop a negation or a condition, or join half-sentences from different topics.
- **Source:** a podcast-production company's article on editing dialogue; an editing blog's interview-soundbite tips; a post-production news site's piece on the invisible morph cut.
- **Confidence:** widely agreed.

---

## M. Funny moments, parody and lists (researched 13 December 2026, for 1.3.0)

The playbook's rules 29-35. The strongest source is a comedy TV picture editor writing in the film editors' guild
magazine; most others are editing-tool, sound-library and creator-tool blogs (2023-2026). "One source" marks a rule
only one source gives.

### 47. Timing decides whether a joke lands.
- "Two frames can make the difference between funny and not funny" (the TV comedy editor). A frame-by-frame study of
  a comedy trailer found a joke killed by 19 extra frames, 11 of them padding at the end of a shot (one source, older).
- Cut everything between setup and punchline, but keep the setup clear; the funniest word goes last (the TV comedy
  editor; an editing blog on a comedians' talk show).
- Never leave the speaker before the punchline is fully said; on the funny line, the angle that shows the face (the
  TV comedy editor). Keep action and reaction in one shot (one source).
- "The enemy of comedy is the unnecessary pause": pause only when the joke demands it (the TV comedy editor). Cut
  to the reaction quickly (two creator blogs); leave a little silence so it lands (a studio blog). Awkward or cringe
  beats: hold 1-2 s of silence before any sound (a sound-effects blog; an editing-software blog).
- A few big laughs beat many small ones; a montage works best with 3 shots (one source).

### 48. Punch-in zooms on jokes.
- 10-20 % tighter (under 10 % is invisible, over 30 % reads as a jump and softens 1080p: a zoom-tool guide); another
  guide says 115-125 %, under 130 % on 1080p.
- For comedy a snap (1 frame); for a serious line a slow drift of about 0.5 s; hold at least 3-4 s; on the payoff
  line, never on a fixed interval (one source). A crash zoom reads as the camera commenting; aimed at the same beat
  every time it becomes predictable (a glossary).
- About one punch-in per 8-12 s of static footage (one source, short-form advice); a cut or effect every 4-7 s was
  called "completely unsustainable": "viewers want remarkable, not repeatable editing" (an analytics firm's video,
  one source).

### 49. Sound effects on jokes.
- After the beat: an impact 2-5 frames after, a gag 0.2-0.5 s after; lead by 10-30 frames only when building up to a
  gag (a sound-effects vendor's blog). A sound before the break gives the joke away; keep a verbal joke's last words
  clear of the effect (a sound vendor's guide). One strong sound per gag.
- No number per minute: "there is no correct effects-per-minute target"; try removing half (a creator-tool blog).
- Cut busy music before a pause; a sudden music stop sharpens the timing (a sound vendor; a creator blog).
- A record scratch and freeze frame is a deliberate stop, widely called a cliché; no numbers found.

### 50. Sarcasm and asides.
- The contradiction cut (smash cut): "I'd never ..." and the next shot shows the opposite (an encyclopedia entry).
- Labels can amplify a moment (a studio blog), but captions "routinely spoil the delivery / timing of punchlines": text
  must not "speak louder than your words" (a consultant to comedians). Short emphasis text 1-1.5 s, a 3-5 word callout
  1.5-2.5 s (a creator-tool blog).
- Keep the eyes and eyebrows in the picture on a reaction; don't break the established realism to explain a joke.
- No numbers found for a deadpan hold or corner pictures.

### 51. List and ranking videos.
- A 0-25 s hook, then straight to item 1 (a script guide); a great item or a tease of it in the first 30 s; tease only
  one; ranking rules in 2-4 criteria (a course chapter).
- About a minute an item, items alike in length, the best slightly longer (a creator-tools blog); 100-150 words (a
  script guide) or 90-110 words (a course chapter) an item.
- Name it at once; the same on-screen number every time, name shown and said, a chapter each; name text 3-6 s.
- Same skeleton, different "skins": "no two items start the same way"; new pictures for each item.
- Attention slumps around items 5-7 (anecdotal); a break of 10-25 s every 2-3 items (one source); a "final stretch"
  hook before the top 3; the #1 restates the criteria with the strongest proof. Countdown order is the default.

## N. Moving graphics and the pace (13 December 2026, for 1.7.0)

The playbook's rules 36-37 (the sound numbers are in `sound.md`, S2-S5). The motion and beat numbers come from the
tools a second AI-editing guide installs (read only; `docs/ideas-from-ai-editor-guide-2.md`), checked against
creator-education pages on pace.

### 52. How a graphic moves.
- Entering eases out (fast, then settling), leaving eases in (settling, then fast): an object arriving brakes, one
  leaving speeds up. In about 0.4 s, out about 0.25 s; letters or items staggered, under 0.5 s in all (the guide's
  motion kit).
- Never one ease or one direction everywhere: the same move on every graphic reads as a template (the guide's kit).
- Text at least 60 px from the frame's edge at 1080p (the guide's kit; EditKaro's `assets/graphics/ek.js` keeps it,
  scaled by the picture's short side).

### 53. When a graphic comes, and how often something changes.
- A graphic starts 0.2-0.6 s before its word, so it is there as the word is heard (the guide's kit); one card for a
  topic that lasts the topic, not many flashes.
- How often something should change on screen has no platform rule; creator-education pages range from every 1.5-4 s
  (short videos) to 5-20 s for talking heads (a camera angle, a zoom, a picture), loosening to 25-45 s once viewers are
  hooked; one glossary warns that a fixed interval leads to over-editing. The guide's number for a long talking
  stretch: no more than 30-45 s without any visual change. EditKaro notes 45 s (`still_note_s`) and counts a picture,
  a pop-up, a punch-in or a graphic; a jump cut keeps the same picture of him, so it doesn't count.

## Where the sources disagree (choose with a setting, not a fixed rule)

- **Gap between sentences:** zero gap with syllables touching (one YouTube editor) versus about 1/3 second (an editing trainer) versus "keep pauses for authenticity" (a retention-editing tutorial, podcast editors). This is the "tightness" dial in rule 10.
- **Pause after a joke:** "hold the beat" versus "the unnecessary pause is the enemy of comedy". Keep a short beat and the reaction, then move on.
- **Jump cuts:** fine and expected on YouTube (a tutorial on hiding jump cuts, a video-hosting site) versus "unprofessional" in documentary (an editing blog). Decide by genre.
- **A sound on a joke:** just after the beat (a sound-effects vendor; a sound vendor: before it gives the joke away) versus EditKaro's "loudest point just before the word" (0.6.0, right for whooshes and build-ups). Settled in 1.3.0: ClipKaro's timing (a sound starts on its word, at most 0.1 s early; whooshes still peak into it), and the playbook (rule 33) anchors a joke's sound on the word after the punchline, so it lands in the beat.
- **Zoom size:** 10-20 % (a zoom-tool guide) versus 15-25 % (another guide); the playbook keeps 110-120 %.
- **Lists:** tease #1 early (three guides) versus "numbered lists hurt retention" (a marketing site, seen only in a search summary). The playbook teases one item, never the #1 reveal itself.
- **Moving the subject sideways during a punch-in:** adds variety (a tutorial on hiding jump cuts) but moves the eye (eye-trace rule). Keep the shift small.
- **How often something new on screen:** every 2-4 s (short-video advice, a channel analysis of "every 4 seconds") versus every 30-45 s or even 90-120 s for a long talking stretch (other creator pages). EditKaro only notes 45 s with nothing new (1.7.0, `still_note_s`); his face stays the main picture (rule 12a).

## Sources actually read

13 December 2026 (section N, 1.7.0): the second AI-editing guide's motion and sound tools (read only, earlier that
day); search summaries of creator-education pages on pattern interrupts and retention editing (a glossary of creator
terms, two retention-editing guides, an agency's newsletter, a channel analysis); `docs/research.md` section 26.

13 December 2026 (section M, through a research helper; 22 pages): a comedy TV picture editor's article in the editors' guild magazine; a video essayist's frame analysis of a comedy trailer (search summary); two editing-blog articles on cutting comedy; two zoom guides from editing-tool makers; a sound-effects maker's and a sound library's guides to comedy timing; two creator-tool articles (sound design; how long text stays); a video studio's comedy-editing guide; a creator network's fast-paced comedy tips; an editing-software company's comedy clip guide; an analytics firm's video on retention editing (transcript); a glossary entry on crash zooms; an encyclopedia entry on the smash cut; a comedy consultant's post on captions; a trope wiki on the record scratch; a creator-tools blog, a script-template guide and an online course on list videos; a marketing site on retention (search summary only).

Each source other than official documents is described without its name (the owner's rule: no other creators'
names on GitHub).

Web pages read in full (through the fetch tool), 23 in all:
- a film-making blog: two articles on a classic film-editing book's rules (six rules for good cutting; eye trace and the rule of six);
- an editing blog: five articles (when and where to cut, zoom and punch-in, interview soundbites, cutting a documentary, editing comedy);
- a video-review company's blog: two articles (five ways to cut the fat and tighten an edit; lower-third titles);
- a software maker's guide to J-cuts and L-cuts;
- an editing trainer's article on better dialogue editing;
- a podcast-production company's article on editing dialogue; an audio-community article on avoiding over-editing podcasts;
- an editing-software company's blog: three articles (a guide to fine edits, editing a comedy clip, a roundup of advice from YouTube video editors);
- a post-production news site's piece on the invisible morph cut;
- a camera-gear company's blog on B-roll in interview documentaries;
- three articles on retention editing (an editing blog's piece on a well-known YouTube editor's retention editing; a YouTube-retention article on five retention-killing mistakes; an article counting a very large channel's cuts);
- a developer's notes on a very large YouTube channel's leaked production guide;
- a podcast-production company's post on when to cut (little detail).

YouTube videos (English subtitles only), 9 in all: hiding jump cuts; two on editing talking-head videos; editing so
viewers get hooked; a film-school channel's video on a classic film-editing book; editing B-roll; editing secrets small
channels learn too late; editing mistakes YouTubers make (machine-translated subtitles); rules for cinematic editing.

Seen only in search-result summaries (used for a few numbers, marked "search" above): YouTube Help on audience retention
key moments and on video chapters; research on shot lengths in films; a 2009 cross-language study of turn-taking;
broadcast and streaming subtitle timing guidelines; a university page on J/L cuts; a university thesis on cutting on
action; a 2014 study of online-course videos; a page on reading retention graphs; two pieces on over-editing;
editing-software forum threads on 4K punch-ins; zoom tutorials from editing-tool vendors; screen-recording tool guides;
a camera store's guide to video podcasts.
