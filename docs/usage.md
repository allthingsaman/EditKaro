# Using EditKaro: every command and setting

Most of the time you don't type commands: you tell Claude what you want, in Claude Code opened in the
EditKaro folder, and Claude runs them. This page lists both.

On Linux and macOS type `python3` where this page says `python`. Every command runs from the
EditKaro folder. `<project>` is the project's name (the folder inside `output/`).

## What to tell Claude
| You say | What happens |
|---|---|
| "try the sample" | EK-026: no recording ready? A made-up one that comes with EditKaro, 90 seconds with mistakes on purpose, is edited while you watch: the clean cut, and four pictures over the words they belong to (`sample`) |
| "edit this video: C:\Videos\ramayana raw.mp4" | 1.3.0: Claude starts writing down your words and asks once: "Just take the mistakes out, or the full edit?" |
| "just remove the mistakes: (path)" / "clean cut: (path)" | the whole clean cut: ingest, takes, decisions, cut, export, qa, then Resolve opens with the edit in the EditKaro button, and a short report (0.11.0: no video file unless you ask) |
| "edit the whole video: (path)" / "full edit: (path)" | 1.3.0: the clean cut; Claude looks at you line by line (`read`) and shows you a short plan (what it understood, how it will edit, where it will look for clips, what it is unsure about); after your yes: B-roll, polish, the checks, the storyboard, and after your "approved" Resolve opens with the edit |
| "edit the whole video: https://youtu.be/..." | a link instead of a file: downloaded first, then the same (your own video is never sent to any outside service) |
| "it's a funny parody" · "keep my face most of the time" · "cute and behind-the-scenes clips" · "fast and punchy" · "cold open" · "no music" (with the request) | 1.3.0: kept word for word (project.json `"wishes"`) and followed in the plan |
| "edit the whole video: C:\\Videos\\my story.wav" (only your voice) | EK-032: a documentary: the same steps, but every second of it gets a picture: old paintings and photos from museums first, maps, dates and places on screen; a film scene only with its name |
| "yes" / "yes, start" / "theek hai, start karo" | 1.3.0: your yes to the plan: the edit goes on (`brief --approve`) |
| "change: open with the Hanuman line" / "1:35 is just a joke" / "Ram: only trailer clips" | 1.3.0: the plan changes there; a big change is shown again |
| **"in basic mode"** / "quick" / "save my limit" · **"in advanced mode"** / "deep" / "best quality" (with the request, or later) | EK-048: how much work goes into this video (`mode`, below). Say nothing: standard, or the mode you set as yours |
| "basic, but with the critic" / "B-roll only for the films and people I name" | EK-048: one thing more or less than the mode has: your wish is stronger |
| "no plan, just edit" | 1.3.0: no plan for this video: 3 directions and 3 openings to pick, as before |
| "no critic" | 1.4.0: no critic for this video: straight from polish to the storyboard |
| "this line from <film> at 2:10" / "not that clip here" / "this video is 18+" | EK-054: the film line for a moment (`fun <project> --pick`, `--scene`; `"adult_humour": "18+"`) |
| "let strangers watch it again" / "how funny is it?" / "U4 is not funny, the clip doesn't match" | EK-053: the fun mark of a video made to entertain (`fun <project> --watch`, `--score`) / your own verdict on one joke or clip, kept in your words and compared with theirs (`--said`, `--agree`) |
| "quick B-roll" · "research deeply" | 1.5.0: the plain B-roll search for this video, no researchers · the researchers (the default) |
| "no Gemini" · "set up Gemini" | 1.5.0: Gemini doesn't map this video's B-roll sources · Claude tells you where keys.json is, and you paste your Gemini key into it yourself |
| "no motion graphics" | 2.0.0: no moving graphics in this video (no subscribe button, title cards, words behind you ...); the plain text pop-ups stay |
| "no gesture effects" | 1.6.0: code doesn't look at your face and hands for this video (no heart, thumbs up or laugh marks, no effect suggestions from them) |
| "this video, 0:45-1:20: copy its motion graphics" (a link, or a video on your computer) | 2.0.0: a reference clip: only that stretch is downloaded, code measures it (cuts, zooms, colours, sounds), Gemini watches it and writes what to copy (never your own videos); the plan says what it copies, the B-roll planner and polish follow it (`refclip`) |
| "use its colours" | 2.0.0: the reference clip's colours for this video's text pop-ups and graphics (`colours <project> --pick reference --this-video`) |
| "save the video" / "save the preview" / "render it" / "mp4 de do" / "I want to watch it here" | a video file of the edit: clean.mp4 (and preview.mp4 with B-roll and polish), in `output/<project>/` |
| "open it in Resolve" | Resolve starts with the edit in the button (Workspace > Scripts > EditKaro) |
| "done" / "exported" | your export is found and the video to upload made (`final`), then Claude asks about the clean-up |
| "learn from my edit" | 2.0.0: after Workspace > Scripts > EditKaro save my edit in Resolve: what you changed (the cut, zooms, clips, sounds, what you added) compared with EditKaro's edit; changes you made again and again are offered as rules, one by one, and only your yes adds them to `rules.md` (`learn`). EK-035: also who is on screen: your large face in a gaming video, which of two recordings is seen, your small picture's corner |
| "what did my viewers do?" / "how is the GTA video doing?" | SH-004: where people went back in your uploaded video and where they left, laid over your edit (`viewers`; needs PostKaro and about 1,000 plays) |
| "post it" / "write the posting texts" | the YouTube and Facebook texts with chapters, the Instagram teaser (made with ClipKaro), and PostKaro's "Post it" link (`post`) |
| "no teaser" | only YouTube and Facebook |
| "clean up, keep the edit" / "delete the whole project" / "what would a clean-up delete?" | the clean-up (shown with sizes first; deleted only after your yes) |
| "edit these, in this order: part1.mp4, part2.mp4" / "part 2 comes after part 1" | the files become one continuous recording, in that order |
| "edit this stream: (link or path), from 1:02:00 to 1:07:00" | EK-028: only that piece is fetched and edited; every time you are told is the stream's own ("1:03:20 in your 2:31:00 stream") |
| "my face large at 3:24" / "my face stays small at 0:41" / "no attempt counter" | EK-028, a gaming video: one large face added or taken out; the "Attempt 2" text off |
| **"autopilot"**: "edit this video on autopilot: (path)" / "decide everything for me" | EK-042: the full edit without one question: you get the finished video, and a list of what was decided for you and why (`autopilot`, below) |
| "ask me" / "show me the list first" | this video step by step, with its questions |
| "edit this stream: (link)" / "edit this stream, 10 minutes: (link or path)" | EK-030: the whole stream is fetched and read, its best scenes become one story and a finished video, 10 to 15 minutes when you name no length. EK-042: a stream is on autopilot by itself. "Show me the list first": the scenes with tick boxes, nothing is cut before your yes (`stream`) |
| "without scene 4" / "take 9 too" / "make it 15 minutes" / "make the other one too" | your changes to that list; a stream often holds a second story |
| "it's a gaming video" / "treat it as a normal video" / "my webcam is at the top left" | EK-028: EditKaro sees a game with your webcam by itself; this corrects it (`gamecam`) |
| "no memes in this one" / "without U3" / "more jokes" / "put my memes in: <folder>" | EK-040: the fun of a gaming video (`fun`): memes, written jokes, frozen pictures and sounds where they fit |
| "it's a walkthrough" / "make it entertaining, like the streams" | EK-041: a stream's video is made to laugh at by itself (no number of memes, music at its moments, labels, looks); a walkthrough gets few |
| "I can't hear the game" / "the game as it was recorded" | EK-053: the game's characters louder where nobody talks (`gamevoice`; a new gaming video gets it by itself), or back |
| "sad music at 3:12" / "no music there" / "show that comment on screen" | EK-041: a piece of music for one moment, or none; a viewer's comment you read out, drawn without the name |
| "fill the gaming library" / "remove the gaming library" | EK-049: the first set of memes, sounds and music now (`fun --fill`), instead of with your first gaming video; or all of it away again (`library --memes --remove`: the size first, then your yes) |
| "what are people laughing about?" / "show me the trends" | EK-045: the list of jokes, phrases and sounds of these weeks: how each is used, where it was seen, since when, and which are old by now (`fun --now`) |
| "what do viewers watch again?" | EK-045: which kinds of moments and jokes the viewers of good gaming videos of other people go back to, and how sure that is (`fun --replays`) |
| "I love that joke" / "not funny" (on the watch page or in the chat) / "which jokes did I like?" | EK-045: what you say about a written joke is remembered in your own words, and the next video's jokes learn from it (`fun --loved`) |
| "are there new memes?" / "show me the memes you have" | EK-041: the weekly look at what is new now (`fun --fresh`), and the library's page with every meme, sound and piece of music (`library --memes --open`) |
| "make that joke a bill" / "show it as breaking news" / "a wanted poster for him" | EK-043: a written joke drawn as the thing it talks about (`"design"`, `"data"`); `python run.py fun --designs` lists them |
| "let that text swing in" / "comic letters for the jokes" / "a big title there" / "calmer texts" | EK-043: how a written text moves and looks (`"motion"`, `"style"`), a title in the middle of the picture, the bars of a cinema film |
| "put it in story order" / "arrange it by topic" / "use the recorded order" | EK-021: Claude shows you the new order as a short list; after your yes, a later thought plays with its topic. "Recorded order" puts it back |
| "make it 10 minutes" / "keep 2 and 5" / "the full length after all" | EK-027: a list of what could go, the least important first; only what you say yes to leaves, and the full version stays (`shorten`) |
| "the last file is the Hanuman part again, it replaces the old one" | 1.1.0: Claude moves the new lines next to the old ones (`move`) and keeps the best lines of both |
| "keep #12" / "bring back 4 and 7" | those removals come back (numbers from review.md), then the edit is made again (new timelines in Resolve) |
| "remove 3:12 to 3:15" | that stretch (raw recording time) goes |
| "remove the bit where I say 'phone band karo'" | Claude finds the words and removes them |
| "that word is wrong: 'Ravn' should be 'Ravan'" | the transcript is fixed everywhere |
| "ask me the unclear words" / "no questions about words" | EK-033: a page with the few words that were hard to hear: play, pick or write, Send (`unclear`) / never asked in this video |
| "take back what you put right" / "forget the name Jatayu" / "this is a Lanka 2 video" | EK-033: names you corrected before, written right by themselves in the next video of the same game (`unclear --undo`, `--forget`, `--game`) |
| "make the Resolve copies" / "kept parts only" | the edit copies for DaVinci Resolve on Linux (Claude shows the size first) |
| "add to my preferences: never cut my intro" | a new line in `CLAUDE.local.md` (yours, private, never on GitHub), followed every time |
| "make the style card" / "show me the style card" | Phase 2: measures how your reference channels edit (or shows the card): `styles/movie-review/style.md` |
| "learn how these gaming videos are edited: <links>" | EK-037: 2 or more gaming videos you like are measured; you get a table (EditKaro now, these videos, what would change) and say yes line by line. Nothing changes before it |
| "without the card in this video" / "use my gaming card here too" | EK-037: one gaming video with or without the numbers you said yes to |
| "add <channel> to the style card" | Claude shows you the channel first; after your yes its latest videos are measured and the card is made again |
| "let me review it" / "open the studio" | Phase 5: the review page in your browser: play, approve, swap or remove every decision; Apply, Undo |
| "I made changes in the studio" | Claude reads your corrections and proposes rules (with the evidence); you approve each; `rules.md` |
| "polish it" / "add zooms and text" / "finish the edit" | Phase 4: punch-ins, text pop-ups, sound effects, music, logo and outro, matched to the style card, in Resolve through the EditKaro button |
| "add B-roll" / "show the films I talk about" / "cover where I look down" | Phase 3: plan, search, Claude's judge, then the B-roll on V2 of the Resolve timeline, `todo.md` for what wasn't found (never guessed; a purple card in Resolve) and `credits.md` |
| "blur it" / "no blur" / "blur it, but not the scene where I show my room" | the room behind you (EK-022): asked once, when the edit is approved, with a picture before and after and the minutes |
| "approved" / "Beat 7: no zoom" / "just open it" | the storyboard: the question about the blur, then Resolve / that beat changes and a new storyboard is made / to Resolve without it |
| "here are my files" (you put them into `output/<project>/mine/`) | a file named after a purple marker (`P8.mp4`, `P8.jpg`) fills it; other files (best `01-website.mp4`, `02-dashboard.png` in speaking order) are placed where your words talk about them |
| while recording: "yahan zoom karo", "Cursor ki website yahan dikhana", "put a text here" | an edit instruction: Claude checks it was for the editor, the words are cut out, and it is done there (B-roll, zoom, text, sound or music) |
| "the film is Ramayana (2026)" | the film being reviewed, written into project.json (Phase 3 asks once when it can't tell) |
| "Brand: allthings" / "this one is for my anime channel" | 1.0.0: that brand's logo, outro and fonts for this video (`brand`); with several brands and none chosen Claude asks once |
| "my colours: from my logo" / "from my room" / "my accent is #E63946" / "EditKaro's own" | 2.0.0: the colours your text and graphics are drawn in, kept for that brand (`colours`); a full edit asks once per brand |
| "the words on screen in Hinglish" / "in English" / "in Hindi (Devanagari)" | 2.0.0: the language of the pop-ups and graphics, kept for every video (`brief <project> --screen-text`); a full edit asks once. "for this video only": just this one |
| "fewer sounds" / "no sound cap" / "a drop before the reveal" | 2.0.0: fewer sounds a minute (`sounds_per_min`, 3 by default; `0` = no cap) / the music stops just before that sound (`"drop"`) |
| "fix it until 9" / "only one round of fixes" / "enough, show me" | 2.0.0: the critic's bar for this video (project.json `"min_score"`, 9.5 by default) / its rounds of fixes (`"max_fix_rounds"`, 3) / the rounds stop now and you get the score and the list (`critic --stop`) |
| "make my voice" / "make my voice: (path)" | EK-047: the 11 lines of [your-voice.md](your-voice.md) are found in your recording, you hear a sample, and only your "yes, that's me" lets EditKaro use it (`myvoice`) |
| "say this in my voice: ..." / "use Jahnavi" / "forget my voice" | EK-047: a script spoken in your voice, or by the ready voice (`say`); everything of your voice deleted, after you saw what (`myvoice --forget`) |
| "check the captions" | 1.0.0: Claude reads every caption line like a viewer and fixes wrong names and numbers (`captions`; it does this anyway before Resolve) |
| "they use fewer memes than that" / "the card is right" | your change goes on the card with your reason (`--override`) / the card is confirmed (`--confirm`) |

## The commands
### ingest: start a project
```
python run.py ingest "<file>" ["<file 2>" ...] [--name ramayana-review]
```
Files in recording order. Your files are used where they are (never copied or moved). Runs
`transcribe` at the end.
- `--name NAME`: the project's name (default: the first file's name).
- `--lang auto|hinglish|en|hi`: the language (default: found by itself).
- `--no-transcribe`: stop before transcribing.
- `--force`: start again with other files or another order (the old results are kept aside in a
  `replaced-...` folder inside the project).
- A YouTube link works too, for testing with a public video.
- `--from 1:02:00 --to 1:07:00` (EK-028): only that piece of a long stream or recording. Of a link, only the piece is
  downloaded (it can start a few seconds early, on the nearest full picture). One of the two alone works too. Every time
  you are told is the stream's own: "1:03:20 in your 2:31:00 stream".
- **Only a voice, no camera (EK-032):** `ingest "my story.wav" --name my-story` (wav, mp3, m4a, flac, ogg, aac; a video without a picture too). It makes a plain dark picture of the
  same length (1920x1080, 30 pictures a second; `--vertical`: 1080x1920) and says `only a voice, no picture of you`. The sound stays your own
  file, untouched. From there the whole edit knows that there is no face: nothing looks for one, no zooms, no blur, and **every second needs
  a picture**. The kind of video is `documentary` (another kind: project.json `"genre"`).

### gamecam: a gaming video with your webcam (EK-028)
```
python run.py gamecam <project>                         what EditKaro sees, with a picture (gamecam.jpg)
python run.py gamecam <project> --box 1580,380,320,320 --round     your webcam is here (pixels from the top left; --round: a circle)
python run.py gamecam <project> --no-webcam             a game without you in the picture
python run.py gamecam <project> --normal                not a gaming video: edit it as a normal one
```
`ingest` does this by itself: 24 pictures of the recording, a few seconds. A small face that stays in one spot near a side, with a
border around it, and a game around it: that is a gaming video, and one line says where the webcam was found. A talking video, slides
or a vlog stay normal videos. A game without a webcam is only a "maybe" (an animated film looks the same to the computer): it stays a
normal video until you say `--no-webcam`.

**What is different in a gaming video:**
- **Silence is judged with the game.** In a talking video a pause is dead air. In a game you are often quiet because something happens.
  So no pause and no "um" goes by itself. `takes` lists the stretches where nothing is said **and** nothing happens (Q1, Q2 ...), with a
  row of pictures each (`game/quiet-01.jpg`): a black or frozen picture, a menu or map left open, a break screen ("Be Right Back"), the
  middle of a long ride or walk. `cut` takes them out, and each is a numbered removal, so "keep #3" brings it back.
- **What always stays:** everything you say, what the game's characters say (read from the subtitles), shots, explosions, crashes, a new
  task on the screen, a fail screen (WASTED, GAME OVER, YOU DIED) with the 4 seconds before it, and your reactions.
- **Retakes** are only a hint: "chalo chalo chalo" is live talk, not a script. What Claude doesn't answer stays.
- **A soft fade at every cut:** game and voice are one sound, so the cut looks for a quiet moment near its edge and fades a little longer.
  An explosion or music is not chopped, and the fade never touches your words.
