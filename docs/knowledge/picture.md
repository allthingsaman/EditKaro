# Fixing bad picture and basic colour correction: rules for EditKaro

Research notes for an automated editor working on phone footage of a person talking to camera.
The footage comes from Samsung phones (sometimes Samsung Log), and the videos are 16:9 YouTube long-form.
The tools are ffmpeg for the preview and DaVinci Resolve 21 (free version, on Linux) for the timeline.

Each rule has the same parts, in this order:

- **Rule:** what to do.
- **When:** when the rule applies, and when it does not.
- **Why:** the reason, in one line.
- **Detect:** what to measure on the frames.
- **Fix:** the ffmpeg filters and values, and the Resolve settings or a note on doing it by hand.
- **Free Resolve:** what the free version can and cannot do.
- **Source and confidence:** "widely agreed" when several sources agree, "one source" when only one does.

Values marked **(my estimate)** or **(derived)** are mine.
They come from the maths, or from fitting the sources to phone footage.
No source gave those numbers, so tune them on real clips.

I ran every ffmpeg command in this file on ffmpeg 7.1.5, the version on this laptop.
I tested them on synthetic clips, not on real footage.
DaVinci Resolve **21.2** is installed on this laptop.
Its manual, `/opt/resolve/docs/DaVinci_Resolve_Manual.pdf`, is the source for what is free and what needs Studio.

---

## 0. The most important findings

1. **Python scripting in free Resolve may be gone.**
   The Resolve **21.1** readme says: "We have moved the ability to script in Python to the Studio version"
   and "Advanced scripting now requires DaVinci Resolve Studio."
   The installed version is 21.2.
   So a Python script that sets CDL, LUT or zoom values inside free Resolve may no longer run.
   The fallbacks are in rule I2.
   Test this before you build on it.
   **Conflicting evidence (checked 24 Nov 2026 on the installed 21.2):** the scripting changelog in
   `/opt/resolve/Developer/Scripting/CHANGELOG.md` says for 21.1 "Built-in Python support for script menu and console
   scripts", and its README says the API covers "a common superset of functions for both the Free and Studio
   versions" (only some functions, such as AI ones, need Studio). The installed release notes don't contain the quoted
   sentence. The owner's first click on Workspace > Scripts > EditKaro settles it; a Lua version is the fallback.
2. **The free Resolve cannot remove noise or flicker.**
   These are all Studio-only in the 21.2 manual: Noise Reduction, the Motion Effects palette (temporal and spatial NR), Deflicker, Dehaze, Face Refinement, Sharpen, UltraSharpen, Deband, Super Scale, Smart Reframe, Color Stabilizer, Contrast Pop, Film Grain and Gamut Mapping.
   Do these jobs in ffmpeg, when you write the intermediate file for Resolve.
3. **The free Resolve on Linux cannot read the phone's files.**
   It does not decode H.264 or H.265, and it does not read AAC audio.
   Transcode every phone file to DNxHR HQX 10-bit with PCM audio.
   Do that in one ffmpeg pass that also does the noise reduction, the constant frame rate, and the HDR or Log conversion if needed.
4. **The free Resolve can do these:**
   Color Space Transform (with tone mapping and Samsung Log support since Resolve 20), the stabilizer, the scopes, the HDR palette, Shot Match, Auto Color, the Blur palette (which also sharpens), and CDL and LUT on nodes.
5. **ffmpeg converts colour wrongly on files without colour tags.**
   It then assumes BT.601 colours.
   In my test, the colour 192,64,32 came back as 180,51,33.
   Always tag the input before any RGB filter (rule F5).

---

## How to measure (used by every rule)

- **Convert code values to IRE.**
  - For 8-bit limited range: `IRE = (Y − 16) / 219 × 100`, so 0 IRE = 16, 40 = 104, 50 = 126, 60 = 147, 70 = 169, 90 = 213 and 100 = 235.
  - For 10-bit: `IRE = (Y − 64) / 876 × 100`, so 0 IRE = 64 and 100 IRE = 940.
  - Resolve's "video level" scopes show these legal limits as 64 and 940.
    Source: "How to use resolve SCOPES - In-depth with a Pro Colourist" (Darren Mostyn, IwqucXqb2zY).
- **Use ffmpeg's `signalstats` filter for frame statistics.**
  - It gives YMIN, YLOW (the 10th percentile), YAVG, YHIGH (the 90th percentile), YMAX, U and V statistics, SATAVG, HUEMED and YDIF.
  - The documentation says the values are on a 0–255 scale.
    In my test, a 10-bit file gave values on a 0–1023 scale (YBITDEPTH=10).
    Read YBITDEPTH, or convert to 8-bit first.
  - The 10th and 90th percentiles are not enough to find the black and white points.
    Build your own luma histogram and take the 0.5th, 1st, 99th and 99.5th percentiles.
  - To measure a face, crop first: `crop=w:h:x:y,signalstats,metadata=mode=print:file=-`.
    I tested this command.
- **Which part of the face to measure:**
  Use the middle 50–60 % of the face box from the face detector (cheeks and forehead), and leave out the eyes, hair and background.
  Use the **median**, not the mean, and drop the top 2 % of pixels (shine on the skin).
  Average the result over 5–10 frames spread across the shot.
  **(my estimate)** Larry Jordan's article (citing Van Hurkman) suggests measuring bare skin, not made-up skin.
- **The skin hue angle:**
  Compute it yourself, as `θ = atan2(Cr − mid, Cb − mid)` in degrees, using the BT.709 colour matrix.
  - On this scale, 75 % red sits at about 103°, 75 % yellow at about 175°, and the skin-tone line (the I-line) at about **123°**.
  - signalstats' **HUEMED** uses a different angle.
    I tested it on a pure colour: `HUEMED = 270 − θ` (mod 360).
    So the skin line at 123° shows up as HUEMED ≈ **147**.

---

## A. Judging exposure and colour

### A1. Measure exposure on the face, against a range that suits the skin tone
- **Rule:** Put the face's median luma in these ranges:
  - light skin: about **55–70 IRE**;
  - medium or brown skin (most South Asian faces): about **40–60 IRE**;
  - dark skin: about **25–45 IRE**.
  Call a face **under** when it is more than about 5 IRE below its range, and **over** when it is above about 75–80 IRE.
- **When:** When the face is the subject and the lighting is ordinary.
  Not for a shot that is dark or bright on purpose (a night mood, a silhouette, a stage spotlight).
- **Why:** Viewers judge exposure by the face, and darker skin reflects less light, so one target for every face pushes dark skin too bright.
- **Detect:** The median face luma in IRE, averaged over several frames.
  Estimate the skin tone once per person from the best-lit shot, and keep it fixed for that person.
- **Fix:** See section B (too dark) and section E (too bright).
- **Free Resolve:** The waveform, parade, vectorscope and histogram are all free.
  You can draw your own reference lines on the scope (for example 64 and 940).
- **Sources:**
  - Videomaker, false colour article: white skin at 60–70 IRE, brown skin at 48–52, darker subjects at 40–48, the "flesh line" at 55–60, skin overall anywhere from 42 to 78.
  - Larry Jordan, citing Van Hurkman's *Color Correction Handbook*, which gives luma in percent: Caucasian 45–70, Asian 35–60, Hispanic 30–50, Black 15–35.
  - The ranges above blend these two.
  - **Confidence:** widely agreed that the target depends on the skin. The exact numbers differ by source.

### A2. Keep the picture between legal black and white, with real blacks and real highlights
- **Rule:**
  - Keep the signal inside 0–100 IRE (16–235 in 8-bit, 64–940 in 10-bit).
  - In a normal scene, the darkest 1 % should sit at about **0–5 IRE**, and real highlights (a white shirt, a lamp) at about **85–100 IRE**.
  - If the darkest 1 % is above about **10–12 IRE** while the scene clearly has dark objects, the blacks are "milky".
    Pull them down.
- **When:** In normal scenes.
  Not when the low contrast is on purpose (a hazy or high-key look).
  Not when the scene has nothing dark in it, such as a white wall behind a light shirt.
- **Why:** Raised blacks look washed out and low in contrast, and anything outside legal range gets clipped by YouTube.
  YouTube "converts full color range to limited color range".
- **Detect:**
  - The 1st and 99th percentiles of luma over the whole frame.
  - The share of pixels below 0 IRE or above 100 IRE.
- **Fix:**
  - ffmpeg: a small negative offset or a black-point curve, for example `curves=all='0/0 0.06/0.02 1/1'` **(my estimate)**, or the CDL offset in rule I1.
  - Resolve: Lift or Offset, or Contrast with Pivot.
    Watch the waveform with reference lines at 64 and 940 (Darren Mostyn).
- **Free Resolve:** All free.
- **Sources:**
  - Videomaker: absolute black below 10 %, super-black 0–7 %, absolute white 86–96 %, a typical scene 10–85 IRE.
  - Darren Mostyn (IwqucXqb2zY): legal limits 64 and 940.
  - YouTube upload help (answer 1722171).
  - **Confidence:** widely agreed on the legal range. The 10–12 IRE milky-black threshold is my estimate.

### A3. Measure clipping on the face, not on the background
- **Rule:**
  - Count the face pixels where any RGB channel is at its maximum (≥ 254 in 8-bit full-range RGB), or where luma is at or above 100 IRE.
  - Treat more than about **1–2 %** of the face as visibly blown **(my estimate)**.
  - A blown window or sky behind the speaker is normal.
    Do not count it as a fault.
- **When:** On every shot.
- **Why:** Clipped areas have no detail left to bring back (see E1), so the tool must tell "fix" apart from "accept".
- **Detect:**
  - The share of face pixels that are clipped.
  - Which channel clips first.
    If only one channel is clipped, part of the detail can be rebuilt (E1).
- **Fix:** See section E.
- **Free Resolve:** Scopes are free.
  The **False Color** tool is Studio-only (Resolve 21.2 manual).
- **Sources:**
  - Cullen Kelly, Frame.io Insider, "How to Grade Under- and Over-Exposed Footage": some highlights are "pinned" and "burned into the negative".
  - Videomaker: the clipping zone is 100–108 on a false colour scale.
  - **Confidence:** widely agreed.

### A4. Skin hue sits on the skin-tone line, or slightly toward red, and never toward green
- **Rule:**
  - Aim for a face hue angle of about **123°**.
    Accept roughly **113–132°** **(my estimate)**.
  - More than about 135° looks yellow or green. Less than about 110° looks red or magenta.
  - Saturation can vary a lot between people.
    The hue should not.
- **When:** In neutral or daylight scenes.
  Not when the light is coloured on purpose (stage lights, a sunset mood).
- **Why:**
  - All skin tones share nearly the same hue and differ mainly in brightness and saturation.
  - Faces that lean toward green look ill.
    This is the most common complaint about skin colour.
- **Detect:**
  - θ from the median Cb and Cr of the inner face box (see "How to measure"), or HUEMED ≈ 270 − θ.
  - Face saturation: `hypot(Cb, Cr)`.
- **Fix:**
  - First fix the overall balance on neutral objects (A5, D1).
  - Then nudge the tint or temperature, or use a narrow hue shift on red and yellow.
  - ffmpeg: `huesaturation=hue=-4:colors=r+y:strength=…`. The hue option ranges ±180.
  - Resolve: Hue vs Hue on red and yellow, or Temp and Tint.
    Waqas Qazi recommends Temp and Tint with the node's gamma set to linear.
