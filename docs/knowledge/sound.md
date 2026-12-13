# Sound for video: rules for EditKaro

Research notes for EditKaro (talking-head footage, phone or clip-on mic, Hindi / Hinglish / English, long-form YouTube).
Written 2026-11-24. Each rule says what to do, when, why, how a program can detect the problem and fix it, what EditKaro
does today, and where the rule comes from.

**Confidence labels.** "Widely agreed" means three or more independent sources agree. "One source" means only one
source gave it. "My synthesis" means I combined sources or worked out the number myself (for example, numbers I
measured with ffmpeg in a quick test). Treat "one source" and "my synthesis" numbers as starting points to try on
real footage.

**EditKaro today** (read from `editkaro/render.py`, `polish.py` and `timeline.py`):
- Voice chain: `highpass=f=70`, then `acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120:makeup=2`, then
  `loudnorm=I=-14:TP=-1.5:LRA=11` in a single pass, then `aresample=48000`, then `alimiter`. The true peak is measured
  again after AAC encoding.
- Music: each track is set to `loudnorm I=-21 (BED_LUFS_DEFAULT) TP=-6`, crossfaded over 2 s, and ducked with
  `sidechaincompress=threshold=0.03:ratio=4:attack=40:release=400`. The key is `voice_wav`.
- Sound effects: peak-normalised, then set 11-18 dB below peak (`GAIN`).
- Cuts: each kept piece gets a quarter-sine fade-out and fade-in (10/30 ms, 30/50 ms or 60/80 ms). The pieces are
  placed end to end, not overlapped.
- Resolve export: audio goes out as `pcm_s16le` at 48 kHz.

---

## Top 10 changes I would make, in order of value

1. **Use two-pass loudness normalisation, and run it on the final mix.** A single `loudnorm` pass always runs in
   *dynamic* mode, which is an automatic gain rider. I confirmed this with ffmpeg 7.1: it reports
   `"normalization_type" : "dynamic"`. Measure first, then apply one fixed gain to the whole mix (voice, music and
   effects together) and add a true-peak limiter (rules L2 and L3).
2. **Clean the voice only after measuring it.** Measure the noise floor in the pauses, check for 50 Hz hum and its
   harmonics, count clipped samples, and look for plosives, sibilance and room echo. Treat only what you find, and only
   as hard as needed (rules C1-C10). Today EditKaro does no clean-up beyond a 70 Hz high-pass filter.
3. **Make the compressor behave the same on every recording.** Its threshold is fixed at -20 dBFS, so a quiet phone
   recording gets no compression and a hot clip-on mic gets heavy compression. First bring the voice to a set loudness
   with a fixed gain, then compress, aiming for 3-6 dB of gain reduction (rule D2).
4. **Duck music from the word timings, not from a per-syllable compressor.** Lower the music before each spoken
   phrase starts and hold it down through short pauses. Bring it back up only in real pauses (rule M2). Today the
   ducking starts after the voice does (40 ms attack, no look-ahead) and comes back up in every gap longer than about
   0.4 s, which pumps.
5. **Use overlapping equal-power crossfades at cuts instead of fade-out then fade-in.** Today each join dips to
   silence for 40-140 ms. In a noisy phone recording, that dip is an audible "hole" in the background sound (rule E1).
6. **Set music levels by loudness relative to the voice.** Under speech, keep music 15-20 LU below the voice (about
   -29 to -34 LUFS short-term when the voice is at -14). In pauses of 2 s or more, raise it to about 6-10 LU below the
   voice. In music-only stretches, raise it to 0-4 LU below (rule M1).
7. **Set sound-effect levels by loudness, not peak.** A peak-normalised whoosh and a peak-normalised click at -12 dB
   sound very different. Use their maximum momentary loudness relative to the voice instead (rule S1).
8. **Use a split-band de-esser and dynamic plosive repair, applied only where needed.** I tested a recipe; see rules
   C7 and C8.
9. **Sync an external mic by cross-correlation and correct its clock drift.** A 30-minute talk drifts about 60 ms at
   33 ppm, which is past the point where viewers notice (rule P1).
10. **Run final QA checks after AAC encoding.** Check -14 LUFS ±1 integrated, true peak ≤ -1 dBTP, speech loudness
    range 4-8 LU, no clipped runs, no noise-floor jump larger than 6 dB at any cut, music at least 12 LU under speech,
    and no sound effect on a key word (rule Q1).

---

## A. Order of work

### A1. Work in a fixed order: repair, then tone, then dynamics, then edit joins, then mix, then loudness
- **Rule:** Use this order:
  1. Choose the best mic and sync it.
  2. Remove clipping.
  3. Remove clicks and plosives.
  4. Apply the high-pass filter and remove hum.
  5. Reduce noise.
  6. Reduce echo.
  7. Correct EQ.
  8. Apply fixed gain to a set loudness.
  9. Level the voice gently.
  10. Compress.
  11. De-ess.
  12. Join the edits with crossfades and room tone.
  13. Add music and effects, with ducking.
  14. Normalise the full mix to its final loudness and limit true peak.
  15. Encode, then measure again.
- **When:** Always.
- **Why:** Each step makes the next one work better. Compression raises noise, echo and sibilance, so those are reduced
  before it. A paid audio-repair tool says the de-plosive step must run before a high-pass filter, because the filter
  hides the plosives from the detector.
- **Detect / fix:** Write this as a pipeline. Each stage reads the measurements and is skipped when they show nothing
  to fix.
- **EditKaro:** It has no repair stages. The compressor comes before any noise handling, and loudness is set on the
  voice alone, before the music.
- **Sources:** a Resolve fan site comparing Voice Isolation and Dialogue Leveler (recommended order); the paid
  audio-repair tool's de-plosive docs (de-plosive before the high-pass filter); an editor's video on audio levels: set
  levels, then edit and repair, then mix, then master. Confidence: widely agreed on the broad order; the exact order of
  the middle steps is my synthesis.

### A2. Clean the whole recording first, then cut
- **Rule:** Run noise reduction, hum removal and levelling on the whole continuous recording, with its natural
  pauses, before cutting. Or at least process each piece with 1-2 s of extra sound before and after it ("handles").
- **When:** Always, for noise reduction and levelling.
- **Why:** Noise reducers and levellers adapt over time. If each piece is processed separately, each one ends up with
  slightly different background noise, and those differences are heard at every cut.
- **Detect:** After cutting, measure the noise floor just before and just after each cut. A difference of more than
  6 dB is a fault.
- **EditKaro:** It processes the cut voice WAV (`render.encode_audio` runs on the joined pieces), so the effect is
  mostly fine. The single-pass `loudnorm`, however, rides the gain across the cuts.
- **Sources:** a video-collaboration site's room-tone guide (handles, noise popping in and out); my synthesis.
  Confidence: my synthesis.

### A3. Gentle and in several passes beats strong in one pass
- **Rule:** For noise and echo, use two or three light passes, or one pass with a dry/wet blend, rather than one
  strong pass. Stop when the noise no longer covers words, not when it is gone.
- **When:** Whenever noise reduction or echo reduction runs.
- **Why:** Strong settings sound "watery", "underwater" or "robotic". Viewers forgive a little steady background
  noise much more than processing artefacts.
- **Detect:** Compare speech before and after processing. If the 4-8 kHz energy during words drops by more than
  3 dB, or the loudness during words drops by more than 1 dB, the reduction is too strong. Back it off.
- **Fix:** Use `arnndn=m=<model>:mix=0.7..0.85` (`mix` blends in the original), or run `afftdn` twice with `nr=6..8`.
- **Sources:** an audio-repair tool's tips for creators (multiple passes with less reduction); the same tool's de-reverb
  tutorial and other audio-repair makers' manuals (back off the amount); a Resolve fan site (Voice Isolation: start at
  70-80%, lower it if consonants smear). Confidence: widely agreed.

---

## B. Measuring (what EditKaro should measure before touching anything)

### B1. Measure the noise floor in the pauses using the word timings
- **Rule:** From the transcript, take every gap between words that is at least 300 ms long. Trim 50 ms from each end
  of the gap. Measure RMS in 50 ms windows, and call the 20th percentile the noise floor (dBFS). Separately, measure
  the median short-term loudness of the speech. The difference between the two is the signal-to-noise ratio (SNR).
