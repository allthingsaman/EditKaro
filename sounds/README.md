# Sound effects by mood

The sound effects EditKaro puts in a full edit: a boom on a shocking line, a "boing" on a joke, a ding on a new
point. One folder per mood. Only this README is on GitHub; the sounds stay on your computer.

## Where the sounds come from
EditKaro uses the first of these that has sounds:
1. the folder in `settings.json` (or your private `settings.local.json`): `"sounds_folder": "D:\\My sounds"`;
2. this folder;
3. ClipKaro's `sounds/` folder, when ClipKaro sits next to EditKaro (one set of sounds for both);
4. simple sounds made by code (plain and quiet: put real ones here for better edits).

A mood that has no sound in your folder (often the whoosh) gets the simple built-in one. Your own sounds always win.

## The free starter set
When none of the folders above has sounds, `python install.py` fills this folder with 33 short sounds from
[Mixkit](https://mixkit.co/free-sound-effects/), the same ones ClipKaro uses. They are free for your videos, also
commercial ones, and no credit is needed. They come straight from Mixkit while EditKaro is set up (Mixkit's terms
let you use them in videos but not share the files, so they are not on GitHub). `sounds/SOURCES.txt` lists each one.

Some failed to download, or you skipped them (`python install.py --no-sounds`)? Run:

    python run.py sounds starter

It fetches only what is missing. A starter sound you deleted doesn't come back, and your own sounds are never touched.

## The moods
| Folder | For |
|---|---|
| `attention/` | a new point, "listen to this" |
| `shock/` | a shocking line or reveal |
| `fear/` | something scary or tense |
| `funny/` | a joke, an awkward moment |
| `sad/` | a sad or emotional moment |
| `hype/` | a big win |
| `reveal/` | an answer, a result |
| `fail/` | a mistake |
| `money/` | money talk |
| `whoosh/` | a quick move into a B-roll clip (any file with "whoosh" or "swoosh" in its name counts too) |

## Changing them
- See what you have: `python run.py sounds`.
- Add a sound: put the file (`.mp3`, `.wav`, `.m4a`, `.ogg`, `.flac`; under 2.5 seconds is best) in its mood's
  folder. A new folder (say `romantic/`) is a new mood.
- Take one out: delete the file.

Use only sounds you are allowed to use in videos (Mixkit, Pixabay, the YouTube Audio Library and similar sites say
so; a sound taken from someone else's video usually is not allowed).