- **Free Resolve:** The vectorscope's skin-tone indicator, the curves and the qualifiers are free.
  Face Refinement is Studio-only.
- **Sources:**
  - Darren Mostyn (IwqucXqb2zY): "you want to be sitting on that line or slightly … to the right of it … you certainly don't want to be to the left of it … you basically get a green face".
  - Larry Jordan, citing Van Hurkman: every group within ±2° of the line; saturation about 15–40 %.
  - Boris FX documentation (search summary): the line is at 123° and matches the NTSC I-line.
  - **Confidence:** widely agreed. The tolerance band is my estimate.

### A5. Use neutral objects to judge white balance
- **Rule:**
  - Find pixels that should be grey: whites, greys and blacks.
  - Balance them so R, G and B are about equal.
  - Treat a difference of more than about **3–4 %** between channels as a visible cast **(my estimate)**.
  - Indoors under warm light, leave a little warmth rather than making them perfectly neutral.
- **When:** On every shot that has neutral surfaces.
  Not when the "neutral" objects are not really neutral (a cream wall, wooden furniture).
- **Why:** If the whites are neutral, skin falls into place without touching saturation.
  Waqas Qazi: "Always be looking for anchors … blacks and whites, all the neutral colors".
- **Detect:**
  - Take pixels with low chroma (`hypot(Cb, Cr)` below about 6–8 in 8-bit) and luma between 25 and 85 IRE, outside the face box.
  - Compute the mean R, G and B.
  - Also compare the 1st and 99th luma percentiles per channel, the way a parade shows them.
  - Discard the measurement when fewer than about 0.5 % of pixels qualify.
- **Fix:**
  - A per-channel gain (the CDL **slope**), so the neutral pixels come out equal.
  - In gamma-encoded video, a per-channel multiply is still a pure white-balance gain, because (k·x)^γ = k^γ·x^γ **(derived)**.
  - ffmpeg: `colorchannelmixer=rr=a:gg=b:bb=c`, the CDL LUT in rule I1, or `colortemperature=temperature=…:pl=1` for warm-to-cool shifts only.
  - Resolve: the Gain wheel or the CDL slope.
- **Free Resolve:** All free.
  The **A** (Auto Color) button is free, but the manual calls it "somewhat hit-or-miss".
- **Sources:**
  - "Your Skin Tones Look Fake Because You're Making These Mistakes" (Waqas Qazi, 0GZSn6nDlnM).
  - Resolve 21.2 manual, Auto Color section.
  - **Confidence:** widely agreed on the method. The thresholds are my estimates.

### A6. The order of operations
- **Rule:** Do the steps in this order:
  1. Convert the footage: Log or HDR to Rec.709, with Color Space Transform (CST) or a LUT.
  2. Remove noise.
  3. Set exposure.
  4. Set contrast and the black and white points.
  5. Set white balance and colour.
  6. Set saturation.
  7. Make local fixes (skin, sky).
  8. Sharpen and add grain, last.
  Never use saturation to fix a colour problem.
- **When:** Always.
  The only choice is where the noise reduction goes (see C1).
- **Why:**
  - Exposure changes how contrast and colour look.
  - Fixing the cast before saturation avoids pushing a wrong colour harder.
  - Noise reduction before brightening keeps the brightening from making the noise louder.
- **Detect:** Not applicable.
- **Fix:**
  - In ffmpeg, put the filters in that order:
    `tag → (tonemap or Log LUT) → denoise → exposure and contrast → balance → saturation → (sharpen) → output tags`.
  - In Resolve, use one node per step, in series.
    The manual adds: inside a single node, "noise reduction is processed first, followed by color adjustments".
- **Free Resolve:** Nodes are free.
- **Sources:**
  - Cullen Kelly on Frame.io Insider, in both articles listed in the sources: "prioritize exposure before contrast ratio"; his node template is Exposure, Ratio, Balance; his order is set exposure, then contrast and saturation, then local fixes and noise.
  - Waqas Qazi (0xO5-jZWymI): "use your noise reduction before any change".
  - Resolve 16 manual, "Controlling the Order of Operations for Noise Reduction".
  - **Confidence:** widely agreed.

---

## B. Too dark or low light

### B1. Brighten with gain (multiplication), not with lift or offset, on Rec.709 footage
- **Rule:**
  - Raise exposure with a multiplicative gain (the CDL slope, all three channels equal).
  - As a guide, **+1 stop ≈ slope 1.33–1.37** and **+½ stop ≈ slope 1.15–1.17** on gamma-encoded Rec.709 **(derived)**.
    The numbers come from 2^(1/2.4) and 2^0.45.
  - On **Log** footage, before conversion, use **Offset** instead. In Log, offset is exposure.
- **When:** When the face is below its range (A1) and the highlights are not near clipping.
- **Why:**
  - Gain keeps black at black.
  - Lift or offset on Rec.709 raises the blacks too and makes the picture milky.
  - In Log, one stop is a fixed step in code value, which is why colourists use Offset there.
- **Detect:** Face luma is below its target.
  Find the slope s with s × face ≈ the target, and check that s × the 99th percentile stays below about 95–100 IRE.
- **Fix:**
  - ffmpeg: the CDL LUT (I1) with slope s, or `colorlevels=rimax=<1/s>:gimax=<1/s>:bimax=<1/s>` with 1/s worked out as a number, which is the same multiplication.
  - Resolve: the CDL slope, the Gain wheel, or the **HDR palette, Global Exposure** in stops.
  - Waqas pulled "about three stops" of exposure in the HDR palette on RED footage, but that was RAW, not phone footage.
- **Free Resolve:** The Gain wheel, the HDR palette and CDL are free.
  The 21.2 manual does not list the HDR palette as Studio-only, but "HDR tools" for HDR delivery are Studio-only.
- **Sources:**
  - Cullen Kelly on Frame.io (Offset for exposure in a colour-managed or Log workflow).
  - "Your Skin Tones Look Fake Because You're Making These Mistakes" (Waqas Qazi, 0GZSn6nDlnM): "your gain becomes your offset in linear".
  - "This Tool Can Fix ANY Underexposed Shot" (Waqas Qazi, 0xO5-jZWymI).
  - **Confidence:** widely agreed on the method. The slope numbers are derived.

### B2. Brighten the midtones with power (gamma) when the face is dark but the highlights are already fine
- **Rule:** Use a CDL **power** between about **0.8 and 0.9** (Resolve: the Gamma wheel up).
  It lifts the face and the midtones and leaves 0 and 100 IRE where they are **(derived and my estimate)**.
- **When:** In a dark room with a bright window or lamp in shot, where more gain would clip the highlights.
- **Why:** Power keeps both ends of the range fixed, so the highlights do not blow and the blacks do not go grey.
- **Detect:** Face below target, and the 99th percentile already above about 85 IRE.
- **Fix:**
  - ffmpeg: the CDL LUT with power p, or `curves=all='0/0 0.4/0.47 1/1'` for a gentle midtone lift **(my estimate)**.
  - Resolve: the Gamma wheel, the HDR palette's shadow and dark zones, or a custom curve.
- **Free Resolve:** Free.
- **Sources:**
  - The maths: power keeps 0 and 1 fixed.
  - Cullen Kelly on Frame.io: "All images have places they can go and places they really can't go."
  - **Confidence:** the maths is certain. The values are my estimate.

### B3. Know how far a phone shot can be lifted
- **Rule:**
  - On phone 10-bit HEVC, **up to about +1 stop** usually stays clean.
  - **+1.5 to +2 stops** needs noise reduction (section C) and looks a bit soft.
  - Beyond that, accept a darker, moodier result, or flag the shot for a reshoot **(my estimate)**.
  - On 8-bit footage, be more careful, because banding appears sooner.
  - Before choosing, look at the noise floor: push the exposure far up in a test, see where noise and blocking start, then come back.
- **When:** For every dark shot.
- **Why:** Phone files are heavily compressed and already noise-reduced in the phone.
  Lifting them brings up blocky shadows and smeared skin, not real detail.
- **Detect:**
  - Noise in flat shadow areas grows sharply as gain goes up (see C6 to measure it).
  - Use the needed slope as a risk score: more than about 1.6 is high risk.
- **Fix:** Combine a moderate gain with noise reduction, and keep the blacks low (B4).
- **Free Resolve:** Lifting is free.
  Noise reduction is Studio-only, so do it in ffmpeg.