- **Thresholds (my synthesis):**
  - SNR of 40 dB or more, or a floor at or below -60 dBFS: do nothing.
  - SNR of 25-40 dB: light FFT noise reduction (`nr` 6-10 dB).
  - SNR of 15-25 dB: a neural denoiser, blended, possibly followed by light FFT reduction.
  - SNR under 15 dB: a neural denoiser, plus a warning to the user that the recording is noisy.
- **Why:** Everything else depends on this number. It tells you whether to denoise, how hard, and where to set the
  expander threshold.
- **Fix tools:** `astats` reports `Noise_floor`, `RMS_trough` and `Peak_count`. `silencedetect=n=-50dB:d=0.3` finds
  gaps if no transcript is available.
- **Sources:** ffmpeg docs (`astats`, `silencedetect`); an audio magazine's review of a paid audio-repair tool (about 12
  dB of voice de-noise was enough to meet audiobook noise-floor standards). Confidence: my synthesis for the thresholds.

### B2. Look for hum at 50 Hz and its multiples (India's mains is 50 Hz)
- **Rule:** In the pause segments, take a long FFT (1-2 s windows, about 1 Hz resolution). Check the bins at 50·k Hz
  for k = 1..8, allowing ±1 Hz for grid drift. A harmonic is present if it stands more than 10 dB above the median of
  the bins 5-15 Hz either side.
- **When:** Every recording. Hum comes from earthing faults, chargers plugged in near the mic, and transformers and
  fans. Transformer and motor hum is often strongest at 100 Hz, twice the mains frequency, rather than at 50 Hz.
- **Why:** Notching only the harmonics actually present keeps the voice's low end intact.
- **Sources:** the paid audio-repair tool's de-hum docs (removes up to 7 harmonics above the base frequency; read them
  off the spectrogram); a free audio editor's forum and manual (mains hum has only a few harmonics, often up to about
  300 Hz; notch Q of 2-10). Confidence: widely agreed.

### B3. Count clipped samples
- **Rule:** Look for runs of 3 or more consecutive samples within 0.1 dB of the file's largest absolute sample value.
  Also check the `astats` measures `Flat_factor` and `Peak_count`. Clipping can sit *below* 0 dBFS if the gain was
  lowered after the recording clipped, so search at the file's own maximum, not only at 0 dBFS.
- **Flag levels:** Under 0.01% of samples clipped: ignore. Up to 0.1%: run a de-clipper on those ranges only. More
  than that: tell the user, and use the phone's backup track for those ranges if there is one.
- **Sources:** the paid audio-repair tool's de-clip docs (a clipped level shows as a flat line across the histogram; set
  the threshold just under it); ffmpeg `astats` docs. Confidence: widely agreed on the method; my synthesis for the
  levels.

### B4. Measure how much the room echoes
- **Rule:** Using the word timestamps, find word endings that are followed by at least 300 ms of pause. Average the
  energy envelope from the word end to 300 ms after it, relative to the word's level. If it takes more than about
  150-200 ms to fall by 20 dB, the room is echoey. Alternatively, use a blind room-acoustics estimator (several
  research models estimate C50 or DRR from speech).
- **Why:** Echo cannot be fixed well for free (rule C5). The best automated action is to fix it lightly, avoid
  making it worse (less compression, no treble boost), and tell the creator.
- **Sources:** My synthesis. The paid audio-repair tool's dialogue de-reverb docs and the de-reverb tutorial confirm the
  trade-off between removal and artefacts. Confidence: my synthesis.

### B5. Measure the loudness range of the speech
- **Rule:** Run `ebur128` on the cleaned voice. Talk and discussion usually measure about 5 LU, and news reading
  about 3 LU. For YouTube, aim for 4-8 LU after levelling. More than 10 LU means quiet stretches will be lost on a
  phone speaker.
- **Sources:** an online loudness service's loudness docs (news 3 LU, talks 5 LU); YouTube Help "stable volume"
  (YouTube's mobile app evens out loud and quiet parts by default, except for music). Confidence: one source for the LRA
  numbers; YouTube's own page for stable volume.

---

## C. Dialogue clean-up

### C1. Use a high-pass filter, set by voice type, at 12-24 dB per octave
- **Rule:** Use a high-pass filter at 70-80 Hz for low male voices and 90-120 Hz for female and high voices. Raise it
  to 100-150 Hz for chest-worn lavs with rustle, for wind, or for handling bumps. Do not go higher than needed: going
  from 50 Hz to 100-120 Hz already starts to sound "tinny and thin" on a male voice.
- **When:** Always.
- **Why:** Below the voice's fundamental there is only rumble, handling noise, footsteps and plosive thumps.
- **Detect:** Estimate the speaker's median fundamental (F0) from voiced frames; EditKaro may already have a pitch
  tracker. Set the cut-off to about F0 × 0.6-0.7, clamped to 60-120 Hz.
- **Fix:** `highpass=f=<fc>:poles=2` gives 12 dB per octave; chain two for about 24 dB per octave.
- **EditKaro:** A fixed 70 Hz filter is safe for male voices and leaves some rumble on female voices. Make it follow
  F0.
- **Sources:** a music-mixing video on vocal EQ zones: 12 or 24 dB per octave at about 50 Hz is safe, and 100-120 Hz
  thins the voice. A Resolve editor's video: about 100 Hz. A music producer's vocal-mixing video: strong cut below 100
  Hz. A broadcast-engineering site and others: about 100 Hz against plosives. Confidence: widely agreed on the idea; the
  exact frequency varies by voice.

### C2. Hum: notch only the harmonics you detected, narrowly
- **Rule:** For each harmonic found in B2, apply `equalizer=f=<50·k>:t=q:w=8..10:g=-25..-30`. Do not touch
  harmonics that are not there. In Resolve, use the Fairlight De-Hummer FX set to 50 Hz.
- **When:** Only when B2 finds hum.
- **Why:** Wide or numerous notches remove the warmth of the voice between 100 and 300 Hz.
- **What makes it worse:** Using a broad low cut to "kill hum" (thin voice), or applying 60 Hz settings to Indian
  footage.
- **Sources:** the paid audio-repair tool's de-hum docs; a free audio editor's notch-filter manual (Q 2-10); Blackmagic
  Fairlight page (De-Hummer "to remove power line hum"). Confidence: widely agreed.

### C3. Steady noise (fan, AC, fridge, hiss): learn it from a pause, then reduce it 6-12 dB
- **Rule:** Train the noise profile on a known noise-only pause from B1, ideally 0.4-1 s long. Reduce by 6-12 dB,
  and never by more than about 15 dB. Turn on noise tracking when the noise changes slowly, for example a ceiling
  fan changing speed or an AC unit cycling.
- **Fix:** Follow the ffmpeg documentation's pattern:
  `asendcmd=<t0> afftdn sn start,asendcmd=<t0+0.5> afftdn sn stop,afftdn=nr=10:nf=<measured floor>:tn=1`
  (`nf` accepts -80 to -20). I tested this syntax on ffmpeg 7.1.5. In Resolve, the Fairlight Noise Reduction FX has
  an automatic speech mode and a "learn" mode.
- **What makes it worse:** Too much reduction ("musical noise", a lisp, a phone-call sound). Learning the profile
  from a stretch that contains breath or speech. Denoising after compression; denoise before it.
- **Sources:** ffmpeg filter docs (`afftdn` options and examples); an audio-repair tool's tips for creators (teach the
  profile on exposed noise; several light passes); Blackmagic Fairlight page (noise reduction "can detect noise
  automatically or you can teach it"); an audio magazine's review of a paid audio-repair tool (about -12 dB is enough).
  Confidence: widely agreed.

### C4. Changing noise (traffic, horns, crowds, dogs, a fan chopping): use a neural denoiser, blended
- **Rule:** When B1 gives an SNR under about 25 dB, or the noise is not steady, run a neural speech denoiser and blend
  70-90% of the processed sound with 10-30% of the original.
  - ffmpeg: `arnndn=m=<rnnoise model file>:mix=0.8`. The model file must be downloaded separately. The filter needs
    a model, and `mix` sets how much of the processed sound is used.
  - Better quality: DeepFilterNet3 (MIT/Apache-2.0, 48 kHz, `pip install deepfilternet`, command `deep-filter
    file.wav`). A 2025 comparison found it the best overall among the models tested, ahead of RNNoise. It is weak at
    removing echo.
  - Resolve **Studio** only: Voice Isolation (Amount 0-100%; start at about 70-80%).
- **Fix guard:** Apply rule A3's check to the speech after processing. Handle isolated events (a horn, a dog) by
  cutting around them, by hand-editing the spectrum, or by lowering their level and filling with room tone.
- **Sources:** ffmpeg docs (`arnndn`); DeepFilterNet GitHub README (licence, 48 kHz, command); a 2025 journal study of a
  video-conference setting (DeepFilterNet3 best overall, RNNoise good subjectively); a 2025 research paper (DFN weak at
  de-reverb); a Resolve fan site; Blackmagic Studio page (AI voice isolation listed under Studio). Confidence: widely
  agreed that neural beats FFT for changing noise; one source for the model ranking.

### C5. Room echo: prevent it, reduce it a little, and never make it worse
- **Rule:** When B4 flags echo:
  - Use less compression: ratio at most 2:1 and at most 3 dB of gain reduction, because compression lifts the tails.
  - Do not boost above 4 kHz.
  - Do not open up pauses with an expander; that "breathes" the room.
  - Remove some echo lightly if a tool is available (Resolve Studio Voice Isolation; an open-source WPE
    dereverberation library is a candidate I did not test).
  - Tell the creator to record closer to the mic, or in a room with soft furnishings.
- **Why:** Echo removal tools all trade removal against artefacts. Echo tails make speech harder to follow, more
  so on phone speakers.
- **What makes it worse:** Heavy compression or levelling (raises the tails), a treble boost, and full-strength
  de-reverb (sounds metallic).
- **Sources:** the paid audio-repair tool's dialogue de-reverb docs (raise Reduction or Sensitivity and you get more
  artefacts; lower Sensitivity first); the same tool maker's guide to reducing reverb (several light passes); an
  audio-repair tool's tips for creators (de-reverb works when the voice is exposed); a music producer's vocal-mixing
  video (soft furnishings and foam prevent reflections). Confidence: widely agreed.

