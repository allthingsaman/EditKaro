---
name: style-card
description: EditKaro Phase 2. Measure how the owner's favourite channels edit (cut rhythm, how much the host's face is on screen, B-roll mix, how soon a named film appears, memes, zooms, text pop-ups, sound effects, music) and write a style card (styles/<niche>/style.json + style.md) that later phases follow. Use when the owner asks to make, update or check a style card, to "learn how <channel> edits", or to add a reference channel or video.
---

# Style card (Phase 2)

Everything runs from the repo root with `python run.py style <niche> ...` (the first niche is `movie-review`).
The full spec is `docs/phase-2-style-card.md`. Claude never watches video: code measures, and you read one short
line per shot plus contact sheets.

## 1. Channels (only with the owner's yes)
Never download anything from a channel the owner hasn't confirmed. Find the channel (a YouTube search), show the
owner its name, link and latest 3 titles, and wait for yes. Then:
```
python run.py style movie-review --add "https://www.youtube.com/@Handle"
```
`styles/<niche>/sources.json` already holds the confirmed channels; check it first.

## 2. Pick the videos
```
python run.py style movie-review --list --videos 3
```
The latest long videos of each channel (over 5 minutes, no Shorts or live streams). Show the list. A video that
isn't the niche's kind (a vlog on a review channel): remove it from sources.json.

## 3. Measure (heavy: in the background, one video at a time)
```
python run.py style movie-review
```
Per video: a 480p download, the words (the speech model on the GPU, in its own process), cuts, three frames per
shot, faces and the host, a first sort of each shot (SigLIP 2), text on screen, zooms, sound effects at cuts,
music. About 3-6 minutes per 10-minute video. It skips what is done; `--redo shots` / `--redo words` repeats.
Tell the owner how long it will take. Don't run other heavy jobs meanwhile (14 GB laptop).
A download stopped by YouTube's sign-in check (`!! YOUTUBE NEEDS A NEW LOGIN FILE`): ask the owner in a message of its own he
can't miss (CLAUDE.md, "When YouTube asks for a login"): `## 🔑 YouTube needs your login (2 minutes)`, the steps it prints
(docs/user-guide.md, "YouTube asks you to sign in"), last the question "Paste the path of the new file here?". Then `python
run.py login "<path>"` puts the file in place; run the step again (it skips what is done).

## 4. Claude reads (helpers)
For each `styles/<niche>/work/<id>/input.txt` without a `labels.json`, start one **`editkaro-style-analyst`**
helper (prompt: "Packet: styles/movie-review/work/<id>/input.txt"), at most 3 at a time, in one message. If that
helper type isn't available yet, start general helpers with: "You are the EditKaro style analyst. Read
.claude/agents/editkaro-style-analyst.md; everything after its front matter is your instructions. Packet: <path>".
Check each labels.json exists and is valid JSON.

## 5. The card
```
python run.py style movie-review --card
```
It joins the numbers and labels into `style.json` + `style.md` and deletes the downloaded videos (only numbers,
labels and sheets stay; `--keep-videos` keeps them). Then read `habits_seen` in style.json and write 3-6 plain
lines into its `"habits"` list (what every channel does; differences go to "Per channel"). Run
`python run.py style movie-review --show` and show the owner the card in plain words.

Spot check before showing it: open one sheet and its labels; the kinds should be right for at least 9 shots in 10.
If a number looks wrong (a face share of 90 % on a channel full of B-roll), say so instead of hiding it.

## 6. The owner's comments
- "they use fewer memes than that": `--override memes.per_min=0.5 --why "fewer memes than they use"`. The
  measured value stays visible on the card.
- "more like <a channel>": find its channel-N in `sources.json` (names stay there, on this computer only), use `per_channel` numbers for the overrides, with that reason.
- "it feels right": `--confirm`.

## Never
- Download from an unconfirmed channel; reuse their footage anywhere (analysis only); commit `work/`.
- Read the whole transcript or watch video: input.txt and the sheets are enough.
