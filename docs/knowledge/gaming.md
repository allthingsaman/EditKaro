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

### Good gameplay counts too, even when nobody talks (EK-051, 29 December 2026)
Why: the scenes were rated by what is said. In a finished stream video a strong scene in which he only played was left out, and nobody said so. Measured on eight streams (10 hours): in 31 to 55 % of
the time he says nothing, and in 2 to 28 % he plays that way for twelve seconds and more at a time, without a menu or a film scene. Loudness alone finds only the loud part of it (a silent kill is silent), and movement alone did not find it at all.
There is no small ready-made model that does this for a game without a commentator; studies on game and sports highlights lean on somebody talking, too.

*EditKaro (`gameplay.py`):*
1. **Where he plays and says little,** the helper that reads the stream gets a picture every 4 seconds instead of 12. Menus, break screens, the game's own film scenes (its characters talk without a break, or black bars above and below),
   dark and still pictures stay at 12. A stream costs 5 to 29 % more to read; the liveliest places come first, and there is an upper limit.
2. **Every scene gets a second number:** would somebody who loves games enjoy watching it without one word? The helper first asks itself what players of *this* game admire. In one it is a fight without a hit, in another a silent kill, a clever way
   in, a jump nobody dares or a view. Walking, menus, the same blows again and again and long, loud, dull fights are 1 or 2. The better of the two numbers counts, so a joke never loses.
   All scenes are rated for what is said first, and only then the helper goes through its part again for this: in a small trial two jokes had got a point less when both were rated together (two parts, once each: too little to be sure).
3. **The best seconds are named.** They count as playing time and stay in the tight cut.
4. **The story decides.** Good gameplay is a reason to look at a scene, never a ticket. It comes in only for what it does in this story: the obstacle, the escape, the turn, the price, the payoff, or the step between two
   scenes that would jump without it. If not, it stays out, and the reason is written down. When the video gets too long, it leaves before a joke does. Code never adds one by itself.
5. **On autopilot nobody is there to notice a break.** So when a scene came in for its gameplay, a fresh helper that knows nothing reads the whole video scene by scene, with these scenes and without them, in mixed order: does each follow from the
   one before, where would I ask "why am I seeing this"? One that breaks the story goes out. One that joins two others stays.
   Where it misses something at another scene, that is told with the left-out scenes that could be the missing piece; nothing is added by itself.

### The opening shows the event itself (EK-052, 31 December 2026)
What we know: the first 15 seconds decide, and guides for creators all say the same: begin in the middle of it, show the thing itself at once, no introduction. In the hits we watched the opening is the crash or the scream, not the
talk about it. Nobody was found who measured openings of gaming videos by themselves. In four finished stream videos of the owner the weak parts had the same fault: chosen by a line, while the picture showed a man who talks.
- **A line is said before or after its event, hardly ever on it.** So a part is chosen by what is seen; the line is only a way to find the scene.
- **What code can see without knowing the game:** the picture suddenly moves much more than in the seconds before, a bang while nobody talks, a crash, shots or a scream, "mission failed" on the screen; and his answer within 4 seconds: his
  head jumps, a laugh or a shock comes up. The event counts more than the answer, both together most. It is a pointer: a slow fall without a sound is only found by somebody who looks.
- **The part:** 2 seconds before the event, his answer to its end, no word cut in two, 9 seconds at most.
- **A fresh look decides:** a helper who sees the pictures of a part and is told nothing says what it sees and whether it would stay.
- **Every second earns its place** (the owner, 31 December 2026): "If a line is good, we will keep that. If a movement is good, we will keep that. We don't care if it is a 5 second, 10 second, 15 second, 20 second, or more or less." So
  there is no length for an opening. The same helper names the seconds in which nothing new is seen (the walk there, the dust after it, the same thing once more), and they are taken off. It hears nothing: a part that is there for a good line
  keeps the line. A part is made longer for his reaction only when there is one in the added seconds.
- **Words on it:** his line where it is hard to hear, and his strongest one. A viewer of an opening has no sound memory of the video yet.
- Only for a video from a stream. In a film review the words are the content: there the opening stays as it was.

