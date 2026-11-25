# Ideas from an AI video-editing guide (evaluated 25 Nov 2026)

**What this is:** the owner found a 10-page guide on Instagram ("Claude = your video editor", an AI-editing creator; the PDF
is in the EditKaro folder, not part of the project). It describes editing Reels and talking-head videos with Claude
Code, ffmpeg, faster-whisper and an HTML animation tool. This page checks each of its ideas against EditKaro: is it
already here, does it fit, can it be built with EditKaro's own tools, and would it be an upgrade (never a downgrade).
**Status:** the owner said yes to the list (25 Nov 2026: "build them in your suggested order ... done in our way";
no extra libraries unless they give a better result). **All built (25 Nov 2026): 0.6.0 B2, B3, B5, B10, B12; 0.7.0 B1;
0.8.0 B4, B6, C1 (in the preview), C2; 0.9.0 B7, B8, B9, B11.** What was left for later is in
[future-enhancements.md](future-enhancements.md); D1-D3 too.

**EditKaro's goal, as the owner put it:** edit any kind of video, landscape or vertical, from a simple request; find
what it needs (YouTube and other sources); when it can't, ask the owner for exactly that and put it in itself; edit
the whole video.

---

## 1. The verdict in one table

| Idea from the guide | EditKaro today | Verdict |
|---|---|---|
| Word-level timing for every cut and effect | yes (Phase 1) | already here |
| One plan file every step reads; cuts on the frame grid | yes (`timeline.json`) | already here |
| Render picture and sound separately, then join (fixes drift) | yes (`render`) | already here |
| -14 LUFS, true-peak check | yes (`qa`) | already here; the two-pass method is better (B5) |
| Keep the last clean take; spoken retake cues removed | yes ("ek baar phir se" etc.) | already here |
| Learn a style from the best videos of a channel | yes, from the latest videos (Phase 2) | small upgrade (B11) |
| Publishing to Instagram / YouTube | PostKaro | already here (separate tool) |
| **Storyboard before rendering**, with 3 edit directions and 3 hooks to choose from | no (plans are applied, then rendered) | **adopt** (B1) |
| **Say edits out loud while filming** ("zoom on my hand", "show the website here") | no | **adopt** (B2) |
| **Your own clips named in speaking order** (`01-website.mp4`) | partly (a meme folder; an own copy of a film) | **adopt, extended** (B3) |
| **QA that re-checks the final file**: every joint re-heard, sync, frames around cuts, a score | partly (loudness, peaks, clicks, files) | **adopt** (B4) |
| **Whoosh peak at least 0.15 s before the next word; effects ducked under speech** | no: an effect's loudest point lands *on* the word | **adopt: a real fix** (B5) |
| Captions: 1-3 words, the current word highlighted; hidden when big text says the same | no captions at all | **adopt** (B6) |
| Layouts: split screen, face in a bubble, face only, full-frame B-roll with a label; 9:16 safe zone measured | 16:9 only: full-frame B-roll, a side box | **adopt for any orientation** (B7) |
| Intake: probe HDR, a 1-frame-a-second contact sheet Claude looks at | probe yes, no look at the raw footage | **adopt** (B8) |
| Sound effects synthesised in Python (royalty-free) | effects only from your folder | adopt as defaults (B9) |
| Generated B-roll prompt formula | no | adopt only as a **prompt for you** in `todo.md` (B10) |
| Brand fonts in a fonts folder | fixed fonts | small upgrade (B12) |
| Motion graphics in HyperFrames (HTML + GSAP, Node.js, headless Chrome) | static text pictures | **adapt with our own tools** (C1) |
| Letter-level forced alignment with PyTorch (MMS_FA) | no | **adapt with our own tools** (C2) |
| Measuring text widths in a headless browser (Playwright) | we draw text ourselves, so sizes are known | not needed (C3) |
| Avatar videos (TTS, voice clone, lip-sync avatar) | no | **not for EditKaro** (D1) |
| Generated hooks and B-roll in Veo / Runway / Higgsfield | no | not for EditKaro (D2), except the prompt (B10) |
| Original music generated to picture | your licensed music folder | not for EditKaro (D3) |
| Client editing by scraping Instagram profiles | no | not for EditKaro (D4) |
| Short-form rules (hook text within 1 s, nothing still over 3 s) | long-form playbook | only for vertical/short versions (B7) |

