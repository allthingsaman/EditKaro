# Future enhancements

Ideas for later: worth having, but not in the current build list. Each one says why it waits and **how we could do
it** when the time comes. What *is* planned next (the storyboard, captions, vertical videos ...) is in
[roadmap.md](roadmap.md#next-versions); where most of these ideas came from: [ideas-from-ai-editor-guide.md](ideas-from-ai-editor-guide.md).

Nothing here is promised. When one becomes worth it, it goes to the roadmap with your yes.

---

## 1. Avatar videos and voice cloning

**What:** a video made without filming: a script read in your cloned voice, and a presenter (you, or an avatar)
whose lips move with it. A smaller use for EditKaro: **fixing a word** you said wrong, or adding a missing line,
in your own voice, without recording again.

**Why it waits:** the models that do this well are too big for the laptop (4 GB of video memory), so it means paying
for an online service or renting a cloud graphics card. And it is a different product: EditKaro edits footage you
filmed; an avatar video has no footage.

**How we could do it:**
1. **Your voice, with your consent.** You record 1-3 minutes of clean speech once; that sample is used only for
   your voice, never anyone else's.
2. **Where the voice is made:** either a paid voice service (you put your own key in `~/.cache/editkaro/keys.json`;
   EditKaro shows the cost before every use), or an open voice model on a rented cloud graphics card, paid by the
   hour. The GTA 6 Hindi dub project is comparing voice models now: if one of them runs well on the laptop, voice
   fixes could come from it for free.
3. **A pronunciation check, for Hindi and Hinglish:** voice models often get Hindi words wrong. Every made line is
   written down again by EditKaro's own speech model and compared with the words it should say; a line that doesn't
   match is not used.
4. **Only short fixes in a real video:** the made line goes on its own track with a marker ("made voice: check"),
   so you hear and approve every one in the studio.
5. **Lips last:** a lip-sync service (or a cloud model) moves the mouth to the approved sound only, for the seconds
   that changed. A full avatar video would be a separate tool, not part of EditKaro.
6. **Honest labels:** YouTube asks creators to mark realistic altered or made content; EditKaro would remind you
   and add a line to the description.

---

## 2. Made B-roll and hooks (text-to-video)

**What:** a shot nobody can find (a place, a thing, a mood) made by an AI video tool.
**Today:** `todo.md` gives a ready prompt for such shots (things and places only, never a real film's scene or a real
person), and you can drop the file you made into `mine/` (it is placed by itself).
**Why it waits:** the good tools are paid per second, and driving their websites automatically breaks often.
**How we could do it:** an optional connection to one tool's official programming interface (not its website), with
your own key; the cost shown before each shot; the same rules as today (never a real person or film); the made shot
labelled "made" in `credits.md`.

---

## 3. Made background music

**What:** music written for the video (the right length, ending on the beat).
**Today:** your own licensed music folder.
**Why it waits:** a different kind of model, and the free ones are big and slow on a laptop.
**How we could do it:** a music service with a commercial licence, or a small open model if one becomes good enough to
run on 4 GB; the music still goes through the same ducking under your voice.

---

## 4. Voice cleanup (noise and room echo)

**What:** take out fan noise, traffic and room echo from your voice.
**Why it waits:** most phone recordings are clean enough, and a cleaner that is too strong makes the voice sound
underwater.
**How we could do it:** DeepFilterNet3 (open, runs on the processor in about real time) before the loudness step,
only when the noise is measured above a set level, and an A/B test in the studio first so you choose by ear.

---

## 5. Fixing bad picture by itself

**What:** a dark or yellow recording brought back to normal (exposure, white balance), and phone HDR made to look
right.
**Today:** the playbook tells Claude what to notice and report; the fix is done in Resolve by hand.
**How we could do it:** measure the face's brightness and colour in a few frames (the face check already finds it),
then set a gentle correction in Resolve through the one-click script (the Color page's primary wheels), so you can
still change it. HDR and Samsung Log: a conversion when the edit copies are made.

---

## 6. Tightness per video

**What:** how short the pauses are cut, set per kind of video (tight for explainers, loose for vlogs and podcasts).
**Today:** one setting for all videos (`max_pause`, `pad`); a video can be loosened with `keep_pauses`.
**How we could do it:** a `"tightness"` in project.json (tight / normal / loose), its numbers from the playbook, and a
blind A/B test in the studio to check it sounds right.

---

## 7. Smaller ones

| Idea | How we could do it |
|---|---|
| **YouTube retention in the studio** (where viewers left) | PostKaro reads YouTube's numbers; the studio shows them over the strip, so the next edit learns from the drop-offs |
| **Inserts** (a film clip with its own sound between two lines) | a B-roll kind that also places the clip's sound on A1 and pushes the voice later; rules from the playbook (never over a punchline) |
| **"Eyes closed" in the face check** | a blink detector on the face crops; long closed eyes become a stretch to cover with B-roll |
| **Split screens** (you and the film side by side) | a polish layout like the side box, with both pictures cropped to half the frame |
| **A Lua version of the one-click script** | only if the free Resolve refuses the Python script on some computer: the same steps in Lua, which every Resolve runs |
| **Chapters and the description written for you** | from the sections in polish.json and `credits.md`, handed to PostKaro |
| **Animated titles in Resolve** (the pop-ups as Resolve's own text, still editable there) | the one-click script inserts a Fusion title per pop-up and sets its words; needs trying inside Resolve first (the preview already animates them) |
| **The frames around each cut and one score** | compare the last frame before and the first after each cut (a tiny head move without a zoom looks like a glitch); sum every check into one number for the report |
| **More vertical layouts** (the speaker small in a bubble over a full-screen clip; a split screen with the face moved into the lower half) | a second copy of V1 on a higher track, scaled into a circle or half (the preview by ffmpeg, Resolve by the one-click script's zoom and position); first test the band layout on your own vertical videos |
| **More languages** | only Hindi, Hinglish and English for now, on purpose |