### C6. Clicks and mouth noise: repair lightly, only near speech, never globally at full strength
- **Rule:** Run `adeclick` only on the speech ranges, with a higher threshold than the default (`t=4..8`; the
  default is `t=2`, and a higher threshold catches fewer clicks), and check that the consonants t, k and ch are not
  softened. Loud lip smacks in pauses are simpler to lower by 10-20 dB, or to replace with room tone.
- **When:** Close-mic recordings (lav, or a phone held near the mouth) of a dry-mouthed speaker.
- **Why:** Click removers built for vinyl crackle can soften speech transients.
- **Sources:** ffmpeg docs (`adeclick` options); an audio-repair tool's tips for creators (its mouth de-click misses
  some clicks, so use other tools as well); an audio-repair tool's article on dialogue repair problems (de-click for
  thumps at word ends). Confidence: one source for the method; my synthesis for the ffmpeg values. This needs testing.

### C7. Plosives (p, b, ph, bh): find the low-frequency bursts and high-pass only those 60-120 ms
- **Rule:** For words starting with p, b, ph or bh (and Hindi aspirated stops), compare the energy below about
  120 Hz in the first 100 ms of the word with that word's normal low-frequency level. If it is more than 10 dB
  higher, it is a plosive. Apply a high-pass filter at 150-200 Hz only to that burst, with 10 ms raised-cosine
  blends into and out of the filtered copy. This is easy in numpy, which EditKaro already uses for joins. Run this
  step **before** the main high-pass filter.
- **When:** Close-mic and lav recordings without a pop filter.
- **What makes it worse:** A permanent 150 Hz high-pass filter (thins the whole voice), or putting the main
  high-pass filter before the detector, which then misses the bursts.
- **Sources:** the paid audio-repair tool's de-plosive docs (plosives sit at 20-300 Hz, sometimes up to 500 Hz; run
  de-plosive before a high-pass filter); a broadcast-engineering site (start the high-pass at about 100 Hz); a music
  producer's vocal-mixing video (pop filters prevent plosives). Confidence: widely agreed on the method; the Hindi
  consonant list is my synthesis.

### C8. Sibilance: a split-band de-esser at 5-9 kHz, 3-6 dB at most on the "s" sounds
- **Rule:** Find the sibilance band by measuring short-term energy from 4 to 10 kHz during "s" and "sh" sounds.
  Typical centres are 3-6 kHz for male voices (often 5-6 kHz) and 5-8 kHz for female voices (often 7-8 kHz); the
  Resolve manual suggests 6-7 kHz for both. Reduce only the peaks, by 3-6 dB.
- **Tested ffmpeg recipe** (on synthetic signals): `acrossover=split=5500[lo][hi];[hi]acompressor=threshold=<HF
  band's 90th percentile level - 3 dB>:ratio=4:attack=1:release=60:detection=peak[hic];[lo][hic]amix=inputs=2:normalize=0`.
  It lowered the band above 5 kHz by 4.3 dB and left the band below 1 kHz unchanged. In the same quick test,
  ffmpeg's own `deesser` did nothing at `i` 0-0.5 and cut about 11 dB at `i=1`, and `adynamicequalizer` hardly acted
  at all. Do not trust either of those without calibrating it on real speech.
- **Simpler fallback:** One or two narrow fixed cuts of 2-3 dB at the harsh frequencies (the presenter of a music-mixing
  video on vocal EQ zones found 5 kHz and 8.5 kHz on his voice). "For 80-90% of tasks, a little EQ cut" is enough.
- **What makes it worse:** Over-de-essing gives a lisp. Never boost above 8 kHz on phone audio (rule D3).
- **Sources:** a music-software maker's support page (female 5-8 kHz, male 3-6 kHz); an encyclopedia article on
  de-essers; a home-studio tutorial site; a Resolve 21 manual copy on a third-party site (6-7 kHz); a microphone maker's
  podcast guide (sibilance at 4-7 kHz); a music-mixing video on vocal EQ zones; ffmpeg docs. Confidence: widely agreed
  on the bands; my synthesis and test for the recipe.

### C9. Clipping: repair only light clipping, and say so when it is heavy
- **Rule:** For the ranges B3 flags, lower the gain by about 3 dB, then run `adeclip` on those ranges only (default
  `t=10`, `a=8`). If clipping covers long stretches, fall back to the camera or phone track for those ranges, or
  warn the user. Compression and limiting do **not** fix clipping, and making it louder makes it worse.
- **Why:** De-clippers rebuild short flattened peaks. Long flat stretches have lost the information.
- **Sources:** the paid audio-repair tool's guide to fixing clipped audio and de-clip docs (lower the gain first; heavy
  clipping is "pretty much" beyond repair); a free audio editor's clip-fix manual; an audio-repair tool's article on
  dialogue repair problems (de-clip alone leaves artefacts on badly distorted vocals). Confidence: widely agreed.

### C10. Use a gentle expander (6-12 dB of range), not a hard gate
- **Rule:** If the pauses are still noisy after C3 and C4, set an expander about 6 dB above the measured noise
  floor, with only 6-12 dB of range, a 10-20 ms attack and a 150-300 ms release. In ffmpeg:
  `agate=threshold=<10^((floor+6)/20)>:range=0.25..0.5:ratio=2..3:attack=10:release=250:knee=4`. The `range` value
  0.25 is -12 dB; the default 0.06125 is -24 dB, which is too much.
- **What makes it worse:** A hard gate (the speaker in a Resolve editor's video gates at -35 dB) makes the background
  switch on and off with every word ("pumping"), cuts off soft word endings and breaths, and calls attention to cuts.
  The gentle approach is also safer for Hindi words with quiet final syllables.
- **Sources:** ffmpeg `agate` docs; a free audio editor's noise-gate manual (milder settings sound more natural; default
  -24 dB); a music-gear shop, an audio magazine and a tutorial site on expanders vs gates; a Resolve editor's video as
  the hard-gate example; a microphone maker's guide (a -40 dB gate example). Confidence: widely agreed.

