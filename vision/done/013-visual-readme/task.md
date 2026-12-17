# 013: A README you can see

- **Status:** done (17 Dec 2026)
- **Kind:** docs (the GitHub page)
- **Asked:** 2026-12-17, your message after the 11 phases were built
- **Approved:** 2026-12-17, "You have to make GIF of before and after ... with blur, without blur, with background
  text, without background text, without b-rolls, with b-rolls ... GIF and photos" (no task needed for README work
  from now on; this one kept)
- **Spec:** [spec.md](spec.md)
- **Comes before:** the next release (yours to make) and your push to GitHub

## What you want
"Before we make a new release and push it on GitHub, I want my README to be updated and have a visual representation
of EditKaro."
- **Like ClipKaro and Vidur:** "It was all visually focused because I preferred photos, GIF, visual representation of
  software instead of just writing about it."
- **A mascot**, like ClipKaro's bird and Vidur's counsellor.
- **The raw clip on one side, the edited one on the other**, and with that, a demo of every feature.
- **The library:** "a screenshot of that database and put that on GitHub".

## Why
- Today's README (2.0.0 on GitHub) is text only: not one picture.
- ClipKaro's README shows real output in every section (GIFs, raw on the left, the clip on the right); Vidur's opens
  with his picture and a GIF of real posts. EditKaro should look like the same family.
- Since 2.0.0, much was built that a picture explains better than words: the storyboard before B-roll with its purple
  cards, the library, the critic's score.

## Done when
1. The README opens with the mascot, the badges, one bold line and a GIF: your raw recording on the left, the finished
   edit on the right, playing in step, the removed retakes marked on a timeline.
2. Every main feature has a picture or a GIF of **real EditKaro output** (not mock-ups), with a line under it saying
   so: the clean cut, the plan, the storyboard before B-roll, B-roll, the finishing touches (zooms, words, moving
   graphics, sounds, the TV beep), the blur, the gestures, the critic, DaVinci Resolve, the library.
3. The library's database is shown as a real screenshot.
4. A "How it works" picture shows the steps and your three yeses.
5. One script (`docs/media/make_demos.py`) makes the GIFs again from the projects on this laptop, like ClipKaro's.
6. The text stays simple and short; the details stay in `docs/`. Each picture has a full description for people who
   can't see it.
7. Nothing is pushed: you read it on your laptop first, then release and push yourself.

## Result
Built 17 Dec 2026 on `develop`, in the same window (README work needs no fresh window).
- **The README** opens with the badges and a before/after GIF of six features, then "See it work": one section per
  feature, each with a real picture: the clean cut, B-roll, words behind your head, the blur, effects on your hands,
  a pile of photos, moving graphics, the cold open and the TV beep, the storyboard before and after B-roll, the critic,
  the library; then "How it works" as a picture with your three yeses. The old text is kept, shorter.
- **`docs/media/`:** 9 GIFs (1.6-6.2 MB, 32 MB in all, silent, 800 px wide, labels burned in) and 5 pictures, made by
  `docs/media/make_demos.py` from the test video's project on this laptop (the library pictures by hand: see its top).
- **The mascot** waits for you: the README has its place ready (a comment at the top); Claude gave you the prompt.
- Way back: the README and `docs/media/` are plain files; `git revert` of the commit.
