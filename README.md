<p align="center">
  <img src="docs/media/mascot.png" alt="EditKaro mascot: a cheerful clapperboard in yellow sneakers, scissors in one hand, pulling a tangled film strip with red crosses out straight and clean to a green check mark, a play button, a picture card, a magnifying glass and a sparkle around it" width="260">
</p>

<h1 align="center">EditKaro ✂️</h1>

<p align="center"><b>Your raw recording in, a finished edit out.</b><br>
Record one long take, mistakes and all. EditKaro cuts the retakes, finds the B-roll, adds the words, graphics, effects
and sounds, and hands you the edit in DaVinci Resolve.</p>

<p align="center">
  <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/version-2.5.0-orange.svg" alt="Version 2.5.0"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT"></a>
  <a href="docs/installation.md"><img src="https://img.shields.io/badge/python-3.10--3.13-blue.svg" alt="Python 3.10 to 3.13"></a>
  <a href="docs/installation.md"><img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg" alt="Windows, macOS and Linux"></a>
  <a href="docs/resolve.md"><img src="https://img.shields.io/badge/finish%20in-DaVinci%20Resolve-8a2be2.svg" alt="You finish in DaVinci Resolve"></a>
</p>

<p align="center">
  <a href="#-what-it-can-edit">What it can edit</a> · <a href="#see-it-work">See it work</a> · <a href="#-every-feature-in-one-list">Every feature</a> ·
  <a href="#get-started">Get started</a> · <a href="#-how-big-it-is-and-what-computer-it-needs">What computer it needs</a>
</p>

https://github.com/user-attachments/assets/24fda394-5a46-42ce-b43a-f22595ef98af

<p align="center"><b>▶️ EditKaro in 2 min 24 s: press play, with sound</b> (in Hinglish; no player here? <a href="docs/media/demo.mp4">the video as a file</a>)<br>
<sub>Real moments from the owner's own videos. The voice is a computer copy of his own, made with his permission, and EditKaro put the video together.</sub></p>

<p align="center">
  <img src="docs/media/hero.gif" width="800" alt="Before and after, six moments one after another. Left: the owner's raw recording, a man in a red Spider-Man t-shirt talking in a busy room. Right: the finished video at the same moments: Kate Bishop drawing her bow on a bridge, big green words behind his head, hearts when he makes a heart with his hands, a pile of photos around him, the room behind him blurred, and a like button.">
</p>
<p align="center"><sub>Real output, not mock-ups: the owner's raw recording on the left, his finished video on the right, at the same moments.</sub></p>

<p align="center"><b>▶️ <a href="https://youtu.be/uxtYpiOfihA">Watch a whole video edited with EditKaro</a></b><br>
<sub>A film review on the owner's own channel, in Hinglish: 24 minutes recorded, this 16-minute video out.</sub></p>

*"Edit karo" is Hinglish for "edit it".* Made for creators who talk to the camera, in Hindi, Hinglish or English.

```
you:  edit the whole video: C:\Users\me\Videos\ramayana raw.mp4
      → cuts the retakes → looks at you line by line → a short plan            (your yes)
      → the storyboard before B-roll: every beat, before anything is searched  (your yes)
      → finds the clips → the finishing touches → the critic checks it
      → the final storyboard                                                   (your yes)
      → DaVinci Resolve opens with your edit, one click away
```
Only the mistakes out? Say `edit this video: <path>` and choose the clean cut.

> 🧪 **No recording ready? Try it in a few minutes:** say `try the sample`. EditKaro's mascot talks for a minute and a half and makes
> mistakes on purpose, and Claude edits it while you watch. No YouTube login, no Resolve needed.

> 🖱️ **No terminal, no code editor?** EditKaro works in the Claude app for Windows, Mac and Linux too, in its **Code** tab:
> [the one-page guide](docs/code-tab.md).
> Want it on paper, or to send to a friend? [The setup guide as a PDF](docs/setup-guide.pdf): 2 pages, from installing to your first edit.