### C11. Wind: prevent it; after recording, use a high-pass filter and a denoiser and accept what is left
- **Rule:** For wind gusts (low-frequency bursts below 150 Hz that do not match between the two mics of a stereo
  phone), apply a 120-150 Hz high-pass filter to the gust ranges and a neural denoiser. iPhones (16 and later)
  reduce wind by themselves when recording, and Android's camcorder audio path has a noise suppressor tuned for wind.
- **Sources:** Android AOSP "Implement pre-processing" (camcorder noise suppressor "tuned for wind"); iPhone
  coverage by tech news sites (wind noise reduction, set in Settings > Camera > Record Sound). Confidence: one
  source each.

---

## D. Voice EQ and dynamics

### D1. EQ: mostly cuts, few of them, narrow, 2-4 dB; boosts wide and 1-2 dB
- **Rule, zone by zone:**
  - 50-200 Hz: if a room resonance rings, make 1-2 narrow (high-Q) cuts of 3-4 dB. A 10-12 dB cut sounds "thin and
    hollow". A wide +1-2 dB boost at 100-200 Hz adds warmth to a thin voice.
  - 200-600 Hz: a 2-3 dB cut near 300 Hz (or wherever it is) for a boxy, nasal or blocked sound.
  - 600 Hz-4 kHz: usually leave it alone; at most a ±0.5-1 dB wide move around 2 kHz.
  - 4-8 kHz: de-ess (C8).
  - Above 8 kHz: leave it ("sounds sizzly and harsh 95% of the time").
  - If you find yourself needing many cuts, the recording itself is the problem.
- **Detect:** Compare the long-term average spectrum (LTAS) of the speech with a reference voice curve of the same type.
  Correct only differences larger than 3 dB, with corrections capped at ±4 dB. A paid audio-repair tool's
  dialogue-matching module is the manual, professional version of this idea.
- **Sources:** a music-mixing video on vocal EQ zones; a music producer's vocal-mixing video (cut below 100 Hz, small
  boost at 100-200 Hz, small cut at 300 Hz-1 kHz, small boost at 2-4 kHz); a Resolve editor's video (find harsh bands
  with a narrow Q, then cut about 6 dB; Fairlight EQ presets "Dialogue Male/Female" as starting points, saved per mic);
  a microphone maker's guide (vowels 350 Hz-2 kHz, consonants 1.5-4 kHz). Confidence: widely agreed. The automatic
  matching is my synthesis.

### D2. Compressor: ratio 2-4:1, attack 5-20 ms, release 60-150 ms, 3-6 dB of gain reduction, with the threshold relative to the voice's level
- **Rule:** Bring the voice to a set loudness first, for example a fixed gain to -20 LUFS integrated. Then compress
  at 2.5-3:1, with a 5-10 ms attack (very fast attacks dull consonants), a 80-150 ms release (attack plus release
  should be over 30 ms), and a soft knee. Set the threshold so speech peaks get 3-6 dB of gain reduction, and never
  more than about 6 dB.
- **Detect:** Compare short-term loudness (`ebur128`) before and after. The 95th percentile should drop by 3-6 dB
  more than the median does.
- **EditKaro:** The settings are fine (`threshold=-20dB:ratio=2.5:attack=8:release=120`), but the threshold is
  absolute and the input level is not set first. A quiet phone file at -30 LUFS gets almost no compression; a hot
  lav file gets 10 dB or more. Add `volume=<-20 - measured_I>dB` before the compressor.
- **Sources:** the audio-repair maker's mixing-for-video series, part 4 ("no more than -6 dB of compression"; clip gain
  to lift line endings); a microphone maker's guide (2:1-4:1, fast attack, soft knee); a pro audio editor's reference
  (attack plus release under 30 ms gives artefacts); a video-industry magazine (2:1 starting point); a music producer's
  video, a Resolve editor's video and a creator's video on voice and music levels (reduce the peaks, then add makeup
  gain). Confidence: widely agreed.

### D3. Phone and lav mics: no treble boosts on denoised phone audio; cut chest resonance on lavs
- **Rule:**
  - Phone built-in mic: the phone has already processed the sound (automatic gain, noise suppression), and the hiss
    and artefacts sit high. Do not boost above 6-8 kHz. If it sounds boxy, cut 2-3 dB at 300-500 Hz.
  - Chest-worn lav: cut 2-4 dB around 700-800 Hz for chest resonance (a lavalier-mic maker suggests 800 Hz). Add a
    high-shelf boost of +2-3 dB at 4-8 kHz only if the mic has no built-in presence boost (many lavs boost 4-6 kHz by
    about 5 dB already). Watch for clothing rustle (broadband bursts) and cut it out or lower it.
  - Close directional mic: the proximity effect boosts the bass; use a 100-200 Hz low-shelf cut of 2-4 dB rather
    than raising the high-pass filter.
- **Sources:** a lavalier-mic maker's data sheet ("attenuate at 800 Hz" when the mic is on the chest); the same maker's
  data sheet for another lav mic (4-6 kHz boost of about 5 dB); a music-mixing video on vocal EQ zones (boosting the top
  end sounds sizzly); Android AOSP (the camcorder path applies automatic gain control). Confidence: one source each for
  the lav numbers.

### D4. Levelling: work on phrases, not syllables, and never lift the pauses
- **Rule:** Before or instead of heavy compression, level whole phrases: aim for each sentence within about ±2-3 dB
  of the target. In ffmpeg, either:
  - use `dynaudnorm=f=500:g=31:m=3:t=<noise floor + 10 dB, linear>`: `m=3` allows at most about +9.5 dB, and `t`
    stops gain being added to frames below the threshold, which is where noise is; or
  - use `speechnorm=e=3:r=0.00001:l=1` (the documentation calls this "weak and slow").

  In Resolve (free, according to one source), the Fairlight Dialogue Leveler: switch off "Lift Soft Dialogue" if it
  lifts breaths. The best method is clip-gain automation from the transcript: compute each phrase's loudness and set
  a gain per phrase.
- **What makes it worse:** Levellers with no threshold lift the noise in the pauses, which sounds like breathing
  background noise. Phone automatic gain control already does some of this (rule P3).
- **Sources:** ffmpeg docs (`dynaudnorm` threshold "useful if digital noise is not wanted to be amplified"; `speechnorm`
  examples); the paid audio-repair tool's leveler docs (higher responsiveness levels phrases, not syllables); a Resolve
  fan site (Dialogue Leveler controls); the audio-repair maker's mixing-for-video series, part 4 (use clip gain).
  Confidence: widely agreed on phrase-level levelling; the settings are my synthesis.

---

## E. Cuts, room tone, breaths

### E1. Every cut gets an overlapping crossfade: 5-20 ms in a pause, 40-80 ms where the background changes, never a dip to silence
- **Rule:** Cut in the silence between words, ideally at zero crossings, and overlap the two pieces with an
  equal-power crossfade:
  - same take, pause to pause: 5-20 ms;
  - a different take or different background noise: 40-80 ms, with the crossfade lying entirely in room tone;
  - for tone blending, a 6-8 frame crossfade (200-270 ms at 30 fps) centred on the cut, but only when it sits in
    room tone, never across words.

  More than about 50 ms *across words* smears them. Two-frame fades (about 66 ms) are the usual NLE fix for pops on
  vlog jump cuts.
- **Why:** A join with no fade clicks. A fade-out followed by a fade-in dips the background to silence, which is heard
  as a gap in the noise.
- **EditKaro:** `join_fade` gives 10/30, 30/50 or 60/80 ms fades that **do not overlap**, so each join briefly goes
  silent. Change to overlapping fades. EditKaro already keeps air from the original pause around each cut, so the
  overlap can come from that air.
- **Sources:** a trailer editor's video on fixing audio pops at jump cuts (two-frame transitions); a video on dialogue
  editing mistakes (6-8 frame centred crossfade); search-collected guides (a video-editing tool's, an effects-software
  maker's and a video-making site's: 2-10 ms at dialogue edits, 20-100 ms to blend room tone, beyond 50 ms blurs).
  Confidence: widely agreed on crossfading; the exact lengths vary between sources.

### E2. Never leave digital silence; fill gaps with room tone from the same take
- **Rule:** Wherever a pause is shortened or replaced, or a sound is removed, fill it with that take's own room tone.
  Take pieces of at least 0.5-1 s from pauses near the same spot; pieces under about 10 frames sound looped. Join
  them with crossfades. Denoise the room tone the same way as the speech. Do not lay continuous room tone *under*
  speech that already has its own background; that doubles the noise.
