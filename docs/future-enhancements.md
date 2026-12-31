# Future enhancements

Ideas for later: worth having, but not in the current build list. Each one says why it waits and **how we could do
it** when the time comes. What *is* planned next (the storyboard, captions, vertical videos ...) is in
[roadmap.md](roadmap.md#next-versions); where most of these ideas came from: [ideas-from-ai-editor-guide.md](ideas-from-ai-editor-guide.md).

Nothing here is promised. When one becomes worth it, it goes to the roadmap with your yes.

---

## 1. Editing any kind of video: one general layer, then a layer per kind

**What it is (the owner, 25 Nov 2026):** EditKaro should edit any video well: one general way of editing that fits
every video, then what is special to each kind: movie reviews, gameplay, news, vlogs, podcasts, tutorials, films and
more. For example, in gameplay, when the streamer makes a joke or reacts, their webcam grows big for a moment. The
owner will give reference videos of each kind, edited the way they like, for EditKaro to learn from.

**What EditKaro has today:**
- **The general layer:** `data/editing-playbook.md`, "Universal" (what decides a cut, pauses and retakes, jump cuts,
  B-roll, zooms, text, opening and ending, sound, picture), researched from editors' guides and tutorials (0.5.1).
- **Written rules for 9 kinds** (talking head, review, vlog, tutorial, explainer, podcast, gaming, documentary, short
  story) and for vertical videos; Claude reads the section for the video's kind (project.json `"genre"`).
- **A learned style card for one kind only: movie reviews** (measured from three Hindi movie-review channels). The
  measuring itself (`style`) works on any channel, but it measures a review's habits: how much face, film clips,
  memes, punch-ins, pop-ups, sounds and music.
- **A gaming card (EK-037):** `style gaming` measures gaming videos you like (how often, how large, how fast the player's face gets large, the game
  closer, memes, stopped pictures, black cuts) and changes only the lines you say yes to ([phase-2-style-card.md](phase-2-style-card.md), section 11).
- **Not there yet:** news as a kind; learned cards for the other kinds (podcast is planned, its place in the code is ready); the tools some kinds
  need (below).

**How we could do it:**
1. **Your reference videos per kind** (2-3 each, edited the way you like: a gameplay video, a news bulletin ...).
   Phase 2 measures each kind into its own card (`styles/gaming/`, `styles/news/` ...); a card speaks only for its
   kind, and the general layer stays under every card (a kind adds rules, never removes the general ones, such as
   "never cut a line said only once").
2. **Measure what matters for that kind** (new measures for the style card): for gameplay, when and how big the webcam
   grows, how loud the game is under the voice, zooms into the game, score or kill-feed pop-ups; for news, name and
   place lower thirds, headline bars, how long each shot lasts, maps and archive shots, music or none.
3. **The tools each kind needs** (new code), for example:
   - **gameplay:** find the webcam box by itself (ClipKaro already does this for its facecam layout); on a joke, a
     laugh or a big reaction (moments both apps already hear: laughter, a raised voice), enlarge the webcam (to half
     the screen, or full screen for 1-3 s), in the preview and in Resolve (the clip's zoom and position); keep the
     game's sound under the voice; zoom into what happens in the game (ClipKaro's event finder);
   - **news:** names and places as lower thirds from the transcript, a headline bar for each story, date and place
     cards, locator maps, archive footage labelled as archive, a neutral pace, no memes or sound effects;
   - **films and short films:** scene by scene with continuity, J and L cuts, a colour look per scene, music shaped to
     the scenes: a bigger step, after the others.
4. **Test each kind** on one of your videos, and compare the choices in the studio's blind A/B tests.

## 2. Avatar videos and voice cloning

**What:** a video made without filming: a script read in your cloned voice, and a presenter (you, or an avatar)
whose lips move with it. A smaller use for EditKaro: **fixing a word** you said wrong, or adding a missing line,
in your own voice, without recording again.

**Since December 2026 (EK-047) the first part is there:** a copy of your own voice on a 4 GB card, with your permission, and every line checked by the speech model ([your-voice.md](your-voice.md)). Fixing a single word inside a real video, and the lips, still wait. What follows was written before.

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

## 3. Made B-roll and hooks (text-to-video)

**What:** a shot nobody can find (a place, a thing, a mood) made by an AI video tool.
**Today:** `todo.md` gives a ready prompt for such shots (things and places only, never a real film's scene or a real
person), and you can drop the file you made into `mine/` (it is placed by itself).
**Why it waits:** the good tools are paid per second, and driving their websites automatically breaks often.
**How we could do it:** an optional connection to one tool's official programming interface (not its website), with
your own key; the cost shown before each shot; the same rules as today (never a real person or film); the made shot
labelled "made" in `credits.md`.

---

## 4. Made background music

**What:** music written for the video (the right length, ending on the beat).
**Today:** your own licensed music folder.
**Why it waits:** a different kind of model, and the free ones are big and slow on a laptop.
**How we could do it:** a music service with a commercial licence, or a small open model if one becomes good enough to
run on 4 GB; the music still goes through the same ducking under your voice.

---

## 5. Voice cleanup (noise and room echo)

**Built in 0.10.0** (`python run.py voice`, `render` does it by itself): a noisy recording's voice is cleaned with
DPDFNet, the model you chose by ear. **Still to come:**
- **a noisy stretch inside one long recording** (today a whole file is cleaned or not): measure the background
  minute by minute and clean only the noisy stretches, blending at their edges;
- **people talking right next to you** stay a little (no one-microphone model removes them fully): a model that
  follows your lips to pick out your voice (ClearerVoice's AV_MossFormer2_TSE, 3-4 GB with PyTorch), only if needed;
- **room echo** (a bare room): not measured yet;
- **an A/B in the studio** (cleaned / not, and how strong), so you can choose per video by ear.

---

## 6. Fixing bad picture by itself

**What:** a dark or yellow recording brought back to normal (exposure, white balance), and phone HDR made to look
right.
**Today:** the playbook tells Claude what to notice and report; the fix is done in Resolve by hand.
**How we could do it:** measure the face's brightness and colour in a few frames (the face check already finds it),
then set a gentle correction in Resolve through the one-click script (the Color page's primary wheels), so you can
still change it. HDR and Samsung Log: a conversion when the edit copies are made.

---

## 7. Tightness per video

**What:** how short the pauses are cut, set per kind of video (tight for explainers, loose for vlogs and podcasts).
**Today:** one setting for all videos (`max_pause`, `pad`); a video can be loosened with `keep_pauses`.
**How we could do it:** a `"tightness"` in project.json (tight / normal / loose), its numbers from the playbook, and a
blind A/B test in the studio to check it sounds right.

---

## 8. Smaller ones

| Idea | How we could do it |
|---|---|
| ✅ **YouTube retention** (where viewers left) | built 31 Dec 2026 (SH-004): PostKaro reads YouTube's numbers, `python run.py viewers` and the watch page show them over your edit ([usage.md](usage.md)) |
| **Inserts** (a film clip with its own sound between two lines) | a B-roll kind that also places the clip's sound on A1 and pushes the voice later; rules from the playbook (never over a punchline) |
| **"Eyes closed" in the face check** | a blink detector on the face crops; long closed eyes become a stretch to cover with B-roll |
| **Split screens** (you and the film side by side) | a polish layout like the side box, with both pictures cropped to half the frame |
| **Animated titles in Resolve** (the pop-ups as Resolve's own text, still editable there) | the one-click script inserts a Fusion title per pop-up and sets its words; needs trying inside Resolve first (the preview already animates them) |
| **The frames around each cut and one score** | compare the last frame before and the first after each cut (a tiny head move without a zoom looks like a glitch); sum every check into one number for the report |
| **More vertical layouts** (the speaker small in a bubble over a full-screen clip; a split screen with the face moved into the lower half) | a second copy of V1 on a higher track, scaled into a circle or half (the preview by ffmpeg, Resolve by the one-click script's zoom and position); first test the band layout on your own vertical videos |
| **Dips to black placed by the button** | Resolve's scripting can't add transitions; a short black clip with a fade on its own track could stand in (needs trying in Resolve) |
| **Burned-in captions on vertical videos from Resolve** | the button could bring in `resolve/captions.srt` as a subtitle track and set the Deliver page to burn them in (SetRenderSettings has ExportSubtitle / SubtitleFormat "BurnIn"); needs trying in Resolve |
| **Knowing the export is done without looking for it** | Resolve's Deliver page can run a script when a render job ends; it could tell EditKaro, but the owner's free Resolve lets scripts write no file (research.md 15-16), so `final` looks for the file instead |
| **More languages** | only Hindi, Hinglish and English for now, on purpose |