---

## 2. Already in EditKaro (the guide confirms our choices)

- **Word timing, one plan file, the frame grid.** Every cut and B-roll in EditKaro sits on word times and on frames
  of `timeline.json`; the Resolve files, the preview and the review studio all read that one file.
- **Picture and sound rendered apart, then joined.** The guide saw 0.77 s of drift when both went through one ffmpeg
  graph; `render` already writes the picture (no sound) and the sound separately and joins them with a copy.
- **Loudness -14 LUFS and the true-peak check after encoding** (`render`, `qa`).
- **The last clean take** and **spoken retake cues** removed (`data/retake_cues.txt`), and the silence before the first
  word trimmed (the guide's "hook opens on dead air").
- **A style learned from real videos** (Phase 2's style card), **a review before posting** (the review studio,
  PostKaro), **posting** (PostKaro).

---

## 3. Worth adopting (upgrades, in order of value)

Each one keeps everything EditKaro does today; where it changes a default, there is a way back.

### B1. A storyboard before rendering, with choices
- **The guide:** "3 edit directions and 3 hook options" in one message; after the pick, a storyboard page: numbered
  beats with the time, the exact words, the layout, a still with every caption and graphic drawn where it will be,
  the sound effects and why. You answer by beat number ("Beat 4: full screen"). Nothing renders until "approved".
- **EditKaro today:** Claude plans (cut.json, plan.json, polish.json), code builds, then a preview renders (minutes for
  a long video), and the review studio comes after the render.
- **What we'd build:** a `storyboard` step between planning and rendering. Before it: Claude offers 3 directions
  (for example "tight and punchy", "calm and personal", "documentary") and 3 openings (hooks) in plain words; the
  owner picks. Then a storyboard page in the review studio: one row per beat (a section, a B-roll, a punch-in, a
  pop-up), each with a still frame from the raw video with the planned picture, text and box drawn on it (Pillow:
  no render), the words, the sound and why. "Approve" or "Beat 7: no zoom" changes the plan; the render starts only
  after "approved".
- **Why it's an upgrade:** wrong edits are caught before the slow part; choices up front fit "a simple request"; the
  studio already exists to show it. **Effort:** medium. **Way back:** skip the storyboard ("just render it").

### B2. Spoken edit instructions while filming
- **The guide:** "Say the edits out loud ('zoom in on my hand', 'show the website here'), then pause. Claude turns
  spoken instructions into edits and cuts the instructions out."
- **EditKaro today:** spoken *retake* cues are found and removed; spoken *instructions* are not understood.
- **What we'd build:** a list of instruction phrases, like the retake cues, in Hindi, Hinglish and English
  (`data/edit_cues.txt`: "yahan zoom karo", "yahan trailer dikhana", "screen recording lagana", "text likhna",
  "isko slow karo", "show ... here" ...). `takes` marks them; the B-roll and polish plans read them as instructions
  ("L23: show the Pushpa trailer here"), and the instruction itself is cut out of the video.
- **Why:** the owner directs the edit while recording, in their own words; it is the simplest possible "prompt".
  **Effort:** small to medium. **Way back:** an instruction is only acted on when it is clearly one (Claude reads it).

### B3. Your own files, placed by themselves ("ask, then put it there")
- **The guide:** "Name screen recordings in speaking order: 01-website.mp4, 02-dashboard.png."
- **EditKaro today:** what it can't find becomes a purple marker and a `todo.md` line; you add it in Resolve by hand.
- **What we'd build:** a project inbox, `output/<project>/mine/`. (1) Files named for a purple marker (`P8.mp4`,
  `P8.jpg`) or a GIF slot (`G3.gif`) are placed there by `broll --place`, with the same rules as found B-roll.
  (2) Files named in order (`01-website.mp4`) are matched by the planner to the lines that talk about them. `todo.md`
  says exactly which name to give each file.
- **Why:** it closes the loop of the owner's goal: EditKaro finds what it can, asks for the rest, and puts it in itself.
  **Effort:** small. **Way back:** nothing changes when the folder is empty.

### B4. QA that checks the final file, with numbers
- **The guide:** re-transcribe every kept piece and joint of the final file; no repeated, clipped or masked word; A/V
  sync within 10 ms; the 3 frames on each side of every cut; the hook; "score it out of 10, fix anything under 9.5";
  the numbers in `VERIFY.md`.