- **Why:** If the background drops in and out with the dialogue, every edit is audible.
- **Sources:** a video-collaboration site's room-tone guide (handles, splicing, pieces under 10 frames are a problem,
  covering breaths and rustles); a video-making site (record room tone; fades at region edges); search-collected
  crossfade guides (watch for doubling). Confidence: widely agreed.

### E3. Keep pitch and breathing natural across cuts
- **Rule:** Prefer cuts where the sentence before the cut ends with a falling, finished pitch. Avoid joining a
  phrase that ends on a rising pitch to a phrase that starts low and quiet. Keep some breaths (E4). Check each
  joined passage by listening with the picture off.
- **Detect:** Compare the F0 and loudness 300 ms before and 300 ms after each join. A jump of more than about 4
  semitones in median F0, or more than 6 LU in loudness, marks a doubtful join to rank lower or give a longer
  crossfade.
- **Why:** Viewers feel a broken speech melody before they understand why. Edits that are correct in meaning but
  not in tone sound "constructed".
- **Sources:** a video on dialogue editing mistakes. Confidence: one source; the thresholds are my synthesis.

### E4. Breaths: lower them by 6-12 dB rather than deleting them all
- **Rule:** Find breaths: noise-like segments of 150-600 ms just before a speech onset, 15-30 dB below the speech.
  Lower them by 6-12 dB. Remove a breath fully only when it is loud or gasping, or when it sits right at a cut. Keep
  the pause length natural unless the edit style is deliberately tight. Removing every breath makes speech sound
  machine-made, and "the viewer stops breathing with the speaker".
- **Sources:** an online loudness service's breath reduction (in 3 dB steps; 12 dB "medium" sounds natural, full removal
  gives unnatural pauses); the paid audio-repair tool's breath-control docs ("Target" mode reduces only loud breaths and
  sounds more natural); a music-software maker's forum (-10 dB); a video on dialogue editing mistakes. Confidence:
  widely agreed (a range of about 6-12 dB).

---

## F. Phone audio, external mics, sync

### P1. Sync an external mic by cross-correlation, and correct its drift
- **Rule:**
  1. Band-pass both tracks (camera or phone, and the mic) to 100 Hz-4 kHz.
  2. Cross-correlate their envelopes at about 1 kHz to find the rough offset (search ±10 s).
  3. Refine to the sample at 48 kHz within ±5 ms.
  4. Do this in the first 60 s and the last 60 s.
  5. Drift = (offset at end − offset at start) ÷ elapsed time. If the total drift is more than about 20 ms, resample
     the mic: `asetrate=48000*(1+d),aresample=48000` (choose the sign of `d` from the measurement), then check the
     middle of the recording.
- **Why:** Separate devices run on separate clocks. A measured 33 ppm error drifts 15 ms in about 7.5 minutes, so
  about 60 ms in 30 minutes. Viewers notice sound that *leads* the picture by about +45 ms and sound that lags by
  about -125 ms (ITU-R BT.1359). When unsure, let the sound be slightly late rather than early.
- **Sources:** a hobby-electronics site (measured 7 ppm and 33 ppm); a GitHub discussion of a camera-sync project
  (chunked cross-correlation fails over an hour because of drift, which is linear); a video-software forum (split long
  takes); ITU-R BT.1359-1 thresholds (via search summary). Confidence: widely agreed.

### P2. Use the lav as the main track and the phone as backup; patch lav dropouts from the phone
- **Rule:** After syncing, use the external mic for speech. Find wireless dropouts and glitches: moments inside
  speech where the lav goes silent or drops by more than 20 dB for under 500 ms while the phone track still has
  speech. Patch those moments from the phone track, EQ-matched (LTAS difference), with crossfades.
- **Sources:** My synthesis. A Resolve editor's video (an external mic is much better than the camera mic). Confidence:
  my synthesis.

### P3. Expect phone processing: automatic gain, wind suppression, "Audio Mix"
- **Rule:**
  - On Android, the camcorder audio source applies **automatic gain control tuned for far-talk**, and a noise
    suppressor tuned for wind. Only the "UNPROCESSED" source is guaranteed free of automatic gain control, and
    camera apps rarely use it.
  - iPhones reduce wind noise by default. iPhone 16 and later offer "Audio Mix" (Standard, In-frame, Studio,
    Cinematic), but not when an external mic was used.
  - Telltale of automatic gain control: the noise floor *rises* through each pause, gaining a few dB per second
    after speech stops, and drops when speech returns. Detect it by fitting a slope to the noise level inside long
    gaps. A slope above about +3 dB/s means automatic gain control is at work.
  - Fix: a gentle expander in the gaps (C10) or room tone in long gaps (E2). Do **not** add an upward leveller on
    top.
  - Advice to give creators: an app with manual gain (Blackmagic Camera sets gain for compatible external sources),
    an external mic, and speech averaging around -12 dBFS with peaks below -6 dBFS.
- **Sources:** Android AOSP "Implement pre-processing" and the MediaRecorder.AudioSource reference; Android CDD 5.11
  (unprocessed means no automatic gain control or high-pass filter); tech news sites on iPhone Audio Mix and wind
  reduction; Blackmagic Camera tech specs; a creator's video on voice and music levels (about -12 dB average when
  recording). Confidence: official documentation for Android; secondary coverage for iPhones.

### P4. Free DaVinci Resolve on Linux does not decode AAC: always give it WAV
- **Rule:** Give Resolve the audio as PCM WAV, 48 kHz, preferably 24-bit, never AAC inside MP4. Phone MP4s carry
  AAC, so they import silent on Linux.
- **EditKaro:** `export.py` already writes `pcm_s16le` at 48 kHz. Consider `pcm_s24le` if the user will process
  further in Fairlight; it gives more headroom for gain changes.
- **Sources:** Blackmagic forum threads (on Resolve Studio 18 on Linux with MPEG-4 AAC and no sound; on a Linux workflow
  for Android recorded videos), a Linux distribution forum, a video-production site. Confidence: widely agreed. Whether
  Studio is affected is disputed, but it does not matter for the free version.

---

## G. Loudness

### L1. YouTube: -14 LUFS integrated, true peak -1 dBTP or lower; quieter videos are *not* turned up
- **Rule:** Deliver the final mix at -14 LUFS integrated (±1), with true peak at or below -1 dBTP measured *after*
  AAC encoding; -1.5 to -2 dBTP gives safety margin. YouTube turns loud videos down to its reference but does not
  turn quiet ones up, so a -20 LUFS upload simply plays quieter than other videos. Separately, YouTube's mobile app
  turns on "stable volume" by default, which evens loud and quiet parts within non-music videos, so a very dynamic
  mix gets squashed anyway.
- **Check:** Use "Stats for nerds" in the player: Volume / Normalized shows "content loudness"; a positive value
  means YouTube turns the video down.
- **EditKaro:** The -14 target and the true-peak check after encoding are right (`MAX_TP -1`, `TP -1.5`).
- **Sources:** a video-production site's YouTube loudness guide and "Stats for nerds" (reference -14; "YouTube doesn't
  turn up quieter videos"); YouTube Help 14106294 (stable volume on by default, off for music); a video-collaboration
  site's loudness guide; a loudness-meter maker, via search (-14 LUFS and -1 dBTP rule of thumb); an editor's video on
  audio levels (aim about 1 LU under -14). Confidence: widely agreed. YouTube itself publishes no official LUFS figure.

### L2. Measure, then apply one fixed gain (two-pass loudnorm, linear), on the final mix
- **Rule:**
  1. Pass 1: `loudnorm=I=-14:TP=-1.5:LRA=7:print_format=json` on the **full mix** (voice, music and effects).
  2. Pass 2: the same, plus `measured_I`, `measured_TP`, `measured_LRA`, `measured_thresh`, `offset` and
     `linear=true`.
  3. Check that the JSON says `"normalization_type" : "linear"`. Then add `aresample=48000`: in dynamic mode
     loudnorm upsamples to 192 kHz, so always set the output rate.