> 🆕 **New in 2.4 and 2.5:** **autopilot**, one word and no questions; videos from your live stream made to laugh at, with memes,
> sounds and music from a library of its own; written jokes drawn as real things; documentaries from your voice alone, with maps; and a page
> where the finished video, its storyboard and boxes for your notes wait for you. [What's new](CHANGELOG.md).

> 💡 **Use it smartly:** [BE-SMART-USER.md](BE-SMART-USER.md) shows how to record so the edit is easy, which request
> fits which video (the clean cut or the full edit), what to type, and how to save your Claude plan, disk and memory.
> **Honest about the cost:** a full edit used 6 to 13 million tokens of a Claude plan and several hours in our own videos, removing the mistakes about 0.8 million:
> [the measured numbers](BE-SMART-USER.md#what-an-edit-really-uses-measured-on-real-videos-december-2026).

## 🎥 What it can edit

| Your video | What EditKaro does with it | Say |
|---|---|---|
| **Film, show or product review, commentary** | the mistakes out, the scene you describe on screen at that line, everyone you name gets a picture, titles and badges | `edit the whole video: <path>` |
| **Explainer** | numbers and names on screen, the real page as proof for the facts you state | the same |
| **Vlog** | the mistakes and dead time out; a moment where you do something without talking stays | the same, or `edit this video: <path>` for the clean cut alone |
| **Gaming, with your webcam** | quiet parts go only when nothing happens in the game; your face gets large when you laugh or scream | `edit the whole video: <path>` |
| **A whole live stream** | all of it is read, the best scenes become one story and a finished video of 10 to 15 minutes, without a question | `edit this stream: <link>` |
| **Tutorial, with your screen** | your screen and you, together in time; private things on the screen blurred | `these two belong together: <camera>, <screen>` |
| **Podcast, a camera for each person** | whoever talks is on screen, both when both laugh | `these two belong together: <camera 1>, <camera 2>` |
| **Vertical video** (Shorts, Reels) | stays vertical: words clear of the apps' buttons, B-roll as a band | record it vertical, then the same words |
| **Documentary** | only your voice, or you in front of the camera: old paintings and photos from museums, maps, dates and places tell the story, every second has a picture | `edit the whole video: <voice.wav>` |

In **Hindi, Hinglish or English**. Reviews were tried on real videos, and live streams most of all: eight finished videos from real streams.
Tutorials, podcasts and documentaries were so far tried on recordings made for the test.

## ✈️ Autopilot: one word, no questions

> `edit this video on autopilot: <path>`

Normally EditKaro asks before it does something big: the plan, the storyboard, the last look. Say **autopilot** and it decides all of that itself, by your preferences and what it learned from you.
You come back to the finished video and one message:
- **where the video is,** and the same edit ready for DaVinci Resolve;
- **what was decided for you,** each with its reason and the words that change it;
- **what to look at before you upload,** with the time in the video;
- **what it is not sure about.** Nothing is hidden.

**Then you watch it and say what should change,** on one page: a player with an editor's keys, a button for every place worth a look, and the whole storyboard with a box under each picture. One button
sends all your notes to Claude, which changes only what you pointed at and shows you the new video.

![The page a finished video ends on: the storyboard with a box under every picture, the video beside it, and one button to send all notes](docs/media/watch-page.jpg)

It skips the questions, never the checks: the critic and every test still run, and the video can't be saved while one is missing. It never deletes, posts, pays or logs in without you.
A live stream goes on autopilot by itself. *"Ask me"* brings the questions back.

*New, and honest about it: autopilot has made whole videos from live streams. For a talking-head recording it is built and tested in its parts, but it hasn't been tried on a real one from start to end yet.*

## See it work

<p align="center">
  <a href="https://youtu.be/uxtYpiOfihA"><img src="https://img.youtube.com/vi/uxtYpiOfihA/maxresdefault.jpg" width="560" alt="The thumbnail of the owner's film review on YouTube: click it to watch the whole video, edited with EditKaro and finished in DaVinci Resolve"></a>
</p>
<p align="center"><b>▶️ The whole video, as his viewers see it</b> (a film review: spoilers!)</p>

The pictures below are **real EditKaro output** from the owner's own videos: his raw recording on the left, his finished video on the right,
playing in step. (The proof cards are from a made-up review; the tutorial and the podcast are drawn, from the demo video.) The GIFs
are silent: the labels say what happens.

### ✂️ The clean cut: the last take stays

<p align="center">
  <img src="docs/media/clean-cut.gif" width="800" alt="Left: the raw recording plays a line said three times: the first take, a fumble, a second take that stops halfway, a pause, then the third take. Under it, each phrase with CUT in red or KEPT in green. Right: the clean cut waits, dimmed with CUT, then goes on with the third take. At the bottom, the whole 11-minute recording with its 55 cuts in red.">
</p>

A line said three times, a fumble in the middle: the last good take stays, the rest goes. In this video: 11 min 48 s
recorded, 55 cuts, a 5 min 52 s finished video.
- **It never loses what you said.** A line said only once is removed only with a written reason; when it isn't
  sure, it keeps the line and asks you to check.
- **It finds retakes the way you make them:** a line said again, a passage said again, a sentence stopped halfway,
  "ki ki ki", "ek baar phir se". It compares words by their sound, so "kya" and "क्या" match. The same thought said again
  in other words is offered too.
- **Story order, when you ask:** talked about topic 1, then 2, then 1 again? Say "put it in story order": you get a short list
  of what would play when, and nothing moves before your yes.
- **"Make it 10 minutes", when you ask:** you get a list of what could go, the least important first, with a tick box at each. Nothing
  leaves before your yes, the full version stays, and when the length would cost you a real point, it says so.
- **Every cut is clean:** between words, never inside one, with a tiny sound fade. Long pauses are shortened, not
  removed. "keep #12" brings any cut back.

### 🎬 B-roll at the right line

<p align="center">
  <img src="docs/media/broll.gif" width="800" alt="Left: the owner talking. Right: his face, then Hailee Steinfeld in a music video with a '#5 Kate Bishop' badge, back to his face with the badge, then Hawkeye drawing his bow on a rooftop with the title 'The Avengers (2012)'.">
</p>

<p align="center">
  <img src="docs/media/film-review.gif" width="800" alt="Left: the owner talking to the camera in his film review. Right: the same moments: full-screen clips of the heroes he names, then his face with a '#1 Thor' badge, then a scene from Thor (2011) with its title.">
</p>

When you describe a scene, that scene. When you name someone, their picture: in a fun list, her most glamorous
moment first, then her films. As long as your words about it, with the film's title on screen only while its clip
plays. Helpers look for footage the way you would: your own links
first, then official videos, fan edits, scene packs and GIFs, from YouTube and beyond (Dailymotion, the Internet
Archive, GIPHY, KLIPY, Tumblr, a GIF on any page). As many clips as your words need, full screen; your face stays for the jokes and what you mean.

### 🔠 Words behind your head

<p align="center">
  <img src="docs/media/words-behind.gif" width="800" alt="Left: the owner talking with his hand raised. Right: the same moment with the video's title in big green letters behind his head; he stays in front of them.">
</p>

Big words in your brand's colours, behind you: the title of a list, a name, the point you are making.

### 🌫️ The background blurred

<p align="center">
  <img src="docs/media/blur.gif" width="800" alt="Left: the raw recording, the shelves, posters and figures behind the owner sharp and busy. Right: the same moment with the room softly blurred, his face, hair and hands still sharp.">
</p>

A busy room goes soft, your face, hair and hands stay sharp. Only when you say yes: once you approve the edit, you see one
moment before and after, and how many minutes it takes. Then only the parts where you are on screen are blurred, never
B-roll, and a scene you name stays sharp ("blur it, but not where I show my room"). Want it for sure? Say "blur the room behind me" with your
request, and you are not asked.

### 🫶 Effects on your hands

<p align="center">
  <img src="docs/media/gestures.gif" width="800" alt="Two moments. First, the owner crosses his fists on his chest: on the right, the picture turns pink, hearts float up and big words appear behind him. Then he makes a heart with his hands: on the right, a heart grows out of his hands.">
</p>

EditKaro watches your hands ten times a second and your face five times: a heart with both hands, fists on your chest,
a thumbs up, a laugh, a big smile. The effect comes out of your hands, at the moment you make the gesture.

### 🖼️ A pile of photos

<p align="center">
  <img src="docs/media/photo-pile.gif" width="800" alt="Left: the owner talking with both hands up. Right: photos of the actresses he names drop one by one around him, like a pile of printed photos, while he stays in the middle.">
</p>

For a list of people: everyone you name drops in around you while you name them, and you stay in the middle.

### 🎯 Moving graphics

<p align="center">
  <img src="docs/media/graphics.gif" width="800" alt="Left: the owner talking. Right: a 'Like karo' button pops up under his face when he asks viewers to like the video; then a clip of the Scarlet Witch with a '#1 Wanda, Scarlet Witch' badge.">
</p>

Twelve kinds, in your colours and font, on their own track in DaVinci Resolve: a like or subscribe button that gets
clicked, a number badge for each pick in your list, name tags, title cards, a topic tag, words behind your head.

### 🎮 A game with your webcam

<p align="center">
  <img src="docs/media/gaming.gif" width="800" alt="A stream of 2 hours 30 minutes as a long bar with its best scenes in yellow; they move together into a 10-minute video. Then the owner's own game with his webcam in a small round picture; at the game over the picture moves to the webcam and his face gets large.">
</p>

**From a whole live stream to a video:** "edit this stream, 10 minutes: https://...". EditKaro reads all of it, puts its best
scenes together as one story and gives you the finished video. Want to choose yourself? "Show me the list first": each scene with a picture, why it is good and a tick box. (Or name a piece: "from 1:02:00 to
1:07:00".) It sees that it is a game and where your webcam sits, and edits it as a gaming video:
- **Your silence is judged with the game.** A fight, a fail or a cutscene stays even when you say nothing. Loading, menus left open, break
  screens and the middle of long empty rides go, with a soft fade in the sound.
- **Your face comes large when you really react.** The picture glides to your webcam on a laugh, jumps on a scream, creeps slowly while you see
  it coming. One to three seconds, at most three times a minute. What the game's characters say meanwhile stays readable. Calm moments stay as they are.
- **The game comes closer** on the thing you point at with your words, and "Attempt 2" shows when you try again after a fail.
- **In DaVinci Resolve every large face is a clip of its own:** move it, make it smaller, or delete it.

<p align="center">
  <img src="docs/media/fun.gif" width="800" alt="Three moments, the owner's live stream on the left, the finished video on the right. He says 'badhiya hai' and flies over a car: the picture freezes in grey with 'Aakhri shabd: badhiya hai' in wide film letters. A cat crosses the street: the picture stops and moves in on it, a yellow tag 'Billi' with an arrow, 'Isko yaad rakhna' above. A jump on a bike over a police car: he hangs in the air with 'Kanoon se upar' in wide film letters.">
</p>

**A video from your stream is made to laugh at.** Not a walkthrough with a few jokes (say *"it's a walkthrough"* when it should be one). EditKaro learned from 32 edited gaming videos what editors put at a fail, a chase,
a long wait or a loss played far too sad, and does it where the moment asks for it:
- **Memes, sounds and music from a library of its own,** each with its source: a clip that answers your words, with *"Chat"* or *"Me"* written on it. Two videos in a row don't get the same ones, and once a week it looks for what is new.
  *On a new computer this library is empty, and it stays empty if you never edit a game. Your first gaming video fills it by itself, beside the edit: a first set of about 150 famous memes, sounds and free pieces of music (about 125 MB, once), and what people laugh about this month. The edit doesn't wait. Your own memes come first: "my memes are in ...". Done with games? "Remove the gaming library".*
- **Jokes that are alive now:** before each stream it looks up what people in India laugh about these weeks, how they use it, and what is already old. One is used only where your moment really fits it, and the storyboard says why.
- **Three ideas for every written joke:** a judge that never met their writer picks one, or none. It remembers which jokes you praised, in your own words.
- **Music that belongs to the moment:** it comes with the chase, stops with it, and goes dead right before the joke.
- **A written joke is drawn as the thing it talks about:** *"Blood group: Chai positive"* is a lab report that gets its stamp, the damage is a bill whose total comes last, the biker who did nothing gets his picture with a
  garland. 29 designs, with a face from the game itself where one belongs, and the sound falls with the stamp.
- **Never over your words,** never before your own reaction. A funny moment that needs nothing gets nothing.

<p align="center">
  <img src="docs/media/drawn-jokes.gif" width="800" alt="Written jokes over the owner's game, his webcam beside them, each drawn as the thing it talks about: a lab report with 'Blood group: Chai positive' and a stamp, breaking news about a biker who did nothing, a driver's card with three stars, a choice that ends in 'Bhaag jao', two messages from Mummy, a bill whose total is '3 maut', 'Mission passed, izzat -100', a search box, an error window 'License: nahi hai', a trophy, and quiet film letters 'Kanoon se upar'.">
</p>

### 🖥️ Two recordings at once: a tutorial or a podcast

<p align="center">
  <img src="docs/media/tutorial.gif" width="49%" alt="A tutorial: a website's form fills the picture, the owner small in a corner. A title is typed. Then a contact page: the phone number and the e-mail address, both made up, get blurred.">
  <img src="docs/media/podcast.gif" width="49%" alt="A podcast with two mascots, each in a room of their own: camera 1 while the first one talks, camera 2 while the second one talks, then both side by side.">
</p>

"These two belong together: `<camera>`, `<screen>`" (or two cameras). EditKaro lines them up by their sound, cuts both at the same moments,
and chooses what the viewer sees:
- **A tutorial:** your screen while you work or point at something ("yahan click karo"), with you small in a free corner; your face large in
  the opening, for a joke, an opinion and the goodbye. The screen comes closer where you work.
- **Nothing private is readable:** e-mail addresses, keys, phone numbers and messages that pop up on your screen are blurred by themselves, and
  the storyboard lists each one.
- **A podcast:** whoever talks, both side by side when both laugh or talk, and now and then the one who listens. A short "haan" changes nothing.
  With one microphone for both it may ask you once who talks at one moment.
- **In several files, or paused?** Your camera started a new file, you stopped or paused the screen recorder: every part finds its place. While your
  camera was off and you talked on, your screen is seen; not a word is lost.
- **It never guesses.** Two recordings that don't belong together: EditKaro says so and asks for one moment that is in both.
- **In DaVinci Resolve** both recordings lie one above the other for the whole video: press D on a clip to show the other view.

### 📜 A documentary from your voice

<p align="center">
  <img src="docs/media/documentary.gif" width="800" alt="Left: only a voice, drawn as yellow bars with a line running through them. Right: the finished documentary at the same moments: a palace scene from a book of 1598, a map on which Kurukshetra and Hastinapur appear as they are named, a chariot from an old painted Bhagavad Gita.">
</p>

`edit the whole video: <voice.wav>`. No camera needed: every thought gets its picture, each moving slowly, and no second stays empty.
- **Old pictures first,** from museums and Wikimedia Commons, with their year, their museum and a credit line you can paste under the video.
- **Maps** that show a place as you name it, a route, or how something grew from year to year. Nothing is on a map without a source, and where it isn't exact it says "about".
- **Cards for a date or a place,** and a line of years that comes back further along. Only what you say, nothing made up.
- **A picture it couldn't find** is a red card on the storyboard, never a wrong picture.

### 📺 A cold open, then a TV beep

<p align="center">
  <img src="docs/media/cold-open.gif" width="800" alt="Left: the raw recording starts with a pause and a false start. Right: the finished video opens on a lively moment from later in the video, with photos around him, then TV colour bars, then his real start, then the first clip.">
</p>

The video opens on your best moment from later, then a TV beep, then your real start. Or it starts as recorded, or
on a stronger line: the plan asks you first.

<p align="center">
  <img src="docs/media/teaser.gif" width="800" alt="Left: the raw recording from its first second: an empty chair, then the owner walks in and sits down. Right: the finished video opens in black and white with a COMING UP label at the top left while he says his strongest lines, then TV colour bars, then the first film clip and his real start in full colour.">
</p>

In a video over 10 minutes the opening looks like a teaser by itself: your strongest lines in black and white, with
"COMING UP" in the corner, until the beep.

### 🟪 You see the edit before it is made

<p align="center">
  <img src="docs/media/storyboard.png" width="800" alt="Two parts of the storyboard pages for the same two beats. Top, before any search: a purple card for a clip to find (Obi-Wan and Darth Vader in their lightsaber duel) and a green card for a fact to prove (the Ramayan has 24,000 verses), each with the line the owner says, a box 'Your feedback' and a box for his own link or file; the green card also has a button 'No proof here'. Bottom, after the search: the duel's clip and the real Wikipedia page with 'consists of nearly 24,000 shlokas' marked, in the same places.">
</p>

Before a single clip is searched, the storyboard before B-roll shows every beat: a purple card where each picture
will go, a green one where a fact gets its proof, and every line you say under it. Under each beat are two boxes:
- **Your feedback:** "keep my face", "show the last duel".
- **Your link or file:** you know the right clip or page? Paste it. Empty: EditKaro looks for it itself.

Press one button and it goes on. After the search, the final storyboard shows the real clips and pages in the same places, for your yes
before DaVinci Resolve.

### 🟩 Proof, from the real page

<p align="center">
  <img src="docs/media/proof.gif" width="800" alt="Left: a green card from the storyboard before B-roll: 'You say: the Ramayan has 24,000 verses. To show: a page that gives the number of verses'. Right: the real Wikipedia page as it plays in the video: the page glides in, the picture moves closer, the words 'consists of nearly 24,000 shlokas' get a yellow marker while the rest goes dim, and a strip at the bottom left names the site and the date.">
</p>

You say a number, a date or a quote: the storyboard offers a green card for it, with a box for your link or your PDF
(empty: EditKaro looks for the page itself, official ones first). Then the real page plays, that line marked, the site
and the date always on screen.
- **Only what the page really says.** Nothing is redrawn or completed. A page that is blocked, asks for a login or sits
  behind a paywall is never shown: you are told, and a PDF you saved yourself works.
- **Your number differs from the page's?** You see both and decide, before anything is made. Your words are never changed.
- Any page, any time: `python run.py capture "<link>" --quote "<words on it>"`.

### 🧐 The critic looks before you

<p align="center">
  <img src="docs/media/critic.png" width="800" alt="The top of the final storyboard: the critic's score, 9.5 out of 10 (the cut 10, the sound 10, B-roll 8.5, the picture and graphics 10, the story and the opening 10, your rules 9), and its list 'I'm not sure about these', beat by beat, each with a suggested fix.">
</p>

A fresh helper that never saw the plan looks at pictures of the finished edit, with your words under each. It scores
six things out of 10, Claude fixes what it finds until the edit reaches 9.5, and what is left waits for you, beat by
beat.

### 📚 A B-roll library that remembers

<p align="center">
  <img src="docs/media/library-map.png" width="800" alt="How the B-roll library works. You say a line; the library is asked first, on the right shelf. A good clip there: no internet search, only a quick look for newer official videos. Nothing or a poor copy: the internet search, your links first, then official videos, fan edits, GIFs. A judge looks at the pictures, the clip goes into your video and back into the library. Below, the shelves: type, franchise, title, who. And which clip wins: the right person, film and scene first; then official, then a clear fan edit, a poor copy last.">
</p>

Every clip found, every moment in it (who, what happens, the mood, the shot), every place it was used and every
search that worked or failed, in one SQLite database on your computer. The next video looks there first: a moment it
already knows needs no new search. Deleting downloads frees space but never forgets what was learned.
`python run.py library` shows what it holds.

**It gets better with every video you make.** Your first video about a film is the slowest: every clip has to be found, looked at and judged. All of that stays on your shelves, so the next video about the same
films, heroes or actors searches less, waits less and uses less of your Claude plan. Measured on our own 16-minute film review, planned a second time with the library it left behind:

| | Without the library | With it |
|---|---|---|
| Places in the video that already have a clip | 0 of 142 | **53 of 142** |
| Internet searches | up to 1,149 | up to **679** (41 % fewer) |
| Helpers that research on the web | 17 | **11** |

A video about something completely new starts from the beginning again, and fills its own shelf.

It is sorted like shelves (movies, anime, games, then the franchise, the title, the character), looks for newer official videos by itself, and
takes a poor copy last. The whole story on one page: [docs/library.md](docs/library.md).

<details>
<summary>For the curious: the database behind it</summary>
<p align="center">
  <img src="docs/media/library.png" width="800" alt="The library database open in DB Browser for SQLite, the moments table: 2,666 moments, each with its clip, start and end, who is in it, what happens (Darth Vader walks down a ship ramp, Obi-Wan Kenobi ignites his blue lightsaber ...), the mood (dark, calm, fight) and the shot (wide, medium, close).">
</p>
<p align="center">
  <img src="docs/media/library-tables.png" width="800" alt="The library database's structure in DB Browser for SQLite: 19 tables, among them sources, moments, uses, files, subjects, research, queries, findings and progress, with the indexes.">
</p>
</details>

### 🎞️ Finished in DaVinci Resolve

<p align="center">
  <img src="docs/media/resolve-face.jpg" width="49%" alt="DaVinci Resolve 21 on the Deliver page with the owner's edit of this video: his face with a small photo beside him, the timeline below with his tracks (You, Voice, Music) and the photos and clips above them, the export already set up on the left.">
  <img src="docs/media/resolve-broll.jpg" width="49%" alt="The same edit in DaVinci Resolve 21 at a moment where a clip of the Scarlet Witch fills the screen, the clips on their own track above his.">
</p>
<p align="center"><sub>The owner's own edit of this video in DaVinci Resolve 21, ready to export.</sub></p>

The edit opens in DaVinci Resolve one click away (Workspace > Scripts > EditKaro), in its own project: every cut still
editable, a coloured marker at each one (red = removed, yellow = unsure), the B-roll, words, graphics, effects, sounds
and music each on their own track, and the export already set up. A video file only when you ask ("save the video").
After your export, `final` makes the upload video and `post` writes the YouTube and Facebook texts with chapters,
posted by [PostKaro](https://github.com/allthingsaman/PostKaro), with an Instagram teaser made by
[ClipKaro](https://github.com/allthingsaman/ClipKaro).

## 📋 Every feature, in one list

**✂️ The cut**
- Retakes, restarts, stumbles, half sentences and talking to yourself out; the last good take stays; long pauses shorter
- The same thought in other words, and a question asked twice: found and offered
- A part you recorded again later moves to its right place
- Edit wishes you say while recording ("yahan zoom karo", "ye part hata dena"): done, and the words themselves cut out
- Several files in order, a link, or a piece of a long video ("from 1:02:00 to 1:07:00")
- Your story in order, or shorter ("make it 10 minutes"): a list first, only when you ask
- Any cut back with "keep #12"

**🟪 The plan, with you**
- A helper looks at you line by line: jokes, scenes you describe, facts, your hands and your face
- A short plan, then the storyboard before anything is searched: a box under every beat for your words, your link or your file
- Openings to choose from: as recorded, a stronger line, or a cold open with a TV beep and a "COMING UP" teaser

**🎬 The pictures**
- B-roll at the right line, full screen: your links first, then official videos, fan edits, scene packs, GIFs and pictures
- The right person in the right film, as long as your words about it, starting and ending on its subject
- Proof cards: the real page, the line marked, the site and the date always seen
- A library that remembers every clip and every search, sorted by type, franchise, title and character; it looks for newer and clearer copies by itself
- Your own files: put them in the video's `mine` folder, and they are used first

**✨ The finishing touches**
- Zooms on the words that matter, a light jump zoom at the cuts, your face kept in the middle
- Words behind your head, fourteen kinds of moving graphics, a pile of photos, effects that come out of your hands
- Sound effects before the word, music that goes down when you talk, a song that is really heard at the end
- A noisy voice cleaned, the same loudness from start to end
- The room behind you blurred, after your yes; your hair, hands and watch stay sharp
- Your logo, colours, fonts and outro, one set for each of your channels
- Your favourite channels' style measured and followed, or one moment of a video copied ("copy its motion graphics")

**🎮 Gaming, tutorials, podcasts**
- A whole live stream to a video of the length you name; silence judged with the game; your face large when you react; attempts counted
- A second video from the same stream, only when a stranger would click on that one too
- Memes, sounds, written jokes and music where the moment asks for them, from a library that stays fresh; your own memes first
- Written jokes drawn as real things (29 designs), words that move, titles, film bars
- Two recordings lined up by their sound and cut together; the right one on screen; private things on your screen blurred

**📜 Documentaries**
- A voice alone becomes a whole video: one picture per thought, each moving slowly, no second without one
- Old pictures first, from museums and Wikimedia Commons, each with its year, its museum and its credit line
- Maps that grow from year to year, places and routes: nothing on a map without a source, "about" where it is not exact
- A card for a date or a place, a line of years that comes back further along; only what you say

**🧐 The checks**
- A critic that never saw the plan scores six things; the edit is fixed until it reaches 9.5
- No cut inside a word, picture and sound together, the loudness, clicks, how long pictures last: measured every time
- Captions checked for misheard words; a word you correct is right everywhere
- Every beat on the final storyboard, for your yes

**🎞️ After the edit**
- DaVinci Resolve opens with everything on its own track, a marker at each cut and the export set up; or a finished video file
- The upload video, the YouTube and Facebook texts with chapters, an Instagram teaser, shorts (with PostKaro and ClipKaro)
- It learns from what you change in the review page or in Resolve; a new rule only after your yes
- A clean-up that lists what goes and what stays, and asks first

**💻 On your computer**
- Your recordings are never uploaded. Claude reads the words and looks at small pictures; the rest is done by your computer
- Your graphics card is found and used by itself, whoever made it (NVIDIA, AMD, Intel: only where it is really faster); `python run.py timing <project>`
  shows where the time went
- Windows, macOS and Linux; in the Claude app, a code editor or a terminal; a sample to try

Every command and setting: [docs/usage.md](docs/usage.md).

## How it works

<p align="center">
  <img src="docs/media/how-it-works.png" width="800" alt="How EditKaro works, in three rows. 1: your recording, the clean cut, the reader that looks at you line by line, your yes to the plan. 2: your yes to the storyboard before B-roll, the library first, the search, B-roll. 3: the finishing touches, the critic, your yes to the final storyboard, DaVinci Resolve.">
</p>

Claude is the editor; the computer does the mechanics. Python writes down your words with their times
(faster-whisper; a Hinglish model on NVIDIA cards), finds every candidate problem, measures your hands, face and voice,
and writes compact lists. Claude and its helpers read the lists and pictures (never the whole transcript, to save your
plan) and decide: which take stays, what each moment needs, which clip fits. Python checks every decision, builds the
timeline, writes the Resolve files and opens Resolve. Everything runs on your computer. Details:
[docs/architecture.md](docs/architecture.md).

## Get started
**The easy way:** open [Claude Code](https://claude.com/claude-code) in the folder where EditKaro should go (on Windows
a Terminal in `C:\Users\<you>`) and say: **install https://github.com/allthingsaman/EditKaro**. Never used a terminal? The
[Claude app](docs/code-tab.md) does the same.

**By hand, on Windows** (in Terminal):
```powershell
winget install -e --id Python.Python.3.13
winget install -e --id Gyan.FFmpeg
winget install -e --id Git.Git
```
Close Terminal, open a new one (new programs only show up there), then:
```powershell
git clone https://github.com/allthingsaman/EditKaro.git EditKaro
cd EditKaro
py -3.13 install.py
```
macOS and Linux, an NVIDIA card, and what each step does: [docs/installation.md](docs/installation.md).

Then:
1. Install DaVinci Resolve (free): [docs/resolve.md](docs/resolve.md).
2. Open Claude Code in the EditKaro folder and say `try the sample` to see an edit, then `edit the whole video: "<path to your video>"`.
3. Read [docs/user-guide.md](docs/user-guide.md): the best way to use EditKaro, from raw footage to Resolve, your
   export, posting and the clean-up, step by step.

### 🎚️ What is on, and what waits for you
| | What | To change it, say |
|---|---|---|
| **By itself**, in a full edit | retakes and pauses out · your face in the middle · B-roll full screen, the library first · zooms, words, moving graphics, sounds · proof cards for the facts you state · effects on your hands · the critic · a noisy voice cleaned · a game with a webcam noticed | "B-roll only where I name someone", "no motion graphics", "no proof cards", "no gesture effects", "no critic", "treat it as a normal video" |
| **It asks you** | the plan · the storyboard, before and after the clips are found · the background blur, at the very end | "no plan, just edit", "no blur" or "blur the room" in your first message |
| **Only when you ask** | "make it 10 minutes" · story order · "fresh footage" · a saved video file · a moment to copy from another video · posting and shorts · "try the sample" | the words on the left |

Every switch: [BE-SMART-USER.md](BE-SMART-USER.md#3-what-is-on-by-itself-and-what-you-ask-for) and [docs/usage.md](docs/usage.md#settingsjson).

### 💾 How big it is, and what computer it needs
| | Minimum (works, but slow) | Recommended |
|---|---|---|
| **EditKaro on your disk** | about 4.5 GB (no NVIDIA card) | about 8 GB (with an NVIDIA card) |
| **Free space** | 20 GB, plus your videos | 100 GB |
| **Graphics card** | none for EditKaro; DaVinci Resolve wants one with 2 GB | NVIDIA with 4 GB or more (AMD and Intel help too, but not with writing down your words) |
| **Memory** | 8 GB (16 GB with DaVinci Resolve) | 16 GB |
| **System** | Windows 10, macOS 13 (Apple Silicon) or 64-bit Linux | Windows 11, macOS 14 or a current Linux |

EditKaro's own files are only 65 MB. The rest is what works on your computer: the models that write down what you say (3.2 GB),
NVIDIA's files for them (1.9 GB), the other AI models (0.8 GB), and the video, graphics and Python tools (about 2 GB). On top come
DaVinci Resolve (about 5 GB) and 2-3 GB for each full edit. One model comes only after your yes: a better outline for the blur (109 MB, for
non-commercial use only; without it the other model does the blur). What each part needs, and every number: [docs/requirements.md](docs/requirements.md).

### 🔑 When YouTube asks you to sign in
EditKaro looks for B-roll on YouTube, and most videos need no login. Now and then YouTube wants proof that you are a
person ("Sign in to confirm you're not a bot"). Then EditKaro needs your YouTube login, saved as a small file.

**You don't do this for every edit.** One file keeps working until YouTube ends that login; then you make a new one the
same way. You don't have to watch for it either: Claude tells you when, asks for the file, and goes on with the rest of
the edit meanwhile.

Making the file takes about 2 minutes:
1. Once: add the extension **Get cookies.txt LOCALLY** to your browser, and switch on **Allow in Incognito** on its
   details page.
2. Open a new private (incognito) window and log in to YouTube. Then open `https://www.youtube.com/robots.txt` in that
   same tab, with no other private tab open.
3. Click the extension and press **Export**. It saves `www.youtube.com_cookies.txt`.
4. Close the private window. Don't log out: that ends the login in the file too.
5. Paste the path of the file to Claude, or run `python run.py login "<the path>"`.

**Keep this file as safe as a password**: it opens your YouTube account. EditKaro never puts it on GitHub, and uses it
only for a video that asks for a login. YouTube can limit an account that downloads a lot, so a second Google account
is the safer choice. More: [the user guide](docs/user-guide.md#youtube-asks-you-to-sign-in).

## For AI agents installing EditKaro
Clone `https://github.com/allthingsaman/EditKaro.git` (on Windows into `C:\Users\<you>\EditKaro`), then
run `python install.py` (`python3` on Linux; `python3.13 install.py` on a Mac: Homebrew's default
Python is too new; `py -3.13 install.py` on Windows: Python 3.14 has no Windows package of the timeline library yet).
Never run `sudo`: give the user the exact commands it prints, in one block, and
wait for "done". On Windows, keep the folder out of OneDrive (e.g. `C:\Users\<you>\EditKaro`); DaVinci Resolve for
Windows is a normal installer and needs no edit copies. install.py's last lines say whether DaVinci Resolve and
PostKaro (the optional posting app, https://github.com/allthingsaman/PostKaro) are installed: ask the user before
installing either. Then tell the user to start Claude Code inside this folder. Details per system: [docs/installation.md](docs/installation.md).

## Versions
- **2.5.0** (28 Dec 2026): the watch page: a finished video with its player, every place worth a look, its storyboard, and boxes for your feedback that go to Claude with one button.
- **2.4.0** (28 Dec 2026): autopilot; stream videos made to laugh at, with a library of memes, sounds and music; written jokes drawn as real things (a bill, a lab report, breaking news); documentaries from a voice alone, with
  maps; streams read in a third of the time; words that were hard to hear asked once; every make of graphics card; recordings in several parts; it learns who you want on screen.
- **2.3.0** (26 Dec 2026), the first big stable release: gaming videos and whole live streams, tutorials and podcasts, proof cards, "make it 10 minutes", the better blur after
  your yes, the library's shelves with newer and clearer clips, the sample.
- **2.2.0** (24 Dec 2026): a faster edit (the graphics card, steps side by side, `timing`); a B-roll search with a steady pace and
  fewer downloads; story order on request; the owner's review as defaults (full-screen B-roll, the teaser opening, a thought
  said twice, times in your own recording); clips that start and end on their subject.
- **2.1.0-2.1.1** (17 Dec 2026): you see the edit before it is made; the B-roll library that remembers and finds by meaning;
  searches and lessons that learn from every video; GIFs and clips beyond YouTube; a faster edit (3 downloads at a
  time, the checks before your yes).
- **2.0.0** (14 Dec 2026): brand colours, moving graphics, fewer and better sound effects, the critic's score and the
  9.5 rule, learning from your own changes in Resolve, a reference clip to copy.
- **1.0.0-1.6.0** (Dec 2026): the clean cut, the style card, B-roll, polish, the review page, Windows, the reader,
  the plan, the critic, the researchers, your hands and face.

Every change: [CHANGELOG.md](CHANGELOG.md). What's next: [docs/roadmap.md](docs/roadmap.md). All docs:
[docs/README.md](docs/README.md).

Part of a family: [ClipKaro](https://github.com/allthingsaman/ClipKaro) (shorts from long videos),
[PostKaro](https://github.com/allthingsaman/PostKaro) (posting), EditKaro (editing).

MIT licence.
