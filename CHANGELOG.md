# Changelog

## Unreleased
- **Eight small faults of the last stream videos** (EK-055, 2 Jan 2027). What changes a picture or a time counts for videos begun from today on; a finished one that is built again stays as you saw it.
  - **A written line never lies on your face** when your webcam stands large: it goes to the next usual place of its design, and the build says so (`"joke_off_face"`).
  - **A joke that only moved a little** on the same picture keeps the judge's answer; before, every small move asked a helper again.
  - **A misheard line in large letters in the opening is found.** Where the words sound odd (the same word three times in a row, a word of over a second, an unsure one) those seconds are heard by a second model. Both hear the same: nobody asks. They differ: both
    lines are named, and nothing is changed by itself (`"teaser_hear_twice"`).
  - **"Bhai kya hai?" no longer keeps two empty seconds in the opening** (`"teaser_small_words"`). The line a part is there for stays, and the cut says what went.
  - **A joke that stops the video waits until the game has finished its line,** as it waits for the end of your sentence (`"stop_after_game_line"`; one joke: `"at_once": true`).
  - **A version that was thrown away is no video any more:** the clips and the music it had used are free for the next one. `python run.py fun --forget-version <project>` says the same of a version whose folder is still there.
  - **No word is spelled two ways in one video:** what Claude puts right gets the usual spelling too ("kuchh" = kuch, "Ismen" = Ismein, and new: "paagal" = pagal, "bhaagy" = bhagya). A word you wrote yourself stays letter for letter.
  - **A finished older video is no longer called "not ready"** because of a look at the opening that did not exist when it was made.
  - The way back: each of the four settings has `false` (`docs/usage.md`).
