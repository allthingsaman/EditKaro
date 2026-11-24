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
trailer or a licensed scene, a picture or a stock shot covers your face for 1-4 s while you keep talking (track V2
in Resolve). Where your face doesn't look good (turned away, out of frame, blurred), something fitting covers it.
Jokes get a GIF slot (a blue marker: you add the GIF, or EditKaro takes one from your meme folder when one clearly
fits). **Nothing is guessed:** when the right picture isn't found, a purple marker and a line in `todo.md` say what
to add and why; a likely match the judge wasn't sure of waits in `resolve/candidates.otio`. It runs when you ask
("add B-roll"), after the clean cut.

**How Claude tested it (24 Nov 2026):** a public 5:37 Hinglish conversation with Anurag Kashyap about films on
break-ups (output/anurag-films): the clean cut, then the plan (25 items: films, people, a disclaimer card), the
search, two judges, placing, the preview, the Resolve files and the quality check. **12 placed, all from the right
film or the right person** (checked frame by frame in the preview); 5 likely matches wait in candidates.otio; 8 not
found (the documentary he quotes isn't on YouTube; no free photos of Aarti Bajaj or Abhishek Upmanyu). The trial
found and fixed: official trailers of other films coming back for a search (now a result must name the film, and
no other year), licensed clip channels counted as unofficial, B-roll dropped when it touched its neighbour, the
to-do list not saying why, and long placeholder cards.

- [x] ✅ **Only the right film.** Official trailers of other films ("Regretting You" for The Roses, The Roses (2025)
  for The War of the Roses (1989)) no longer come back; the judges rejected the rest (a Malayalam film also called
  "Marriage Story", the wrong couple in The Roses' trailer, a photo of someone else). *Tested on the trial and in
  `tests/`.*
- [ ] 👀 **The right moment.** Watch `preview.mp4` of your own video: at least 7 in 10 of the B-roll pieces fit what
  you say at that moment (the trial: 12 of 12 from the right film; whether each fits the line is your call).
- [x] ✅ **Nothing guessed.** Every purple marker has its `todo.md` line with the reason (nothing found, the judge's
  reason for rejecting, or "a likely match waits"); the placeholder card in the preview says what to add.
- [x] ✅ **Names said quickly.** Three films named in a row get a quick montage, 1 s each (the trial: Marriage Story,
  Blue Valentine, Kramer vs. Kramer at 0:06-0:10).
- [ ] 🧪 **In Resolve:** the B-roll sits on V2 at full quality, the purple markers have their length and note, and
  `candidates.otio` imports. *Claude checked the files (they read back, 50 + 12 clips, 18 markers); not opened
  in Resolve.*
- [ ] 👀 **Letterboxed trailers** keep their black bands (a widescreen trailer in your 16:9 video, as review channels
  show them). Say so if you'd rather have them zoomed to fill the frame (the sides are then cut off).
- [ ] 👀 **Watermarks:** licensed clip channels (Movieclips) put a small logo in a corner; the judge notes it.
  Acceptable for you?
- [ ] 🧪 **Face covers.** Where you look down at notes or turn away for more than a second, B-roll covers it when
  something fitting was found. *The trial was a two-camera interview, so the face check found the guest's shots,
  not real problems: it needs your own single-camera video.*
- [ ] 🧪 **Your meme folder** (optional): set `"meme_folder"` in settings.json (one folder per emotion: `facepalm/`,
  `shocked/` ...). A GIF slot is filled from it only when a file clearly fits. *The trial had no jokes that needed
  a GIF.*
- [x] ✅ **After a change.** `broll --place` again puts everything back with no new search (the trial: placed four
  times); a re-cut moves the B-roll with its words (`tests/`).
- [x] ✅ **Credits.** `credits.md` lists every clip and picture with its source, the stretch used and its licence,
  and a line for your video description naming the films ("Marriage Story (2019), Blue Valentine (2010) ...").
- [ ] 👀 **Free keys** (optional): with a TMDB key (film stills, posters) and a Pexels or Pixabay key (stock video),
  more items are found. The trial ran without them.
- Not built yet: **inserts** (a film clip playing with its own sound between two of your lines) and **eyes closed**
  in the face check.
