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

*EditKaro:* `python run.py stream` (`stream.py`): code marks what is loud, what moves, his smiles and the game's own words; helpers read the whole
stream with pictures and write down its scenes; one helper chooses a story from all of them, in order, no payoff without its setup, ending on
the payoff. He ticks the list; nothing is cut before his yes.

## The cut
- His silence is not dead air while something happens in the game (`gamecut.py`, EK-028).
- In a video made from a stream the short gaps go too, from 1.5 s on, where nothing is said **and** nothing happens (settings `"gaming_pace"`).
  Never in a fight, in the game's own dialogue, or in the second after a fail.
