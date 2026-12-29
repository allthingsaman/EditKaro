# The B-roll library, on one page

Every clip, GIF and picture that EditKaro ever found stays in a library on your computer, with a note of what is in it. So a new video asks the
library first, and the internet only for what is missing.

![How the B-roll library works: a line you say, the library first, the internet only for what is missing, the judge, your video, and back into the library; the shelves; which clip wins](media/library-map.png)

## Two parts
| | What it is | Can it go? |
|---|---|---|
| **The files** | the clips themselves (`~/.cache/editkaro/assets`). They grow: about 10 GB after a handful of full edits | Yes. Say "what could be deleted to save space?": you see a list first, and only your yes deletes. A deleted clip is fetched again when a video needs it |
| **The memory** | one small database (`~/.cache/editkaro/library.db`, a few MB): what is in every clip, at which second, where it was used, what every search found | It is never deleted. Copy it when you move to a new computer |

## The shelves
From wide to narrow: **type** (movies and shows, anime, games) → **franchise** → **title** → **who is in it**. A film that belongs to two franchises
stands in both. A place in your video looks on its own shelf first, then wider, and never gets another version of the character (the
game's, when you talk about the film). A clip whose title names no film stays "not sorted yet": it is still looked at every time.
`python run.py library --tree` shows the shelves. A clip on the wrong one? Tell Claude, or `library --put <clip> "Ramayan (1987)"`.

**Titles that only a person understands** ("Hanuman burns Lanka, the last episode"): say **"sort my library"**. Claude's helpers read
the titles, and who was seen in the clips, once each. Only the sure ones get a shelf, and only when the film really exists; the rest
stays "not sorted yet". Other people's voices over a scene (a fan dub) and reaction videos become the last choice, like a clip filmed
in a cinema. After a video, Claude does the same with its new clips. A copy of the library is made first, and one command takes
it all back.

## What is written down about a moment
| | Example |
|---|---|
| Which clip, from when to when | a clip of Ramayan (1987), from 0:04.2 to 0:08.6 |
| Who | Hanuman |
| What happens | he leaps across the sea, the waves under him |
| The mood, and how close | calm, wide |

Also: where each clip was used (so your next videos don't show the same one all the time), and every search (what worked is tried first next
time, what failed is not tried again).

## Newer and clearer clips
- **By itself:** when you make a video about a film, EditKaro asks whether its studio put out new official videos: every 7 days for a new film, every 30
  for an older one. A new one is shown to the judge beside your old clip and wins only when it is the same scene and clearer.
- **A character with only a poor clip** (filmed in a cinema, soft, a sticker on it) is searched again in every video, until there is an official one.
- **The very same shot in an official video** takes the place of the poorer copy: `python run.py library --clearer`.
- **"Fresh footage"** in your message: everything is checked now.
- The old clip always stays.

## The gaming library: memes, sounds, music
A part of its own, for gaming videos only (`~/.cache/editkaro/fun`).
- **It comes with your first gaming video,** beside the edit: about 150 famous ones and what is popular this month, about 125 MB. Whoever never edits a game never gets it.
- **Each one with its words, its source, and the videos that used it,** so two videos in a row don't get the same ones.
- **"Remove the gaming library":** you see how big it is, and only your yes deletes the files. Your own folder of memes stays. The next gaming video brings them back.
- How it is filled and checked: [usage.md](usage.md), "The first set".

## What you can say
| Say | What happens |
|---|---|
| "fresh footage" | every film of this video is checked for newer clips now |
| "what is in my library about Hanuman?" | his clips and moments |
| "which clips in the library are poor?" | the list, and how far the search for a better one got |
| "sort my library" | the clips on no shelf are read and sorted; you get the count before and after |
| "this clip belongs to Ramayan (1987)" | it moves to that shelf |
| "what could be deleted to save space?" | a list; nothing goes before your yes |
| "show me the memes you have" / "remove the gaming library" | a page to look and listen / its files away, after your yes |

Every command and setting: [usage.md](usage.md). How it is built: [architecture.md](architecture.md).