- **Gotcha (tested):** Linear mode reverts to dynamic when the gain would push the true peak over the target. With
  -14/-1.5, the mix's peak-to-loudness ratio (true peak minus integrated loudness) must be 12.5 dB or less. My test
  file with spikes went "dynamic" on pass 2. So control peaks first (D2 compressor plus a peak limiter before
  measuring), or skip loudnorm and do `volume=<target - measured I>dB` followed by a limiter (L3).
- **EditKaro:** It uses **single-pass loudnorm on the voice alone**, which is always dynamic mode: a 3-second
  automatic gain that rides levels, lifts quiet passages and noise, and ignores the music and effects added later.
  Change to measure-then-gain on the final mix.
- **Sources:** ffmpeg loudnorm docs (dynamic vs linear; the conditions that make it revert; 192 kHz); my ffmpeg 7.1.5
  tests (single pass: dynamic; two pass: linear; spiky file: dynamic). Confidence: official documentation, plus my
  test.

### L3. True-peak limiter last, at most about 2 dB of gain reduction, measured again after encoding
- **Rule:** Put a limiter last with its ceiling at -1.5 dBFS, a 5 ms attack and a 50-100 ms release. If it reduces
  more than about 2 dB, the mix is too loud or too spiky; fix that earlier, in D2. `alimiter` limits sample peaks,
  not true peaks, so always measure again with `ebur128=peak=true` after limiting and after AAC encoding.
  - In my test, `alimiter` with `limit=-1.5 dB` actually landed at -2.4 dBTP on noise bursts. Running it at 192 kHz
    made no difference there.
  - AAC encoding can add 1-3 dB of peak.
- **EditKaro:** It already re-measures after encoding and lowers the limiter. Keep that.
- **Sources:** the audio-repair maker's mixing-for-video series, part 4 ("no more than -2 dB or so of gain reduction" on
  bus limiters); an editor's video on audio levels (limiter at -1 dB on the master); ffmpeg `alimiter` docs; my test.
  Confidence: widely agreed.

### L4. A mono voice measures 3 LU quieter than the same voice on both stereo channels
- **Rule:** Measure loudness on the file exactly as it will be delivered (stereo). If you measure a mono voice WAV,
  use `loudnorm` with `dual_mono=true`, or upmix it first; otherwise the targets are off by 3 LU. Never compare
  measurements from the 16 kHz analysis WAVs with delivery targets.
- **Sources:** ffmpeg loudnorm docs (`dual_mono`); a loudness-targets site's LUFS table (mono -19 matches stereo -16).
  Confidence: official documentation.

### L5. Other platforms, briefly
- **Rule:**
  - Instagram Reels, Facebook, TikTok: no published target. -14 LUFS and -1 dBTP is the common safe choice.
  - Spotify: -14 LUFS (-2 dBTP if louder than -14).
  - Apple Podcasts: -16 LUFS ±1, -1 dBTP. Use this for any "podcast audio" export.
  - AES TD1008 for speech streams: -18 LUFS.
  - EBU R128 broadcast: -23 LUFS, -1 dBTP.
  - Netflix: -27 LKFS dialogue-gated, -2 dBTP.
- **Sources:** a loudness-targets site's per-platform LUFS table for 2026 (gives the official or estimated status of
  each); a pro-audio news site and a broadcast-audio maker, via search (TD1008 at -18 for speech); the audio-repair
  maker's mixing-for-video series, part 4 (VOD streaming -15 to -18 LKFS; the author delivers -16 LKFS stereo by
  default). Confidence: official for Spotify, Apple Podcasts, EBU and Netflix; estimated for the social platforms.

---

## H. Music under dialogue

### M1. Music level: 15-20 LU under the voice during speech, about 6-10 LU under in pauses, 0-4 LU under when alone
- **Rule (in loudness terms, voice at -14 LUFS):**
  - Under speech: music short-term loudness at about -29 to -34 LUFS, that is 15-20 LU below the voice. Never less
    than 12 LU below.
  - For accessibility, and for fast Hinglish speech on phone speakers: 20 dB below.
  - In pauses of 2 s or more: let the music come up to about -20 to -24 LUFS.
  - Music-only stretches (intro, montage, outro): about -14 to -18 LUFS, close to the voice level.
- **What the sources say, translated:** An editor's video on audio levels: dialogue peaks at about -10 dBFS, music under
  dialogue at -20 to -30 (sometimes -15 to -20), music alone at about -10. A Resolve editor's video: music starts at
  -15, then -24 under dialogue. A creator's video on voice and music levels: voice peaks at about -5, music at about
  -25. A video-software community user: about 12 dB under the voice. A sound-effects shop: -18 to -25 dB. WCAG G56:
  speech at least 20 dB above the background.
- **EditKaro:** The bed is at -21 LUFS before ducking, and the sidechain then removes roughly 6-9 dB while speech is
  loud. That lands at about 13-16 LU under, which is in range, but how deep it ducks depends on how loud the key
  signal is (see M2).
- **Sources:** an editor's video on audio levels; a Resolve editor's video; a creator's video on voice and music levels;
  W3C WCAG Technique G56; search-collected (a video-software community, a sound-effects shop, a phone video-editing app,
  a 6-12 dB duck). Confidence: widely agreed on a 12-20 dB gap. The LUFS translation is my synthesis.

### M2. Ducking: from the word timings, with look-ahead, a fast dip, a slow rise, and holding through short gaps
- **Rule:** Build the music gain envelope from the transcript:
  - Start lowering the music 150-300 ms **before** each speech phrase, so it is fully down at the first syllable.
  - Duck by 10-15 dB.
  - Stay down through gaps shorter than about 1.5-2 s.
  - After a phrase ends, wait about 0.5 s, then come back up over 0.8-1.5 s.

  A trailer editor's video on mixing dialogue and music: "at the beginning of the dialogue I typically add very
  short fades and at the end longer ones."
  Apply the envelope with `volume=...:eval=frame` expressions, or in numpy. Export the same envelope to Resolve as
  volume keyframes, or keep the separate "dry" music file, as EditKaro already does, so the user can redo it by
  hand.
- **Why:** A per-syllable sidechain compressor (40 ms attack, 400 ms release) has no look-ahead, so the first
  syllable is masked. It also comes back up in every gap, which pumps the music between words. Its depth depends on
  how loud the key voice is: if the key is the voice *before* loudness normalisation, a quiet phone recording
  barely ducks the music at all.
- **If you keep the sidechain:** Key it from the normalised voice, use `attack=20..50:release=600..1000`, and
  delay the music bus by about 100 ms relative to the key (`adelay`) to get look-ahead.
- **Sources:** a trailer editor's video on mixing dialogue and music; an editor's video on audio levels ("music swells
  when I'm not talking"); a Fairlight tutorial video (Fairlight sidechain ducking); the audio-repair maker's
  mixing-for-video series, part 4 (sidechain compressor on the music submaster); a music library's guide (pauses let the
  music "step forward"). Confidence: widely agreed on ducking and on letting music swell in pauses; the timings are my
  synthesis.

### M3. Make space in the music's frequencies, not just its level
- **Rule:** While speech plays, cut a wide 3-6 dB dip in the music at about 1-4 kHz (sources give 800 Hz-2.5 kHz, 1-4
  kHz and 2.5-5 kHz). Ideally key it from the voice: the audio-repair maker's series uses a multiband compressor on
  1.5-4 kHz keyed from the dialogue. A static version in ffmpeg: `equalizer=f=2000:t=q:w=0.7:g=-5`. Optional extras:
  - a gentle low-pass filter on the music (sounds "in another room");
  - cuts at 7 kHz and 4 kHz to take the edge off drums (a Fairlight tutorial video);
  - mild stereo widening so the voice sits alone in the centre (the same editor's video on blending
    dialogue and music). Check that the mono sum loses less than 1-2 dB, because phone speakers are often mono.
- **Sources:** the audio-repair maker's mixing-for-video series, part 4 (1-4 kHz dip; keyed multiband compressor at
  1.5-4 kHz); the same editor's video on blending dialogue and music (800-2500 Hz dip, low-pass, stereo width); a
  Resolve editor's video (about 1 kHz dip of 6-7 dB); a Fairlight tutorial video (cut above 7 kHz, dip at 4 kHz and 1
  kHz); a live-sound magazine, via search (2.5-5 kHz, 2-4 dB). Confidence: widely agreed on the idea; the band varies by
  source.