- **The film line a friend would shout at this moment** (EK-054, first part, 1 Jan 2027). Until now a clip was chosen out of one pile of 800; now a moment is first a *kind* of moment (staring, can't wait, hopes crushed ... 38 of them), and each kind has a shelf of lines.
  - **Two helpers choose for each scene.** They see four pictures of it with your faces large, say whose joke it is and at which second, and take a line that says what is there, or none. The same line from both stands; where they differ, the better one stands and the watch page
    asks "Which film line here?" with small clips to play and one click. Nothing waits for you, and a line you named yourself is never asked about.
  - **One scene can carry two lines:** one about who comes in, one about your own faces, each at its second.
  - **Your faces beside the clip** (your idea): a line about you and your friends plays on one half of the picture, your webcam stands large on the other, on the side the one in the clip points to (`"with_faces"`).
  - **A line may last only a second:** a good one of 1.7 seconds was thrown out as "too short" before its words were heard.
  - **"Not here" is not "never":** your answer is kept for that scene and the clip stays on its shelf; what you picked is offered first the next time.
  - **Your whole gaming library is sorted** (796 clips read once; 415 suit a kind of moment), and the shelves fill beside an edit, never during it: every new clip is heard and looked at before it is offered.
  - **"This video is 18+"** (`"adult_humour": "18+"`): bolder lines first at a flirt, with the same three limits.
  - A line you name is found by its words and kept: `python run.py fun <project> --pick S3 "<film>, <the line>"`. The way back: settings `"film_shelves": false`.
- **The shelves of film lines look after themselves** (EK-054, second part, 2 Jan 2027). Once a week, when a session begins or a video is done, and only while nobody edits and no game runs. It tells you once, in one line.
  - **No line twice:** the same line in the same scene steps behind the better clip (28 in your library), and before anything is fetched its words are compared with what is there, however they are spelled. Each line stands once on a shelf.
  - **Every picture is described once:** one that shows only an ear, a back or a wall is offered last, an end card at a clip's end is cut off.
  - **A clearer copy for a blurred clip,** when the same words are heard in it and it shows the same scene, larger. The old file stays.
  - **New lines for the thinnest shelves,** a few a week: titles first, and only what is known and not there yet is fetched, heard and looked at.
  - **A line that stood in three of your videos in four months** is offered later.
  - **The two helpers say "none" more readily:** they are told what a wrong line costs, and a line that only says once more what was just said counts as none.
  - By hand: `python run.py fun --shelf --care` (`--dry`: only what it would do; `--undo`: back). The way back: settings `"shelf_care": false`.
- **A video made to entertain has two marks now: "clean edit" and "fun"** (EK-053, 1 Jan 2027). The critic's 9.8 only said that the edit has no mistakes, not that anybody laughs.
  - **Three strangers watch it:** one from the meme pages, one with a cheeky group chat, one who came for the game. For every joke and clip each says one word, laughed, smiled, nothing or lost, and what it would have wanted there; then where it waited, where it
    would leave, and whether it would send the video to a friend. Nobody gives a number: code adds the words up, always the same way: how good the jokes are, how often somebody laughs, how long one waits, who stays to the end.
  - **They are never told why a joke is there.** The one stranger of before could read the editor's reason behind every clip, and found nearly everything fitting. The critic doesn't read it in such a video any more either.
  - **Tried on two finished videos:** the one you had refused got 4.1, one you liked 5.8 (the critic: 9.8 and 9.9). Of the five jokes you had refused, they called four weak without being told.
  - **Both marks must reach 9.5.** What most of them got nothing from goes, or something better comes in its place; then fresh strangers look once more. Not reached: you get both marks as they are and the three weakest places, in the message, on the storyboard, on the watch page.
  - **The joke judge has a second question:** does its own pick make it laugh? The best of three weak ones is "none" now. It and the strangers are also told when one way of showing a joke comes very often.
  - **Is their taste yours?** `python run.py fun <project> --said U4 refused --why "..."` keeps your verdict on a joke or a clip (the watch page does it too, now also for clips), and `fun <project> --agree` says how often they met it as you did.
  - **A video that is changed after they watched it** names only weak places that are still in it, at their time of now, and says how many of the named ones are gone.
  - `fun <project> --watch` lets them watch a finished video again, `--score` shows the sums. The standard mode has one stranger, the basic mode none. Walkthroughs and all other videos are as before. The way back: settings `"fun_score": false`.
- **Adult jokes, double meanings and controversial things are jokes like any other** (EK-053), with three limits: nobody fully naked, no pornography, nobody under 18 in a sexual way.
  - **First the editor writes down what the video lives from** (`fun <project> --tone`): a flirt, friends who tease each other, bad luck, anger, suspense. `polish --check` counts how many of the jokes are made of it.
  - **A cheeky set for the gaming library:** 72 clips, songs and sounds (`fun --fill --cheeky`; by itself when a video lives from them). Each is offered only after its pictures were looked at once, and one with a child in it never.
  - **A clip is no longer put in only because everybody knows it.** Six strangers met a well-known clip with a laugh 8 times out of 126, a written joke 18 times out of 66; the hints for the editor say now what a clip needs (`docs/knowledge/gaming.md`).
  - **A joke that goes out leaves no hole:** the check names the place, and something else is looked for. It also says when a video has far fewer clips than your earlier ones.
  - The way back: settings `"adult_humour": false`.
- **The game can be heard now** (EK-053).
  - **The game's characters are louder where nobody in the room talks:** in a stream they lie 13 to 28 dB under you, now about 5. Your own words and your friends' stay exactly as recorded. Wind, steps and an engine rise only a little, a shot keeps its own loudness.
    By itself for gaming videos begun from today on (`python run.py gamevoice <project>` for an older one, `--undo` back). The saved video, the checks and DaVinci Resolve all play it. The way back: settings `"game_voice": "as recorded"`.
  - **A joke about a line nobody can hear is named before you see it.** `polish --check` says `HARD TO HEAR` when the game's line just before a joke lies too far under you, or you talk over it, and offers the line as words on the picture, ready to take over.
    `python run.py fun <project> --heard` shows it for every joke. The helper that judges the jokes is told too.
  - **A line of the game in the opening stays whole.** The look at the opening's seconds cut a shouted line off after one second, because it only knew your own words.
  - **A line of the game can be written on the picture** two or three words at a time, like your own big words (`"kind": "words", "who": "game", "text": ...`).
  - **The strangers and the joke judge read what the game's characters say,** beside what the room says. Without it a whole quarrel was "no words" to them, and they could not know what a clip answers.
- **A clip can play only its last words** (`"begin": 3.5`), when its first seconds hold the video up, and somebody cut out at the waist stands on the lower edge of the picture (`"where": "edge-left"`), no longer in the air (EK-053).
- **What had to be mended by hand in the last two stream videos** (1 Jan 2027). Changes of the picture or the timing count for videos begun from today on; a finished one that is built again stays as you saw it.
  - **A joke that stops the video stops it exactly where the cut is,** when your sentence is over there, however little was cut out (`"stop_at_joins"`).
  - **The words over a stream's opening come sentence by sentence,** each when its first word is said: no punch line is read before it is heard, and no "hai!" stands alone (`"teaser_pages"`). A part's words can stand
    somewhere else (`"words_at": "top"`). The subtitles there hold only what is heard, and the fresh look at the opening sees a clip that lies over it.
  - **A meme that comes up out of black begins with its first bright picture;** where somebody speaks in the dark, that picture stands until the clip reaches it, so no word is lost (`"meme_bright_start"`; `fun --bright` looks
    through the clips you have already).
  - **A chapter card on the first word of a new scene lies over the jump itself.** Before, the new scene blinked for a moment first (`"title_at_join"`).
  - **A written joke leaves a busy picture for a much calmer one** among its usual places, and white letters leave a light ground (`"joke_calm_place"`; `"where"` always wins).
  - **More house spellings:** "ke lie" is "ke liye", "Tin" is "teen", "too" is "tu" where the words beside it say so, and "waah", "sawaal", "boliye", "samajhiye", "gaadi" (`"captions_neighbours"`). "Me too" and "a lie" stay.
  - **A choice between two options can have a second short sound when one is taken** (`"then"`), and `polish --check` offers three when it would be silent.
  - **Said to the editor now, silent before,** each a line and never a change: a scene that begins after the thing it is about, with the seconds before it (list, `takes`, `cut`); the same thing said over and over in live
    talk (`takes`, `cut`); a stop that would freeze your face halfway to large; three clips of the same person in one video (`polish --check`).
  - **One line in plan.json shows another moment of your own recording over your words** (`"stream": [from, to]`): the seconds of the fall while you ask what happened, your webcam of now over it, exact to the picture.
  - **The critic:** a serious problem that was put right before anybody looked a second time goes into the next round, which looks only at what changed; before, a whole new round was left. And `critic --stop` no longer writes
    that you said stop when you didn't (`--why`).
- **The guides are held against the program.** Every command, switch, setting and link that a page names is looked up by the tests now. Of 63 pages, one (an old plan) named commands that do not exist; it says so now.
- **A silent place is found before the video is saved, not after it.** A frozen picture whose sound ends early and a pause in the recording right behind it are one silence to a viewer. `autopilot --check` hears both together now, with the music and
  the effects: on four finished videos it names the same places as the saved files do, to a tenth of a second, in about 2 seconds.
- **A corrected word leaves the other "dollars" alone.** One misheard "dollars" was put right, and "375 dollars" in the posting texts changed with it. A plural of an everyday word counts as an everyday word now: it changes only in the line you corrected.
- **What your viewers did** (SH-004, second part; PostKaro has read the numbers since its 0.21). `python run.py viewers <project>` lays YouTube's "still watching" curve over your edit and names the three moments people went back to, the three where they
  left, how many the opening kept, and every scene.
  - **Honest first:** under about 1,000 real plays YouTube says nothing, and neither does EditKaro ("too few to tell"). A bump that could be chance is called that. Two jokes in the same 6 or 7 seconds share a number.
  - **By itself:** once a day EditKaro looks whether one of your videos has enough viewers now. The clear moments stand on the watch page, each with a button.
  - **A rule only with your yes,** and only when three of your videos show the same. No viewer's name is kept, and no comment.
  - The way back: settings `"learn_viewers": false`.
- **Small faults, found while making the last two stream videos** (31 Dec 2026).
  - **No silent place under a joke that stands.** `polish --check` names every freeze, black card and written joke that is silent for 1.2 seconds or more, each on a line of its own, with up to three sounds of the same feeling that last as
    long. `autopilot --check` says how many are left, and a saved video is listened to once at the end. The silence is the joke? `"silence": true`.
  - **Every second of a stream's opening earns its place,** by a good movement or by a good line. No number says how long it is any more. The fresh helper now gets a picture every half second and names the seconds in which nothing new is
    seen; they are taken off, never in the middle of a word and never from a part you asked for. A part that is there for your line keeps the line, whatever the picture shows. Film reviews and all other videos open exactly as before. The
    way back: settings `"teaser_trim": false`.
  - **A corrected word moves nothing any more:** the lines keep their numbers, also when the new words bring a "?" or a "." with them, so every plan still points at the right line.
  - **A stop that waits for the end of your sentence says where it is now.** A sound that stops the video holds the picture that is there (it was black). A freeze at the end of a scene shows that scene, never the first picture of the next one.
  - **The last word of a scene is said to its end.**
  - **The critic and the stranger see the opening as it plays,** with its look and the words on it.
  - **Less to read that is nothing:** a game's noise written down as "ja, ja, ja" is no finding, joins of an older cut don't count, a line that is only a little shorter is not "gone", and a mark about a misheard word goes when the word is corrected.
  - **Said now, silent before:** a single short word that goes with what was cut beside it, and a piece of music whose last word is gone.
  - **Faster:** `polish --check` 3 to 7 seconds instead of 61 to 75 in a 13-minute video, `fun --judge` names what must be mended in 1 to 2 seconds instead of 28.
- **A stream's opening shows the event itself, and jokes a stranger understands** (EK-052), after your review of the video of 30 December.
  - **The opening is chosen by what is seen:** the seconds in which something falls, breaks or blows up, with your reaction, never you talking about it or waiting for it. Code moves a part that only held your line onto its event, a part of a scene in which
    nothing happens goes back, and a fresh helper looks at the pictures of each part before the video is built. For a video that is made already: `python run.py stream <video> --opening`.
  - **Words in the opening:** a line of yours that is hard to hear stands on the picture, and so does your strongest one. Never what somebody in the game says.
  - **The joke judge knows only what a viewer knows:** two pictures and the last words heard. Nobody explains the moment to it any more, and "I don't get it" throws a joke out. `fun <project> --judge --again U7` asks a fresh judge once more.
  - **Jokes from the picture, in every video made to entertain:** a helper who hears nothing goes through pictures of the whole cut and what the game itself writes: who had bad luck, what can't be, what happens behind you, what comes back
    (`fun <project> --look`). Its finds compete with those from your words, nobody tells the judge which is which, and the better one wins.
  - **A second look at the quiet stretches** (`fun <project> --quiet`): every stretch without anything that is longer than usual in your earlier videos gets a moment, or one line why not. `fun <project> --count` puts the video beside your earlier ones. No number is a rule.
  - Film reviews and all other videos keep their opening exactly as it was. The way back, one by one: settings `"stream_teaser": "words"`, `"teaser_words": false`, `"joke_stranger": false`, `"fun_from_picture": false`. The basic mode goes without the look at the picture.
- **Your own voice, once** (EK-047, first part). You read 11 short lines into your phone, and EditKaro can speak a script in a copy of your voice.
  - **The page to read from:** [docs/your-voice.md](docs/your-voice.md), in Hinglish and English, a line for him and for her. One take, mistakes and all: EditKaro finds every line and the best try of it, and names a line that is missing or too noisy.
  - **Permission first.** The first line is your permission. Without it, or in another voice, nothing is copied, and no setting changes that. Other speakers are left out and named.
  - **You hear a sample** before anything is used, and only "yes, that's me" switches your voice on. It stays on your computer. "Forget my voice" shows what goes, then deletes it with every sound made from it.
  - **A feeling is spoken with your own feeling:** an excited line follows your excited line. Every line is spoken four times and checked by the speech model, which doesn't know the text. A line that isn't right is named.
  - **How you talk:** a page about your speed, your pauses, the words you like. It makes a script sound like you.
  - **Don't want to record? "Use Jahnavi":** one ready voice, a woman, made by a computer.
  - **It needs an NVIDIA card with 4 GB** and a voice model of about 10 GB with its programs, which comes only after your yes to its size and licence. Without such a card you get the lines to read yourself, and that is the best voice anyway.
  - New commands: `python run.py myvoice`, `python run.py say`. New setting: `"voice_model"`. The advert for your website comes with the second part. No other edit changes.
- **Three modes: basic, standard and advanced** (EK-048). One word says how much work goes into a full edit or a stream's video, and so how much of your Claude limit it uses.
  - **Say it with your request:** "basic mode" (also "quick", "save my limit"), or "advanced mode" (also "deep", "best quality"). Say nothing: standard. The first message tells you what is left out and the word that brings it back.
  - **Basic:** clips only for the films, games and people you name, your library first; a gaming video with memes, sounds and your large face; the automatic checks. **Standard:** everything your words need, drawn jokes, music, and a critic who looks at the
    finished edit once, with one round of repairs. **Advanced:** also helpers who look up the best footage, three ideas for each joke, and up to three rounds of repairs. That is what EditKaro did for every video until now.
  - **The same in all three:** the clean cut, good sound, private things out, every automatic check, your yes to the plan and the storyboard, DaVinci Resolve.
  - **Your wish is stronger:** "basic, but with the critic". Then your own settings, then the mode. In the middle of an edit only the steps still to come follow a new word.
  - For all your videos, or for each kind: `"mode"` in `settings.local.json`. `python run.py mode` shows the table, `python run.py mode <project>` one video. `python run.py timing <project>` says the mode.
  - New switches, each also by itself: `"broll_only"`, `"viewer_looks"`, `"joke_designs"`, `"gaming_music_looks"`, and `"research": "library"`.
  - **What changes for you when you say nothing:** a new video is made in standard mode, with less work than before. The way back: `"mode": "advanced"`, or `"off"`. A video you began before goes on as it began.
- **The gaming library comes with your first gaming video** (EK-049), not with the setup: whoever never edits a game never gets it.
  - **A first set of about 150 famous memes, sounds and free pieces of music,** collected beside the edit, once (about 125 MB, an hour; the edit doesn't wait). EditKaro brings only their names and the words said in them; your
    computer looks for each one, and a meme stays only when its words are really heard in it.
  - **And the clips people use this month:** a helper looks them up, only things seen in two places.
  - **"Remove the gaming library"** (`python run.py library --memes --remove`): you see how big it is, only your yes deletes it, your own memes stay, and the next gaming video brings it back.
  - By hand: `python run.py fun --fill`. A library that has something in it stays as it is.
  - The weekly look for new memes works on every computer now, not only with a list of places of its own.
  - What only some videos need, with sizes: [docs/requirements.md](docs/requirements.md).
  - The way back: settings `"fun_starter": false`.
- **Humour that stays current in gaming videos** (EK-045).
  - **What people in India laugh about now:** before a stream is edited, EditKaro looks up the jokes, phrases and sounds of these weeks and the news of your game: how each is used, where it was seen, since when, and what is old by now
    (`python run.py fun --now`, "show me the trends"). It counts only when it was seen in two places; EditKaro opens every page and takes the page's own date.
    When nobody says how people use a joke, it waits on the list, and the editor doesn't get it.
  - **Read once a week by itself:** the newest videos of about ten gaming channels, what several viewers write under them (never who), what their editors put in, which sounds climbed.
  - **Never forced in:** only where the moment fits, and the storyboard says why. A video without one is fine. Film reviews and all other videos are planned exactly as before.
  - One helper for this and for the clips of the month in the gaming library.
  - **Three ideas for every written joke.** Claude writes three different ideas for a moment, and a fresh helper who never met the writer picks one, or none, before anything is drawn. A moment without a joke is better than a weak one. A rebuild never asks again.
  - **It remembers which jokes you liked,** with your own words, from what you write on the watch page (`python run.py fun --loved`); the next jokes are written with that in mind.
  - **A page to test it on yourself:** old and new jokes side by side, nothing says which is which, and your picks decide whether the new way stays (`python run.py fun --proof`).
  - **What real viewers watch again** (`python run.py fun --replays`): EditKaro reads the public "most replayed" curve of good gaming videos of other people, and how many viewers name which second in a comment, and lays it over what their editors put in. Each kind of moment gets
    a number against the rest of the same video, with how far off it can be. The edit is told only what is clear ("viewers go back to this"): it says what comes first, it forbids nothing. Until something is clear, nothing changes. Four more videos a week, by itself.
  - **Music that doesn't wear out:** the pieces your videos had least often are offered first, two versions of one video count as one, and two pieces of one maker stand side by side only when there is no other. A new piece is checked before it goes on the shelf: does it play, is it there already (known by its notes), does
    somebody sing in it? `python run.py fun --music` shows how many there are of each mood; "never use this one again" takes one out for good. The first set for a new computer has 29 pieces instead of 20.
  - The way back: settings `"fun_now": false`, `"joke_versions": 1` for one idea a joke, `"fun_replays": false` and `"music_new_first": false`.
- **Good gameplay counts too, even when you say nothing** (EK-051), in a video made from a stream.
  - **It finds it by itself:** where you play and say little, the helper that reads the stream looks three times as closely. Every scene gets a second number: would somebody who loves games enjoy this without a word? What that is depends on the
    game: a fight without a hit, a silent kill, a narrow escape, a clever way in, a view.
  - **Your jokes don't lose:** the better of the two numbers counts, and when a video gets too long, gameplay leaves before a joke does.
  - **The story decides.** Such a scene comes in only for what it does in the story, often only with its best seconds. One that stays out gets a reason you can read.
  - **On autopilot** a fresh helper that knows nothing of it reads whether the story still flows, with these scenes and without them. What breaks it goes out. The message at the end says in one line what came in, what stayed out, and why.
  - Reading a stream costs 5 to 29 % more. A walkthrough and all other videos stay as they are.
  - The way back: settings `"gaming_gameplay": false`.
- **A second video from the same stream, only when it is really there** (EK-046).
  - **The first video stays as it was:** the whole stream to choose from, and the helper that chooses it isn't told that somebody looks for more.
  - **Then a fresh look:** is there another video in it that somebody would click on by itself? The normal answer is no, and then you hear nothing of it.
  - **An idea is judged by a stranger** who gets it together with your first video, mixed up, and doesn't know which is which. Would click, would stay, would still want the other one: it is made, after the first one is completely finished.
    Not sure: you get one line, and "make it too" makes it.
  - **No fixed rules:** a scene may be in both videos, and the second one may be short.
  - **Compared at the end:** when the finished second one is clearly weaker, the message and the watch page say "I would not upload it".
  - "Only one video from this stream", or settings `"stream_videos": "one"`.
- **Moving graphics and the graphics card: measured, nothing changes** (EK-050). The same ten graphics were drawn on the processor (212 seconds) and on the card (215 seconds): no gain, so they stay where they are. An experimental way of the
  engine saves 18 % on the card, less than the quarter we wanted to see before relying on it. `python run.py gpu` now lists the moving graphics with the reason, and `python run.py timing <project>` names them. The numbers: [docs/research.md](docs/research.md).
- Fixed: EditKaro works on Python 3.10 and 3.11 again (five files could not be read there).
- Fixed: a stream's list that had become a video was made again when somebody opened it later, and forgot your yes. It stays now until `--undo`.
- **Repaired: the watch page after a clean-up** (EK-044). The clean-up deletes the small clips of the places where a video stops for a joke, and the page then counted the finished video 1 to 2 minutes too short: its buttons and
  cards pointed to an earlier moment. Now every time is the finished video's own, also in the chapters, the captions and "look at this before you upload".

## 2.5.0 (2026-12-28): the watch page
One task (EK-044), from the owner's first look at eight finished stream videos. To update: `git pull`. Nothing new to install.

- **A video made on autopilot ends on a page,** where you watch it and say what should change (`python run.py watch <project>`; any other saved video: "show me the finished video").
  - **A player with an editor's keys:** the space bar plays and pauses, the left and right arrow keys jump 10 seconds, one picture at a time, speed, full screen. Marks on its line show the places to look at.
  - **A button for every place worth a look** before you upload, what was decided for you and why, what EditKaro is not sure about.
  - **The whole storyboard below:** a picture of every moment, which plays the video from there, with a box under each. The video stays beside the cards while you read.
  - **One button sends everything,** the big box and the cards' boxes. A waiting Claude starts at once, and knows which moment each line means; if none waits, Claude opens with your words in its box.
  - **After the change** the page offers you the new video, with what was done from your feedback in green.
  - **It lives on its own:** it stays when the Claude window closes. After a restart of the computer its link works again as soon as Claude is open in this folder, and `output/watch.html` opens with a double click at any time.
  - On your computer only: nothing is uploaded, no other website can read it or send to it.
  - The way back: settings `"watch_page": false`. New setting `"claude_app"`: where the button opens Claude.
- Fixed: one of EditKaro's own tests failed on Windows computers that give their temp folder a short name.
- Fixed: the subtitles left out a word here and there ("Looks a hard drive"), where the speech model had given it no length: 139 words in eight videos.
- Fixed: the music credits in a YouTube description say each maker's licence once, not once for every piece (one video had 4,266 of YouTube's 5,000 characters in credits).

## 2.4.0 (2026-12-28): autopilot, videos made to laugh at, documentaries
Eleven tasks (EK-032 to EK-038 and EK-040 to EK-043): what could still be better after 2.3.0, and what the owner missed in the first videos made from his streams. To update: `git pull`, then `python install.py` once.
Finished videos stay as they are; everything new has its way back below.

- **Written jokes are real moving graphics** (EK-043). Not words with a black border that pop up: the joke is drawn as the thing it talks about.
  - **29 designs:** a lab report that gets its stamp, a bill whose total comes last, breaking news, a driver's rating, a wanted poster, a framed picture with a garland for the biker who did nothing, phone messages, a missed
    call, a search box, "mission passed", an error window ... and good letters when nothing fits. `python run.py fun --designs sheet.jpg` shows them all.
  - **With a piece of the game in it:** the face or figure in a frame or on a poster is cut from the game's own picture.
  - **The sound falls with the stamp,** the last star or the sign that stops, not before it.
  - **Names on memes are small yellow tags** that slide in; your own words have a soft shadow instead of a black border, also when they move.
  - A joke may stand up to 20 seconds after the word or event it hangs on (it was 8).
  - The way back: `"design": "plain"` for one text, settings `"text_animations": "simple"` for all.
- **Texts that move like creators' texts** (EK-043). Written jokes, single words, the words on a frozen picture, titles and the last card.
  - **Twelve movements,** learned from twelve presets of a phone editing app: they spring in, open from a line, slide, tilt and fall away, fly in like a flag, turn in from both sides, swing like a sign, come letter by letter ...
    With real motion blur, and a spring that comes to rest.
  - **Six looks:** as before, yellow comic letters, fat letters with a long shadow, a glow, a gradient, wide film letters. Two free fonts came in; Hindi letters keep theirs.
  - **Two new things:** a big title in the middle of the picture (a small line above it, and the picture can close behind it), and the black bars of a cinema film.
  - **Chosen by the moment,** the calm ones are the normal case. A text stands still for most of its time.
  - Finished videos stay exactly as they are. The way back: settings `"text_animations": "simple"`.
- **Autopilot** (EK-042): one word, no questions. "Edit this video on autopilot: (path)" makes the full edit from start to end and gives you the finished video.
  - **A live stream does it by itself:** "edit this stream: (link)" is all it needs. "Show me the list first" or "ask me" brings the questions back.
  - **One message at the end:** the video, what was decided for you and why (with the words that change it), what to look at before you upload, what EditKaro is not sure about.
  - **No check is left out:** the video can't be saved while the critic, the viewer, a test or the storyboard is missing, or was made for an older edit.
  - **What it decided never counts as your taste** when EditKaro learns. It never deletes, posts, pays, logs in or blurs your room without you.
  - "Edit this: (link)" finds out by itself whether the link is a live stream or a normal video.
  - The way back: settings `"autopilot": false`.
- **Calls stay in** (EK-041): a call with a friend in a stream is a scene like any other when it is funny or about the game. Only private data goes out: a phone number, an address, a password, a bank or account page.
- **Videos from your streams are made to laugh at** (EK-041). Not a walkthrough with a few jokes: entertainment, unless you say "walkthrough".
  - **Learned first.** 24 more highlight videos were watched with their sound, 1,074 added things written down: what editors put at a fail, a fake-sad loss, a chase, a long wait, a rude viewer ...
    ([docs/knowledge/gaming.md](docs/knowledge/gaming.md), "Entertainment videos": 36 kinds of moment, three choices each).
  - **No number any more.** The moment decides, more or none. Nothing over your words or before your own reaction; every written joke, black card and frozen picture has a sound.
  - **Music when the moment comes:** sad, funny, a chase, waiting, sneaking, a win, love, suspense, a cold walk. It starts and stops with the moment, dead right before a joke, quieter under your words.
  - **New tools:** a word on a meme ("Chat", "Me"), grey with rain, colours, old film, a funny mirror, a shake, a viewer's comment without the name (never a made-up one), a last card.
  - **A library of memes, sounds and music** inside the B-roll library (`python run.py library --memes`, `--open` = a page to look and listen), each with its source and the videos that used it. Two videos in a row don't
    get the same ones.
  - **It stays fresh:** once a week it looks at what is new and what is played now (`python run.py fun --fresh`); what goes out of fashion is offered last, never deleted.
  - **The stream's chat** is read with the stream (without names), where the site kept it.
  - **Look at this before you upload.** Nothing you or a friend said goes out because it is delicate (a religion, a caste, a double meaning): the storyboard names the place, with its time in the
    finished video, and `final` says it again. Memes with a child in them, film blood, a religious person or another site's sign are kept and marked too; the ones with a sign are offered last.
    EditKaro itself never adds sexual pictures or sounds, a real child who is hurt, bullied or laughed at, a real person's death, or hate against people for their religion or caste.
  - The way back: "it's a walkthrough", or settings `"gaming_entertainment": false`.
  - Fixed on the way: a small preview (`render --size 480`) of a video with an opening stopped with an error, and showed only the top left corner of every picture laid over it.
- **The fun in a gaming video** (EK-040). Memes, written jokes, single words popping up, emojis, the picture frozen in grey, a cut to black, funny sounds.
  - **Learned first.** Eight popular Hindi gaming videos were watched second by second, together with the seconds viewers replay most
    ([docs/knowledge/gaming.md](docs/knowledge/gaming.md), "The fun"). Few things on the right second; a meme says again what you just said; silence is the
    strongest tool.
  - **The video waits.** A meme that fills the picture, a freeze and a black cut stop the video for a second or two, as the TV beep does. Nothing of what you say is covered,
    and the captions, the chapters and the Resolve file stay on time. A sticker can stop it too (the game stands still behind it), and money or confetti falls over
    the whole picture.
  - **A shelf of memes and sounds** (`python run.py fun`), sorted by feeling, each with its source. Your own folder comes first (settings `"fun_folder"`). What stays off
    it: "Look at this before you upload", above.
  - **Limits by code:** never while you or the game's story talks, 4 seconds between two, the same one once in a video (a running joke at most four times), and a most per minute.
  - **You decide.** Each one is on the storyboard with a button that takes it out. In Resolve each is one clip. A meme you take out there is learned as a meme, not as the TV break.
  - **A viewer who doesn't know you** (a new helper) watches the finished edit: where would they leave, which joke doesn't land? That is repaired first, at most twice.
  - **The opening stays clean.** A label, a meme or its sound that belongs to the video itself no longer shows or is heard in the saved video's opening
    (in Resolve it was left out already).
  - **A video from a stream gets 10 to 15 minutes** when you name no length: the good scenes decide, never more than 15.
  - The way back: "no memes in this one", settings `"gaming_fun": false`; `"light"`: sounds and jokes, no clips.
- **A whole stream is ready much sooner** (EK-034). For a stream of 2 h 34 min the words took 1 h 44 min; now it is 33 minutes, on a busy computer.
  - **It looks before it listens.** Parts without sound (YouTube mutes a stream where a song played) and break screens ("Be Right Back") are found in a minute or two
    and never written down. Your whole channel at once: "list my streams: (link)" says for each one how long it is and what of it can be used. 12 streams, 22 hours: 5 minutes.
  - **It listens twice.** First quickly to everything, good enough to choose the scenes from. After your yes, carefully to the chosen ones only, so the cut and the
    captions are as good as before. The quick words can't slip into an edit.
  - **Checked:** four helpers read the same stream again from the quick words. All 13 scenes of the finished video were found again, and the ten strongest too; two
    small jokes were missed.
  - **A game that talks English doesn't make you English.** One of the owner's streams was guessed "English" because of the game's characters, and his Hindi was written
    down as an English translation. A little Hindi in the sound is enough now, listened for at eight places (settings `"language"` or `--lang` is stronger).
  - **Words you have already** from another copy of the same stream can be used (`--words`): their times are fitted, and another recording is refused.
  - **A scene can be shorter than it was read.** The chooser may end a scene before a private phone call or leave out a dull middle; the video never goes past
    such an edge, not even for a breath of air.
  - The way back: settings `"stream_words": "careful"`.
- **EditKaro learns when you change who is on screen** (EK-035). You put your face large in a gaming video, or took it out; you showed the guest where
  EditKaro showed you. "Learn from my edit" didn't look at that until now.
  - **It is told, once each, with its time and its reason.** "2:15 your face stays small. EditKaro had made it large for a smile." "6:02 your face stays small.
    Again for a smile." It sees a large face you deleted, switched off, made longer or shorter, moved, or made yourself; which of two recordings is
    seen; the small picture's corner and size. Also after you cut the video shorter. What you didn't change is not told, nor what lies under your B-roll.
  - **The third time, or in the second video, it asks,** in plain words and with the reason: "Don't make my face large for a small smile, in gaming videos. Yes
    or no?" A smile, a laugh and a shock are three different things. Did you do the opposite too, it doesn't ask.
  - **After your yes the next video of that kind does it by itself,** and its storyboard says why: "(your rule R12)". It follows: no large face for a smile (a
    laugh, a shock ...), or always one; how long your face stays; jump, glide or creep; your corner and its size; your screen where it showed your face; not both side by
    side when both laugh (at the start ...); the one who listens less or more often; the shortest view. The limits stay (never more than three large faces a
    minute, never over what the game's characters say or where you work), and what you ask for at one place is stronger. What code can't do by itself is
    said: "Claude will watch for it".
  - **A warning before you upload:** something private on your screen that EditKaro had blurred can be read again.
  - **Fixed on the way:** a black-and-white teaser at the start was told as "yours: B-roll" when you learned from an edit.
  - Your edit in Resolve is only read. A compound clip, and a picture moved by hand inside one clip, can't be read: it says so and learns nothing there.
  - The way back: `learn --rules --retire 12 --why "..."` for one rule; settings `"learn_views": false` for all of it.
- **A documentary from your voice alone** (EK-032): "make a documentary from this: (your voice recording)".
  - **A sound file starts a project** (wav, mp3, m4a, flac, ogg, aac; `ingest "<voice.wav>"`, `--vertical` for a vertical video). The mistakes go as always; a story
    teller's pauses up to 1.2 seconds stay. Nothing looks for your face, asks about the blur or zooms on you.
  - **Every second has a picture.** What the plan leaves empty is filled: the picture before stays longer (at most 9 seconds), another part of the same picture, a
    card with the date or the place. What is still empty is a red card on the storyboard with a box: "what do you want to see here?" The finished
    video is never black. Still pictures always move, in and out by turns.
  - **Old pictures come first:** Wikimedia Commons, the Cleveland Museum of Art, The Metropolitan Museum of Art, the Rijksmuseum, then free old footage, then stock, and
    YouTube only when nothing was found. Each has its year ("painted about 1580, 130 years after the siege"), and the credit lines that must be in the
    video's description are written for you.
    When Wikimedia says "too many requests", EditKaro waits and asks again; no picture is lost by it.
  - **Prophets, the Sikh Gurus and others whom believers do not picture** never get a picture by EditKaro's choice; it asks you once. A picture of your own is
    always used. A film scene shows its name and year, so nobody takes it for real.
  - **A date and place card, and a line of years or days** (`when`, `years`): the line comes back further along ("Day 10", then "Day 13"). Only what you say.
  - **Maps that move** (`python run.py map <project>`): a state grows from year to year, places and a dashed way come on their words. **Nothing without a
    source:** old borders only from a file made by historians, with "about 1450" when the year isn't exact; a place or a way only from a page whose sentence
    names it. No source: not drawn, and you are told.
  - **India on a map of today** always has all of Jammu and Kashmir, Ladakh and Arunachal Pradesh: checked with seven places before every such map; any other
    outline is refused.
  - The map files (88 MB) are fetched once, when a video has its first map.
  - The way back: settings `"voice_only": false`, `"history_first": false`, `"maps": false`; or say "no maps in this one". Your other videos are edited as before.
- **Words that were hard to hear: you listen once, and it is right everywhere** (EK-033). In a game stream, or with bad sound, some words are written
  down wrong, and the captions showed them all.
  - **A short list, 8 words at most, once a video.** A page opens: press **Play**, hear the line, write the right word (or click a guess), Enter for the next one, Send. "Leave
    it" means it is right; "Not me" means the game is talking there, so it gets no caption. The words most people read come first: title and opening, names, words
    on screen, captions.
  - **Little is asked.** A clear recording has no list at all. A name the video knows, only spelled another way, is put right by itself, and told. A line the game writes on
    the screen itself isn't asked.
  - **One answer goes everywhere:** captions, transcript, words on screen, joke texts, the plans, the title and the YouTube texts. It stays when the edit is made again and
    when the words are written down again. Every word you correct in the chat (`fixword`) does the same now.
  - **Nothing waits for you.** The edit goes on while the page is open; what you don't answer stays as it was heard. Nobody asks you twice, also not about the same moment in
    another video made from the same stream.
  - **A name you corrected is right by itself in your next video of the same game or series,** and you are told in one line. Never an everyday word, never another game,
    never anything with a "nahin" in it. "Take back what you put right" undoes it. The names stay on this computer.
  - The way back: settings `"ask_unclear_words": 0` and `"remember_names": false`.
- **Your gaming videos can follow the channels you like** (EK-037). Send links of two or more gaming videos: "learn how these gaming videos are edited".
  - **You get a table with three columns:** what EditKaro does now, what these videos do, what would change. How often the player's face gets large, how long, how large
    and how fast; which movement comes on a laugh or a scream; the game coming closer; memes, joke captions, frozen pictures and black cuts.
  - **Nothing changes before your yes,** and only the lines you say yes to ("1, 3 and 4"). Gaming videos you begin after that follow them, and the storyboard says so. Older
    edits stay as they are.
  - **Honest numbers.** They are measured by code on every single picture. A line needs at least two videos and enough examples, else it says "too few to tell" and stays. A game's own
    camera, a player who leans forward and somebody else's face are not counted as edits. What code can't tell (the editor's sounds, slow zooms) it says.
  - **You are stronger:** what you say for a video, your own rules, your preferences and your settings always come before the card.
  - **See it first:** a stretch of one of your videos twice, side by side, as now and with the card (`style gaming --compare`), also before your yes.
  - The movie-review card and its edits stay exactly as they were. No name and no link is in the card, those stay on your computer.
  - The way back: "without the card" for one video, `style gaming --override <line> --off` for one line, settings `"style_by_kind": false` for all.
- **Every make of graphics card** (EK-038). EditKaro asked only NVIDIA cards. Now it knows AMD's and Intel's chips too, also the small one inside a processor.
  - **With an NVIDIA card nothing changes.** Every instruction was photographed before the first change, and a test compares them letter by letter.
  - **A card has to earn it.** On another make each step tries itself once on your computer: at least 1.3 times as fast, the same answers, as good a picture, a
    file not much bigger. Else the processor does it, as before. A driver that crashes ends the trial, not your edit; a chip that stops in the middle: the processor goes on.
  - **Measured on the small AMD chip in a laptop processor** (the computer was busy): a 4K video written 3 to 4 times as fast, a blurred copy 3 times, the
    outline for the blur 3 times, the pictures of a B-roll search and the words on them twice, whose voice it is 5 times. Not faster, so left on the processor: 1080p
    video, the shape of your hands, the voice cleaner.
  - **Your words stay with the processor there.** The one way that runs on such a chip was slower and lost two words of three (docs/research.md).
  - `python run.py gpu` names every chip in the computer and which one is used; `"card"` in settings.json chooses (`auto`, `nvidia`, `amd`, `intel`, `off`);
    `"encoder": "card"` takes the card's encoder in any case; `gpu --report` prints everything as one text to send, without names or folders.
  - **An honest table** in docs/requirements.md: what was tried and on what, what should work, what doesn't. Intel and Linux are written by the makers' pages and
    tested with made-up answers only.
  - `install.py`: no NVIDIA card is no warning any more; it says what this computer will use.
- **Two recordings at once, when one of them comes in parts** (EK-036): "these belong together: `<camera 1>`, `<camera 2>` and `<screen 1>`, `<screen 2>`,
  `<screen 3>`".
  - **Every file finds its place by its sound,** also a file that lies over two others, a recorder that was stopped and started again, and a clock that runs
    a little fast. Each stretch is within one picture at its start, middle and end. A sentence that goes is cut out of both, also over the edge of two files.
  - **A pause inside one file is found,** up to ten of them, also with one file for each side: who was paused, when, and for how long.
  - **Where only one was running:** your camera is seen where the screen was off. Where your camera was off and you talked on, that stretch is a part of the
    video, and your screen is seen. Without a word it is left out. It says so each time and prints the line that keeps it.
  - **It never guesses.** A file without a place is named with the reason, and the others stay lined up: give one moment for it, leave it out, or say that
    nothing ran beside it. A wrong order is told with the right command, and nothing is made. Music over a pause: it asks.
  - **One sound for the whole video,** chosen once; where that microphone was off, the other one is heard, as loud.
  - One file for each side without a pause is made exactly as before. The way back: `python run.py pair <project> --alone`.
  - **New warning:** with the screen's sound chosen and the screen recorder started later than the camera, your first words have no sound in the video.
    It now says so and names the way out (`--sound first`).
- **A setup guide to send to someone** ([docs/setup-guide.pdf](docs/setup-guide.pdf)): 2 pages to read or print, from installing DaVinci Resolve and
  the Claude app to the first edit. The demo video now plays right on the README page.
- **Repaired while the first videos were made with all of this:**
  - A written joke has its words as its name on the storyboard and in Resolve, not the name of its sound.
  - The answer of the viewer who doesn't know you stays when the critic starts again, so the same video isn't watched twice for nothing.
  - The sheet with every meme and joke comes in pages that can be read. In one long picture the helpers saw each joke as small as a stamp.
  - No rule about how close memes may come: the moment decides. The check of a plan names a frozen picture that stands on in silence after its sound.
  - Black or white bars that somebody's phone baked into a meme clip are cut off, and the sides are filled with the clip itself, blurred. Every fourth clip in the library had them. A green-screen clip between such bars is known as one now, and cut out.
  - Two jokes on screen at the same moment are named in the check of the plan; before, the second one was left out while building.
  - Drawn jokes read well on a phone: larger small lines on every card, and the worn ink of a stamp no longer eats its letters. Each card's true size is known now, so its free place beside your webcam is found right.
  - The second line of a drawn joke, which is often the punchline, is larger on the bill, the phone message, the garland, the shop sign, the poster and the award, and a long one splits evenly.
  - A drawn clock under one minute counts "4.79", not "04:79".
  - "Look at this before you upload" names the first second of a meme that stops the video, not its last.
  - The stamp on a drawn report is red when it says no ("FAIL", "Rejected", "Nahi"), green otherwise, and a "Pass" is written in green. `"failed"` decides it yourself. A school's report no longer carries a hospital's red cross.
  - A meme clip that has no sound of its own and stops the video is named in the check of the plan, and gets a sound from the shelf with `"with"`. One stood silent for 3.4 seconds.
  - The drawn phone call shows who rings whom: a call you make has only the red button, somebody ringing you (`"in": true`) has both, a missed call is red. A small card alone on the last picture is drawn larger.
  - A choice on a frozen picture has its drum roll while it is read; it ends as the option is taken. Before, the reading was silent.
  - A word you corrected no longer changes the text of a joke EditKaro wrote itself ("Light him up?" became "Are him up?").
  - In a saved video a joke stays on top when your large face or a clip begins while the joke stands. Before, it disappeared behind it. DaVinci Resolve always had it right.
  - When a frozen picture goes closer to something in the game, only the game moves: your webcam stays whole and where it is. Before, half your face slid out of the picture.
  - The small line above a big title no longer touches it; one of the new fonts is higher than it says.
  - The critic's open points keep their right time when something is cut out after its last look, on the storyboard and in autopilot's message. What was cut out is no longer listed.

## 2.3.0 (2026-12-26): the first big stable release, for every kind of video
Built from the owner's wishes and his three reviews of 25 and 26 December (EK-022 to EK-031). To update: `git pull`, then `python install.py`
once. The better blur model is fetched only when you say yes to its licence.

- **A demo video, and a README with every feature.** EditKaro in 2 min 24 s ([docs/media/demo.mp4](docs/media/demo.mp4)), each feature shown
  while it is named, on real moments from the owner's own videos. The voice is a computer copy of his own, made with his permission. EditKaro put it
  together itself, from a recording with mistakes on purpose; `docs/media/make_demo_video.py` makes it again. The
  README now says which kinds of video it can edit, and lists every feature in one place.
  - **Fixed on the way:** a file of yours in `mine/`, saved again longer or shorter under the same name, still played in the old one's length. Its
    length is now read when the clips are placed.
- **A live stream becomes a YouTube video** (EK-030): "edit this stream, 10 minutes: (link or file)".
  - **You no longer pick the piece.** The whole stream is fetched once, written down and looked through. Helpers read all of it with a picture about every
    12 seconds and write down its scenes. One helper then chooses **one story** from them, in the order it happened: a setup stays with its payoff, the
    strongest scene is in, and it ends on the payoff.
  - **You get a list first,** as text or as a page: a picture, what happens, where in your stream, why it is good, how long it plays, a tick box.
    "Without scene 4", "take 9 too", "make it 15 minutes". Nothing is cut before your yes, and a second story in the same stream is offered.
  - **It says when the length doesn't fit:** "there are 14 good minutes; you asked for 10", or "only 7 are good enough". It never fills up.
  - **The video is a project of its own** next to the stream's, from the same file. Every time you are told is your stream's own.
  - **A tighter cut there:** gaps from 1.5 s on go where nothing is said and nothing happens, and so do the dull middles of long scenes. The way back:
    settings `"gaming_pace": "calm"`.
  - **Checked against a professional.** EditKaro read a public stream of 2 h 26 min whose edited video exists, only its words and sound. It chose the same
    story and the same ending. The professional used 79 % of what it chose; by chance it would have been 24 %.
  - **Tried from start to end on the owner's own stream** (2 h 34 min): 104 scenes found, 15 chosen, a draft of 10:34. The trial changed eight things: the list now
    counts the opening and guesses lengths truly (it said 10:21 where 11:56 came out); middles he said yes to are not stopped by the guard that
    protects his words; a middle never cuts a line in two; in a gaming video a removal no longer takes the silence beside it (a man on fire was gone); the
    waiting time is said before the download; a place card ("Thodi der baad: hospital") is asked for where the story jumps; the video has its own title in
    Resolve; his list calls him "you".
  - **How long it takes:** for his 2.5 hours, 1 h 44 min to write down the words (on an RTX 3050), about 10 minutes for the readers and the list, then 8 minutes
    for the closer look at the chosen 20 minutes. Hearing several pieces of speech at once was 2.4 times as fast but lost whole sentences, so it was not taken.
- **How your face gets large in a gaming video** (EK-030). Eight edited gaming videos were measured for it ([docs/knowledge/gaming.md](docs/knowledge/gaming.md)).
  - **The whole picture moves to your webcam,** and the game stays in it. It **glides** on a laugh, **jumps** on a scream or a crash, and **creeps** slowly
    while you see it coming. Only the one or two strongest moments get your face big in the middle, as before.
  - **Two laughs close together are one.** A smile that is no laugh yet stays small, and the storyboard has a button there: **Make it large**.
  - **A dry line** said with a straight face can go black and white, at most once in 3 minutes.
  - **In Resolve** the moved picture is one clip on V2: delete it, and the normal picture is back. The way back for good: settings
    `"gaming_face_moves": "large"`.
- **Four fixes from the owner's review** (EK-031).
  - **A blocked proof page gives way to the next good one.** The search brings up to 3 spare pages a fact, and EditKaro opens them one after
    the other until one shows the sentence. When none does, the message, `todo.md` and the final storyboard name every page tried and why it
    failed. Paste one of them, and its box says "I already tried this page", with a button to open it once more; in the chat too
    (`proof --link PR1 "<link>" --again`). The page saved as a PDF by you is always taken, and its sentence is marked by itself.
  - **A proof page in a vertical video is laid out narrow, as on a phone.** Its marked words are at least as large as the captions and stand
    above the apps' buttons. The phone's page hides the words? Then the computer's page is used. A word far right in a wide table is
    in the picture now, in wide videos too (it was cut off, or refused as "keeps moving"). A PDF can't be laid out again: when its marked
    words stay small, you are told.
  - **The titles only a person understands get their shelf.** "Hanuman burns Lanka, the last episode" names no title, so the tree left it out;
    about half of a real library was "not sorted yet". Say "sort my library": Claude's helpers read those titles, and what was seen in
    the clips, once each (`library --sort-titles`, then `--take`). Only sure answers count, and a new title must be known to TMDB or Wikidata. **Fan dubs
    and reactions** become the last choice, like a clip filmed in a cinema. A copy first, everything counted, `--sort-titles --undo` takes
    it all back. After a video, `final` says when 30 or more new clips wait.
  - **Your watch stays sharp with your hand** in the blurred background (`wrist.py`). In front of something dark the outline model left a dark watch
    out for a few pictures. Now what it leaves out right at the wrist is put back, when it is not in the learned empty room; a shadow, a line along the
    arm and the room itself never are. In 10 seconds of an older recording with a black bag behind the owner: the watch face whole in all 6 places where it was
    blurred, nothing else in those 420 pictures changed. In his last review nothing changed: the better model had the watch right there. The blur
    takes 2 to 3 % longer. A copy made before stays as it is. The way back: settings `"blur_keep_wrist": false`.
  - **A picture from TMDB goes by the film's number,** not by its words: "Ramayan (poster)" may be a poster of another film of that name.
  - **Fixed on the way:** a page on which Wikidata says "too many questions" was read as "nobody knows this title".
- **Two recordings at once, phase 1: together in time** (EK-029). "These two belong together: `<camera>`, `<screen>`" (or two cameras):
  `python run.py pair "<camera>" "<screen>"`.
  - **Lined up by their sound,** over the whole length, then checked sample by sample at the start, in the middle and at the end: all three
    within one picture. A clock that runs a little fast or slow is measured and put right at every cut, so nothing drifts.
  - **It never guesses.** Two recordings that don't belong together, one without sound, one that stopped for a moment: EditKaro says which
    it is and asks for one moment that is in both (`--same "0:42=0:12"`).
  - **One cut for both:** a sentence that goes is cut out of both at the same moment.
  - **One started later or stopped sooner?** There the other one is seen.
  - **The clearer sound of the two** is heard; with a microphone for each person, everyone from their own one (`--sound` changes it).
  - **In Resolve** the second recording is on V2 right above your camera, switched off, its sound on A2, switched off.
  - The way back: one file is edited as before; `pair <project> --alone` forgets the second one.
- **Two recordings at once, phase 2: a tutorial** (EK-029).
  - **Your screen while you work on it** or point at it (Hindi, Hinglish and English words, `data/look_words.txt`), with you small in a free
    corner that stays the same; your face large in the opening, for a joke, an opinion, the goodbye, and while nothing happens on the screen. A
    view stays at least about 3 seconds.
  - **The screen closer where you work,** 125 to 160 %, slowly in and out, never under you in the corner.
  - **Nothing private is readable:** e-mail addresses, phone and card numbers, keys, one-time codes and messages that pop up are blurred by
    themselves, in the saved video and in Resolve, and listed on the storyboard: "leave E2 visible" when it is fine.
  - Every change of view is a beat with its reason; "Beat 4: show my face" changes it (`python run.py views`), and it stays through a new cut.
  - The way back: settings `"auto_views": false`: lined up, you choose the views in Resolve.
- **Two recordings at once, phase 3: a podcast** (EK-029).
  - **Whoever talks is seen,** a quarter of a second after the voice. With a microphone each that is easy. With one for both, a small model
    (26 MB, free also for videos that earn money) tells the two voices apart, and who moves along with each voice says whose it is. "Haan", "right" and turns under about a second change nothing.
  - **Both side by side** in the first and last seconds, when both laugh or talk at once, and in quick back and forth; the listener for about
    2 seconds when their face says a lot. "Beat 9: show the guest" changes it.
  - **When it isn't clear whose voice is whose** it doesn't guess: both stay side by side and one question comes, "who talks at 0:12?"
    (`views --talks "0:12=Ram"`), with a picture of both. One answer settles the whole talk.
- **After the owner's review of the seven features** (25 Dec 2026: "no flaws, some confusion").
  - **The better outline model for the blur is the default for everybody** (EK-022). Until now only the owner's computer had it. Its makers allow
    non-commercial use only, so its three files (109 MB) are not in the repo: Claude asks once, with the first blur, and after a yes
    `python run.py blur --get-model --agree` fetches them, each one checked, the licence beside them. Until then, or after a no, today's model does the
    blur. The way back: settings `"background_blur_model": "rvm"`. The blur itself still never starts without your yes.
  - **Both boxes of the storyboard have their name** (EK-025): "Your feedback" and, below it, the one for a link or a file. Beside the thick green link
    box the feedback box was easy to miss. On a green card **"No proof here"** is one click, and the card is taken out by itself.
  - **"Try the sample" comes with EditKaro now** (EK-026): the recording and four pictures, 10 MB, each with its source and licence.
  - **Clearer pages:** [what is on by itself, what asks you, what you ask for](BE-SMART-USER.md); [what each part of EditKaro
    needs](docs/requirements.md) and what happens without it; [the B-roll library as a picture](docs/library.md).
- **Gaming videos with your webcam, phase 2: the views** (EK-028).
  - **Your face large on a real reaction,** 1 to 3 seconds: a laugh, a shock, right after a fail, both fists up. EditKaro measures the moments in
    your webcam, Claude looks at pictures of each and answers it, and in doubt your face stays small. At most two a minute, never before a
    fail's title was read.
  - **What the game's characters say stays readable** under your large face: their line is kept sharp in its own place on the blurred game.
    A line of one word ("Sita?") counts too, when it stands where the longer ones do.
  - **The game closer** (120 to 150 %) on what you point at with your words, never while the game's characters speak; your webcam stays as
    it is.
  - **"Attempt 2"** when the same task comes back after a fail. At most one sound a minute, quieter than usual.
  - **In Resolve** your large face is a clip on V5 and the blurred game behind it one on V2: move or delete them.
  - **The storyboard** says the view of every beat, and where a reaction stayed small and why. The critic knows four more mistakes: a made-up
    reaction, a missed one, a cut inside a fight or a line of the game, a long empty stretch left in.
  - **Fixed on the way, for every video:** in a saved preview, a text pop-up after the first half minute was never seen (its slide was counted
    from the video's start, so it waited below the picture). In Resolve they were always right.
  - "My face large at 3:24", "my face stays small at 0:41". The size: settings `"gaming_face_size"` (half the picture's height).
- **Gaming videos with your webcam, phase 1: the cut** (EK-028). The owner plays and talks, his webcam small on the game; EditKaro looked
  for one big face and treated every silence as dead air.
  - **One piece of a long stream:** `ingest "<link>" --from 1:02:00 --to 1:07:00` downloads only that piece (a file works too). Every time
    you are told is the stream's own: "1:03:20 in your 2:31:00 stream".
  - **It sees a game by itself** (`gamecam`): a small steady face with a round or square border and a game around it. One line says where
    the webcam is, and "treat it as a normal video" or a box corrects it. A game without a webcam is only a "maybe": an animated film looks
    the same to the computer.
  - **Silence is judged with the game.** Loading, menus left open, break screens and the middle of long empty rides go. Shots, a fail screen
    and the seconds before it, what the game's characters say, a new task, your reactions and every word you say stay. Each stretch is a
    numbered removal with a row of pictures, so "keep #3" works.
  - **A soft fade at every cut,** at a quiet moment of the game, never on your words.
  - **Your face, expression and hands are read inside the webcam only,** enlarged. No jump zoom, no blur, no voice cleaning by itself.
  - Tried on two pieces of a real stream: 5:00 became 3:51 (three rides and one empty stretch out), and a 4-minute gunfight stayed whole.
  - **The way back:** settings `"gaming": false`. A talking video is cut exactly as before (a test compares it with the version before).
- **EditKaro without a terminal or a code editor** (EK-026): one page, [docs/code-tab.md](docs/code-tab.md), for the Claude app's
  **Code** tab: installing the app, choosing the folder, setting EditKaro up, the first edit, how often it asks, what to do when something
  goes wrong. Checked against the app's own help pages on 25 Dec 2026, with a drawing (called one) instead of anyone's screen. Linked from
  the top of the README, the installation page and the user guide.
- **"Try the sample": see an edit before you have a recording** (EK-026). A made-up recording comes with EditKaro: its mascot talks for a minute and a half in
  Hinglish and makes mistakes on purpose. Claude takes them out and lays four pictures over the words they belong to.
  - **No YouTube login, no search, no internet for the pictures.** They come with it, each with its source and licence (`sample/LICENCES.md`).
  - **It knows how good it was:** `python run.py sample --check` compares the cut with the right answers, which are known to the hundredth of
    a second because a program made the recording: which mistakes are gone, which good lines are whole.
  - **No NVIDIA card?** It is quick all the same: the words were written down beforehand. It says so, and that your own videos take longer there.
  - **Measured:** on a laptop with an NVIDIA card 1 min 39 s of computer time from "try the sample" to the finished video, with Claude's reading a few
    minutes. All 6 mistakes gone, all 13 good lines whole, 1:32 became 0:53.
  - **EditKaro's own test too:** a new version that finds fewer of its mistakes, or cuts them worse, fails its tests. The check on a real
    Windows computer (GitHub) edits it on every change, without Claude.
  - **For your own pictures:** end the note next to a file in `mine/` with `licence: ...`, and the credits say that instead of "unclear".
  - **Honest:** a drawing can't show the blurred room, your gestures or the search for film clips. The README's moving pictures do.
  - **The way back:** delete the folder `sample/`; nothing else needs it.
- **"Make it 10 minutes": a shorter video, only when you ask** (EK-027). The owner: an option, only when he gives a length in his message.
  - **You see a list first,** before any clip is searched: what could go, the least important first, where it is in your own recording, why, and
    how long the video is then. In the chat, or on a page with a tick box a row. "Yes", or "keep 2 and 5".
  - **Nothing leaves before your yes,** and the yes counts only for the list you saw. The opening, the goodbye, the hook's lines and what
    you said must stay are never on it. A joke and its punchline, a question and its answer go or stay together.
  - **An honest answer:** "11:30 is the honest limit", with what the last bit would cost, when only real points are left.
  - **The full version stays:** `cut.full.json`, and a timeline of its own in Resolve ("full version - only the mistakes out"). "Polish the
    full one too" makes a second project (`shorten <project> --full`) and says what it costs.
  - **How:** one helper reads your lines as text and weighs each part from 1 to 5; code does the sums with the real cut.
  - **The way back:** don't ask for a length and nothing is different. After a yes: `python run.py shorten <project> --undo`.

- **Newer and clearer footage for the library** (EK-024). The owner: studios keep putting out new footage, and "if the library has the old
  ones, it will only give me the old ones".
  - **New official videos are found by themselves.** At the B-roll search the titles of your video are checked: a new title every 7 days,
    an older one every 30. It asks TMDB's list and the studios' own news lists, a few seconds for a whole video. What fits a place goes to
    the judge beside your library's clip, marked with its date. Interviews, red carpets, Shorts and slogan adverts are left out.
  - **"Fresh footage"** in your message: everything is checked now. `python run.py library --fresh "<title (year)>"` says when a title
    was checked and what is new.
  - **From a poor copy to the official clip.** A character without an official clip is searched again in every video that names it, until
    there is one. `python run.py library --low` says how far each one got, with dates.
  - **The very same shot, only clearer:** `python run.py library --clearer` compares the pictures of your unofficial clips with the official
    videos you already have. A match comes first from now on. Never "the same character": the same shot, or nothing.
  - **Nothing is deleted.** The old clip keeps its file, its record and its story. `--clearer --undo`, `--not-same <source>`.
  - **Your links keep their names:** what you gave a link for is kept with it. `library --who <link> "Hanuman (Dara Singh) in Ramayan (1987)"`.
  - **"Official" is now our own list only** for these steps: a channel with YouTube's tick and "official" in its title is not enough. Ten
    more studio channels are in `data/official_channels.txt`, and 19 have their id.
  - **On copies of a real library and its last plan:** 37 titles checked in 10 to 15 seconds. 203 moments from 16 unofficial videos turned
    out to be in an official video as well.
  - **The way back:** settings `"library_fresh": false`, `"library_climb": false`. "Quick B-roll" checks nothing.

- **The B-roll library sorted like a tree** (EK-023): type (movies and shows, anime, games), franchise, title, character. The owner
  doesn't want "one cluttered pile that gets slower as it grows".
  - **Sort it once:** `python run.py library --tree --dry` shows what would go where and writes nothing; `python run.py library
    --tree` makes a copy, sorts, counts everything before and after, and puts all of it back if anything but the labels changed.
    New clips are sorted by themselves from then on. No file moves.
  - **A place looks in its own title first,** then its franchise, then everything, and goes wider only when the nearer clips are not
    good. The judge reads "of Ramayan (1987)" or "ANOTHER FRANCHISE than this place asks for".
  - **A crossover sits in both its franchises.**
  - **Versions of a character:** a place about the film never gets the game's clip, or the same character by another actor.
  - **Thin branches:** the end of the list says who has no clip, only poor ones, no official one, or only clips used lately.
  - **Never a guess:** what is not sure stays "not sorted yet", is listed, and is still looked at for every place. Your word wins:
    `python run.py library --put <source or title> "<title (year), franchise or type>"`.
  - **On a copy of a real library** (2,208 sources): 1,117 sorted. The last plan's 142 places: the same 50 covered, none lost; the
    clip used in the end was among the 3 offered 45 times of 110 (44 before), the very seconds 27 times (25 before).
  - **Faster too:** those 142 places take 12 seconds instead of 20. In a library made 10 times bigger for the test (words alone, without
    the search by meaning): 17 instead of 47. Most of it comes from comparing each name once for the whole edit.
  - TMDB and Wikidata are asked which franchise a title belongs to (only titles are sent). A TMDB answer is forgotten after 6 months
    and asked again, as its terms say.
  - **The way back:** `python run.py library --tree --undo`, or settings `"library_tree": false`.
- **Proof cards: a box on the storyboard for every fact you state** (EK-025 phase 1). The owner: "some movies cross this much in that
  days": he wants the page that proves it on screen, and a place to paste its link.
  - **EditKaro notices the facts by itself:** a number, a date, a record, a law, "they said ...". Never an opinion. About one a
    minute, the strongest first. Each gets a **green card** on the storyboard before B-roll: what you say, and what would prove it.
  - **A box at every beat** for a link or a file of yours (right-click the file, "Copy as path"). On a green card it is the proof; on
    any other beat your link is looked at first for that place only, your picture or video goes in as it is, and a PDF becomes a
    page on screen. Only web addresses and files that are there are taken; a wrong one is said at its box, nothing you typed is lost.
  - In the chat: "Beat 7: https://...", "Beat 7: no proof", "no proof cards". `python run.py proof <project>` lists the facts.
  - **The way back:** settings `"proof_cards": false`. A video without facts is the same as before.
- **The real page as a moving clip** (EK-025 phase 2). The page glides to its line, the picture moves closer, a marker goes over the
  words, and the site and the date stay on screen the whole time.
  - **No link from you?** After your "go ahead" one helper looks for all the open facts in one search, official sources first. A number
    needs an official page or two that agree. Then Python opens each page itself: the words must be there, letter by letter.
  - **Only what the page really says.** Nothing is redrawn or completed. Blocked, a login, a paywall, a robot check, a cookie question:
    you are told, your face stays there, and nobody goes around it. Many sites refuse a visitor like EditKaro (it says honestly what it
    is); save the page as a PDF and give that.
  - **Your number and the page's differ?** You see both, on the storyboard too, and decide before anything is made. Your words stay.
  - **Any page, any time:** `python run.py capture "<link or file>" --quote "<words on it>"`: a web page, a PDF, a picture. Words that
    are not there: nothing is marked, and you see the nearest sentences.
  - The sources go into `credits.md` for your video description. Nothing ever covers a page (no zoom, pop-up or caption on it), and
    the critic checks each one. A page that proved something is remembered in the library.
  - New to install: `pypdfium2` (reads PDFs; `python install.py` adds it).
- **Nothing of you gets blurred, and the blur is a third faster** (EK-022 phase 2). The owner: "nothing from body, hair, or something
  got blur", and "wherever it can use graphic card, it should".
  - **No more small cuts in your hair and arm.** They came from the step that cuts away what matches the learned wall. It now
    decides only where the outline model itself is unsure. This changes today's model too, for everybody: 28 to 99 % fewer pixels of
    you lost at the six pieces measured. A sliver of an ornament by the neck can stay sharp instead.
  - **A better outline model** (settings `"background_blur_model": "matanyone-e"`). It keeps a raised hand
    whole and doesn't take a bag behind you for a part of you. **Non-commercial use only** (its makers' licence), so its files come only
    after your yes (above). How: `docs/usage.md`, "The better outline model". A vertical recording, files missing or a full card: today's model does it, and one line says why.
  - **A hand that comes in from the side stays sharp.** The better model missed such a hand for a sixth of a second; now it is seen at
    once and given back.
  - **Both models are compared before the long run,** at the 12 hardest moments of each recording. Where they differ in something that
    matters, close-ups wait in `blur/CHECK-<recording>.jpg`. Nothing stops for it.
  - **Faster:** a 16-minute review takes about 54 minutes instead of 87 (worked out from a real 3-minute run). The blurred room is laid
    over your picture on the graphics card, the outline and the blur were written again for the processor, and reading, looking and
    packing no longer wait for each other. `python run.py gpu` shows each step, and why one stays on the processor.
  - **A vertical recording could not really be blurred:** it was worked on nearly twice as big as it is, and learning the wall behind you
    then took 10 GB of memory. Now 9 seconds of vertical video take 1 min 45 s.
  - **The way back:** `blur <project> --model today` for one video, or take the setting out. `"video_gpu": false`: the room laid over
    on the processor. Copies made before this version are made again the next time you run `blur` on that project.
- **The background blur only when you say yes** (EK-022 phase 1). The owner: never by itself, and only where his face is on screen.
  - **One question, at the end.** When you approve the edit, and before Resolve opens, you see one BEFORE and one AFTER picture, your
    edge close up, and the minutes the blur takes for this video. The AFTER is really blurred, at the moment that is hardest to cut
    out. `python run.py blur <project> --offer`. A plain wall is not asked about.
  - **Your answer can come first:** "blur the room" or "no blur" in your first message, and you are not asked.
  - **Only where you are on screen.** The parts under a full-screen clip, shots without you, and scenes you name ("not where I show my
    room": `--keep-sharp "L12-L18"`) stay as recorded. Your clips stay in one piece in Resolve. On a 16-minute review: about 87
    minutes instead of 114, worked out.
  - **After a no,** one line says how to blur one place by hand in Resolve.
  - **`resolve` makes the Resolve files again by itself** when you said yes or no after `export`.
  - **Fixed: the blurred picture was sometimes one frame ahead of your voice** (17 ms), on phone recordings whose pictures come a
    little unevenly. New copies are frame on frame with the recording. Copies made before stay as they are.
  - **The way back:** settings `"background_blur": "auto"`: a busy room blurred by itself, all of your talking, exactly as before. Or
    `"background_blur_visible_only": false`: still asked, but the parts under full-screen clips are blurred too.

## 2.2.0 (2026-12-24): a faster edit, and your film review as defaults
Built from the owner's full edit of a film review (22-23 December) and his review of it. Nothing to install again: `git pull`, then
`python install.py` once (it adds EditKaro's folders to the permission file, so no helper waits at a question).

- **A B-roll search that keeps going when YouTube refuses** (EK-017 phase 1). The last big search took 4 h 15 min for 131
  places, about an hour and a half of it because of YouTube's refusals. The owner: "we need to find some alternate".
  - **A steady pace:** one YouTube video starts every 6 seconds, instead of bursts and long stops.
  - **A refused video goes to the end of the line.** YouTube rests for 1, 2, then 5 minutes; other places, other sites, GIFs
    and the library go on. The refused videos are tried again at the end, and their places are searched again. Before, such
    a link was skipped for good as "gone, private, or not a video". What is still refused waits for the next search.
  - **One clear warning when a login is needed**, with the steps and "paste the path here". `python run.py login "<file>"`
    checks the new file and puts it in place; a running search finds it by itself. `python run.py login` alone says whether
    a login is still in your file.
  - **The login is used only for a video that asks for it**, and as a copy: the download tool writes the file back, and a good
    file lost its login that way. The steps now use a private window, so the file lives longer.
  - **Claude asks you for it so you can't miss it**: a message of its own with the steps and a question, in every step that
    fetches from YouTube, while the rest of the edit goes on. At the plan, when you are there anyway, it looks whether
    a login is left in your file. The README and the user guide say when you need one (not for every edit) and how.
  - **An honest time at the start**, corrected every 10 places or 10 minutes, and how far off it was at the end.
    `broll <project> --steps` says it without searching. On the numbers of the last two searches: 50 min said, 52 min
    real; 2 h 45 min said for the big one, 4 h 15 min real with the refusals.
  - **The way back:** settings `"download_pace_s": 0` for no pace. The rest are fixes and have no switch.
- **Fewer downloads for the same clips** (EK-017 phase 2). Your last edit's search fetched about 413 videos for 131 places; the
  same search now fetches about 283.
  - **A place stops at its first clear match.** Its videos come one at a time, the best title first. "Search P6 again" still looks
    at every video.
  - **A scene known by its title** ("Ram meets Hanuman scene", short, with the film's name) is fetched alone, and the judge sees
    every shot of it when no moment is clear by itself.
  - **The next videos come while the graphics card looks at this one,** so the wait of 6 seconds between two videos is
    mostly hidden.
  - **Polish and the critic start sooner:** `broll <project> --place --draft` lays the small copies of the search on the timeline
    at once, `--sharp` fetches the sharp clips meanwhile and puts them in their places. The storyboard says so while one is
    left, and nothing goes to Resolve before the sharp ones are there.
  - **The way back:** settings `"stop_at_clear_match": false`, `"scene_links": false`, `"downloads_at_once": 1`; `--place` without
    `--draft` works as before.
- **Resolve and the helpers** (EK-020 phase 2).
  - **A second build stays in your project.** The button made "my video 2" and "my video 3" when you had named the project
    yourself with a capital letter. Now it opens yours and adds "v1 my edit (2)". `resolve` prints the real names.
  - **The export's quality, said plainly.** Resolve 21 with an NVIDIA card does not take the bitrate from a script (an export
    came out four times as big as asked). The button and `resolve` now say what to set on the Deliver page and which "Estimated
    File Size" to look for, and `final` says so when an export is much bigger than asked.
  - **No helper waits at a permission question while you are away.** `python run.py access` finds the folder it would stop at, and
    `--allow` adds EditKaro's own folders to this computer's permission file. `install.py` does it, and so does the move to
    another drive. The full edit checks before a long stretch alone.
  - The button's log is written again on Resolve 21.2.1 for Windows, when that version lets a script write at all.
- **Story order: your video by topic, only when you ask** (EK-021). The owner: "If I talk on topic 1, then 2, then 3, then again something
  related to topic 1, that should be with topic 1", and "sometimes user don't want AI to rearrange".
  - `python run.py arrange <project>` offers the order as a short list: which topic plays when, which later thoughts join it, and an
    opening of 3 to 6 short lines like a trailer. `--approve` plays it, `--undo` gives the recorded order back.
  - Every take decision goes along, and the same words are checked afterwards; when they are not the same, everything is put back. On a
    copy of the last edit (24 minutes, 23 pieces in another order) all 3,540 kept words came through.
  - A sentence is never split, and lines like "as I said before" that would point the wrong way are listed.
  - Off by default (settings `"arrange": false`): no edit is ever rearranged without the ask and the yes.
- **Your review as defaults, phase 1: the picture** (EK-019). What the owner asked for in the review of his last edit, so he
  never has to say it again:
  - **No strict share for the face.** "There is no strict rule for that. If in video the references and b-roll is required,
    we should use that." The helpers no longer read "at most about 60 % clips"; `--place` and the storyboard show the share
    as a number. The critic marks a clip that does not fit the words, not a long run of clips.
  - **B-roll is full screen.** "That would make video look more premium." A small picture stays small only where he asked
    for one (`"asked": true`); `broll --check` turns the others full screen and says which.
  - **B-roll to the end.** The planner is told where the last quarter starts, and `--check` and `--place` count the pictures
    in each quarter and say when the last one is thin.
  - **The hook looks like a teaser by itself** in a video over 10 minutes: black and white, "COMING UP", until the TV beep.
    The plan says so before his yes.
  - **A look he names is what the picture shows.** "Clean shaven look mein" is written into the place's need, searched
    for, and the judge must see it; a library clip covers the place only when it shows that look.
  - **A GIF under 480 lines never fills the screen while a video of the moment is on the judge's sheet.** The judge needs a
    reason (`"no_video"`); without one there is a purple card and a line at `--place`.
  - **His face in the middle, by itself** (built before, `center_face`) is now in the skills and the playbook.
  - Edits he has already seen keep their small pictures and their plain opening. **The way back:** settings
    `"face_share_rule": true`, `"corner_pictures": true`, `"teaser_look": "none"`. The look and the small GIF are fixes and
    have no switch.
- **Your review as defaults, phase 2: the words** (EK-019).
  - **One thought, one line.** "Sometimes the similar word doesn't repeat, I completely change the whole sentence." `takes`
    now also offers a thought said again in other words within a minute and a half: code guesses from the meaning, and the
    take-decider helper reads the lines that stay once. They come as M groups (`takes <project> --by-meaning`); the last one
    stays. Nothing goes by itself: a removal needs a reason, one take always stays, and the same words about two different
    things both stay ("you are becoming too harsh on cuts"). On a copy of the last edit (24 minutes, 15 repeats found by hand): 6 were
    offered before, 7 with code's guesses, 12 with the reading; 18 of the reader's 23 thoughts are cut in the final edit
    too, 5 are still said twice in it (one marked "not sure"). The reading cost one helper about 3 and a half minutes and
    59,000 tokens (its thinking included).
    **The way back:** settings `"retakes_by_meaning": false`.
  - **Times in his own recording.** The plan, its questions and every skill say "1:41 in your 3:13 video", a time he can play;
    before, it was the cut's time. It also holds after `move` and with several recordings.
  - **A question is asked once.** Every question of a video is written down with his answer
    (`python run.py questions <project>`, `output/<project>/questions.json`); the plan's check refuses one he has already
    seen, also when he passed over it.
  - **"aa" is a word.** "Hanuman aa raha hai" keeps its "aa"; only one held for half a second or more, or "aaa", is a filler
    sound.
  - The last three are fixes and have no switch.
- **The B-roll library gives its best, and only the right person** (EK-018). The owner: "your first priority should be find
  the same b-roll with better quality ... And if not, then you could use that from b-roll library". In his last edit the
  library covered 10 places, 8 of them with the wrong clip.
  - **Low quality comes last.** A library clip under 480 lines, soft, with another channel's watermark or filmed in a cinema
    hall never covers a place: a better copy of the same moment is searched first, official uploads first, and the low one
    is the last on the judge's sheet, marked. `--place` says which better copy was found, and the library remembers it.
  - **`python run.py library --low`** lists the low-quality sources with why; `--low <source> --why "filmed in a cinema"`
    marks one by hand (its name, words of its title, or a link), `--not-low` takes it back. The judge can mark one too: no
    program can see that a clip was filmed in a cinema. Nothing is deleted.
  - **The right person:** a place is covered only by the full name, or by the character in the right film. One shared first
    name, or another role of the same actor, is not enough. This is a fix and has no switch.
  - **The library's own titles first:** videos that were downloaded once but never looked through are found by their titles
    and shown to the judge. 19 clips of that edit came from such videos; 16 would now reach the judge from the library.
  - **The critic is told** when a low-quality clip is still in the edit (it costs no points).
  - On a copy of that edit's library: 2 of 142 places covered, both right (before: 10, 8 of them wrong). 40 new tests. The
    database gets one new column and one table; an older EditKaro still reads it. **The way back:** settings
    `"library_low_last": false`.
- **13 fixes from the owner's film review edit** (EK-020 phase 1). What went wrong inside EditKaro during that edit, each with
  a test that failed before and passes now. Nothing here changes how an edit is meant to look:
  - **The storyboard shows what the edit will show:** a moving graphic once it is complete (a rating read "3/10" halfway
    through its count), a clip with its black bars cut and the blur behind, and no list graphic in a teaser line.
  - **A changed text, logo, effect or graphic gets a new file name** (a short code of its content), so DaVinci Resolve and
    the picture caches never show the old one. An older timeline still finds its own files; they stay until `cleanup`.
  - **Every clip's edges are checked** (`broll --place`, new `editkaro/clipedges.py`; settings `"clip_edges": false` = as
    before): a flash of another shot or a black frame in the first or last 0.45 s, and the clip moves inside its own shot or
    gets a little shorter next to his face. The same shot in two places is named; `broll/all-clips-01.jpg` ... show every
    clip. On a copy of the last edit (142 clips, about 40 s): 12 clips mended, 4 repeats found, the length unchanged.
  - **Black bars with a logo or a phone number in them** are cut too (4 clips of that edit kept theirs).
  - **Graphics:** `"size"` makes a rating bigger, never over his face; three words behind his head get a NOTE, and
    `"split": true` puts them left and right of it; a graphic of exactly the shortest length is no longer dropped.
  - **B-roll:** `mine/P8.source.txt` says where a hand-made file came from (`credits.md` names it); `broll --again` deletes
    only the judges' own files; `"film"` as plain text works in every step; the cards he reads say "Your ...". A post on X
    whose pictures X keeps closed gives its words and says what to do; a picture's own address works as a link.
  - **The cut and the critic:** a stumble already cut is no longer called "still in" (18 instead of 25 flagged on that edit); a
    part split inside a sentence leaves no 0.25 s piece.
  - **Learning:** a test's or a demo's project never reaches his findings; `learn <name> --forget` takes a made-up one out.
- **A faster edit: the graphics card does more, and steps run side by side** (EK-016 phases 2 to 4). On a copy of the last edit the
  reader, the export, the last checks and the critic took 21 min 42 s before and 13 min 26 s now: 38 % less, with the same results.
  - **Small models try themselves on the card, once:** finding your hands, your expression and the sound check moved there (1.5 to 2 times
    as fast); the hand's shape and the voice cleaner stayed on the processor, because the card was not faster. `python run.py gpu` shows
    the times, `gpu --try` tries again. A game or Resolve on the card: the processor does them.
  - **Your 4K recording is read faster:** pictures nobody looks at stay on the card. Your hands and face on a 16-minute edit: 7 min
    before, 2 min 42 s now.
  - **Nothing hidden is drawn:** no 4K frame of you is unpacked under a full-screen clip. The storyboard's pictures: 139 s before, 29 s now.
  - **A moving graphic's video** is written four times as fast, B-roll pieces of 1080 lines and up are written on the card, clips over their
    blur and black-and-white clips are made three at a time.
  - **`python run.py together <project>`** runs `qa --listen`, the storyboard and the caption check at the same time, when they fit
    into the memory.
  - **A join is heard once:** `qa --listen` again after a small change listens only to the joins that changed (4 min 09 s before,
    2 s when nothing changed).
  - **The way back:** settings `"models_gpu": false`, `"video_gpu": false`, `"steps_together": false`.
- **A stopwatch for every edit, and a list of what runs on the graphics card** (EK-016 phase 1). The owner: "we are going
  to use graphic card at all the places where it can be used, because we want to optimize the time duration for the
  edit". First the measuring, so each later gain can be proved:
  - `python run.py timing <project>`: every step of the edit with its minutes, how often it ran, and whether it used the card
    or the processor (`--all`: every single run). Under the table: the time in steps, what running side by side saved, the
    time a page waited for answers, the time between the steps, breaks. `run.py` writes it by itself, one line a command, to
    `output/<project>/timing.jsonl` (the command and the names of its options, never what was typed); edits made before have none.
  - `python run.py gpu`: every model and every video job with "card" or "processor", and why when it is the processor (9 of
    25 on the card today), then the speech test as before. `gpu tiny` or another model: the speech test alone.
  - `editkaro/card.py`: the one place where a step asks for the card (a model's session, ffmpeg's arguments, "is the card
    free"), ready for the next phases; DirectML on Windows, CUDA on Linux, else the processor. Every step runs where it ran
    before: on a minute of a real recording the old and the new code gave the same gestures, blur stills and picture
    fingerprints, to the bit. Tests: `tests/test_card.py`, `tests/test_timing.py`.
- **The opening as a teaser** (the owner, after his first film review in Resolve: "you could add something like coming up
  or preview text and use black and white template for that ... so it looks like that it is just a teaser for what is
  coming after the beep"). `cut.json`'s opening may have `"look": {"style": "bw", "label": "COMING UP"}`: the hook lines
  play in black and white with a small label at the top left (in your colours, beside your logo), then the TV beep, then the
  video in full colour. Resolve gets black-and-white copies of only those clips (`resolve/teaser/`), so every zoom and
  trim stays editable; the storyboard, the critic and a saved preview show it too. Asked for per video for now.
- **Your face in the middle, by itself** (settings `"center_face"`, on; `false` = as before). The owner: "you have to do
  it in your default setting ... from next time on I didn't have to tell you, because these are basic knowledge of
  editing". Each piece's face is measured and the picture moved with a small steady zoom, the same for a whole stretch,
  changed only at a cut; the Resolve files, `render`, the storyboard and the critic all show it.
- **A hook line keeps its own words.** A line of the opening may have a `"tail"`: words the video itself no longer has
  (a first wording taken out) still play in the hook.
  Tests for all three: `tests/test_teaser.py`.
- **The B-roll search on the graphics card** (settings `"vision_gpu"`, Windows; `false` = as before). The owner: "for any
  kind of work, if we can use the graphic card and graphic card is free ... you should do that". The search studied each
  video on the processor (about 0.2 s a picture) while the card sat idle. Now the picture model and the text reader run
  there, through the add-on the blur already uses (DirectML; nothing new to install but the model file, 186 MB, once):
  about 0.06 s a picture in all, the same shots and the same text on both test videos.
  **It also finds better moments:** the small 8-bit picture model used until now is only about 0.63 like the original
  (cosine); the half-precision one on the card is 1.00. On 8 of a real edit's descriptions over 5 trailers, "a man in a
  grey metal mask and a dark green hooded cloak" gave the right man in 1 of its first 4 pictures before, 4 of 4 now; "a man with an
  axe covered in lightning" 0 of 4 before, 4 of 4 with lightning now. Videos studied before are studied again by
  themselves when a search meets them (only the pictures: their shots and title cards stay). No card, a very slow one, or
  one that stops halfway: the processor does it, never one video half by each. Tests: `tests/test_card.py`.
- **The opening in as many hook lines as it needs.** A cold open was one line (and a short tail); the owner: "there is no
  fix number of lines for the hook. You could use as much as you want ... for longer video the opening could be like
  for 1 minute". The plan's `opening` (and a storyboard opening) may have `"parts"`: a list of lines, or pieces of a
  line by their words (`"say"`), in the order they play, before the TV break. Its length: 3-40 s as before, and up to
  8 % of a longer video, at most 90 s (a 17-minute video: about 80 s). In `cut.json` (`opening.parts`), `timeline.json`
  (`cold_open.parts`), the preview, the captions, the Resolve files, a storyboard beat per line, and the critic's input. A
  line with a word cut out is left out and named. An opening of one line works, and is stored, exactly as before.
  Tests: `tests/test_hook_lines.py` and the small video from start to end.
- **The tasks moved to Vishwakarma-HQ** (18 Dec 2026), the home of all six Vishwakarma projects. Tasks 001-014 went
  there unchanged as EK-001 to EK-014, and new tasks start there (CLAUDE.md, "New work starts in Vishwakarma-HQ").
  `vision/` keeps one page that points there; the studio and edit-video skills offer EditKaro's own fixes as tasks
  there; the docs test now checks that `vision/` stays a pointer.

## 2.1.1 (2026-12-17): EditKaro's material on another drive
- **Moved to D:, with links left behind** (vision 014). The owner's C drive had 19 GB free: the B-roll library
  (`~/.cache/editkaro`), the projects (`output/`) and the recordings now live in `D:\EditKaro`, with a Windows junction
  at each old place, so every edit, Resolve project and the library's memory work as before. How: `docs/installation.md`,
  "Short of space? Another drive".
- **One file, two spellings, counted as one.** `library --clean` knows the library's folder by every name (as given,
  and where it really is): after the move it saw none of the files the projects use (405 now). `learn` compares files by
  where they really are: through a link it took his own clips for clips he added and missed his cuts. Both failed
  GitHub's Windows check too (its temporary folder has a short name): 7 tests, now passing, and a new test with a real
  folder link. `vision/pending/` is kept on GitHub when empty (`.gitkeep`), which the docs test needs.

## 2.1.0 (2026-12-17): you see the edit before it is made, the fourth stable version
(Built on the `develop` branch after the test edit of 15 Dec, a commit after each piece of work: your review of the test
as tasks 001-008, the faster edit (009), the B-roll library that remembers (010), learning from every video (011),
B-roll beyond YouTube (012) and a README you can see (013), each with its task and result in `vision/done/`. Merged
into `main` on 17 Dec at the owner's ask.)
- **The B-roll library found by meaning too** (vision 010 phase 5, `editkaro/meaning.py`). A small model that knows Hindi,
  Hinglish and English (indic-e5-small v2, MIT, its int8 ONNX file, 53 MB, and its tokenizer, 5 MB, fixed to one revision,
  downloaded once into `~/.cache/editkaro/models/` the first time the library is searched; onnxruntime and tokenizers were
  already installed) gives every library moment and every place a meaning (384 numbers). Two small uses, nothing else
  changed: (1) among the moments that already fit (the person, the mood, long enough, the film), the order is the points
  and the closeness in meaning with an equal say (Reciprocal Rank Fusion, k = 60; a tie goes to more points), in the
  library-first ranking and in the judge's candidate list alike (`libraryfirst.join_meaning`); (2) for an exact scene, the
  person's one closest moment by meaning (0.5 or more) with no word in common goes to the judge, marked
  `(by meaning alone)`, and never covers a place, so its internet search still runs. "A good moment" is unchanged, so a
  place is covered exactly when it was before. The judge's line says `meaning 0.62` (its helper file: a hint for the
  order, never a reason to pick). The meanings are kept in the library (version 8, table `meanings`, float16; a moment
  whose words change gets a new one): on a copy of the owner's library 2,666 moments took 21 s the first time and 0.0 s
  after, the database 2.0 -> 4.7 MB. `python run.py library` says how many moments have theirs. **Kept because it found
  more:** a first version (meaning as a small bonus on the points) found nothing more on 30 made-up requests and was
  dropped; the final one, on a second set of 30 written before it was run (Ramayan and Mahabharat characters, same
  words, other words, Hinglish, plus 6 with no right moment): the right moment first 18 -> 23, among the 3 shown 22 -> 26,
  covered with a wrong moment 4 -> 3, no-right-moment places covered 0 -> 0, no request worse (the first set: 20 -> 21,
  25 -> 27). Settings `"library_meaning": false` = words alone, as before; the tests never load the model
  (`EDITKARO_MEANING=off`) except the evaluation with `--full` when the model is on disk. Tests: `tests/test_meaning.py`,
  `tests/data/meaning_eval.json`, `meaning_eval_2.json`.
- **A small change costs seconds in `polish --build`** (vision 009, idea 1). Measured first on a copy of the test
  video's files (a copy of the library's database, the internet blocked; deleted after): the second run of `broll
  --place`, `polish --build` and `storyboard` took 3.3 s, 107.7 s and 48.7 s. 98 s of the build were the hand effects
  (hearts, love, heartbeat) drawn again every time, and 7.6 s the held last frame. Now `polish --build` no longer empties
  `polish/effects`: each effect is kept when its fingerprint is unchanged (kind, size, frame rate, place, length, zoom
  and the drawing code; `made.json` in its folder), as the graphics already were, and an effect taken out of the plan
  has its pictures removed. The held last frame has its own folder (`polish/hold`, `hold.json`: the same frame held as
  long is kept). The report says "(kept from the last build)". After: `--place` 3.3 s, `polish --build` 3.0 s,
  `storyboard` 48.5 s (55 s together, was 2 min 40 s); one effect changed: 33 s. The storyboard and `--place` stay as
  they were (under a minute). Settings `"rebuild_all": true` draws everything again (the graphics too). Tests:
  `tests/test_faster_edit.py`, and the end-to-end test builds twice.
- **The researchers' links checked at once** (vision 009, idea 4, `research.check_links`). Right after `broll <project>
  --research --check` finds no problem, every link of every answer is looked at together, 4 at a time, nothing
  downloaded: a video site's page gives its title, channel, length and height (`assets.video_info`, kept in the
  library, so `given_sources` asks nothing more during the search); a GIF page, a post on X or GIPHY gets one plain
  request (`assets.page_status`). A link the site itself calls gone (removed, private, unavailable, as
  `library_files.classify` decides; a page's 404 or 410) is dropped from its subject's links (kept under
  `"dropped_links"` with the site's words) and marked gone in the library, so no later video asks again; a network
  error, a 401/403 or anything unclear never drops one. An hour or more, or long for its kind (a "scene" of 20
  minutes, a fan edit of 30, a GIF of 5), is named as a big download (warn, never block). A link the library already
  knows is not asked again. One look at a page now waits 60 s at most (was 300 s inside the search). Settings
  `"check_links": false` = as before. Measured on 22 public links: 82 s one at a time, 24 s. Tests:
  `tests/test_faster_edit.py`.
- **3 B-roll downloads at a time** (vision 009, idea 6, `editkaro/downloads.py`). The search, the judges and `--place`
  still ask for each file one by one; just before each such loop the same files are fetched together with the very
  same functions (so the library's cases A-E, the same-video check and "gone" all stay), and each result is kept for
  that function's next call with the same arguments (a failed download is not tried twice in a row). Where: a search
  step's chosen results and the fan searches (`broll._step_sources`, `_video_sources`: every search of a round first,
  then the downloads in the same order), a subject's pool (`research.gather`: library copies deleted since, its first
  links), the owner's links (`assets.given_sources`, with the page look `assets.video_info`), GIPHY, Tumblr and KLIPY
  files, the GIF hunt's pages (`assets.web_media`, the network part of `web_gif`), and `--place`'s pieces (the placed
  clips and the likely matches). Two downloads of one video never run at once. When YouTube answers "Too Many Requests"
  (HTTP 429) or asks for its sign-in check (after the cookies file was tried, as before), everything goes back to one at
  a time for the rest of the run, nothing is fetched for 60 s (then 2, then 5 minutes; after that no more waiting), and
  that download is tried once more (`youtube.asks_to_slow_down`, per thread). Each worker opens the library's database
  for itself (WAL, as built for 010). Settings `"downloads_at_once": 3`; `1` = one at a time, exactly as before (the
  tests run that way unless a test turns it on: `EDITKARO_DOWNLOADS=one`). Measured on 20 short public clips (146 MB
  of small copies): 185 s one at a time, 36 s. Tests: `tests/test_faster_edit.py`.
- **During an edit, only that video's files** (vision 009, idea 3): his rules already waited for the wrap-up; now fixes
  to EditKaro itself wait too. A bug or a missing feature met while editing is a line in `output/<project>/later.md`
  and one line to him; Claude goes around it with the video's own files. The wrap-up (the studio skill's learning
  round, step 7; the edit-video skill's step 7) offers each line as a vision task. Only an edit that can't go on asks
  "fix it now (about N minutes) or go around it?". Skill text only (full-edit, storyboard, studio, edit-video;
  `docs/usage.md`). Tests: `tests/test_faster_edit.py`.
- **`export` and `qa` before the final storyboard** (vision 009, idea 2): in a full edit the automatic checks (`export`,
  `qa`, `qa --listen` once, the caption check) run after the critic and before the storyboard page, so a FAIL is fixed
  before his yes, and qa's "check" lines are named when the page is sent. After his yes `qa` runs again only when his
  answers changed the edit (`resolve` makes the Resolve files again by itself); "looks good" goes straight to
  `resolve`. Skill text only (full-edit, storyboard, edit-video; `docs/usage.md`). Tests: `tests/test_faster_edit.py`.
- **A README you can see** (vision 013, the owner's ask before the release): a before/after GIF at the top, then one
  section per feature, each with real output from the test video (his raw recording on the left, his finished video on
  the right, in step): the clean cut, B-roll, words behind his head, the blur, effects on his hands, a pile of photos,
  moving graphics, the cold open and the TV beep; pictures of the storyboard before and after B-roll, the critic, the
  library in DB Browser for SQLite, and "How it works" with his three yeses. GIFs and photos only, no videos. Made by
  `docs/media/make_demos.py` (ffmpeg and Chrome; the layout from ClipKaro's), which measures by sound how far his
  export runs ahead of EditKaro's timeline. README work needs no vision task from now on (his words).
- **The storyboard page's links in its own purple** (`editkaro/storyboard.py`): the critic's "Beat 5" links were the
  browser's dark blue on the dark page. Test: `tests/test_storyboard.py`.
- **Lessons at every step** (vision 011 phase 3, `editkaro/lessons.py`). The planner's, researcher's, clip judge's, take
  decider's (parts) and polish input files, and the critic's, get a LESSONS part instead of the full RULES line: only active
  rules whose reach fits this video (its kind, the people said in it) and whose kind of mistake belongs to the helper's step,
  ranked by how exactly the reach fits, how often the mistake happened, how new; at most 8 lines / 400 tokens. The researcher
  also gets a note about each person from earlier research kept in the library. The critic gets CHECK AGAIN: the 3 to 5 kinds
  of mistake seen most in his last videos of this kind (in 2 or more of them), kind and count only, never what was fixed. The
  judge and the take decider had no rules before and get none when none fit. Setting `"lessons_to_helpers": false` = the old
  files. A project's own `rules.md` is read as before (every rule, reach every video). Tests: `tests/test_lessons_to_helpers.py`.
- **Rules with a reach** (vision 011 phase 2, `editkaro/rulefacts.py`). The words of a rule stay in `rules.md`; its facts
  (the kind of mistake it is about, its reach: every video, kind of video, person or film, this video; held and broke) are
  in the library's database, joined by the rule's number (three tables `rules`, `rule_uses`, `rule_votes`; the database is
  version 7). Code counts patterns from the findings: the same kind of mistake in 2 or more videos, or 3 places of one video,
  or twice at one person or film, or his own "always" / "every time" (at once); a mistake the critic fixed, one marked "on
  purpose", search and weak-place kinds, and the test video's findings (until `learn --release-test`) never count. At most
  5 offers a round, each with its evidence, the narrowest reach that fits and what it would change, in `learn --rules` and
  at the end of `studio <project> --corrections`; only his yes writes a rule (`learn --rules --yes N --as "..."`), a no is
  remembered. A change of his that undoes what a rule did is a vote against it; after 2, or when a rule broke 2 of 3
  videos, the round offers to change (`--change`), narrow (`--change --reach`), keep (`--keep`) or retire it (`--retire`;
  retired rules stay listed with why). Each video's held / broke is counted when its findings are read and shows in
  `learn --progress` (rules, held, broke, repeat). The order when rules disagree is written down (`rulefacts.ORDER`,
  `rulefacts.active_rules()` returns the rules in that order for the next phase). `studio.read_rules`, `add_rule` and
  `retire_rule` look their file up when called (a test can point `studio.RULES` elsewhere). Tests: `tests/test_learning.py`.
- **Each video's story** (vision 010 phase 4, `editkaro/usestory.py`). `broll --place` now keeps, for every clip, a full
  row in the library's `uses`: where it is in the edit and in the source, under which line (L33 and its words), the layout,
  the judge's reason, the mood of the moment, and a status: placed, approved (he saw the storyboard and did not answer about
  it), replaced or removed (his words, or what he changed in Resolve), in_final (still in his finished edit). Placing again
  puts an old clip aside (replaced by the new source, or removed). What happened to a clip is a row of the `findings` table
  (vision 011) linked to it (`findings.use`, `findings.event`: approved, flagged by the critic, replaced, removed, asked, in
  final): one table, read from the critic, the storyboard answers, `learn --asked`, the studio and `learn`. `python run.py
  library --history <video>` shows a video's clips one by one, `--history <person>` a person's clips by video. When the same
  change was made 3 or more times in earlier videos of the same kind ("you replaced 3 grim Ravan clips"), the planner's and
  the judge's input carry one line, "FROM YOUR EARLIER VIDEOS (a hint, not a rule ...)"; one change is never a hint, the
  test video never counts. Settings `"history_hints": false` = no hints. The database is version 6 (an older file gets the
  columns by itself). Tests: `tests/test_uses_story.py`.
- **Searches remembered** (vision 011 phase 5, `editkaro/queries.py`). Every B-roll search is a row in the library's
  database (`queries`): its words, the site, the step and why, how many results, how many titles named everyone, how many
  were kept and downloaded, and the people and the kind of need of the place. Each is linked to the sources it found
  (`query_sources`), the stretch the judge picked, whether it was used (the library's `uses`) and whether it is still in
  his finished edit (after `learn`). The next video tries first the searches that worked for the same people, the same
  kind of need and the same site (step 1 of the search steps: in his final edit first, then used, then picked; at most
  2; the specific search still runs after it, a search that worked once is never the only one) and never runs one that
  failed for them (nothing named them, nothing kept, never picked or used; a year later it is tried again). The
  researchers' `ALREADY IN YOUR LIBRARY` part lists both, 4 lines a person at most. `python run.py library --searches
  [--person NAME]` lists them; `broll <project> --steps` shows step 1 and the skipped ones; `learn --progress` now has
  downloads per clip. The test video's searches are kept but never used. Settings `"search_memory": false` = nothing
  remembered. The database is version 5 (an older file gets the tables by itself). Tests: `tests/test_search_memory.py`.
- **A B-roll library that remembers, phase 3: the library first** (vision 010). Before the internet is searched, every
  place is asked of the library (`editkaro/libraryfirst.py`): a place with a good moment of that person goes to the judge
  with its best 2 or 3 library moments and gets no internet search; a person whose places are all covered needs no
  researcher; the others' researchers get "ALREADY IN YOUR LIBRARY" (earlier research on the person, sources and moments
  by mood, what is gone, the places already covered) and search the web only for what is missing. What the researchers
  find is kept in the library (`research`), with the people, characters and films and their links (`subjects`: a character
  played by an actor, in a film, a film in a franchise). The ranking: the person and what is linked to them, SQLite's
  full-text words with related words (`data/library_words.txt`, Hinglish too), the fit (mood, close or wide, long enough,
  a scene from the film it names), a moment used in the last 3 videos or passed over by a judge before moves down a little
  and says so, never hidden. Names are matched strictly (whole words, by the kind of subject; "Mighty Thor" is not "Thor",
  a colour is no name, another actor's version of a character is left out, a crowd covers nobody). `about` and `looked`
  keep everything known about a source (the judge may write both). A gone source with nothing left here is never offered,
  its place is searched, and `replaced_by` records the one that stood in. When the judges turn a place's library moments
  down, `broll <project> --turned-down` searches it on the internet at once. `broll <project> --research --dry` lists, with
  no helper and no download, what the library covers and the searches that would still run. Settings `"library_first":
  false` = the research as before. The database is version 4. Tests: `tests/test_library.py`.
- **B-roll beyond YouTube, phase 1: the page reader and GIFs as real sources** (vision 012). A link to a page that shows
  a GIF or a short clip (Tenor, Imgur, a blog) or a `.gif` file gives EditKaro that GIF as an MP4 (`assets.page_media`
  reads the page's sharing tags and `<video>` / `<img>` tags, one page like a browser; the original stays; the same GIF
  from two sites is one source), for his links and the researcher's. A place of 5 s or less, or a mood / reaction place,
  gets GIFs on the judge's sheet beside the YouTube clips, not only after them (exact scenes still videos first).
  Settings `"gif_alongside": false` = as before. Tests: `tests/test_more_sources.py`.
- **B-roll beyond YouTube, phase 2: Tumblr, KLIPY and the GIF hunt** (vision 012). Two more GIF sources with the
  owner's free keys (keys.json `"tumblr"`, `"klipy"`): Tumblr's fan GIFs and short fan clips by tag as fans write them
  (`assets.tumblr`, credited to the blog, marked fan, cut to 30 s; its post pages refuse programs, so it goes through its
  interface) and KLIPY's GIFs (`assets.klipy`); both kept 30 days by their terms. The order is a setting,
  `"broll_gif_sources"` (default GIPHY, Tumblr, KLIPY, hunt; `["giphy"]` = as before); each source is skipped with its
  key missing (one line saying how to get it) or when the judge already has 4 good GIFs. The GIF hunt
  (`python run.py broll <project> --hunt`, `editkaro/gifhunt.py`): for places still empty after every other source, the
  researcher helpers search the web for "<the moment> gif" pages (at most 2 searches a place, `"gif_hunt_max"` 10 a
  video; `"gif_hunt": false` = none), code checks their answers (`--hunt --check`), opens each page with the page
  reader and adds the GIFs to their place with new judge sheets for those places only. Credits name Tumblr blogs and
  KLIPY. Tests: `tests/test_more_sources.py`.
- **B-roll beyond YouTube, phase 3: other video sites** (vision 012, the last phase). Dailymotion
  (`assets.dailymotion_search`, its public interface) and the Internet Archive (`assets.archive_search`,
  `advancedsearch.php`), no keys, searched like YouTube (the same title filters: the title must name the person or the
  film, no other creators' reviews, official and fan marked) and downloaded with the same tool (a 360p copy to look
  through, full quality for the used piece; library ids `dm:<id>` and `ia:<identifier>`, folders `dm/` and `ia/`, the
  library's cases A-E work for them). The order is a setting, `"broll_video_sites"` (default YouTube, Dailymotion,
  archive; `["youtube"]` = exactly the search before): Dailymotion when YouTube's steps give too few (up to 3 steps), the
  Archive too for old material (a film or serial from the year 2000 or before, or one the researcher names), and the
  researcher can say a subject lives on one of them (`"site"` in its answer) so it is asked first. A link of his or the
  researcher's to either site is fetched too. Credits name the site, the uploader and an Archive item's licence. A
  site that cannot be reached is skipped with one line. Dailymotion's interface is asked in a browser's name (it
  drops many calls from a program's). Tests: `tests/test_more_sources.py`.
The owner's way of working (14 Dec 2026): editing is a matter of taste, so EditKaro asks what it's unsure of in simple
words, shows where everything goes before anything is searched, and the real pictures before Resolve, and changes
them by number until he says yes. Built on `develop` before the big test, at his ask ("yes, build the first storyboard
and the pile").
- **The storyboard before B-roll** (the owner, after the first sample: "storyboard is kind of your whole plan"): after
  his yes to the plan, the B-roll planner decides where each picture goes, `python run.py broll <project> --sketch`
  puts a purple card there (what it will show, how long, where: full screen, beside him, a corner, a ring or a pile;
  laid out by the same rules as the clips; no search), polish plans and builds everything else on top, and `python run.py
  storyboard <project> --first` shows the whole edit beat by beat: the cold open, the TV beep (its own beat, colour
  bars or his clip), every card, the zooms, words on screen, effects, moving graphics and sounds, with every line he
  says under the pictures (to fix a word written wrong). For a ring or a pile of photos the page asks whether he wants
  particular people. `--first --approve` takes his "go ahead". The researchers and the search wait for it (`broll`
  stops with a message; `--anyway`; only a full edit with an approved plan waits, and once he said yes, later fixes
  never stop it); `broll --place` swaps the cards for the clips found. Export, render, Resolve and the critic refuse a
  sketch. Settings `"first_storyboard": false` = as before. The full-edit, storyboard, polish and broll skills follow it.
- **Answers on the page** (the owner: "give me a button of reply there ... and at the end give me a submit button ...
  make a JSON file"): both storyboards have a box under every beat, one for the whole video, and two buttons (**Send
  my changes**, **Looks good, go ahead**). `storyboard <project> [--first] --open` serves the page on this computer
  only (127.0.0.1, a new key each time, a cookie other sites can't send, the page's own origin, at most 1 MB, only the
  page and its stills served; Python's own web server, nothing new to install) and ends when he presses a button,
  printing his answers for Claude (`storyboard/first-replies.json` / `replies.json`, every send also kept in
  `answers-history.jsonl`); what he types is kept as he types. Opened as a plain file, the button copies the answers to
  paste in the chat. `--replies` lists them again.
- **The storyboards carry the video's name**: "<name>: storyboard before B-roll" (`pre-broll-storyboard.html`) and
  "<name>: final storyboard (with B-roll)"; `storyboard <project> --name "..."` (project.json `"video_name"`), else the
  film's title, else the project's name.
- **The final storyboard names what came out different** from the storyboard before B-roll he said yes to: a picture
  with no good clip found yet (a purple card), one left out and why, one new since (a critic's fix); on the page and as
  `DIFFERENT` lines for Claude.
- **A pile of photos** (`"ring_style": "pile"`, the owner: "one photo come, second photo come with more zoom but on
  tilted angle ... until it will cover the whole screen"): printed photos (a white border, a shadow in their shape)
  land one on another, each a little bigger and tilted left and right in turn: the first ones around his face, then up
  to four big wide ones over the frame's quarters, the last and biggest over his face; at the end every corner of the
  screen is photos (code checks it on a grid). In Resolve, the storyboard, the preview, the critic's words and the
  hook copy. It is now the way faces cover the screen; the straight wall (`"cover"`) stays for rows or a grid.
- **A change against his own words** at that place (he asks for Ravan where he talks about Hanuman): Claude says so in
  one line, with what it would show and that the critic would mark it wrong, then does what he decides.
- **His asks kept for learning** (`python run.py learn <project> --asked "<his words>" --at "Beat 4"`): every change he
  asks for in the chat (the plan, either storyboard, after Resolve) goes with the line it was about into the project's
  corrections (never on GitHub), read by the learning round with his studio and Resolve changes; rules only from
  patterns or his "always", each with his yes; a default for everyone only on his word.
- **Words behind his head on two lines** (`"stack": true` on a `behind` graphic; the owner, 15 Dec: one word a line,
  "attached", RAM above LAKSHMAN): each word on its own line, centred, the lines touching, the lowest word where one line would
  sit (across the top of his head), the block at most 42 % of the picture high. Only that kind; not true or false: a
  PROBLEM. Without it, one line as before.
- **A graphic kept out of the hook** (`"hook": false` on a graphic; the owner, 15 Dec: "remove the #4 ... because this
  is hook"): the cold open at the start leaves that graphic and its sounds out; later it plays as before. Not true or
  false: a PROBLEM. Without it, the cold open replays everything in its stretch, as before.
- A pile's style now reaches the placed clips too (`broll --place` copied only the straight wall's).
- The storyboards draw a ring's or a pile's photos as the edit shows them: every photo landed so far stays on screen
  (before, each beat showed only its newest photo), and a ring's beat shows the moment its last photo lands. The
  cold open's beat shows the hook's own look (`"ring_style_cold_open"`: photos at the edges, his face seen), as the
  edit plays it (found by the owner on the first sample: "in this scene my face is important too").
- **The search steps** (vision 011 phase 4, `editkaro/searchsteps.py`): every place that wants footage has a `need`
  (who must be seen, doing what, in which film, exact / intro / mood: the planner's own, else made by `broll --check`
  from the reader's mark, `clip_kind`, `subject.who`, `what` and `also_ok`; the researcher may sharpen it). The YouTube
  search then goes step by step: one specific search, one detail more when too broad (once) or less when too narrow
  (measured from the titles: how many name everyone who must be seen; 2 are enough and stop the search), the planner's
  own words, other names (the actor, another spelling, Hindi letters), fan words; never a search almost the same as one
  already tried; at most 6 a place (`"search_steps_max"`); each result scored from its title before any download (the
  best 4 are fetched); a place left empty says why (too broad, too narrow, no film named, probably not on YouTube) on
  its card, in `todo.md` and in `finds.json`; `broll <project> --steps` lists the need and the steps without searching;
  `data/search_words.txt` holds the words; `broll.other_kind_of_source` is the one place other GIF sources and video
  sites plug into. Settings `"search_steps": false` = the searches as before. On 10 places of the test video's plan, real
  YouTube titles only: 16 searches instead of 30, and 32 of 40 results kept for download naming everyone, against 13 of
  33 (vision/pending/011..., Result). The critic's finding kinds "search too broad / too narrow" now come from this
  measure. Tests: `tests/test_search_steps.py`.
- Tests: `tests/test_first_storyboard.py` (the sketch, the beats and every line, the cold open and the TV beep, the
  name, the page server's safety and his saved answers).
- Windows and Resolve fixes (vision 007, the owner's review of the benchmark re-edit): **EditKaro save my edit** now
  writes its file three ways (plain Lua, Resolve's own writer, with slashes), reads it back, says which way worked and
  why the others failed, and logs to `save.log`; `blur` run twice says "nothing changed" in a second (it checks the
  recordings, stretches and strength before loading anything), leaves no `.tmp.mov` when Resolve holds the copy and says
  "close Resolve, then run blur again"; `blur` (and `transcribe`, `final`, `post`) no longer save an old copy of
  `project.json` over a change made meanwhile (`update_project`, the video's name stays); on Windows and Mac `resolve`
  tells the MP4's size instead of the Linux disk warning, and the button asks the Deliver page for a quality
  (`"export_kbps"`: `"auto"` = YouTube's rate for the size, his own `80000`, `0` = Resolve decides; if Resolve refuses
  it is logged and the button carries on). Tests: `tests/test_handoff.py`.
- Your links first (vision 003, the owner's review of the benchmark re-edit): each link he gives is always among the
  first 4 clips the judge sees for a place of that person, even when another clip matched strongly (`given_first`, run
  last in the search). A link in project.json `"references"` now reaches every place of that person at search time
  (the person's name as whole words: "Ram" never matches "Ramayan"; the place's own subject wins over its words), also
  when it was added after the plan. `broll` says "a new link for Sita: 3 places searched again" and searches only
  those places again; `broll --check` tells the same before the search. The judges' answers about other places stay.
  Tests: `tests/test_links_first.py`.
- The cut catches more fumbles (vision 001, the owner's review of the benchmark re-edit): `takes` also lists a sentence
  broken off on a joining word and started again in new words (BROKEN; `data/joining_words.txt`, his to edit), the same
  idea said again within a minute (SAID_AGAIN: 3+ content words in a row), a phrase of 3-4 words said twice, and a stray
  word said alone before a line that has it again. The new one stays; settings `"takes_other_words": false` turns it
  off. On the benchmark re-edit it finds 6 of the 8 fumbles he had to remove by hand, and 13 more that his own
  decisions also removed (2 false alarms).
- A removal can no longer take its first (or last) two words with it when nothing kept within 20 s says them: `cut
  --check` names them (`"edge_ok": "<why>"` answers it; `said_once_ok` does not). Tests: `tests/test_fumbles.py`.
- Names checked early (vision 002): `captions <project> --names` lists every name and number the video says, grouped
  with their times ("Ravan x7: 0:12, 1:40 ..."; a name missing its capital shows as heard), needing no cut. Claude shows
  it right after `takes` and asks once; wrong words are fixed with `fixword` before the plans, so nothing built later
  points at a word that changes. Settings `"names_check": "end"` keeps the old place (the check at the end stays).
- `broll --check` says, one line a name, when a person or character that is said in the video has no picture planned
  (`NOTE Sita (said at 3:12, 5:40): no picture planned`): the reader's people, his references, names said twice. A hint,
  never a stop. Tests: `tests/test_names_early.py`.
- The hook and its graphics, by default (his review of the re-edit): a rank (#4), a divider, a topic tag and the like and
  subscribe buttons stay out of the hook unless the graphic says `"hook": true` (settings `"graphics_in_hook": true` for
  all); the words behind his head, 2 words or more, show one word a line, stacked, unless `"stack": false` (settings
  `"stack_words": false`). A graphic's sounds follow the same rule.
- `brief --check` warns (`WARN`, never a stop) when the cold open ends on a filler or a sentence broken off, names the
  line and suggests the nearest earlier line that ends cleanly; the full-edit skill says what "keep the fumble" at a
  hook's end means (the opening's `"tail"`). Tests: `tests/test_hook_graphics.py`.
- An action with no words stays (task 005, his walk-out at the end of the re-edit was trimmed as silence): `takes` now
  looks at the long pauses (2 s or more) and the stretch after the last word, 2 tiny pictures a second straight from the
  video, no model, and lists a big change on screen (about a third of the picture: you walk out, hold something up) as
  an `[A1] ACTION` line in takes.txt with a picture strip (`takes-actions/A1.jpg`). The cut keeps it by default when it
  ends the video or comes after the goodbye (the first move of a pause; the rest of the silence is still trimmed); one
  in the middle of the talk is kept only with `keep_pauses`. Settings `"keep_action": false` is the way back;
  `"trim_actions": ["A1"]` in cut.json trims one. Tests: `tests/test_actions.py`.
- **Your preferences reach every helper (task 006):** the B-roll planner, the clip judge and the take decider never read
  `CLAUDE.local.md`; now code writes its bullet lines into their input files, once, near the top ("YOUR PREFERENCES"),
  and each helper's file says to follow them before the playbook. Settings `"preferences_to_helpers": false` is the
  way back (it costs about 1,000 Claude tokens a helper). Two new lines in your preferences: B-roll full screen
  (a small picture beside you only on a joke or where your hands matter) and an introduced person's first clip in a
  fun list. The planner's file now says full screen is the default layout. Tests: `tests/test_preferences.py`.
- **The critic hears the cut (vision 008).** It gave a cut 10 out of 10 while fumbles were left in. Now code tells it, as
  one-line facts with the edit time and the picture number, every place where the cut kept a half sentence with its new
  start, the same idea said twice or a stumble (the groups `takes` finds), and the joins `qa --listen` flagged. Places
  Claude called on purpose, or was unsure of, are left out. A fumble the critic agrees with takes points off "the cut"
  like any other problem. Settings `"critic_hears_cut": false` is the way back. Tests: `tests/test_critic_hears.py`.
- **Findings and measures (vision 011, phase 1).** What went wrong or right in every video is kept across videos, in
  the same database as the B-roll library: the critic's findings (and the checks it carries), the searches that came
  back empty or too broad, the places the judge left empty, his storyboard answers, his asks (`learn --asked`, the
  studio) and what he changed in Resolve (`learn`), each with a kind from one fixed list, who found it, the video's
  kind and what fixed it; read from the files the steps already write, again and again without doubling, asking
  nothing of him or a helper. `python run.py learn --findings [project] [--kind K] [--person NAME]` lists them;
  `learn --progress` shows each video's measures (the critic's first score, musts, asks per 10 minutes, places
  filled, searches per place filled; rules held and broke come with phase 2). `learn --asked ... --kind K` names the
  kind. The test video's findings are marked and left out of patterns. The library database is now version 2 (two
  tables added; an older file is upgraded by itself). Tests: `tests/test_learning.py`.
- **The B-roll library remembers, phase 2: files that come and go (vision 010).** A list of every file in the
  downloads (`files` in the same database: size, length, a BLAKE2b checksum); the database is now version 3 (two columns
  added to `sources`: `kept`, `gone_checked`; an older file is upgraded by itself). `python run.py library --check
  [--deep]` lists missing, changed, damaged and unknown files and the sources that need fetching again; `--space` shows
  the space by kind and the 20 biggest sources; `--clean` lists what could be deleted (360p copies of sources unused
  for 60 days, sheets, pieces of cleaned-up projects) and deletes only with `--yes`, never a file a project in `output/`
  points at, a source used in 2 or more videos or kept in a final edit, a source marked with `--keep`, or any record;
  `--keep <source>` / `--unkeep`. The five cases now work inside `assets.piece()` and `assets.search_copy()`: A the piece
  is there; B cut from a whole file; B' only those seconds fetched again; C the piece is used, the 360p copy fetched
  again only when looked at again (the researchers' pool); D nothing on disk: fetched again and checked (the length
  within a second, the cuts where they were), else the moments are marked "times may be off"; E gone only by the
  site's own words (a network error, a time-out, YouTube's bot check, a wrong login never count), asked again after 30
  days, a piece on disk still used. `cleanup` and `--clean` mark files gone from disk and keep every record. Past
  `asset_cache_gb`, `broll` says so in one line. Tests: `tests/test_library.py` (tiny ffmpeg videos and a stand-in
  download; no internet).
- **The B-roll library remembers, phase 1: one database (vision 010).** Everything learned about a clip, a GIF or a
  picture found online (its record, its map's moments, its shots, where each video used it) now lives in
  `~/.cache/editkaro/library.db` (SQLite, Python's own; settings `"library_db"`), next to the downloads folder, never
  inside it. Deleting downloads (`cleanup`, `broll --library --clean`, by hand) deletes files only: the records, maps
  and shots stay (before, a clean-up forgot them). Only a site's terms remove a record (TMDB's 6 months, Pixabay's
  day). The first time, `index.json`, every `map.json` and the shots in `frames.json` move in by themselves and are
  compared before they are kept; `index.json` stays as it was (and as `index-before-library.json`). His library moved
  on 16 Dec: 771 sources, 2,666 moments in 50 maps, 327 shot lists, 168 uses (the 2,075 use records were 168 places,
  repeated by each `--place`). On a copy of his JSON files the old and the new code gave the same answers for every
  record, map, shot list, the whole-source sheets, the researchers' library lines; finding a person's mapped sources
  takes 0.2 s (was 2.8). New: `python run.py library` (what it holds: sources, moments, people and films, uses, the
  space, what is missing from disk), `library --to-json` (the way back: `index.json` and the maps written again),
  `library --move --dry`. A copy before every search and `--place` (`library-backups/`, the last 5). The tests never
  open his library (`EDITKARO_LIBRARY=off`, like his keys). Tests: `tests/test_library.py`.
- **Fixes found during the test edit (14-15 Dec):**
  - One graphic can have its own colour, for example big words in a costume's colour.
  - One Gemini map waits 5 minutes at most.
  - When Wikimedia Commons says "too busy", EditKaro asks again instead of taking it as "no pictures".
  - A clip in a pile of photos is one frame on the storyboard, as it is in the edit.
  - The critic's list reaches him at once. His own pictures and "not found" places are never scored.
  - The hook's beat on the storyboard lists only the lines heard in it.
  - When one place is searched again, the judges' last answers about the other places are kept.
  - A beat that holds a clip shows the clip in its still, not his face just before it.
  - Only one sound plays at a time on the sound track. A routine whoosh that would start over another sound is left out,
    and an overlapping sound no longer pushes every later sound late.

## 2.0.0 (2026-12-14): equipped before the big test, the third stable version
(Planned as 1.7.0. Built on the `develop` branch, with a commit after each piece of work, and merged into `main` on
14 Dec at the owner's ask, before the big test: the test and the rules from it come next.)
The owner's go (13 Dec 2026): "yes, approved, start with the brand colours": everything from the second AI-editing
guide (`docs/ideas-from-ai-editor-guide-2.md`) and the 9.5 score, built before doom-team is edited again.
- **Your brand colours** (`python run.py colours`): four colours, each with one job (the box behind the words, the
  words, the accent, a second accent), kept in `colours.json` in the brand's folder. `--suggest` draws three choices
  over a picture of the video: from your logo, from your room (you left out), EditKaro's own; `--pick` keeps one;
  `--accent "#E63946"` and the others set your own; `--this-video` for one video only. The pop-ups are drawn in them
  (the box, the words, the bar). A hard-to-read pair (WCAG contrast) is warned about, never changed. A full edit asks
  once per brand, in the same question as the plan. `brand` shows whether a brand has its colours. Without colours:
  exactly the old look. Tests: `tests/test_colours.py`.
- **The moving graphics' engine** (`python run.py graphics --setup`, `--check`, `--sample subscribe|title`): each
  graphic is a small web page (`assets/graphics/`: a subscribe button that rises from below and is clicked, a title
  card whose letters rise in), filled with the words, the brand's colours and font, the video's size and frame rate,
  and turned into see-through pictures by HyperFrames (pinned 0.10.41, in EditKaro's cache; its telemetry, self-update
  and first-use downloads off; nothing loaded from the internet). They reach Resolve the way the hearts do: a numbered
  run of see-through PNG pictures (one clip) and a ProRes 4444 copy. Needs Node 22.19+; without it the edit goes on
  without them. Tests: `tests/test_graphics.py` (a real render with `test --full`).
- **Your look at the engine** (a test project in Resolve, 13 Dec): "The movement is good. Size for subscribe button is
  good ... no black boxes and it all plays smoothly." The title card now sits at the bottom left with padding (it was
  at your neck), and the subscribe button's clicks are heard: a new built-in `click` sound, quiet (its peak about 9 dB
  under full scale, 3 dB lower under a word: "Not that much that it cut my main thing which I am telling").
- **Moving graphics in the edit** (polish.json `"graphics"`, on V6 "Graphics"): eleven kinds, `subscribe`, `like`,
  `title`, `nametag`, `rank`, `stat` (a number that counts up), `quote`, `topic` (a tag that stays while a part lasts),
  `mark` (a hand-drawn circle, arrow or underline), `emoji` and `divider` (a band for a new part). Each enters with an
  ease-out and leaves with an ease-in, in your colours and font, sized by the picture's short side (a vertical video
  too), placed by code away from your face (above the logo and a pop-up when they share the bottom), and starts a
  moment before its words. The clicks and whooshes that belong to them go to A3 by themselves. `polish --check` stops
  two at the same place at once and notes too many; the polish input's GRAPHICS line tells Claude the kinds (and when
  this computer can't draw them). A graphic that didn't change is kept between builds; a long topic tag is drawn short
  and held as one picture. The storyboard, the critic's pictures, a saved video, the checks and Resolve's plan all
  know the new track. `python run.py graphics --list`, `--sample <kind>`. The reader's `cta` and `list_item` marks
  point at the subscribe button and the rank badge. A person's name stays the plain text pop-up (your choice: "keep
  the plain box"); the moving name tag is there when you ask for one. Docs: `docs/phase-4-polish.md` 3.18,
  `docs/usage.md`.
- **Words behind your head** (`behind`, the twelfth kind): 1-3 big words across the middle of the picture with you
  standing in front of them. Your outline comes from the background blur's model (nothing new to download), follows
  each piece's zoom, and is cut out of the words picture by picture; the words' colour is the first of your brand's
  colours that reads on the wall behind them. About 1.5-2 minutes per moment at 4K (measured: 4 s of your recording
  in 40 s at 1080p), kept between builds. `polish --check` stops one under B-roll; if the model can't run, the build
  says so and leaves it out.
- **Fewer, better-placed sounds** (the knowledge from the guide's sound tool): about 3 sounds a minute at most across
  the video, never more than 5 in one minute (settings `sounds_per_min`; `0` = no cap). Counted as you hear them: a
  button's two clicks are one, a song played whole none. The build leaves the routine sounds out first (the whooshes
  on B-roll entries, then a graphic's entry whoosh) and says which; a sound Claude chose and a button's click never.
  More of Claude's own sounds than that is a `polish --check` PROBLEM; one you asked for is `"asked": true` and never
  counted.
- **Drop then hit:** `"drop": true` on a reveal's sound stops the music 0.3 s before the hit (0.15-0.5 s), so the hit
  lands in the silence; written into the music bed (Resolve gets it), no routine sound in the gap. Once or twice a
  video (`--check` notes a third); with no music there, only the hit.
- **A sound heard again is varied:** its second, third ... use plays about half a semitone higher or lower and 0.5-1.5
  dB quieter (never louder), so it never sounds copied (settings `vary_repeats`).
- **Nothing new on screen for 45 s:** `polish --check` notes the stretch (no clip, pop-up, punch-in, graphic or
  effect; jump cuts don't count) with a hint, and the build's report measures it again on what was laid (settings
  `still_note_s`). A note, never a must.
- **The language of the words on screen, asked once:** English, Hinglish in Roman letters, or Hindi in Devanagari.
  A full edit asks with the first plan (`brief --check` prints an ASK ONCE line); your answer is kept in
  `settings.local.json` (`python run.py brief <project> --screen-text hinglish`; `--this-video` for one video). The
  polish input's ON-SCREEN TEXT line tells Claude; `--check` stops Devanagari letters when you chose Roman letters.
  Until you answer, a guess from the recording (Roman letters for Hinglish and Hindi, as before). New file:
  `editkaro/screentext.py`.
- **The playbook's new rules 36-41** (how a graphic moves, when it comes, the pace, sound timing, drop then hit, how
  many sounds, the words' language); `docs/knowledge/sound.md` S4-S5 and `cutting.md` section N; why each number:
  `docs/research.md` section 26. No timing changed: EditKaro's sounds already land within the guide's numbers.
- **Fixed: music that starts after 0:00 played from 0:00.** The silence before a later section's music (a second
  part, an outro) was lost on the way to the file, so that music played from the start and `bed.wav` was shorter than
  the video (found while testing the drop). Now the bed is as long as the video and each section's music is where its
  section is. Sound effects in a saved video were never affected.
- Tests: `tests/test_sound_design.py` (22), a music-bed test in `tests/test_polish.py`, the drop in the end-to-end
  test.
- **The score and your 9.5 rule:** after every look, the critic's list becomes a score out of 10 for six areas (the
  cut, the sound, B-roll, the picture and graphics, the story and the opening, your rules), added up by code from
  what is still open. Every area starts at 10; a must costs 3 points, a should 1 (half when the critic isn't sure, or
  only one critic saw a must), taste nothing; in a video longer than 10 minutes each costs that much per 10 minutes.
  The score is the areas' average, rounded down, and at most 9.0 while a must is left. The critic gives kinds, never
  a number, and is never told the score (`docs/research.md` section 27).
- **Fixed until it reaches 9.5:** under 9.5, Claude fixes the list and the critic looks again at what changed, now up
  to 3 rounds of fixes (it was always 1); it stops by itself at 9.5 with no must left, when nothing changed, or after
  the last round, with the honest score, and what is still open goes to your list. A second look backs a serious
  problem in every round but the last; a problem two critics saw before needs no new one. `critic --stop` ("enough,
  show me"); a fix skipped because it goes against your plan or words costs nothing. Settings `min_score` (9.5) and
  `max_fix_rounds` (3), or project.json for one video; 1.4.0's way: `"min_score": 10, "max_fix_rounds": 1`.
- **Every area measured:** four new facts from code: a cut inside a word (the same check as `qa`), a minute with
  more than 5 sounds, music less than 6 dB under your voice, 45 s with nothing new on screen. The critic's list has
  two new kinds: a retake left in (the same sentence twice in a row) and a slow start.
- **The score on the storyboard** (at the top, with "under 9.5 after 3 rounds of fixes" when it is) and in
  `critic --status`; `post` warns in one line when the critic's score was under 9.5 (you may have fixed its list in
  Resolve): never a stop.
- Fixed in the critic's later rounds: a problem still there after its fix was listed twice on your list.
- Tests: `tests/test_score.py` (21), the 1.4.0 critic test kept as the way back, the posting warning in
  `tests/test_handoff.py`.
- **Learning from your finished edit in Resolve:** a second script next to the EditKaro button, **Workspace > Scripts
  > EditKaro save my edit**, saves your timeline ("v1 my edit") and EditKaro's ("v0 EditKaro - don't touch") as
  Resolve sees them (every clip, where it sits, which part of its file it plays, its zoom and box, its volume, the
  words of a title you typed, your markers), into EditKaro's cache folder; it changes nothing in Resolve. New command
  `python run.py learn <project>` compares the two through your recording's own words: the stretches you put back
  (which kind of removal they were) or cut more (words, pauses, edges), the zooms you took out, added or changed,
  every other clip (deleted, swapped for yours, moved, shorter or longer, another moment, full screen or smaller,
  turned off, louder or softer; a clip that only moved with your cut has not moved), what you added yourself and your
  notes. Changes made again and again become rules to offer, each with its reason; Claude asks about each one and
  only your yes adds it to `rules.md` (`--add 1,3`, `--as "<your words>"`); a change made once is only listed. A rule
  offered again in a later video says "also in: ...". The test video's rules are kept aside (`--test`, `--parked`,
  `--unpark` after the test), outside the project folder. `final` reminds you to save your timeline (settings
  `"learn": false`: no reminders). A Resolve that counts a clip's frames its own way (or markers from 01:00:00:00) is
  corrected from EditKaro's own timeline in the same project. Why this way: `docs/research.md` section 28. New files:
  `editkaro/learn.py`, `editkaro/resolve_save.lua`. Not run on the test video: your earlier changes to it are not a
  reference to learn from (your choice, 13 Dec); EditKaro learns from your later edits, first the test's new one.
- `rules.md` reads a rule that ends in brackets correctly (its dated origin is found first), and stays on this
  computer: it is in `.gitignore` now, like `CLAUDE.local.md` (your choice, 14 Dec).
- Tests: `tests/test_learn.py` (13: the file Resolve writes, read back exactly; a made-up edit with known changes; the
  rules only from patterns; your yes, "also in"; the test video kept aside; a Resolve that counts its own way; the
  script run by Resolve's own Lua against a stand-in Resolve). Checked on doom-team's own Resolve files: nothing changed gives no change at all (112
  clips, the cold open, the blurred copies and the moved passage), and a 1 s cut, 3 deleted sounds and every title
  0.3 s earlier are found exactly.
- **A reference clip with notes** (`python run.py refclip <project> <link> --from 0:45 --to 1:20 --notes "copy its
  motion graphics"`): one moment of another video you point at. Only that stretch is downloaded (up to 720p); code
  measures it (how often the picture changes, the shortest shot, zooms and moves, its colours and a readable set of
  four, how loud it is, the music and the sound effects with their seconds) and draws a sheet of its pictures; Gemini
  watches the stretch (the small file, deleted from Google's side after; up to 4 pictures a second so quick graphics are
  seen) and writes what to copy, your notes first: the graphics in EditKaro's kinds, the colours, the look of the
  words, the sounds and when they fall, the music, the pace, the layout, the transitions, what can't be made. The plan
  says in one line what it copies (brief.json `"reference"`, needed when there is a reference); the B-roll planner and
  polish read REFERENCE lines before the style card's amounts; `colours <project> --pick reference` takes its colours,
  only on your word. Never your own videos: a file on this computer, a link from your channel (new setting
  `"my_channels"`) or `--mine` is measured by code and looked at by Claude, never sent; the same with Gemini off or busy.
  Why a file and not the YouTube link with a stretch: such a link no longer has its sound cut (a reported bug), and code
  needs the file anyway (`docs/research.md` section 29). `gemini.py`: the patient asking and the keys in turn are one
  function now (`with_keys`), and a question can ask for more pictures a second (`fps`). New file: `editkaro/refclip.py`.
  Tried for real on 35 s of a public editing tutorial (a channel card, a thumbnail, words popping in, red light flashes):
  Gemini's seconds matched the pictures within a second, and its colour codes come without the # (mended now). Code
  heard none of the soft pops or the quiet music under the voice, so the notes say what code can't hear.
- **Ready for the test (step 9):** `python install.py` sets up the moving graphics' engine by itself when Node.js
  22.19+ is there (one line when it isn't; `--no-graphics` skips it), and the Windows check does too. "No motion
  graphics" now switches them off for one video (project.json `"graphics": false`), settings `"graphics": false` for
  all, as the plan promised for every new part. run.py's help lists every command. The docs speak of 2.0.0 everywhere
  (CLAUDE.md, the README, the user guide, the tips, the roadmap, your decisions, the full-edit skill, the install
  guide), and `docs/test.md` has the 2.0.0 boxes for the big test. CLAUDE.md tells the test's fresh window never to
  open your earlier edits of the test video.
- Tests: `tests/test_docs.py` (new, 6: every setting explained in `docs/usage.md`, every command in the help and the
  usage, every test file run by `python run.py test`, every skill and helper with its name and description, nothing a
  fresh window reads naming the test video); the graphics switch and the install step (`tests/test_graphics.py`).
- Tests: `tests/test_refclip.py` (7: a file measured and drawn, never sent; Gemini watching the stretch's file at 4
  pictures a second and deleting it; his own channel, `--mine`, Gemini off, refused; the answer tidied; the plan's
  reference line; the colours from it).

## 1.6.1 (2026-12-13): the examples made neutral before the big test
The owner's go: "yes, commit it and swap the old examples". Phase 5 edits the test video (doom-team) again in a fresh
window and compares it with his accepted edit, so nothing that window reads may hold that video's answers. The
examples taken from it (its lines, its characters and actors, its clips, its effects and its ending song) are now
made-up ones from a Ramayan review (Hanuman, Dara Singh, Ram versus Ravan, "Bajrang Bali"): in the B-roll planner, the
judge and the reader helpers, the broll and storyboard skills, the playbook (rules 8, 10, 10b, 10c, 19, 25a, 35),
`docs/phase-3-broll.md`, `docs/phase-4-polish.md`, `docs/usage.md`, the code's notes and the tests. The rules
themselves are unchanged, word for word. `docs/knowledge/broll-research.md` keeps his review rounds and their lessons,
with that video's names in brackets. Nothing changes in what EditKaro does.

## 1.6.0 (2026-12-13): the editor that understands, phase 4: your face and hands
The owner's plan (`docs/plans/editor-that-understands.md`, phase 4). His go: "yes, commit it and start phase 4".
- **Code watches your hands and face** while the reader looks at you (`python run.py read <project>` runs it;
  `python run.py gestures <project>` shows what it saw). Your hands 10 times a second, your face 5, along every kept
  stretch of the recording. Until now the reader saw one picture a line, at its loudest word, and missed a heart made
  in half a second between two loud words. Marks next to the words: `[hands: heart 0.6 s]` (both hands curled into a
  heart, fingertips touching), `[fists at chest]` (arms crossed, a salute), `[thumbs up]` (or both hands), `[hand on
  chest]` (a flat hand resting low and still on your heart: a hand that talks doesn't count), `[hand on face]`,
  `[laughing face]`, `[big smile]`, `[surprised face]`. Each gesture gets its own picture on the reader's sheets, at
  its peak (a pink label); a gesture held across two lines marks both. Pointing and counting on fingers stay with the
  reader's eyes (from the front, code can't tell them apart).
- **Effects come out of your hands.** Where your hands were is kept: polish's input lists them (YOUR HANDS), and an
  effect anchored there gets its "where" from them (`polish --check` says so) instead of Claude guessing from a frame.
  The plan's check offers an effect where you made a heart or put a hand on your heart and the plan has none ("an
  effect (hearts) there?": a NOTE, never a must).
- **Nothing new to install:** MediaPipe's palm finder and hand points, as the OpenCV model zoo converted them (Apache
  2.0, 8 MB), run with onnxruntime, which EditKaro has; the `mediapipe` package itself would bring a second OpenCV
  that clashes with EditKaro's. The expression model is ClipKaro's (HSEmotion, Apache 2.0, 16 MB), with its tested
  thresholds. Faces smaller than your usual face are not yours (a photo on a screen behind you read as happy).
- **Time:** about 0.4 s per second of recording the first time (5.5 minutes in about 2; a 10-minute video about 4),
  on the graphics card's decoder and the processor; kept per stretch, so after a change to the cut only the new
  stretches are looked at. Face finding on a half-size picture (45 ms -> 8 ms a picture).
- **The switch:** settings or project.json `"gestures": false`, or "no gesture effects" in a message.
- **Tested on doom-team** (his own recording, 5.5 minutes, 13 Dec 2026): it found the heart he made with his hands
  (the only heart it reports; his hands met for 0.2 s), the crossed-arm salute, both times he put a hand on his chest,
  two thumbs ups (one with both hands) and his biggest grin; nothing false after the rules were set. All three gestures
  he chose effects for in his accepted edit are found, with their lines. Details: `docs/research.md` (section 23),
  `docs/test.md` (1.6.0).
- The reader helper reads the new marks and checks each on its pink picture; the full-edit and polish skills say
  where the NOTEs and the "where" come from. The ring and the wall of photos where you list several faces (the plan's
  storyboard idea for this phase) were already built (1.1.1, 1.1.3) and planned by the B-roll planner.
- 20 new tests (`tests/test_gestures.py`: made-up hands for every gesture and its near misses, the hold, the lines,
  measuring only new stretches, polish's "where", the plan's NOTE, the reader's pink picture).

## 1.5.0 (2026-12-13): the editor that understands, phase 3: the researcher
The owner's plan (`docs/plans/editor-that-understands.md`, deliverables 3, 4 and 7). His go: "yes, commit it and start
phase 3".
- **Researchers look for clips the way you do** (`python run.py broll <project> --research`; the new
  `editkaro-broll-researcher` helper, 3 subjects each, with web search; a step of the `broll` and `full-edit` skills
  between the plan and the search). For each person, character or film: which films and shows give the best footage
  for these places (a playful video: the light works and behind-the-scenes; a dark film only for the scene you
  describe), how much the video needs (lots of variety, one exact scene, a short introduction), then a web search in
  your order: official, fan edits, scene packs, compilations, behind the scenes, GIFs, pictures, stopping early. It
  writes links, YouTube searches, what each place should look like, and what it couldn't find.
  `broll --research --check` names any problem (a search page instead of a video, a place of another subject).
- **Each subject's pool:** sources already known from an earlier video first, then the researcher's links (YouTube,
  posts on X, GIPHY GIFs by their page, other video pages; marked "found by the researcher" in the credits), then its
  YouTube searches: at most 6 new sources for variety, 3 for exact scenes, 2 for a short introduction.
- **A map of every source, kept for later videos** (`map.json` next to it in the asset library): each stretch with its
  seconds, who is in it, what happens, the mood, close or wide, and what makes it unusable (a logo, text, black).
  **Gemini** makes it with your free key (keys.json `"gemini"`; plain web calls, nothing installed): a public YouTube
  video by its link, another internet clip uploaded and deleted right after; its times are moved to the nearest shot
  cut. **Your own recordings are never sent** (only internet sources in the asset library can be). Without a key, or
  with `"gemini": false` / "no Gemini", the judges write the map while they look through the source whole.
- **The judges choose like a selector:** a subject's places come in one file, with each unmapped source shown whole
  once (`W1`, `W2` ...: numbers that never change); they never pick the same stretch twice, vary the moments, and
  write the maps. Places get the maps' best stretches among their candidates (the words of what it shows, a light
  mood under a playful video, never a stretch marked bad).
- Settings `"research": "deep"` (new; `"quick"` or "quick B-roll": the plain search as before), `"gemini": true` (on
  once a key is set), `"gemini_model": "gemini-4-hydrogen"`.
- **Several free keys for one service:** keys.json may list them in the order of use (`"gemini": ["...", "..."]`;
  GIPHY, TMDB, Pexels, Pixabay too). A key whose free limit is used up rests (Gemini: until Google's new free day, a
  minute for a per-minute limit, a day for a refused key; GIPHY: an hour) and the next one is used; notes keep a short
  fingerprint of a key, never the key; each Gemini key has its own free YouTube hours. Up to 3 maps are asked of
  Gemini at once; it may take 10 minutes to answer. TMDB's second address when the first drops.
- **Google busy** ("high demand", the focused test: 12 of 31 maps refused in one spike): EditKaro waits (20 s, 1
  minute, 2 minutes) and asks again with the same key, then asks the second model (settings `"gemini_model_busy"`,
  `gemini-3.8-flash`); only then does the judge map that source. A map says which model made it. One failed map never
  stops the search.
- **The owner's link belongs to its video:** a source he gave for an earlier video comes back from the library as any
  other source, never labelled as his link (the focused test caught it).
- **Library sources that fit:** a subject's pool takes the library's mapped sources whose maps fit this video's places
  best (before: the ones naming the person most, so long compilations pushed out the one scene with every moment).
- **A place in a film gets that film:** a place about a character in a film takes map stretches only from a source
  whose title names the film or the character, or a stretch that names the character (before: a character's place in a
  film was offered the actress's music video). A place about the person takes any of their sources.
- **The focused test** (15 places of the benchmark video, 4 people, none of the owner's links, Gemini on): 13 placed,
  5 as good as his accepted edit or better, 5 a bit weaker, 3 weaker, 2 purple; the fixes above came from it.
- Tested on a small copy of the benchmark video without any of the owner's links (2 subjects, 5 places): every
  place got a sure clip from a different moment, the judges caught a compilation that mixes in another film, and 7
  of 9 sources were mapped. Then Gemini by link on two of its sources: about 1-2 minutes each, no Claude usage, the
  same reading as the judge at the moments it had picked, and in an upload titled as one clip the exact moment the
  plan asked for. 31 new tests (the tests never read the real keys). The full comparison with and without Gemini runs on the benchmark video once every
  phase is built (the owner's choice).

## 1.4.0 (2026-12-13): the editor that understands, phase 2: the critic before you
The owner's plan (`docs/plans/editor-that-understands.md`, deliverable 8). His go: "yes, commit it and start phase 2".
- **A fresh critic looks at the edit before you do** (`python run.py critic <project>`; the new `editkaro-critic`
  helper; a step of the `full-edit` skill between polish and the storyboard). It sees the edit as it will look (the
  storyboard's pictures: your frame with its zoom, the clip full screen or in its box, the text, the effects, the
  blur; no render) at every change, near the end of each clip over 3 s, at least every 5 s, and as a strip of 6
  pictures where something moves; under each picture the words you say there; 16 a sheet. doom-team: about 140
  pictures on 9 sheets in about 3 minutes.
- **Blind, as ClipKaro's critic:** it is told what is on screen (the clip's source title and channel, its layout and
  length, the text, the zoom, the sound), the plan you approved, your rules and wishes; never why a clip was chosen.
- **A fixed list, and the kind decides how bad:** must fix (the wrong character or film, black or empty, a purple
  card, text or a small picture over your face, text cut off, your face covered on a punchline, a logo or another film
  inside a clip, an opening that gives the ending away), should fix (a clip's mood against the line, the same shot
  twice, your face gone over 10 s, a clip much shorter than its explanation, a watermark, a title without its clip),
  could fix (taste: listed for you, never changed by itself).
- **Facts from code** next to the pictures: your face each minute and runs of clips, a joke line under a full-screen
  clip, a described scene with too little picture, the same source stretch twice, a film's title without its clip,
  text or a small picture over your face (the face found under it; a wall of photos is meant to cover you), text at
  the frame's edge, black or empty clip frames (measured on the clip itself: a dark scene with a lightsaber in it is
  not black), purple cards. The critic answers each: a real problem here, or why it is fine.
- **A must needs backing:** code measured it, or a second fresh critic sees the same problem on the same picture or
  clip (`critic --second`, only around those pictures); otherwise it goes to you. `critic --check` merges everything
  into `critic/fixes.json`. Claude fixes the must and should problems with the usual steps, `--skip`s what goes
  against your plan or words (it goes to your list), and `critic --again` looks only at the pictures that changed (a
  fingerprint of what is on each). At most 2 rounds.
- **The storyboard shows what is left**: "I'm not sure about these", by beat, at the top of the page and in
  `storyboard.txt`.
- Settings `"critic": true` (new); `false`, or "no critic" in a message, skips it.
- The test (a copy of the benchmark edit with 8 mistakes put in: a grim clip under a joke, text over the face, the
  wrong character, a 1 s clip on a 6 s scene, a studio logo, a repeated shot, a black frame, 19 s without the face):
  **all 8 found** (5 by code's facts, which the critic agreed with; the grim clip, the wrong character and the logo by
  its eyes), and once they were undone round 2 marked all 8 fixed, looking at 32 pictures instead of 140. It also
  raised 19 problems in the original edit (8 of them "must"), which go to the owner to grade (`docs/test.md`). On the
  way: a dark scene was first called black (now measured on the brightest spots), and two critics "agreed" on
  neighbouring pictures about different clips (now the same picture or the same clip). Cost: about 140k tokens for round 1 (9 sheets), about 55k each for the
  second look and round 2.
- Tests: `tests/test_critic.py` (3: where the pictures go; what code measures and the words on screen, never the
  reasons; the review's check, the merge, the second look, a skip, round 2 and the storyboard's list); docs: usage,
  user guide, BE-SMART-USER, architecture, research section 21, test.md.

## 1.3.0 (2026-12-13): the editor that understands, phase 1: the reader and the plan before the edit
The owner's plan (`docs/plans/editor-that-understands.md`): "a fresh Claude window with only EditKaro should edit
doom-team as well as the seventh round". His go: "yes, go with (b), build phase 1".
- **EditKaro looks at him** (`python run.py read <project>`): one picture per line he says, at its loudest word (a
  long line one more every 5 s, a laugh its own, the clock every 20 s only where no line is), cropped to his face and
  hands, 21 a sheet; next to the words what code measures for free: laughter, louder (among the loudest tenth of his
  lines around there: a clip-on mic keeps lines within 2 dB), a pause before, fast or slow, looks away / no face.
  doom-team: 80 pictures on 4 sheets in 40 s, his face about twice as big as on `look`'s sheets.
- **The reader** (a new helper, `editkaro-video-reader`): reads the words, the marks and the pictures and writes
  `read/reader.json`: what the video is and its mood, a mark on each line that needs one (scene, intro, setup,
  punchline, sarcasm, sincere, explanation, list item, shows, call to action), the openings worth offering, every
  person and film with what each moment needs (that exact scene, or footage in the video's mood), his gestures, and
  at most 3 questions. `read --check` joins a long video's parts and checks it.
- **The plan he approves before the expensive part** (`python run.py brief <project>`; the new `full-edit` skill): about
  15 lines (what I understood, how I'll edit it, where I'll look for clips, what I'm not sure about) and one question,
  "Does this plan look right?", at most two more. Plain words: the check refuses editor's words ("density",
  "narrative", "coverage" ...). His yes (`--approve --note "<his words>"`) sets the direction and the opening as the
  storyboard's pick did, and keeps his words; a plan changed after his yes counts again only after a new yes. It
  replaces the directions-and-openings question; the way back: settings `"plan_first": false` or "no plan, just edit".
  Read in a minute: the first test plan (doom-team) came out 4,600 letters on 29 lines, so the check now counts the
  letters (1-2 sentences understood, at most 5 one-line points, 4 effects, 3 questions, about 2,200 letters in all;
  more than 6 sources are kept for the planners and named in one line).
- **The planners follow it:** the B-roll planner's and polish's inputs start with THE PLAN and end each line with its
  `{mark}` (a `{scene}` gets that scene, an `{intro}` footage in the video's mood, a `{punchline}` keeps his face).
- **"edit this video" asks once** (the owner's choice (b)): "Just take the mistakes out, or the full edit?", while the
  words are written down. "just remove the mistakes: <path>" / "clean cut" and "edit the whole video: <path>" / "full
  edit" skip the question. Wishes given with the request ("it's a funny parody", "keep my face most of the time") are
  kept word for word in project.json `"wishes"` and read first.
- **Funny moments, parody and lists** (playbook rules 29-35; `docs/knowledge/cutting.md`, section M; 22 sources):
  setup to punchline tight, his face on the punchline, move on after it; a punch-in snaps in on the payoff; sarcasm
  keeps the face; never explain a joke with text; list items open alike on screen but never with the same pictures.
- **Sounds timed as ClipKaro times them** (the owner: "Clipkaro already doing that perfectly"): a sound effect starts
  on its word, at most 0.1 s early, so a slow sound (a trombone, a cheer) no longer starts a second or more before the
  joke; whooshes still peak into their word, `"align": "peak"` asks for it on any sound. The way back: settings
  `"sound_onset": "peak"`. A joke's sound is anchored on the word after the punchline (playbook rule 33).
- Tests: `tests/test_reader.py` (10: the marks, the pictures and the crop, the reader's input and check on a small
  video, the parts joined, the plan's rules, its message and the yes, the planners' inputs, the plan's length) and the new sound timing;
  docs: usage, user guide, BE-SMART-USER, architecture, research section 20, test.md.

## 1.2.0 (2026-12-12): the second stable version: what the first full edit taught
The owner, after seven looks at doom-team in Resolve: "grasp all the learning, all the knowledge from this session and
apply it in your repo, in whatever you think it fits, in memory, in rules, in logics ... release a new stable version."
Everything of 1.1.0-1.1.5 is in it; new:
- **A busy room is blurred by default** ("if the background is not purely plain, then we should apply the blur filter
  by default, and only when the user asks not to, we don't"): `blur <project> --check` (a few seconds, makes nothing)
  measures how much of the room around him is edges, at 8 moments of his talking clips: a plain wall, its grain or a
  door frame about 0 %, one poster and a cabinet 0.45 %, his room 4 %; busy from 0.3 %. The edit-video skill runs it
  after the clean cut and makes the blurred copies on a busy room before Resolve; `export` reminds him when they are
  wanted but not made. Settings `"background_blur"`: `"auto"` (new default), `"always"`, `"off"` (the way back:
  never by itself); `blur --off` on one video wins.
- **The blur in a saved video and the storyboard too** ("if we don't open the edits in DaVinci Resolve, will the
  edits still be that way?"): `render` reads his talking clips from the blurred copies (each chunk inside one stretch
  of a copy; a clip outside it, brought back with `keep` since, shows the original), and so do the cold open's tail in
  the preview and the storyboard's stills.
- **Face first** ("my talking-head footage should remain the primary visual"): `broll --place` prints a `NOTE face
  first` where a minute is more than 60 % clips, where clips run more than 10 s in a row, or where his face is on
  screen less than half the video. Measured on his accepted edit: 40 % clips, 57 % in its busiest minute, 8 s the
  longest run, so it says nothing there. Nothing is changed or blocked.
- **His rules, written down** for every later video (playbook 10a-10c, 12a, 19, 25a, 27a; the planner's rules 18-22;
  the judge; the broll, edit-video and storyboard skills; "My preferences" in CLAUDE.md, in his words): every
  character or person he names gets a picture; Type A (a described event: that exact scene) and Type B (a person he
  introduces: footage in the video's mood, in a parody cheerful, cute, behind-the-scenes); his face about 60 % of the
  time; a joke gets a funny clip, a reference its well-known moment; a clip starts and ends on its subject (no studio
  logo); a change asked for a passage that also plays in the hook changes only where he points; what he praised
  stays; a song that ends the video is heard; some fumbles are on purpose when he says so. The learning note
  (`docs/knowledge/broll-research.md`, section 6) keeps what each of his seven looks taught.
- **The B-roll researcher** ("I want you to make EditKaro in a way anyone who will use it has this much of knowledge
  already installed ... a researcher which researches B-roll from the internet. The first option is YouTube official
  source or fan made edits or anything. Then GIF is an easy way out"):
  - **the ladder**: his links and official videos first; when no shot stands out, fan edits and scene packs of the
    character or actor (the planner's new `subject.who`, "Jean Grey (Famke Janssen)"; or its `fan_search`); then
    GIFs from **GIPHY** (`assets.giphy`, a free key in keys.json `"giphy"`; looped to 12 s; a studio's verified account
    counts as official; "GIFs via GIPHY" in the description credits); then pictures; then a purple card. A GIF slot
    whose feeling has no file in the meme folder gets GIPHY's GIFs too. Tenor's API, the other one, closed on 30 June
    2026 (`docs/research.md`, section 19);
  - **quality on every find** (`editkaro/quality.py`, "do not select a low-quality clip just because its content is
    relevant"): its best height, sharp or soft (fine detail against itself at half size; a blown-up picture reads under
    0.16), a channel's logo in a corner; the judge reads "1080p, sharp, a mark top-right", and a soft, marked or
    under-720p source ranks half a step behind a clean one (a clear match keeps its place);
  - **looking harder, the Thor lesson** ("you said it is not ... then you watched that video yourself and found Thor
    ... optimize that"): an exact scene not found clearly also gets a sheet with every shot of its best official or
    linked video (up to 5.5 minutes, each frame with its seconds); on his Doomsday trailer it shows Thor's charge and
    Doom stopping it at 93.6-99.3 s on one picture. `broll --look P14` makes it without a new search
    (`judge-look-NN.txt`; its answer replaces the earlier one). The broll skill's "where is it?" step: a web search for
    which official video holds a scene, its link on the item, `--again`;
  - **`todo.md` search links** for each film, person or GIF slot still missing: YouTube, GIPHY, X, Google Images.
- **His preferences in his own file** (open source: "it's not just my preference"): his "My preferences" lines moved,
  word for word, to `CLAUDE.local.md` (git-ignored; Claude Code reads it by itself next to CLAUDE.md; copy it to a new
  computer). CLAUDE.md now explains where a user's preferences go, and lists what EditKaro already knows for everyone;
  the playbook says its dated rules came from its first creator and are the defaults now; rule 8 for every creator
  (the last take wins when nobody says "retake"; a fumble called intentional stays).
- Tests: the two that failed only on his computer now pass there (one looked in his real Downloads folder; one needed
  a Windows right to make a folder link, now a junction, which needs none and is what the clean-up must handle); the
  researcher's (`tests/test_researcher.py`: the ladder, GIPHY with the network faked, quality on made-up videos, the
  whole-video sheet and `--look`, the search links).

## 1.1.5 (2026-12-12): the background behind you blurred, the song at the end heard
The owner's seventh look at doom-team in Resolve (three screenshots).
- **`blur`, the background behind you blurred** ("blur the background of the main clip in which I was talking ...
  it distracts the attention from my face ... adjust the opacity intelligently so it shouldn't blur my body edges";
  "only for my videos in which I speak in front of the camera"): `python run.py blur <project>` (`--test` first:
  stills before | after; `--off`: back to the original picture). An AI model, Robust Video Matting (ResNet-50, ONNX,
  107 MB, downloaded once; chosen in `docs/research.md` section 18 after he looked at four settings: the small one cut
  his ear and took the dark things behind his hair for hair), finds him in every frame; the empty wall behind him is
  learned from the moments he moved aside, and near his outline whatever matches it is cut away (a gold ornament
  touching his neck, his catch); the outline is grown a little and softened, so his edges stay sharp; the room is
  blurred around it without his colours. Only his talking clips (V1), only the stretches the edit uses (half a second
  of room each side), only where someone is in front of the camera (his laptop shot stays as it is); never B-roll.
  One copy per recording (`resolve/media/<name>.blur.mov`: H.265 on the NVIDIA encoder; where Resolve needs edit
  copies, their format), laid out by time as the edit copies are (his phone's frames come a little unevenly); the
  Resolve files point the picture at it and the sound (the cleaned voice) stays as it was, linked; the held last frame
  comes from it too. Settings `"background_blur_strength"` (0.5). The model looks at every other frame (the ones between
  blended). **On the graphics card** (his yes: "install the graphics card add-on to speed it up"): on Windows through
  DirectML (`onnxruntime-directml` 1.24.4, 25 MB, installed by `blur` the first time into its own cache folder,
  `~/.cache/editkaro/ort-directml`, so the rest of EditKaro keeps its own onnxruntime; any make of card): the model 4x
  faster (0.063 s a look instead of 0.25, the same outline), and the outline and the blur made three frames at once
  beside it (the same picture, to the bit): 0.104 s a frame in all, about 40 minutes for 6 minutes of 4K 60 fps
  (0.21 s and 80 minutes on the processor alone). Elsewhere, when the add-on can't be had, or with settings
  `"background_blur_gpu": false` (the way back): the processor. A run stopped halfway goes on where it stopped (the
  stretches made are kept, with how they were made).
- **A song played whole is heard** ("the soundtrack is not audible"): a sound with `"whole": true` (1.1.4) got an
  effect's level, about 9 dB under the voice (-23 LUFS); now it plays 1 LU under the voice (-15 LUFS), its peaks held
  under -1.5 dB by a limiter instead of turning it down. Short effects keep their level.
- doom-team: Sophie Turner as the grown-up Sansa from the Game of Thrones Season 7 trailer again (his link as the
  source), as before the fifth look ("that was good").

## 1.1.4 (2026-12-12): the hook as it was, love and heartbeat effects, a song at the end with a still
The owner's sixth look at doom-team in Resolve: "With that, I think the video will be good to go."
- **The cold open keeps its own look:** "The initial edit for that hook is correct ... keep the fumble for the first
  hook. The edit I asked for is only for the Mystique part which comes later." The opening in `cut.json` can have a
  `"tail": [from, to]`: a bit of the recording played at the cold open's end only, even when it is cut from the
  video (there it goes straight on in the recording, so the clip simply runs longer: same zoom, nothing after it
  moves). A ring's items can have `"ring_style_cold_open"`: in the cold open the ring around the face, later the wall.
- **Two more effects** (`effects.py`): `love` ("Wanda forever ... showing how simp I am": the screen's edges turn
  soft pink, hearts burst out of his crossed arms to both sides and float up) and `heartbeat` ("I am choosing what my
  heart says": a heart beating under his hand, a pink ring going out with each beat).
- **A song at the end, and the last frame held:** "instead of the Faaa sound effect, add the Directed by Robert B.
  Weide soundtrack ... take a still until the soundtrack ends." A sound can start on its word (`"align": "start"`)
  and play whole (`"whole": true`, at most 20 s); `polish.json` `"hold_end": {"until": "S10"}` holds the video's
  last frame, as it shows on screen, until that sound has played: a short silent clip after the last frame (before
  an outro), in Resolve, the Resolve files, the storyboard and a saved video.
- **Fixed:** with a cold open in front, "your voice turned down" (1.1.3) stayed at its clean-video frames in the
  Resolve files, so it started about 8 s too early (at the goodbye instead of "top 6"); it moves with everything else
  now.
- **Fixed:** `python run.py test` (and the Windows check) now runs `tests/test_effects.py` too (1.1.3's tests, and
  this version's, were only run by hand).

## 1.1.3 (2026-12-12): hearts out of his hands, a wall of photos, his voice down at the end
The owner's fifth look at doom-team in Resolve (eight screenshots): "if you do that all properly, I think we have
reached the point where this video is fully edited."
- **Effects over the picture** (`polish.json` `"effects"`, `editkaro/effects.py`): "I made a heart with my hands ...
  a heart coming out between my hands, with a heartwarming sound effect". The first kind, `hearts`: a big glossy
  heart grows out of the spot where his hands are (`"where"`, in the recording's own picture; a zoomed piece moves
  it, and the effect follows), beats twice while it rises and comes closer, small hearts fly out, all fade (0.6-4 s).
  It goes on its own track, **V5 "Effects"**, as a run of see-through PNG pictures that the button brings into
  Resolve as one clip (Resolve's own scripting notes: `ImportMedia([{"FilePath", "StartIndex", "EndIndex"}])`; PNG
  transparency already carries the text pop-ups); `timeline.xml`, `timeline.otio` and a saved video get the same
  animation as a see-through ProRes 4444 `.mov`. The storyboard shows it too.
- **A sound that starts with an effect** (`sfx` `"start": "E01"`): the "awww" starts with the hearts, not with its
  loudest point on the word.
- **His voice turned down** (`polish.json` `"voice"`: from a word to the end, or to an `"until"` word, by `db`):
  "at the end, lower my voice and add a shocking soundtrack". In Resolve the clip is cut there (same take, same
  zoom) and that part's volume is lower; the edit's own sound follows, with 30 ms ramps; sounds aren't ducked under
  a voice turned down by 6 dB or more.
- **A wall of photos** (`"ring_style": "cover"` on a ring's items): "multiple good actress faces coming on the screen
  until it's totally cover up the screen". The photos sit in rows, edge to edge, and come from the outside in, so his
  face is covered last. The ring around the face stays the default.
- Behaviour that was already there is unchanged: these are new options in the plans.

Fixes found while making that version:
- **A clip no longer runs into other shots of a trailer** when the judge chose another moment of the same trailer
  than the search had found (Thor's Odinforce at 2:13 of the final trailer, found at 2:37): the clip's room is then
  the judge's own trim, not the search's shot. Two placing rules also kept clips inside their piece now: "no glimpse
  of the face under 0.8 s between two clips" (it stretched the first clip; now it stretches it only as far as its
  piece allows, else starts the next one sooner, else leaves the short glimpse) and "start on a jump cut" (it moved
  the start back without shortening the end).
- Times in messages are rounded before they are split: 119.97 s is "2:00.0", not "1:60.0".

## 1.1.2 (2026-12-12): a clip lasts as long as the words about it
The owner, a third look at doom-team in Resolve: "Hamne Star Wars mein dekha hai, Darth Vader versus Obi-Wan: this
full line should contain the same length of clip, in which Obi-Wan and Darth Vader both appear." The clips were 1.3 s
and 0.5 s: the judges had picked one trailer shot each, and 31 of 57 clips were much shorter than what he said about
them.
- **`"until"`** in the B-roll plan (`{"line": "L8", "say": "Darth Vader versus Obi-Wan"}`): the clip lasts until
  those words end; `broll --check` sets `dur` from it (and keeps following the words when the cut changes). The
  planner gives every clip at an explanation an `until`, from where he names it to where the explanation ends, and
  says what the whole stretch shows (both people, when he names two).
- **The judges see the whole stretch:** a clip that must last longer than its matched moment shows four pictures
  across the stretch it would play on the judge's sheet (not the moment's first and last frame), and the judge gives
  a trim of about that length where every picture fits (a trailer that cuts away to other scenes doesn't).
- **`broll --check` notes a clip much shorter than its explanation** (under 60 % of the time to the end of its line
  or the next clip, for explanations of 2.5 s or more): a NOTE, nothing is blocked.
- **A long clip is never a quick check:** an item whose clip must last longer than its matched moment always goes on
  a judge's sheet (a quick check shows one picture, and the clip then stopped at its shot).
- **A GIF in `mine/` loops** as many times as the words about it need (it played once before). The owner: "if you
  couldn't find a video on YouTube, search a high quality GIF". The broll skill says how: scene uploads the search
  kept first, then a GIF of that moment, into `mine/`.
- `qa` no longer lists a ring's photos as "B-roll shorter than 0.4 s" (they come quickly on purpose, and stay).
- **A link to an official channel's video stays official:** Marvel's own Doomsday trailer, DC's own Batman and Joker
  scene and Marvel's Doctor Strange clip, given as links, were marked "the owner's link: copyright unclear (WARNING:
  not an official source)" in `credits.md` and "NOT official" on the judge's sheet. Now the channel decides, as in a
  search (`data/official_channels.txt`); clips already placed get the right credit at the next `broll --place`, with
  no new search. A link still always goes on a judge's sheet (never a quick check).

## 1.1.1 (2026-12-12): the owner's second look, in Resolve
The owner opened his first full edit (doom-team) in Resolve 21.2.1 on Windows and found:
- **Fixed: the first 2 s had his voice but no picture, and the corner photos stayed 5 s,** pushing out the clips
  after them (and every text pop-up stayed 5 s too: a film's title went on over his face). Two things in Resolve 21
  the button didn't expect: a clip placed with its sound gives back only its picture (the sound is linked to it), and
  a picture is placed for Resolve's own still length (5 s) whatever length is asked. The button measured the first
  clip (Resolve 21 doesn't count the end frame), took its picture out to place it again; its sound stayed, so the
  picture had no place left. Now a clip placed at the wrong length is trimmed where it is, its sound with it
  (`SetEnd`, Resolve 21.2.1); an older Resolve takes out the clip with its linked sound and places it again (and puts
  it back as it was if the place is still taken). Every picture is trimmed to its length; a Resolve that can't (no
  `SetEnd`) says which pictures to shorten by hand. The plan marks pictures (`"still": true`). The volume of an evened
  take (1.1.0) now reaches its sound in Resolve 21 too (it went to the picture). The test Resolve now behaves like
  his: it gives back only the picture, places pictures for 5 s, refuses a place already taken, and can trim.
- **After the cold open, a TV break** (the owner: "on that hard gap we just cannot add a simple whoosh sound or a
  simple transition: we need that beep, that television beep"): between the hook and the video's real start, 1 s of
  colour bars with a beep, on V1 with its sound (in Resolve and in a saved video). Settings `"cold_open_break"`: `"tv"`
  (the default: EditKaro makes its own), the path of a video of yours with its sound (his: `settings.local.json`), or
  `false` (a straight cut, as before). Every time after it (the to-do list, markers, captions, chapters, qa) counts it.
- **Fixed: the cold open ended with a quarter second of the next take, zoomed** ("an unnecessary zoom clip of mine"):
  its padding ran over the cut into the next take. It now ends at that cut (and never starts with the end of the take
  before).
- **A ring of photos around your face** (`"layout": "ring"`, `"ring": "R1"`; the owner: actresses "from top left,
  then next, then next, to the top right, a rectangular edge loop"): small portrait photos appear one after another
  down the left side, along the bottom and up the right side, and stay, so the face ends up framed by them; the top
  middle stays clear. Each photo is cropped around its face with a white border and a soft shadow. One track can't
  hold several pictures at once, so `export` makes one frame-sized see-through picture per step (`resolve/rings/`), as
  the purple cards are made. A photo not found makes the ring one smaller (no purple card over the face). A ring
  inside the cold open plays twice, and each time it builds up from one photo.
- **A clip on an explanation lasts the whole explanation** (the owner: "the explanation is around 5 seconds and you
  are showing only a 2-second clip"): a clip from one of his own links (a scene pack, a compilation, an edit of that
  character) now runs on past its first shot for as long as the words need (at most 12 s); the planner sets `dur` to
  the explanation's length and `"run_on": true` for other sources that stay on the same thing. A trailer still stops
  at its shot (the next shot is often someone else), unless the plan says so.
- **His links, used:** his review gave character-specific links (Wanda, Sadie Sink, Clea, Mystique, Kat Dennings, a
  Marvel heroines edit), and few were used, for 1-2 s. The planner's rules now say: every link he gives is used where
  its character is explained, for the whole explanation.

## 1.1.0 (2026-12-11): a part recorded again goes in its place
From the owner's first Windows video: after the goodbye he recorded the Wanda passage again in a separate file, to
replace the old one, with some old lines still worth keeping.
- **`move`** (`editkaro/move.py`): `move <project> L104-L118 --after L25` (or `--before L20`) plays lines somewhere
  else in the edit; `--list` shows the order of the stretches; `--undo` puts everything back. Used to put a re-recorded
  passage right after the old one, so `takes` sees old and new as retakes and the best lines of both can stay. The
  recording is cut in the pauses (never inside a word); the words, the 16 kHz sound and the sound events are
  re-ordered with it (nothing transcribed again), and `takes` runs again. An existing cut.json is refused (`--force`
  keeps it aside).
- **A part can be a stretch of a file:** project.json parts may have `"in"` and `"file_duration"`; every step that
  turns recording time into file time uses one rule (`common.part_zero`): the pieces, the edit's media (the whole file,
  shared when several parts use it; edit copies of only the used parts get one file per part), the voice cleaning (once
  per file), `remove --part`, the qa check for cuts inside words, and the review (which names the file and its time).
- **`takes` points at a re-recorded passage:** `[AFTER THE GOODBYE]` (a new file recorded after a goodbye line) and
  `[RECORDED AGAIN?]` (a later file says 2+ lines of an earlier one again, beyond the 180 s retake window).
- **Fixed:** a pause kept on purpose (`keep_pauses`) right next to a removal was cut short (the removal's edge
  snapped back to the last kept word); it now stays whole. A few silent frames left where a kept pause crossed into
  the next file no longer become a flash of a clip. A clap or cough removed in the middle of a long pause took only
  itself: the pause around it was never shortened (8 s of dead air in the owner's video); such a removal now takes
  the pause with it, keeping the usual air on both sides, never into a kept pause or laughter.
- **Three lessons the owner said yes to** (after his first storyboard):
  - **Short flashes of B-roll:** trailers cut fast, and a found shot under 1 s was dropped (10 of 45 in his video:
    Doctor Doom at the start, two heroines' reveals). Now such a shot goes in whole, down to 0.4 s, and a planned
    quick burst (the plan asks for less than 1 s) works too. Shots that can run 1 s keep the old rule. The way back:
    settings `"broll_flash": 0`.
  - **Searching some items again keeps the other judges' answers** (`broll/judge-00-kept.json`): before, any new
    search threw every answer away and all the judges had to look again. Now only the items searched again get new
    sheets. `--again` alone (everything) starts fresh as before.
  - **A lone "to" / "so" / "aur" left by a removed take goes with it:** a connecting word left alone between a
    removed take and a pause of 1 s or more kept the whole pause (2.8 s of dead air in his video). It now goes with
    the take, numbered and listed in review.md ("lone word"), so `keep` brings it back. Never in a kept pause or
    laughter, never a real word. Also fixed: a word the speech model gave no length never counted as removed,
    even inside a removal, and could leave a 10-frame flash of a clip.
- **qa:** a polished edit no longer FAILs for having no preview.mp4 (a leftover from before 0.11.0: a video is saved
  only when the owner asks; with settings `"save_video": "always"` it still does). B-roll flashes under 1 s are listed
  as flashes, not as something to look at; only a clip shorter than the flash setting is.
- **B-roll from any material** (the owner): for scenes no trailer has, fan uploads, fan edits, compilations, music
  videos and photoshoots are fine; the broll skill says how to name the subject so such uploads are found. When the
  film itself has nothing (not out digitally yet), the actor's other films and shows are fine too (the owner's
  examples: 2 Broke Girls for Kat Dennings, Sinners for Hailee Steinfeld, X-Men edits or The Hunger Games for
  Jennifer Lawrence). Never a role where the actor plays a child, in a glamour moment.
- **The EditKaro button in Resolve on Windows** (found on the owner's first real click, Resolve 21): it made the
  project, then stopped, leaving an empty Edit page, because Resolve listed a plain number among the project's
  media pool folders. The button now keeps only real folders and clips from every list Resolve gives back. Its Lua
  tests now find Resolve's own Lua runner on Windows and Mac too (before, they ran on Linux only and were skipped on
  his computer), and their stand-in Resolve lists a stray number the same way.
- The owner's preference, in his words: "I don't say "retake". When a line is repeated, the last one is the one I
  accepted."
- **The owner's review of his first full edit (2026-12-12)**, seven changes he said yes to:
  - **Film titles come and go with their footage** (polish): a yellow title used to stay 3-4 s from the word, even
    when the clip it names showed for 0.2 s. Now it shows exactly while that film's clips are on screen (clips close
    together count as one); a title whose film never shows (or for less than 1 s) is left out, and the report says
    so. Way back: settings `"titles_follow_footage": false`.
  - **The whole picture, over a blurred copy of itself** (export, new `editkaro/fit.py`): a full-screen clip or photo
    of another shape (a portrait photo, a trailer with black bars baked in) showed in Resolve with the talking head
    or black bars around it, which looked like a blank screen. Now export makes a small file of only the seconds used,
    the bars cut away and the picture whole over a blurred, slightly darker copy (`resolve/fit/`), and the Resolve
    files use it. A clip in a box (beside the face, in a corner) only loses its black bars. Settings `"broll_fit"`:
    `"blur"` (new default), `"fill"` (cropped to fill), `"as_is"` (the way back).
  - **Small pictures in a corner, the face still talking** (B-roll): a plan item can have `"layout": "corner"` (and
    `"corner": "top-right"` / `"top-left"` / `"bottom-right"` / `"bottom-left"`): a small picture (30 % of the
    frame) in that corner, for funny lines and hand gestures where his face must stay. The preview, the storyboard,
    the Resolve files and the button all show it there; a corner picture still missing gets a small purple card in
    its corner (never a full-screen one over his face).
  - **One take much louder than the next is evened out** (cut): where a removed take meets the next one and the voice
    jumps 6 dB or more (qa's own check), the clip further from the video's usual level moves towards it (3-10 dB).
    The edit's sound, a saved video and the EditKaro button (each clip's volume in Resolve) all play it so; `cut`
    prints each change. Way back: settings `"level_voice": false`.
  - **His own links as sources** (B-roll): project.json `"references"` (`[{"for": "Kat Dennings", "url": "..."}]`)
    go to the planner, who puts them on the items as `"sources"`; the search looks through each linked video
    (YouTube, a post on X with its video or photos, a picture on the web) besides its own finds, and the judge sees
    "THE OWNER'S OWN LINK" and each clip's height (720p, 1080p) on the sheet. An item whose links change is searched
    again by itself (like a changed `what`); a link that gives nothing is printed and skipped.
  - **The planner and the judge** got his rules: B-roll on the line that explains, not the one that only names (the
    Star Wars example; a quick flash on the name when the name is the joke); keep his face on funny lines and
    gestures (corner pictures instead); search like he does (fan edits, song edits, scene packs, ads, other films of
    the same actor); prefer sharp, high-resolution clips, none or a small watermark off the main subject (never
    counting on removing one), real footage before an AI-made fan video of a real person; adults only, nothing nude,
    never a child role or a childhood photo under a glamour line.
  - **The editing playbook** says all of it (rules 8, 10, 12 and 17), and a learning note keeps what this review
    taught and the plan for a researcher that searches like him (`docs/knowledge/broll-research.md`).

## Docs (2026-12-11)
- The research notes in `docs/knowledge/` and two other lines (the playbook, `docs/research.md`) no longer name other
  creators, channels, editing websites or paid editing tools: each source is described by what it is ("a colourist's
  video on skin tones"), and its title, video id and link are gone. Every rule, number and quote stays. The original
  lists, with names and links, stay on the owner's computer only (`docs/knowledge/sources.md`, git-ignored). The
  genres notes' source keys have neutral names now (`[BIG-MEMO]`, `[LEARN-RES]` ...).

## 1.0.0 (2026-12-11): the first stable version, checked on Windows
The owner asked for a stable version on GitHub with Windows as his computer, and for the best ideas from the sibling
projects (mostly ClipKaro). Code copied from ClipKaro says so at the top of its file.

**Windows, checked on a real Windows computer**
- **The Windows check** (`.github/workflows/windows-check.yml`): on every change GitHub lends a fresh Windows computer
  that installs EditKaro exactly as docs/installation.md says (winget's ffmpeg 9.1, Python 3.13, `py -3.13
  install.py`), runs all the tests (243 pass; 5 are for Linux only), and puts a spoken test video kept in a folder
  with Hindi letters and spaces through `ingest`, `transcribe` and `takes`. Its results are notes on the run, readable
  without signing in. It can't check DaVinci Resolve, an NVIDIA card or a real recording (docs/test.md, "Windows").
- **Fixed, found by it:**
  - `install.py` said winget's ffmpeg had no libass (ffmpeg 9 lists its filters in other columns): it now asks ffmpeg
    about the filter itself. The ffmpeg line shows its version and where it is.
  - **Hindi text on pictures was drawn with its letters unjoined on Windows** (Pillow there can't join them). Text
    with Hindi letters is now drawn by libass through ffmpeg, in the same font and size, laid out as before: pop-ups,
    B-roll cards (with a Hindi font now), storyboard labels. Linux and English text unchanged.
  - **"Clean up everything" could delete the final video** when the same folder was written in two ways (Windows'
    short `RUNNER~1` names, or a link to the folder on any system). Paths are now compared in one spelling, and the
    clean-up never deletes the final video or a folder holding it.
  - Tests that only failed because of how they were written: slashes, quoting, short names, ffmpeg 9 dropping
    `-vsync`, and ffmpeg 8+ reading a "tv range" copy's grey frames differently (the copy itself is the same picture).

**From ClipKaro**
- **Brands** (ClipKaro 2.16/2.17): one folder per channel (`brand/allthings/logo.png` ...), or one brand right in the
  folder. A video gets the brand named for it ("Brand: allthings", `run.py brand <project> <name>`), else your usual
  one (settings `"brand"`), else the only one there is; with several and none chosen it gets none, with a note
  (another channel's logo is worse than none). `run.py brand` lists them. A logo whose background fills its square is
  made round (settings `"logo_shape"`). The brand goes to PostKaro with the post kit (`final/kit.json`), so it posts
  to the matching accounts. **Fixed:** since ClipKaro 2.16 moved its logos into brand folders, EditKaro silently found
  no logo, outro or brand fonts there.
- **Private settings:** `settings.local.json` next to settings.json (git-ignored) wins over it: your folders, your
  usual brand, where Resolve is. Tests never read it.
- **Free starter sound effects** (ClipKaro 2.7/3.1): `install.py` downloads 33 short Mixkit sounds (free for videos,
  no credit needed) straight from Mixkit into `sounds/` when none of your folders has sounds yet; a failed one comes
  on the next setup, a deleted one stays deleted (`sounds/.starter.json`); `--no-sounds` skips them. `run.py sounds
  [starter]`. A mood your folder lacks (often the whoosh) now gets the simple built-in sound; yours always win.
- **Captions in the Hinglish spelling creators type** (ClipKaro's table): for a video the Hinglish model wrote down,
  "nahin" -> "nahi", "achchha" -> "accha", "kyonki" -> "kyunki" ... in the captions only; the transcript is unchanged.
  Way back: settings `"captions_respell": false`.
- **The caption check:** `run.py captions <project>` prints every caption line as viewers will read it, with its
  recording second, and the rules; Claude fixes wrong names and numbers with `fixword --at` before Resolve (the
  edit-video skill, step 4) and never guesses a name.
- **YouTube's sign-in check** (ClipKaro 3): every download (B-roll, the style card, a test video by link) goes through
  one place (`editkaro/youtube.py`). When YouTube asks "confirm you're not a bot", your cookies file is tried once and
  kept for the run (settings `"cookies_file"`, else a `*cookies*.txt` in the EditKaro folder, else ClipKaro's), and a
  plain tip says how to make one. No login is sent unless YouTube asks. docs/user-guide.md, "YouTube asks you to sign in".
- `install.py` ends with a line about PostKaro (installed, or how to add it); `post` points at PostKaro's own page.
- The `sounds/`, `music/` and `brand/` folders have a README on GitHub (only the README: your files stay yours).

**No other creators' names on GitHub**
- The style card calls its channels channel-1, -2, -3 (a channel added later gets the next number). Which channels
  they are stays on your computer only (`styles/<niche>/sources.json`, now git-ignored); the card's notes no longer
  carry video ids; the docs say "three Hindi movie-review channels".

**Docs:** README and docs/installation.md Windows first, with the real link and what to copy when moving to a new
computer; docs/usage.md (brand, sounds, captions, settings.local.json, the new settings); docs/test.md (what the
Windows check proved, the 1.0.0 checks); the skills (the caption check, brand choice, the sign-in tip).

## 0.14.1 (2026-11-26): the cleaned voice on time in the edit copies
- **Fixed (Linux, wherever edit copies are made):** an edit copy that carries a noisy recording's cleaned voice
  (0.10.0) had it 5 ms late. The limiter that keeps the voice's repaired peaks from clipping looks 5 ms ahead and, by
  default, delays the sound by that much (about a third of a frame at 60 fps). Now it takes its look-ahead back out
  (`latency=1`), as the render's mix and 0.14.0's `voice-part-NN.wav` already did. Nothing else in the copy changes.
- A copy made before keeps the delay: `export` reuses it. To re-make one, delete it from `resolve/media/` and run
  `export` again (a heavy job: one copy at a time).
- Test: a 1 ms click in the cleaned voice lands on its sample in a copy of a stretch, and nothing is cut from the end.

## 0.14.0 (2026-11-26): Windows
The owner asked for EditKaro to install and run on Windows 10/11 (most users are on Windows). EditKaro was built and
tested on Fedora only; for this release every Windows step was read and fixed, and tests that pretend to be Windows
were added. **Not yet run on a real Windows computer**: docs/test.md, "Windows", is that first run. Nothing changes on
the owner's Linux laptop except the small fixes marked "(all systems)".
- **The cleaned voice reaches Resolve on Windows and Mac.** There Resolve reads the original recordings (no edit
  copies), so a noisy recording's cleaned voice (0.10.0) never got to Resolve: A1 played the noisy sound. Now `export`
  cleans a noisy voice itself (cached; `qa` did it right after anyway) and, when a clip points at the original file,
  the Resolve files take A1 from `resolve/media/voice-part-NN.wav` (48 kHz 16-bit stereo through the edit copies'
  limiter, without its 5 ms look-ahead delay): the button places the picture alone on V1 and the cleaned voice on A1
  at the same frames, and links the two (Resolve's `SetClipsLinked`, both the Lua and the Python button);
  timeline.otio and timeline.xml point A1 at it too; `resolve` hands over again when the voice was cleaned since.
  Linux with edit copies: unchanged (the copies carry it). Way back: settings `"resolve_clean_voice": false`.
- **install.py on Windows:** stops early on Python 3.14 (OpenTimelineIO has Windows packages for 3.10-3.13 only,
  PyPI 2026-11-26; on Linux 3.14 still builds it) and on an ARM-only Python, with the winget line for 3.13; never stops
  on a letter the console can't print (a Hindi user name through a pipe); reads ffmpeg's, node's and Python's
  answers as UTF-8 that never fails; warns about OneDrive also through Windows' own OneDrive folder setting, and about
  a deep folder when Windows' long paths are off.
- **Paths for Resolve on Windows:** `file:///C:/...` in timeline.otio, `file://localhost/C:/...` in timeline.xml, a
  network share (or a mapped drive Windows turns into one) as `file://server/share/...`; `qa` reads them back right
  (before: `/C:/...`, which Windows can't find, so qa would have said every file was missing). The button treats
  `C:\Users\...` and `c:/users/...` as one file, so a second click imports nothing twice.
- **Names Windows refuses:** a project can't be called `con`, `nul`, `aux`, `com1` ... (it becomes `con-video`), and a
  purple card's file name loses `: ? * " < > |` (all systems).
- **Starting Resolve on Windows:** found in Program Files (also `ProgramW6432`) or where settings `"resolve_app"` says
  (new); started from its own folder and out of the terminal's job, so it stays open when Claude's command ends;
  "is it running?" reads `tasklist` in any Windows language (before, a German or Hindi Windows could stop `resolve`
  with a decoding error).
- **The clean-up never stops halfway:** Windows can't delete a file a program has open (Resolve keeps an open
  project's clips open). Such files are skipped, everything else is deleted, the freed space counts only what went,
  a B-roll download is forgotten only when it is really gone, and the owner is told to close Resolve and run it again.
  Read-only files are made writable first; a Windows junction folder is deleted as a link, never what it points to.
- **A file in use is waited for:** saving a JSON file, an edit copy or the upload video tries again for a moment when
  Windows says the file is busy (a virus scanner, the studio, a player), then stops with a plain message.
- **Your export on Windows:** `final` also looks where Windows really keeps Videos, Desktop and Downloads (OneDrive or
  another drive, from Windows' own folder settings) and in OneDrive's Videos and Desktop.
- **The NVIDIA GPU on Windows:** NVRTC's DLL is loaded too, as on Linux (cuDNN 9 needs it for some steps).
- **Free memory on Windows** is read from Windows (before: only Linux's /proc/meminfo), so the voice separation's
  memory check works there too.
- **UTF-8 by name everywhere (all systems):** every program's text answer and every text file is read and written as
  UTF-8 explicitly, not by the system's default (Windows' default is an old code page outside run.py's UTF-8 mode).
- Docs: installation.md (a new Windows section: Python 3.13, ffmpeg, NVIDIA, Resolve for Windows, OneDrive, long
  paths), resolve.md (Windows install, the cleaned voice on A1, Windows-only messages), usage.md (the two new
  settings), user-guide.md, architecture.md, the README and the edit-video skill; test.md ends with the Windows list.
- Found, not changed (ask first): the Linux edit copies' limiter delays the cleaned voice by 5 ms (inaudible).
- Tests: 208 fast (34 new in tests/test_windows.py; the stand-in Resolves learnt `SetClipsLinked`), 211 with `--full`.

## Docs (2026-11-26)
- `BE-SMART-USER.md` at the root, linked in the README: how to record so the edit is easy, which request fits which
  video (the clean cut or the full pro edit), editing like a pro, saving the Claude plan, disk and memory, and every
  phrase at a glance.

## 0.13.0 (2026-11-26): posting: YouTube, Facebook, and a teaser on Instagram
The owner's choice: the long video on YouTube (his account is phone-verified, so over 15 minutes is fine) and his
Facebook Page; Instagram (Reels only, at most 15 min and 300 MB through Meta's API, a horizontal video shown small)
gets a short vertical teaser with "full video on YouTube" and the link, posted only after the YouTube video is public.
- **`python run.py post <project>`**: Claude writes `final/post-texts.json` (YouTube title, description, tags,
  Facebook text, chapters by transcript line, the teaser's Instagram caption with `{youtube_link}`); `--check` holds
  them to YouTube's rules (title at most 100 characters, description 5,000, no "<" or ">", at least 3 chapters from
  0:00, each at least 10 s) and turns the chapters' lines into the finished video's times (after a cold open, later
  by its length; a note when the exported video's length differs from EditKaro's edit). The description gets the
  chapters and credits.md's "For the video description" block; Facebook gets the credit too.
- `post` writes **`final/post.json`** (PostKaro's post kit): the long video (`kind: "long"`, YouTube and Facebook
  only) and the teaser (Instagram only, `after` the YouTube post), and prints PostKaro's **"Post it"** link.
- **The teaser is made by ClipKaro** from the finished video (the edit-video skill, step 8): one 15-45 s clip in quick
  mode, the strongest moment or a few from different parts.
- Needs **PostKaro 0.11.0** (same day): a long video as a normal YouTube video (tags, a `watch?v=` link) and a normal
  Facebook Page video (Facebook's chunked upload to `/{page}/videos`, up to 4 hours / 10 GB, scheduled as an
  unpublished video with its publish time); a clip for some platforms only; a post that waits for another, gets its
  YouTube link and goes out at least 15 minutes after it.
- `cleanup --all` keeps the posting texts (`final/post.json`, `post-texts.json`).
- Tests: 4 new (the description with chapters and credits, YouTube's rules, the post kit, no upload video yet).
  PostKaro: 6 new.

## 0.12.1 (2026-11-26): nothing lost by Resolve first
The owner asked: does not saving a video make EditKaro's editing any weaker? Checked: no deciding step (takes, cut,
B-roll, polish, storyboard, look) ever read the saved video; only the review studio plays one, and it still makes its
own. Two things the saved video carried were not reaching the final video, and now do:
- **The jump zoom** (every other piece 8 % closer, the owner's preference) was drawn only into clean.mp4; the Resolve
  timeline had plain jump cuts. It is now set in the Inspector of those clips (centred where render centres it), on an
  edit without Phase 4's zooms. Way back: settings `"jump_zoom_resolve": false`.
- **The checks of the finished file** (loudness, peaks, black picture: qa ran them on clean.mp4) now run on the video
  you upload (`final`): a black stretch is listed unless it is a planned dip to black (a clip missing in Resolve shows
  black).
- Still drawn only by EditKaro's own renderer (a saved video): the pop-ups' fade-and-slide (Resolve: still pictures),
  dips to black (Resolve: by hand, at the green markers) and burned-in captions on vertical videos (Resolve: import
  `resolve/captions.srt`). Listed in docs/future-enhancements.md.
- Tests: 173 (1 new).

## 0.12.0 (2026-11-26): your export, the video to upload, and the clean-up
- **`python run.py final <project>`**: finds your export from Resolve (the folder the button set, then Videos,
  Desktop, Downloads and your home folder: a video newer than the handoff with the project's or a timeline's name, or
  about the edit's length), leaves a file Resolve is still writing alone (its size still growing, or unreadable), and
  makes **`final/<project>-upload.mp4`**: an MP4 export that is already right is used as it is; another loudness gets
  its sound evened to -14 LUFS (peaks at most -1 dBTP; the picture copied); a big export from the free Resolve on
  Linux gets H.264 at YouTube's recommended upload rates (the NVIDIA encoder when it works; a closed GOP of half the
  frame rate) and AAC sound. The result is checked (length, loudness, peaks). It stops when the disk lacks the room.
- **`final --look`**: a quiet check Claude runs at the start of every session and when you say "done" / "exported":
  which projects handed to Resolve have an export ready (or one still being written, or one found outside the final
  folder). There is no watcher (the owner's choice: an edit may be exported days later); EditKaro can't see inside
  Resolve, so it looks for the file.
- **`python run.py cleanup <project>`** lists what each choice deletes and keeps, with sizes; nothing is deleted
  without `--yes`, which Claude adds only after the owner's yes. **"Keep the edit"** (the suggested one, settings
  `"cleanup": "keep_edit"`) deletes the edit copies, saved videos, the check sound, listening tests, left-over work
  folders, your Resolve export once the upload video was made from it, and the B-roll downloads only this video uses
  (shared ones stay; the library forgets the deleted ones); the plan files stay, so the edit can be built again.
  **"All"** keeps only the final video, `credits.md` and `project.json`. Never touched: your recordings, an export
  `final` hasn't checked yet, anything outside the project and the B-roll library (a linked `resolve/media` loses
  only its link). On the Ramayana project "keep the edit" would free 25 GB.
- **`docs/user-guide.md` is now "the best way to use EditKaro"** (the owner asked for a guide like ClipKaro's and
  PostKaro's): the flow in one look, what to say ("save the video", "done", "clean up, keep the edit", "delete the
  whole project"), the save points in Resolve, the export, and keeping the disk and memory safe.
- Tests: 7 new (the upload MP4 from a Linux-style export, an MP4 used as it is, a half-written file, an export found
  by name elsewhere, both clean-ups, the never-delete rules). 169 fast, 172 with the start-to-end runs.

## 0.11.0 (2026-11-26): Resolve first
The owner's direction: DaVinci Resolve is where an edit is checked, finished and exported; a video file made before
that (with purple cards still in it) is no use, and it fills the disk.
- **No video file unless you ask** (settings `"save_video": "when_asked"`): an edit ends in Resolve, not in clean.mp4 /
  preview.mp4. "Save the video", "render it", "mp4 de do", "I want to watch it here" (or no Resolve installed) make one
  with `render` as before. Way back: `"save_video": "always"`. On the owner's 4:44 4K edit that saves 5.2 GB and the
  longest step, the one that ran the laptop out of memory twice.
- The checks work without a video: `qa` checks the joins (clicks, one take louder than the next, `--listen`'s second
  hearing) on the edit's sound (`check/edit-sound.wav`, the voice as Resolve plays it, cleaned where it was noisy;
  about 6 MB a minute); loudness and peaks are checked on your export (0.12.0). `look` takes its pictures from your
  recording at the edit's times. `export --make-copies` cleans a noisy voice first (render did that before).
- **`python run.py resolve <project>`** puts the edit into the EditKaro button, starts Resolve (on Linux through your
  desktop launcher, so it starts on the NVIDIA card as yours does; `--no-launch`) and lists what is left for you: each
  purple card with its time, length and what goes there, the yellow markers, dips to add by hand. A full edit waits for
  its approved storyboard (as render did; `--anyway`). Without Resolve it says where to get it.
- **The button** (Workspace > Scripts > EditKaro):
  - makes a project named after the video (the one you had open is saved and left alone); a later click opens it
    again, adds "(2)" timelines and imports nothing twice (a second import of the same file may fail in Resolve);
  - builds **"v0 EditKaro - don't touch"** (the edit as EditKaro made it) and opens the copy **"v1 my edit"** (the
    owner's "commit" idea: duplicate your timeline before a big change);
  - sets the **Deliver page**: folder `output/<project>/final/` (settings `final_folder`), name `<project>-final`, and
    the format: an MP4 (H.264) where that Resolve makes one; the free Resolve on Linux makes none (its Quick Export
    offered only ProRes 422 HQ: about 50 GB for the owner's 4:44 4K 60 fps edit, with 17 GiB free), so the best big
    format that fits on the disk with the MP4 made from it (ProRes 422 LT, DNxHR SQ, DNxHR LB, ProRes 422 Proxy), with a
    warning when nothing fits; the Console lists everything that Resolve can save.
- `install.py` checks that Resolve is installed (else: the download page; Linux's sudo steps in docs/resolve.md) and
  puts the button in.
- Tests: the button (Python and Lua, in Resolve's own LuaJIT) against a stand-in Resolve with projects, folders that
  remember their clips, timeline copies and the Deliver page's choices (with and without MP4); the Deliver choice by
  free space; the handoff; the start-to-end run without a saved video. 162 fast, 165 with the start-to-end runs (9 new).

## 0.10.2 (2026-11-26): the one-click build in Lua, on every page
- The owner's free DaVinci Resolve 21.2 (Linux) listed **no Python scripts** in Workspace > Scripts (a Lua test script
  showed, a Python one didn't), so the one-click build is now **Lua** (`editkaro/resolve_build.lua`), which every
  Resolve runs. `export` writes the plan as `resolve/edit.setting` too (one Lua table; inside Resolve a script has no
  `io` and maybe no `dofile`, so it reads and writes with Resolve's own `bmd.readfile` / `bmd.writefile`; a first
  version used `io` and stopped at once). The owner's Resolve let scripts read and write **no** file at all (no
  `io`, and `bmd.readfile` / `bmd.writefile` gave nothing either), so `export` writes the latest plan **inside** the
  installed script, which needs no file; the log file is written only where Resolve allows it (not on the owner's
  laptop): the Console always shows every step, its first line what the script can see. The script goes into the
  **Utility** scripts folder, listed on every page (before: Edit, listed only on the Edit page). The Python copy older
  exports put in Edit is removed. Restart Resolve once after the first export (it looks for scripts when it starts).
- Tested with Resolve's own LuaJIT (fuscript) against a stand-in Resolve, without `io` and `dofile` as inside Resolve:
  every clip, marker and setting the same as the Python version, also when Resolve doesn't count a clip's end frame.
- `docs/resolve.md` (When something goes wrong): "The EditKaro script isn't in the menu, or nothing happens when you
  click it", what was found and a checklist for Linux, Windows and Mac; `docs/research.md` 15, the technical record.
- Tests: 153 fast, 156 with the start-to-end runs (1 new).

## 0.10.1 (2026-11-25): the preview of a long 4K edit no longer runs out of memory
- `preview.mp4` was drawn in passes of 12 overlays, each over the whole video: the owner's 4K 60 fps edit (24 B-roll,
  7 cards, 11 pop-ups, a dip) ran the 14 GB laptop out of memory. It is now made in stretches of about 30 s, cut only
  where no overlay is on screen, at most 4 overlays starting in each, then joined; the video is encoded once instead
  of once per 12 overlays. Each overlay cost about 1 GB at 4K: a pop-up (a 4K frame of mostly nothing, 60 times a
  second) is now cut to the box its letters fill, and a purple card is one picture, held. Measured on the owner's
  edit: the heaviest stretch 9.5 GB -> 5.0 GB, the pictures the same.
- **The picture ran one frame ahead of the sound** (17 ms at 60 fps; 40 ms at 25 fps): a phone stamps its frames a
  hair early (frame 120 at 1.9998 s) and render seeked to exactly 2.0, skipping that frame. It now seeks a quarter
  frame early. Found by `qa --listen`'s sync check on the owner's video.
- **Two B-roll clips that meet overlapped by one frame** (each length rounded on its own): a clip's end frame now
  comes from its end time.
- `qa` counts the purple card clips in the Resolve files (it reported them as missing clips).
- **Edit copies use 4 threads:** a 4K 60 fps copy with all 12 held 4.3 GB of pictures and ran the laptop out of
  memory; with 4 it needs 1.9 GB and is just as fast.
- Tests: 152 fast, 155 with the start-to-end runs (3 new).

## 0.10.0 (2026-11-25): voice cleanup
- **A noisy recording's voice is cleaned** (`python run.py voice <project>`; `render` does it by itself): each recording
  file is measured (your voice against the background between your words); below 15 dB it counts as noisy and is
  cleaned with **DPDFNet-8 48 kHz** (Ceva, Apache-2.0, 15 MB, downloaded the first time), the model the owner chose by
  ear in a blind test against DeepFilterNet3 and MossFormer2 (docs/research.md, 14). The clipped peaks are repaired
  first; the cleaned voice is set back to your own loudness; render, the preview and the Resolve edit copies use it
  (`voice/part-NN.wav`, with a limiter in the 16-bit copies); a clean recording is left alone; the recording itself is
  never changed. The owner's theatre recording: voice 6 dB above the crowd -> 35 dB, as loud as before; his room at
  home untouched. Settings `voice_clean` (auto / always / off: the way back), `voice_clean_below_db`,
  `voice_clean_limit_db` (keep some background). Run with onnxruntime and numpy (no new library; the same steps as
  Ceva's package, matching its output to 77 dB below the signal).
- Edit copies made before a voice was cleaned are made again (they carried the noisy sound).
- Tests: 149 fast (5 new).

## 0.9.3 (2026-11-25): purple cards in Resolve, anchors on the kept take
- **A purple card clip on V2 in Resolve** wherever a picture is still needed (the owner's wish): at the purple marker,
  exactly as long as the slot, covering what the real clip should cover (the whole frame; a vertical video's band
  away from the face; a GIF slot's small box), saying what to add. Drop the clip on V2 over it. Full-frame PNGs in
  `resolve/placeholders/` (like the pop-ups: no moving or scaling in Resolve); the preview keeps drawing its own cards.
  `"resolve_placeholders": false` is the way back (markers only).
- **Zooms, pop-ups, sounds and B-roll anchor on the take that stays.** A line that holds the words twice (a stumble
  "make- makes", or two takes of one sentence where the first was cut) anchored on the first match, found it cut out,
  and dropped the item without a word (the owner's first video lost a punch-in and a name card). The kept words are
  searched first; an anchor stays when its first and last words do; `polish --check` now says when an anchor's
  words were cut ("... skipped (anchor it on words that stay)").
- `export --estimate` crashed on a polished project (the pop-ups and the logo are pictures, with no length): the
  recording's length now counts only your recordings.
- Tests: 144 fast (3 new).

## 0.9.2 (2026-11-25): B-roll from unofficial and fan sources when nothing official shows it (the owner's rule)
- **Official first; then anything suitable.** When no official source shows a moment, an unofficial upload of the real
  footage, or fan art, a fan edit or a fan video (a character only teased, a cameo of a film not out yet) is used:
  the search no longer drops fan material, and the judges no longer refuse a clip only for not being official (they
  say "fan art" / "unofficial upload" in their reason; `credits.md` marks it "fan-made, not official"). Other
  creators' reviews and reactions are still never used. `"broll_fan_material": false` is the way back.
- **Hindi-letter titles count:** a video titled "रामायण कथा - जटायु ..." names Ramayan and Jatayu (compared by sound,
  as takes compares words). Before, Tilak's real 1987 Ramayan scenes were thrown away unseen.
- **Tilak** (Ramanand Sagar's channel, the 1987 Ramayan) is on the official channels list.
- Tests: 141 fast (1 new, 1 extended).

## 0.9.1 (2026-11-25): fixes from the owner's first own video (two recordings joined into one review)
- **A word that ends right where a cut begins** (at 60 fps the cut snaps 1.7 ms inside the word) had no clean time:
  `storyboard --choices` and `broll --plan` crashed, and, quietly, the word was left out of the captions and of the
  speech that music and sounds duck under. One helper (`word_span`) now gives every kept word its clean times,
  measured 10 ms inside the word, as the "is this word kept" check always did; captions, the planners' inputs, the
  anchors, the ducking and the B-roll ends all use it.
- Tests: 140 fast, 143 with the start-to-end runs (1 new).

## 0.9.0 (2026-11-25): vertical videos, looking at the footage, built-in sounds, the most-viewed videos
- **Vertical videos (9:16):** pop-ups high up and centred inside the area Shorts and Reels leave clear (about x 90-930,
  y 200-1560 on 1080 x 1920); a landscape B-roll clip becomes a full-width band in the half away from your face, so
  your face stays on screen (`"vertical_broll": "full"` is the way back), in the preview, the storyboard's stills and
  Resolve (the one-click script fits it to the width and moves it); captions burned in by default; tall storyboard
  stills; the playbook's new "Vertical videos" rules, which the planners are told to follow for a vertical video.
- **`look <project>`:** contact sheets of the clean video (a picture every 10 s, 30 to a sheet, with the words said at
  each) for the kinds of video where the picture decides (vlog, tutorial, gaming, documentary, explainer); the B-roll
  and polish inputs point Claude at them.
- **HDR noticed at ingest** (HLG, HDR10/HDR10+, from the file's colour transfer), with what to do; resolve.md "HDR and
  Log video".
- **Built-in sound effects** made with numpy (two whooshes, a ding, a boom, a boing, a sparkle, a wah-wah, a riser, a
  ka-ching, a soft chord, a low hit), used only when no sounds folder has files (`"builtin_sounds": false` turns them
  off); your own always win.
- **`style <niche> --list --best`:** the style card from each channel's most-viewed long videos (of its latest 60, with
  their views and how many times the channel's middle video that is) instead of the latest; `--list` alone goes back;
  the card says which.
- Tests: 139 fast, 142 with the start-to-end runs (4 new fast ones and a vertical start-to-end test).

## 0.8.0 (2026-11-25): checking the finished file, captions, moving pop-ups
- **`qa --listen`:** every join heard again by the speech model (2 s each side, all joins in one file) and compared
  with the transcript by timing, not spelling: a word next to a cut that nothing heard covers, or a word heard right at
  a cut that the transcript doesn't have there, is a place to listen (at most 12 listed). **Picture and sound in
  sync:** pieces spread over the video matched against the recording (sound by cross-correlation; picture against
  the recording's frames, zoomed as the render zoomed); more than a frame off is a FAIL. Results stay in `qa` until
  clean.mp4 changes. Tried on the trial: sync exact; 9 of 49 joins listed, most of them words the first transcript
  missed.
- **Every `qa`:** the voice's level where one take meets the next (the median of its voiced moments 1.5 s each side);
  a jump of 6 dB or more is listed. Only joins where a retake, restart, stumble or cue was removed (a shortened pause
  is the same take; another person's voice is no problem).
- **Captions:** `clean.srt`, `preview.srt` (the cold open first) and `resolve/captions.srt` on every render and
  export; at most 2 lines of 42 letters, 1-6 s, broken at pauses, sentence ends and commas. **Burned in** with
  `render --captions` (or settings `"burn_captions"`; by default vertical videos only), in EditKaro's fonts.
- **Pop-ups move in the preview:** a 0.25 s fade in with a small slide up, a 0.15 s fade out (`"text_motion": false`
  for still ones; Resolve keeps them still). Resolve's own animated titles wait for a test inside Resolve.
- `render` now removes an old `preview.mp4` that no longer matches the edit (after a re-cut without polish).
- Tests: 9 new (captions, burning in, the motion, level jumps, joins heard by a stand-in, the sync lag).

## 0.7.0 (2026-11-25): the storyboard before rendering
- **Directions and openings** (`storyboard <project> --choices`, `--check`, `--pick D1 O2`): for a full edit, Claude
  offers three directions (how the edit feels: pace, punch-ins, pop-ups, sounds, music, B-roll) and three openings
  (as recorded; start on a stronger line, the warm-up cut; or a **cold open**, a strong line from later played first),
  from a small input (the start, the liveliest lines by loudness, laughter and questions, the end). You pick; the
  direction goes into project.json and the B-roll and polish plans follow it before the style card's amounts; the
  opening goes into cut.json.
- **The cold open** is kept out of timeline.json's tracks (every clean time stays the plain cut's): `preview.mp4` gets
  that stretch of itself first (with a short dip), the Resolve files a copy of the timeline with every track's items
  in that stretch in front (`timeline.with_cold_open`); `clean.mp4` stays the plain cut; the studio's copy skips it;
  `qa` counts it.
- **The storyboard** (`storyboard <project>`): every beat (a section, B-roll, punch-in, pop-up, sound, missing
  picture, dip, the outro; events within 1 s are one beat) as a card on `storyboard/storyboard.html`, with a still
  drawn from the raw video with the zoom, the B-roll (full or in its box), the purple card, the text and the logo on
  it (Pillow, no render: 33 beats in about 10 s), the words and what happens; `storyboard.txt` for Claude. You answer
  "approved" or by beat number.
- **Render waits for the approval** of exactly this edit when it has B-roll or finishing touches (`--approve`; any
  later change asks for a new storyboard). The way back: `render --anyway` ("just render it") or settings
  `"storyboard": false`. The studio's own renders don't wait (you are reviewing there).
- The `storyboard` skill; the edit-video, broll and polish skills point to it; the B-roll and polish "next" hints too.
- Tests: 7 new fast tests (the cold open in front, the opening in the cut, the choices' rules, the pick, beats, a
  drawn still, the gate) and the start-to-end test now goes through the storyboard and a cold open.

## 0.6.0 (2026-11-25): good ideas from an AI-editing guide, built EditKaro's way
The first five of the guide's ideas the owner said yes to ([docs/ideas-from-ai-editor-guide.md](docs/ideas-from-ai-editor-guide.md)),
with no new libraries.

- **Sound effects never swallow a word.** An effect's loudest point now lands 0.15 s *before* the word (it was on
  it); its level is set by loudness as the ear hears it (whooshes 11 dB under your voice, sad and fear sounds 8 dB,
  the rest 6 dB, never above -3 dBFS), not by its peak; where it overlaps your speech it is turned down 6 dB, built
  into its file.
- **Final loudness in one step:** measured once, one fixed gain, a limiter, measured again (up to 4 tries), instead
  of a filter that kept changing the volume as it went. Your voice keeps its natural ups and downs. The clean cut's
  voice gets a 70 Hz low cut and a light compressor first.
- **Your own files, placed by themselves:** `output/<project>/mine/`. A file named after a marker (`P8.mp4`,
  `P8.jpg`, `G3.gif`) fills it with no search or judge; other files (`01-website.mp4`, `02-dashboard.png`) are offered
  to the B-roll planner, which puts each where your words talk about it (`"mine"`, `"mine_from"` on a plan item).
  GIFs become mp4 copies; `credits.md` says "your own file"; the shared asset library is left alone.
- **Edit instructions you say while recording:** "yahan zoom karo", "Cursor ki website yahan dikhana", "screen pe
  likh dena", "isko hata dena", "put a text here" ... (`data/edit_cues.txt`, Hindi, Hinglish, English; add your own).
  `takes` lists each as an INSTRUCTION group; Claude decides whether it was for the editor (then it is cut out and
  passed on: `show` to the B-roll planner, zoom / text / sound / music to polish) or for the viewer (it stays).
- **`todo.md`:** says once how to fill a purple marker with your own file, and for a thing or a place (never a real
  film or person, never a screenshot) gives a ready prompt for an AI video tool of your choice.
- **Your brand font** on the pop-ups: a `.ttf` / `.otf` in the brand folder's `fonts/` (a Bold one first), or
  settings `brand_font`. Hindi text keeps Poppins when your font has no Hindi letters (checked letter by letter).
- **Fixed:** `broll --place` after polish dropped the pop-ups' and the logo's pictures from the timeline, so `export`
  and `qa` failed until `polish --build` ran again. Now it keeps them and says to run `polish --build`.
- **Fixed:** after `broll --place`, export forgot the B-roll's edit copies (the files were still there) and pointed
  the whole timeline back at the originals; now it finds them again. Copies of B-roll pieces are named with their
  source too (two trailers can each have a "piece-66.3-71.4"), so old copies are made once more under the new name.
- **Docs:** [requirements.md](docs/requirements.md) (what computer you need, measured times),
  [future-enhancements.md](docs/future-enhancements.md) (avatar videos and voice cloning, made B-roll and music, voice
  cleanup, fixing bad picture ... each with how we could do it), the next versions in [roadmap.md](docs/roadmap.md).
- Tests: 119 fast tests (12 new: edit copies found again, effects by loudness and ducking, the one-gain loudness, your files winning, the
  generation prompt's limits, instructions found and passed on, the brand font).

## 0.5.1 (2026-11-24): editing knowledge for any kind of video
- `docs/knowledge/`: research on cutting and pacing, each kind of video, fixing picture and sound (rules with numbers,
  sources and how sure each is), from web pages and the English subtitles of YouTube tutorials.
- `data/editing-playbook.md`: the short rules every decision follows (universal rules, then talking head, review,
  vlog, tutorial, explainer, podcast, gaming, documentary, short story).
- project.json `"genre"`: the kind of video, decided at the start; the planners' inputs say which playbook section to
  follow; the movie-review style card applies only to reviews and talking heads (projects with no kind set: as before).
- The skills and the B-roll planner read the playbook; tests for the kind of video and the playbook's sections.

## 0.5.0 (2026-11-24): Phase 5, the review studio
Every phase is built. Next: the first stable release, once you have tested everything with your own recording.

- **studio** (`python run.py studio <project>`): a page on this laptop only (127.0.0.1, a key per start, the Host and
  Origin checks and the cookie copied from PostKaro) with every decision of an edit: removals and retakes, B-roll (and
  what's still missing), GIF slots, sounds, punch-ins, text, music, transitions. Play each one; **Approve**, **Swap**
  (another take, another candidate clip, another sound or mood, another GIF emotion), **Remove**, **Restore**, edit a
  pop-up's text, trim a B-roll; mark a stretch and remove it ("said only once" asks first); wish for a B-roll at a line.
  A thumbnail strip with coloured marks; filters; keys (Space, A, S, R, J, K).
- **Apply** checks that no file changed meanwhile, keeps the files as they were (history), writes your changes into
  cut.json / plan.json / polish.json / broll/owner-picks.json, records each correction with its context, and builds the
  video again in the background (only the steps needed; a 540p preview; one job at a time). A failed step takes the
  change back by itself. **Undo** and **Full render** are one click.
- **Learning:** `studio <project> --corrections` (one line each, for Claude), the `studio` skill's learning round (rules
  only from patterns or your "always", each with its evidence and your yes), `studio --rules --add / --retire`;
  `rules.md` is read by the take decisions, the B-roll planner and the polish plan (active rules only).
- **Blind A/B tests** (`--abtest <name> --a key=value --b key=value`): both versions built (540p), about 5 excerpts where
  they differ most, judged on the page; which was which shows only at the end.
- **Shorts:** `--shorts` writes shorts-hints.md and prints the command for ClipKaro, quoted for your system.
- B-roll: your choices (broll/owner-picks.json) stay over the judges' answers; an item you removed stays out; words
  brought back with `keep` bring their B-roll item back (it stayed dropped before). Polish: a sound file you chose is
  used; each punch-in remembers its plan entry.
- New packages: starlette, uvicorn (httpx for the tests), the same as PostKaro.
- Not built yet: YouTube retention (waits for PostKaro), dragging B-roll edges on the strip, keeping a pause from the page.
- Tests: 105 fast tests (15 new for the studio: safety, Range, the decision list, every kind of change, conflicts,
  "said only once", undo, jobs, rules, A/B, the hand-off) and the start-to-end test, now through the studio.

## 0.4.0 (2026-11-24): Phase 4, polish
The finishing touches, as much as your style card shows, and a one-click build in DaVinci Resolve.

- **polish** (`python run.py polish <project>`): the input for Claude (one line per sentence, the card, the moods that
  have files); `--check`; `--build` lays it all on the timeline with no Claude:
  - **punch-ins** on the words Claude marks: cut in on the word, held to the sentence's end (1-5 s), at the card's
    zoom (at most 120 % on 1080p, 150 % on 4K), centred on your face (YuNet), never under full-screen B-roll; the
    jump-cut zoom between them;
  - **text pop-ups** (V3): frame-sized see-through pictures, Montserrat / Poppins (Hindi letters), lower left (right
    when your face is there), the card's length;
  - **the logo** (V4): 70 % visible, a plain background made see-through (ClipKaro's brand kit);
  - **sound effects** (A3): from your sounds folder by mood, loudest point on the word, ClipKaro's levels, at most
    2.5 s, never two within 0.5 s, never the same file twice in a row; whooshes on B-roll entries as often as the card;
  - **music** (A2): your tracks by section mood, crossfaded, at the card's level, ducked under your voice (ClipKaro's
    sidechain), as one file; the ducking measured while building;
  - still pictures moving slowly (when the card's channels do it), side pictures in a box beside your face, dips to
    black (green "do this by hand" markers in Resolve), your outro after the last frame;
  - `style-check.txt`: the edit against the card, with suggestions (targets measured on too few videos skipped).
- Sounds, music and the logo come from settings.json `sounds_folder` / `music_folder` / `brand_folder`, else
  EditKaro's own folders, else ClipKaro's next to it.
- **render**: clean.mp4 gets the punch-ins; preview.mp4 everything, with the sound mix at -14 LUFS.
- **export**: V1 cut where zooms start and end (Basic Motion in timeline.xml), V3, V4, A2, A3 and the outro in both
  files; `resolve/edit.json` and **the one-click script**, copied into Resolve's Scripts folder (Workspace > Scripts >
  EditKaro): every track, the zooms and side pictures set in the Inspector, every marker with its length.
- **qa**: the preview's loudness and peak, the ducking (at least 6 dB), no sound effect louder than your voice, the
  polish files, the one-click plan; clip counts per track; the outro's length.
- The `polish` skill; fonts (Montserrat, Poppins; SIL Open Font Licence) in `assets/fonts/`; `EDITKARO_SETTINGS` (an
  extra settings file, for tests).
- Not built yet: split screens, the pop animation on text, voice cleanup (optional; research.md, section 12).
- Tests: 89 fast tests (17 new: zooms, text and Hindi, the logo, sound placement, ducking, still motion, the Resolve
  files, the one-click script against a stand-in for Resolve) and the start-to-end test, now through polish.

## 0.3.0 (2026-11-24): Phase 3, B-roll
When you name a film, a person or a place, the viewer sees it: on track V2 of the Resolve timeline, never guessed.

- **broll** (`python run.py broll <project>`): `--plan` checks where your face could be covered (turned away, out of
  frame, blurred; YuNet landmarks at 4 frames a second) and writes the planner's input; `--check` checks the plan's
  words against the clean cut; the search finds official trailers, teasers and licensed scenes on YouTube (other
  creators' reviews and reactions skipped; a result must name the film, and no other year), Wikimedia Commons
  pictures (a person's need the full name), TMDB stills and Pexels / Pixabay stock video with your free keys, and your
  meme folder; each source's frames are fingerprinted once (SigLIP 2) into the asset library, shared by all projects,
  and the best moments found; contact sheets for the judge. `--again [P6,P8]` searches again. `--place` lays the
  chosen pieces on V2 at full quality (only the piece plus 2 s handles is downloaded): the end in a gap between
  words, jump cuts covered, at least 1 s, no glimpse of your face under 0.8 s, films named in a row as a quick
  montage. Purple markers and `todo.md` (with the reason) for what wasn't found, blue markers for GIF slots, the
  judge's unsure picks in `resolve/candidates.otio`, `credits.md` with the text for your video description.
  `--library [--clean]` for the asset library.
- **The `editkaro-broll-planner` helper** reads one line per sentence and plans every item (what the viewer should
  see, when, how long, what else is acceptable); **the `editkaro-asset-judge` helper** looks at the contact sheets
  and picks, or says no (`null`: the wrong film or person) or not sure (`"sure": false`).
- **render** also makes `preview.mp4`: the B-roll laid over the clean cut, a card where something is still missing.
- **export** puts V2 in the .otio and .xml, gives markers their length, and writes `candidates.otio`; **qa** checks the
  B-roll (files, overlaps, to-do list, credits) and counts V1 and V2 clips apart.
- The `broll` skill; `data/official_channels.txt` (studios, streaming services, Indian labels, licensed clip
  channels; add your own).
- Tried on a public 5:37 Hinglish conversation (25 items): 12 placed, all from the right film or person; 5 likely
  matches wait in candidates.otio; 8 not found, each with its reason. The judges use about 6k tokens per item.
- Not built yet: inserts (a film clip with its own sound between two of your lines) and "eyes closed" in the face
  check.
- Tests: 72 fast tests and the two start-to-end tests.

## 0.2.0 (2026-11-24): Phase 2, the style card
EditKaro measures how the channels you like edit their videos, so later phases edit yours that way.

- **style** (`python run.py style <niche>`): reference channels you confirmed (`--add`), their latest long videos
  (`--list`, no Shorts or live streams), small 480p downloads one at a time, then per video: the words (the same
  speech models as Phase 1, in their own process so the graphics card is freed), every cut (PySceneDetect's
  adaptive detector), three frames per shot, the faces and which face is the host (YuNet + SFace fingerprints:
  the person seen across the whole video), still picture or moving footage (the picture compared once its zoom
  and pan are taken out), a first sort of each other shot (SigLIP 2 base in ONNX, no PyTorch), text on screen
  (RapidOCR, English), slow zooms and punch-ins, and the sound: music under the voice and its level (YAMNet).
  Sound effects under a voice can't be heard by YAMNet (tested), so with `"separate_voice": true` the voice is
  split off first (Demucs in ONNX) and effects are found in the rest; it needs about 9 GB of free memory, so it is
  off by default and the card then says effects weren't measured. Claude's packet: one short line per shot plus contact sheets (30 shots each; sure host shots counted,
  not shown).
- **The `editkaro-style-analyst` helper** (one per video) corrects the first sort, names the word that started
  each B-roll, the intro's end, and the habits it sees (`labels.json`).
- **The card** (`--card`): every number as a target and a range (each channel counting equally), per channel
  too, in `style.json` and in plain words in `style.md`; the downloaded videos are deleted; `--override` (your
  change, with your reason, the measured value kept), `--confirm`, `--show`, `--redo`.
- The `style-card` skill; `docs/test.md` (what you test before the first stable release, marked Claude tested /
  quick look / you must test).
- New packages: opencv-python, scenedetect, Pillow, tokenizers, demucs-onnx, rapidocr (installed without its own
  copy of OpenCV). The models (about 750 MB) download on first use.
- Tests: 58 fast tests and two start-to-end tests (Phase 1's tiny video; Phase 2's drawn "channel videos").

## 0.1.0 (2026-11-17): Phase 1, the clean cut
The first version: a raw talking-head recording in, a clean first cut and a DaVinci Resolve timeline out.

- **ingest**: one or several files in recording order (one continuous "recording time"); variable
  frame rate check; a separate microphone track used for the words; 16 kHz sound for transcription.
- **transcribe**: copied from ClipKaro (Hinglish model on NVIDIA, large-v3-turbo otherwise; long audio
  in pieces; repairs); stutters kept (up to 5 repeats); every word knows its file; Hindi, Hinglish and
  English only; an optional "verbatim" prompt (off until measured). Sound events with YAMNet: claps,
  coughs, laughter, noises, music.
- **takes**: retakes (also whole passages said again), restarts, stutters, cut-off words, retake cues
  (`data/retake_cues.txt`, extendable), claps, unclear mumbles, setup chatter at the ends; words
  compared by sound across Devanagari and Roman spellings; facts per take (complete, louder, cue,
  cough); a hint per group; long lists split into parts for helper agents.
- **cut**: checks Claude's cut.json (every group decided, no contradictions, the "said once"
  protection) and builds the clean timeline: whole words, 0.25 s / 0.15 s of air at cuts, pauses over
  0.6 s shortened, um/uh cut, dead air at the ends, every edge on the frame grid, sound fades at every
  join, coloured markers, numbered removals; `review.md`.
- **render**: clean.mp4 at the recording's size and frame rate, -14 LUFS, frame-exact in chunks
  (memory stays small), optional jump zoom (on: the owner's choice).
- **export**: timeline.otio (markers with colours and notes, file:/// paths), timeline.xml (FCP 7,
  written directly), removed.otio, edit copies for Resolve on Linux (DNxHR SQ by default; six formats;
  size measured and shown first; kept-parts-only option).
- **keep / remove**, **qa** (cut words, clicks, lengths, loudness, black frames, the Resolve files),
  **find**, **fixword**, **gpu**, **test** (47 fast tests + a start-to-end test).
- The `edit-video` skill, its decision rules, and the `editkaro-take-decider` helper agent.
- Docs for all five phases.