- **EditKaro today:** `qa` checks lengths, cuts inside words, loudness, peaks, black frames, clicks, the Resolve files,
  B-roll and polish files.
- **What we'd build:** (1) **every joint re-heard**: the speech model transcribes a second on each side of every cut in
  the final sound and compares with the words that should be there (catches a half-word left behind or a word lost
  under an effect); (2) a **sync check** (the final sound against the voice, piece by piece); (3) a **contact sheet of
  the frames around each cut** (flash frames, wrong overlay) for Claude to look at; (4) the **hook check** (what is
  on screen and said in the first 15 s); (5) a score and the numbers in `qa.txt`.
- **Why:** the guide's most time-consuming mistakes are found by these. **Effort:** medium (the re-hearing reuses the
  speech model; ClipKaro's "careful listening" does similar work).

### B5. Sound effects that never swallow a word
- **The guide:** "Keep a whoosh's peak at least 0.15 s before the next word" ("Plugin" became "lagin"); duck effects
  about 6 dB while the voice is active; two-pass loudness per version.
- **EditKaro today:** `polish` puts an effect's loudest point exactly *on* the word it marks: a whoosh or a boom can
  mask that word's first sound. (Our own sound research says the same, `docs/knowledge/sound.md`, rules S1-S3.)
- **What we'd build:** a whoosh peaks 0.15 s before the word; an impact lands on the word but is ducked under the
  voice; effect levels by loudness, not peak; the two-pass loudness on the final mix (already proposed).
- **Why:** a real defect today. **Effort:** small.

### B6. Captions
- **The guide:** 1-3 words at a time, the current word highlighted in the accent colour; at the seam in a split
  layout, low on a dark box in full frame; hidden while big on-screen text says the same thing.
- **EditKaro today:** no captions; no captions file.
- **What we'd build:** a captions file (`.srt`) for YouTube always (EditKaro has every word's time); burned-in captions
  when asked, or by default for vertical videos, adapted from ClipKaro's captions (same owner); hidden under text
  pop-ups that say the same.
- **Why:** many viewers watch muted, and second-language viewers understand more with text (our research).
  **Effort:** medium.

### B7. Any orientation: vertical as well as landscape
- **The guide:** 9:16 layouts (split: graphics on top, you below in a rounded card; a full-frame demo with your face in
  a circle; face only; full-frame B-roll with a short label), a measured safe zone (text inside x 90-930, y 200-1560
  on 1080x1920, nothing under the like / comment buttons), and versions per platform.
- **EditKaro today:** nothing in the code assumes 16:9, so a vertical recording may largely work, but it is untested,
  and there are no vertical layouts or app-button safe zones.
- **What we'd build:** test a vertical recording end to end; vertical safe zones for text and captions; the split and
  face-bubble layouts (ClipKaro has a facecam/split layout to adapt); the short-form rules (hook text in the first
  second, nothing still for over ~3 s) for vertical and short videos only.
- **Why:** the owner's goal says "landscape or vertical". **Effort:** medium to large.

### B8. Claude looks at the raw footage
- **The guide:** at intake, probe every file (frame rate, HDR, sound) and make a 1-frame-a-second contact sheet that
  Claude looks at.
- **EditKaro today:** Claude reads the words, not the pictures (except the B-roll judge and the style card).
- **What we'd build:** a contact sheet of the owner's raw video (one frame every few seconds, in sheets) for the kinds
  of video where the picture carries the story (vlog, tutorial, gaming, documentary); HDR and phone Log found at
  intake (ties in with the "fix bad picture" proposal).
- **Why:** "edit any kind of video" needs knowing what is on screen, not only what is said. **Effort:** small to
  medium (images cost Claude usage, so only where needed).