### M4. Choose music that does not fight the voice: no lyrics, steady dynamics, sparse midrange
- **Rule:** Under speech, use only instrumental tracks. Lyrics hurt understanding of the spoken words regardless of
  how complex the music is. Avoid lead instruments in the voice's range: alto sax, flute, solo violin and lead
  guitar clash with female voices; acoustic guitar and tenor sax clash with male voices. Avoid tracks with big
  builds and drops. Change tracks rather than looping one for more than 30-60 s.
- **Detect:**
  - Reject tracks where a singing or vocal detector fires; EditKaro already runs YAMNet, which has "Singing" and
    "Speech" classes.
  - Reject tracks whose 1-4 kHz energy share is high.
  - Reject beds whose loudness range is above about 8 LU.
  - Prefer tracks that offer stems, so a lead melody can be muted under speech.
- **Sources:** a music library's guide to choosing music for voiceover-heavy video (softer instrumentation, room in the
  midrange, no constant builds, audition with the dialogue); a live-sound magazine, via search (lyrics always fight
  dialogue; instrument clashes by voice type); a research paper, via search (lyrics hurt word recognition); a
  video-editing tool's guide to sound design for YouTube videos (change the song after looping 30 s to 1 min; avoid
  dense tracks; use stems). Confidence: widely agreed.

### M5. Use music to mark structure: change or lift it at section changes, crossfade 1-2 s, end on the phrase
- **Rule:** Change track or mood, or drop out and bring back an instrument, at topic or section changes. Crossfade
  between tracks over 1-2 s, in a pause. Fade music out at the end over 1-2 s. Do not let a new track's entry land
  on a key line.
- **EditKaro:** It already crossfades over 2 s between sections (`MUSIC_XFADE`), never repeats a track, and fades
  out at the end. Good.
- **Sources:** a video-editing tool's guide (change songs to mark sections; small instrument drops); a Resolve editor's
  video (a cut plus a crossfade from intro to talking); search-collected (1-2 s for music transitions). Confidence:
  widely agreed.

---

## I. Sound effects

### S1. Set effect levels by loudness relative to the voice, not by peak
- **Rule:** Measure each effect's maximum momentary loudness (400 ms) and place it relative to the voice's
  momentary loudness:
  - impacts and accent hits: 4-8 LU below the voice;
  - whooshes and transitions: 8-14 LU below;
  - background textures: 15-25 LU below.

  Effects should never be louder than the dialogue unless the moment is meant to be, such as a deliberate hit in a
  pause.
- **Why:** Peak normalisation treats a 5 ms click and a 1 s whoosh as equals, but they sound very different in
  loudness. Sources give a wide range for effects (-2 to -30 dBFS, or -12 to -18 dB) precisely because they think in
  peaks.
- **EditKaro:** `GAIN` sets peak-normalised levels from -11 to -18 dB. Switch to loudness-based levels, and keep the
  per-category offsets.
- **Sources:** an editor's video on audio levels (effects -2 to -30 dBFS against dialogue at -10, and not competing with
  dialogue); a sound-effects shop, via search (-12 to -18 dB, not louder than dialogue); my synthesis for the LU
  numbers. Confidence: widely agreed that effects stay under the dialogue; the numbers are my synthesis.

### S2. Timing: on the frame, with whoosh peaks at the cut, risers ending on the hit, impacts on the visual frame
- **Rule:**
  - Line up an impact's onset with the exact frame of the visual event.
  - Place a whoosh so its loudest point sits on the cut, which means it starts before the cut; match its length to
    the move.
  - End a riser exactly on the hit or reveal.
  - Leading the picture by 0-1 frame (10-20 ms) feels snappy. Do not lead by more than about 40 ms; sound that
    leads is noticed at +45 ms.
- **Sources:** Vendor blogs, via search (start the whoosh 10-20 ms before the move; match the length to the
  transition; nudge a frame or two); ITU-R BT.1359 (audio-leading threshold). Confidence: one source for the 10-20 ms
  lead; widely agreed on "on the frame".
- **1.7.0 (13 Dec 2026):** the sound tool of a second AI-editing guide puts a hit about 80 ms (2 frames) before the
  picture changes and starts a whoosh 0.2-0.6 s before it. Practitioner guides agree that a hair early reads better
  than late (nudge a cue one or two frames earlier when it feels wrong); a film-studies paper puts the point where
  viewers notice a mismatch at about 3 frames, 0.1 s. EditKaro's timing sits inside both: a sound starts on its
  word, at most 0.1 s early (ClipKaro's timing, the owner's choice); a whoosh peaks 0.15 s before its word.

### S3. Fewer effects, with a reason for each; never on top of a key word or punchline
- **Rule:**
  - Set a density budget: for example, at most one effect per 10-15 s on average, with busier and quieter stretches
    for contrast. Do not put a whoosh on every cut or zoom.
  - Avoid cartoony effects in serious or informative talk.
  - If an effect overlaps a word, move it into the nearest gap, or duck the effect by 6 dB under the word.
  - Never place one on a punchline or key word.
  - Drop any effect whose purpose cannot be stated.
- **Why:** Repeated whooshes "after ten minutes have no impact left", and cartoony sounds "draw too much attention to
  themselves". A sound effect over a joke kills it.
- **EditKaro:** `SFX_MIN_GAP` of 0.5 s is a spacing rule, not a density budget. Add a per-minute budget and a check
  that no effect overlaps a word. **Done in 1.7.0:** at most 3 a minute across the video (settings `sounds_per_min`;
  the second guide's study of 39 motion videos found a median of 2.5 a minute) and never more than 5 in one minute;
  routine whooshes are left out first, a button's clicks count once, a song played whole not at all; more of
  Claude's own sounds is a `polish --check` PROBLEM. Effects overlapping a word were already ducked 6 dB (0.6.0).
- **Sources:** a video-editing tool's guide (cartoony sounds draw attention; sound design is mostly subtraction);
  search-collected YouTube sound-design guide (overused whooshes; contrast; remove unexplained sounds); the audio-repair
  maker's article on sound mixing in film (the sound team of a TV comedy kept effects off the jokes). Confidence: widely
  agreed; the budget number is my synthesis.

### S4. Drop then hit: a short silence before the biggest reveal (1.7.0)
- **Rule:** before a real reveal, stop the music for about 0.15-0.5 s, then land the hit in the silence. Once or
  twice a video. No other sound in the gap.
- **Why:** the ear judges a sound against what came just before it, so a hit after near-silence lands harder than a
  louder one in a full mix; trailers use the same gap before their main hits, and games pull the background back
  during a wind-up so the strike lands on a calm backdrop. Used everywhere, it becomes a pattern and stops working.
- **EditKaro:** an sfx with `"drop": true` (0.3 s) or the seconds (0.15-0.5): the music bed is faded out in 40 ms at
  the start of the gap and comes back with the hit in 10 ms, written into `polish/music/bed.wav` (so Resolve has it);
  a routine whoosh ringing into the gap is left out; `--check` notes more than 2. No music there: only the hit.
- **Sources:** an impact-design tool's review (a "gap" control adds dramatic silence before the hit, common in
  trailers); a sound-design blog on silence (a mid-level sound after near-silence lands harder); a games article (the
  background pulled back during a wind-up). The guide gives 0.15-0.5 s; no source gives a standard length.
  Confidence: widely used; the length is a starting point.

### S5. A sound heard again is played slightly differently (1.7.0)
- **Rule:** when the same file plays more than once in a video, vary it a little each time: pitch about half a
  semitone to a semitone up or down, level 0.5-1.5 dB lower.
- **Why:** an identical sound repeated is heard as a copy (the "machine gun" effect in games); small changes make
  it feel natural. Game engines randomise exactly these two: pitch (a float range such as 0.95-1.05 for a gunshot)
  and volume (a dB window).
- **EditKaro:** the first use as it is; the next ones play at 1.03, 0.97, 1.045, 0.955 times the speed (about +50,
  -50, +75, -80 cents) and 1, 0.5, 1.5, 0.5 dB quieter, never louder, so the peak limit stays (settings
  `vary_repeats`; a song played whole is never varied). Built into each sound's file, so Resolve gets it.
