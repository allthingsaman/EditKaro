# What you test before EditKaro's first stable release

You decided on 24 November 2026: Claude builds every phase in turn and tests each one itself on public videos
it downloads; you test everything here once you have recorded a raw video. Your notes under a failed box become
the fixes before the release. This list grows with each phase.

**The marks:**
- ✅ **Claude tested it**: the box is ticked, with how it was tested. Skip it, or glance at the result.
- 👀 **Quick look**: tested, but only on public videos or only by measurement: a short check from you.
- 🧪 **You must test it**: Claude couldn't (your footage, your eyes, DaVinci Resolve on your screen).

**Writing down a problem:** the video, the time (e.g. 3:12), what you saw, what you expected.

---

## Before you start

- **Record a raw video** on the Galaxy S25 (Pro Video: 4K, 24 fps, shutter 1/50, 1x lens, HDR10+ off; a clip-on
  microphone if you have one). Talk as you normally do; when you fluff a line, pause and say it again ("ek baar
  phir se" helps). A movie review of 10-20 minutes is ideal: it tests every phase.
- **DaVinci Resolve 21.2** is installed directly on Fedora (24 November). Start it once from the app menu.
- `python3 install.py` once in the EditKaro folder (Phase 2 added OpenCV, the scene finder and the text reader).

---

## Phase 1: the clean cut

- [ ] 🧪 **Your retakes are found.** "Edit this video: <path>". In `review.md`, every line you said twice keeps
  only the better take; nothing you said once is missing. Listen to `clean.mp4` start to end.
- [ ] 🧪 **Pauses and "um".** Long pauses are shortened, "um/uh" between sentences gone, no word cut in half.
- [ ] 🧪 **Your changes.** "Keep #3" brings a removed piece back; "remove 3:12 to 3:15" takes a stretch out.
- [ ] 🧪 **Resolve opens the timeline.** In Resolve: File > Import > Timeline > `resolve/timeline.otio` (and the
  edit copies on Linux). The clips are online, the coloured markers have their notes, it plays smoothly on this
  laptop.

## Phase 2: the style card

What it is: EditKaro measured how PJ Explained, BnfTV and ComicVerse edit their reviews (how often the picture
changes, how much of the time the face is on screen, how soon a named film appears, memes, zooms, text, sound
effects, music) and wrote it as a card: `styles/movie-review/style.md`. Later phases edit your videos in that style.
It runs when you ask ("make the style card", "add <channel> to the style card"); you never have to run it per video.

- [ ] 👀 **Does the card feel like those channels?** Read `styles/movie-review/style.md` (or say "show me the style
  card"). If something feels off ("they use fewer memes than that"), say so: Claude records your change with your
  reason. When it feels right, say "the card is right" (`--confirm`).
- [ ] 🧪 **A channel you'd add or drop.** "Add <channel> to the style card" shows you the channel first and measures
  only after your yes.

## Phase 3: B-roll

What it is: when you name a film, a person or a place, the viewer sees it. A short piece of the film's official
trailer, a picture or a stock shot covers your face for 2-4 s while you keep talking (track V2 in Resolve). Where your
face doesn't look good (turned away, out of frame, blurred), something fitting covers it. Jokes get a GIF slot
(a blue marker: you add the GIF, or EditKaro takes one from your meme folder when one clearly fits). **Nothing is
guessed:** when the right picture isn't found, a purple marker and a line in `todo.md` say what to add, and a weak
guess waits in `resolve/candidates.otio`. It runs when you ask ("add B-roll"), after the clean cut.

- [ ] 🧪 **The right film, the right moment.** Watch `preview.mp4`: at least 7 in 10 of the B-roll pieces are right,
  and none comes from the wrong film.
- [ ] 🧪 **Nothing guessed.** Every purple marker has its `todo.md` line; the placeholder card in the preview says
  what to add.
- [ ] 🧪 **In Resolve:** the B-roll sits on V2 at full quality, the purple and blue markers have their length and
  note, and `candidates.otio` imports.
- [ ] 🧪 **Face covers.** Where you look down at notes or turn away for more than a second, B-roll covers it when
  something fitting was found.
- [ ] 🧪 **Your meme folder** (optional): set `"meme_folder"` in settings.json (one folder per emotion: `facepalm/`,
  `shocked/` ...). A GIF slot is filled from it only when a file clearly fits.
- [ ] 🧪 **After a change.** "Keep #3" or "remove 3:12 to 3:15", then `broll --place` again: the B-roll moves with
  your words, with no new search.
- [ ] 🧪 **Credits and copyright.** `credits.md` lists every clip and picture with its source; the text for your video
  description is at its end.
- Not built yet: **inserts** (a film clip playing with its own sound between two of your lines) and **eyes closed**
  in the face check.
