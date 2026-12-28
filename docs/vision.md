# What EditKaro is

## The idea in plain words
You record a talking-head video in one long take: for example a review of the Ramayana movie. While
recording, you make mistakes and say lines again:
- you retake a line in the same recording;
- you stop halfway and start the sentence over;
- you fumble words, pause, and talk to yourself ("ek baar phir se").

Today you edit that by hand, and because of time, your videos don't get the edit you want: movie
clips, images, references and effects.

**EditKaro does the editing.** In five steps (phases), built one at a time:

| Phase | What it does | Status |
|---|---|---|
| 1. Clean cut | Removes the bad takes, fumbles, repeated lines and dead air. Keeps every line you said once, and the best take of every line you said twice. | **built** |
| 2. Learn a style | Measures how your favourite channels edit: how often they cut, when B-roll appears, memes, sound effects, music, zooms. | **built** |
| 3. B-roll | When you name something ("take the new Batman movie..."), shows it: a clip, an image, a still. Covers moments where your face doesn't look good. Leaves clear markers where a GIF or meme should go. | **built** |
| 4. Polish | Zooms, sound effects, music, text pop-ups and slow motion on pictures, matched to the style. | **built** |
| 5. Review and learning | A local page where you approve or swap every decision. Your corrections become rules for the next video. | **built** |

## Editing, not clipping
Your other tool, ClipKaro, keeps only the best moments of a long video and makes them into shorts.
**EditKaro keeps the whole video and makes it better.** Nothing you said once may be lost by accident.
When EditKaro isn't sure whether something is a mistake, it keeps it and asks you to check.

## Who does what
- **Claude is the editor.** It reads what you said (a compact list of the likely mistakes, not the
  whole raw transcript) and makes the judgment calls: which take stays, which stumble goes, and why.
  It writes them in a small file (`cut.json`).
- **The computer does the mechanics.** Python scripts and ffmpeg write down your words with their
  times, find the repeated lines, cut, render and export.

## What you always get: a first draft for a real editor (you)
Good editing is a matter of taste. So EditKaro never hands you a "final" video. It gives you:
1. **`clean.mp4`**: a preview of the clean cut you can watch anywhere;
2. **`review.md`**: every removal, numbered, the unsure ones first, with how to bring any of them back;
3. **a DaVinci Resolve timeline**: the same edit, where every cut is editable. A coloured
   [marker](glossary.md) sits at each cut (red = removed, yellow = unsure, please check), so
   you can jump from one to the next, undo a cut in a second, and add your GIFs and memes.

## What "good" looks like
A clean cut is good when:
- you watch `clean.mp4` and **nothing you meant to say is missing**;
- every line is said once, in its best take, in the order you said it;
- the jumps between pieces don't click or pop, and the pauses feel natural, not rushed;
- the few things EditKaro wasn't sure about are listed first, so checking takes minutes, not an hour.

Later, with all phases, it should feel like this (the **Batman example**). You say: *"Ab baat karte
hain nayi Batman movie ki, jahan Batman baarish mein chalta hai..."* Within half a second of
"Batman", the picture switches from your face to 3 seconds of Batman walking in the rain, from the
official trailer, then back to you. A whoosh plays as it comes in. At your joke right after, a blue
marker in Resolve says "GIF slot: slow clap, 2 s". You drop in your favourite slow-clap GIF from your
own folder. If EditKaro couldn't find the rain scene, it doesn't guess: a purple marker and a line in
your to-do list say "I couldn't find Batman in the rain: please add it at 4:31".

## What EditKaro doesn't do
- It doesn't post anything (that's PostKaro) or make shorts (that's ClipKaro; Phase 5 hands the
  finished video to it).
- It doesn't change what you said or make up lines. It reorders or shortens only when you ask ("story order", "make it 10 minutes"),
  and a live stream becomes one story of its best scenes.
- In a review it doesn't put memes in by itself: it marks where one would fit, and can place ones from your own folder. A gaming video
  is different: there it picks memes, sounds and music from its own library, each with its source.
- It doesn't download or reuse your reference channels' videos: in Phase 2 it only measures them.
- It doesn't decide copyright questions for you: it warns, you decide.