### After the first video: is there another one? (EK-046, 29 December 2026)
What we know, and it isn't much: guides for creators say to split a stream **by story, not by length**, and that every video needs a premise and an ending of its own. How many a stream holds, nobody has measured. In the owner's eight
finished streams strong scenes were hardly ever left over: 1.7 minutes in one, 0.9 in another, none in six. So one video is the normal case.

*EditKaro (`morevideos.py`, `stream --more`):*
1. The first one is chosen as always, from the whole stream. **The helper that chooses must not know that somebody looks for more,** or it holds something back. (That is also why CLAUDE.md, which helpers can read, only points here.)
2. A fresh helper (`editkaro-more-videos`) reads the same scenes: a question of its own, a start, an ending, a reason to click? The normal answer is no.
3. A second fresh helper (`editkaro-video-judge`) judges all of them, the first among them, as A, B, C in mixed order and written the same way: the reader's words and what is said. No titles, no strengths, no reasons of whoever chose the scenes.
   Models that judge like what stands first and what is longer (measured by others in 2025 and 2026: turning A and B round changed 87 of 300 answers in one test). So it doesn't pick a winner: each idea gets its own yes, no or unsure, "unsure" is allowed, the order is
   mixed, and the text says that length is no quality.
4. Would click, would stay, would still want it after the first one: **made**. Anything unsure: **offered**. A no: **no**. No other rule: not how many scenes are shared, not how many are strong, not how long it is.
5. After the edit the strangers' marks (`editkaro-viewer`; EK-053: the fun mark) stand side by side. Two people who see the same video differ by about half a point (7.3, 7.3, 7.8 for one of his), so only half a point less than the first or more is called weaker.

## The cut
- His silence is not dead air while something happens in the game (`gamecut.py`, EK-028).
- In a video made from a stream the short gaps go too, from 1.5 s on, where nothing is said **and** nothing happens (settings `"gaming_pace"`).
  Never in a fight, in the game's own dialogue, or in the second after a fail.
- **One thing said again and again costs the stranger** (1 January 2027): three sentences of one scene that say the same within half a minute, or one word turned over five times or more. `takes.txt` lists them, `cut` names those that still
  play (`saidagain.py`): an offer, never a cut, because as often it is the joke itself. In nine finished videos: none in five of them, one in four;
  three in an earlier cut of the one a fresh viewer nearly left twice, both places among them. Not
  found by it: a long talk about something only the two players understand, said once.