- **Your face is looked for in the webcam only:** a character's face in the game is never taken for yours.
- **Nothing moves by itself:** no zoom on every other piece, no "face in the middle", no blurred room, no voice cleaning (it would eat the
  game's sound; `"voice_clean": "always"` still does it). The game's own voices get louder instead (the next part).

### gamevoice: the game's characters loud enough to be understood (EK-053)
```
python run.py gamevoice <project>            makes the game's voices louder (a new gaming video: done by itself before its sound is used)
python run.py gamevoice <project> --check    only says how far the game lies under you
python run.py gamevoice <project> --undo     the sound as it was recorded
python run.py fun <project> --heard          the game's line before each joke: can it be heard, or do you talk over it?
```
In a stream the game is far quieter than you (13 to 28 dB in four finished videos from two streams: you hear that somebody speaks, not what). So a joke about what a character said makes no sense to a viewer.
- **Where nobody in the room talks,** the game comes up to a little under your own level (5 dB, as in films). Your words and your friends' words stay exactly as they were recorded.
- **Only voices get much louder.** Wind, steps and an engine rise a little, a song on the car's radio too; a shot or a bang keeps its own loudness. Nothing gets louder than your own loudest words.
- **Where you talk over the line, nothing can be lifted:** a stream has one sound for everything, so your voice would get louder with it. Those lines are found instead. `polish --check` says `HARD TO HEAR` at a joke that speaks of one, and
  offers the line as words on the picture, ready to take over. The joke can also go after a line that is heard. The helper that judges the jokes is told too.
- **How it is known what the game says:** from its subtitles. A game without subtitles: a quiet voice is found, but nobody can tell whether it is the game or somebody far from the microphone; it says so.
- Your recording is never changed. The louder sound is a file of its own (`output/<project>/voice/game-part-01.flac`, about 25 MB for 14 minutes, 15 seconds of work), used by the preview, the checks, the saved video and DaVinci Resolve.
- It is for gaming videos begun from 1 January 2027 on. Older ones sound as you know them (`gamevoice <project>` does it for one). **The way back:** `--undo` for one video, settings `"game_voice": "as recorded"` for all.

### fun: memes, jokes and sounds in a gaming video (EK-040)
```
python run.py fun                                the shelf: every meme, sticker and sound EditKaro has, by feeling
python run.py fun --find "police"                the ones that fit these words
python run.py fun --add "<link or file>" --name "duck, quack" --feeling funny --from 0:02 --to 0:04     one more
python run.py fun --out duck-quack               off the shelf for good
python run.py fun --bright                       which clips come up out of black (once, for the ones from before 2027; new ones are measured when they come in)
python run.py fun <project>                      what is in this video, and where
python run.py fun <project> --out U3             that one out of the video
```
Eight very popular Hindi gaming videos were watched second by second to learn where such things belong ([knowledge/gaming.md](knowledge/gaming.md), "The
fun"). The short answer: few, and on the right second. It happens, about a second passes, your face gets large, and only then comes one thing more.

- **A meme** says again what you just said. When it fills the picture, or somebody talks in it, **the video waits** for a second or two while it plays,
  as it does for the TV beep after the opening. The rest of your edit keeps its times.
- **A frozen picture** in black and white that creeps to your face, with a boom, a written thought ("bas ek bag lena tha"), or in full silence.
- **A cut to black** ends a scene on its best second. **A written joke** says what you think, never what you say. **Single words** pop up one by one in
  the best exchange. Emojis, a white flash, a sound alone.

What code never allows: two things within 4 seconds, the same thing twice (unless it is a running joke), a clip that talks over you, anything over your
webcam or over what the game's characters say, or more a minute than edited videos have. The storyboard shows each one with a button to take it out; in Resolve
each is one clip to delete or move. The shelf is private, on this computer only. Many memes are pieces of films and shows: everybody uses them, but a
claim on YouTube is possible, so `polish/fun-credits.md` in the project says where each is from.

#### A video made to entertain (EK-041)
Every video made from a stream is one, unless you say "walkthrough". 24 more highlight videos were watched for it ([knowledge/gaming.md](knowledge/gaming.md),
"Entertainment videos", with a table: this kind of moment, those three choices).

- **No number.** The moment decides: six memes in one minute, none in the next. Still checked by code: nothing over your words or before your own reaction, one thing on the
  picture at a time, the same meme once (unless it is a running joke), a sound with every written joke, black card and frozen picture.
- **No silent place under a picture that stands.** When nothing is heard for 1.2 seconds or more, `polish --check` names the place and offers up to three sounds that last as long as the picture;
  `autopilot --check` says how many are left, and a saved video is listened to once at the end. Nothing is changed by itself. The silence is the joke? `"silence": true` in polish.json.
- **Music at the moment.** A chase, a wait, sneaking, a sad fail, a win: a piece starts with it and stops with it, or dead right before the joke. Under your words it is
  quiet enough to hear every one, in your pauses it comes up. On its own clip on A2 in Resolve.
- **A word on the meme says who it stands for:** "Chat", "Me", your friend.
- **Looks:** grey with rain for a loss played large, red for rage, pink for pride, old film, a picture that swings like a funny mirror, a shake. Each is one clip on V6: delete it, and the plain
  picture is there.
- **A viewer's comment** as a card, the name a grey bar. Only one that was really written (the stream's saved chat) or that you read out; EditKaro never makes one up. Many streams
  have no saved chat (in YouTube's stream settings, live chat replay must be on).
- **Jokes drawn as the thing they talk about (EK-043).** "Blood group: Chai positive" is a lab report that gets its stamp, "3 maut" the total of a bill, a biker who did nothing gets his framed picture with a garland. 29
  designs: papers (report, bill, note, wanted poster, shop sign, school board, stamp), things from a screen (news, phone messages, a call, a search box, a driver's rating, a trophy, "mission passed", a wrong choice, a bar that
  fills, a clock, a score, an error window, the map's sign, a speech bubble), framed pictures, and good letters for the rest. The joke's sound falls with the stamp, not before it. A face or a figure in the frame comes from the
  game's own picture. See them all: `python run.py fun --designs sheet.jpg`. The names on memes are small yellow tags that slide in, and your own words have a soft shadow instead of a black border.
  They need the browser of the moving graphics (`python run.py graphics --setup`, `install.py` does it); without it, or for one text with `"design": "plain"`, the words come as below.
- **Texts that move (EK-043).** A written joke, single words, the words on a frozen picture or a black card can move the way creators' texts do, with real motion blur. Twelve movements, learned from twelve
  presets of a phone editing app: `spring`, `open`, `slide`, `float`, `zoom`, `wave`, `corners`, `cross`, `sides`, `swing`, `letters`, `cinema`. Six looks: `bold` (clear letters with a soft shadow), `comic`, `poster`, `glow`, `gradient`,
  `cinema`. The movement says the feeling: a fail swings in like a loose sign and falls, a dry line opens quietly. Each text stands still for most of its time, so it can be read.
- **A title** (`"kind": "title"`): big, in the middle, for the name after the beep, a place, a jump in time; a small line above it (`"kicker"`); with `"bars": true` the picture closes behind it and opens again. **Film
  bars** (`"look": "bars"`): the black bars of a cinema film for a moment you play the hero.
- **An ending card** with a sound. Rough words and politics stay as you said them; the title and the thumbnail's text stay clean.

```
python run.py library --memes                    what the library has, by feeling (--find "police", --used <project>, --open = a page to look and listen)
python run.py fun --forget-version <project>     a version nobody will see: what it used is not held back from your next videos (a version whose folder is deleted counts for nothing by itself)
python run.py fun --fresh                        what is new and what is played now; by itself every week when a stream is edited
python run.py fun --now                          what people in India laugh about now, how it is used, and what is old by now; looked up again before a stream is edited
python run.py fun --fill                         the first set now (by itself with your first gaming video); --fill --status: how far it is, what waits for one look
python run.py fun <project> --look               what is funny in the picture of this video, seen by a helper who hears nothing (EK-052)
python run.py fun <project> --quiet              the long stretches of this video without anything, and what is seen in them (EK-052)
python run.py fun <project> --count              its jokes, memes and music beside your earlier videos (EK-052)
python run.py fun <project> --tone               what this video lives from, and how many of its jokes are made of it (EK-053)
python run.py fun --fill --cheeky                the cheeky set now: flirting, double meanings, somebody caught (EK-053; by itself when a video lives from them). Its clips wait until their pictures were looked at once: never anybody under 18
python run.py fun <project> --heard              the game's line before each joke: can it be heard, or do you talk over it? (EK-053)
python run.py fun <project> --watch              strangers watch it as it is now: the fun mark (EK-053); the same command again takes what they said
python run.py fun --shelf                        the kinds of moments and how many film lines stand on each (--shelf "can't wait": one of them, his own picks first) (EK-054)
python run.py fun --shelf --fill                 film lines that are known and not there yet are fetched, heard, and wait for one look (by itself beside a gaming video, once a week at most)
python run.py fun --shelf --sort                 clips nobody sorted yet, as packets for helpers; again: their answers
python run.py fun --shelf --care                 the shelves are looked after now: doubles, poor pictures, clearer copies, new lines for thin shelves (by itself once a week; --dry: what it would do; --undo: back)
python run.py fun <project> --shelves            two helpers choose the film line for each funny scene of this video; again: what they chose (EK-054)
python run.py fun <project> --pick S3 "<film>, <the line>"      a line you name: found by its words, and kept for scenes like it
python run.py fun <project> --scene S3 first <clip>      what you say about a clip for one scene: first, no (not in this scene), never
python run.py fun <project> --score              their last look: what nobody laughed at, the three weakest places (--score --videos <a> <b>: a line each)
python run.py fun <project> --said U4 refused --why "the clip does not match"     your own verdict on a joke or a clip (or: liked)
python run.py fun <project> --agree              how often the strangers met a joke the way you did
python run.py fun --music                        how many pieces of music there are of each mood, and how many no video had yet; --music chase: each one of a mood
python run.py library --memes --remove           the fetched memes, sounds and music away: how big it is first, --yes after your yes
python run.py stream <stream> --walkthrough      this one is a walkthrough (--fun: back)
python run.py stream <stream> --chat             the stream's chat again (kept without names)
```
Memes, sounds and music live in the B-roll library now, each with its words, its source and the videos that used it. What your last three videos had is offered later, and so is what goes
out of fashion; nothing is deleted. The music is free to use when its maker is named: `post` puts those lines under the description. New ones are fetched slowly, looked at and listened to by
Gemini (never your own videos; when Gemini has no free time left that day, by Claude helpers). A clip with a child in it, film blood, a religious person or another site's sign is kept and marked (the ones with a sign are offered last), a cheeky joke, a double meaning or a hard fall too. EditKaro itself never
adds: anybody fully naked, pornography, anybody under 18 in such a way, a real child who is hurt, bullied or laughed at, a real person's death, hate against people for their religion or caste.

**What does this video live from? (EK-053)** Before the first joke is written, Claude writes down the video's tone in one to three words: flirting and double meanings (`adult`), friends who pull each other's leg (`roast`), everything goes wrong
(`chaos`), anger, fear, politics and society (`controversial`), a story ... Then the jokes are made of that, not of what lies beside it, and the clips that fit are offered first.
- **Cheeky and double-meaning jokes are jokes like any other.** EditKaro looks for them by itself where the video has them: half a sentence that the viewer finishes, an old advert's line, one line of a film song. Three limits hold in
  every video: nobody fully naked, nothing pornographic, nobody under 18 in such a way.
- **A shelf of its own:** the first video that lives from them fetches 72 such clips, songs and sounds, once, beside the edit (about 15 minutes).
- **You see where they are:** every cheeky place EditKaro added is named on top of the storyboard.
- **Not in this video:** "no adult jokes in this one". Never: settings `"adult_humour": false`. What you and your friends say stays as it is, always.
- **A joke that is taken out leaves a hole:** when a clip goes out in a round of repairs, `polish --check` asks for another one at that place, or for one line why it is funnier without.

**Which film line would a friend shout here? (EK-054)** A moment is first a *kind* of moment: staring at somebody, can't wait, hopes crushed, caught ... 38 of them. Each kind has a shelf of short film lines in your gaming library. For a video made to
entertain Claude names the funny scenes, and two helpers who see the pictures, your faces large, each choose the line that says what is happening there, or none.
- **Both choose the same:** that line stands in the video. **They don't agree:** the better one stands there, and on the watch page you find "Which film line here?": two to four small clips to play, and one click. Nothing waits for your answer; a changed line goes in when
  you send your notes. Without autopilot the question comes with the storyboard.
- **"Not in this scene" is not "never".** A clip can be right for that kind of moment and wrong here. It stays on its shelf. Only "never" takes it off.
- **You have a line in mind?** "At 2:10 the line from <film>: <the words>". It is looked for by its words, put there, and kept as your first choice for scenes like it.
- **"This video is 18+":** project.json `"adult_humour": "18+"` (settings: for all). At a flirt or a double meaning the bolder line is looked at first. Nobody naked, no pornography, nobody under 18 in such a way: that holds here too.
- **Your faces beside the clip:** a line about you and your friends can play with your webcam large beside it ("with our faces"): polish.json `"with_faces": "right"` or `"left"`, the side the one in the clip looks to; `"faces_at": -2.0` takes the faces of two seconds earlier.
- **Nothing is searched while your video is edited.** Every new clip is heard and looked at once before it is offered.
- **The shelves look after themselves.** Once a week, when you open EditKaro or a video is done, and only when no command of an edit ran for half an hour and no game or DaVinci Resolve keeps your graphics card busy. It stops as soon as you edit or play again, and it tells you once, in one line, what it did:
  - *The same clip twice:* when two clips say the same line and show the same scene, the better one stays and the other steps behind it. Before a new line is fetched, it is checked whether it is there already, however it is spelled.
  - *What the picture shows:* Gemini looks at 60 clips a week (films and memes from the internet, never your videos). One that shows only an ear or a back is offered last. An end card at the end is cut off.
  - *A clearer copy* for a blurred one (under 480 lines, or a website's sign over it): only when the same words are heard in it and it shows the same scene, larger. The old file stays behind it. One where you said "this one" comes first in the search.
  - *New lines* for the five thinnest shelves, a few each. Only titles are read first, what you have is dropped, and only known lines are fetched.
  - *Worn out:* a line that stood in three of your videos in four months is offered later.
  - Nothing is ever deleted, and `fun --shelf --care --undo` takes back what it changed. It stops when the drive has less than 20 GB left. Never: settings `"shelf_care": false`.
- **Not wanted:** settings `"film_shelves": false` (the editor chooses from the library alone, as before); never asked: `"ask_film_lines": false`. The basic mode leaves it out.

**The music doesn't repeat itself (EK-045).** One video plays 16 to 29 pieces, so the same ones wore out fast. Now the pieces **no video of yours had yet** are offered first, then those that were in the fewest, and
what your last three videos played comes last; two versions of one video count as one. Every video begins with other pieces, and two of the same maker don't stand side by side.
- **A new piece is checked before it goes on the shelf:** does it play, is it there already (known by its notes, not by its name), does somebody sing or speak in it (music lies under your voice)? What doesn't look like its mood only gets
  a question mark in `fun --music <mood>`: code can measure a tempo, not whether a tune is good.
- **To hear them:** "show me the music" (`library --memes --open`, then the button "Music"). The last line of each card is its name.
- **You don't like one:** "never use <its name> again" (`fun --out <its name>`). It is never offered again, also not under another name; the file stays.
- As before: settings `"music_new_first": false`.

**The first set (EK-049).** A new computer has no memes, and somebody who never edits a game never gets any: installing downloads none, and a film review, a tutorial or a podcast downloads none. Your **first gaming
video** starts it, once, beside the edit:
- **The famous ones:** EditKaro comes with a list of 159 names (90 memes, 40 sounds, 29 pieces of music): what is said in each, and what to search for. No file is in it. Your computer looks for each one,
  slowly. **A meme only stays when its words are really heard in it**; one without words is looked at once. Only the seconds with the line are kept, a long video never.
- **The ones of this month:** one of Claude's helpers looks up what people in India laugh about now (below). The clips and sounds among it are looked for too, and every one gets one look before it is offered.
- **How much:** about 125 MB, most of it in the first 50 minutes, the music last (measured with 150 names: 143 found and right in the end, and 10 of this month). The edit never waits: what isn't there yet is not offered. A site that says "too many" gets a long rest, then the others come. What isn't found is tried again with the weekly look. One of them is not what its name says? "That meme is wrong" (`fun --fill --wrong <its name>`): it is never offered again, and another one is looked for.
- **The music** is free to use when its maker is named; the lines come with it (`post`).
- **A library that has something in it is left alone.**
- **Away again:** "remove the gaming library". Only the files EditKaro fetched itself go, never your own folder, and an edit you are still working on keeps what it uses. What each thing was, and in which video it played, is
  remembered, and your next gaming video brings the files back.
- **Never by itself:** settings `"fun_starter": false`.

**What people laugh about now (EK-045).** Claude's own knowledge ends somewhere, and a joke gets old in weeks. So a video that is made to entertain gets a fresh list first:
- **EditKaro reads by itself, once a week, beside everything else:** the newest videos of about ten gaming channels (your list on this computer), what several different viewers write under them, what their editors put in, which sounds
  climbed, and what was searched about games that day. Only the words are kept, never who wrote them.
- **Then one helper looks up what is missing,** before a stream is edited: it opens a few pages, and writes down how each joke is used, since when, and whether it is new or already old. The game of your stream gets its news.
- **Two places or it doesn't count.** EditKaro opens every page itself and takes the page's own date. Nothing older than 60 days is called new, and what nobody saw for 30 days is called old.
- **A guess waits.** When no page said how people use a joke, it stands on the list under "waiting" and the edit does not get it, until somebody knows.
- **Never forced in.** It is used only where the moment really fits; a video without one is fine. Where one is used, the storyboard says why it fits there.
- **Look at it yourself:** "show me the trends" (`python run.py fun --now`).
- A new computer without a list of channels gets it too: the helper then looks on the web alone. Film reviews, tutorials and all other videos never see any of this.
- **Not wanted:** settings `"fun_now": false`; how often: `"fun_now_days"`.

**Three ideas for every written joke (EK-045).** A joke that is written on the picture (a caption, a stopped picture, a black card, the last card) is no longer the first idea that comes to mind:
- **Claude writes three different ideas** for the moment, not one idea in three wordings.
- **A judge picks one, or none.** It is a fresh helper that never met the writer: it sees two pictures, the last words that were heard, and the ideas in mixed order. "None" is a good answer: then the moment stays without a joke, or gets
  one more try. **It knows only what a viewer knows (EK-052):** nobody explains the moment to it, and "I don't get it" throws a joke out. A joke that needs an explanation, or that only you could get, is no joke for your viewers.
  (The way back: settings `"joke_stranger": false`. "I didn't get that joke": `fun <project> --judge --again U7` asks a fresh judge once more.) It happens before anything is drawn, once for a video, and a rebuild never asks again.
- **It remembers what you like.** Write on the watch page what you think of a joke ("4:12 haha, very good", "not funny"): EditKaro keeps it with your own words and the moment, and the next jokes are written with that in mind. When it is not sure
  whether you praise or refuse, Claude looks at it once.
- **Look at it, or take one out:** `python run.py fun --loved`, `python run.py fun --loved --out J3`. The list is on this computer only.
- **The best of three weak ones is no joke (EK-053):** the judge also says what its own pick did to it: laughed, smiled or nothing. "Nothing" counts as "none". And it is told when one way of showing a joke (a message on a phone ...) comes very often; that is a fact for it, no limit.
- It is a filter, not a proof: an AI judges humour only fairly well. You are the one who knows.
- **Test it on yourself:** "make me a page with old and new jokes". Moments of your finished videos come up twice, with two different jokes, and nothing says which one is new. You choose with the arrow keys, and Claude tells you which way of writing won
  (`python run.py fun --proof <folder> --videos <project> ...`; the same command again is always the next step).
- **One idea as before:** settings `"joke_versions": 1`.

**Jokes from the picture (EK-052).** The editor reads your words first, so he finds what you talk about. But the best jokes often have nothing to do with it: somebody in the game who did nothing, a small message nobody reads.
- **A second pair of eyes goes through every video that is made to entertain,** not only a thin one. This helper gets pictures of the finished cut (one about every 6 seconds, closer where something happens) and what the game itself
  writes, but **not one word you say**. It names who had bad luck, what can't be, what happens behind you, which picture is worth a frame, and what comes back often enough for a running joke.
- **The better one wins, also against your own line.** Where both lists have something for the same place, both go to the judge, who isn't told which is which.
- **A second look at the quiet stretches:** after the first round, every stretch without anything that is longer than usual in your earlier videos is gone through once more: a moment that was missed, or one line why nothing belongs there.
- **`--count` puts the video beside your earlier ones:** jokes, memes, music, the longest quiet stretch, and how many came from the picture. It is a count, never a number to reach.
- **Not wanted:** settings `"fun_from_picture": false`. The basic mode goes without it.

**What real viewers watch again (EK-045).** Under a popular video YouTube shows a curve: which parts people watched a second time. And many viewers write the time of their favourite moment ("4:12"). EditKaro reads both for good gaming videos of other people:
- **It knows what their editors put in** at each second (a meme, a sound, a written joke, a look) and at what kind of moment (a fail, a roast, a win). So it can say which of them people really go back to.
- **Each second is compared only with the rest of the same video.** 50 means "watched again as often as any other second". Everything editors add stands above that, because they add things where it is funny already. So a kind of moment is only called clear
  when it is well above 50 **and** well above everything else that was added.
- **Honest about what it can't know.** The curve has 100 points for a whole video, so one point is 4 to 15 seconds wide: two things close together share a number, and the first and last seconds can't be told. Every number comes with how far off it can be. At least 30
  places in 10 videos are needed; with less it says "too few to tell".
- **Only what is clear reaches your edit,** as "viewers go back to this" beside that kind of moment. It says what comes first when two things fit. It forbids nothing, and there is no number to reach. As long as nothing is clear, your videos are planned as before.
- **It learns slowly, by itself:** four more videos a week, beside the weekly look, at a calm pace. When YouTube asks for a rest, it goes on another day. Only how many people named a second is kept, never who, and never what they wrote.
- **Look at it yourself:** `python run.py fun --replays`; more now: `python run.py fun --replays --look`.
- It shows what goes together, not why. What your own viewers do is a task of its own.
- **Not wanted:** settings `"fun_replays": false`.

**Look at this before you upload.** Nothing you or a friend said is left out because it is rough or delicate (a religion, a caste, a double meaning): it is your stream, and you watch the video before you
upload it. EditKaro names those places instead: on top of the storyboard and again after `final`, each with its time in the finished video and the reason. The list of scenes says it too. Only
private data goes out: a phone number, an address, a password, a bank or account page. A call with a friend stays when it is funny or about the game.

### mode: basic, standard or advanced (EK-048)
```
python run.py mode                            the three modes, switch by switch, and which one your next video gets
python run.py mode <project>                  this video: its mode, every switch, and who decided it
python run.py mode <project> basic            your word for this video: basic, standard or advanced
```
One word decides how much work goes into a full edit or a stream's video, and so how much of your Claude limit it uses. Say it with your request ("edit the whole video in
basic mode: (path)"). **Not sure? Say nothing: that is standard.** The first message tells you the mode, what it leaves out, and the word that brings it back.

| | Basic | Standard | Advanced |
|---|---|---|---|
| Say | "basic mode", "quick", "save my limit" | nothing | "advanced mode", "deep", "best quality" |
| B-roll | only the films, games and people you name | everything your words need | the same, and helpers look up the best footage of each person and each exact scene |
| Where it looks | your library first, then the search | your library first, then the search | your library first, then what the helpers found, then the search |
| Proof cards for facts | only for a link you give | yes | yes |
| A gaming video | memes, sounds, your large face; written jokes as plain letters | also jokes drawn as real things, jokes found in the picture, music, effects over the picture | also three ideas for each joke, and a judge picks |
| Before you see it | the automatic checks | also a critic who looks at the finished edit, and one round of repairs; a gaming video: one stranger who watches it | up to three rounds of repairs, until 9.5 of 10; a gaming video: three different strangers, twice at most, and 9.5 for the fun too |

**The same in every mode:** the clean cut, good sound, private things out, all automatic checks, the plan and the storyboard for your yes, DaVinci Resolve. Autopilot works with all three. "Just remove the
mistakes" is no mode: it is the clean cut, and always the cheapest.

- **One thing more or less:** "basic, but with the critic". Your wish for one video is the strongest; then what you set for all your videos (`settings.local.json`); then the mode; then EditKaro's default.
- **For all your videos:** `"mode": "advanced"` in `settings.local.json`, or one for each kind: `{"default": "advanced", "gaming": "standard"}`. A new video writes its mode down when it begins, so a change later
  doesn't touch a video that is half done.
- **In the middle of an edit:** "go on in basic mode": only the steps still to come follow it. What is done stays.
- `"mode": "off"`: every switch as the settings say, as before the modes. A video that began before them goes on like that.
- How much you used: type `/usage` in Claude Code before and after a video. `python run.py timing <project>` shows the time, and says the mode.

### autopilot: no questions, the finished video (EK-042)
*New: whole videos from live streams were made with it. For a talking-head recording it is built and tested in its parts, but not tried on a real one from start to end yet.*

```
python run.py autopilot <project>              on or off, and what was decided for you so far
python run.py autopilot <project> --on         "autopilot" for this video (--off: "ask me")
python run.py autopilot <project> --check      is every check made on this very edit?
python run.py autopilot <project> --report     the message you get at the end
```
Say one word, **autopilot**, and nothing is asked on the way: "edit this video on autopilot: (path)". A video from a live stream does it by itself; "show me the list first" brings the questions back.

| | You are asked | On autopilot |
|---|---|---|
| Just the mistakes out, or the full edit? | yes | the full edit |
| The plan, the storyboard before B-roll, the last storyboard | your yes to each | made all the same, looked at and approved by EditKaro |
| A question in between ("sarcasm or praise?") | once | decided by your preferences, your rules, then the playbook; when unsure, what you said stays in |
| The critic, the viewer, the checks | always | always: the video can't be saved while one is missing |
| The result | DaVinci Resolve opens | the saved video, the files for DaVinci Resolve, and one message |

**The message** says where the video is, what to look at before you upload, what was decided for you with the reason and the words that change it, and what EditKaro is not sure about. It is kept as
`output/<project>/autopilot.md`. Its own decisions never count as your taste when EditKaro learns.
At the end the **watch page** opens (next section): you look at the video there and write what should change.
**Never decided without you:** deleting something, posting, anything that costs money, a licence, a login, a rule for your next videos, and the blur of your room (it stays as recorded).
Settings `"autopilot"`: `"streams"`, `true` (every video) or `false` (only with the word).

### watch: the finished video on a page, and your feedback (EK-044)
![The storyboard of a finished video with a box under every picture, the video beside it, one button to send everything](media/watch-page.jpg)

```
python run.py watch <project>                        put a finished video on the page (several names: several videos); prints the link and the file
python run.py watch <project> --open                 the same, opens it, and waits for what you send (Claude does this)
python run.py watch --feedback                       what you wrote that nobody has worked on yet
python run.py watch <project> --done "3:12" "..."    one point is done: the page shows it in green, with its time
python run.py watch --stop                           end the small program behind the link
```
A video made on autopilot ends here by itself. For any other saved video say "show me the finished video". On the page:
- **The player** works with an editor's keys: the space bar plays and pauses, the left and right arrows (or J and L) jump 10 seconds, `,` and `.` go one picture, `F` is full
  screen, `M` the sound, `N` writes the time into your feedback. The small marks on the line are the places to look at; the green ones are what was done from your feedback.
- **Look at this before you upload:** a button for each place, the video starts a few seconds before it. "Change" begins the line for you.
- **What I decided for you,** and what EditKaro is not sure about.
- **The storyboard:** a picture of every moment where something changes, with your words and what happens there. A click plays the video from it: the cards scroll on the left, the video stays on the right. Another text, another
  style, something to take out: write it in the box under the picture.
- **Send all my feedback:** the big box and every card go together, with one button. A Claude that is waiting starts at once. If none is, your words are kept and Claude opens with them in its box: press Enter there.
  "Looks good" says that nothing has to change.

What you type is kept as you type it. After the change the page offers you the new video. Several videos stand there as tabs; one you called good leaves after a week.
**After a restart of the computer** the link sleeps until Claude is open in this folder. The page is also a file that always opens: double-click `output/watch.html`.
It is a page on your own computer: nothing is uploaded, and no other website can read it or send to it.
Settings: `"watch_page": false` = only the message, as before; `"claude_app"` = where the button opens Claude.

### viewers: what the people who watched did (SH-004)
```
python run.py viewers                        your long videos on YouTube: which have enough viewers already
python run.py viewers <project>              one video: its opening, the three best and the three weakest moments, scene by scene
python run.py viewers <project> --comments   also the comments that name a time ("4:12"), without names
python run.py viewers <project> --post 81    this video is number 81 of the list (when EditKaro can't tell by itself)
```
PostKaro asks YouTube 3, 7 and 28 days after the upload how many people are still watching at each point of the video. EditKaro knows what stands at every second of your edit. Together they say:
- **They went back to:** a joke, a meme, a scene that more people watched than the seconds around it.
- **They left here:** more people stopped here than usual, or they skipped it.
- **The opening:** how many are left after it, against other videos of the same length on YouTube.
- **Scene by scene:** how many of 100 were there at its beginning and at its end.

It is written honestly:
- **"Too few to tell."** YouTube shows this only from about 1,000 real plays on. Before that you see the plays and nothing is learned.
- **"Could be chance."** A small bump that the usual ups and downs of this video also make.
- **Two jokes in the same 6 or 7 seconds share a number.** YouTube's points are that wide, so the scene gets it, not one of the jokes.
- **Another cut, no answer.** Only when the uploaded video is as long as the finished one here do its seconds fit your edit.

You don't have to ask. Once a day, when you start, Claude looks whether one of your videos has enough viewers now, and tells you in one line. It then stands on the watch page, with a button for each moment that is clear.

**What is learned:** when three of your videos show the same (people go back to frozen pictures, they leave where nothing is added), it is offered as one sentence in `learn --rules`. Only your yes makes it a rule. What you say for a video is always
stronger. Who watched or wrote is never kept, and no comment's words either.
Only videos posted with PostKaro on this computer are in the list. Off: settings `"learn_viewers": false`.

### stream: a whole live stream becomes a video (EK-030)
```
python run.py stream "<link or file>" --to 10-15      the whole stream: fetched once, its words, a quick look; then what comes next
python run.py stream <stream>                      the next step, until the list is there
python run.py stream <stream> --open               the list as a page: a picture, why it is good, how long it plays, a tick box a scene
python run.py stream <stream> --keep 4 --take 9    your changes (4 stays out, 9 comes in); --to 15: another length (one number, or 10-15: between the two, the good scenes decide)
python run.py stream <stream> --approve            your yes: the ticked scenes become a project of their own, <stream>-10min
python run.py stream <stream> --more               is there another video in this stream? (EK-046)
python run.py stream <stream> --video 2            the second video's own list, with the same --keep, --take, --to, --approve, --undo (it needs the stream's recording: keep it until you have decided)
python run.py stream <stream> --videos one         "only one video from this stream" (auto: look for more)
python run.py stream "<your channel's link>" --list      all your streams: how long each is, and what of it can be used
python run.py stream "<link>" --words "<folder>"   the words are there already, from another copy of the same stream
python run.py stream <stream> --listen             the careful words of the ticked scenes now, while you look at the list
python run.py stream <stream> --undo               back to the list; the project made from it is kept aside
python run.py stream <video> --opening             the video's opening looked at before it is built: does something happen in each part? (EK-052)
python run.py stream <video> --opening --move 2,4  these parts onto the nearest moment in which something happens (all; 1=163.0 = onto this second of the recording; 3=out)
```
- **Before the download** it looks at the size: a stream of 2.5 hours is about 6 GB, and it wants as much again free. Too little room: it says so and
  fetches nothing. It also says how long it takes until the list is there: about 40 to 60 minutes for 2.5 hours of stream on an NVIDIA card. Nothing is
  needed from you meanwhile.
- **It looks before it listens (EK-034).** Parts without sound (YouTube mutes a stream where a song played) and break screens ("Be Right Back", "Starting
  soon") are found in a minute or two from the sound and small pictures, and never written down. Less than ten minutes left with sound: it asks
  whether to leave this stream out.
- **It listens twice (EK-034).** First quickly to all of it, good enough to choose from (31 minutes for 2 h 34 min; before: 1 h 44 min). Then, after your
  yes, carefully to the chosen scenes, as to every normal video. So every word in your video, its cuts and its captions is as good as before. The
  quick words can't slip into an edit: `takes` and `cut` refuse them. The way back: settings `"stream_words": "careful"`.
- **Words from another copy:** the same stream on another site is often a few seconds shifted. `--words` compares when somebody speaks in both, moves
  the times, and refuses when it is another recording.
- **Code points, Claude reads, you choose.** Code marks what is loud, where the picture jumps, your smiles, WASTED on the screen, and leaves out
  the break screens ("Be Right Back"). Helpers read the whole stream with a picture about every 12 seconds and write down its scenes. One helper then
  picks **one story**, in the order it happened: a setup stays with its payoff, the strongest scene is in, it ends on the payoff.
- **Good gameplay counts too, even when you say nothing (EK-051).** A fight without a hit, a silent kill, a narrow escape, a clever way in: where you play and say little, the helper looks three times as closely, and rates every
  scene a second time: would somebody who loves games enjoy this without a word? The better number counts, so your jokes don't lose. **The story decides:** such a scene comes in only when it does something in it (the escape, the turn, the
  step between two scenes), and its best seconds stay in the cut. One that stays out gets a reason you can read on the list. On autopilot a second helper, which knows nothing of the plan, first reads whether the story still flows; a scene that
  breaks it goes out. The message at the end says in one line what came in for its gameplay, what stayed out, and why. The way back: settings `"gaming_gameplay": false`. A walkthrough is made as before.
- **The opening shows the event itself (EK-052).** The seconds in which the bridge falls, with your reaction, never you talking about it or waiting for it. Before, the parts were chosen by a line you say, and a line comes before or long
  after what it is about. Now every part is put on the moment in which something is seen or heard in the game (a sudden movement, a bang, a "mission failed") and in which you react. A part of a scene in which nothing happens at all goes
  back. Before the video is built a fresh helper sees the pictures of each part and nothing else, and says whether it would stay; a part in which it sees only a man who talks is changed once.
  `--opening` does this for a video that is made already. The way back: settings `"stream_teaser": "words"`. Film reviews and other talking videos keep their opening exactly as it was.
- **Every second of the opening earns its place (31 December 2026).** There is no number any more, neither the "10 to 25 seconds" of before nor another one: a good movement stays, a good line stays, and the walk there, a pause, the dust
  after it or the same thing once more goes. The fresh helper gets a picture every half second and names the seconds in which nothing new is seen; they are taken off, never in the middle of a word and never from a part you asked for. It hears
  nothing, so a part that is there for a line of yours (`"line": true` in `cut.json`) keeps the whole line, whatever the picture shows; one that is there for a line of somebody in the game stays whole as it is. EditKaro says how long the opening is and what went, and never complains about a length. The way back:
  settings `"teaser_trim": false`.
- **Words in the opening (EK-052).** A line of yours that is hard to hear (the game is loud, or the words were hard to catch) stands on the picture, and so does your strongest line of the opening. One line at a time, and never what
  somebody in the game says. Not wanted: settings `"teaser_words": false`; one part: `"words": false` on it in `cut.json`, or `"words": "your text"`.
  Another place for them: `"words_at": "top"` on that part (they lay over the very thing the line was about).
- **The list** says for each scene what happens, where in your stream, why it is good and how long it plays. What was left out is below it, the best
  first. "There are 14 good minutes; you asked for 10" is said, and "only 7 are good enough" too: it doesn't fill up with weak scenes.
- **Nothing is cut before your yes.** Then the scenes become a project of its own next to the stream's, from the same file (nothing is copied), and the normal
  gaming edit goes on. Every time you are told is your stream's own.
- **A tighter cut:** there, every gap from 1.5 s on where nothing is said **and** nothing happens goes (settings `"gaming_pace"`), and so do the dull
  middles of long scenes. Each is a numbered removal, so "keep #12" works. Where minutes of the stream are gone between two scenes, a small place card
  helps the viewer ("Thodi der baad: hospital").

**More than one video from a stream (EK-046).** Your stream may hold a second one. Most don't, so EditKaro is strict with itself:
1. **The first video gets the whole stream** to choose from, as always. The helper that chooses it isn't told that anybody looks for more, so nothing is held back.
2. **Then a fresh look:** is there another video in it that somebody would click on by itself, with its own question, start and ending? The normal answer is no, and then you hear nothing of it.
3. **Then a stranger's answer.** When there is an idea, another helper gets it together with your first video, mixed up, without knowing which is which, and says for each: would I click, would I watch to the end, would I still want the
   other one? Three times yes: it is made. Not sure: it is **offered** in one line, with the reason. No: no.
- **A scene may be in both** when both stories need it. You see which ones and why. How many are shared, how many are strong and how long it is are shown to you and decide nothing.
- **It may be shorter** than your 10 to 15 minutes. Filling it up would make it weaker.
- **On autopilot** the second one begins when the first is completely finished, with its own title, texts and message. The stream isn't read again: it costs only the edit.
- **Afterwards they are compared,** by what a stranger who watched each finished video gave it. Clearly less than the first one: the message and the watch page say "I would not upload it", and why. You decide.
- **Words:** "make the second one too" · "only one video from this stream" · "is there more in this stream?". Leave a few days between two videos of one stream; you pick the days.
- **The way back:** settings `"stream_videos": "one"`.

**A scene that begins after the thing it is about.** You ask "what happened?", and the hit lies some seconds earlier, in a part of the stream that is not in the video: a viewer never learns why. The list, `takes` and `cut`
name such a scene ("S7 begins 8 s after something hard in the game ..."), with a sheet of the seconds before it in `starts/`. It is said only when both are there: you ask what happened with your first words (or what went
wrong is on the screen at once), and the game did something hard just before. Nothing is added by itself. Claude shows it with one entry in plan.json, "Another moment of your recording" below, or says that it is fine:
cut.json `"starts_ok": [7]`.

**The three views (`polish`):**
- **The game with your webcam** is the normal picture. Calm moments get nothing.
- **Your face large, 1 to 3 seconds,** on a real reaction: a laugh, a shock, right after a fail, both fists up. EditKaro measures your
  expression inside the webcam, makes a picture of every strong moment (`game/faces.jpg`), and Claude looks at each before it answers. At
  most three a minute, never in the first second of a fail screen. When the game's characters speak meanwhile, their line stays sharp in its own
  place, and where your face would cover it, your face stays small. When in doubt it stays small too. "My face large at 3:24" puts one
  there; "my face stays small at 0:41" takes one out.
- **How it gets large (EK-030)** depends on the moment, as in the edited gaming videos measured for it ([knowledge/gaming.md](knowledge/gaming.md)). The whole
  picture moves to your webcam, the game stays in it: it **glides** there on a laugh, **jumps** on a scream or a crash, **creeps** slowly while
  you see it coming. Only the one or two strongest moments get your face big in the middle over a blurred game. Two laughs close together are one.
- **A smile that is no laugh yet** stays small, and the storyboard has a button there: **Make it large**.
- **A dry line** can go black and white for its two seconds, at most once in 3 minutes.
- **The game closer** (120 to 150 %) for a few seconds, only on what you point at with your words, never while the game's characters speak
  (a closer picture would cut their line off). Your webcam doesn't grow with it.
- **"Attempt 2"** in a corner when the same task comes back after a fail. Few and quiet sounds: at most one a minute.

A webcam of 320 pixels gets soft when it is large, so it takes at most half the picture's height (settings `"gaming_face_size"`). In DaVinci Resolve a
picture that moves to your webcam is one clip on V2: delete it, and the normal picture is back. Your face big in the middle is two: your face on
V5, the blurred game on V2. Settings `"gaming_face_moves": "large"`: only the big one in the middle, at most two a minute, as before. The storyboard says the view of every beat, and also where a reaction stayed small and why.

In cut.json Claude can answer for each stretch: `"game": {"Q3": "keep", "Q4": [812.0, 819.5]}` (only that much goes). Settings: `"gaming"`
and `"gaming_quiet_s"`. `takes` needs about a quarter of the piece's length to look at the game (59 s for 4 minutes, on the graphics card).

### pair: two recordings at once (EK-029)

```
python run.py pair "<camera>" "<screen>"                          a tutorial: your camera and your screen
python run.py pair "<camera 1>" "<camera 2>" --names "Ram, Sita"  a podcast: a camera for each person
python run.py pair <project>                                      how the two are lined up
python run.py pair <project> --same "0:42=0:12"                   one moment that is in both, when EditKaro can't find it
python run.py pair <project> --sound second                       whose sound the video plays: first, second or both
python run.py pair <project> --alone                              forget the second recording

A recording in several files (EK-036), each side in the order it was recorded:
python run.py pair "<camera 1>" "<camera 2>" --with "<screen 1>" "<screen 2>" "<screen 3>"
python run.py pair <project> --same "camera-2.mp4 0:42 = screen-1.mp4 10:12"    one moment for a file that found no place
python run.py pair <project> --leave-out "screen-2.mp4"           the video without that file
python run.py pair <project> --by-itself "camera-2.mp4"           nothing ran beside it, and it stays
python run.py pair <project> --keep "screen-1.mp4 3:12"           a stretch without your camera that was left out: keep it
```

You say: **"These two belong together: `<camera>`, `<screen>`"**. Give the camera first (when you give the screen first, EditKaro
sees it and turns them round).

**How they are lined up.** Both recordings heard the same voice. EditKaro looks for pieces of the second one's sound in the first one,
over the whole length, and checks the result at the start, in the middle and at the end: all three must be within one picture. Two
recorders never run at exactly the same speed (a few hundredths of a second in ten minutes): that is measured and put right at every
cut, so nothing drifts, however long the video is. Where only one of the two was running (the other started later or stopped sooner), that one is
seen.

**When it can't be sure, it asks.** Two recordings that don't belong together, one without sound: EditKaro says which it is and asks for
one moment that is in both: "the clap is at 0:42 in the camera and at 0:12 on the screen". It never guesses. **Clap once at the start**
and let the screen recorder record your microphone too, then this hardly ever happens.

**One of them in several files, or paused (EK-036).** A camera that starts a new file every few minutes, a screen recorder you stopped and
started again: "these belong together: `<camera 1>`, `<camera 2>` and `<screen 1>`, `<screen 2>`, `<screen 3>`". Every file is looked for in every
file of the other side and lined up by itself, at its start, middle and end within one picture. A recorder that was **paused** inside one file is
found too (up to 10 times, also with one file for each side): EditKaro says who was paused, when and for how long.
- **The screen was off:** your camera is seen there.
- **Your camera was off while you talked on:** that stretch is a part of the video like any other (written down, cut, captioned), and only the
  screen is seen. Without a word it is left out. What lies before your camera's first second and after its last one is left out too. Each time
  EditKaro says so and prints the line that keeps it.
- **The order is wrong:** EditKaro says the right order with the command, and makes nothing before you say yes.
- **A file finds no place** (another day, no sound, too short): it is named with the reason, and the others stay lined up. Give one moment for it,
  leave it out, or say that nothing ran beside it.
- **The place of a pause** is right to a few hundredths of a second when you talk around it. Where nobody talks, or music lies over it, the unsure bit
  shows only the camera and is said; when it is too much, EditKaro asks for a moment just before or after it.
- **Too much for one number:** a recorder that lost pictures here and there (more than 10 places) is refused with the reason. Three cameras, and two
  recordings without any sound in one of them, can't be done.

**The cut.** The camera decides: every sentence that goes is cut out of both recordings at the same moment, also over the edge of two files.
Change the files later (`--same`, `--leave-out`) and the parts are others: the words are written down again and the old cut is kept aside
(`cut.before-pair-....json`).

**The sound.** By itself the clearer one of the two is heard. With a microphone for each person, whoever talks is heard from their own
one, and the other one is lower meanwhile. `--sound` changes it. In several files it is decided once for the whole video, so your voice stays the
same; where that microphone was off, the other one is heard, as loud.

**In DaVinci Resolve** your camera is on V1, the second recording on V2 right above it, everything else higher. What isn't shown is there
too, switched off: select the clip and press **D** to show it. The second recording's own sound is on A2, switched off.

### views: which of the two is seen (EK-029)

```
python run.py views <project>                       what is seen when, and why
python run.py views <project> --beat 4 guest        that beat of the storyboard: me, screen, only-screen, guest, both, whole, auto
python run.py views <project> --show "1:20-1:40=me" the same by the times of the edit
python run.py views <project> --corner "top left"   you always in this corner ("auto": the freest one)
python run.py views <project> --size 0.35           you larger in the corner (a share of the picture's height)
python run.py views <project> --leave E2            something found on your screen stays readable (--blur E2: blurred again)
python run.py views <project> --hide "1:20-1:30=0.6,0.1,0.3,0.1"   blur a place yourself: from the left, from the top, wide, high
python run.py views <project> --talks "0:12=Ram"    a podcast: who talks at one moment, when EditKaro asks or has the two the wrong way round
python run.py views <project> --auto                forget everything you said here
```

You don't need the command: say it to Claude ("Beat 4: show my face", "keep me in the top left corner", "leave E2 visible").

**A tutorial.** Your screen is seen while something happens there or you point at it ("yahan click karo", "as you can see"), with you
small in a corner. Your face is large in the opening, for a joke, an opinion, the goodbye, and while you talk and nothing happens on the
screen. A view stays at least about three seconds. The corner is the one your screen needs least, and it stays the same; when no corner is
free, the screen is shown alone. While you work in one part of the screen the picture goes closer there (125 to 160 %), slowly in and out.

**A podcast.** Whoever talks is seen. A short "haan" or "right" doesn't change the picture, the change comes a little after the voice, and no
view is shorter than about two seconds. Both are seen side by side at the start, at the end, and when both laugh or talk at once. Now and
then, at a strong laugh or a surprised face, the one who listens is seen for a moment.

**Who talks:** the louder microphone, when each person has one. With one microphone for both, a small model tells the two voices apart (26 MB,
fetched once; it compares voices, not words, so the language should not matter; tried on an English talk so far), and EditKaro looks at
who moves along with which voice. When that isn't clear it doesn't guess: both stay side by side, and it asks one thing, "who talks at
0:12?", with a picture of both. The answer (`views <project> --talks "0:12=Ram"`) settles the whole video. The same sentence turns the two
round when they are the wrong way.

**What nobody should read.** E-mail addresses, phone and card numbers, keys, one-time codes and messages that pop up are looked for on your
screen and **blurred by themselves**: in the saved video, on the storyboard and in DaVinci Resolve (there the blurred stretch is a small
file of its own, so the text isn't in it). The storyboard lists each one (E1, E2 ...): "leave E2 visible" when it is fine. EditKaro writes
down only the first letters. Look yourself too: it reads the screen where a page changed, and a word it can't read is not found.

What you say is kept in `views.json` by the moment of your recording, so it stays through a new cut. Settings `"auto_views": false`: no view
is chosen (your camera is shown, the screen waits on its track); a blur stays a blur.

A screen recording with pictures at uneven times (many screen recorders do that) is copied once with an even beat, because DaVinci Resolve
drifts on such files.

### transcribe: the words and sound events
```
python run.py transcribe <project> [--again] [--lang hinglish] [--model large-v3-turbo] [--device cpu] [--verbatim]
```
`--again` transcribes again; `--verbatim` asks the speech model to keep "um", repeats and restarts
(off by default until it is measured on your footage).

### takes: find the problems
```
python run.py takes <project>
python run.py takes <project> --by-meaning     # only the thoughts you said again in other words, after the reading
```
Writes `takes.txt` (what Claude reads) and `takes.json`. For long recordings also `takes-parts/`.
**The same thought in other words** (EK-019): when you are not happy with a line and say the whole thing again in new
words, no word repeats, so comparing words finds nothing. `takes` now also compares meanings and writes the lines that stay
so far into `takes-meaning/read-01.txt`; Claude (or a helper) reads them once, like a viewer, and names the thoughts that
come twice. The last one stays. Nothing goes by itself, and the same words about two different things both stay. "Keep
#12" brings one back, as always. Settings `"retakes_by_meaning": false` turns it off.
With several files it also points at a file recorded after the goodbye, or one that says earlier lines again: a part
you recorded again, which `move` puts in its place (1.1.0).

**One thing said again and again** (a video made from a stream): at the top of `takes.txt` stand the places where live talk turns one thing over and over ("... 3 times in 14 s"), and `cut` names those that still play. A stranger has it after
the first time. It is an offer: nothing goes by itself, and often it is the joke. cut.json `"again_ok": ["L204"]` ends the question.

### cut: check the decisions and build the clean timeline
```
python run.py cut <project> --check     # check cut.json only: prints every PROBLEM
python run.py cut <project>             # build timeline.json, removals.json, review.md
python run.py cut <project> --merge     # first join the helpers' takes-parts/part-NN.json into cut.json
```

### render: save the video (only when you ask)
```
python run.py render <project> [--jump-zoom | --no-jump-zoom] [--encoder auto|nvenc|x264] [--size 1080] [--anyway]
                               [--captions | --no-captions]
```
0.11.0: **Resolve first.** EditKaro saves no video by itself: the edit goes to DaVinci Resolve (`resolve`), where you
check it, fill the purple cards and export. Ask Claude to "save the video" ("render it", "mp4 de do", "I want to
watch it here") and it runs this. settings.json `"save_video": "always"` makes one for every edit (as before 0.11.0).
`--size 1080`: a smaller preview of a 4K recording (faster). An edit with B-roll or finishing touches renders only
after you approved its storyboard (0.7.0); `--anyway` renders it without ("just render it"). `clean.mp4` is always the
plain cut; `preview.mp4` has everything, the cold open (if you chose one) first.

### voice: cleaning a noisy recording's voice (0.10.0)
```
python run.py voice <project> [--check] [--again]
```
`render` does this by itself, so you rarely type it. For each recording file it measures your voice against the
background between your words: below 15 dB the file counts as noisy (outside a cinema: 5 dB; a quiet room: 35 dB) and
its voice is cleaned (DPDFNet, chosen by ear in a blind test; about half a minute per minute of recording, the first
time also a 15 MB download). The cleaned voice is set back to your own loudness, saved as `voice/part-NN.wav`, and used
by `render`, the preview and the Resolve edit copies; your recording itself is never changed. A clean recording is
left alone. `--check` only measures; `--again` cleans again (after a settings change). The way back:
`"voice_clean": "off"`. Today a whole file is cleaned or not; a noisy stretch inside one long file is a later step.

### myvoice: your own voice, once (EK-047)
```
python run.py myvoice "<recording>"       # finds the 11 lines in it, keeps the best try of each, and lets you hear a sample
python run.py myvoice                     # what is there and what comes next (reads a recording you put into output/my-voice/)
python run.py myvoice --lines [--english] # the lines to read
python run.py myvoice --sample            # the sample again
python run.py myvoice --thats-me          # your yes to the sample
python run.py myvoice --forget [--yes]    # what would be deleted; with --yes it is gone
python run.py myvoice --get-model         # the voice model: size and licence; --agree is your yes
```
The page to read from, and all of it in simple words: **[your-voice.md](your-voice.md)**. Tell Claude "make my voice".
- **Your permission first.** Line 0 is your permission. Without it nothing is copied, and there is no setting for that. EditKaro compares the voice of every line with the voice of line 0; what somebody else says is left out and named. Another person's
  permission doesn't count for your lines, and a "no" is a no.
- **Mistakes are fine.** It finds the lines in the whole recording, in any order, with tries and talk in between, in Hinglish or English. The best try stays; when two are as good, the later one. A line that is missing, too noisy or too loud is named, and one new
  recording with only that line is enough.
- **You hear it before it is used:** three sentences you never said. Only after `--thats-me` does `say` use your voice. New clips need a new sample and a new yes.
- **How you talk:** `how-you-talk.md` says how fast you talk, your pauses, how much your voice moves, the English words in between, the words you like, how your sentences start. Under 20 seconds of free talk it says "too little", under a minute "a first impression only".
- **Everything stays in `output/my-voice/`** on this computer. `--forget` also deletes the sounds `say` made with your voice in other folders, but only files that are still exactly as EditKaro wrote them. A recording of yours in another folder stays.
- **The voice model** comes only after your yes: about 5.5 GB, and about 5 GB for the programs it runs on, in EditKaro's cache, apart from everything else. Do you have it already? Settings `"voice_model"` names the folder, and EditKaro only reads it.
- **An NVIDIA card with 4 GB is needed,** nearly all of it, and about 8 GB of the computer's memory: close DaVinci Resolve and games first. Without such a card EditKaro says so in one sentence and gives you the page to read yourself.

### say: written lines, spoken (EK-047)
```
python run.py say <lines.json>            # one checked sound file for every line, in said/ next to the file
python run.py say --text "कभी सोचा है?" --feeling curious
   --voice mine|jahnavi    --out <folder>    --takes 4    --script (no voice, only the page to read it yourself)
```
`lines.json`: `[{"name": "opening", "feeling": "curious", "text": "कभी सोचा है, ...", "show": "Kabhi socha hai, ..."}]`. Hindi is written in Devanagari, English words in it too ("वीडियो"); an English line in English letters. `show` is the same line for reading.
The feelings are those of [your-voice.md](your-voice.md): normal, excited, explaining, joking, surprised, serious, annoyed, proud, curious, inviting.
- **Whose voice:** yours when you said yes to it, else **Jahnavi**, the ready voice (a woman, made by a computer, no real person). `--voice` asks for one of them.
- **Every line is checked.** It is spoken four times. The speech model, which doesn't know the text, writes down what it hears, and a second model says how near the voice is to the real one. The try that says what is written, in the nearest voice, stays. When none is right, four more.
  A line that is still not right is named ("listen to it").
- **An excited line gets your excited clip,** a serious one your serious clip. A feeling you didn't record takes the nearest one you did.
- Then the silence around it goes, a dragging copy gets a little quicker, the tone moves gently toward your microphone, and all lines are equally loud. 48 kHz, one channel. `said.json` keeps what was heard.
- It takes about half a minute a line on a 4 GB card. The model asks that listeners know when a voice was made by a computer: one line in the description is enough.

### blur: the background behind you blurred (1.1.5; since EK-022 only when you say yes)
```
python run.py blur <project> --offer       one hard moment before and after, and the minutes: for your yes or no
python run.py blur <project>               your yes: the blurred copies (alone, in the background)
python run.py blur <project> --off         your no, or back to your original picture in the next export
python run.py blur <project> --yes         your yes, kept for later (nothing is made now)
python run.py blur <project> --keep-sharp "L12-L18, 2:10-2:25"     scenes that stay as recorded ("none" clears them)
python run.py blur <project> --check       is the room behind you busy or plain? (a few seconds; makes nothing)
python run.py blur <project> --test        stills of four moments, before | after, and your edges close up
python run.py blur <project> --model today|better     which outline model does this video (see "The better outline model")
python run.py blur --get-model             the better outline model: what it is and its licence; with --agree it is fetched, once
```
**When you are asked.** Once, when the edit is as you want it (a full edit: after you approved the final storyboard) and before
Resolve opens. `--offer` really blurs three seconds at the moment that is hardest to cut out (a raised hand, hair against
the room), so the AFTER picture is what you get. It writes `blur/BEFORE.jpg`, `blur/AFTER.jpg` and `blur/EDGE.jpg` (your
edge close up, before | after), and says how long the blur takes for this video, measured on your computer at that moment.
It takes two to three minutes itself. A plain wall is not asked about. "Blur the room" or "no blur" in your first message
is the answer, and nothing is asked.

**What is blurred.** Only your talking clips, and only where they are on screen, with half a second around it:
- the parts under a full-screen clip stay as recorded (settings `"background_blur_visible_only": false` blurs them too, as `"auto"` does);
- a shot without you (a laptop, the room alone) stays as recorded;
- a scene you name stays as recorded: lines (`L12-L18`), or the time in your own recording (`2:10-2:25`; with several
  recordings `part 2 0:30-0:50`);
- B-roll, pictures and effects are never touched.

In Resolve your clips stay in one piece: the parts that are not blurred are packed into the same copy, frame on frame with your
recording. If you take a full-screen clip away in Resolve, the room under it is sharp there. In EditKaro, `blur` again
makes only what is missing (`export` says so).

**How it works.** An AI model finds you in every frame (the better one, once you said yes to its licence, else today's: 107 MB,
downloaded once), hair and ears included; your camera doesn't
move, so the empty wall behind you is learned from the moments you moved aside. Where the model is not sure about a spot and it
matches that wall (an ornament by your neck), it is cut away; where the model is sure, nothing is. Your outline is grown a little
and softened, so your edges stay sharp. Today's model has weak spots: a raised hand in front of something dark can be blurred for a
moment, and a dark bag behind you can stay sharp; the better one keeps both right. **Your watch stays sharp with your hand** (EK-031): when
the model leaves something out right at your wrist, and that something is not in the learned empty room, it is put back, in that picture and
the next ones. The room is never put back: a shadow, a line along your arm or a spot that was never learned stays blurred. So a black strap
in front of something just as black can still go soft for a moment (look at `EDGE.jpg` before you say yes). Off: settings
`"blur_keep_wrist": false`. A copy made before this step stays as it is, so nothing long starts by itself; `blur <project>
--strength 0.51` (a hair more than 0.5) makes it again, with the step. One copy per recording, of only the stretches the edit uses (`resolve/media/<name>.blur.mov`, about 1-2 GB a
minute, and as much again for its parts, kept beside it for the next run until the clean-up); the next `export` points
the talking clips' picture at it. Your voice doesn't change. A saved video (`render`) and the storyboard stills show the
blur too.

**How long.** About 5 minutes for each minute of 4K 60 fps video in which you are on screen (0.055 seconds a picture on an RTX 3050
laptop card, with either model). A 16-minute review where clips cover a third of your talking: about 55 minutes, worked out from a
timed 3-minute piece (9 min 17 s); all of it would be a little more than an hour. The minutes are said before it starts, and corrected while it runs. On Windows the model
runs on your graphics card (an add-on of 25 MB, installed the first time into EditKaro's own cache folder; any make of
card); elsewhere, or with settings `"background_blur_gpu": false`, on the processor (about four times as long). Stopped
halfway, `blur` again goes on where it stopped; with nothing changed (same recordings, stretches and strength) it says
"nothing changed" in a second; if Resolve is holding the blurred copy it says "close Resolve, then run blur again" and
leaves nothing half-made. How strong: settings `"background_blur_strength"` (0 light - 1 strong; 0.5) or `--strength
0.7`, then `blur` again.

**By hand in Resolve, after a no.** For one place only, on the Color page: draw a Power Window (the circle) around yourself,
track it, and put the effect "Defocus Background" on the same node. The edge is soft and there is no automatic
outline: Magic Mask is only in the paid Studio version. (From Resolve's manual; not tried here in the free version.)

**The way back.** Settings `"background_blur": "auto"`: a busy room is blurred without asking, as from 1.2.0 to 2.2.0, the parts
under full-screen clips too (with `"background_blur_visible_only": true` only where you are seen). `--check`
looks at 8 moments of your talking clips and measures how much of the room around you is edges (posters, shelves,
things on the wall): a plain wall, its grain or a door frame is about 0 %, one poster and a cabinet 0.45 %, your room
4 %; from 0.3 % it counts as busy. `"always"` blurs even a plain wall; `"off"`: never, and you are never asked.

**The better outline model (switched on; its files come after one yes).** EditKaro has two outline models. The better one, MatAnyone-E, keeps
raised hands whole, its edge is calmer, and it doesn't take a bag behind you for a part of you.
```
python run.py blur --get-model             what it is, its licence, and how to say yes or no
python run.py blur --get-model --agree     your yes: 109 MB, once
```
- **Read this first: its makers allow only non-commercial use** (S-Lab License 1.0). A video that earns money is probably not that. The
  licence is on the makers' page (github.com/Shuyun-Wang/MatAnyone-E): you decide, and it is your responsibility. That is why its files are not part of
  EditKaro and never come by themselves: Claude asks you once, with the first blur. EditKaro changed the makers' model into another form
  (their licence allows that); the licence lies beside the files.
- **Your no:** `"background_blur_model": "rvm"` in `settings.local.json`. Today's model (free for every use) does every blur, and you are not asked again.
- **What it needs:** Windows, a graphics card with 4 GB, and a 16:9 recording. `python run.py gpu` says whether it is used. When it can't be (a
  vertical recording, no files yet, no room on the card), today's model does the work and one line says why. Was the card full? Close DaVinci Resolve
  and run `blur` again: only those parts are made again.

Before the long run both models look at the 12 hardest moments of each recording. Where the better one leaves out a part of you, or keeps a
piece of the room, you get close-ups in `blur/CHECK-<recording>.jpg` (the recording | today's model | the better one), and nothing stops.
**The way back:** `blur <project> --model today` for one video. The copies are then made again.

### export: the DaVinci Resolve files
```
python run.py export <project>                       # timeline.otio, timeline.xml, removed.otio
python run.py export <project> --estimate            # the size of the edit copies, in all six formats
python run.py export <project> --make-copies         # make the edit copies (Linux), then the timelines point at them
      [--codec dnxhr_sq] [--used-only | --full]
python run.py export <project> --originals           # point at your original files (Windows / macOS)
```
`--make-copies` cleans a noisy voice first (`voice`), so the copies carry the clean voice.
If Resolve shows the clips as "offline", try plain paths:
`EDITKARO_OTIO_PATHS=plain python run.py export <project>` (see [resolve.md](resolve.md)).

### resolve: open the edit in DaVinci Resolve (0.11.0)
```
python run.py resolve <project> [--no-launch] [--anyway]
```
Puts the latest edit into the EditKaro button, chooses how Resolve's Deliver page saves (an MP4 where your Resolve
makes one; on the free Resolve on Linux, which makes none, the best big format that fits on your disk, with the MP4
made afterwards), starts Resolve (`--no-launch`: you start it) and lists what is left for you: each purple card with
its time and what goes there, the yellow markers, dips to add by hand. In Resolve: Workspace > Scripts > EditKaro
makes the project, "v0 EditKaro - don't touch" and "v1 my edit" (see [resolve.md](resolve.md), section 5). A full edit
waits for its approved storyboard (`--anyway`: "just open it"). It runs `export` first when the Resolve files are
older than the cut, and stops when Linux edit copies are missing. Without Resolve it prints where to get it.

### final: your export -> the video you upload (0.12.0)
```
python run.py final <project>                  # find your export, check it, make the upload MP4 when needed
python run.py final --look                     # is any project's export ready? (Claude runs it when you start)
python run.py final <project> --file "<path>"  # your export is somewhere else
```
It looks in the folder the EditKaro button set (`output/<project>/final/`), then in Videos, Desktop, Downloads and
your home folder (a video newer than the handoff with the project's or a timeline's name, or about the edit's length).
A file Resolve is still writing is left alone. It makes `final/<project>-upload.mp4`: an MP4 export that is already
right (H.264 or H.265, AAC, -14 LUFS) is used as it is; another loudness gets its sound evened (the picture copied);
a big export from the free Resolve on Linux gets H.264 at YouTube's recommended rates (the NVIDIA encoder when it
works) and AAC sound at -14 LUFS, peaks at most -1 dBTP. The result is checked (length, loudness, peaks).

### learn: rules from what you changed in Resolve (2.0.0)
```
python run.py learn <project>                  # your saved timeline against EditKaro's: learn/learn.txt, changes.json
python run.py learn <project> --add 1,3        # the rules you said yes to, into rules.md
python run.py learn <project> --add 2 --as "<your words>"   # one rule in your own words
python run.py learn <project> --test           # the test video: its rules kept aside, nothing in the history
python run.py learn --parked                   # the rules kept aside
python run.py learn --unpark all               # (after the test) the rules kept aside into rules.md
python run.py learn <project> --snapshot "<file>"   # another saved timeline
python run.py learn <project> --asked "<your words>" --at "Beat 4" --stage "first storyboard"   # 2.1.0: a change you asked for
python run.py learn --findings                 # 2.1.0: what went wrong or right in every video, by kind, kept across videos
python run.py learn <project> --findings       # the same, after reading this video's files in
python run.py learn --findings --kind wrong_subject --person Hanuman    # only those
python run.py learn --progress                 # the measures, video by video
python run.py learn --rules                    # 2.1.0: every rule with its reach and record, and the rules to offer from patterns
python run.py learn --rules --yes 2 --as "<the rule in your words>"   # your yes to offer 2 (only a yes writes a rule)
python run.py learn --rules --no 2             # your no: never offered again
python run.py learn --rules --keep 12          # keep rule 12 as it is (after an offer to change it)
python run.py learn --rules --change 12 --as "<better rule>" [--reach kind:review]   # a better rule in its place
python run.py learn --rules --retire 12 --why "<why>"       # a rule that no longer fits (it stays listed, with why)
python run.py learn --rules --link 12 --kind too_much_broll [--reach every]   # give an older rule a record
python run.py learn <project> --against 12 [--why "<why>"]   # this video went against rule 12
python run.py learn --release-test             # the test video's findings may count towards patterns (--hold-test: back)
python run.py learn <name> --forget            # a made-up video (a test, a demo) out of the findings; never one still in output/
```
**Findings and measures (2.1.0).** Every video's files already say what went wrong or right: the critic's list (and the
checks it carries), the searches that came back empty or too broad, a place the judge left empty, your answers on the
storyboards, what you asked for in the chat or the studio, and what you changed in Resolve. EditKaro reads them (when
the critic finishes a round, after `learn`, after `learn --asked`, or when you run `learn <project> --findings`), keeps
one line for each in the B-roll library's database (`~/.cache/editkaro/library.db`, never on GitHub) and asks nothing of
you. Reading the same files again adds nothing twice. Each finding has a kind from one fixed list (`wrong_subject`,
`clip_swapped`, `search_too_broad`, `good` ...), who found it (a check, the critic, the judge, you, your final edit),
the video's kind, the person or place, what happened and what fixed it, and whether it is open, fixed, skipped or "on
purpose". Your own words get a kind from a few plain words; when none fits they are `other`, and Claude can name the kind
when it records them (`--asked "..." --kind layout_wanted`). The test video's findings are kept but marked, and are
left out of any pattern until you say so. `learn --progress` gives one row of numbers for each video: the critic's first
score, the musts, your asks per 10 minutes of video, how many places were filled and with how few searches. A number no
step writes yet (downloads per clip, the time the B-roll took, the rules that held) shows "-". **Nothing here makes a
rule by itself.**

**Rules with a reach (2.1.0, vision 011 phase 2).** The words of every rule stay in `rules.md`; their facts (the kind of
mistake the rule is about, its reach, how often it held or broke) are in the library's database, joined by the rule's
number. `learn --rules` lists each rule with its record, and the **rules to offer** (at most 5 a round; the same list
is at the end of `studio <project> --corrections`). An offer comes from a pattern, never from one correction:
the same kind of mistake (that reached you: open or skipped, not "on purpose", not fixed by the critic) in **2 or more
videos**, or in **3 places of one video**; the same kind at one person or film **twice** (a rule for that person); or your
own "always" / "every time" / "never" in your words (at once). Search and weak-place kinds are not offered (the search
memory and the library keep those). Each offer says its **reach**, the narrowest that fits what was seen (**every video**,
**kind:review** when every video seen was a review, **subject:hanuman**, **project:<name>** for one video), the evidence
(which videos and places) and what it would change (which helper is told what). Claude puts an offer into plain words with
you; only your yes writes it (`--yes N --as "..."`, into `rules.md` with its number and where it came from). A no is never
offered again. The test video's findings do not count until you run `learn --release-test`.
When two rules disagree, the first wins: what you said for this video, your preferences (`CLAUDE.local.md`), this video's
rules, rules for a person or film, rules for this kind of video, rules for every video, the playbook; the newer rule wins
within a reach. **Votes against:** your later change that undoes what a rule did (for example you cut more where a rule says
keep) counts one vote against it (also by hand: `learn <project> --against 12`); after 2, the round offers to change, narrow
(`--change 12 --as "..." --reach kind:review`) or retire it, or to keep it (`--keep 12`). A retired rule stays listed with
why. **Held and broke:** a rule that was in force when a video began (and fits it) held if its kind of mistake did not come
back in that video, and broke if it did; `learn --rules` shows both for each rule, `learn --progress` the numbers per
video, and a rule that broke 2 of 3 times is offered for a rewrite. A rule written by hand has no kind of mistake until you
say (`--link N --kind K`), so it is not counted. Which rules each helper is given is the next phase.
First, in Resolve, with your finished timeline open: **Workspace > Scripts > EditKaro save my edit** (it comes with the
EditKaro button; it changes nothing in Resolve). It saves your timeline ("v1 my edit") and EditKaro's ("v0 EditKaro -
don't touch") in a small file in EditKaro's cache folder (`resolve-snapshots`). (2.1.0: it tries three ways of writing it, reads it back, and the Console and `save.log` there say which worked, or why none did.) `learn` then compares them, through your
recording's own words: the stretches you put back (and which kind of removal they were: a retake, a silence ...) or cut
more (words, pauses, edges), the zooms on your face you took out, added or changed, every other clip (deleted,
swapped for one of yours, moved, shorter or longer, another moment of it, full screen or smaller, turned off, louder or
softer; a clip that only moved with your cut did not move), what you added yourself (clips, titles you typed, sounds,
music) and your markers (notes). A change made several times, or to most clips of a kind (most sound effects
deleted, every title 0.3 s earlier, punch-ins taken out ...), is a rule to offer, with what you did as its reason; a
change made once is listed, never a rule. Claude asks you about each rule; your yes adds it to `rules.md`, which every
later edit reads (the planners, polish, the critic). A rule offered again in a later video says "also in: <the other
video>" (the history is in EditKaro's cache folder). Without EditKaro's timeline in the Resolve project, the Resolve
files stand in for it. `final` reminds you to save your timeline when it hasn't been saved (settings `"learn": false`:
no reminders).
**Who is on screen (EK-035).** In a gaming video and with two recordings `learn` also compares who is seen. The report has a part for it:
```
Who is on screen (you changed 3 places)
- 2:15 your face stays small. EditKaro had made it large for a smile.
- 6:02 your face stays small. Again for a smile.
- 9:30 your face is large, 2 seconds. EditKaro had left it small: a shock.
```
Each change is told once, with its time in your finished video and EditKaro's reason, also when you cut the video shorter in between. It
sees: a large face you deleted, switched off, made longer or shorter, moved, or made yourself (your own zoom to the webcam, or the webcam
cut out and enlarged); which of two recordings is seen; the small picture in another corner, bigger, smaller or gone. Under half a second is
no change. Where your own picture covers everything, nothing is said about what is under it. When you made a compound clip, EditKaro can't
look into it: it says "something else is on the screen" and learns nothing there. The same for a picture that you move by hand inside one clip
(keyframes): Resolve doesn't tell that to anybody. When something private on your screen that EditKaro had blurred can be read
again, you get a warning before you upload.

*From a change to a rule.* One change is never a rule. The same change at **3 places**, or in **2 videos**, gives an offer in plain
words, with its reason: "Don't make my face large for a small smile, in gaming videos. Yes or no?" Three faces taken out for a smile, a laugh and a shock are
three different things, so no offer. When you did the opposite too, there is none either. It speaks only for that kind of video
(gaming, tutorial or podcast).
After your yes the **next** video of that kind does it by itself, and its storyboard says why: "You smile (M02): your face stays small (your
rule R12)". What it can follow by itself:

| You change | The rule it can become |
|---|---|
| a large face taken out, or made | no large face for a smile (a laugh, a shock ...), or always one |
| a large face longer or shorter | it stays about 2.5 seconds (from 1 to 4) |
| another movement to your face | jump, glide or creep to it for a laugh (a shock ...) |
| the small picture in another corner, bigger, smaller, gone | that corner wherever you don't work there; that size (20 to 50 % of the height); your screen alone |
| your screen where EditKaro showed your face | your screen there: the opening, a joke, the goodbye ... |
| both side by side taken out | not when both laugh (at the start, at the end ...) |
| the one who listens: taken out, or shown | less often (once a minute at most), or more often (every 10 seconds at most) |
| a view that stays longer | every view stays at least so long (3 to 8 seconds) |

Everything else is a written rule: the offer then says "Claude will watch for it". The limits stay: never more than three large faces a
minute, never over what the game's characters say, never your small picture over the place where you work. What you ask for at one
place ("Beat 7: my face large") is stronger than a rule. Change your mind: `learn --rules --retire 12 --why "..."`, and the next video is made as before;
`--change 12 --as "Let my large face stay 2 seconds"` takes a new number over (with other words only Claude reads the rule, and it says so).
All of it off: settings `"learn_views": false`. Your edit in Resolve is only read, never changed, and a video you already have is never
changed by a rule.
**What you ask for in the chat (2.1.0):** every change you ask Claude for (at the plan, at either storyboard, after you
watched the edit in Resolve) is kept too, with the line it was about (`learn --asked`), in the project's folder (never
on GitHub). When you wrap up a video, Claude looks at those and your other changes together and offers a rule only for
what you did again and again, or said "always"; your yes puts it in `rules.md`, which stays on your computer. Only
what you say should be EditKaro's default for everyone goes into EditKaro itself.
**Fixes to EditKaro wait too (2.1.0):** while a video is being edited, Claude changes only that video's files. A bug
or something EditKaro can't do yet is written in the project's `later.md` and named to you in one line; Claude goes
around it for now. When you wrap up, each line is offered as a new task (in Vishwakarma-HQ), built after your yes. Only when
the edit can't go on without a fix does Claude ask: "fix it now (about N minutes) or go around it?"

### cleanup: free the disk after your export (0.12.0)
```
python run.py cleanup <project>                     # what each choice deletes and keeps, with sizes (deletes nothing)
python run.py cleanup <project> --keep-edit --yes   # the big files go; the edit can be built again
python run.py cleanup <project> --all --yes         # everything but the final video, credits.md, project.json
```
"Keep the edit" deletes the edit copies, saved videos, the check sound, listening tests, left-over work folders, your
Resolve export once the upload video was made from it, and the B-roll downloads only this video uses (shared ones
stay). It keeps the plan files, so `export --make-copies` can bring the edit back. Your recordings are never touched;
a folder linked from another project (`resolve/media`) loses only the link; an export `final` hasn't seen yet is never
deleted. Claude runs it with `--yes` only after you said yes.

### post: YouTube, Facebook, and the Instagram teaser (0.13.0)
```
python run.py post <project> --check                     # check Claude's texts (final/post-texts.json)
python run.py post <project> [--teaser "<teaser.mp4>"]   # final/post.json for PostKaro, and its "Post it" link
```
The long video (`final/<project>-upload.mp4`) goes to YouTube as a normal video (title, description with chapters and
the clips' credits, tags) and to your Facebook Page as a normal Page video. The teaser (a vertical clip ClipKaro makes
from the finished video) goes to Instagram only: PostKaro holds it until the YouTube video is uploaded, puts the
video's link where the caption says `{youtube_link}`, and posts it at least 15 minutes after the video. Needs
PostKaro 0.11 or newer. Chapters are written by transcript line (`L23`) and turned into the finished video's times; if
you changed the timing in Resolve, `post` says so: check them.

### keep and remove: your changes
```
python run.py keep <project> 4,12                   # bring back removals #4 and #12
python run.py remove <project> 31.2-33.0            # remove a stretch (raw recording seconds)
python run.py remove <project> 1:31.2-1:33          # the same, in minutes:seconds
python run.py remove <project> 0:05-0:06.5 --part 2 # a time inside part 2's own file
python run.py remove <project> 4                    # take #4 out again after a keep
      [--reason "why"]
```
Then `cut`, `render`, `export` and `qa` again.

### move: a part you recorded again, in its place (1.1.0)
```
python run.py move <project> L104-L118 --after L25   # lines L104 to L118 play right after line L25
python run.py move <project> L104 --before L20       # line L104 plays just before line L20
python run.py move <project> --list                  # in which order the stretches of your files play
python run.py move <project> --undo                  # everything back in recording order
```
For a passage you recorded again later, often a separate file after the goodbye: Claude moves the new lines right
after the old ones, so they are found as a retake and the best lines of both stay (the last take wins, line by line).
`takes` points at such a file by itself: `[AFTER THE GOODBYE]` (a new file recorded after "bye bye") and `[RECORDED
AGAIN?]` (a later file says the same lines again).
- The recording is cut in the pauses, never inside a word. Your files are not changed or copied.
- Nothing is transcribed again; `takes` runs again by itself. Line numbers change after a move.
- Move before the takes are decided: a `cut.json` that already exists no longer fits (`--force` keeps it aside as
  `cut.before-move-<time>.json`).
- In Resolve each stretch is a clip of your original file, so a moved part plays from the right place in it.

### sample: "Try the sample"
For a first try, or to see on a new computer that everything works. No recording, no YouTube login, no Resolve needed.
```
python run.py sample              # start it: its words written down, its mistakes found (project "sample")
python run.py sample --check      # how good the edit is, against the known answers
python run.py sample --pictures   # after the cut: the four pictures that come with it, over their words
python run.py sample --again      # from the beginning (the old one is kept aside)
python run.py sample --again --listen   # no NVIDIA card: let your processor write the words down after all
```
- **What it is:** EditKaro's mascot talks for a minute and a half in Hinglish, with mistakes made on purpose: a line said three times, a sentence that
  stops halfway, "ek minute, phir se", a six-second pause, a stutter. The voice is a computer's. Say "try the sample" and Claude edits it as it would
  edit your video.
- **`--check` knows the right answers,** because a program made the recording. It listens: in the seconds of a mistake nothing may be heard any more,
  and in the seconds of a good line nothing may be missing. Before the cut it says which mistakes `takes` found.
- **No NVIDIA card?** The words that came with the sample are used, and it says so: a processor needs 3 to 15 minutes to write them down. For your own
  video that wait is real, about twice as long as the video: [requirements.md](requirements.md).
- **What it can't show:** a drawing is not a person. The room behind you blurred, your gestures, words behind your head, and the search for film clips need a
  real recording: the README's moving pictures show those.
- **What it learns about you: nothing.** The project is marked as a test. Delete `output/sample` when you like.
- Where its voice, its pictures and everything else come from, with each licence: `sample/LICENCES.md`. `sample/make_sample.py` made it.
- Your own project is called "sample" already? This one becomes `output/editkaro-sample`.

### arrange: "Story order", your video by topic (only when you ask)
Say it with your request ("put it in a better order", "story order") or later, before the B-roll. For a talk where a
thought about the first topic comes at the end, or a video recorded in several parts.
```
python run.py arrange <project>            # the offer: a short list, nothing changes
python run.py arrange <project> --approve  # your yes: it plays in that order, the cut is made again
python run.py arrange <project> --undo     # back to the order you recorded
```
- **What you get:** the lines of a topic play together, a later thought right after the lines it adds to. The opening can be 3 to
  6 short lines from different topics, like a trailer, before your TV beep.
- **You see it first:** at most 12 lines, in the plan before the edit: which topic plays when, what joins it from elsewhere (with the
  time in your own recording), and the opening's lines. Without your yes nothing is ever moved.
- **How:** the helper that reads your lines names the topics. Code makes the order: every line you kept plays once, no
  sentence is split, and your take decisions go along. It checks that exactly the same words are in the video afterwards; if not,
  everything is put back. Your files are never changed.
- **Lines that no longer fit** ("as I said before", "one more thing", "the last point") are listed, so Claude can take the words out
  or leave the line where it was. The words it looks for: `data/order_words.txt`; add your own.
- Line numbers change after your yes (Claude renumbers the plan and the reader's marks). A B-roll plan or a finishing plan made for the
  other order no longer fits: `--force` puts them aside.
- `output/<project>/arrange.json` holds the offer. The storyboard says at the top that the video was arranged.

### shorten: "Make it 10 minutes" (only when you ask)
Say the length in your first message ("edit this video, make it 10 minutes"). Later works too, but then the clips of the lines that go were
searched for nothing.
```
python run.py shorten <project> --to 10        # you asked for 10 minutes (also 10:30); one reading, nothing changes
python run.py shorten <project>                # the list: what could go, the least important first
python run.py shorten <project> --open         # the same list as a page with a tick box a row
python run.py shorten <project> --keep 2,5     # those two stay (--take 7: that one goes as well)
python run.py shorten <project> --approve      # your yes: the ticked parts go, the cut is made again
python run.py shorten <project> --undo         # back to the full version (--no: before your yes)
python run.py shorten <project> --full         # the whole edit for the full version too: a second project
```
- **The list** says what each part is, where it is in your own recording, why it can go and how long the video is after it. The
  length is what plays: with the hook and the TV beep at the start, and the last frame and outro at the end.
- **The order:** first what you say twice, side stories, one example of many and slow ways into a topic. Code adds them up, the lightest first,
  until your length is reached, then puts back what isn't needed for it. "10 minutes" may come out as 10:12.
- **Never on the list:** the opening, the goodbye, the lines your hook plays, and what you said must stay. A joke's setup and its
  punchline, a question and its answer go or stay together. A part starts and ends where a sentence does.
- **A real point is never ticked for you.** When the rest isn't enough, it says "11:30 is the honest limit" and what more would cost.
- **Your yes counts only for the list you saw.** If the cut changed since, you get the new list first.
- **After your yes** the short version gets the B-roll, the storyboard and the finishing touches. The full version stays next to it: in
  Resolve the timeline "full version - only the mistakes out" (your clean cut and the hook, no B-roll), and
  `resolve/timeline-full.otio` to import by hand. A later change to the cut reaches both.
- `keep #12` brings one part back like any other cut (review.md: "taken out to make it shorter, on your yes").
- It doesn't speed up your voice, and it can't make a video longer.
- Files: `output/<project>/shorten.json` (the list), `cut.full.json` and `timeline.full.json` (the full version).

### qa: the automatic check
```
python run.py qa <project>
python run.py qa <project> --listen     # 0.8.0: also hear every join again, and check picture and sound are in sync
```
Writes `qa.txt`: FAIL (fix first), check (look at it), ok. Every `qa` also checks that your voice keeps its level
where one take meets the next (a jump of 6 dB or more: said louder or softer the second time). `--listen` is the
check of the finished file, like an editor watching the export: the sound around every cut is written down again by
the speech model (a word cut in half, a missing word, a stray piece of a removed word are listed), and pieces spread
over the video are matched against your recording, sound and picture (more than a frame off is a FAIL). It takes a
minute or two on the graphics card; its results stay in `qa` until `clean.mp4` changes.

### Captions (0.8.0)
Every `render` writes the captions as subtitle files: `clean.srt` (for clean.mp4), `preview.srt` (for preview.mp4,
with the cold open first) and, with `export`, `resolve/captions.srt` (in Resolve: File > Import > Subtitle, then drag
it onto the timeline). Upload the `.srt` with your video on YouTube (Subtitles > Upload file): viewers can switch it on
or off, and YouTube reads it. Lines of at most 42 letters, two at most, broken at pauses, sentence ends and commas.
**Burned in** (part of the picture): `render <project> --captions` (or `--no-captions`); by default only vertical
videos get them (they play muted in feeds), settings `"burn_captions"`.

**The caption check (1.0.0).** `python run.py captions <project>` prints every caption line as viewers will read it,
with the second of your recording it comes from. Claude reads it like a viewer before the edit goes to Resolve and
fixes only real mistakes (a film's or actor's name, an English word written as a Hindi look-alike, years and amounts
as digits) with `fixword <project> "wrong" "right" --at <second>`; a name it isn't sure of is left alone and listed
for you. `captions <project> --write` writes the `.srt` files again (`export` and `render` do it too).
**Hinglish spelling (1.0.0):** when the Hinglish speech model wrote your words down, the captions spell its common
words the way creators type them: "nahi" not "nahin", "accha" not "achchha", "kyunki" not "kyonki". The transcript
itself is not changed. Settings `"captions_respell": false` keeps the model's spelling.
**The names check, early (2.1.0).** `python run.py captions <project> --names` needs no cut: it lists, from your words,
every name (a capital letter in the middle of a sentence, or a person or film the video is about) and every number
(digits, "do hazaar"), grouped with the times they are said ("Ravan x7: 0:12, 1:40 ..."), and the `fixword` line to
fix one. Claude shows it right after `takes` and asks once, "Any of these written wrong?", so a wrong name or capital is
fixed before the B-roll and polish plans are made. The check at the end stays; it then finds nothing new. Settings
`"names_check": "end"` moves it back to the end. A name you corrected in an earlier video of the same game or series is already right in
that list (EK-033, `unclear`). `broll --check` also says, one line a name, when a person or character
you talk about has no picture planned (`NOTE Sita (said at 3:12, 5:40): no picture planned`): a hint, never a stop.

### unclear: the words that were hard to hear (EK-033)
```
python run.py unclear <project>                          # find them (seconds) and make a list of at most 8
python run.py unclear <project> --open                   # the page: play a line, pick a guess or write the word
python run.py unclear <project> --fix "W1=Jatayu" "W3=not me" "W4=leave"      # the same answers in the chat
python run.py unclear <project> --fine W3,W5             # Claude read them: right as they are, off the list
python run.py unclear <project> --guess "W1=kam hai / kam thi"   # what Claude thinks it may be, from the sentence: two buttons on the page
python run.py unclear <project> --undo                   # what was put right by itself goes back
python run.py unclear <project> --game "Lanka 2"         # what the video is about (--series): corrected names are kept for the next one
python run.py unclear --names                            # the names kept; --forget "Jatayu" takes one out
python run.py unclear <project> --listen                 # before the list: a second speech model hears those places too, and its words become guesses
```
In a game stream, with a loud game or bad sound, some words are written down wrong. After the cut EditKaro looks for them:
1. **Which words?** The speech model says how sure it is of each word. That alone is a weak sign, so small words ("hai", "to") don't count, and
   a **clear recording gives no list at all**.
2. **What the video knows.** A name it is about, only spelled another way, is written right by itself, and you are told. A line the game writes on the
   screen itself is not asked.
3. **The list,** 8 rows at most, the words most people read first: the title and the opening, then names and words on screen, then the captions. The same
   word is asked once for all its unclear places.

**The page:** press Play (Space), hear the line, click one of the guesses (up to two) or write the word, Enter for the next row. "Leave it": right as it is. "Not
me": the game or somebody else talks there, so that line gets no caption (it stays in the transcript). Then Send, once.

**Your word goes everywhere:** the captions, the transcript, the words on screen, the joke texts, the plans that point at that word, the title and the
YouTube texts. It stays when the edit is made again, also when the words are written down again.

**Nothing waits for you.** The edit goes on while the page is open. No answer: every word stays as it was heard. You are asked once a video, never
twice about the same word, and not again about the same moment in another video made from the same stream. A place with a "no" in it ("nahin", "don't") is never changed by itself.

**A second model (`--listen`)** is not used by itself: on a real stream it heard the same at only 5 of 31 places, and nothing at all at 17
([research.md](research.md), "Unclear words"). Asked for, it should need about a minute on an NVIDIA card (not measured yet) and one to five minutes a place
without one; its model is 0.8 GB, once.

**The next video of the same game or series:** a name you corrected is written right by itself, right after the retakes are found, and you are told in one
line: `Put right as you told me last time (Lanka 2): Chatayo -> Jatayu (2 places)`. Only names, only in that game or series, never an ordinary word
("call" stays "call"). The names stay on this computer. EditKaro knows the game from project.json `"game"` or `"series"`, or from the title once it
knows the game. Settings: `"ask_unclear_words"` (8; `0` = never asked), `"remember_names"` (`true`).

### style: the style card (Phase 2)
```
python run.py style movie-review --add "https://www.youtube.com/@Channel"   # a channel you confirmed
python run.py style movie-review --list --videos 3     # its latest long videos (no Shorts, no live streams)
python run.py style movie-review --list --best         # 0.9.0: its most-viewed long videos instead (of the latest 60)
python run.py style movie-review                       # download small (480p), measure, make Claude's packets
python run.py style movie-review --card                # the card; the downloaded videos are deleted
python run.py style movie-review --show | --confirm | --override memes.per_min=0.5 --why "..."
```
Heavy (downloads, the speech model, the picture models): one video at a time, about 3-6 minutes per 10-minute
video. With `"separate_voice": true`, also about 6 minutes per 10 minutes of sound to split the voice from music and
effects; that needs about 9 GB of free memory (its model alone uses 6.4-8.4 GB), so it is off by default; with too
little free it is skipped and the card says the effects weren't measured (`--redo sounds` measures them later). Between `style` and `--card`, Claude's `editkaro-style-analyst` helpers read each video's packet
(`styles/<niche>/work/<id>/input.txt` and its contact sheets) and write `labels.json`. What is kept: the numbers,
the labels and small contact sheets, in `styles/<niche>/work/` (never committed); the card itself
(`style.json`, `style.md`, `sources.json`) is committed. The first run downloads the picture models (about 450 MB
in all) into `~/.cache/editkaro/models`.

**A gaming video has a card of its own (EK-037):** `python run.py style gaming`. Give it single videos by their links (or files on this computer):
```
python run.py style gaming --add "<link or file>"        # once for each gaming video you like (2 or more)
python run.py style gaming                               # measure (every picture is looked at: on the processor about twice as long as the video)
python run.py style gaming --card                        # the table: EditKaro now | these videos | what would change
python run.py style gaming --confirm 1,3,4               # your yes to these lines ("all"; without lines: the table again)
python run.py style gaming --override face_times=1.7 --why "softer"     # another number, then --confirm 4
python run.py style gaming --override face_times --off   # this line as before (--off alone: all)
python run.py style gaming --compare <project> --from 3:00 --to 5:00    # a stretch twice, side by side (at most 4 minutes)
```
It measures how often, how large, how long and how fast the player's face gets large, the game coming closer, memes, joke captions, stopped pictures
and black cuts. A line with too few examples says "too few to tell" and stays as it is. Only videos you begin after your yes follow it; the
storyboard says so in one line. What you say for a video, your rules, your preferences and your own settings are always stronger. All of it:
[phase-2-style-card.md](phase-2-style-card.md), section 11.

### broll: B-roll (Phase 3)
```
python run.py broll <project> --plan     # face check + the planner's input (Claude plans: plan.json)
python run.py broll <project> --check    # the plan's words are found and kept; fields; clashes
python run.py broll <project> --sketch   # 2.1.0: each planned picture as a purple card in its place (the storyboard before B-roll)
python run.py broll <project> --steps    # 2.1.0: no search: every place's need (who, doing what, where) and its search steps
python run.py broll <project> --research # 1.5.0: the researchers' inputs, 3 subjects a file (Claude researches:
                                         #   broll/research/research-NN.json); --research --check checks them
python run.py broll <project> --research --dry   # 2.1.0: no helpers, no downloads: place by place what the library already
                                         #   covers and what would still be searched on the internet
python run.py broll <project>            # search, find the moments, contact sheets (Claude judges)
python run.py broll <project> --again [P6,P8]   # search again (all items, or the ones named); judges look again
                                                #   (1.1.0: only at the items searched again; the other answers stay)
python run.py broll <project> --turned-down     # 2.1.0: places whose library moments the judges turned down are
                                                #   searched on the internet now (the judges then look again)
python run.py broll <project> --look P14        # 1.2.0: no new search; the judge looks through every shot of P14's
                                                #   best official (or your linked) video: "it IS in that trailer"
python run.py broll <project> --place    # the chosen pieces at full quality on V2, markers, todo.md, credits.md
                                         #   and how much of the video your face is on screen (a number, no rule)
python run.py broll <project> --place --draft   # EK-017: small copies stand in for the sharp clips, so polish and the critic
                                                #   can start at once
python run.py broll <project> --sharp           # EK-017: ... meanwhile: the sharp clips fetched and put in their places
                                                #   (export, render and resolve wait for them)
python run.py broll <project> --fresh [--dry]  # EK-024, "fresh footage": every title of this video is checked now, whatever its
                                                #   date (--dry: only say what would be fetched)
python run.py render <project>           # clean.mp4 and preview.mp4 (B-roll and placeholder cards)
python run.py export <project>           # V2 in the Resolve files, marker lengths, candidates.otio
python run.py broll --library [--clean]  # the asset library (as `library`); remove expired / over-the-limit items
python run.py library                    # 010: what the B-roll library holds: sources, moments, people and films,
                                         #   where they were used, the space, files missing from disk
python run.py library --to-json          # 010: index.json and the maps written from the library (an older EditKaro
                                         #   reads them: the way back)
python run.py library --move --dry       # 010: what the move from index.json and the maps brings in (writes nothing)
python run.py library --check [--deep]   # 010 phase 2: which files are missing, unknown or damaged (--deep reads every
                                         #   checksum again; nothing is deleted, no record is forgotten)
python run.py library --space            # 010 phase 2: the space by kind (360p copies, pieces, pictures, GIFs ...) and the
                                         #   20 biggest sources
python run.py library --clean [--yes]    # 010 phase 2: lists what could be deleted to free space; --yes deletes exactly
                                         #   that list (only after you said yes; never a record)
python run.py library --keep <source>    # 010 phase 2: never delete this source's files (--unkeep: as before)
python run.py library --low              # EK-018: the low-quality sources, with why, and the better copies found
python run.py library --low <source> --why "filmed in a cinema"   # mark one yourself: its name (yt:...), some words of its
                                         #   title, or its link (--not-low <source>: never call it low)
python run.py library --tree --dry       # EK-023: what would be sorted by type, franchise and title (writes nothing)
python run.py library --tree             # EK-023: a copy of the library first, then sort what is new, and show the tree: clips
                                         #   per branch, what has no branch yet, who needs more or better clips
python run.py library --tree --undo      # EK-023: take the sorting off again (--again: ask about every title once more)
python run.py library --put <source or title> "<title (year), franchise or type>"   # EK-023: put it right by hand: that always wins
python run.py library --sort-titles         # EK-031: the clips no code could sort, in packets for Claude's helpers (--dry: how many)
python run.py library --sort-titles --take  # EK-031: check the helpers' answers and put the sure ones on their shelves (--dry: only show;
                                            #   --from <folder>: answers that lie in another folder)
python run.py library --sort-titles --undo  # EK-031: take all of that off again
python run.py library --fresh            # EK-024: which titles were checked for newer official footage, when, and the next date
python run.py library --fresh "Ramayan (1987)"   # EK-024: check one title now and list what is new (fetches nothing)
python run.py library --clearer --dry    # EK-024: moments you have only from an unofficial video that an official video of the
                                         #   library shows too, the very same pictures (without --dry: prefer those from now on)
python run.py library --clearer --undo   # EK-024: forget those pairs again (--not-same <source>: only that source's)
python run.py library --who <source or link> "Hanuman (Dara Singh) in Ramayan (1987)"   # EK-024: the name you gave a link
                                         #   (--file <video> when the library has only the link; "none": take it off)
python run.py library --searches [--person NAME]   # 011 phase 5: the B-roll searches that worked and failed, by person
python run.py library --history <video or person>  # 010 phase 4: where each clip went (line, layout, why) and what happened
                                         #   to it (approved, replaced or removed by you, flagged, kept in your final edit)
```
**010, the B-roll library remembers.** Everything EditKaro learns about a clip, a GIF or a picture it found (where it
came from, its title and licence, the moments in it, its shots, which video used it where) is kept in one file,
`~/.cache/editkaro/library.db` (settings `library_db`), next to the downloads folder, not inside it. The videos and
pictures stay in the downloads folder. Deleting downloads (`cleanup`, `broll --library --clean`, or by hand) deletes
the files only: what was learned about them stays for every later video. Only a site's own terms remove a record
(TMDB's pictures after 6 months). The first time it runs, EditKaro moves the old `index.json` and the maps into it by
itself, compares everything, and keeps `index.json` as it was (and a copy, `index-before-library.json`). A copy of the
library is made before every B-roll search and `--place` (`library-backups/`, the last 5).

**Files that come and go (010, phase 2).** The library keeps a list of the files on this computer (size, length, a
checksum). `library --check` shows what is missing, what nobody knows and what is damaged. `--deep` also reads every
file again to check it is whole (a few minutes on a big library). A missing file never loses its record. When a clip is
needed again: if its full-quality piece is there it is used; if only a whole video file is there, the piece is cut from
it; if only the small 360p copy is there, just those seconds are fetched again at full quality; if nothing is there, the
video is fetched again from its saved link and checked that it is the same video (the same length, the cuts where they
were), and when it is not (someone uploaded it again, changed), its moments are marked "times may be off" and a judge
looks at it again. A video is marked **gone** only when the site itself says so (private, removed, not available): never
after a network error, a time-out, YouTube's "confirm you're not a bot" check or a wrong login. A gone video keeps its
record and moments, a piece still on disk still works, a place that needs it is searched again for another source, and
the site is asked again after 30 days (some come back). `library --space` shows where the room goes. `library --clean`
lists what it would delete and deletes nothing until you add `--yes`: first the 360p copies of videos unused for 60 days
(they come back in a minute when needed), then sheets and thumbnails, then the pieces of videos you already cleaned up.
It never deletes a file a project in `output/` still points at (Resolve would show it offline), a clip used in 2 or more
videos or kept in a final edit, anything you marked with `library --keep`, or any record. Past `asset_cache_gb`, `broll`
says so in one line and suggests `library --clean`.

**The library first (010, phase 3).** Before the internet is searched, every place of a new plan is asked of the library:
"have I already found a moment that fits this person (or film) and this mood?" For every place the order is: **1. the
library**: a place with a good moment goes to the judge with its best 2 or 3 library moments, and gets no internet
search; **2. the internet**, as before: a place with no good moment, or whose library moments the judge turned down
(`broll <project> --turned-down` searches those right away, and the judges look at the new sheets); **3. you**: the
purple card and the to-do list, as before. The library never stops a search that is needed; it only skips one whose
answer it already knows. How the moments are chosen: the person and what is linked to them (a character's actor, a film,
other spellings, Hindi letters), the words of what happens (with related words, Hinglish too: `data/library_words.txt`,
for example `pyaar = love = romantic`), the fit (the video's mood, close or wide, long enough for the line, not marked
bad; a scene of a named film must come from that film), and what happened before: a moment used in one of your last 3
videos moves down a little and says so, one a judge passed over before says why, nothing is ever hidden because of it.
Names are matched as whole words and by kind: a person is looked for in who is on screen, never in the words of what
happens, a film only in a source's title, and a name with a colour or a title in it ("Mighty Thor", "Black Widow") must
match whole. A source gone from the internet with nothing left on this computer is never offered (its place gets the
normal search, and the source that stands in for it is noted in the library). A person whose places all have a good
moment needs no researcher (`broll <project> --research` says so); the others' researchers are told "ALREADY IN YOUR
LIBRARY: ..." (earlier research on that person, the sources and moments by mood, what is gone, the places already covered)
and search the web only for what is missing. What the researchers find is kept in the library for every later video.
`broll <project> --research --dry` shows all of it without running anything. Settings: `"library_first": false` =
the research exactly as before (every person researched, the library only as a pool). The moments are also found by
what they mean (2.1.0): a line in other words or in Hinglish ("Ram aur Sita ka pyaar") still finds "a romantic moment
in the garden"; the closest in meaning comes first among the moments that fit, and the judge's line says `meaning 0.62`.
`"library_meaning": false` = words alone.

**The library gives its best (EK-018).** A low-quality library clip never takes a place by itself: a better copy of the
same moment is searched first, official uploads first. Only when nothing better is found does the low one go to the
judge, as the last candidate, marked "LOW QUALITY ... only if nothing better". Low means: a picture under 480 lines, a
soft one, another channel's watermark, or filmed in a cinema hall. The first three are measured. A cinema recording is
known from its title, from the judge who saw it, or from you: `python run.py library --low <source> --why "filmed in a
cinema"` (a link works too, even before the clip is in the library). `library --low` lists them all, and which better
copy was found for each. Nothing is deleted. Your own link for this video keeps its place: you chose it. When a
low-quality clip still ends up in the edit, the critic is told. `"library_low_last": false` = as before.
A place also counts as covered only when the moment is surely that person: the full name, or the character in the right
film. One shared first name, or another role of the same actor, is not enough. And before the internet is searched, the
library's own videos whose titles name the place's film or person are looked through ("IN YOUR LIBRARY, by title").

**The library as a tree (EK-023).** You make film reviews, anime reviews and gaming videos, so the library is sorted like this:
**type** (movies and shows, anime, games), then **franchise**, then **title**, then **character or person**. These are labels, not
folders: no file moves, and a crossover film sits in both its franchises.
- **Once, by you or Claude:** `python run.py library --tree --dry` shows what would go where and writes nothing.
  `python run.py library --tree` makes a copy of the library, sorts, and counts everything before and after: if anything but the
  labels changed, it puts all of it back. After that, new clips are sorted by themselves during every edit.
- **What it does for a video:** a place that names a title gets the clips of that title first, then of its franchise, then
  everything. It only goes wider when the nearer branch has nothing good. The judge reads "of Ramayan (1987)" or "ANOTHER
  FRANCHISE than this place asks for".
- **The same character in several versions.** Ram of the 1987 series, of a new film and of a game are one character with three
  versions. A place about the film never gets the game's clip or the other actor's. A place that names no title may use all.
- **What it is not sure of stays "not sorted yet".** It is listed, and still looked at for every place, so nothing hides. Put one
  right by hand: `python run.py library --put yt:abc123 "Ramayan (1987)"`, or a whole title: `--put "Lanka Fighters (2023)"
  games`. Two franchises: `"A franchise + B franchise"`. `none`: it belongs to nothing. `auto`: forget what you put.
- **Titles that only a person understands (EK-031).** "Hanuman burns Lanka, the last episode" names no title, so code leaves it. Say
  "sort my library": `library --sort-titles` writes such clips in packets of about 150 (the title, the channel, who was seen, what
  happens), one helper reads each packet, and `--take` checks the answers:
  - a title that is new to the library must be known to TMDB or Wikidata, by its name and year; a title nobody knows, two films of one name,
    or a "not sure" stays unsorted. Works without a TMDB key too, then slowly (Wikidata wants about a second for each question);
  - what you put by hand is never changed. A service that is down: the clip waits, and the next `--take` asks again;
  - **fan dubs** (fans' own voices over a scene; an official Hindi version is none) and **reactions** become the last choice, like a clip
    filmed in a cinema: `library --low` lists them, `--not-low <clip>` takes one back;
  - a copy of the library first (`before-titles-...`), everything counted before and after, `--sort-titles --undo` brings it all back.
  Each clip is read once, ever. At the end of a video `final` says when 30 or more new clips wait.
- **Pictures from TMDB** go by the film's number in their name, not by their words: "Ramayan (poster)" may be another film of that name.
- **Thin branches,** at the end of the tree: the people and characters of your videos with no clip, only low-quality ones, no
  official one, or only clips you used in your last 3 videos. A list, nothing is searched.
- **Your own franchise names:** `data/franchises.txt`, one line each (`Marvel Cinematic Universe = MCU`).
- **The way back:** `--tree --undo` (what the helpers read goes too), or settings `"library_tree": false` (the labels stay, nobody uses them). The copies are in
  `~/.cache/editkaro/library-backups/` (`before-tree-...`; the first one is never deleted).

**Newer and clearer footage (EK-024).** The library keeps what it knows, so without this it would show the same old clips when a
studio has just put out a better scene.
- **New videos of your titles.** At the B-roll search, the films, shows and games of your video are checked for official videos
  that came out since the last look: every 7 days for a title that is new (18 months), every 30 days for the others. It asks TMDB's
  list of official videos and the studio channels' own news lists: a few seconds, no video page is opened. What fits a place goes
  to the judge **beside** your library's clips, marked `NEW, out 17 Dec 2026`. At most 2 a title and 8 a video. Interviews, red
  carpets, Shorts, song texts and adverts that are only a slogan are left out.
- **"Fresh footage"** in your message: every title is checked now, whatever its date (`broll <project> --fresh`).
- **In a hurry?** "quick B-roll" checks nothing.
- **From low to official.** Each clip has a step: low quality, clear but not official, official. A character of your video whose best
  clip is not official yet is searched again in **every** video that names it, until there is an official one (at most 6 a video).
  `library --low` says how far each one got: `low quality (found 24 Dec 2026) -> clear, not official (3 Jan 2027)`.
- **The clearer one is added, never swapped in.** Your old clip keeps its file, its record and its story. It is only offered less.
- **The same scene, or not.** A clearer clip takes an old one's place in later videos only when it is the very same shot: the
  pictures are compared one by one (`library --clearer`), or the judge says so. The right person in another scene is never called
  the same. When it is not sure, both are offered.
- **Your own links keep their names.** A link you give for a place is kept with the character, the actor and the film of that place, so
  "which clip did I give for Hanuman?" has an answer later.
- **When nobody answers** (no internet, a list that is down), the search goes on with your library, and it is asked again next time.
- **The way back:** settings `"library_fresh": false` (no checks at all) and `"library_climb": false` (no steps, no clearer copies).

Where things come from (in order, per item): your own links first; the film you review (its official trailers and
teasers on YouTube, TMDB stills), a film you name (that scene on YouTube, its trailer), a person or a painting
(Wikimedia Commons), a place or a thing (stock video, then Wikimedia), a joke (your meme folder; otherwise a GIPHY
GIF, or a GIF slot, a blue marker). **1.2.0, the ladder:** when nothing official shows a film's or a person's moment
clearly, fan edits and scene packs of that character or actor come next, then GIFs from GIPHY (with its free key),
then pictures, then a purple card. Each found video's quality is measured once (its height, sharp or soft, a channel's
logo in a corner): the judge reads it and prefers a clean, sharp clip. An exact scene not found clearly also gets a
sheet with every shot of its best official video, so the judge finds a moment the search missed.
Other creators' reviews and reactions are never used. A weak or unsure match is never placed: it gets a purple
marker, a `todo.md` line (1.2.0: with ready search links: YouTube, GIPHY, X, Google Images; send Claude the link you
like), and goes into `resolve/candidates.otio` so you can drag it in if you like it.
**1.5.0, the researchers:** before the search, one helper per 3 subjects (a character with the actor, a film, a
person) thinks about which films and shows give the best footage of each, how much the video needs (lots of variety,
one exact scene, a short introduction), and searches the web in your order (official, fan edits, scene packs,
compilations, behind the scenes, GIFs, pictures). The search then gathers each subject's pool: sources already known
from an earlier video, the researcher's links and its YouTube searches (at most 6 new sources a subject). Every
source gets a **map** (each stretch: its seconds, who is in it, what happens, the mood, close or wide), kept in the
asset library, so the next video about the same person starts with it. **Gemini** makes the maps when you have set
its key: a YouTube video by its link (free while Google calls it a preview; on the free tier at most 8 hours a day),
another internet clip (a post on X) as a file, deleted from Google right after. **Your own recordings are never
sent.** On Google's free tier, Google may use what it is sent to improve its products: that is only public internet
footage. Without the key (or `"gemini": false`), the judges write the maps while they look through each source whole.
The judges choose all the places of one subject together: never the same stretch twice, and varied moments.
Free keys (optional) go in `~/.cache/editkaro/keys.json`: `{"tmdb": "...", "pexels": "...", "pixabay": "...",
"giphy": "...", "gemini": "...", "tumblr": "...", "klipy": "..."}`. Several free keys for one service (1.5.0; from your other accounts): a list in the
order to use them, `"gemini": ["...", "...", "..."]`; when one's free limit is used up, it rests (Gemini: until
Google's new free day; GIPHY: an hour) and the next one is used. The Gemini key (1.5.0): aistudio.google.com, sign in,
"Get API key" (free); paste it into keys.json yourself, never into the chat (or tell Claude which file on your computer
holds your keys and which ones EditKaro may use: it copies only those, without showing them). The GIPHY key (1.2.0): developers.giphy.com, sign in, "Create an API key" (free, about a minute;
100 searches an hour, plenty for one video).
After a change to the clean cut, `broll <project> --place` puts everything back with no new search.
A B-roll is at least 1 s long, but trailers cut fast: when the right shot is shorter (or the plan asks for a quick
burst), it goes in as a flash, down to 0.4 s (1.1.0; settings `broll_flash`).
A clip or photo of another shape (a portrait photo, a trailer with black bars) is shown whole over a blurred copy of
itself, never with your face or black bars around it (1.1.0; settings `broll_fit`).
**B-roll is full screen, and as much as your words need** (EK-019). There is no share of your face to keep to: `--place` and
the storyboard only tell you the number ("your face is on screen 54 % of the video"), and you say if it is too much or too
little. The end of the video gets pictures like the start: `--check` and `--place` count them in each quarter and say when the
last one is thin. A joke keeps your face; its picture comes right after the line. Want a small picture beside you somewhere? Say
"Beat 7: small, in the corner" (`"asked": true` on that place): you keep talking, the picture sits beside you. Or a **ring of photos** (1.1.1, `"layout": "ring"`): small photos appear one
after another from the top-left corner, down the left side, along the bottom and up to the top-right corner, and stay,
so your face ends up framed by them (in Resolve: one see-through picture per photo added, on V2).
A clip that shows what you explain stays for the whole explanation, not just a second or two (1.1.1): a clip from one
of your own links runs on past its first shot for as long as your words need (at most 12 s). Since 1.1.2 every clip
on an explanation lasts until the explanation's last words ("Ramayan mein dekha hai, Ram versus
Ravan": one clip of Ram and Ravan for that whole half of the sentence), and it shows what you explain the whole
time (both of them, when you name two).

**Your own links (1.1.0):** found a good fan edit, ad or post yourself? Put it in `output/<project>/project.json`:
```json
"references": [{"for": "Dara Singh", "url": "https://www.youtube.com/watch?v=..."},
               {"for": "Dara Singh", "url": "https://x.com/someone/status/..."}]
```
The planner puts each link on the items it may help (`"sources"`), the search looks through the whole linked video
(YouTube, a post on X with its video, a picture's address), and the judge sees it marked as your link and
picks it first when it shows the moment. A link that no longer works is said once and skipped. A post on X with only
photos: X keeps them closed to programs, so right-click the photo, "Copy image address", and give that link (or save the
photo into `mine/`).

**Where a file of yours came from:** a clip cut or cropped by hand from a known video is not "your own". Write its link
(and a title, if you like) into a small text file next to it, `mine/P8.source.txt` for `mine/P8.mp4`: `credits.md` and
the line for the video description then name that source. You know its licence too? End with `licence: CC0`: the credits say that instead of
"unclear". No such file: "your own file", as before.

**Your own files** go into `output/<project>/mine/` (make the folder): a picture or clip named after a marker
(`P8.mp4`, `P8.jpg`, `P8.png`, `G3.gif`) fills that marker over anything found, with no judge, after
`broll <project> --place`; a GIF becomes an mp4 copy, looped as many times as your words about it need (1.1.2). Other files (best named in speaking order: `01-website.mp4`,
`02-dashboard.png`) are offered to the planner, which puts each where your words talk about it (`"mine"` on the plan
item; `"mine_from": 12.5` starts a long clip 12.5 s in). `todo.md` says which name to use, and for a thing or a place
(never a real film or person) gives a prompt for an AI video tool, if you'd like to make the shot yourself.
`credits.md` lists them as your own files.

**Another moment of your recording, while you talk.** In a gaming video a moment that is not in the video can be shown over your words: one entry in plan.json names the words and the seconds of the stream, and `broll <project> --place`
makes the clip (`broll/moments/`):

```json
{"id": "P1", "anchor": {"line": "L7", "say": "kya ho raha hai"}, "stream": ["0:42:35.6", "0:42:38.3"], "what": "how you got there: the cart hits a rock"}
```
The game is the one of those seconds, your webcam is the one of now, so your lips fit your voice, and the clip has no sound of its own. The seconds are the whole stream's, also of a part that is not in the video (in a gaming video that
is no stream: the recording's own). It begins with the cut your words begin with (`"lag": 0.5` = half a second later) and is 0.8 to 20 seconds long. Only ever from your own recording. Without such an entry nothing happens;
delete the entry and place again, and it is gone. After a new `cut`, `--place` makes it anew for the new cut.

### proof: a fact you state gets the page that proves it (EK-025)
```
python run.py proof <project>                                  # the facts of this video, each with its source and where it stands
python run.py proof <project> --link "Beat 7" "<link or path>" # the same as the box on the page (also PR1, or a place: P7)
python run.py proof <project> --skip PR2                       # no proof card there: your face stays (--back PR2: again)
python run.py proof <project> --search                         # the facts without a link: one list for one helper
python run.py proof <project> --check                          # what the helper found, checked and kept
python run.py proof <project> --make                           # opens the pages, marks the lines, makes the clips (--fresh: again)
python run.py proof <project> --quote PR1 "<words>"            # the words to mark, as the page has them
python run.py proof <project> --show PR1                       # show it although the numbers differ (after your yes)
python run.py proof <project> --link PR1 "<link>" --again      # open a page once more that did not work before (EK-031)
```
You state a fact ("the Ramayan has 24,000 verses"): the reader notices it (a number, a date, a record, a law, "they said ...";
never an opinion), and the storyboard before B-roll shows a **green proof card** at that line, with the fact and what page would
prove it. About one a minute, the strongest first. A video without facts looks exactly as before.
**A box at every beat of that storyboard.** On a proof card: paste the link, or the path of a file on this computer (a PDF, a
picture). On any other beat: a clip, a picture or a GIF you found yourself. Leave it empty and Claude looks for it. In the chat:
"Beat 7: https://...". A path: in the Explorer, right-click the file, "Copy as path". Only web addresses (http, https) and
PDFs, pictures and videos that are there are taken; anything else is said at its box, and nothing you typed is lost. No file is
opened before you press the button. What happens with it:
- a link at an ordinary beat: looked at first, for that place only;
- a picture or a video: shown there as it is (copied to `mine/`);
- a PDF: shown as a moving page.
**From a link to the picture (phase 2).** After your yes to that storyboard:
1. **Facts without a link:** one helper searches once for all of them. Official pages first (the government office, the law, the
   company, the official channel), then known newspapers. For a number it brings two sources. The final storyboard shows each link,
   the marked sentence and the date, so you can check them.
2. **`--make` opens every page** in a browser without a window that knows nothing about you (no login, no cookies), finds the
   sentence and makes a clip (see `capture` below). **A page that is blocked gives way to the next one that says the same** (EK-031: the
   helper brings up to 3 spare pages a fact). None can be shown? The message, `todo.md` and the final storyboard name **every page tried, and
   why it failed**, so you don't send the same one. Paste one of them all the same, and you are told at its box within a second or two, with a
   button to open it once more. A page you can read yourself, saved as a PDF, is always taken, and its sentence is marked by itself. The
   list: `output/<project>/proof/tried.json`. `--make` never opens a page again that said no (`--fresh` does); one that was only slow, yes.
3. **Your number and the page's are compared by code** ("500 crore" is the same as "5 billion"; "more than 500 crore" may be up to
   15 % above). When they differ, **both are shown to you before anything is made**, and you decide: show it, leave it out, or
   another page. Your words are never changed.
4. **`broll --place` puts the clip on V2**, full screen, from the first word of the fact to the end of it (4.5 to 9 seconds).
No page to show? Your face stays there, never a purple card. The top of the final storyboard and `todo.md` say which fact, and why.
`credits.md` gets a "Sources" list for your video's description. A few more:
- `--label PR1 "The Hindu, 3 Dec 2026"`: where a file of yours is from (it stands on the strip);
- `--plain PR1`: the page without a marked line; `--card PR1`: a plain card with only the source's name, for a page that can't be
  shown. Both only when you ask for them.
Off: settings `"proof_cards": false` (no cards; the boxes stay and may stay empty).

### map: where it happened, with a source for everything (EK-032)
```
python run.py map <project>              # checks maps.json against its sources, a picture of each map in output/<project>/maps/
python run.py map <project> --check      # the same without the pictures;  --clip: the moving clips too, to look at
python run.py map --find "Chola" --year 1100    # the old states whose borders are known
python run.py map --get                  # the map files, once (88 MB; --from <folder>: they lie there already)
```
For a documentary: a state that grows from year to year, the places of a story, a way from stop to stop. The map fills the screen like a
clip (track V2), comes closer slowly, and each place comes in on the word that names it. Claude writes what is on it into
`output/<project>/maps.json` (how: the top of `editkaro/maps.py`); without that file the command lists the dates and places you say.

**Nothing without a source.** A border, a place, a label or a way without one stops the map and names the thing:
| On the map | Its source |
|---|---|
| the border of an old state | the borders' file (Cliopatria: about 1,600 states from 3400 BC on, each shape with its years), never a page, never drawn by hand |
| a place, a label | a page that names it, with the sentence (code opens the page and looks for it), or the towns' file. Wikipedia also tells where it lies: more than 50 km off is a mistake |
| a way | a page whose sentence names **every** stop. It is drawn as dashes from stop to stop: nobody knows the road |
- **Years:** the shape that holds in that year. None: the nearest one within 25 years, and "about 1200" on the screen. None at all: no
  border, only the places. Years before Christ work ("600 BC").
- **Then is not now:** a map of the past never shows today's borders, a map of today never an old one. From 1947 on no old border is used.
- **India:** a map of today is drawn from the file for India's point of view: all of Jammu and Kashmir, Ladakh with Aksai Chin, and Arunachal
  Pradesh are India. Before every map of today, code checks seven places against the outline (Gilgit, Skardu, Muzaffarabad, Siachen,
  Shaksgam, Aksai Chin, Tawang); if one is left out, no map is drawn.
- **On the storyboards** you see the map itself, already before B-roll, and under it where each thing comes from, and what code could not
  check ("look whether the dot is right"). The critic gets the same list.
- **The description** gets the line the borders' licence asks for, and the pages (`credits.md`).

The files come once, into EditKaro's cache (45 MB after packing); `where-from.txt` beside them says what came from where. Off: settings
`"maps": false`.

### capture: a real page as a moving clip (EK-025)
```
python run.py capture "<link, or a file's path>" --quote "<the words, as the page has them>"
python run.py capture "<link>"                                 # without a quote: some sentences of the page, to choose from
```
The same tool the proof cards use, by hand. The page comes in, runs down to the line and comes closer; a marker goes over the words
and the rest gets darker. **The source, its date and the day of the capture stay on screen the whole time.**
- `--project <name>`: in that video's size and speed (else 1920x1080). `--size 1080x1920`: a vertical one. `--seconds 6`.
- **In a vertical video** (EK-031) the page is laid out narrow, as on a phone, so the marked words are at least as large as the captions, and
  they stand above the apps' buttons. A wide table gets the width it needs. A PDF can't be laid out again: its column with the sentence
  fills the picture, and when the words are still small a `NOTE` says so (mark fewer words, or take a web page).
- `--label "..."`: the source's name for a file of yours. `--page 3`: that page of a PDF. `--plain`: nothing marked. `--fresh`: open
  the page again (a capture younger than 12 hours is used again).
- **Works with:** a web page, a PDF (on the internet or on this computer, also a scanned one) and a picture (a photo of a form, a
  screenshot): its words are read by the text reader.
- **Only what the page really says.** Words that are not on it are not marked, and the nearest sentences are named. One more
  picture is taken with the browser's own mark on the words and compared: the marker can't be on a wrong line.
- **Nothing goes around a wall.** A page that wants money, a login, a robot check or a yes to its cookies is not shown, and one line
  says so. Many newspapers and some government sites refuse visitors like EditKaro. You can read it? Save it as a PDF (Ctrl+P, "Save
  as PDF") and give that file.
- One or two sentences are enough; a longer quote gets a note. A photo of a form gets a note too: look at it once, no phone number, ID
  number or address of anybody should be readable.
About 10 to 15 seconds a page, and 4 to 5 seconds for the clip (4K at 60 pictures a second: about 25).

### polish: the finishing touches (Phase 4)
```
python run.py polish <project>            # polish/polish-input.txt (Claude writes polish.json from it)
python run.py polish <project> --check    # anchors, moods that have files, text that fits
python run.py polish <project> --build    # zooms (V1), text (V3), logo (V4), sound effects (A3), music (A2),
                                          # side pictures, dips to black, the outro; style-check.txt
python run.py polish <project> --style    # the style check only
python run.py render <project>            # clean.mp4 with the zooms, preview.mp4 with everything
python run.py export <project>            # + resolve/edit.json and the one-click script (Workspace > Scripts > EditKaro)
```
Claude marks the words worth a punch-in, writes each text pop-up, puts mood sounds on jokes and reveals and gives each
big section a music mood (or none); code does the rest, as much as your style card shows (a card whose channels
barely use music or sounds gets little of them). After a change to the cut: `cut`, `broll --place`, then
`polish --build` again (no new plan). Sounds, music, logo and outro come from your folders (settings below); nothing
is downloaded in this phase.

**Your brands (1.0.0).** One brand: `logo.png` (and `outro.mp4`, `fonts/`) right inside the brand folder. Several
channels: one folder per brand, as ClipKaro keeps them (`brand/allthings/logo.png`, `brand/animethings/logo.jpg`).
```
python run.py brand                       # your brands and what each has (logo, outro, fonts)
python run.py brand <project>             # the brand this video gets, and why
python run.py brand <project> allthings   # this video is for that brand (or say "Brand: allthings" to Claude)
python run.py brand <project> none        # no logo and no outro for this video
```
With several brands and none chosen, a video gets no logo: EditKaro never guesses (another channel's logo would be
worse). Your usual one can go in `settings.local.json` as `"brand"`. A logo whose background fills its square (a
profile picture) is made round, like a channel icon (`"logo_shape": "square"` leaves it as it is). The video's brand
goes to PostKaro too, so it posts to the matching accounts.

**Your brand colours (2.0.0).** Four colours, each with one job: `background` (the box behind the words, 80 % solid),
`text` (the words), `accent` (the colour that pops: the bar beside a title, a button; used sparingly) and `accent2` (a
second highlight). They live in `colours.json` in the brand's folder, next to `logo.png`.
```
python run.py colours                              # every brand's colours, and EditKaro's own
python run.py colours <project>                    # the colours this video gets, and where each comes from
python run.py colours <project> --suggest          # three choices drawn over a picture of your video:
                                                   # from your logo, from your room, EditKaro's own
python run.py colours <project> --pick room        # keep one (logo / room / editkaro) for the video's brand
python run.py colours <project> --pick reference   # 2.0.0: the colours of your reference clip (refclip, below)
python run.py colours <project> --accent "#E63946" # your own (also --background, --text, --accent2)
```
"From your room" takes the colours of the room you record in (you are left out), so the text looks like part of your
video. Add `--this-video` to keep colours for one video only. A pair that is hard to read (the words against the box,
the accent against the box) is warned about, never changed: you decide. Without colours: EditKaro's own (white words,
a dark box, a yellow bar), as before. A full edit asks once per brand, with the picture of the choices.

**Moving graphics (2.0.0).** Twelve kinds: a subscribe button that rises and gets clicked (with a click you hear), a
like button, a title card, a name tag, a list's number on a badge, a number that counts up, a quote, a small topic
tag that stays while a part lasts, a hand-drawn circle or arrow on something, an emoji beside your face, a band
for a new part, and big words behind your head (you stand in front of them; about once a video, on its biggest
moment; 1.5-2 minutes to draw at 4K). Each is drawn in your brand's colours and font, placed away from your face, and lands in Resolve as a
see-through clip on its own track (V6 "Graphics"), like the hearts. Claude puts them where they fit (your ask to
subscribe, a list's numbers, a long part ...); a person's name stays the plain text pop-up, as you chose. You can ask
for one: "add a moving name tag for Dara Singh at 2:10",
"a subscribe button where I say subscribe". They need Node.js (22.19 or newer) and EditKaro's graphics engine,
installed once:
```
python run.py graphics --setup                         # the engine and its browser, in EditKaro's cache (about 270 MB)
python run.py graphics --check                         # ready?
python run.py graphics --list                          # the kinds, their words and how long each plays
python run.py graphics --sample nametag --project <p>  # one graphic alone, in that video's size and colours
```
Each takes about 15 seconds to draw (45 at 4K); a graphic that didn't change is kept, not drawn again. Without the
engine the edit goes on without moving graphics. `python install.py` sets the engine up by itself when Node.js 22.19+
is on your computer. "No motion graphics" leaves them out of one video (project.json `"graphics": false`); settings
`"graphics": false` for every video (as before 2.0.0).

**Sound effects (1.0.0).** `python run.py sounds` shows which folder is used and how many sounds each mood has. Setup
downloads 33 free starter sounds when none of your folders has any (`python run.py sounds starter` gets the ones
missing; a sound you delete stays deleted). A mood your folder lacks gets EditKaro's simple built-in sound.

**Sound and pace (2.0.0).** About 3 sounds a minute at most across the video (never more than 5 in one minute): the
routine whooshes on B-roll entries go first, never a sound Claude chose for a joke or a reveal, and never one you
asked for. Before the biggest reveal, once or twice a video, the music can stop for a moment and the hit lands in
the silence ("drop then hit"). A sound heard again plays a little higher or lower and quieter, so it never sounds
copied. When 45 s pass with nothing new on screen (no clip, pop-up, punch-in or graphic; jump cuts don't count),
`polish --check` says so and Claude adds something small, unless only your face should speak there. The words on
screen are in the language you chose once (English, Hinglish in Roman letters, or Hindi in Devanagari). And a fix:
music that starts after 0:00 (a second part, the outro) now plays where it should; before 2.0.0 it started at 0:00.

### read and brief: the plan before a full edit (1.3.0)
```
python run.py read <project>                   # a picture of you per line + the marks code measures, for the reader
python run.py read <project> --check           # joins the readers' parts, checks read/reader.json, a short summary
python run.py gestures <project>               # 1.6.0: what code saw your hands and face do (read runs it; --again)
python run.py brief <project> --check          # checks brief.json and prints the plan message
python run.py brief <project> --approve --note "theek hai, start karo"   # your yes (your words kept)
python run.py brief <project> --status         # no plan / written / approved / changed after your yes
python run.py brief <project> --screen-text hinglish   # 2.0.0: your words on screen: english / hinglish / hindi (kept
                                                       # for every video; --this-video for this one only)
python run.py questions <project>              # every question asked about this video, with your answers
```
**read** looks at your own recording: one picture of you for every line you say (your face and hands, cropped from
the frame, at the line's loudest word; a long line one more every 5 s; a laugh its own; one every 20 s where no line
is), 21 on a sheet (`read/sheet-NN.jpg`). Next to each line's words code writes what it can measure for free:
`[laughter 1.2 s]`, `[louder +2.0 dB]` (among the loudest tenth of your lines around there), `[pause 0.9 s before]`,
`[fast]` / `[slow]`, `[looks away]` / `[no face]`. A 10-minute video: about 100 pictures, under a minute, about 6 sheets
for Claude to read (about 1.5k tokens each).

**Your face and hands (1.6.0).** `read` also looks at your hands 10 times a second and your face 5 times, along every
kept stretch, and marks what you do: `[hands: heart 0.6 s]` (both hands curled into a heart, fingertips touching),
`[fists at chest]` (arms crossed, a salute), `[thumbs up]` (or both hands), `[hand on chest]` (a flat hand resting on
your heart, not a hand that talks), `[hand on face]`, `[laughing face]`, `[big smile]`, `[surprised face]`. Each
gesture also gets its own picture on the sheets (a pink label), because a heart can last half a second and fall between
the line's pictures. Where your hands were is kept (`read/face-hands.json`): an effect (hearts, a heartbeat) comes out
of your hands without Claude guessing the spot, and the plan offers one where you made a heart or put a hand on your
heart. Pointing and counting on fingers are left to the reader's own eyes. Time: about 0.4 s per second of recording
the first time (a 10-minute video: about 4 minutes); after a change to the cut only the new stretches. Three small
models, downloaded once (24 MB, all free to use): MediaPipe's hand models (as the OpenCV model zoo made them) and an
expression model. "no gesture effects" (or `"gestures": false`) leaves it out. The **reader** helper reads them with the words and writes
`read/reader.json`: what the video is and its mood, a mark on the lines that need one (a scene you describe, someone you
introduce, a joke's setup and punchline, sarcasm, a sincere moment, an explanation, a list item ...), the openings worth
offering, every person and film with what each moment needs (that exact scene, or footage in the video's mood), your
gestures, what it is unsure about. Nothing is sent anywhere.
**brief**: Claude writes `brief.json` from it, with your wishes and preferences, and shows it to you as a short message
before the B-roll search, the downloads and the polish (the expensive part). Your yes sets the direction and the
opening (as `storyboard --pick` did) and keeps your words; the B-roll planner and polish then read **THE PLAN** and each
line's `{mark}` first. A plan changed after your yes counts again only after a new yes. Settings `"plan_first": false`
(or "no plan, just edit"): the directions and openings below, as before.
**The times are the ones in your own recording** (EK-019): "1:41 in your 3:13 video", so you can open the file you gave
and play that second (before, it was the time in the cut, which you could not play).
**questions**: a question is asked once per video. Each one is written down in `output/<project>/questions.json` with
your answer; the plan and every skill look there first. A question you passed over is not asked again either: Claude
decides, and says what it chose. `python run.py questions <project>` lists them.

### refclip: a moment of another video to copy from (2.0.0)
```
python run.py refclip <project> <link> --from 0:45 --to 1:20 --notes "copy its motion graphics"
python run.py refclip <project> <file> --from 0:45 --to 1:20 --notes "..."   # a video on your computer
python run.py refclip <project>                    # this video's reference clips and their notes
python run.py refclip <project> --again R1         # Gemini watches it again (it was busy, or a key was added)
python run.py refclip <project> --drop R1          # forget one
```
Tell Claude "this video, 0:45-1:20: copy its motion graphics". The style card measures whole channels; this is one
moment you point at. Only that stretch is downloaded (up to 720p, into `refclip/R1/`). Code measures it: how often
the picture changes, the shortest shot, zooms and moves, its colours, how loud it is, the music and the sound effects
with their seconds, and draws a sheet of its pictures. Then Gemini watches the stretch (the small file is sent and
deleted from Google's side right after; up to 4 pictures a second, so quick graphics are seen) and writes what to copy,
your notes first: the graphics (matched to EditKaro's fourteen kinds where one fits), the colours, how the words on
screen look, the sounds and when they fall, the music, the pace, where the speaker and the pictures sit, the
transitions, and what EditKaro can't make (3D, hand-drawn animation).

Where the notes go: the plan you approve says in one line what the edit copies from it ("From your reference clip:
..."); the B-roll planner (the pace, where pictures sit) and polish (graphics, words, sounds, zooms) read them before
the style card's amounts: your pick for this video comes before the channels' average. Its colours go to your pop-ups
only when you say so ("use its colours": `colours <project> --pick reference`, `--this-video` for this video only;
a set that would be hard to read is swapped for a readable one drawn from the clip's colours).

**Never your own videos:** a video on your computer is never sent (it may be yours): code measures it and Claude looks
at its pictures. The same for a link from your own channel (settings `"my_channels"`) or one you call yours
(`--mine`). With Gemini off ("no Gemini", `"gemini": false`) or busy, the same: code and Claude's look. No reference
given: nothing changes.

### critic: a fresh look at the edit before you see it (1.4.0)
```
python run.py critic <project>                 # round 1: pictures of the finished edit, facts from code, the input
python run.py critic <project> --check         # checks the critic's review, merges it: critic/fixes.json
python run.py critic <project> --second        # a second fresh look where only one critic saw a serious problem
python run.py critic <project> --skip X3 --why "the owner asked for that clip"   # a fix not made: on your list
python run.py critic <project> --again         # the next round: only the pictures that changed (under 9.5, at most 3)
python run.py critic <project> --stop          # stop the rounds now: the score and your list (--why "he said: enough, show me")
python run.py critic <project> --fixed X1 --why "the line plays to its end now"   # put right after the last round: off your list
python run.py critic <project> --status        # the score, what was fixed, and your list ("I'm not sure about these")
```
After polish, before the storyboard. **critic** draws the edit as it will look (the storyboard's pictures: your frame
with its zoom, the clip full screen or in its box, the text, the effects, the blur; no render) at every change, near
the end of every clip longer than 3 s and at least every 5 s, with a strip of 6 pictures where something moves (an
effect, a ring of photos, three quick clips). Under each picture: its number, its beat, the time, the line and its
mark, and the words you say there; 16 on a sheet (`critic/r1/sheet-NN.jpg`). A 5-minute video: about 140 pictures, 9
sheets, about 3 minutes. Next to them, the facts code measures (`critic/r1/facts.json`): your face on screen each
minute and runs of clips over 10 s, a joke line under a full-screen clip, a described scene with a short clip or none,
the same stretch of a source twice, a film's title without its clip, text over your face (the face found under the
text) or cut off at the edge, clips that start, end or sit on a black or empty frame, purple cards left; 2.0.0: a
cut inside a word, a minute with more than 5 sounds, music less than 6 dB under your voice, 45 s with nothing new on
screen; 2.1.0: where the cut kept a fumble (a sentence that stopped half-way next to its new start, the same idea
said twice, a stumble; from `takes.json`, left out when Claude called it on purpose or was unsure) and the joins
`qa --listen` flagged, each one line with its time and picture number. The critic answers each (a real fumble costs
the cut points; "fine here, because ..." goes to your list). Switch: `"critic_hears_cut": false`.
A gaming video that begins with an opening (31 Dec 2026): the critic and the stranger who watches also see that opening as it plays,
with its look and its words, a picture about every second (`opening-01.jpg`, #O1 ...). Before, they only saw the same moments later in the
video. A later round shows it again only when it changed.
The **critic** helper (`editkaro-critic`, always fresh) looks at every sheet and checks a fixed list: **must fix**
(the wrong character or film, black or empty, a purple card, text over your face or cut off, your face covered on a
punchline, a logo or another film inside a clip, an opening that gives the ending away), **should fix** (a clip's mood
against the line, the same shot twice, your face gone over 10 s, a clip much shorter than its explanation, a
watermark, a title without its clip; 2.0.0: a retake left in, a slow start) and **could fix** (taste: a random zoom, a sound too much, a place for an effect).
It never sees why a clip was chosen (that pulls its opinion), only the plan you approved, your rules and wishes.
`--check` merges: a must stands when code measured it or a second fresh critic sees it too (`--second`). What was put
right before that second look needs none: `--again` goes on, and the next round sees it as it is now (1 Jan 2027; before, only a
whole new round was left). A fact the critic says is fine here goes to your list with its reason; could-fixes are yours. Claude fixes the must and should
problems with the usual steps (another candidate, the trim, a small picture, the text, zoom or sound), `--skip`s what
goes against your plan or words, then `--again` looks only at the pictures that changed. What is still open at the
end appears at the top of the storyboard as **"I'm not sure about these"**, by beat. Settings `"critic": false` (or
"no critic"): straight to the storyboard.

**The score and your 9.5 rule (2.0.0).** After every look, code adds up what is still open into a score out of 10
for six areas: **the cut** (a cut inside a word, a retake left in), **the sound** (a busy minute of sounds, music not
lower under your voice), **B-roll** (the wrong character, black, a logo, the mood, a repeat ...), **the picture and
graphics** (text over your face or cut off, 45 s with nothing new on screen), **the story and the opening** (an
opening that gives the ending away, a slow start) and **your rules** (your face on a punchline, your face gone, a clip
shorter than its explanation, a title without its clip). Every area starts at 10: a must costs 3 points, a should 1
(half when the critic isn't sure, or only one critic saw a must), taste nothing, and a fix Claude skipped because it
goes against your plan or words nothing; in a video longer than 10 minutes each costs that much per 10 minutes. The
score is the six areas' average, rounded down, and at most 9.0 while a must is left: 9.5 means no must and about
three small problems at most. Under 9.5 Claude fixes the list and the critic looks again at what changed, up to 3
rounds of fixes; it stops at 9.5, when nothing changed, or after the last round, and tells you the honest score.
The critic itself gives kinds, never a number, and never sees the score. You see the score at the top of the
storyboard and in `critic --status`; `post` reminds you in one line when it was under 9.5 (you may have fixed the list
in Resolve), and posts anyway. Settings `"min_score"` and `"max_fix_rounds"` (project.json for one video); 1.4.0's
way, one round of fixes whatever the score: `"min_score": 10, "max_fix_rounds": 1`.

**Two marks for a video made to entertain: "clean edit" and "fun" (EK-053).** The score above says how clean the edit is. It says nothing about whether anybody laughs, so a weak video could get 9.8. A gaming
video that is made to entertain now has a second mark, and **both must reach 9.5**:
- **Three strangers watch it,** each a fresh helper of its own: one who lives in meme pages, one with a cheeky group chat, one who came for the game and its story. They get the pictures, what is said, and every joke, clip and sound with its time.
  They are never told why something is there: who reads the editor's reason finds the joke good.
- **They give no mark, they give words.** For every joke and clip: laughed, smiled, nothing, or lost ("I don't get it"), and for the last two what they would have wanted there. Then where they waited, where they would leave, and whether they would send it to a friend.
- **Code adds it up, always the same way:** the jokes count 3.5 of 10 points (the average of what the strangers did, so a weak one pulls it down), how often they laugh in a minute 2, no waiting 2, staying to the end 2, sending it to a friend 0.5. It is a strict mark: a finished video its owner liked got 5.8, one he didn't like 4.1.
- **What most of them got nothing from goes, or something better comes in its place,** with what they wanted beside it. Then the edit is built again and three fresh strangers look, twice in the whole edit at most.
- **Not reached?** You get both marks as they are, and the three weakest places, in the message, on the storyboard and on the watch page. Nothing stops you from posting.
- **Is their taste yours?** Say what you think of a joke or a clip, on the watch page ("3:12 wrong clip, it doesn't match") or in the chat. It is kept with your words, and the message tells you how often the strangers agreed with you. It is a help, not a proof: you are the one who knows.
- **Not wanted:** settings `"fun_score": false`: one stranger, no second mark, as before. How many of them: `"strangers"` (the standard mode has one). Walkthroughs and all other videos are as before.

### storyboard: choose the direction and the opening, see the edit before rendering (0.7.0)
```
python run.py storyboard <project> --choices     # the input for Claude's 3 directions and 3 openings
python run.py storyboard <project> --check       # checks storyboard/choices.json
python run.py storyboard <project> --pick D1 O2  # your choice; then `cut` again (the opening is part of the cut)
python run.py storyboard <project>               # storyboard/storyboard.html: the final storyboard, a still of every beat (no render)
python run.py storyboard <project> --approve     # you said "approved": render may start
python run.py storyboard <project> --status      # off / not needed / none / waiting / changed / approved
python run.py storyboard <project> --first       # 2.1.0: the storyboard before B-roll (storyboard/pre-broll-storyboard.html)
python run.py storyboard <project> --first --open      # 2.1.0: it opens in your browser with a box under every beat and one button
python run.py storyboard <project> --open              # the same for the final storyboard
python run.py storyboard <project> --first --replies   # your answers from the page, one line each (--replies: the final one's)
python run.py storyboard <project> --first --approve   # you said "go ahead": the clips may be searched
python run.py storyboard <project> --name "Ramayana review"   # the video's name on its storyboards
python run.py broll <project> --sketch           # 2.1.0: every planned picture as a purple card in its place (no search)
python run.py broll <project> --steps            # 2.1.0: no search: the need and the search steps of every place (docs/phase-3-broll.md 3.4a)
```
**Directions** are how the edit feels (for example tight and punchy, a calm conversation, a film essay): the pace,
how many punch-ins, pop-ups and sounds, music or not, more or less B-roll. The B-roll and polish plans follow the one
you pick before the style card's amounts. **Openings:** as recorded; start on a later, stronger line (the warm-up
before it is cut); or a **cold open**: a strong line from later in the video (3-40 s) plays first, then the video from
the start (the line plays again in its place). It can be several lines, like a trailer, as many as it needs ("open with
the Hanuman line, then the war line"); a longer video may open longer (up to 8 % of it, at most 90 s). Between the two, a **TV break** (1.1.1): 1 s of colour bars with a
beep, so the jump back to the start feels on purpose (settings `cold_open_break`). In a video longer than 10 minutes the
cold open looks like a **teaser** until that beep, by itself (EK-019): your clips there in black and white and a small
"COMING UP" at the top left; the video then starts in full colour. The short plan says so before you say yes. "No black and
white in the hook" keeps one video plain (`cut.json`, the opening's `"look": {"style": "none"}`), settings `teaser_look`:
`"none"` every video. In a shorter video, ask for it ("make the opening black and white with COMING UP on it":
`"look": {"style": "bw", "label": "COMING UP"}`; any few words, or `""` for no label). An edit whose opening you have
already seen plain stays plain. The cold open and its break are in
`preview.mp4` and the Resolve files; `clean.mp4` and every time in review.md and the studio stay the plain cut's
(todo.md and the `resolve` list give Resolve's times, with them in front).
**The stills show what the edit will show (EK-020):** a moving graphic once it is complete (a rating at its number, not
halfway through its count), a clip with its black bars cut and the blur behind it, and in the hook only the graphics that
really play there.
**The page** (`output/<project>/storyboard/storyboard.html`, called "<your video's name>: final storyboard (with
B-roll)"): one card per beat (a B-roll, a punch-in, a pop-up, a sound, an effect, a moving graphic, a missing picture,
a new part), with a still drawn from your video with everything planned on it, the time, what happens and every line
you say until the next beat. **Answer on the page (2.1.0):** Claude opens it for you (`--open`); write in the box
under any beat you want changed ("no zoom", "another clip", "L12 says Raavan, not Ravan") and anything about the whole
video at the bottom, then press **Send my changes** or **Looks good, go ahead**. Claude gets your answers at once (a
file in the project: `storyboard/replies.json`). What you type is kept as you type, so a closed tab loses nothing. The
page runs only on your computer, behind a key, and stops when you press a button (or after 12 hours). You can also
answer in the chat by beat number ("Beat 7: no zoom"), or "approved". Any change after the approval asks for a new
storyboard. In a full edit (2.1.0) the automatic checks (`export`, `qa`, the captions) run before this page, so a
problem they find is fixed before your yes, not after it; after your yes Resolve opens at once (the checks run again
only when your answers changed something).
**The storyboard before B-roll (2.1.0, a full edit):** editing is a matter of taste, so you see the edit twice before
it is made. After you said yes to the short plan, Claude plans where each picture goes (`broll --sketch` puts a purple
card there, saying what it will show) and the finishing touches on top, and `storyboard <project> --first` shows the
whole plan, beat by beat, before anything is searched or downloaded (`storyboard/pre-broll-storyboard.html`, called
"<your video's name>: storyboard before B-roll"): the cold open and the TV beep, every purple card (a clip full
screen; a small picture, a ring or a pile of photos where you asked for one), the zooms, words on screen,
effects, moving graphics and sounds as they will look, blue for a GIF, and under each picture every line you say (so
you can fix a word written wrong). For a ring or a pile of photos, name the people you want in its box, or leave it
to Claude. Answer on the page as above (or in the chat: "Beat 4: keep my face", "Beat 9: a pile of photos", "Beat 12:
a clip of her smiling, not crying"); when you say "go ahead", the clips are searched and the edit is built, and the
final storyboard names at its top what came out different ("no good clip found yet"). Settings `first_storyboard`: `false` goes straight from the
plan to the search, as before 2.1.0; "just find the clips" skips it once (`broll <project> --anyway`).

### studio: the review studio (Phase 5)
```
python run.py studio <project>                 # the page in your browser (127.0.0.1 only); Ctrl+C stops it
python run.py studio <project> --corrections   # your corrections, one line each (Claude reads these for rules)
python run.py studio --rules                   # rules.md; --add "<rule>" --section "Clean cut|B-roll and GIFs|Polish"
                                               #   --origin "<where from>"; --retire N --why "..."
python run.py studio <project> --abtest <name> --a jump_zoom=true --b jump_zoom=false   # a blind A/B test
python run.py studio <project> --shorts [--final "<final video>"]  # shorts-hints.md + the ClipKaro command
```
On the page: every decision (unsure first) with Play, Approve, Swap, Remove; a thumbnail strip with coloured marks;
"Remove this" for a stretch you mark, "Show something here" for a B-roll wish; Apply (a 540p preview in the background),
Undo, Full render, Make shorts; the A/B tests and Rules tabs. Keys: Space, A, S, R, J, K.

### look: contact sheets of the footage (0.9.0)
```
python run.py look <project> [--every 10]
```
A picture every 10 s of clean.mp4 (or of your recording, before the cut), 30 to a sheet (`look/sheet-NN.jpg`, each
numbered with its time), and `look/index.txt` with the words said at each. For the kinds of video where the picture
decides the edit (vlog, tutorial, gaming, documentary, explainer), the B-roll and polish inputs ask Claude to look at
them first. About 1,500 tokens a sheet (a 20-minute video: 4 sheets).

### Vertical videos (0.9.0)
A 9:16 recording is edited as one: the pop-ups go high up and centred, inside the area the apps (Shorts, Reels) leave
clear (about x 90-930, y 200-1560 on 1080 x 1920); a landscape B-roll clip becomes a full-width band in the half away
from your face, so your face stays on screen (settings `"vertical_broll": "full"`: the whole frame instead); captions
are burned in by default; the playbook's "Vertical videos" rules are read by the planners; the storyboard's stills are
tall. In Resolve the band travels through the one-click script (the clip fitted to the width, moved up or down).

### HDR video (0.9.0)
`ingest` notices HDR video (HLG or HDR10/HDR10+, from the file's colour information) and says so: on normal screens and
as a normal YouTube video it looks washed out or too bright. Best: record with HDR off. Already recorded: convert it in
Resolve ([resolve.md](resolve.md), "HDR and Log video"). A phone's Log mode carries no such tag in the file: tell Claude
if you recorded in Log.

### Helpers
```
python run.py find <project> "Ravan ne Sita"        # where a phrase was said (word-exact times)
python run.py find <project> "Lanka" --near 470     # only near 470 s
python run.py fixword <project> "Ravn" "Ravan"      # fix a misheard word everywhere (--at 92.5: one place; --dry: show only)
#   a word Claude puts right gets the usual spelling in the captions ("kuchh" = kuch); your own (--his) stays letter for letter, and so does --as-written
                                                    #   the lines keep their numbers (31 Dec 2026), also when the new words bring a "?" or a "."
python run.py unclear <project>                     # EK-033: the words that were hard to hear, asked once on a page
python run.py captions <project>                    # 1.0.0: every caption line as viewers will read it (the caption check)
python run.py brand [<project> [<name>|none]]       # 1.0.0: your brands, and which one a video gets
python run.py sounds [starter]                      # 1.0.0: the sound effects folder; the free starter set
python run.py gpu                                   # what runs on the graphics card, what doesn't and why; then a speech test on it
python run.py gpu --try                             # EK-016: the small models tried on your card now (they do it by themselves once)
python run.py gpu --report                          # EK-038: your chip, the list and what the trials measured, as one text to send (no names, no folders)
python run.py together <project>                    # EK-016: the checks before the final storyboard, side by side
python run.py timing <project>                      # where the time of an edit went, step by step (--all: every run)
python run.py login ["<file>"]                      # EK-017: your YouTube login file: is a login in it? With a file: check it, put it in place
python run.py access [--allow]                      # EK-020: may Claude's helpers save their answers without a permission question? --allow: add EditKaro's folders
python run.py test [--full]                         # EditKaro's own tests
```

### Where the time goes: `timing` and `gpu`
EditKaro measures every command it runs on a project, by itself. `python run.py timing <project>` shows the edit as a table:
```
           22 s       ingest --name       card: speech to text; processor: which language you speak + laughs, claps and music
           16 s       gestures            card: your recording read for face and hands; processor: where your hands are + ...
 *   2 min 06 s   2x  blur --test         card: you apart from the room + your recording read for face and hands
```
- `*` marks the longest steps, `2x` how often a step ran (its minutes are all runs together).
- "card" or "processor": where the step's models and video jobs ran. Only "processor": nothing in it used the card.
- Under the table: the time in steps (steps that ran side by side count once), a page open for your answers, the time
  between the steps (Claude's helpers, your answers), and breaks of half an hour or more.
- A B-roll search also notes how many places, videos and pictures it did and the seconds each took (EK-017). The next
  search says from that how long it will take: `python run.py broll <project> --steps`, without searching.
- The times are in `output/<project>/timing.jsonl`: the command, the names of its options, the start and the seconds. Nothing
  you typed is in it, and it stays on your computer. An edit made before the stopwatch has no times. A command that is killed
  from outside (the window closed) leaves no line.

`python run.py gpu` lists every model, every video job and the moving graphics with "card" or "processor", and the reason when it is the
processor. It starts the models that should be on the card, so it says what really happens on your computer. It also says
how much of the card's memory is in use: more than half (DaVinci Resolve open), or a game keeping the card working, counts as busy.

**The small models try themselves (EK-016 phase 2).** Finding your hands, their shape, your expression, the sound check and the
voice cleaner are not faster on every card: each question travels there and back. So the first time one runs while the card is
free, it answers the same made-up questions on the processor and on the card (a few seconds, once), and moves only when the card is
at least 1.3 times as fast with the same answers. `gpu` shows what came out, with the times. With another card or driver it is
tried again; `python run.py gpu --try` does it now. While a game or DaVinci Resolve uses the card, the processor does them.

**A card that isn't NVIDIA's (EK-038).** With an AMD or Intel chip every step earns its place the first time it runs while the chip is free:
- **Models** (your hands, your outline, what a picture shows, the words on it ...): the same questions on both, at least 1.3 times as fast with the
  same answers. Each is tried in a program of its own, so a driver that crashes doesn't end your edit: that counts as a no.
- **Writing a video**: 2 seconds of your own recording. As good a picture as the processor's (measured), at most 1.5 times as big a file, clearly faster.
- **Reading a video**: the very same pictures, clearly faster; once for each kind of recording (4K HEVC, 1080p H.264 ...).
- Your words are always written down by the processor there: ["How the words are heard on other cards"](research.md) has the numbers.

`gpu` shows every chip in the computer, which one is used, and what each trial said. A laptop with two chips uses the NVIDIA one; `"card": "amd"` in
`settings.json` chooses the other, `"off"` none. When a chip stops in the middle, the processor finishes that step.

**Moving graphics stay on the processor (EK-050).** `gpu` lists them under "Drawing". Ten of them were drawn both ways: 212 seconds on the processor, 215 on the graphics card. A flat graphic is drawn in no time;
what takes long is taking each finished picture out of the hidden browser, and the card doesn't help there. The numbers: [research.md](research.md).

### The checks side by side: `together`
`python run.py together <project>` runs `qa --listen`, the storyboard's pictures and the caption check at the same time
(`--steps "qa, captions"`: only these). Each only reads the edit and writes its own files; what they say comes one after the
other, never mixed. A step waits when it doesn't fit next to the running ones: two that need the card's memory, or more memory than
your computer has free. Steps that change the edit (`cut`, `broll --place`, `polish --build`, `export`) never run beside others.

**A join is heard once (EK-016).** `qa --listen` remembers what each join sounded like. After a change only the joins around it are
heard again, wherever the rest moved to (settings `"rebuild_all": true`: all of them).

**Nothing hidden is drawn (EK-016).** The storyboard and the critic no longer unpack your 4K frame when a full-screen clip or a
purple card covers it. A moving graphic's see-through video is written about four times as fast, with the same pictures.

## settings.json
Your defaults. Change a value, save, and the next command uses it.

**Your private settings (1.0.0):** put the values that are only yours (your folders, your usual brand, where Resolve
is) in **`settings.local.json`** next to it, for example `{"brand": "allthings"}`. It wins over `settings.json`, is
never put on GitHub, and stays when you update EditKaro.
| Key | Default | What it does |
|---|---|---|
| `language` | `"auto"` | `auto`, `hinglish`, `en` or `hi` |
| `model` | `"auto"` | the speech model (auto: large-v3-turbo on the GPU for English) |
| `hinglish_model` | `"auto"` | Hindi/Hinglish: the Hinglish model on an NVIDIA card, else large-v3-turbo |
| `device` | `"auto"` | `auto` (NVIDIA if usable), `cuda` or `cpu` |
| `mode` | `"standard"` | EK-048: how much work goes into a new video: `"basic"`, `"standard"` or `"advanced"` (the table in "mode", above); one for each kind: `{"default": "advanced", "gaming": "standard"}`; `"off"`: every switch as it stands here, as before. The switches it decides are marked "(mode)" below: to have one of them your way in every mode, put it into `settings.local.json` |
| `max_pause` | `0.6` | pauses longer than this (seconds) are shortened (1.1.0: also around a removed clap or cough; a lone "to" / "so" / "aur" left between a removed take and a pause of 1 s or more goes with the take, numbered so `keep` brings it back) |
| `pad` | `0.25` | seconds of quiet kept after a word where a pause is shortened (and 60 % of it before the next word) |
| `cut_fillers` | `true` | "um" / "uh" inside a shortened pause go too (never real words). "aa" ("aa raha hai") is a word since EK-019; only a drawn-out "aaa" (half a second) is a sound |
| `retake_window` | `180` | a line said again within this many seconds counts as a possible retake |
| `face_share_rule` | `false` | EK-019: `true` brings back the old rule about your face (about 60 % of the video, at most about 60 % clips in any minute): notes when the clips are placed, and the critic counts a long run of clips as a problem. `false`: how much your face is on screen is only a number |
| `corner_pictures` | `false` | EK-019: B-roll is full screen; a small picture beside your face only where you ask for one. `true`: small pictures are planned again on jokes and gestures (as before) |
| `teaser_look` | `"bw"` | EK-019: a cold open (lines from later first) looks like a teaser, black and white with "COMING UP" (Hindi words on screen: "आगे देखिए"), until the TV beep, when the video is longer than `teaser_min_s`. `"none"`: plain, as before |
| `teaser_min_s` | `600` | how long a video must be for that, in seconds (600 = 10 minutes) |
| `keep_action` | `true` | 2.1.0: when you stop talking but something happens on screen (you walk out of the frame, hold something up, lean to the camera), `takes` lists it as an ACTION with a small picture (`takes-actions/A1.jpg`), and the cut keeps it instead of trimming it as silence, when it ends the video or comes after the goodbye. Only long pauses (2 s or more) are looked at, and only when about a third of the picture changes, so thinking and moving your head do not count. An action in the middle of the talk is listed but kept only if you say so (`keep_pauses`). Not wanted: `"trim_actions": ["A1"]` in `cut.json`. `false`: pauses are trimmed as before, whatever happens on screen |
| `retakes_by_meaning` | `true` | EK-019: the takes list also offers a thought you said again in other words within a minute and a half ("Ravan ko koi haraa nahin sakta" ... "us se jeetna naamumkin hai"): code guesses from the meaning, and a helper reads your lines once (24 minutes of video: about 3 and a half minutes and 59,000 tokens). The last one stays; nothing goes by itself, and the same words about two different things both stay. `false`: only repeated words, as before |
| `arrange` | `false` | EK-021, "Story order": `true` = every full edit's plan also offers your video put in order by topic (your yes is always needed). `false`: only when you ask for it |
| `takes_other_words` | `true` | 2.1.0: the takes list also finds a sentence you broke off and started again in new words (it stops on a joining word like "se", "ke", "and"), the same idea said again in nearly the same words within a minute, a phrase of 3-4 words said twice in a row, and a stray word said alone before a line that has it again. The last one stays. `false`: only what 2.0.0 found (the check on a removal's first words stays on) |
| `jump_zoom` | `true` (your choice) | every other piece 8 % closer, hiding the jumps (clean.mp4, and 0.12.1 the Resolve timeline) |
| `jump_zoom_resolve` | `true` | 0.12.1: the jump zoom in the Resolve timeline too (an Inspector zoom you can change); `false`: plain cuts there (as before) |
| `jump_zoom_scale` | `1.08` | how far that zoom goes in |
| `center_face` | `true` (your choice) | 2.1.2: your face in the middle of the picture, however the camera stood. A recording a little off gets a small zoom (5-25 %) that leaves room to move the picture, one zoom for the whole recording; the position changes only at a cut or under a full-screen clip. If you sit clearly at the side for a whole recording, that is taken as on purpose and stays. In Resolve it is the clip's Zoom and Position in the Inspector. `false`: the picture as recorded |
| `resolve_copies` | `"auto"` | edit copies: `auto` (Linux yes, Windows/macOS no), `yes`, `no` |
| `edit_copy_codec` | `"dnxhr_sq"` (your choice) | `dnxhr_lb`, `dnxhr_sq`, `dnxhr_hq`, `prores_proxy`, `prores_lt`, `prores_422` |
| `edit_copy_used_only` | `false` | `true`: copies of the kept parts only (smaller; removed takes can't be dragged back in Resolve) |
| `card` | `"auto"` | EK-038: which graphics card EditKaro uses: `auto` (an NVIDIA card, else AMD, else Intel, else the processor), `nvidia` (as before EK-038), `amd`, `intel`, or `off` (the processor does everything). With a card that isn't NVIDIA's each step tries itself once and stays on the processor when the card doesn't help. `python run.py gpu` shows every chip and every step |
| `encoder` | `"auto"` | clean.mp4: `auto` (the card's encoder where it helps), `card` (the card's encoder, whoever made it, also where it isn't faster), `nvenc`, `x264` (the processor) |
| `verbatim` | (not set = off) | `true`: the speech model is asked to keep fillers and repeats |
| `style` | `"movie-review"` | the style card later phases follow (`styles/<name>/style.json`) |
| `style_by_kind` | `true` | EK-037: a gaming video follows the lines of your gaming card you said yes to (`style gaming`); `false`: EditKaro's own numbers, whatever that card says. One video: "without the card" (project.json `"style_by_kind": false`) |
| `separate_voice` | `false` | style card: split the voice off to measure sound effects and music (Demucs). Needs about 9 GB of free memory, so it is off on your 14 GB laptop; without it the card says effects weren't measured |
| `meme_folder` | (not set) | Phase 3: your meme and GIF folder, one folder per emotion (`facepalm/`, `shocked/` ...) |
| `asset_library` | `~/.cache/editkaro/assets` | Phase 3: where found clips and pictures are kept, shared by all projects |
| `library_first` | `true` | 2.1.0 (010 phase 3): the B-roll library is asked first for every place: a place with a good moment there goes to the judge without an internet search, a person whose places are all covered needs no researcher. The judge decides; a place it turns down is searched on the internet right away (`broll <project> --turned-down`). `false`: the research exactly as before, the library never asked first |
| `library_low_last` | `true` | EK-018: a low-quality clip of the B-roll library (under 480 lines, soft, another channel's watermark, filmed in a cinema hall) never covers a place: a better copy of the same moment is searched first, official uploads first, and the low one goes to the judge last, marked. See and mark them: `python run.py library --low`. `false`: they count like any other library clip, as before |
| `library_tree` | `true` | EK-023: a place looks in its own title and franchise of the B-roll library first, then wider, and never gets another version of the character (the game's, for the film). New clips are sorted by themselves once you ran `library --tree`. `false`: everything is searched at once, as before |
| `library_fresh` | `true` | EK-024: at the B-roll search, the titles of your video are checked for official videos that came out since the last check, and what fits is offered beside your library's clips. `false`: nothing is checked, "fresh footage" neither |
| `fresh_days_new` | `7` | EK-024: days between two checks of a title that came out in the last 18 months |
| `fresh_days_old` | `30` | EK-024: ... of an older title |
| `library_climb` | `true` | EK-024: a character whose best clip in your library is not official is searched again in every video that names it, and the clearer copy of the very same shot is preferred. `false`: as before (only low-quality clips are searched again) |
| `library_meaning` | `true` | 2.1.0 (010 phase 5): the library's moments are also found by what they mean, not only by matching words: "Ram aur Sita ka pyaar" finds "a romantic moment in the garden". It only changes the order of the moments that already fit (the closest in meaning comes first), and brings one scene described in other words to the judge, which never stops the internet search on its own. A small model (about 58 MB) downloads once the first time; the first search works out every moment's meaning (about 20 seconds), later ones take no time. `false`: words alone, as before |
| `library_db` | `""` (= `~/.cache/editkaro/library.db`) | 010: the B-roll library's memory: what was learned about every clip and picture, kept when its files are deleted. Next to the downloads folder, never inside it; copy it too when you move to a new computer |
| `sounds_folder` | (EditKaro's `sounds/`, else ClipKaro's) | Phase 4: your sound effects, one folder per mood (`shock/`, `funny/` ...) |
| `music_folder` | (EditKaro's `music/`, else ClipKaro's) | Phase 4: your music, one folder per mood (`chill/`, `suspense/` ...) |
| `brand_folder` | (EditKaro's `brand/`, else ClipKaro's) | Phase 4: `logo.png`, `outro.mp4`, and your fonts in `fonts/` (a `.ttf` or `.otf`; a Bold one is used first) for the text pop-ups, or (1.0.0) one folder per brand with the same inside. Hindi text keeps Poppins when your font has no Hindi letters |
| `burn_captions` | `"vertical"` | 0.8.0: captions burned into preview.mp4: `"vertical"` (vertical videos only), `true` or `false`. The `.srt` files are always written |
| `captions_script` | `"as_heard"` | 0.8.0: `"roman"` writes Devanagari words of the captions in Roman letters (roughly) |
| `text_motion` | `true` | 0.8.0: the pop-ups fade in with a small slide up, and fade out, in preview.mp4 (in Resolve they stand still) |
| `text_animations` | `"full"` | EK-043: the written jokes, single words, titles and cards of a gaming video are drawn as moving graphics (a report, a bill, breaking news, good letters), names on memes are yellow tags; `"simple"`: words with a black border that only pop, as before. Not the same as `text_motion`, which is about the pop-ups of the other videos |
| `builtin_sounds` | `true` | 0.9.0: simple sound effects made by code (a ding, a boom, a whoosh ...) when none of the sounds folders has files; your own always win |
| `resolve_placeholders` | `true` | 0.9.3: a purple card clip on V2 of the Resolve timeline wherever a picture is still needed (as long as the slot, covering what your clip should cover); `false`: the purple markers only |
| `background_blur` | `"ask"` | EK-022: `"ask"`: nothing is blurred before your yes; you are asked once, when the edit is approved (`blur --offer`). `"auto"`: the room behind you is blurred by itself when it isn't plain (`blur --check`), as from 1.2.0 to 2.2.0; `"always"`: a plain wall too; `"off"`: never, and never asked |
| `background_blur_visible_only` | not set | EK-022: `true`: only what the edit shows of you is blurred; `false`: the parts under full-screen clips too, as before. Not set: `true`, but `false` with `"background_blur": "auto"` or `"always"`, so those two do what they always did |
| `background_blur_strength` | `0.5` | 1.1.5: how strongly `blur` blurs the room behind you: 0 light - 1 strong |
| `background_blur_gpu` | `true` | 1.1.5: on Windows `blur` runs its model on the graphics card (about four times as fast); `false`: on the processor |
| `background_blur_model` | `"matanyone-e"` | EK-022: the better outline model, used as soon as its files are on this computer (`blur --get-model`; **non-commercial use only**, see `blur`); until then, and where it can't, today's model does the blur. `"rvm"`: always today's model, and you are never asked |
| `blur_keep_wrist` | `true` | EK-031: a watch or strap the outline model leaves out at your wrist stays sharp with your hand; never the room around it. `false`: exactly the model's outline, as before |
| `models_gpu` | `true` | EK-016: the small models (your hands, your expression, the sound check, the voice cleaner) on the graphics card where they are faster there with the same answers: each tried once on your computer. `false`: always the processor, as before |
| `video_gpu` | `true` | EK-016: your recording is read on the NVIDIA card without copying the pictures nobody looks at (4K 60 fps: 30-60 % faster, the same pictures bit for bit), single pictures of a 4K recording for the storyboard, the critic and the reader are read there too, and B-roll pieces of 1080 lines and more and a held last picture are written there. `false`: as before |
| `steps_together` | `true` | EK-016: several pictures, sounds or clips worked on at once on the processor's cores (the same answers), and `together`'s steps side by side. `false`: one after the other, as before (cooler and quieter on a laptop) |
| `vision_gpu` | `true` | 2.1.2: on Windows the B-roll search looks at the pictures and reads the text on them with the graphics card: about 4 times as fast, and it finds the right moment more often (the full-quality model fits there). Without a card, or when it stops, the processor does it by itself; `false`: always the processor, as before |
| `voice_clean` | `"auto"` | 0.10.0: a recording measured as noisy gets its voice cleaned; `"always"`: every recording; `"off"`: never (as before) |
| `voice_clean_below_db` | `15` | 0.10.0: `auto` counts a recording as noisy when your voice is less than this many dB above the background |
| `voice_clean_limit_db` | `null` | 0.10.0: `null` takes out as much noise as it can (your choice, B); a number such as `20` keeps some background (at most that many dB less) |
| `broll_flash` | `0.4` | 1.1.0: the shortest a B-roll may be when its right shot is shorter than 1 s (trailers cut fast) or the plan asks for a quick burst; `0`: never under 1 s (as before) |
| `broll_fit` | `"blur"` | 1.1.0: a full-screen B-roll of another shape (a portrait photo, a trailer with black bars) is shown whole over a blurred copy of itself in Resolve too (export makes small files in `resolve/fit/`); `"fill"`: cropped to fill the frame; `"as_is"`: as it is (before 1.1.0: your face or black bars around it) |
| `titles_follow_footage` | `true` | 1.1.0: a film's title shows exactly while that film's clips are on screen, and is left out when they never show; `false`: 3-4 s from the word (as before) |
| `gaming` | `true` | EK-028: a recording of a game with your webcam in it is edited as one (`gamecam`); `false`: every video as a talking video. One video: "treat it as a normal video" |
| `gaming_face_size` | `0.5` | EK-028: how large your face gets on a real reaction in a gaming video, as a share of the picture's height (0.25 to 0.9). A small webcam gets soft when it is larger |
| `gaming_quiet_s` | `8` | EK-028: a ride or walk with nothing said and nothing happening for longer than this many seconds loses its middle (2 s stay at each end). Anything else only from 1.5 times as long. A larger number cuts less |
| `gaming_pace` | `"auto"` | EK-030: how tightly a gaming video is cut. `"tight"`: every gap from 1.5 s on where nothing is said and nothing happens goes; `"calm"`: only the long empty stretches; `"auto"`: tight in a video made from a whole stream, else calm |
| `gaming_face_moves` | `"auto"` | EK-030: how your face gets large: `"auto"`: the picture glides, jumps or creeps to your webcam, whichever fits; `"large"`: always big in the middle over a blurred game (as before) |
| `stream_words` | `"auto"` | EK-034: how the words of a whole stream are written down. `"auto"`: on an NVIDIA card a quick listen to all of it for choosing, then a careful one to the chosen scenes; without a card carefully from the start. `"two-pass"`: the same; `"careful"`: everything carefully, as before (about 40 seconds for a minute of stream) |
| `game_voice` | `"lift"` | EK-053: the game's own voices are made louder where nobody in the room talks (`gamevoice`), in gaming videos begun from 1 January 2027 on. `"always"`: older ones too; `"as recorded"`: never, as before. One video: the same word as `"game_voice"` in its project.json, which `gamevoice <project>` and `--undo` write |
| `gaming_fun` | `true` | EK-040: a gaming video gets memes, written jokes, frozen pictures, black cuts and sounds where they fit; `"light"`: no clips, only the rest; `false`: none. One video: "no memes in this one" |
| `fun_folder` | nothing | EK-040: a folder with your own memes, stickers and sounds, one folder inside per feeling (`fail`, `shock`, `fear`, `win`, `funny`, `confused`, `angry`, `sad`, `awkward`, `sarcasm`, `hype`, `wait`, `cheeky`). They come first |
| `autopilot` | `"streams"` | EK-042: which videos are made without a question. `"streams"`: a video from a whole stream; `true`: every video; `false`: only when you say "autopilot" (one video: project.json `"autopilot"`) |
| `stream_videos` | `"auto"` | EK-046: `"auto"`: after a stream's first video EditKaro looks whether there is another one in it, and makes it only when a stranger would click on it too; `"one"`: always one video from a stream. One stream: "only one video from this stream" |
| `watch_page` | `true` | EK-044: a video made on autopilot ends on a page with the video, its storyboard and boxes for your feedback; `false`: only the message |
| `claude_app` | `"auto"` | EK-044: where "Send all my feedback" opens Claude when no window waits for it: `"auto"` (where you used it last), `"vscode"`, `"desktop"` (the Claude app) or `"terminal"` |
| `stream_teaser` | `"seen"` | EK-052: the opening of a video from a stream shows the moments in which something is seen, with your reaction. `"words"`: chosen by your lines, as before. Other videos: always as before |
| `teaser_trim` | `true` | Every second of that opening earns its place: the seconds in which a fresh helper sees nothing new are taken off, never your words. `false`: the parts stay as long as they were chosen |
| `teaser_words` | `true` | EK-052: in that opening a line of yours that is hard to hear stands on the picture, and so does your strongest one. `false`: no words |
| `teaser_pages` | `"new"` | Those words come sentence by sentence, and each one when it is said; before, they came by the number of letters, and a punch line could be read too early. `"new"`: in videos begun from 1 January 2027 on; `true`: in every video; `false`: as before |
| `stop_at_joins` | `"new"` | A joke that stops the video right after your sentence may stop it exactly at the cut, however little was cut out there. `"new"`: in videos begun from 1 January 2027 on (a finished one stays as you saw it); `true`: in every video; `false`: as before. One video: the same word in its project.json |
| `title_at_join` | `"new"` | A chapter card that covers the whole picture, set on the first word of a new scene, begins a moment earlier, so that the jump to that scene lies under its colour. Before, the new scene showed for a moment first and then went away again. `"new"`: in videos begun from 1 January 2027 on; `true`: in every video; `false`: exactly on the word |
| `meme_bright_start` | `"new"` | A meme that comes up out of black begins with its first bright picture. Where nothing is heard in the dark, that piece goes; where somebody speaks already, the first bright picture stands until the clip reaches it, so no word is lost. `"new"`: in videos begun from 1 January 2027 on; `true`: in every video; `false`: as before |
| `joke_calm_place` | `"new"` | Most written jokes have two or three usual places. When the picture behind the first one is busy (lights, writing, a crowd) and another one is much calmer, the joke goes there; white film letters leave a light ground for a dark one. Your webcam and the game's own writing stay free as always, and `"where"` on the joke always wins. `"new"`: in videos begun from 1 January 2027 on; `true`: in every video; `false`: always the first free place |
| `joke_off_face` | `"new"` | EK-055: a written line that would lie on your face while your webcam stands large goes to the next usual place of its design; `polish --build` says which one moved. `"where"` on the joke always wins. `"new"`: in videos begun from 2 January 2027 on; `true`: in every video; `false`: as before |
| `stop_after_game_line` | `"new"` | EK-055: a joke that stops the video waits until the line the game is writing on the picture is over, as it waits for the end of your sentence, at most 1.6 seconds in all. One joke that should stop at once: `"at_once": true` on it. `"new"`: in videos begun from 2 January 2027 on; `true`: in every video; `false`: as before |
| `teaser_hear_twice` | `"new"` | EK-055: the words that stand large in a stream's opening: where one sounds odd (the same word three times in a row, a word that takes over a second, one the machine was not sure of) those few seconds are heard again by a second model. Both hear the same: nobody asks you. They differ: both lines are named, nothing is changed by itself. `"new"`, `true`, `false`: as above |
| `teaser_small_words` | `"new"` | EK-055: a side remark of at most three small words ("bhai kya hai?") no longer keeps seconds in the opening in which nothing new is seen. What the part is there for (`"line": true`) stays, and so do words written over it; the cut says what went. `"new"`, `true`, `false`: as above |
| `gaming_gameplay` | `true` | EK-051: in a video from a stream, good gameplay counts too, also where you say nothing; the story decides what of it comes in. `false`: scenes are rated by what you say, as before |
| `gaming_entertainment` | `true` | EK-041: a video from a stream is made to entertain: no number of memes, the moment decides. `false`: the numbers of before. One video: "it's a walkthrough" (project.json `"gaming_kind"`) |
| `voice_model` | nothing | EK-047: where the voice model lies when you have it already: a folder with `env`, `code` and `weights` in it, or `{"python": "...", "code": "...", "weights": "..."}`. EditKaro only reads it. Nothing: EditKaro's own cache (`myvoice --get-model`) |
| `film_shelves` | `"new"` | (mode) EK-054: film lines come from a shelf for each kind of moment, and two helpers who see the scene choose one. `"new"`: in videos begun from 1 January 2027 on; `true`: all; `false`: as before |
| `ask_film_lines` | `true` | EK-054: where the two helpers don't agree you find the question on the watch page; `false`: never |
| `adult_humour` | `true` | EK-053: EditKaro adds cheeky, double-meaning and controversial jokes, clips and sounds where a video has room for them (never anybody fully naked, pornography, or anybody under 18 in such a way). `"18+"` (EK-054): this video is for adults, at a flirt the bolder line first; the same limits. `false`: none; what you say yourself always stays. One video: "no adult jokes in this one" |
| `fun_starter` | `true` | EK-049: your first gaming video fetches a first set of memes, sounds and music (about 125 MB), once, beside the edit. `false`: only with `fun --fill`, or your own folder |
| `fun_now` | `true` | EK-045: before a stream is edited, what people in India laugh about now is looked up, and the editor gets the list. `false`: no list, the edit is planned as before |
| `fun_now_days` | `7` | EK-045: ... again when it is this many days old |
| `joke_versions` | `3` | (mode) EK-045: so many different ideas for each written joke in a video that is made to entertain; a fresh judge picks one, or none. `2` or `4` work too. `1`: one idea and no judge, as before |
| `joke_stranger` | `true` | EK-052: that judge knows only what a viewer knows (two pictures, the last words heard) and may say "I don't get it". `false`: it is told what happens, as before |
| `fun_from_picture` | `true` | EK-052 (mode): in a video that is made to entertain a helper who hears nothing looks for what is funny in the picture. `false`: jokes come from your words and what the editor sees, as before |
| `joke_designs` | `true` | EK-048 (mode): written jokes drawn as real things (a bill, breaking news). `false`: as plain letters. One you ask for is drawn anyway |
| `gaming_music_looks` | `true` | EK-048 (mode): music at a moment, and effects over the picture (grey with rain, a red face), in a video that is made to entertain. `false`: none, except where you ask |
| `fun_replays` | `true` | EK-045: what viewers of other gaming videos watch again is measured, four more videos a week; the edit sees only what is clear. `false`: nothing is fetched, the edit is planned as before |
| `music_new_first` | `true` | EK-045: the music your videos had least often is offered first, and a new piece is checked (it plays, it isn't there already, nobody sings in it) before it goes on the shelf. `false`: the order of before, no check |
| `fun_fresh` | `true` | EK-041: new memes and sounds are looked for by themselves, beside a stream's edit; `false`: only with `fun --fresh` |
| `shelf_care` | `true` | EK-054: once a week, while nobody edits, the shelves of film lines are looked after: the same clip twice, poor pictures, clearer copies, new lines for thin shelves, worn-out lines later. `false`: nothing of it |
| `fun_fresh_days` | `7` | EK-041: ... when the last look is this many days old |
| `auto_views` | `true` | EK-029: two recordings at once: EditKaro chooses which of the two is seen when. `false`: both are lined up and cut together, your camera is shown, the other one waits on its track in Resolve, switched off |
| `learn_views` | `true` | EK-035: `learn` also compares who is on screen (your large face in a gaming video; which of two recordings is seen, and where your small picture sits), and the rules about it you said yes to are followed. `false`: not compared, and no such rule is followed |
| `learn_viewers` | `true` | SH-004: once a day EditKaro asks PostKaro whether one of your uploaded videos has enough viewers, and lays what they did over your edit (`viewers`). `false`: PostKaro is not asked, nothing is shown, no such rule is offered or followed |
| `cold_open_break` | `"tv"` | 1.1.1: what plays between a cold open and the video's real start: `"tv"` (1 s of colour bars with a beep, made by EditKaro), the path of a video of yours with its sound (best in `settings.local.json`), or `false` (a straight cut) |
| `level_voice` | `true` | 1.1.0: where a removed take meets the next one and the voice jumps 6 dB or more, the clip further from your usual level is evened out (3-10 dB; in Resolve each clip's volume); `false`: as recorded |
| `broll_fan_material` | `true` | 0.9.2: when nothing official shows a moment, fan art, fan edits and fan videos may be used (marked "fan-made" in credits.md); 1.2.0: the search then looks for fan edits and scene packs of the character itself; `false`: never (as before) |
| `gif_alongside` | `true` | 2.1.0: a short place (5 seconds or less) or a place that asks for a mood or a reaction gets GIFs in the judge's sheet next to the YouTube clips, not only after them (an exact scene still tries videos first). `false`: GIFs only when the videos give nothing clear, as before |
| `broll_gif_sources` | `["giphy", "tumblr", "klipy", "hunt"]` | 2.1.0: where B-roll looks for GIFs, in this order: GIPHY, Tumblr's fan GIFs (your free Tumblr key), KLIPY (your free KLIPY key), then the GIF hunt (`hunt`: Claude's web search for pages that show a GIF, only for places still empty). A source without its key is skipped with one line saying how to get the key. Each source is skipped when the judge already has 4 good GIFs. `["giphy"]`: GIPHY alone, as before 2.1.0 |
| `broll_video_sites` | `["youtube", "dailymotion", "archive"]` | 2.1.0: the video sites B-roll searches, in this order. YouTube first; Dailymotion (no key) when YouTube's search steps give too few clips naming the person or film, or first when the researcher says a subject lives there (an old TV serial); the Internet Archive (no key) for old material (a film or serial from the year 2000 or before, or when the researcher names it). Their clips are downloaded like YouTube's (a 360p copy to look through, full quality for what is used) and credited with the site and the uploader. YouTube is always searched. `["youtube"]`: YouTube alone, as before 2.1.0 |
| `gif_hunt` | `true` | 2.1.0: a place still empty after every other source gets the GIF hunt (`python run.py broll <project> --hunt`): the researcher helpers search the web for "<the moment> gif" pages, and EditKaro reads those pages for their GIF. `false`: no web search for GIFs (costs Claude usage: at most 2 searches a place) |
| `gif_hunt_max` | `10` | 2.1.0: the most web searches the GIF hunt makes in one video (2 a place at most) |
| `clip_edges` | `true` | EK-020: `broll <project> --place` looks at the first and last 0.45 s of every clip on the sharp file. A flash of another shot, a black frame or a channel's end card there: the clip moves inside its own shot (its place in the edit stays); a shot too short for its place makes the clip a little shorter when your face is next to it, else a NOTE names it. The same shot in two places is named too, and `broll/all-clips-01.jpg` ... show the first, middle and last picture of every clip. `false`: the clips exactly as chosen, as before |
| `check_links` | `true` | 2.1.0: right after the researchers' answers are checked (`broll <project> --research --check`), every link they found is looked at together (4 at a time, nothing downloaded, a second or two each): a link the site itself calls gone (removed, private, unavailable; a page that answers 404) is dropped from that person's links with the reason, and the library remembers it, so no later video asks again; a network error never drops one; a very long one (an hour or more, or a "scene" of 20 minutes) is named. What it learns (title, channel, length, height) is kept, so the search doesn't ask again. `false`: each link is looked at during the search, as before |
| `downloads_at_once` | `3` | 2.1.0: B-roll downloads run this many at a time (the small copies to look through, the pieces for the edit, the GIFs, Dailymotion and the Internet Archive); two of one video never at once. After YouTube refused once, they go one at a time for the rest of that step (`download_pace_s`, next row). `1`: one at a time, as before |
| `download_pace_s` | `6` | EK-017: one YouTube video starts every 6 seconds, however many downloads run together, so YouTube refuses less. When it refuses anyway, its videos rest (1 minute, then 2, then 5), the search goes on with everything else, and the refused videos are tried again at the end or when a new login file comes; none is taken for gone. `0`: no pace, bursts as before |
| `stop_at_clear_match` | `true` | EK-017: a place takes one video at a time, the best title first, and stops when it has a clear match (in that video, your links, or the videos of its person or film). A place you search again by name (`--again P6`) still looks at every one of them. `false`: up to 4 videos for every place, as before |
| `scene_links` | `true` | EK-017: when a title names the exact scene (the people, the film, "scene", short), only that video is fetched, and the judge sees every shot of it if no moment is clear. `false`: as before |
| `rebuild_all` | `false` | 2.1.0: when `polish <project> --build` runs again after a small change, the effects (hearts and the like), the held last frame and the moving graphics are kept from the last build when nothing they depend on changed (the same place, length and size; the same frame held as long), so a small change costs seconds, not two minutes. `true`: everything drawn again, as before |
| `search_steps` | `true` | 2.1.0: every B-roll place knows its need first (who must be seen, doing what, where, how exact) and the search goes step by step: one specific search, one detail more when it is too broad, one less when too narrow, the planner's words, other names, fan words. Too broad and too narrow are measured from the titles; a search almost the same as one already tried is never run; results are scored by their titles before anything is downloaded; a place left empty says why. `false`: the searches as before 2.1.0 |
| `search_steps_max` | `6` | 2.1.0: the most YouTube searches one place gets (the steps stop earlier at the first one with enough: 2 results naming everyone) |
| `lessons_to_helpers` | `true` | 2.1.0: each helper gets a short LESSONS part in its file, chosen for this video and for its own step, instead of every rule: the take decider the cut rules, the planner and the clip judge the B-roll rules, the researcher the search rules and a note about each person from earlier research, polish the finishing rules, the critic the rules that fit plus a CHECK AGAIN line (the kinds of mistake that came up most in your last videos of this kind; it is never told what was fixed). Only rules you said yes to, only the ones that fit this video's kind and people, strongest first, at most 8 lines (about 400 tokens). `false` = every rule to every helper that had a RULES line, as before |
| `history_hints` | `true` | 2.1.0: when you changed the same thing 3 or more times in earlier videos of the same kind (for example replaced 3 grim Ravan clips), the planner and the judge are told so in one line ("a hint, not a rule"). One change is never a hint, the test video never counts, and they decide for themselves. `false`: no hints (the story of each video is still kept) |
| `search_memory` | `true` | 2.1.0: every B-roll search is remembered in the library (`~/.cache/editkaro/library.db`): what it was, how many results named the people, which clip it found, whether the clip was picked, used and is still in your finished edit. A search that found a used clip for the same people and the same kind of place is tried first next time (and the usual specific search still runs after it); a search that found nothing for them is not run again (it is tried again after a year); the researcher is told both, 4 lines a person at most. `false`: nothing remembered, nothing asked |
| `vertical_broll` | `"band"` | 0.9.0: on a vertical video, a landscape B-roll clip as a band away from your face; `"full"`: the whole frame (the clip over a blurred copy of itself) |
| `first_storyboard` | `true` | 2.1.0: a full edit shows you the whole plan as a storyboard before B-roll (purple cards where pictures go, everything else as it will be) after the plan and before any search; `false`: straight from the plan to the search (as before 2.1.0). "just find the clips": skipped once |
| `proof_cards` | `true` | (mode) EK-025: a fact you state (a number, a date, a record, a law) gets a green proof card on the storyboard before B-roll, with a box for your link. `false`: no cards, no search for sources. "no proof cards" in a message: project.json `"proof_cards": false`, off for that video |
| `voice_only` | `"auto"` | EK-032: a sound file without a picture (a wav, an mp3) is a voice alone: every second gets a picture, nothing looks for a face. `false`: a sound file is refused, as before |
| `history_first` | `true` | EK-032: in a documentary, museums and Wikimedia Commons are searched before anything else (paintings, manuscripts, photos, coins; each with its year and its credit line), then stock, then YouTube. `false`: the same search as in every other video |
| `maps` | `true` | EK-032: the maps in `output/<project>/maps.json` are drawn and put into the edit. `false`: no maps |
| `plan_first` | `true` | 1.3.0: a full edit looks at you line by line (`read`) and shows you a short plan for your yes before the B-roll search; `false`: 3 directions and 3 openings to pick (as before 1.3.0). "no plan, just edit" in a message: off for that video |
| `broll_only` | `"all"` | EK-048 (mode): `"named"`: B-roll only for the films, games and people you name, and for what you ask for. Never in a video that is only your voice |
| `research` | `"deep"` | (mode) 1.5.0: researchers find where each person's and film's footage is before the B-roll search, and every source gets a map kept for later videos. `"library"` (EK-048, basic and standard mode): no researchers; your library first, then the search step by step, and newer official footage. `"quick"`: the plain search alone (as before 1.5.0). "quick B-roll" in a message: quick for that video |
| `gemini` | `true` | 1.5.0: once keys.json has a `"gemini"` key, Gemini maps B-roll taken from the internet (never your recordings). `false`: the judges map them from their sheets. "no Gemini" in a message: off for that video. 2.1.0: one video's map waits at most 5 minutes, every try included (Google sometimes never answers); then the judges map it |
| `gemini_model` | `"gemini-4-hydrogen"` | 1.5.0: the Gemini model that makes the maps (free on Google's free tier) |
| `gemini_model_busy` | `"gemini-3.8-flash"` | 1.5.0: when Google says the first model is too busy (it waits and asks again 3 times first), this one makes the map; `""`: none (the judges map it) |
| `gestures` | `true` | 1.6.0: a full edit's reader also gets what code saw your hands and face do (a heart with your hands, a hand on your chest, thumbs up, a laugh), each with its own picture; effects come out of your hands. `false`: the reader's pictures alone. "no gesture effects" in a message: off for that video |
| `critic` | `true` | (mode) 1.4.0: a full edit gets a fresh critic before the storyboard (pictures of the finished edit, facts from code, rounds of fixes; what's left is on the storyboard as "I'm not sure about these"). `false`: straight to the storyboard. "no critic" in a message: off for that video |
| `sound_onset` | `"moment"` | 1.3.0: a sound effect starts on its word, at most 0.1 s early (ClipKaro's timing), so a slow sound never gives a joke away; whooshes still peak just before their word. `"peak"`: every sound's loudest point just before its word (as before 1.3.0) |
| `storyboard` | `true` | 0.7.0: an edit with B-roll or finishing touches goes to Resolve (0.11.0) or renders only after you approve its storyboard; `false`: straight away (as before 0.7.0) |
| `save_video` | `"when_asked"` | 0.11.0: a video file (clean.mp4, preview.mp4) only when you ask ("save the video"); Resolve is where you finish and export. `"always"`: one for every edit (as before 0.11.0) |
| `learn` | `true` | 2.0.0: `final` and the Resolve messages remind you to save your finished timeline (Workspace > Scripts > EditKaro save my edit) so `learn` can offer rules from your changes. `false`: no reminders (the script and `learn` still work) |
| `my_channels` | `[]` | 2.0.0: your channels (links or @handles, e.g. `["https://www.youtube.com/@yourname"]`): a reference clip (`refclip`) from them is never sent to Gemini |
| `cleanup` | `"keep_edit"` | 0.12.0: the clean-up Claude suggests after your export: `"keep_edit"` or `"all"` (it always asks first) |
| `resolve_clean_voice` | `true` | 0.14.0: when Resolve reads your original files (Windows, Mac, `--originals`), the voice track (A1) plays a noisy recording's cleaned voice (`resolve/media/voice-part-NN.wav`, linked to its picture); `false`: the recording's own sound there (as before). On Linux the edit copies carry the cleaned voice either way |
| `resolve_app` | `""` | 0.14.0: where DaVinci Resolve is, when it isn't in the usual place (Windows: `"D:\\Resolve\\Resolve.exe"`) |
| `final_folder` | `""` | 0.11.0: where the EditKaro button tells Resolve's Deliver page to save your export (`""` = `output/<project>/final`; a folder of yours gets one subfolder per video) |
| `export_kbps` | `"auto"` | 2.1.0: the quality of the MP4 the EditKaro button sets on the Deliver page, in Kb/s (`80000` = 80 Mb/s). `"auto"` = YouTube's recommended upload rate for your size and frame rate (1080p30 8,000; 1080p60 12,000; 1440p 16,000 / 24,000; 4K30 45,000; 4K60 68,000). `0` = leave it to Resolve, as before. `resolve` tells you the size that gives ("about 6.0 GB at 80 Mb/s for 10 min") |
| `critic_hears_cut` | `true` | 2.1.0: the critic is told, as plain facts, every place where the cut kept something that looks like a fumble (a sentence that stopped half-way and its new start, the same idea said twice, a stumble) and every join the listening pass (`qa --listen`) flagged, each with its time and picture number. It answers each: a real fumble costs the cut points, "fine here" goes to your list. Places the decider called on purpose, or was unsure of, are left out. It costs a line or two of Claude tokens a fact. `false` = leave it out (also per video: project.json) |
| `preferences_to_helpers` | `true` | 2.1.0: your preferences (the bullet lines of `CLAUDE.local.md`) are written, once, at the top of the B-roll planner's, the clip judge's and the take decider's files, so they follow them before the playbook. It costs about 1,000 Claude tokens a helper. `false` = leave them out (the helpers then follow only what they read themselves) |
| `names_check` | `"start"` | 2.1.0: when the names and numbers of your video are checked: `"start"` = right after `takes` (`captions <project> --names` lists every name and number with its time; you fix a wrong one with `fixword` before the plans are made, so nothing built later points at a word that changes); `"end"` = only at the end, with the caption check, as before |
| `ask_unclear_words` | `8` | EK-033: at most this many words that were hard to hear are asked, once a video, on a page where you hear each one (`unclear`). A clear recording has none. `0`: never asked, as before. One video: "no questions about words" |
| `remember_names` | `true` | EK-033: a name you corrected is put right by itself in the next video of the same game or series, and told. `false`: nothing kept, nothing put right |
| `graphics_in_hook` | `false` | 2.1.0: a rank (#4), a divider, a topic tag and the like and subscribe buttons stay out of the hook (the cold open at the start); they belong to the video's real place, not to the teaser. `true` = they may show there. One graphic can say `"hook": true` (or `false`) in `polish.json` |
| `stack_words` | `true` | 2.1.0: the big words behind your head, when they are 2 words or more, show one word a line, one above the other, touching. `false` = one line, as before. One graphic can say `"stack": false` (or `true`) |
| `brand_font` | (not set) | Phase 4: one font file for the pop-ups, instead of the brand folder's `fonts/` |
| `max_zoom` | `0` (by the footage) | Phase 4: the strongest punch-in; 0 = 120 % for 1080p, 150 % for 4K |
| `still_motion` | `auto` | Phase 4: still pictures zoom slowly: auto (if the card's channels do it), true or false |
| `logo`, `logo_corner`, `outro` | `true`, `bottom-right`, `true` | Phase 4: your logo (70 % visible) and your outro, when the files exist |
| `asset_cache_gb` | `30` | the asset library's size limit; over it, the files of the oldest unused items go (`broll --library --clean`; 010: what was learned about them stays) |
| `cookies_file` | `""` | 1.0.0: your YouTube login, for when YouTube asks "confirm you're not a bot" (`""` = a `cookies.txt` or `www.youtube.com_cookies.txt` in the EditKaro folder, else in ClipKaro's). Sent only for a video that asks for it, as a copy (EK-017); `python run.py login` says whether a login is still in it: [user-guide.md](user-guide.md), "YouTube asks you to sign in" |
| `brand` | `""` | 1.0.0: your usual brand when the brand folder has several (a folder's name; best in `settings.local.json`). "Brand: name" for one video wins |
| `logo_shape` | `"circle"` | 1.0.0: a logo whose background fills its square is made round; `"square"` leaves every logo as it is |
| `colours` | (not set) | 2.0.0: your colours when you have no brand folder, e.g. `{"accent": "#E63946"}` (best in `settings.local.json`); a brand's `colours.json` and one video's own colours win |
| `graphics` | `true` | 2.0.0: moving graphics (a subscribe button, title cards, words behind you ...) on V6; `false`: none, as before 2.0.0. One video: "no motion graphics" (project.json `"graphics": false`) |
| `sounds_per_min` | `3` | 2.0.0: sound effects a minute at most across the video (a button's clicks count once, a song played whole not at all); the routine whooshes go first; `0`: no cap (as before) |
| `vary_repeats` | `true` | 2.0.0: a sound heard again plays slightly higher or lower and a little quieter; `false`: exactly the same each time (as before) |
| `still_note_s` | `45` | 2.0.0: `polish --check` notes a stretch this long with nothing new on screen; `0`: never |
| `min_score` | `9.5` | 2.0.0: the critic's score out of 10 an edit must reach; under it, Claude fixes the list and the critic looks again (at most `max_fix_rounds` times). `post` warns under it, never stops. project.json `"min_score"`: this video only |
| `viewer_looks` | `2` | EK-048 (mode): how often a stranger (a fresh helper) may watch a gaming video that is made to entertain before you do: `2`, `1` or `0` |
| `strangers` | `3` | (mode) EK-053: so many different strangers each time: `3` (one from the meme pages, a cheeky one, one who came for the game), `2`, or `1` (the first of them) |
| `fun_score` | `true` | EK-053: what the strangers say makes a second mark, "fun", beside the critic's "clean edit", and both must reach `min_score`; the joke judge also says whether its pick makes it laugh. `false`: one stranger, no fun mark, the critic's score alone decides, as before. project.json `"fun_score"`: this video only |
| `max_fix_rounds` | `3` | (mode) 2.0.0: rounds of fixes after the critic's first look; then it stops with the honest score. After each round the critic looks again, but only at the pictures that changed. `0`: the first look only (everything goes to your list). 1.4.0's way: `"min_score": 10, "max_fix_rounds": 1` |
| `screen_text` | `""` | 2.0.0: the language of the words on screen: `"english"`, `"hinglish"` (Roman letters) or `"hindi"` (Devanagari). `""`: not asked yet (a full edit asks once and keeps your answer in `settings.local.json`); until then a guess from the recording |
| `captions_respell` | `true` | 1.0.0: captions of a video the Hinglish model wrote down use the common spelling ("nahi", "accha", "kyunki"); `false`: the model's own ("nahin", "achchha", "kyonki") |
| `captions_neighbours` | `"new"` | More of the common spellings, and three words that are English, too, by the words beside them: "ke lie" becomes "ke liye" (never "that is a lie"), "Are bhai too" "tu" (never "me too"), "Tin star" "Teen star" (never "a tin can"). They are also in the words over a stream video's opening. `"new"`: in videos begun from 1 January 2027 on; `true`: in every video; `false`: as before |

## Your cue list
`data/retake_cues.txt` holds the phrases you say to yourself before a retake ("ek baar phir se",
"galat bola", "let me redo that" ...). Add your own, one per line, in Roman or Devanagari. A cue is
only a hint: Claude still reads what was said around it.

## Your joining words
`data/joining_words.txt` holds the small words a sentence cannot end on ("se", "ke", "ki", "mein", "aur", "and", "of",
"but" ...). When you stop on one, wait, and start again in other words, the takes list shows it as a BROKEN group and the
new start stays. A word with a `?` after it ("ka?", "bhi?") can end a real sentence, so it counts only when the new start
says one of its words again. Add your own words, or take one away if it makes false alarms. `"takes_other_words": false`
turns the whole thing off.

## Your edit instructions
`data/edit_cues.txt` holds the phrases you say to your editor while recording: "yahan zoom karo", "yahan website
dikhana", "screen pe likh dena", "isko hata dena", "zoom in here", "put a text here" ... Each line is a type (zoom,
show, text, sound, music, cut, note) and words that must come in that order, close together (`a/b` = either word).
`takes` lists every match as an INSTRUCTION; Claude decides whether it was for the editor (then the words are cut out
and the instruction goes to the B-roll or polish plan) or for the viewer ("main aapko yahan dikhana chahta hun": it
stays). Add your own phrases.

## Where things are
Everything for one video is in `output/<project>/`: `clean.mp4`, `review.md`, `resolve/` (open
`timeline.otio` in Resolve), `qa.txt`. The full list: [phase-1-clean-cut.md](phase-1-clean-cut.md#2-inputs-and-outputs).