### B9. Built-in sound effects made in code
- **The guide:** pops, ticks, whooshes, chimes and impacts synthesised in Python, royalty-free by construction.
- **EditKaro today:** effects only from your sounds folder (ClipKaro's Mixkit set today).
- **What we'd build:** a small built-in set made with numpy, used only when your folder has nothing of that kind.
  **Effort:** small. **Way back:** your own sounds always win.

### B10. A generation prompt for B-roll nobody can find
- **The guide:** a prompt formula for text-to-video tools ("[format], [camera], [time and light], [who] [doing what],
  [the one action], [ending pose]; mouth closed, no logos, no text on screen, ambient sound only").
- **EditKaro:** for each purple marker, `todo.md` would also carry a ready prompt in that formula, so you can make the
  shot in a tool of your choice and drop the file into the inbox (B3). EditKaro itself doesn't call paid generators.
  **Effort:** tiny.

### B11. The style card from a channel's best videos
- **The guide:** learn a style from the best-performing videos (the outliers), not just any.
- **EditKaro:** Phase 2 measures the latest videos. An option to measure the most-viewed ones instead. **Effort:**
  small. **Way back:** "latest" stays the default unless you choose.

### B12. Your brand fonts
- **The guide:** brand fonts in a fonts folder. **EditKaro:** fonts in `brand/fonts/` used for pop-ups when present.
  **Effort:** tiny.

---

## 4. Good ideas, built with EditKaro's own tools instead

### C1. Motion graphics (the guide: HyperFrames, HTML + GSAP rendered to transparent WebM)
That needs Node.js and a headless Chrome: a second technology stack EditKaro doesn't have. The effect it gives (text
and graphics that animate in and out, icons, lower thirds) can come from what EditKaro already uses:
- in the preview, the pop-up pictures animated by ffmpeg (a quick scale-in, slide or fade: "the pop animation" already
  listed as not built in Phase 4);
- in DaVinci Resolve, its own animated titles (Fusion titles), set by the one-click script, so they stay editable
  there: the "full Resolve" direction the owner chose.

### C2. Finding restarts the transcript hides (the guide: PyTorch forced alignment at letter level)
PyTorch is a large extra download (hundreds of MB for the processor build, a few GB with NVIDIA support), and EditKaro
deliberately runs without it (ONNX models). The same problem ("main ne... maine
kiya" written as one clean phrase) can be caught by B4's re-hearing of every joint and by checking the sound's energy
around each cut, with the speech models EditKaro already has.

### C3. Measuring text in a headless browser (the guide: Playwright)
Not needed: EditKaro draws its text itself (Pillow), so every box's real size is already known when it is drawn.

---

## 5. Not for EditKaro

(The owner, 25 Nov 2026: D1-D3 go to [future-enhancements.md](future-enhancements.md), each with how we could do it
later; they need paid services or bigger computers.)

- **D1. Avatar videos** (a script read by a cloned voice, a generated presenter lip-synced to it): a different product
  (no raw footage to edit), paid services, and voice cloning belongs to the separate GTA 6 dub project.
- **D2. Generated hooks and B-roll** (Veo, Runway, Higgsfield, driven through their websites): paid credits, fragile
  website automation, and it goes against EditKaro's "nothing guessed, official sources first". Only the prompt
  (B10) is useful.
- **D3. Generated original music:** a different technology; EditKaro keeps to your licensed music folder.
- **D4. Client editing by scraping Instagram profiles:** EditKaro edits your own videos; learning a style from
  channels is Phase 2's job (from YouTube).
- **Publishing tips:** PostKaro already handles posting.

---

## 6. Beyond the guide: what the owner's goal still needs

- **"Edit the whole video entirely":** today some things are left for you in Resolve (purple markers, GIF slots,
  dips to black). B3 (+B10) lets EditKaro ask for exactly the file it needs and place it itself.
- **"Any kind of video":** the editing playbook (0.5.1) gives each kind its rules; B8 lets Claude see footage where
  the picture matters; B2 lets you direct it in your own words.
- **"Landscape or vertical":** B7.

The earlier proposals (24 Nov, still waiting for your yes) fit alongside: fixing bad picture, the sound upgrade,
tightness per kind of video, YouTube extras (chapters, captions file, export settings) and a Lua fallback for the
one-click script.

## 7. A suggested order

1. Small and valuable: **B5** (effects never swallow a word), **B3** (your files placed by themselves), **B2** (spoken
   instructions), **B10**, **B12**.
2. **B1** (the storyboard before rendering).
3. **B4** (QA on the final file) and **B6** (captions).
4. **B7** (vertical) and **B8** (looking at the footage), **B9**, **B11**.

Each as its own version, with tests and the docs, after your yes.