- **Sources:** Godot's sound randomiser docs (pitch range and a volume offset in dB); a games developer thread
  (0.95-1.05 for a gunshot; use a float, not whole numbers); the Web Audio book (detune in cents). Confidence: the
  practice is standard in games; the ranges are a common starting point.

---

## J. Resolve (free, Linux) vs Studio

### R1. Do the repair work in ffmpeg/Python and give Resolve clean stems; use only free Fairlight tools there
- **Rule:**
  - **Studio only:** Voice Isolation, Dialogue Separator, Music Remixer, and the Ducker FX. In the free version,
    Studio-only effects add a watermark.
  - **Free:** Dialogue Leveler (one source citing the Resolve 21.1 manual says "Free and Studio"). Track EQ and
    Dynamics (compressor, expander or gate, limiter) in the mixer are free.
  - **Probably free, verify on the user's install:** the Fairlight FX De-Esser, De-Hummer and Noise Reduction
    (listed on Blackmagic's Fairlight page without a Studio label; third-party sources disagree about Noise
    Reduction).

  So EditKaro should hand Resolve:
  - stems already cleaned and levelled (a dialogue track, a music track, an effects track, plus the dry music);
  - the ducking as volume keyframes, or as a ducked music file next to the dry one;
  - Fairlight's loudness target set to YouTube -14 (Project Settings > Fairlight).
- **Sources:** Blackmagic Studio page (AI voice isolation, music remixer and dialogue separator under Studio; "more
  Fairlight FX" in Studio); Blackmagic forum (Dialogue Separator, Music Remix and Ducker are Studio-only; the watermark
  rule); a Resolve fan site (Dialogue Leveler free and Studio, from the 21.1 manual); a Fairlight tutorial video
  (YouTube loudness target in Fairlight settings, separate buses); a Resolve editor's video (EQ and dynamics presets
  saved per mic). Confidence: Studio-only status confirmed by Blackmagic for Voice Isolation; one source for Dialogue
  Leveler being free; unresolved for Noise Reduction.

### R2. Lay out the Resolve timeline as dialogue, music and effects tracks, each going to its own bus
- **Rule:** One track per mic or speaker for dialogue, one for music, and effects on their own tracks. Route them to
  Dialogue, Music and Effects buses, which feed the main bus. Clip gain sets each clip's level; faders and buses
  set the mix.
- **Why:** The user can adjust a whole group with one fader. This is the standard way to organise a mix.
- **Sources:** an editor's video on audio levels (separate tracks by mic, speaker and location; faders for mixing); a
  Fairlight tutorial video (buses); the audio-repair maker's mixing-for-video series, parts 2-4 (sub-masters per group).
  Confidence: widely agreed.

---

## K. Final check

### Q1. Automatic QA after encoding: what to measure and the pass marks
- **Rule:** On the final encoded file and its stems, check:
  - integrated loudness -14 ±1 LUFS, and true peak ≤ -1.0 dBTP after encoding;
  - speech loudness range 4-8 LU;
  - no clipped runs (B3);
  - noise floor in the pauses ≤ -55 dBFS, or at least not raised by processing compared with the input;
  - no noise-floor jump larger than 6 dB across any cut;
  - music at least 12 LU below the voice during speech, measured with `ebur128` short-term loudness on the stems
    while the voice is active;
  - no effect overlapping a word marked as key;
  - mono sum within 1-2 dB of the stereo loudness.

  Then listen once on a phone speaker, and once on earphones for clicks.
- **EditKaro:** `qa.py` already checks LUFS and true peak. Add the rest.
- **Sources:** an editor's video on audio levels (trust the meters; test on phone, headphones and monitors); the rules
  above. Confidence: my synthesis of the rules above.

---

## Things I would *not* do automatically
- **Hard gating, or full noise or echo removal.** The artefacts are worse than the noise (C10, A3).
- **Treble "air" boosts on phone audio**, and a master EQ "sweetening" (+highs and lows, under 5 dB) on top of an
  already-processed voice. An editor's video suggests that sweetening; it is fine for a clean mic, risky on denoised
  phone sound.
- **Pitch-shifting the voice down (-30 cents for "oomph").** A Resolve editor's video does this; it changes how the
  creator sounds.
- **Adding reverb or delay to dialogue.** A music producer's vocal tips are for singing, not talking-head
  speech.
- **Upward levellers with no threshold** (`dynaudnorm` defaults: up to +20 dB), on phone audio that already went
  through automatic gain control.

---

## Sources I actually read

Each source other than official documents is described without its name (the owner's rule: no other creators'
names on GitHub).

**Web pages and documents (fetched in full or in large part)**
- ffmpeg filter documentation: https://ffmpeg.org/ffmpeg-filters.html (sections for loudnorm, afftdn, arnndn,
  deesser, agate, speechnorm, dynaudnorm, astats, silencedetect, adynamicequalizer). I also read the local
  `ffmpeg -h filter=...` output for ffmpeg 7.1.5 and ran small tests of loudnorm, afftdn, deesser,
  adynamicequalizer, a crossover de-esser and alimiter.
- An audio-repair tool's guides: six dialogue repair problems; tips for content creators; mixing audio for video,
  part 4 (mixing techniques).
- A mastering engineer's blog: YouTube loudness, and "Stats for nerds".
- A post-production workflow guide: loudness for YouTube, and room tone.
- YouTube Help, stable volume: https://support.google.com/youtube/answer/14106294
- A microphone maker's blog: audio processing and effects for podcasting.
- Blackmagic, DaVinci Resolve Studio page: https://www.blackmagicdesign.com/products/davinciresolve/studio
- A Resolve fan site: Voice Isolation versus Dialogue Leveler.
- W3C WCAG Technique G56: https://www.w3.org/WAI/WCAG21/Techniques/general/G56.html
- An editing tool's blog: sound design for a YouTube video.
- A music library's blog: choosing music for a voiceover-heavy video.
- A software company's article: LUFS targets per platform, 2026.
- Android AOSP, "Implement pre-processing": https://source.android.com/docs/core/audio/implement-pre-processing
- The DeepFilterNet README (an open-source voice cleaner).
- A video-making magazine: hiding audio transitions.

**YouTube tutorials (English subtitles only)**, 10 videos: vocal EQ zones; proper audio levels for video editors, and
blending dialogue and music (two by one editor); better audio in DaVinci Resolve for beginners; mixing dialogue, music
and effects in DaVinci Resolve; making any microphone sound professional; fixing audio pops on jump cuts, and mixing
dialogue and music in offline edits (two by one trailer editor); how loud videos should be (DaVinci Resolve 19); the
biggest dialogue-editing mistake.

**1.7.0 (13 Dec 2026; search-result summaries)**, for S2, S4 and S5: Godot's sound randomiser docs (pitch range,
a volume offset in dB); a games developer thread on pitch variation; the Web Audio book (detune in cents); an
impact-design tool's review (a gap before the hit); a sound-design blog on silence; a games article on heavy hits; a
film-studies abstract (a mismatch noticed at about 3 frames); a practitioner guide to syncing sound effects; a motion
course on sound and rhythm. The second AI-editing guide's sound tool (read earlier that day): the 80 ms hit, the
0.2-0.6 s whoosh, "drop then hit", the 2.5 a minute median of 39 motion videos.

**Known only from search-result summaries (secondary; worth opening before relying on them)**
- An audio-repair tool's documentation for de-hum, de-plosive, de-clip, breath control and dialogue de-reverb.
- An online loudness service's blog (LRA for news and talks; breath reduction amounts).
- A lavalier-mic maker's data sheets (800 Hz chest cut).
- A music app's support page (sibilance bands); an encyclopedia article on the de-esser; a website on the Resolve 21
  De-Esser.
- ITU-R BT.1359-1 (lip-sync thresholds).
- Android MediaRecorder.AudioSource reference and CDD 5.11.
- Blackmagic forum threads (Studio-only FX and watermark; Linux AAC).
- A hardware blog's drift log; a camera-calibration project's discussion page.
- A 2025 journal comparison of speech enhancement; arXiv on DeepFilterNet's dereverberation; arXiv 1803.05058
  (lyrics and speech recognition).
- A free audio editor's notch filter manual and forum (hum harmonics, Q 2-10).
- Gate and expander guides (a music store, an audio magazine, a tutorial site).
- Search-collected level and crossfade figures (editing-software forums and vendors).