- **A scene begins with what it is about, not with the first word about it** (1 January 2027). Helpers read a scene by its words, so one began with "What happened?", eight seconds after the hit. Code names it (`scenestart.py`: he asks at
  once, or what went wrong is on the screen at once, **and** the game did something hard in the 12 seconds before that don't play). In 246 scenes of eleven finished videos it speaks once, at the right place. A few seconds of the hit
  over his question are enough (`streamclip.py`, plan.json `"stream"`): the game of then, his webcam of now.

## The game's voices (EK-053, measured 1 January 2027)
In four finished videos from two streams the game's characters speak 13 to 28 dB under the people who play. A viewer hears the joke about a line and never the line. Films keep about 5 dB between two voices, and 11 dB was still "too low" to the owner. So the game is
lifted to 5 dB under the room, only where nobody talks (`gamevoice.py`). The four streams looked at are mono: the game can't be taken out from under somebody's words, so a line they talk over is **written** on the picture or the joke moves. More than 9 dB
under, or half of it talked over: `HARD TO HEAR` (`gameheard.py`). In one finished video 14 of 15 jokes and memes stood behind such a line before the lift, 6 after it. When you choose a place: a line of the game with a second of quiet round
it is worth more than a better line under two people talking.

## The fun: walkthroughs and calm videos (measured, 26 December 2026)
For a video he calls a walkthrough, and for every gaming video that isn't made from a stream. A video from a stream is made to entertain: the next part
("Entertainment videos") counts for it, together with rules 2, 3, 4, 7 and 9 here.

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

## Entertainment videos (EK-041, watched on 27 December 2026)
For every video made from a stream, unless he says "walkthrough". 24 highlight videos of ten Indian gaming channels (7 to 21 minutes) were
watched from start to end with their sound by Google's Gemini; 1,074 added things were written down. No names here: it is inspiration from the whole
gaming community, not a copy of one channel.

**What they have in common**
1. **No fixed number.** The same editor puts 17 full-screen memes into one video and 3 into the next. Half of the videos have 3 to 7 added
   things a minute (the fewest 0.5, the most 8); in their busiest minute half have 12 or more, in a tense or honest one there is none. The moment decides, never a counter.
2. **A meme speaks for somebody.** Words on it say who: "Chat", "Me", "Editor", the friend, the game's maker. The viewers as a cheeky person who
   makes fun of him is the strongest running joke of all.
3. **Music belongs to a moment.** It comes in with it and stops with it: 3 to 5 s for a joke, 20 to 60 s for a chase or a mission; many videos have
   none for minutes. Loud when nobody talks, clearly under the voice when he does. Cut dead right before a joke, it is a joke itself.
4. **Fake sad is the best known look:** grey, rain, a sad tune, 3 to 5 s, for something not sad at all. Really sad things get nothing.
5. **A look says a feeling:** red = rage, green = absurd, pink = proud or in love, grey = beaten, old film = long ago or fear, a bent picture = shock or
   disbelief. 1 to 4 s, with a sound.
6. **A joke has a sound** (EditKaro's own rule; in the watched videos a sound was noted at one in five written jokes and cards): a written joke, a black
   card or a frozen picture without one felt like a mistake in the first stream videos, unless the silence is the joke. The same is true of a picture that goes on standing after its short
   sound is over (a 0.3 s "pop" under 3 s of picture): one video had 13 such places, 25 s together, where nothing at all was heard. `polish --check` names each and offers sounds that last.
7. **Viewers' comments are part of the show** in a third of the videos: 3 to 11 of them, shown just before he answers.
8. **Nothing covers the first reaction.** It happens, he reacts, then the joke. A clip in which somebody speaks stops the video. And a clip that stops the video halfway through a crash cuts the crash
   in two: let the thing happen to its end (he lies there, the car stands), then stop. Just before it only when the joke says "now watch this". A stop while his face is still coming closer freezes the movement (`polish --check` names it). A stop while the
   game still writes its line looks cut to everybody who reads: code waits for the end of it when that is near (EK-055; `"at_once": true` = it doesn't), a longer line it only names. His face large
   where nothing is felt looks made up; code can't tell, so look at the picture: is there really something in his face?
9. **The rough words stay.** They are how people talk; the title and the thumbnail stay clean. A joke about a religion or a caste, or with a double meaning, stays too: he
   watches the video before he uploads it, and the storyboard names the place ("Look at this before you upload"). What EditKaro adds itself: "Cheeky, double meanings, controversial", below.
10. **Within 20 seconds something happens,** or the stretch goes. A dull minute isn't saved by memes.
11. **The first 10 seconds have a joke that works by itself,** the last ones too: a card, a last word, a tune cut off.

**What people laugh about now** (EK-045, 29 December 2026). The table above says what kind of thing fits a moment; this list says which joke is alive. `python run.py fun --now`, and the block "WHAT PEOPLE LAUGH ABOUT NOW" in the input.
- A trend is an answer to a moment like any other: its set-up must already be there. Then it is used as people use it, in his voice, not explained. No number to reach; none is fine.
- `rising`: first seen in the last 60 days. `everywhere`: everybody knows it. `old`: nobody was seen using it for 30 days, or a page says so. An old one is never told as if it were new; knowingly, as an old friend, it can still be funny.
- `waits`: people laugh about it, but no page said how they use it, or it was said about something terrible. It is on the list for you to see; the editor does not get it.
- Lists of "the best memes of the year" show that something was big once, not that it is alive: a use of the last weeks counts more.
- It counts when it was seen in two places that have nothing to do with each other. A video and the comments under it are one place.

**Three ideas for a written joke, and a judge** (EK-045, 29 December 2026). The first idea for a joke is mostly the nearest one: it says once more what everybody sees. So every written joke is thought of three times before one is drawn.
- Three **ideas**, not three wordings. Where another idea comes from: who else is in the picture and what he thinks; the thing the words talk about, drawn as itself; the best picture, stopped, with the dry line everybody has in his head; what
  it cost; what was said before against what happens now; a line of these weeks, when it fits.
- A helper who knows neither the writer nor what the owner likes reads them in mixed order, with two pictures and the words around the moment, and takes one, or none. A moment without a joke is better than a weak joke.
- **The judge is a stranger (EK-052, 31 December 2026):** it has the two pictures and the last words heard, nothing else. When it could read the writer's explanation of the moment it kept 27 jokes of 27, and the owner, who only saw the video,
  didn't get one of them. A joke that needs an explanation is out ("I don't get it"), and so is one that only the player himself could get.
- What the owner praised or refused is kept in his own words (`python run.py fun --loved`), and the writer reads it. The judge never does: it would only repeat it.
- **The best of three can still be nothing (EK-053):** the judge also says what its pick did to it, and "nothing" leaves the moment without a joke.
- The judge is a filter, not a proof: what is measured about models and humour stands in `docs/research.md`.

**Jokes from the picture** (EK-052, 31 December 2026). Whoever plans a video from its transcript finds what is talked about. The jokes the owner liked best came from something else: somebody in the game who did nothing and comes back three times, a small
message of the game nobody saw, a score between two things on the road.
- So a helper who hears nothing goes through pictures of the whole cut, in every video made to entertain: who has nothing to do with it, who had bad luck, what can't be, what the game wrote, what happens behind, which picture carries a dry line, what comes back.
- A running joke needs three places, and each time something more: first a name, then a voice, last a place on the end card.
- Its finds and the ones from his words compete, and nobody tells the judge which is which. Which kind the owner likes better is not known yet: every entry keeps where it came from (`fun <project> --count`).
- **Quiet stretches.** In the owner's nine finished stream videos the longest stretch without anything is 18 seconds in the middle one (13 to 34). The thin video of 30 December had ten stretches longer than that, up to 33 seconds. Longer
  than usual is a reason to look once more, never a reason to add something weak: a tense or honest part stays alone.

**What viewers of other gaming videos watch again** (EK-045, 30 December 2026: 34 videos of 13 channels, 993 places where their editors put something in; `python run.py fun --replays` has today's numbers). 50 = watched again as often as any other second of the same video.
- **Everything editors add stands at 59** (± 1). They add things where it is funny already, so this says nothing about the adding. The seconds viewers name themselves in a comment ("4:12") stand at 64.
- **Clear so far: a meme that fills the picture** (67 ± 3, 91 places in 23 videos). It is just clear, not by far; in the 15 videos that were watched after the rule had been written down it was as high (72 ± 5).
- **Likely, not clear yet:** the moments where he is angry (70 ± 5), sad about nothing (70 ± 5) or fails (66 ± 4). In the first 19 videos a fail had 72 and a meme sound 67; in the 15 new ones alone 59 and 53. So wait for more before anybody follows them.
- **No sign of it:** a sticker or an emoji (54 ± 3), money jokes (50 ± 2), a viewer's comment on the picture (52, too few). That does not make them wrong: they can carry a story that people watch once and like.
- It shows what goes together, not why. It orders two equally good ideas, no more.

**Which piece of music** (EK-045, 30 December 2026). The owner's library has 186 pieces now, at least 15 for each mood (the first set for a new computer 29), and the list names first what no video of his had yet.
- The mood says what the scene needs, the words behind the name say its colour: a silly chase with car horns is another joke than an orchestra at a run. Take the one that makes the scene funnier, not the one that fits "chase".
- An Indian colour where the joke is Indian: a giant three-note sting for a shock like in an evening serial, sitar over a hard beat for an entrance.
- Nothing fits? No music. `python run.py fun --music <mood>` shows all of a mood, `--find` looks for a word.

**Strangers, and the fun mark** (EK-053, 1 January 2027; `strangers.py`, `funscore.py`). The critic says how clean an edit is. Whether anybody laughs is another question, and it gets another mark.
- **Whoever reads why a joke is there finds it good.** The one stranger of before read the editor's reason behind every clip and said "fits" nearly every time. So a stranger gets what a viewer has: the picture, the words, the sound's name. Never a reason.
- **"Does it fit?" is the wrong question.** A clip can fit word for word and nobody laughs. The question is what it did to you: laughed, smiled, nothing, lost.
- **Three kinds of people,** because one joke is for one of them: who knows every meme, who loves a double meaning, who wants to know what happens next. Out goes what two of three got nothing from; what only one of them liked may stay.
- **An average, never a sum.** A tenth joke that is only all right makes the video weaker, not better.
- **Waiting costs as much as a bad joke.** Each of them says from where to where nothing happened.
- Their taste is checked against the owner's: `python run.py fun <project> --agree`.

**What strangers said about EditKaro's own first ones** (27 December 2026, a fresh viewer for each video)
- **They leave where the player has no goal:** a phone call, a menu, walking, a plan told in words. Cut that before you put a joke on it.
- **Many stops one after the other can feel chopped.** No rule about it any more (the owner, 27 December 2026, below): the situation decides, and the viewer keeps the story.
- **His own line is often the funnier one.** A joke that repeats what he just said, or comes again three seconds later in other words, goes.
- **A new boss, person or place gets its name at once,** not after 20 seconds.
- **A running list ("Feature 1, 2, 3") needs its pay-off** near the end.
- **A look or a sticker never covers a real reaction** or the thing he talks about, and it ends with its scene.

**What the owner said after the first two new ones** (27 December 2026)
- **Look at what happens to others.** A biker who did nothing dies because of us while he talks about never getting caught: "How poor thing happened to bike wala". Bystanders, guards, animals, a shopkeeper: they are
  the joke nobody in the video notices.
- **A frozen best picture with a dry line** ("Kanoon se upar" over the jump) is "something very good ... only a real editor could do". Look for every such picture.
- **A joke that is a thing is drawn as that thing.** "Blood group: Chai positive" as plain words with a black border "look very low level of editing"; as a lab report with a stamp it is a joke twice.
- **Don't hold back, and no rule about how close memes may come.** "If the situation requires, use the meme template and funny things", with "a decent amount of balance ... so viewers also have focus on the story".

**First of all, the tone** (EK-053, 1 January 2027). What does this video live from? Nobody asked, and a video about a flirt with the landlord's daughter got jokes about a cigar, an old photo and a rent receipt.
- Before the first joke the editor writes down one to three words, why, and the lines that show it (`python run.py fun <project> --tone adult --why "..."`): flirting and double meanings (`adult`), somebody is made fun of (`roast`), everything
  goes wrong (`chaos`), `rage`, `fear`, `absurd`, `controversial`, `skill`, `story`. His input then begins with it, and offers first what fits.
- The jokes are made of THAT. Of three ideas for a written joke at least one is, and the strongest moments of the theme get the best clip there is. A joke about something beside the theme is weaker, even when it is clever.

**Cheeky, double meanings, controversial** (the whole rule; the editor's input, the polish skill and the helpers point here). The owner, 1 January 2027: "don't treat them different like they are some taboo thing to add. We are not making
videos for child." So they are jokes like any other: EditKaro looks for them itself, in its own words, in clips, songs and sounds, and the one question is whether it is funny here.
- **Three limits, in every video:** nobody fully naked, nothing pornographic, nobody under 18 in such a way.
- What stays out of what EditKaro adds, as before, for other reasons: a real person's death, a real child who is hurt or laughed at, hate against people for their religion or caste.
- **Hint, don't say it.** The innocent word that stands in the scene already is heard the other way, and the viewer finishes the thought: half a sentence, an old advert's line, one line of a song, a look one second too long, a cut to black. Said out loud it is only
  dirty; hinted it is funny.
- The library has a shelf of its own for such clips, songs and sounds (feeling `cheeky`; `data/fun_cheeky.json` is the first set, fetched when a video lives from them).
- **A clip is not funnier because everybody knows it** (measured 1 January 2027, one video, two versions, six strangers; this line used to say the opposite). Of 126 looks at clips 8 were a laugh, 35 a smile, 75 nothing and 8 "lost"; of 66 looks at
  written jokes 18 were a laugh, 27 a smile, 19 nothing and 2 "lost". "I saw it coming", "everybody sends this one", "it only says again what she said" was nearly always the reason.
  - What did get a laugh from a clip: somebody from the talk speaks through it (they talk of modders, and a song asks the modders' question), or the picture shows the words just said, literally, and the video doesn't stop for it.
  - Before a clip goes in, two questions: does it say something nobody has said yet? Is it the second idea, not the first? A heart that beats after a flirt is the first idea everybody has.
  - Never in front of the game's own punchline: the answer comes first, then the joke.
  - Fewer clips are no aim (the owner wants many): another one, or only its last words, is the way.
- Every cheeky place EditKaro added is named on top of the storyboard. Named, never weakened.
- Somebody wants none of it: settings `"adult_humour": false`, or "no adult jokes in this one" (the video's project.json).

**The film line for a moment** (EK-054, 1 January 2027; `funshelves.py`). Finding "the line a friend would shout here" among 800 clips and the whole internet is looking for a pin in the desert. In a film review the words narrow the search by
themselves (this hero, his films); a funny moment has nothing like that. So there is a step between:
1. **What kind of moment is it?** 38 of them stand in `data/fun_kinds.json`: staring, can't wait, hopes crushed, caught, turned down ...
2. **Every kind has a shelf of lines.** A clip is sorted once, by what its line says, and whom it is about: us, them, or the thing. What a shelf misses is fetched, heard and looked at beside an edit, never during it.
3. **Which one suits this scene?** Two fresh helpers see four pictures of it with the faces large, and choose from the shelf. Both the same: it stands. Not the same: the better one stands, and he is asked when he likes.

Measured with 38 clips and 10 scenes the owner had answered: with a shelf, a helper's first choice was one of his in 6 and 7 of 8 scenes (by chance: 3 to 4); with all clips in one pile, in 4 and 3.
- **Two questions, never one.** All lines of a shelf are good for that kind of moment, and one is best for this scene. His "not here" is about the scene, never about the clip.
- **Whose joke is it?** The first idea is about the one everybody looks at. The line he liked most was about the ones who look. So the faces are looked at first.
- **Two lines in one scene** are fine when they are about different people and come at different seconds.
- **The line and the faces on one picture** (`"with_faces"`, the owner's idea): "look at his face" says the man in the film, and their faces stand beside him, large, on the side he points to. The line says it, the faces prove it. Once or twice in a video, and only when the faces do what the line says.
- **Meme pages know it better than an idea does:** 7 of 13 clips from pages that only publish such lines were right, 4 of 20 that were thought up first and searched for afterwards.
- **A helper finds something for every scene.** Where he wanted nothing, all four still named a line. That is why the helper says for each whether it says what is *here*, or only belongs to the mood (`near` counts as none).
- **A wrong line costs more than none** (2 January 2027). Since the helpers are told what a wrong line costs (the video stops for three seconds, and nobody laughs), and may say that a line only says once more what was just said (`again`), both left
  3 of 36 scenes empty instead of 1, and every good line stayed. Three of six weak ones were gone. Small numbers; the rest is the eye of whoever builds the video.
- **A clip that is right for its words can be wrong to look at:** only an ear, a back, a wall, the end card of a meme page. So the picture of every clip is described once, and a poor one comes last.
- **The same line in a clearer picture:** of 12 blurred clips, 5 had a copy with 720 lines. A "clear" copy is often the old scene standing small in somebody else's meme: it counts only when the scene itself is larger.
- "This video is 18+" (`"adult_humour": "18+"`): at a flirt the bolder line is looked at first; the three limits stay.

**What makes a written joke weak** (the owner's review of 1 January 2027: five of a video's 21, and three others like them)
- **It needs a close look.** Small words, a date, a name one must remember. On a phone the picture is as large as a hand: at a glance, or not at all.
- **It only tells what happened in other words.** "He threw me out", after he was thrown out.
- **Two people write each other nice messages.** The phone is the easiest drawing, so it came ten times in one video. It is for the second in which somebody really would write.
- **It hangs on a line nobody could hear.** The game spoke too quietly and the friends talked over it: then the slap after it makes no sense, whatever lies on it.
- **A clip with a name on it that doesn't say what he did.** A label explains who is meant, never why it is funny.
- **Where a joke goes out, something else belongs** (`funmend.py`): three clips were taken out in the rounds of repairs, nothing came instead, and he missed them.

**What to put where.** Three choices for each kind of moment, the most used first. One of them, never all three.

| the moment | what happens | the first choice | the second | the third |
|---|---|---|---|---|
| fail | a jump, a drive, a trick goes wrong | a meme that fills the picture with one rough or mocking line, 1 to 2 s, label "Chat" | the picture freezes in grey for 1 s with one hard sound, his half-said word hangs | a loud dance tune for 3 s, cut dead |
| death | he dies in the game | the fake-sad look (grey, rain) with a sad flute, 3 to 5 s | a black or red card with one word and the sound of a door shutting | a meme of heaven, a goodbye or "we'll be right back" |
| same again | the same thing goes wrong a third time | exactly the joke of the first time again ("running") | only its sound, shorter each time | a card that counts: "Attempt 4" |
| betrayal | a friend or a character of the game turns on him | a film clip of a broken heart or "tune dhoka diya" | his large face, red, with one drum hit | a slow sad violin that stops when he swears |
| shock | something he didn't expect at all | one short "what?!" sound on his large face | an animal or a man that screams, full picture, 1 s | his large face, and the whole picture bends as in a funny mirror, with a boom |
| fear | something is behind him, a dark room, a chase begins | slow strings from the first step, gone at the fright | a film clip of somebody who screams "mummy" | the old-film look for 2 s with a heartbeat |
| win | he makes it at last | fast proud music, loud, until he speaks again | a pink or golden colour on his smug face with a shining sound, 1 to 2 s | a dancing meme, 2 to 3 s |
| unearned win | he wins by pure luck | a meme that praises far too much | "it was all planned" as a written joke with a wise bell | confetti all over the picture, once a video |
| money | he gets, counts or loses money | a cash sound, and money falls over the picture | two people who dance, "paisa first" | the number large in the picture with a ding |
| being poor | no money, begging, the cheapest car | the fake-sad look with rain and a sad flute | a written joke about his bank account, a coin falls | a crying meme, label "My wallet" |
| fake sad | he complains of nothing, a small loss played large | grey with rain and a sad film tune, 3 to 5 s, the sound cut dead when he goes on | "bura lagta hai" and memes like it, full picture | a slow zoom to his face in grey with one violin |
| real sad | the game's story is really sad, or he is | nothing at all: leave it alone | one quiet piano piece under it, no meme for a minute | after it is over: one soft joke in his own words |
| angry | he shouts, blames the game, swears | his large face red and shaking while he shouts, 2 to 4 s | a film clip of an old man who shouts "ye kya tamasha hai" | the whole picture bends with a deep sound; his words stay whole |
| roast | somebody is made fun of (a friend, the game, he himself) | a meme that agrees with the insult, full picture, 1 to 2 s | a slap or a short rough line as a sound only | grey for 1 to 2 s on the face of the one who was hit |
| chat attacks | a viewer writes something rude or funny and he answers | the comment drawn on the picture before his answer | a meme labelled "Chat" after it | his large face, and a second of silence |
| awkward silence | nobody knows what to say; a joke that falls flat | all sound gone for 2 to 3 s, his large face | crickets, and a slow move to his face | the TV test picture with its beep, 1 s |
| confused | he doesn't understand the game, a word, a person | one short "huh?" or "aayein?" sound | a film clip: "samjha? ... nahi samjha" | a green colour and his face very near, 1 to 2 s |
| wrong theory | he explains what is going on, and it is wrong | black card with a pop: "He was wrong" | a wise bell under the theory, then a buzzer | his own sentence played again after the truth |
| suspicious | somebody lies, a strange place, "something is wrong here" | a deep string that rises and stops | a slow move to the face of the one who lies, in grey | a meme that looks sideways, label "Me" |
| plan begins | a mission, a robbery, "chalo" | the meme "chalo bhai" | music with a beat that stops when the plan breaks | a short list of the plan as words, one sound each |
| plan goes wrong | the plan breaks in the first second | the music stops dead in the middle of a note, silence for 1 s | a record scratch and a frozen picture | the site's own error page or the TV test picture |
| chase | police behind him, a race, a fight on the run | fast music from the first siren until he is caught or free | the music goes on, loud, when he says nothing | a silly tune instead when his car is very slow |
| waiting | a long walk, a queue, a friend who doesn't come | lift music, quiet, until something happens | a skeleton or a clock, label "Me" | a time card with its voice, and a cut |
| time skip | minutes or hours are left out | the card "a few moments later" with its voice | a black card with the time and a click | the last word before the cut, contradicted by the first picture after it |
| sneaking | he hides, steals, tiptoes | plucked strings on tiptoe until he is seen | somebody seen through leaves or a door, label "Me" | a whisper's silence, then one loud sound at the discovery |
| flirt | somebody flirts, or looks one second too long | a film rogue's line or a song's one line that says what he really wants, full picture, 2 to 4 s | a slow saxophone or a whistle while the picture goes slowly to the face that looks, cut dead by the answer | pink with hearts or petals, 2 s, when it is sweet and not hot |
| double meaning | a word just said, or a thing in the picture, can be heard the other way | a clip of somebody who heard it the other way: "that's what she said", an old advert's line, full picture, 1 to 3 s | the picture stands still on the face that got it, with half a sentence and no more | one short sound (a boing, a whistle, a cleared throat), and on as if nothing was |
| caught | somebody walks in, sees it, or is about to | the music stops dead, his large face, one second of silence | a clip: "get away from there, quickly", or the strict father of a film | somebody bangs at the door, and a cut to black |
| turned down | she says no, slaps him, or throws him out | the saddest line of a film song, 3 to 5 s, cut dead when he goes on | a clip that tells him to leave | what it cost him, as the thing itself: a bill, a rating, a lost key |
| cringe | something so embarrassing that one looks away | "bruh" or a small cough as a sound only | a judging cat over the game, label "Everybody" | an awkward second of silence, then a cut to black |
| boast | he praises himself | a proud entrance tune for 2 to 4 s, and the fail right after it without a pause | a film hero's line, full picture | golden light on his face, then the picture falls out |
| praise | somebody says something true or nice | "wah, kya scene hai" and lines like it, 1 to 2 s | applause, short | a proud father from a film, label "Chat" |
| cute | an animal, a child of the game, a sweet moment | hearts and a soft light, 2 to 3 s | a small meow or a sparkle | a melting meme, label "Me" |
| cold moment | he does something cool without a word | the beat everybody knows for such moments, 2 to 3 s, his large face | slowly nearer in grey with one deep hit | a hero who walks without looking back, full picture |
| politics | he or a friend talks of politicians, the news, the country | his words whole, his large face, nothing over it | after the sentence: a politician's famous line, one, full picture | a news jingle or a card like "breaking news" |
| glitch | the game breaks: a person in a wall, a flying car | the picture stands still with "?" and one odd sound | a meme labelled with the game studio's name | the error sound of a computer, twice |
| montage | many short tries or a tour, told fast | one piece of music, loud ("level": "full"), the cuts on its beat | a number for each try, one pop each | one sentence of his over all of it |
| opening | the first 40 seconds | the funniest exchange whole, with its meme, in the first 10 s | the teaser in grey with a beat, stopped before the answer | a serious line of the game, broken at once by his first fail |
| ending | the last seconds | his last funny word, a freeze, "to be continued" with its tune | a card ("Thanks for watching", or a joke about it) with a short loud sound | a meme that has had enough: "bas karo bhai" |

*EditKaro:* the table is `data/fun_moments.json` (the editor gets it in `polish-input.txt`), the tools are in `fun.py` and `funscene.py`: labels, music
at a moment (`"mood"`, `"until"`), looks, comments, an ending card. What stays checked by code: never over his words, one thing on the picture at a time,
a sound with every joke, the same meme once unless it is a running joke, a plain sound not again within 20 seconds, a comment only when it was
really written or read out, never a name. The library offers first what his last three videos didn't have (`python run.py library --memes`);
a version that was thrown away is no video (EK-055).
**Texts move with the feeling (EK-043):** the table in the editor's input also names a movement and a style for a written text (a fail swings in like a loose sign, a thought comes letter by letter, a hero moment gets wide film
letters). Calm ones are the normal case; a text stands still for most of its time.
**A written joke is a thing (EK-043, since his review of 27 December):** first ask what it talks about, and draw that: a lab report, a bill, breaking news, a driver's rating, a wanted poster, a framed picture with a
garland, a phone message, an error window (`python run.py fun --designs` lists all). Letters alone when nothing fits. The text gets shorter then: the thing tells the rest. A running joke keeps its thing.