- **Sources:**
  - Cullen Kelly on Frame.io: push Offset to inspect, and look where the noise floor shows (in his example, the subject's beard).
  - Search summaries (MPB, DIYPhotography): 8-bit bands sooner than 10-bit.
  - "Exposing properly at 800 ISO beats underexposing 200 ISO by two stops" (forum, search summary).
  - **Confidence:** no source gives a stop limit for phones. The numbers are my estimate.

### B4. After brightening, put the blacks back down
- **Rule:**
  - After raising exposure, bring the darkest 1 % back to about **2–5 IRE** with contrast, or with a small negative offset (−0.01 to −0.03 in CDL terms) **(my estimate)**.
  - Crushing the bottom 1–2 % a little hides shadow noise, at the cost of some shadow detail.
  - Do not crush so far that hair or a dark shirt becomes a flat black blob.
- **When:** After B1 and B2.
- **Why:** Lifted footage gets grey, noisy blacks.
  A firm black point makes it look intended rather than rescued.
- **Detect:** The 1st percentile of luma, before and after the fix.
- **Fix:**
  - ffmpeg: a black-point curve or a CDL offset.
  - Resolve: Lift, or Contrast and Pivot.
- **Free Resolve:** Free.
- **Sources:**
  - Cullen Kelly on Frame.io: after raising Offset, "soften contrast", add saturation, add light noise reduction.
  - **Confidence:** the black-point practice is widely agreed. The numbers are my estimate.

### B5. Add back a little saturation after a big lift, and only a little
- **Rule:**
  - After lifting a dark shot and softening its contrast, add about **+5–10 %** saturation (CDL saturation 1.05–1.10) to make up for the flatter look **(my estimate)**.
  - Never go past the point where the face saturation exceeds the face saturation in well-lit shots of the same person.
- **When:** Only after big exposure fixes.
  Phone footage is usually already saturated.
- **Why:** Lifting and lowering contrast make colours look washed out.
- **Detect:** Face saturation `hypot(Cb, Cr)` compared with the same person's reference shot.
- **Fix:**
  - ffmpeg: the CDL saturation in the LUT, or `eq=saturation=1.07`.
    eq's saturation does not use exactly the same luma weights as CDL, so prefer the LUT.
  - Resolve: CDL Saturation, or the Sat control in Primaries.
- **Free Resolve:** Free.
- **Sources:**
  - Cullen Kelly on Frame.io: "add saturation to compensate".
  - **Confidence:** one source. The numbers are mine.

### B6. Do the maths in high bit depth, and do not throw away 10-bit
- **Rule:**
  - Grade in 10-bit or float (`format=gbrpf32le`, or keep `yuv420p10le` and `yuv422p10le`).
  - For the final file, either encode **10-bit** (YouTube accepts it) or dither down to 8-bit, for example `zscale=…:d=error_diffusion`.
- **When:** Always.
  It matters most on lifted shadows, smooth walls and skies.
- **Why:** 8-bit has 256 steps per channel and 10-bit has 1024.
  Pushing an 8-bit image makes banding.
- **Detect:** Banding shows in smooth gradients.
  A useful check is the count of distinct luma values in a smooth patch after the grade.
- **Fix:** Keep the whole filter chain in 10-bit or float, and only convert at the encoder.
- **Free Resolve:** Resolve processes internally in 32-bit float.
  The phone file still has to reach it as 10-bit DNxHR (F8).
- **Sources:**
  - Search summaries (MPB, Fstoppers): 8-bit versus 10-bit banding.
  - YouTube HDR help: HDR must be "10 bits or 12 bits".
  - ProVideo Coalition (search summary): "Resolve works in 32bit float".
  - **Confidence:** widely agreed.

---

## C. Noise reduction

### C1. Remove noise before the grade (or at least before sharpening), in its own step
- **Rule:**
  - Denoise the source before you brighten or add contrast.
  - Never sharpen before you denoise.
  - If edges come out too soft, it is also valid to denoise after the grade.
    The Resolve manual says the start of the chain gives a smoother but softer result, and the end gives a less smooth but sharper one.
- **When:** On shots whose measured noise (C6) is above the threshold.
  This is usually any shot you lift by more than about +½ stop, or any shot filmed in low light.
- **Why:** Brightening and contrast amplify noise, and sharpening amplifies it even more.
  Noise also costs bitrate: YouTube says denoising helps when streams look "overly compressed".
- **Detect:** C6.
- **Fix:** In ffmpeg, put the denoiser first in the chain, after tagging and tone mapping.
  For Log footage, denoising before or after the Log LUT both work.
  Test which one keeps more skin texture.
- **Free Resolve:** Noise reduction is **Studio-only** (point 2 of section 0), so do it in ffmpeg.
  Bake it into the DNxHR file you hand to Resolve.
- **Sources:**
  - Waqas Qazi (0xO5-jZWymI): "You want to use your noise reduction before any change … This is only available in the studio version".
  - Resolve 16 manual (both placements).
  - YouTube HDR help.
  - **Confidence:** widely agreed. The placement is a trade-off.

### C2. Use temporal noise reduction first, then spatial
- **Rule:**
  - Use temporal (multi-frame) noise reduction first.
    It cleans the parts of the picture that do not move without softening them.
  - Then add only the spatial noise reduction still needed.
  - A talking head on a tripod is mostly still, so temporal noise reduction is the best fit.
- **When:** Static or slow shots.
  On fast motion, temporal noise reduction ghosts or smears.
  Lower it there, or use spatial only.
- **Why:** The Resolve manual: temporal NR "tends to be better at preserving detail accurately in regions of the image where there's little motion".
- **Detect:**
  - Measure motion with YDIF from signalstats, or with face-box movement.
  - Low YDIF outside the face means you can use more temporal noise reduction.
- **Fix:**
  - `hqdn3d`, with its temporal values above its spatial ones, or `atadenoise` (temporal only, default 9 frames).
  - Then, if needed, a light spatial `nlmeans`.
  - In Resolve Studio's terms: 2–3 frames, motion estimation "Better", motion range "Small" for a tripod shot.
- **Free Resolve:** Studio-only.
- **Sources:**
  - Resolve 16 manual, "Try Applying Temporal NR First, then Applying Spatial NR".
  - "How to Remove Noise in DaVinci Resolve (Free + Studio)" (Victor Melchor, T8dKVuUps24): "I recommend sticking between two and three frames … static tripod shot … small".
  - Waqas Qazi: "about three frames … better".
  - **Confidence:** widely agreed.

### C3. Clean colour noise harder than brightness noise
- **Rule:**
  - Chroma (coloured blotches) can take stronger noise reduction than luma (grain).
  - Keep luma noise reduction light to keep skin texture.
  - Victor Melchor's example settings were temporal luma threshold about 12.8 and chroma about 9.6, and spatial about 28 in "Better" mode.
    These are Studio values; use them only as a feel for proportions.
- **When:** Low-light phone footage.
  It usually shows green and magenta blotches in the shadows.
- **Why:** The eye is less sensitive to colour detail, so removing colour noise costs little.
  The manual: "you may find you can raise the Chroma Threshold higher than the Luma Threshold with less noticeable artifacting".
- **Detect:** The standard deviation of U and V compared with the standard deviation of Y, in flat dark areas (C6).
- **Fix:**
  - `atadenoise=p=6` filters only the U and V planes.
    I tested this: luma came out bit-identical.
  - Or `hqdn3d` with higher chroma values than luma values.
- **Free Resolve:** Studio-only.
- **Sources:**
  - Resolve 16 manual.
  - Victor Melchor (T8dKVuUps24).
  - **Confidence:** widely agreed.

### C4. ffmpeg denoisers and safe starting strengths
- **Rule:** Start light and check on the real output size.
  - **hqdn3d** (fast): defaults are `luma_spatial=4`, `chroma_spatial=3`, `luma_tmp=6` and `chroma_tmp=4.5`.
    - Light: `hqdn3d=2:1.5:3:2.25`.
    - Medium (the defaults): `hqdn3d=4:3:6:4.5`.
    - Above about `6:4.5:9:7` it smears **(my estimate)**.
    - **Gotcha:** a value of **0 means "use the default", not "off"**.
      In my test, `hqdn3d=0:0:0:0` gave the same output as plain `hqdn3d`.
      To turn a part off, use 0.01.
  - **nlmeans** (slow, good on stills): `s` is strength 1–30, default 1; `p` is patch size 7; `r` is search radius 15.
    Start at `s=2–3`, then `r=9` for speed **(my estimate)**.
    One user found that nlmeans made footage at 1080p and above look blockier.
  - **bm3d** (very slow, state of the art): `sigma` default 1.
    Start at a sigma of about 2–5 for 8-bit material **(my estimate)**.
    The FFmpeg wiki's example uses sigma=1.
  - **atadenoise** (temporal): `s=9` frames.
    `p=6` gives chroma only.
- **When:** On every shot that needs noise reduction.
  Pick hqdn3d plus atadenoise for speed, and nlmeans or bm3d for the worst shots.
- **Why:** The FFmpeg wiki gives no official strengths because "quality … is entirely subjective".
  Too much noise reduction makes "plastic" skin.
- **Detect:** C6, before and after.
  Stop raising the strength once flat-area noise falls by about 50–60 % **(my estimate)**, or once the skin's fine-detail energy (high-pass in the face box) drops more than about 25 %.
- **Fix:** As above.
  Run the denoiser on the source resolution, before any downscale.
- **Free Resolve:** Studio-only, hence ffmpeg.
- **Sources:**
  - ffmpeg 7.1.5 man page and `ffmpeg -h filter=…`, which I read locally.
  - FFmpeg-user list (search summary: hqdn3d fast, nlmeans slow, bm3d very slow).
  - Shotcut forum (search summary: nlmeans at 1080p and above).
  - **Confidence:** the defaults are from the documentation. The strengths are my estimates.

### C5. Do not overdo it: blend back, and judge at the viewing size
- **Rule:**
  - If the result looks waxy, reduce the strength, or mix the original back in (Resolve's "NR Blend").
  - In ffmpeg, mix it back with `blend=all_mode=normal:all_opacity=0.3`, or split the output and recombine with `mix`.
  - Judge at the real viewing size, not zoomed in.
- **When:** Always after noise reduction.
- **Why:**
  - The manual: zooming far in "may encourage you to use higher quality settings than are necessary".
  - Waqas Qazi showed Resolve's noise reduction leaving "a little smear effect".
  - Victor Melchor: "drop the noise just a little bit to give it slightly more natural feel".
- **Detect:** Compare the face's high-frequency energy before and after (C4).
- **Fix:** As above.
  Adding fine monochrome grain after noise reduction can hide smearing.
  Waqas Qazi puts grain last ("monochromatic grain is very different than noise").
  Grain costs YouTube bitrate, though, so keep it very low or skip it.
- **Free Resolve:** Film Grain is Studio-only.
  ffmpeg: `noise=alls=2:allf=t` for very light grain **(my estimate)**.
- **Sources:**
  - Resolve 16 manual.
  - Waqas Qazi (0xO5-jZWymI).
  - Victor Melchor (T8dKVuUps24).
  - **Confidence:** widely agreed.

### C6. Measure noise in flat areas
- **Rule:**
  - Estimate noise from the standard deviation of a high-pass (frame minus a blurred copy, or a Laplacian) in **flat areas**: low gradient, outside the face, preferably in the shadows.
  - Also measure frame-to-frame difference in still background areas (YDIF of that crop).
  - Use the speaker's own best-lit shot as the "clean" reference.
    Flag a shot when its noise is above about 1.5–2× that reference **(my estimate)**.
- **When:** On every shot.
- **Why:** Absolute noise numbers depend on the phone's own processing.
  Comparing against the same video is more reliable.
- **Detect:** As above.
  Do it separately for Y, U and V, to tell luma noise from chroma noise.
- **Fix:** Sections C1 to C5.
- **Free Resolve:** Not applicable.
- **Sources:**
  - Resolve 16 manual (noise is most visible in "nonmoving areas").
  - Victor Melchor ("make sure that you have your parade waveform open … to read the noise").
  - The method itself is mine.
  - **Confidence:** the method is mine.

---

## D. White balance, colour casts and skin

### D1. Fix the balance first. Never desaturate to hide a cast.
- **Rule:**
  - Correct a cast with a balance move (gain per channel, or temperature and tint) so the neutral objects come out neutral.
  - Only then judge skin and saturation.
  - Pulling saturation down to hide a cast "strips the life" out of the picture.
- **When:** On every shot with a measurable cast (A5).
- **Why:** Waqas Qazi: "the problem always is start with balance … the reason why the skin tones look … muted and lifeless is because there's more green in our image".
- **Detect:** A5 (the neutral pixels' RGB), plus the face hue angle (A4).
- **Fix:**
  - CDL slope per channel (I1).
  - Resolve: the Gain wheel, or Temp and Tint.
    Waqas does Temp and Tint "only in linear": right-click the node, set Gamma to Linear.
    That only works in Resolve.
    In ffmpeg, the slope approach is the equivalent.
- **Free Resolve:** Free.
- **Sources:**
  - Waqas Qazi (0GZSn6nDlnM).
  - **Confidence:** one source, but it matches general colourist practice.

### D2. Correct only part of the way, and keep the mood of the room
- **Rule:**
  - Remove about **60–80 %** of a measured cast, not all of it **(my estimate)**.
  - Under warm indoor light, a slightly warm white is natural.
- **When:** Indoors under warm light, at golden hour, or in a scene with one dominant light colour.
- **Why:** Neutralising fully makes warm rooms look cold and clinical.
  Waqas Qazi kept "a little bit of tint that you would have indoors", and "a little bit more red … because that's the lighting".
- **Detect:** A5. A warm cast plus a known indoor scene means correct partly.
- **Fix:** Scale the correction gains toward 1.0: `g' = 1 + 0.7·(g − 1)`.
- **Free Resolve:** Free.
- **Sources:**
  - Waqas Qazi (0GZSn6nDlnM).
  - **Confidence:** one source. The percentage is my estimate.

### D3. Fix green and magenta casts on the tint axis
- **Rule:**
  - Fix a green or magenta cast on the tint axis (green against magenta), separately from temperature (blue against orange).
  - LED, fluorescent and some phone processing give green casts.
  - **Samsung Log** has a reported magenta shift when white balance is locked in Pro Video (see F3).
- **When:** When neutral pixels show G above or below the average of R and B, or when the face hue angle is above about 132° (green) or below about 110° (magenta).
- **Why:** These casts make skin look ill and cannot be fixed with temperature alone.
- **Detect:** For the neutral pixels, compute `G − (R + B) / 2`.
  Positive means green and negative means magenta.
- **Fix:**
  - ffmpeg: scale G with `colorchannelmixer=gg=…`, or use the CDL slope on G.
  - Resolve: Tint.
    Waqas Qazi fixed a strongly green Blackmagic shot with tint alone: "just go in our tint … park it somewhere around here".
- **Free Resolve:** Free.
- **Sources:**
  - Waqas Qazi (0GZSn6nDlnM).
  - Darren Mostyn on green faces.
  - "Samsung Log Gets the Pro Treatment in DaVinci Resolve 20" (Epic Tutorials for Mobile Filmmaking, xQq7RYFmKCg).
  - **Confidence:** widely agreed.

### D4. Mixed light (window daylight plus a tungsten lamp): balance for the face, and leave the rest
- **Rule:**
  - Balance the whole picture for the light that falls on the **face** (the key light).
  - Leave the other light's colour in the background (a blue window, an orange lamp). It looks natural.
  - If the two colours fall on different sides of the face, an automated global fix can only meet halfway.
    Fixing it properly needs a window or a qualifier on the face, which means a local edit.
- **When:** When the face's left and right halves have different hue angles (a difference of more than about 8–10° **(my estimate)**), or when the face and the background point in opposite directions.
- **Why:** You cannot neutralise two different light colours with one global correction.
  Skin is what viewers judge.
- **Detect:** Hue angle of the left and right halves of the face box.
  Also compare the face's hue with the neutral pixels in the background.
- **Fix:**
  - Global: balance using face-weighted neutrals and the skin target (A4), instead of background neutrals.
  - Local (Resolve, by hand): a power window or qualifier on the off-colour side, then a small Temp or Gain shift.
  - ffmpeg has no easy local correction.
    Leave it global and flag the shot for a person to check.
- **Free Resolve:** Power windows, qualifiers and tracking are free.
  Magic Mask and Relight are Studio-only.
- **Sources:**
  - Creative COW forum (search summary): an LED that matched tungsten still went "yellow-green" and needed "a lot of secondary correction tools and masks".
  - Common colourist practice (not quoted from a source I read).
  - **Confidence:** the face-first principle is widely agreed. The detection is mine.

### D5. Fix uneven skin colour with a narrow hue move, not with saturation
- **Rule:**
  - When skin shows red patches and yellow areas, pull red slightly toward yellow and yellow slightly toward red.
    This compresses the skin hues together.
  - Use the gamma (midtones) for skin brightness.
- **When:** Blotchy skin, or a shot from a phone with a strong look.
  Only small moves (a few degrees).
- **Why:** It evens the skin without the "fake" look that saturation changes give.
- **Detect:** The spread (standard deviation) of hue angle inside the face box is clearly wider than in the reference shot of the same person.
- **Fix:**
  - ffmpeg: `huesaturation=colors=r:hue=+3` and `huesaturation=colors=y:hue=-3`.
    The options are `hue` ±180, `colors` from r, y, g, c, b, m, a, and `strength` 0–100.
    Check the direction on the vectorscope.
  - Resolve: Hue vs Hue curve (free).
- **Free Resolve:** The curves are free.
  Face Refinement ("Soften and Sharpen Skin" and so on) is Studio-only.
- **Sources:**
  - Waqas Qazi (0GZSn6nDlnM): "hue versus hue is your huge huge friend … we're compressing these discolorations".
  - **Confidence:** one source.

### D6. Leave the phone's saturation alone unless there is a reason
- **Rule:**
  - Default to CDL saturation **1.0**.
  - Allow **0.9–1.1** for routine fixes **(my estimate)**.
  - Lower it only when the face saturation is clearly above the same person's reference shot.
- **When:** Always.
- **Why:** Phone footage is already punchy.
  Waqas Qazi showed global desaturation "stripped the life out", and the boost that follows looks "artificial".
- **Detect:** Face saturation against the reference shot. SATAVG for the whole frame.
- **Fix:** CDL saturation (I1).
- **Free Resolve:** Free.
- **Sources:**
  - Waqas Qazi (0GZSn6nDlnM).
  - Cullen Kelly calls saturation "a distraction" (Frame.io).
  - **Confidence:** widely agreed. The range is my estimate.

---

## E. Too bright, blown highlights and high contrast

### E1. Clipped is gone
- **Rule:**
  - Pixels clipped in all channels have no detail left in a phone file.
    Do not try to bring them back.
  - Only **near-clipped** areas, and areas where **one channel** is clipped, can be partly saved.
  - Rebuilding highlights from the other channels ("Highlight Recovery") is for RAW files only.
- **When:** Always.
- **Why:**
  - Juan Melara: "it's not really recovering highlights, cause if they're blown out, they're gone".
  - Cullen Kelly: "Cranking the Offset isn't going to reveal details that aren't there".
- **Detect:** A3, per channel.
  A pink or magenta tint in the brightest areas means the blue (or the blue and green) channel clipped first.
- **Fix:**
  - Lower the near-clip highlights (E3) and remove colour from them.
  - For a single clipped channel, copying the least-clipped channel into the others in the highlights only is a by-hand trick.
- **Free Resolve:** Highlight Recovery is for RAW only.
  The RGB Mixer and the curves are free.
- **Sources:**
  - Juan Melara, "Recovering highlights with DaVinci Resolve".
  - Cullen Kelly on Frame.io.
  - Blackmagic forum (search summary) on channel copying.
  - **Confidence:** widely agreed.

### E2. Do not darken the whole shot to save a blown window
- **Rule:**
  - Expose for the face (A1), and accept a blown background.
  - If the shot is darkened until the window holds detail, the face goes too dark and the clipped areas turn flat grey.
- **When:** A window or the sky behind the speaker, or a bright lamp in frame.
- **Why:** Cullen Kelly warns that recovering the face can reveal pinned highlights, and that the fix must not be "worse than the problem it solves".
- **Detect:** The background is clipped while the face is inside its range.
  Then take no exposure action on the background.
- **Fix:** At most, soften the edge of the clipped area (E3).
- **Free Resolve:** Not applicable.
- **Sources:**
  - Cullen Kelly on Frame.io.
  - **Confidence:** widely agreed.

### E3. Roll the highlights off softly, and remove colour near the clip point
- **Rule:**
  - Bend the top of the tone curve, so highlights above about **85–90 IRE** compress toward 100 instead of hitting a hard edge **(my estimate)**.
  - Lower saturation in the top few percent of the luma range, so clipped areas fade to white instead of cyan, magenta or yellow.
    Cullen Kelly's Lum vs Sat move: "dip the rightmost point … to about 0.8".
- **When:** On shots with visible clipped areas.
- **Why:** Clipped edges with a hard edge and a colour fringe look like a fault.
  A soft, white rolloff looks like a lens.
- **Detect:** A3 shows clipping, or the 99.5th percentile is above about 97 IRE.
- **Fix:**
  - ffmpeg: a curve with a soft shoulder, for example `curves=all='0/0 0.8/0.78 0.95/0.9 1/0.96'` **(my estimate)**.
  - Remove colour near the clip point with a luma-keyed mix:
    split the stream, make a grey copy (`hue=s=0`), and blend it in where luma is high.
    Or use a 3D LUT that lowers saturation as luma rises (the I1 generator can add this).
  - Resolve: Custom curves with **Soft Clip** (free), the Lum vs Sat curve, and the HDR palette's highlight zones.
    Juan Melara: Log wheels with the High Range lowered to about 0.333, plus a luma-qualified highlight desaturation node.
- **Free Resolve:** Soft Clip, the curves, the Log wheels and the HDR palette are free.
- **Sources:**
  - Cullen Kelly on Frame.io.
  - Juan Melara.
  - PremiumBeat (search summary, soft clipping).
  - **Confidence:** widely agreed on the technique. The curve values are my estimate.

### E4. A hot spot on the face: pull down only the top of the face's range
- **Rule:**
  - When a forehead or cheek reaches 90–100 IRE (overhead light, sun, oily skin), lower only the highlight zone.
  - Bring the hot spot to about **80–85 IRE** for medium skin, while the rest of the face stays put **(my estimate)**.
  - Texture already clipped will not come back (E1).
- **When:** Face luma is in range overall, but its 98th percentile is above about 90 IRE.
- **Why:** A highlight-only move keeps the face bright overall but takes away the "shiny" look.
- **Detect:** The 98th percentile of the face box against its median.
- **Fix:**
  - ffmpeg: a curve with a lowered shoulder (E3).
  - Resolve: the Highlights wheel, the HDR palette's Light or Highlight zone (free), or Gain with a luma qualifier on the face.
- **Free Resolve:** Free.
  Face Refinement's shine removal is Studio-only.
- **Sources:**
  - Juan Melara (highlight wheel and range).
  - **Confidence:** the technique is widely agreed. The numbers are my estimate.

### E5. A high-contrast scene: lift the shadows with gamma, and soften contrast around a higher pivot
- **Rule:**
  - For a backlit speaker or a harsh sun, do these together:
    - raise the midtones and shadows with power or gamma (B2) or the HDR palette's shadow zone;
    - lower contrast and raise the pivot, so the highlights roll off more gently;
    - add back a little saturation.
  - Do not try to make a hard-lit scene look evenly lit. Make it readable.
- **When:** The face is under its target while the 99th percentile is above about 95 IRE.
- **Why:** In Cullen Kelly's snow example, he lowered Offset slightly, lowered Contrast while raising Pivot "to soften the highlight transition", and added saturation.
- **Detect:** A wide gap between the face's median and the frame's 99th percentile (more than about 45 IRE **(my estimate)**).
- **Fix:**
  - ffmpeg: a combined `curves` (midtone lift plus soft shoulder), or the CDL power plus a LUT shoulder.
  - ffmpeg has no local tone mapping that suits this.
- **Free Resolve:** Contrast and Pivot, the HDR palette and Soft Clip are free.
- **Sources:**
  - Cullen Kelly on Frame.io.
  - **Confidence:** one source, but standard practice.

---

## F. Phone footage

### F1. Samsung Log: convert with Color Space Transform (Rec.2020 / Samsung Log to Rec.709), or with Samsung's own LUT
- **Rule:**
  - Samsung Log uses **BT.2020 primaries** and Samsung's own Log curve.
  - In Resolve **20 or newer**, convert with **Color Space Transform**:
    - Input Color Space: **Rec.2020**;
    - Input Gamma: **Samsung Log**;
    - Output: **Rec.709**, gamma 2.4 (or the timeline setting);
    - Tone mapping: **DaVinci** or **Luminance Mapping**.
  - Samsung's official LUTs ship inside Resolve.
    On this laptop they are at `/opt/resolve/LUT/Samsung/`:
    - `Samsung Log to Rec709.cube` is a 3D LUT with 65 points per side;
    - `Samsung Log to Linear.cube` is a 1D LUT with 4096 entries.
  - The same .cube file works in ffmpeg (`lut3d`).
    That keeps the ffmpeg preview and Resolve consistent.
  - Do the exposure and white-balance fixes **before** the conversion, with Offset (exposure in Log) and slope.
    Otherwise the LUT clips.
- **When:** Only for clips recorded with Samsung Log (Pro Video with the "Log" switch on).
  Never apply this to normal (non-Log) clips.
- **Why:**
  - Log is flat by design.
  - Two reviewers called the official Rec.709 LUT harsh or contrasty.
    One called it "truly awful" next to the CST conversion.
  - When I looked at the LUT, its lowest inputs map to 0, so it crushes the deepest shadows.
- **Detect:** First, the user's setting or file metadata.
  Second, as a backup heuristic **(my estimate)**:
  - the frame's luma range is small (1st percentile above about 8–10 IRE and 99th below about 75–80 IRE, while the scene clearly has darks and lights);
  - and SATAVG is low compared with normal phone clips.
- **Fix:**
  - ffmpeg: `lut3d=file='/opt/resolve/LUT/Samsung/Samsung Log to Rec709.cube':interp=tetrahedral`. I tested it.
    Put exposure and white balance before it.
    Optionally put a gentler finishing curve after it.
  - Resolve: the CST node as above, or a LUT on a node.
- **Free Resolve:**
  - The CST is free. It is not listed as Studio-only in the 21.2 manual.
  - The Resolve 20 readme adds "Support for Samsung Log".
  - LUTs are free.
  - The Epic Tutorials video called it "DaVinci Resolve Studio's color space transform", but the manual does not mark the CST as Studio-only.
- **Do not:** use P3-D65 with ARRI LogC3 as the input.
  One popular tutorial does (Umar Naqshbandi, E11gtcVPxK8), but it contradicts Samsung's own BT.2020 definition.
- **Sources:**
  - Samsung Developer, "Samsung Log Video": 10-bit HEVC; supported on the S26, S25 and S24 series; the Rec.709 3D LUT and Linear 1D LUT; zebra preset "70 to 100".
    The white paper and LUT downloads need a Samsung account, so I could not read the white paper.
  - Samsung CamCyclopedia (search summary): "ITU-R Recommendation BT.2020".
  - "Samsung Log Gets the Pro Treatment in DaVinci Resolve 20" (Epic Tutorials for Mobile Filmmaking, xQq7RYFmKCg).
  - Resolve 20 readme.
  - My inspection of the local LUT files.
  - **Confidence:** widely agreed on BT.2020 and Samsung Log. The claim that the CST looks better than the official LUT comes from one source plus one more opinion.

### F2. Samsung Log: expose and judge before the LUT, with the Log numbers
- **Rule:**
  - Samsung gives no middle-grey value in public, because the white paper needs an account.
  - So judge Log exposure **after** a trial conversion: convert a sample frame with the LUT or CST, measure the face (A1), then go back and apply the needed change as a Log offset.
- **When:** Samsung Log clips.
- **Why:** Log code values do not match Rec.709 IRE targets.
  For comparison, Sony S-Log3 puts middle grey near 41 IRE and Leica L-Log near 44 IRE.
  Samsung's value is unknown.
- **Detect:** Convert, then measure the face.
- **Fix:**
  - Iterate: find the Log offset whose converted face hits the target.
  - In Log, offset ≈ exposure, so a single step or two is enough.
- **Free Resolve:** Free.
- **Sources:**
  - Search summaries of the Sony and Leica Log documents (S-Log3 middle grey about 41 IRE, L-Log 44 IRE).
  - Samsung's page: zebra "70 to 100", false colour green for correct exposure.
  - **Confidence:** the method is mine.

### F3. Samsung S25 Log with locked white balance can have a magenta shift
- **Rule:**
  - If a Samsung Log clip shows a strong, steady magenta cast that does not come from the lighting, correct it on the tint axis (D3).
  - Tell the user that, in that reviewer's experience, auto white balance avoids it.
- **When:** S25 Log clips with white balance locked in Pro Video.
  The fault was reported on firmware from early 2025 and may since be fixed.
- **Why:** A software fault, not the light.
- **Detect:** Neutral pixels with G clearly below the average of R and B (`G − (R + B) / 2` more negative than about −4 % **(my estimate)**), across the whole clip.
- **Fix:** CDL slope on G up, or R and B down. Resolve Tint.
- **Free Resolve:** Free.
- **Sources:**
  - Epic Tutorials for Mobile Filmmaking (xQq7RYFmKCg): "as soon as you lock your white balance, the video pipeline breaks and applies a really ugly magenta shift".
  - **Confidence:** one source.

### F4. HDR phone clips (HLG, HDR10 or HDR10+): tone map them to SDR Rec.709. Do not clip them, and do not just change the gamma.
- **Rule:**
  - Detect HDR clips and convert them to SDR BT.709 with a real tone-mapping operator.
  - Do not use the Resolve LUTs in `HDR Hybrid Log-Gamma/` or `HDR ST 2084/`, such as "HLG to Gamma 2.4".
    They change only the transfer curve, not the gamut, and they do not tone map.
  - Alternatively, upload HDR and let YouTube make the SDR version.
    That means grading in HDR, and Resolve's HDR grading tools are Studio-only.
    For EditKaro, convert to SDR.
- **When:** When `ffprobe` shows `color_transfer=arib-std-b67` (HLG) or `smpte2084` (PQ, which is what HDR10 and HDR10+ use), together with `color_primaries=bt2020`.
- **Why:** SDR players and SDR editors show untreated HDR as flat and grey, or as harsh and clipped.
- **Detect:** `ffprobe -v error -select_streams v:0 -show_entries stream=color_transfer,color_primaries,color_space,color_range -of compact <file>`.
- **Fix (ffmpeg, tested):**
  - With zscale:
    ```
    zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p10le
    ```
    Tag the output with `-color_primaries bt709 -color_trc bt709 -colorspace bt709`.
    - If the input tags are missing, zscale fails with "no path between colorspaces".
      Put `setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc:range=tv` first.
      For PQ, use `color_trc=smpte2084`.
    - `hable` keeps detail but darkens a bit. `mobius` keeps colour more accurate.
    - The FFmpeg documentation: the tonemap filter "only work[s] on linear light".
  - With libplacebo on the GPU (needs Vulkan; it works on this laptop):
    ```
    libplacebo=tonemapping=bt.2390:colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv:format=yuv420p
    ```
    It also has `st2094-40` (HDR10+ dynamic metadata), `peak_detect` and `contrast_recovery`.
  - After tone mapping, re-measure the face (A1). Tone-mapped faces often land 5–10 IRE low **(my estimate)**.
- **Free Resolve:** The CST has tone mapping (DaVinci, Luminance Mapping, Simple) and it is free.
  "HDR tools" for HDR delivery, the HDR10+ and Dolby Vision palettes, and HDR scopes are Studio-only.
- **Sources:**
  - ffmpeg 7.1.5 documentation for tonemap, zscale and libplacebo, and my tests.
  - Resolve 21.2 manual, CST section and Studio list.
  - YouTube HDR help (answer 7126552): HDR must be PQ or HLG, Rec.2020, 10 or 12 bits; YouTube makes an "SDR downconversion".
  - FFmpeg-user mailing list (search summary): the zscale chain with npl=100.
  - **Confidence:** widely agreed.

### F5. Always carry correct colour tags. Otherwise ffmpeg converts colours with the wrong formula.
- **Rule:**
  - Before any RGB-based filter (lut3d, curves, colorchannelmixer, colortemperature, huesaturation), make sure the frames are tagged:
    `colorspace=bt709`, `range=tv`, `color_primaries=bt709`, `color_trc=bt709`, or the true HDR tags.
  - Tag the output with BT.709 for all three, which is what YouTube recommends.
- **When:** Always.
- **Why:**
  - I tested this.
    The colour 192,64,32, stored as BT.709 YUV, came back as **191,62,30** when tagged, and as **180,51,33** when untagged.
    Untagged, ffmpeg assumes BT.601, which is a visible hue and saturation shift.
  - A mismatched range (full against limited) gives crushed or washed-out blacks and whites.
- **Detect:**
  - `ffprobe` color_space, color_range, color_primaries and color_transfer.
  - If the range says `tv` but YMIN is often below 16 and YMAX above 235 across many frames, the file may really be full range **(my estimate)**.
- **Fix:**
  - `setparams=colorspace=bt709:range=tv:color_primaries=bt709:color_trc=bt709` for untagged SDR input.
  - For an explicit conversion, `scale=in_color_matrix=bt709:in_range=tv` before the RGB filter and `scale=out_color_matrix=bt709:out_range=tv` after it.
    I tested the round trip: PSNR about 50 dB, the same as an untouched round trip.
  - On encode: `-color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv`.
- **Free Resolve:**
  - Resolve reads levels per clip: Clip Attributes, Data Levels Auto / Video / Full.
  - The Data Levels setting in Project Settings, Video Monitoring, affects **only the video output to an external monitor**, not renders (Resolve 21.2 manual).
- **Sources:**
  - My ffmpeg tests.
  - YouTube upload help (BT.709; "converts full color range to limited").
  - Resolve 21.2 manual.
  - **Confidence:** widely agreed. The tests confirm it.

### F6. Gamma 2.4 or 2.2 for web viewing
- **Rule:**
  - Grade on a Rec.709 timeline as usual.
  - Be aware that for web and mobile delivery, Cullen Kelly sets the output gamma to **2.2**, and keeps 2.4 for "traditional broadcast or streaming".
  - Pick one, use it the same way on every video, and tag the file as BT.709.
- **When:** In the Resolve project settings and the output transform.
- **Why:** Different players apply different display curves.
  A mismatch shifts midtone brightness, and the classic symptom is "my export looks washed out".
- **Detect:** Not applicable.
  This is a project setting.
- **Fix:** Resolve: in color-managed projects, choose Output Gamma 2.2 or 2.4. Keep ffmpeg's tags at BT.709.
- **Free Resolve:** Free.
- **Sources:**
  - Cullen Kelly, Frame.io Insider, "A New Approach to Grading Color in DaVinci Resolve".
  - **Confidence:** one source. Practice on this point varies.

### F7. Variable frame rate: make it constant before editing
- **Rule:**
  - Phone files can have a variable frame rate.
    Samsung's "Auto FPS" lowers the frame rate in low light.
  - Convert each clip to a **constant** frame rate at its nominal rate (usually 30 or 60), and check the duration and sync afterwards.
  - Upload at the frame rate it was recorded at.
- **When:** When `r_frame_rate` and `avg_frame_rate` differ, or when packet durations vary.
- **Why:** Editors, including Resolve, drift audio out of sync, or drop or repeat frames, on variable-frame-rate media.
- **Detect:**
  - `ffprobe -show_entries stream=r_frame_rate,avg_frame_rate`.
  - Or the spread of `ffprobe -show_entries packet=pts_time,duration`.
  - MediaInfo shows "Frame Rate Mode: Variable".
- **Fix:**
  - `-fps_mode cfr -r 30` (or the nominal rate) during the transcode (F8). I tested it.
    The output reads `r_frame_rate=30/1` and `avg_frame_rate=30/1`.
  - Check that the output duration matches the source within about 1 frame.
- **Free Resolve:** Resolve does not fix variable frame rate itself.
  Do it in ffmpeg.
- **Sources:**
  - Samsung support "Camera modes and settings" (search summary: Auto FPS "optimizing the frame rate" in low light).
  - Samsung community (search summary: clips at 24–29 fps even with it off).
  - Blackmagic forum and DaVinci Resolve Club (search summaries: variable-frame-rate sync drift).
  - YouTube upload help (same frame rate as recorded).
  - **Confidence:** widely agreed.

### F8. Transcode for the free Resolve on Linux: DNxHR HQX 10-bit with PCM audio, and do the clean-up in the same pass
- **Rule:**
  - Free Resolve on Linux cannot decode H.264 or H.265 or read AAC.
  - Transcode to `.mov` with `-c:v dnxhd -profile:v dnxhr_hqx -pix_fmt yuv422p10le -c:a pcm_s16le`.
    I tested it.
  - In the same pass, apply in this order:
    tags → HDR tone map, or Samsung Log conversion if you choose to bake it → noise reduction → constant frame rate.
  - Leave the creative grade (CDL) for Resolve, or for the preview.
- **When:** For every phone clip that goes to the free Resolve on Linux.
- **Why:** Resolve cannot read the files otherwise.
  10-bit 4:2:2 keeps grading headroom.
  Doing it all in one pass avoids an extra generation of quality loss.
- **Detect:** Not applicable.
- **Fix:** As above.
  If you keep Log un-baked, tell Resolve the clip is Samsung Log, Rec.2020, through the CST node.
- **Free Resolve:** This is the workaround for the free version.
- **Sources:**
  - Blackmagic forum (search summary): Linux "does not offer native licensed APIs for these codecs".
  - DaVinci Resolve Club "vs Studio", which covers 21.2: on Rocky Linux, H.264 and H.265 decoding is Studio-only.
  - GitHub gist (search summary): AAC is unsupported on Linux.
  - `ffmpeg -h encoder=dnxhd` (profiles dnxhr_hqx and dnxhr_444; 10-bit pixel formats).
  - **Confidence:** widely agreed.

### F9. Over-sharpened phone footage: never add global sharpening, and soften slightly if there are halos
- **Rule:**
  - Phones already sharpen heavily.
    Reviewers say Samsung Log is "so digitally oversharpened".
  - Do not add global sharpening by default.
  - If halos (bright or dark outlines along edges) are visible, apply a very slight softening:
    - ffmpeg `gblur=sigma=0.5–0.7`, applied at the source resolution **(my estimate)**;
    - or, in Resolve, the Blur palette Radius at a little **above 0.50** (0.50 does nothing), or a negative **Midtone Detail**.
- **When:** On halos you can see on edges, or on harsh skin texture.
  Never on footage that is already soft.
- **Why:**
  - Sharpening makes the halos worse and amplifies noise, which YouTube compression then turns into artefacts.
  - Softening slightly reduces the "digital" edge (the Epic Tutorials reviewer adds "image softness … to take the digital edge off").
- **Detect:** Overshoot next to strong edges in the face and the shirt.
  The luma profile across an edge shows a bright band beside a dark band.
  The ratio of high-pass energy to edge contrast is clearly above that of the same phone's clean shots **(my estimate)**.
- **Fix:** As above.
  If any sharpening is needed after downscaling a 4K source, keep it subtle and do it **last** (G3).
- **Free Resolve:**
  - The Blur palette (blur, sharpen, mist) and Midtone Detail are free.
  - The ResolveFX Sharpen, Sharpen Edges, Soften and Sharpen, UltraSharpen and Detail Recovery are **Studio-only** (21.2 manual).
- **Sources:**
  - Epic Tutorials for Mobile Filmmaking (xQq7RYFmKCg).
  - Umar Naqshbandi (E11gtcVPxK8, "it doesn't look oversharpened" after the right conversion).
  - VideoHelp and CyberLink forums (search summaries: halo removal costs crispness).
  - Resolve 16 manual (Blur palette Radius default 0.50; lower sharpens, higher blurs).
  - **Confidence:** widely agreed. The values are my estimate.

### F10. Auto-exposure pumping: smooth the brightness, but do not erase real light changes
- **Rule:**
  - When the phone's auto-exposure makes the brightness swing during a static shot (no cut, same framing), apply a gain per frame.
  - The gain should bring each frame's reference brightness back to a smoothed value.
  - Never apply it across cuts, or when the light really changes (a lamp switched on, the camera moving to a window).
- **When:** Static talking-head shots in which the background's brightness changes by more than about **4–6 %** within 0.3–3 seconds while the face box hardly moves **(my estimate)**.
- **Why:** Brightness pumping is very visible on a still background and looks amateur.
  "Locking" exposure on the phone does not always stop it.
- **Detect:**
  - The per-frame mean luma of a **background** region (outside the face box), or the whole frame minus the face.
  - Find slow swings, and check them against movement: the face box position and global motion from vidstabdetect.
- **Fix:**
  - The simple way: ffmpeg `deflicker=size=N:mode=pm`, with N about 15–61 frames (0.5–2 s at 30 fps) **(my estimate)**.
    The filter matches each frame to a moving average over N frames; the range is 2–129 and the default is 5.
  - The controlled way: compute the gain curve yourself, smooth it, and apply it with a per-frame LUT, or keyframe Gain in Resolve.
- **Free Resolve:** The Resolve **Deflicker** ResolveFX is **Studio-only**.
  Keyframed Gain is free.
- **Sources:**
  - ffmpeg documentation for deflicker.
  - Adobe community and VideoHelp (search summaries: it "only works when the light source stays constant"; it is tedious; AE lock is not a complete fix).
  - Resolve 21.2 manual (Deflicker is Studio-only).
  - **Confidence:** one source for each part. The thresholds are my estimate.

### F11. Flicker under 50 Hz lights (India): prevent it when filming. In post, you can only remove whole-frame flicker.
- **Rule:**
  - On 50 Hz mains, lights flicker at 100 Hz.
  - Film with a shutter of **1/50 or 1/100**.
    Samsung Pro Video lets you set the shutter.
  - At 30 or 60 fps with an automatic shutter, expect beating: whole-frame flicker, or **rolling dark bands** because of the rolling shutter.
  - In post, `deflicker` can reduce **whole-frame** brightness flicker.
    Rolling bands cannot really be removed in ffmpeg or in free Resolve.
- **When:** Indoor footage under LED, fluorescent or CFL light in 50 Hz countries.
- **Why:** The sensor samples the light's pulses out of step with the frame rate.
  The aliased flicker frequency is `|100 − k·fps|` folded into 0 to fps/2 **(derived)**:
  - 30 fps gives **10 Hz** of flicker;
  - 60 fps gives **20 Hz**;
  - 24 fps gives **4 Hz**;
  - 25 and 50 fps give **0** (no beat), but Samsung phones generally do not offer 25 fps.
- **Detect:**
  - A Fourier transform of the per-frame mean luma; look for a peak near the expected aliased frequency.
  - For rolling bands, the per-row mean luma of each frame shows a dark band that moves vertically from frame to frame.
- **Fix:**
  - Whole-frame flicker: `deflicker=size=5:mode=am` (the defaults), raised to 7–9 if needed **(my estimate)**.
  - Rolling bands: flag the shot for a reshoot with a 1/50 or 1/100 shutter, or accept it.
- **Free Resolve:** Deflicker is Studio-only.
- **Sources:**
  - KF Concept (search summary): in 50 Hz regions, "Shoot 25fps at 1/50s or 50fps at 1/100s".
  - Samsung guide (search summary): on Samsung, use Pro mode with shutter 1/50, and turn off HDR video, "since HDR can amplify flicker".
  - Samsung community (search summary): "Samsung smartphones still can't record video in 25 fps".
  - ffmpeg documentation.
  - **Confidence:** widely agreed on the shutter rule. The alias maths is derived.

---

## G. Shake, soft focus and reframing

### G1. Stabilise only when the shake is visible
- **Rule:**
  - Stabilise handheld shots in which high-frequency camera jitter is visible.
  - Leave tripod shots, and shots with deliberate camera moves, alone.
  - Use a smoothing window of about **1 second** (vidstab `smoothing` ≈ fps, for example 30).
  - Accept the crop that stabilisation needs.
- **When:** When the jitter is above a threshold and the camera is meant to be still.
- **Why:** Stabilising costs resolution, because it zooms in.
  It can also make rolling-shutter wobble look worse (G2).
- **Detect:**
  - Run `vidstabdetect` (pass 1). It writes per-frame transforms (`fileformat=ascii` makes them readable).
  - High-pass the camera path.
  - A shake whose RMS is above about 0.3–0.5 % of the frame width, at frequencies above about 1 Hz, is visible **(my estimate)**.
- **Fix:**
  - ffmpeg, two passes, both tested:
    1. `vidstabdetect=shakiness=5:accuracy=15:result=t.trf`
    2. `vidstabtransform=input=t.trf:smoothing=30:optzoom=1,unsharp=5:5:0.8:3:3:0.4`
  - The documentation recommends the `unsharp` step after vidstabtransform.
  - `tripod=1` simulates a locked-off camera.
  - `maxshift` and `maxangle` limit the correction.
- **Free Resolve:** The stabilizer is free.
  - On the Color page, the Tracker palette has a Stabilizer mode, with the Strong, Smooth and Zoom settings and the Cloud Tracker.
  - The Edit page Inspector also has stabilisation.
  - Neither is in the 21.2 manual's Studio-only list.
  - The **Color Stabilizer** (for colour flicker) and **Camera Shake** are Studio-only.
- **Sources:**
  - ffmpeg documentation for vidstabdetect and vidstabtransform.
  - Resolve 16 manual ("Sizing and Image Stabilization").
  - Blackmagic forum (search summary: the stabilizer is free).
  - Resolve 21.2 manual's Studio list.
  - **Confidence:** widely agreed. The thresholds are my estimate.

### G2. Do not stabilise the phone's own stabilised footage hard
- **Rule:**
  - Phone footage already has digital stabilisation (EIS).
    Adding strong 2D stabilisation on top can bring out rolling-shutter "jello" and warping that 2D tools cannot fix.
  - Prefer gentle smoothing, or `maxshift` and `maxangle` limits.
- **When:** Walking vlogs and handheld phone shots.
- **Why:** 2D stabilisers move whole frames.
  Rolling-shutter distortion is different on each row of the frame.
- **Detect:** After stabilising, the residual local motion (for example, per-block motion against the global motion) gets worse.
- **Fix:** Lower `smoothing`, set `maxshift`, or skip stabilisation.
- **Free Resolve:** The same tools as G1.
- **Sources:** None. This is my note.
  - **Confidence:** none (my note).

### G3. Sharpening cannot fix missed focus. Use only a little, and only at the end.
- **Rule:**
  - For a slightly soft shot, add only mild sharpening after all scaling, as the last step:
    - `cas=strength=0.2–0.4`;
    - or `unsharp=5:5:0.5:5:5:0` (luma only) **(my estimate)**.
  - Badly out-of-focus shots cannot be rescued.
    Flag them.
- **When:** Focus softness measured against the same person's sharp shots.
  Never on noisy shots before noise reduction.
- **Why:** Sharpening raises edge contrast but does not create detail.
  Done early, or before resizing, it amplifies halos.
- **Detect:**
  - The variance of the Laplacian in the inner face box, normalised by face size.
  - Compare it with the sharpest shot of the same person.
    Below about 50–60 % of that means soft **(my estimate)**.
  - Use a relative measure, because absolute values depend on the phone's processing and compression.
- **Fix:** As above.
  In Resolve: the Blur palette Radius below 0.50 (free), with **Level** coring so flat skin is left alone.
- **Free Resolve:** The Blur palette sharpen is free.
  The ResolveFX sharpeners are Studio-only.
- **Sources:**
  - ffmpeg documentation (cas, unsharp).
  - Resolve 16 manual (Blur palette Radius, Level and Coring Softness).
  - CapCut guide (search summary): for talking heads, "start with a subtle sharpening pass only after the edit is resized … sharpening early and then resizing can amplify edge halos".
  - **Confidence:** widely agreed on "sharpen last, a little". The values are my estimate.

### G4. Limits for zooming in (punch-ins)
- **Rule:**
  - **4K source into a 1080p output:** zoom up to **2.0×** with no loss.
    At 2.0×, each output pixel is one source pixel.
  - **1080p source into a 1080p output:** keep punch-ins to about **1.10–1.20×**.
    Above that, softness shows.
  - **4K source into a 4K output:** any zoom above 1.0 is upscaling.
    Treat it like the 1080p case.
  - Upscale with Lanczos.
- **When:** For every reframe or zoom.
- **Why:** Zooming beyond the source's pixel count invents pixels, so it looks soft.
- **Detect:** Compute the effective scale = output pixels across ÷ source pixels across the crop.
  Flag a shot above about 1.2 **(my estimate)**.
- **Fix:**
  - ffmpeg: `crop=…,scale=1920:1080:flags=lanczos`.
  - Resolve: the Inspector's Zoom.
    With a 4K clip on a 1080 timeline set to "scale entire image to fit", Zoom 2.0 is one-to-one pixels.
    Free Resolve outputs at most Ultra HD.
- **Free Resolve:**
  - Zoom, Position and crop are free.
  - **Super Scale** (AI upscaling) and **Smart Reframe** are Studio-only.
  - The scripting keys `ZoomX`, `ZoomY`, `Pan`, `Tilt` and `CropLeft/Right/Top/Bottom` exist, but scripting may not be available (I2).
- **Sources:**
  - Adobe and Apple forums (search summaries: "only if scaled to 200%"; editors punch in "110%, 120%, maybe even 150%, knowing the drawbacks").
  - Resolve 21.2 manual's Studio list.
  - Resolve scripting README (21.2, local).
  - **Confidence:** 2.0× for 4K-to-1080 is plain arithmetic. The 1.1–1.2× limit is forum consensus.

---

## H. Matching two cameras or two lighting setups

### H1. First bring every camera into the same colour space, then match
- **Rule:**
  - Convert each source to the same working space before matching.
    For example, Samsung Log goes through CST to Rec.709, and the second camera through its own CST.
  - Never try to match Log against Rec.709, or two different Log curves, with grading moves.
- **When:** Multi-camera videos, or a phone mixed with another camera.
- **Why:**
  - The Resolve manual: Shot Match "works best with normalized clips … is not the right tool to use to try and match un-normalized log-encoded clips that use different types of log encoding".
  - Rob Ellis: the sensors "render colors differently so applying the exact same adjustments to each clip doesn't work", and after the CST, "our colors are matching up nicely".
- **Detect:** Not applicable. Use metadata or the user's settings.
- **Fix:** CST in Resolve, or the matching LUT or tone map in ffmpeg (F1, F4).
- **Free Resolve:** The CST is free.
- **Sources:**
  - "How To Match Different Cameras - Colour Space Transform in Resolve" (Rob Ellis, 4ZWmtZnsQP4).
  - Resolve 21.2 manual.
  - **Confidence:** widely agreed.

### H2. Match in this order: face exposure, black and white points, neutral balance, skin hue, saturation
- **Rule:**
  - Pick one reference shot per person: the best-exposed and best-balanced one.
  - Match the other shots to it, measure by measure:
    - face median luma within **±3 IRE**;
    - 1st and 99th percentiles within **±3 IRE**;
    - neutral R:G:B ratios within about **2 %**;
    - face hue angle within **±3°**;
    - face saturation within about **±10 %**.
    These are all **(my estimate)**.
- **When:** Between cuts within one video, so that the same person looks the same across shots.
- **Why:** The viewer sees jumps in skin brightness and colour at every cut.
  Matching the measured values is what Shot Match automates.
- **Detect:** The A1–A5 measurements on both shots.
- **Fix:**
  - Solve for the CDL slope (exposure and white balance), offset (black point) and power (midtone).
  - Then saturation.
  - Apply small changes only.
- **Free Resolve:**
  - **Shot Match** and **Auto Color** are free.
  - The manual says they use the Neural Engine, are tuned for "Rec. 709 color space, and at a gamma of 2.4", work best after the **A** button on all clips, and must be used on clips that have no grade yet.
  - They give "a reasonably neutral starting point … not meant to create creative or artistic grades", and are "designed to do no harm".
- **Sources:**
  - Resolve 21.2 manual, "Automated Grading Commands".
  - Larry Jordan (search summary): Shot Match makes clips "look the same … not good".
  - The tolerances are mine.
  - **Confidence:** the method is widely agreed. The tolerances are my estimate.

### H3. Two lighting setups with the same camera: match the face, not the room
- **Rule:**
  - When the same person is filmed in two sessions (day and night, or another room), match **the face** (H2) and accept that the background differs.
  - Light direction and softness cannot be matched by grading.
- **When:** Recordings that span days, and inserts.
- **Why:** Viewers follow the face.
  Forcing the backgrounds to match pushes the skin off.
- **Detect:** H2 measurements on the face box only.
  Neutral pixels may be taken from the face's own surroundings (a shirt collar) if they are reliable.
- **Fix:** As H2.
- **Free Resolve:** Free.
- **Sources:** None. My note, consistent with D4 and Waqas Qazi's "skin is what viewers judge" approach.
  - **Confidence:** none (my note).

### H4. Automated matching by statistics transfer, done gently
- **Rule:**
  - For an automatic match, fit a gain and offset per channel that maps the shot's skin and neutral statistics (mean and standard deviation, or the 5th, 50th and 95th percentiles) onto the reference.
  - Express the result as CDL slope and offset.
  - Cap the changes (I1 limits).
  - Prefer CDL over histogram matching: CDL is smooth and can be edited, and Resolve reads it.
- **When:** When H2 finds gaps.
- **Why:** Histogram matching across the whole frame is thrown off by different backgrounds.
  Limiting the match to skin and neutrals is robust.
- **Detect:** H2.
- **Fix:** I1 (the CDL becomes a LUT for ffmpeg, and the CDL goes to Resolve).
- **Free Resolve:** CDL on a node is free.
- **Sources:** None. My method, built on H1 and H2.
  - **Confidence:** none (my method).

---

## I. How to build it

### I1. Express each correction as an ASC CDL, and use the same numbers for the ffmpeg preview and for Resolve
- **Rule:**
  - Describe each correction as a CDL: slope (R, G, B), offset (R, G, B), power (R, G, B) and saturation.
  - The formula is:
    `out = clamp(in × slope + offset) ^ power`, then saturation as `luma + sat × (out − luma)`, with Rec.709 weights 0.2126, 0.7152 and 0.0722.
  - Bake it into a `.cube` 3D LUT (33 points per side is enough for gentle grades; use 65 for Log conversions) for ffmpeg's `lut3d`.
  - Send the same numbers to Resolve (`TimelineItem.SetCDL`), or the same .cube file (`SetLUT`).
  - Safe automatic ranges **(my estimate)**: slope 0.7–1.6, offset ±0.05, power 0.75–1.3, saturation 0.85–1.15.
    Outside these, flag the shot for a person instead of applying the correction.
- **When:** Every automatic correction.
- **Why:**
  - A CDL is a small, standard, editable description that Resolve reads natively.
  - Baking it into a LUT means the ffmpeg preview matches.
  - Both act on display-referred Rec.709 values between 0 and 1, in a project without colour management.
- **Detect:** Not applicable.
- **Fix:** Python generator. I tested it: the identity LUT round trip was as clean as no LUT at all (PSNR about 50 dB).
  ```python
  def cdl_cube(path, slope=(1,1,1), offset=(0,0,0), power=(1,1,1), sat=1.0, n=33):
      w = (0.2126, 0.7152, 0.0722)
      with open(path, 'w') as f:
          f.write('LUT_3D_SIZE %d\n' % n)
          for b in range(n):
              for g in range(n):
                  for r in range(n):              # red changes fastest in .cube
                      rgb = (r/(n-1), g/(n-1), b/(n-1))
                      o = [min(max(rgb[i]*slope[i] + offset[i], 0.0), 1.0) ** power[i] for i in range(3)]
                      l = sum(w[i]*o[i] for i in range(3))
                      o = [min(max(l + sat*(o[i]-l), 0.0), 1.0) for i in range(3)]
                      f.write('%.6f %.6f %.6f\n' % tuple(o))
  ```
  - Apply it with `lut3d=file=grade.cube:interp=tetrahedral` on properly tagged input (F5).
  - Resolve: `item.SetCDL({"NodeIndex": 1, "Slope": "1.2 1.18 1.1", "Offset": "0 0 0", "Power": "0.95 0.95 0.95", "Saturation": 1.0})`.
    In the 21.2 stub, the RGB values are space-separated strings, and NodeIndex starts at 1 (since v16.2).
  - `SetLUT(nodeIndex, path)` works only for LUTs that Resolve has already found.
    Call `Project.RefreshLUTList()` first, or put the file in the LUT folder.
- **Free Resolve:** CDL and LUTs on nodes are free.
  For running scripts, see I2.
- **Sources:**
  - Resolve scripting README and `DaVinciResolveScript.pyi` (21.2, local).
  - Autodesk CTF and Wikipedia ASC CDL (search summaries): the formula and the Rec.709 saturation weights.
  - My test.
  - **Confidence:** widely agreed on the format. The ranges are my estimate.

### I2. Check whether scripting works in the free Resolve 21.2, and keep a way that needs no script
- **Rule:**
  - Python scripting was moved to Studio in Resolve 21.1.
  - Before relying on a script that runs inside Resolve:
    - test the Console and the Workspace > Scripts menu, with **Lua** and with **Python**, in the installed free 21.2;
    - if Python is blocked, try **Lua**, which the 21.2 README still lists for internal scripts;
    - otherwise, use a way that needs no script.
  - Ways that need no script:
    - **ColorTrace > CDL**: import an EDL that has `*ASC_SOP (s s s)(o o o)(p p p)` and `*ASC_SAT x` comment lines per event.
      I have not checked whether ColorTrace is in the free version.
      Test it.
    - Apply the per-clip `.cube` files by hand, or copy grades in Resolve.
- **When:** Before building any feature that runs inside Resolve.
- **Why:**
  - The 21.1 readme: "We have moved the ability to script in Python to the Studio version" and "Advanced scripting now requires DaVinci Resolve Studio".
  - Puget Systems: "tools … that rely on scripting can no longer run on the free version of Resolve", and they advise staying on free 21.0.
  - The 21.2 README still lists the Console and the Scripts menu, and says Studio functions return False in the free version.
- **Detect:** A script that returns False or None, or a menu that does nothing.
- **Fix:** As above.
- **Free Resolve:** Uncertain for Lua.
  Python is blocked from 21.1 on, according to Blackmagic.
- **Sources:**
  - Resolve 21.1 readme.
  - Puget Systems, "How DaVinci Resolve Free v21.1 Scripting Changes Affect Puget Bench".
  - DaVinci Resolve Club "vs Studio" (21.2: "Python scripting, 21.1 and later: Requires Studio").
  - Local `/opt/resolve/Developer/Scripting/README.md`.
  - Resolve manuals (ColorTrace CDL import, EDL with SOP comments; search summary).
  - **Confidence:** widely agreed that Python is Studio-only from 21.1. The status of Lua is not verified.

### I3. Correct only part of the way when the measurements disagree, and re-measure after every fix
- **Rule:**
  - After applying a correction, measure the output again (A1–A5) and check that:
    - the face is in range;
    - there is no new clipping (the 99.5th percentile is at most about 100 IRE, and the face clips under 1 %);
    - the hue angle is in its band;
    - the noise did not jump.
  - When the targets conflict, or the shot looks dark or warm on purpose, apply about **50–70 %** of the computed correction and flag it **(my estimate)**.
    Examples of conflict: the face wants more gain, but the highlights forbid it.
- **When:** Always.
- **Why:**
  - Cullen Kelly: "Exposure is an expressive tool" and "we don't want our solution to be worse than the problem".
  - The Resolve manual's Shot Match is "designed to do no harm".
  - Automatic tools should be conservative too.
- **Detect:** The before and after measurements.
- **Fix:** Scale the CDL toward identity (slope 1, offset 0, power 1, saturation 1).
- **Free Resolve:** Not applicable.
- **Sources:**
  - Cullen Kelly on Frame.io.
  - Resolve 21.2 manual.
  - **Confidence:** the principle is widely agreed. The percentage is my estimate.

### I4. Settings for the final file going to YouTube
- **Rule:**
  - Encode SDR as BT.709 (primaries, transfer and matrix), 4:2:0, progressive, at the recorded frame rate.
  - Bitrates for 1080p: 8 Mbps at 24–30 fps and 12 Mbps at 48–60 fps.
  - Bitrates for 4K: 35–45 Mbps at 24–30 fps and 53–68 Mbps at 48–60 fps.
  - Prefer 10-bit, or dither (B6).
  - Denoise before encoding (C1).
- **When:** Every export.
- **Why:** YouTube re-encodes everything.
  A clean, correctly tagged source survives best.
- **Detect:** Check the export with `ffprobe` tags.
- **Fix:** `-color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv`.
- **Free Resolve:** Free Resolve renders at most Ultra HD.
  On Linux, its H.264 and H.265 encoding is Studio-only and needs an NVIDIA card (DaVinci Resolve Club).
  Render DNxHR or ProRes from Resolve and encode for upload with ffmpeg.
- **Sources:**
  - YouTube upload help (answer 1722171).
  - DaVinci Resolve Club "vs Studio".
  - **Confidence:** widely agreed.

---

## Quick table: which DaVinci Resolve 21.2 picture tools are free and which need Studio

The table comes from the installed manual, `/opt/resolve/docs/DaVinci_Resolve_Manual.pdf`, from the headings marked "(Studio Version Only)", plus the readmes.

| Free | Studio only |
|---|---|
| Primaries (Lift, Gamma, Gain, Offset, Contrast, Pivot, Temp, Tint, Midtone Detail), the HDR palette, Curves (including Soft Clip), Hue vs Hue and Lum vs Sat, Color Warper | Noise Reduction (ResolveFX) and the Motion Effects palette (temporal and spatial NR, Motion Blur) |
| Color Space Transform, with tone and gamut mapping inside the CST; Samsung Log since Resolve 20 | Deflicker, Dehaze, Color Stabilizer, Contrast Pop, Deband, Dead Pixel Fixer, Dust Buster |
| LUTs and CDL on nodes; Samsung LUTs included in `/opt/resolve/LUT/Samsung/` | Face Refinement, Beauty, Blemish Removal, Soften and Sharpen, Sharpen, Sharpen Edges, UltraSharpen, Detail Recovery |
| Auto Color (the A button), Shot Match, Color Match (chart) | Super Scale, Smart Reframe, Magic Mask v2, Relight, Depth Map |
| Stabilizer (Tracker palette, Classic and Cloud tracker; Edit-page stabilisation) | Film Grain, Film Look Creator, Halation, Lens Blur, Lens Distortion, False Color, Gamut Mapping (ResolveFX), Color Compressor |
| Blur palette (Radius below 0.50 sharpens, with Level and Coring) | HDR tools, HDR10+ and Dolby Vision, output above Ultra HD, more than one GPU |
| Scopes (waveform, parade, vectorscope with skin line, histogram, CIE) | Python scripting from 21.1 on; external scripting; H.264 and H.265 decoding on Linux |

---

## Sources I read

### Web pages, official documents and local documents (read in full or in the relevant part)
- Samsung Developer, "Samsung Log Video". https://developer.samsung.com/mobile/samsung-log-video.html
  The white paper and LUT downloads need a Samsung account, so I could not read them.
- Blackmagic Design, "About DaVinci Resolve 20" (readme 20.0). https://www.blackmagicdesign.com/us/support/content/readme/b2ed24d7ddaf4ed9a639be3a63e7f484
- Blackmagic Design, "About DaVinci Resolve 21" (readme 21.1). https://www.blackmagicdesign.com/support/content/readme/59dd4eef1f4941c29fb8dc48b33f5c87
- Blackmagic Design, the DaVinci Resolve Studio product page and the compare page. https://www.blackmagicdesign.com/products/davinciresolve/studio
- DaVinci Resolve **21.2** Reference Manual, local copy at `/opt/resolve/docs/DaVinci_Resolve_Manual.pdf`.
  I used the Studio-only headings, the Color Space Transform section, "Automated Grading Commands" (Auto Color and Shot Match), and the Data Levels notes.
- The local 21.2 install, also used for:
  - the release notes in `/opt/resolve/docs/ReadMe.html`;
  - the scripting README and API stub in `/opt/resolve/Developer/Scripting/README.md` and `DaVinciResolveScript.pyi`;
  - the LUT files in `/opt/resolve/LUT/Samsung/*.cube`.
- DaVinci Resolve 16 Reference Manual, the chapters on the Motion Effects and Blur palettes and on Sizing and Image Stabilization. https://ltbits.github.io/davinci-resolve-manuals/DR16/DR16-RM-10–ColorPageEffects.pdf
- Resolve API readme (an older community mirror). https://resolvedevdoc.readthedocs.io/en/latest/readme_resolveapi.html
- Puget Systems, "How DaVinci Resolve Free v21.1 Scripting Changes Affect Puget Bench". https://www.pugetsystems.com/blog/2026/09/10/how-davinci-resolve-free-v21-1-scripting-changes-affect-puget-bench/
- DaVinci Resolve Club, "DaVinci Resolve vs DaVinci Resolve Studio" (covers 21.2). https://davinciresolveclub.com/davinci-resolve-vs-studio.md
- CineD, "DaVinci Resolve – an in-depth comparison between the free and Studio version" (2023, Resolve 18). https://www.cined.com/davinci-resolve-an-in-depth-comparison-between-the-free-and-studio-version/
- FFmpeg 7.1.5 filter documentation: the local `man ffmpeg-filters` and `ffmpeg -h filter=<name>`.
  I read hqdn3d, nlmeans, bm3d, atadenoise, deflicker, vidstabdetect, vidstabtransform, tonemap, zscale, libplacebo, lut3d, cas, unsharp, colortemperature, colorcorrect, huesaturation and signalstats.
- YouTube Help, "Upload High Dynamic Range (HDR) videos". https://support.google.com/youtube/answer/7126552
- YouTube Help, "YouTube recommended upload encoding settings". https://support.google.com/youtube/answer/1722171
- Cullen Kelly, Frame.io Insider, "How to Grade Under- and Over-Exposed Footage". https://blog.frame.io/2023/10/09/how-to-grade-under-and-over-exposed-footage-images/
- Cullen Kelly, Frame.io Insider, "A New Approach to Grading Color in DaVinci Resolve". https://blog.frame.io/2024/04/01/new-resolve-template-node-graphs-color-grading/
- Videomaker, "How to use false color in your next project". https://www.videomaker.com/how-to/shooting/how-to-use-false-color-in-your-next-project/
- Larry Jordan, "The Secret to Setting Skin Colors Accurately" (reproduces Van Hurkman's skin table). https://larryjordan.com/articles/the-secret-to-setting-skin-colors-accurately/
- Juan Melara, "Recovering highlights with DaVinci Resolve". https://juan-melara.squarespace.com/blog/recovering-highlights-with-davinci-resolve
- Mixing Light, "Temporal And Spatial Noise Reduction 101" and "Pat's DaVinci Node Tree".
  Only the free summaries are visible. They gave no numbers.

### YouTube (English subtitles only)
- "This Tool Can Fix ANY Underexposed Shot - No Exceptions!! DaVinci Resolve Tutorial" (Waqas Qazi, 0xO5-jZWymI)
- "How to use resolve SCOPES - In-depth with a Pro Colourist" (Darren Mostyn, IwqucXqb2zY)
- "Your Skin Tones Look Fake Because You're Making These Mistakes" (Waqas Qazi, 0GZSn6nDlnM)
- "Samsung Log Gets the Pro Treatment in DaVinci Resolve 20 – Game Changer for Mobile Filmmakers!" (Epic Tutorials for Mobile Filmmaking, xQq7RYFmKCg)
- "Master Color Grading for STUNNING Samsung Galaxy S25 Ultra LOG Videos" (Umar Naqshbandi, E11gtcVPxK8).
  I used it only as a counter-example for the input colour space.
- "How to Remove Noise in DaVinci Resolve (Free + Studio)" (Victor Melchor, T8dKVuUps24).
  Note: it says temporal and spatial noise reduction are in the free version.
  Blackmagic's readmes and the 21.2 manual say they are Studio-only, and using them in the free version adds a watermark.
- "How To Match Different Cameras - Colour Space Transform in Resolve" (Rob Ellis, 4ZWmtZnsQP4)

### Known only from search-result summaries (I did not open the page)
These are cited above as "(search summary)":
- Boris FX and Kdenlive vectorscope documentation (the 123° I-line);
- KF Concept and Samsung guides on 50 Hz flicker;
- the Samsung support page on Auto FPS, and Samsung community threads (25 fps, Auto FPS, Resolve 19.1.4 LUTs, P3-D65 debate);
- Blackmagic forum threads on Linux H.264 and H.265 decoding, on the free stabilizer, and on channel-copy highlight repair;
- Adobe and Apple forums on punch-in sharpness and on variable-frame-rate drift;
- the FFmpeg-user list on denoiser speed and the zscale tone-map chain;
- PremiumBeat and ProVideo Coalition on soft clip and 32-bit float;
- MPB, DIYPhotography and Fstoppers on 8-bit versus 10-bit;
- the CapCut guide on sharpening after resizing;
- Autodesk CTF and Wikipedia on the ASC CDL formula.

### My own checks (ffmpeg 7.1.5 on this laptop)
- The zscale HDR-to-SDR chain: it fails on untagged input and works after `setparams`.
- The libplacebo bt.2390 tone mapping.
- lut3d with the Samsung LUT.
- The hqdn3d gotcha (a value of 0 means the default).
- `atadenoise=p=6` filters chroma only.
- vidstab, both passes.
- DNxHR HQX 10-bit with a constant frame rate.
- The BT.709 tag test (191,62,30 when tagged, 180,51,33 when untagged).
- The CDL-to-.cube generator round trip.
- signalstats gives values on a 10-bit scale for 10-bit input.
- The convention behind signalstats' HUEMED.
