# Gaming videos: what edited ones really do (measured, 25 December 2026)

Written guides say almost nothing about how a gaming video is edited, so eight videos of three popular Hindi gaming channels were measured
(8 to 21 minutes, 0.5 to 25 million views; no names here). Code looked at the player's face five times a second, and at every picture
around a change; five videos were watched from start to end, five looked at by eye. One more pair was the best teacher: a live stream of 2 h 26 min and the
16-minute video made from it, matched to each other by their sound.

How sure: three channels, one pair. Good enough to start from, not laws. `docs/research.md` has the sources.

## How the player's face gets large
1. **Three movements, all in the same video.** One picture to the next (a jump), 0.1 to 0.5 s (a glide), 0.6 to 3 s (a slow creep). In one
   16-minute video: 1 jump, 12 glides, 12 creeps.
2. **The whole picture moves towards the corner with the webcam.** The game stays in the picture, only bigger. His face goes from about 13 % of the
   picture's height to 20 to 27 % (1.5 to 2 times), in the strongest moments 40 %.
3. **It lasts 1 to 3 seconds,** 0.7 to 3.4 times a minute, and often goes on creeping a little closer while it stays.
4. **Which one when:** a scream, a crash, rage: a jump. A laugh, a joke, a word to the viewers: a glide. Dread before a fall, a stare as it goes
   wrong: a slow creep that ends on the scream.
5. **Rare, and strong because it is rare:** the face as a big copy over the game; a dry line in black and white.
6. The game comes closer on the thing talked about, mostly from one picture to the next.

*EditKaro:* `facemoves.py` (glide, jump, creep, the big one in the middle at most twice), `gameviews.py` (when), polish.json `"faces"`. At most three
a minute and 6 seconds apart. Code offers a movement from what it measured (a sudden face: jump; a face that knew it before the fail screen: creep;
else glide), Claude looks at the pictures and decides.

**Your own numbers (EK-037):** `style gaming` measures gaming videos you like and shows, line by line, what EditKaro does, what they do and what would
change. After your yes these can change: how often his face gets large and how far apart, how long it stays, how large it gets, how much further a jump
goes, how fast the picture goes there and back, which movement comes on a laugh, a scream or a fail, how often and how much closer the game comes, memes,
joke captions, stopped pictures and black cuts a minute, and how long those stay. Everything else in this file stays a rule for everybody: which moment
deserves it, never over what the characters say, never the same joke twice. ([phase-2-style-card.md](../phase-2-style-card.md), section 11)

*What it learns from you (EK-035):* these numbers are other channels' habits; yours win. `learn` reads which large faces you took out, made or changed in
Resolve, with the reason each one had (`viewlearn.py`). The third time, or in the second video, it offers a rule (no large face for a
smile, a laugh always with a jump, about 2.5 seconds long); after your yes `gameviews.moments` follows it in the next gaming video, inside the
limits above.

## From a stream to a video
1. **One game, one story.** All of the 16 minutes come from the first 80 minutes of the stream: three tries, each worse, then it works. The other
   66 minutes aren't used at all.
2. **In the order it happened.** Only the opening (32 s) shows something from later.
3. **About 13 cuts a minute.** A piece is 4 seconds long in the middle. Whole stretches of more than a minute go (14 of them); inside a scene
   that stays, about half stays.
4. **Loud is a hint, not an answer.** Guessing "kept or not" from how loud it is, is right 70 % of the time (50 % is a coin). From how much he
   talks 53 %, from the laughs in the captions 56 %. So code can point at moments, but choosing needs somebody who understands the story.
5. **The end comes right after the payoff.** No long goodbye.
6. Viewers like failing, winning and funny moments best (a study of stream highlights).

*EditKaro:* `python run.py stream` (`stream.py`; muted parts and break screens are left out first, `quicklook.py`): code marks what is loud, what moves, his smiles and the game's own words; helpers read the whole
stream with pictures and write down its scenes; one helper chooses a story from all of them, in order, no payoff without its setup, ending on
the payoff. He ticks the list; nothing is cut before his yes.

## The cut
- His silence is not dead air while something happens in the game (`gamecut.py`, EK-028).
- In a video made from a stream the short gaps go too, from 1.5 s on, where nothing is said **and** nothing happens (settings `"gaming_pace"`).
  Never in a fight, in the game's own dialogue, or in the second after a fail.

## The fun (measured, 26 December 2026)
Eight more videos of popular Hindi gaming channels (0.9 to 13 million views; plane, deer and sound games, story games, a stream cut down), watched
second by second: every added thing written down, and the seconds viewers replay most.

What they add, **per minute**:

| | the most | the usual | which videos |
|---|---|---|---|
| his face large | 3 | 0.7 to 2.7 | seven of eight |
| the game closer | 1 | 0 to 0.3 | |
| single words, in chosen exchanges only | 17 words in about 2 exchanges | 0 | one |
| the picture grey (with or without a boom) | 0.36 | 0.3 | four |
| cut to black, or the sound taken away | 0.5 | 0.3 | five |
| a written joke | 0.4 | 0 | two |
| a sticker or an emoji | 0.4 | 0 | two |
| a meme that fills the picture | 0.3 | 0 | two |
| an added comedy sound | 0.4 | 0.1 | |

1. **Few things, on the right second.** Two of the eight add nothing at all, and one of them is the most watched. A game that is funny by itself is
   left alone: first ask "is this second funny already?"
2. **The order is always the same:** it happens, about half a second to a second passes, his face gets large, and only then, sometimes, one thing
   more, about 3 seconds after the event. Never before his own reaction.
3. **A meme says again what he just said.** "Mere saath nainsaafi hui hai", and a film clip complains of the same. 0.7 to 2.6 seconds, full picture, the
   video waits meanwhile. A meme that only looks funny isn't there.
4. **Silence is the strongest tool.** All sound gone for 1 to 4 seconds right after a fail or an embarrassing sentence, his face large. The most
   replayed seconds of two videos are such silences.
5. **Grey means one thing in a video** (his secret thought, or "he lost again") and is used 1.5 to 2.5 seconds each time. The third time it is funny by
   itself. With one deep boom: at most about once in 80 seconds.
6. **A cut to black ends a scene on its best second,** without a goodbye to the scene.
7. **A written joke says what somebody thinks, never what he says** ("raat ke 12 baje kal test hai yaad aaya").
8. **Big effects once each** (confetti at the only win, one explosion, one TV beep in the middle of a sentence). A running joke comes 3 to 5 times,
   always the same.
9. **The best jokes stay whole:** the setup, the waiting, the silence before. The wait in front of a closed door is never cut; walking and driving are.
10. **The first minutes are nearly plain** in four of eight; the tools come when the story is understood, and something new every few minutes.
11. **The opening:** 3 or 4 seconds from later, nearly without colour, stopping before the answer. A promise in the first 90 seconds. **The end:** right after
    the payoff, no goodbye.

Not found in any of them: arrows and circles, shaking pictures, several effects at once, subtitles of everything he says, a sound on every action.

*EditKaro:* `fun.py` (polish.json `"fun"`): memes, written jokes, words one by one, emojis, freezes in grey, black cuts, sounds. The owner wants his
videos as funny as they can be, so there may be more memes than in these eight (0.8 a minute at most), but rules 1 to 5 are checked by code where
code can: never while he or the game's story talks, 4 seconds apart, the same one once, never more than the numbers in `PER_MIN`.
