# User guide: the best way to use EditKaro

For you, the creator. No editing or programming knowledge needed. Words in **bold** that you don't know are in the
[glossary](glossary.md).

EditKaro edits your raw recording with Claude and hands the edit to **DaVinci Resolve**, where you check it, finish
it and export it. Used the way this guide shows, it stays fast and your laptop stays happy. Used carelessly (several
heavy jobs at once, never cleaning up), a full disk or a crash comes quickly: video files are big.

## The best way, in one look
1. **Record** with the tips below.
2. **Tell Claude:** "edit this video: <path>". Claude asks once: just take the mistakes out, or the full edit? (Say it
   up front to skip the question: "just remove the mistakes: <path>" or "edit the whole video: <path>".) Wait; Claude
   keeps you posted. A full edit shows you a short plan first: say "yes, start" or what to change.
3. **Resolve opens by itself.** Click **Workspace → Scripts → EditKaro** once. Your edit appears in its own project.
4. **Finish it in Resolve:** fill the purple cards, watch the yellow markers, change what you like.
5. **Export** on Resolve's Deliver page (the folder and name are already set): "Add to Render Queue", "Render All".
6. **Tell Claude "done"** (or "exported"). Claude finds your export, makes the video to upload, and asks before it
   cleans up.
7. **Post it:** Claude writes the YouTube and Facebook texts (with chapters), makes a short vertical **teaser** for
   Instagram, and gives you PostKaro's "Post it" link. You check and press Schedule.
8. **Clean up** when Claude asks: "clean up, keep the edit" frees many GB and keeps what is needed to build the edit
   again. (Clean up after posting: PostKaro uploads from the video file.)

## Before your first video (once)
1. EditKaro is set up ([installation.md](installation.md); Claude can do it: "install this repo"). The setup checks
   that DaVinci Resolve is installed and puts the EditKaro button into it.
2. **DaVinci Resolve** is installed ([resolve.md](resolve.md), section 3). It is free. On Linux it needs a few
   commands you run yourself; Claude gives you them in one block. On Windows and Mac it's a normal installer.
3. **Recording tips:**
   - When you mess up a line, **pause for a second, then say the whole sentence again from its start**. Saying
     "ek baar phir se" or clapping once before the retake helps too.
   - **Tell your editor what you want while you record:** "yahan zoom karna", "yahan pe meri website dikhana",
     "screen pe likh dena 50 crore", "ye part hata dena", or "zoom in here", "put a text here". EditKaro cuts those
     words out and does what they say (the phrases it knows: `data/edit_cues.txt`; add your own).
   - Keep your recording files where they are until the video is published: EditKaro and Resolve read them there.
4. **Your logo and outro** (for the full edit): one channel? Put `logo.png` (and `outro.mp4`) in the `brand` folder.
   Several channels? One folder each (`brand\allthings\logo.png`, as ClipKaro keeps them), and tell Claude which
   channel a video is for: "Brand: allthings". Details: [brand/README.md](../brand/README.md).
5. **Free keys, for better B-roll** (optional, each about a minute): GIPHY (GIFs of a scene) and Gemini (1.5.0: it
   watches the clips EditKaro finds on the internet and notes what happens when; your own recordings are never sent).
   Say **"set up Gemini"**: Claude shows you the file; you paste the key in yourself, never into the chat. Several
   free keys (from other accounts) can go in as a list: when one's free limit is used up, the next one is used.

## Try it first: "try the sample"
No recording ready yet? Say **try the sample**. EditKaro's mascot talks for a minute and a half in Hinglish and makes mistakes on purpose: a line said
three times, a sentence that stops halfway, a six-second pause. Claude takes them out, puts four pictures over the words they belong to, and
tells you how much it got right. It takes a few minutes, with no login and nothing to answer.

## Step by step

### 1. Give Claude your video
Open Claude Code in the EditKaro folder (a terminal, or the Claude app's **Code** tab: [code-tab.md](code-tab.md)) and type:

> edit this video: "C:\Users\you\Videos\ramayana raw.mp4"

Tip: in File Explorer, right-click the video → "Copy as path", and paste it. (On Linux or a Mac the path looks like
`/home/you/Videos/ramayana raw.mp4`.)
Several files? Say their order: "edit these, part 1 first: "C:\Users\you\Videos\ram1.mp4" "C:\Users\you\Videos\ram2.mp4"".
Claude then asks once: **"Just take the mistakes out, or the full edit?"** (B-roll, zooms, text, sounds). To skip
the question, say it up front: **"just remove the mistakes: (path)"** or **"edit the whole video: (path)"**. A link
works instead of a path ("edit the whole video: https://youtu.be/..."): it is downloaded first. Put a path in quotes
if it has spaces.

**Everything in one message** (fewer questions back; each part is optional):

> edit the whole video: "C:\Users\you\Videos\ramayana raw.mp4"
> It's a review, a bit funny. The film is Ramayana (2026). Brand: allthings. Cold open.
> Keep my face most of the time, real movie scenes. Links: Hanuman https://..., Sita https://...

**A gaming video or a stream (EK-028)?** Say which piece: "edit this stream: https://... from 1:02:00 to 1:07:00". EditKaro sees by itself
that it is a game and where your webcam sits, and says so in one line. Then it cuts another way: your silence is judged with the game, so a
fight or a fail stays even when you say nothing, and only loading, open menus, break screens and long empty rides go. Your face comes large for a second or
three only when you really laugh, get a shock or cheer; calm moments stay as they are. Not right? "treat it as a normal video", "my webcam is
at the top left", "my face large at 3:24", "my face stays small at 0:41".

**The whole stream, and you don't know which piece (EK-030)?** "edit this stream: https://...". EditKaro fetches all of it, reads it from
start to end, puts its best scenes together as one story, in the order they happened, and gives you the finished video, without a question on the way. Rather choose yourself? "Show me
the list first": every scene with a picture, where it is in your stream, why it is good and how long it plays, after about 40 to 60 minutes for a stream of 2.5 hours. Tick what you want
("without scene 4", "take 9 too"); nothing is cut before your yes. It is edited as every gaming video, only cut tighter. The video gets 10 to 15 minutes, by how much happens in the stream; "10 minutes" or "20 minutes" when you want another length.

**Is there more than one video in a stream (EK-046)?** Mostly not, and then you hear nothing of it. After the first video a fresh look asks whether there is another one that strangers would click on by itself. If so, it is made too, after the first one is
finished; if nobody is sure, you get one line: "make it too" makes it. "Only one video from this stream" stops it.

**All your streams at once (EK-034)?** "list my streams: `<your channel's link>`". For each one: how long it is, which parts have no sound or show a break
screen, and how much is left to choose from. Giveaways are left out.

**The fun in a gaming video (EK-040).** Where a moment asks for it, a gaming video gets what gaming channels use: a meme that says again what you just said,
a written joke (what you think, never what you say), your words popping up one by one, an emoji, the picture frozen in grey, a cut to black, a funny sound. Never
while you or the game's story talks, and never more than edited gaming videos have. For a meme, a freeze and a black cut the video waits a second or
two. Each has its row on the storyboard, with a button that takes it out; in Resolve each is one clip. "No memes in this one" switches all of it off.
**A video from your stream is made to laugh at (EK-041):** there the moment decides, not a number. Memes with a word on them ("Chat", "Me"), music that comes and goes with a chase,
a wait or a sad fail, grey rain for a loss played large, a viewer's comment you answered (never the name), and a last card. The written jokes and titles move the way creators' texts do (EK-043): they spring in, swing, come
letter by letter, in comic letters or with a glow; "calmer texts" or "only plain text" is enough to change it. Say "it's a walkthrough" when people should learn the mission from it.
Your first gaming video brings a library of memes, sounds and free music with it, beside the edit (about 125 MB, once; whoever never edits a game never gets it). "Remove the gaming library" takes it away again (EK-049).
Have memes you love? Put them in a folder, one folder inside per feeling (`fail`, `shock`, `win` ...), and tell Claude where it is: yours come first.

**Two recordings at once (EK-029)?** A tutorial (your camera and your screen) or a podcast (a camera for each person): "these two belong
together: `<camera>`, `<screen>`". EditKaro lines them up by their sound and cuts both at the same moments. In a tutorial your screen is seen while
you work or point at something, with you small in a corner, and your face for the opening, a joke, an opinion and the goodbye; e-mail addresses,
keys and messages on your screen are blurred by themselves. In a podcast the one who talks is seen, both when both laugh.
- **Before you record:** clap once at the start where both recordings hear it, and let the screen recorder record your microphone too.
  For a podcast, a microphone for each person is best. With one for both EditKaro tells the two voices apart by itself, and may ask you
  once: "who talks at 0:12?"
- **In several files?** "These belong together: `<camera 1>`, `<camera 2>` and `<screen 1>`, `<screen 2>`" (EK-036). A recorder you stopped or
  paused is no problem: while your screen was off, your camera is seen; while your camera was off and you talked on, your screen.
- **When it can't line them up** it says why and asks for one moment that is in both: "0:42 in the camera is 0:12 on the screen".
- **On the storyboard** every change of view is a beat with its reason. "Beat 4: show my face", "Beat 9: show the guest", "both there".

What you can add: what the video is and its mood ("a funny parody", "a serious review"), the film, the brand, the
opening ("cold open", "start as recorded"), "keep my face most of the time" or "more clips", "cute and
behind-the-scenes clips" or "real movie scenes", "fast and punchy" or "relaxed", your links, "no music", "no blur" (or "blur
the room behind me": else you are asked once, at the end),
"no sound effects", "B-roll only where I name someone", "and save the video". Claude keeps your words exactly as you
wrote them.

### 2. Wait: one heavy thing at a time
Claude runs the steps one by one, never two heavy ones together (your laptop has 14 GB of memory; two heavy jobs at
once have crashed it before). For a 40-minute video, roughly: writing down your words 10-15 minutes on your NVIDIA
card, finding the retakes and deciding a few minutes. **While it runs, keep other heavy apps closed** (many Chrome
tabs, a game, another video app); a crash in the middle costs more time than waiting.

**Words that were hard to hear (EK-033).** A loud game or a bad microphone, and some words are written down wrong. EditKaro finds the ones
that matter most and asks you, **8 at most, once**: a page opens, you press **Play**, hear the line, write the right word (or click it, when EditKaro has a
guess), and press **Send**. It is then right in the captions, the words on screen and the YouTube texts. "Not me" means the game is talking there: no
caption. **The edit doesn't wait for you:** what you don't answer stays as it was heard. A clear recording has no such page. A name you corrected
(a character of a game) is right by itself in your next video of that game, and you are told in one line. Say the game's name once: "this is a Lanka
2 video".

### 3. Edit copies (Linux only)
The free Resolve on Linux can't open normal phone and camera videos, so EditKaro makes **edit copies** it can open.
They are big: Claude tells you the size and your free space and asks first:

> The copies for Resolve need about 35 GB; you have 46 GB free. Make them now?

- **Yes**: the whole recording is copied (good enough to export the final video from).
- **Kept parts only**: about a third smaller, but a removed take can't be dragged back inside Resolve ("keep #N"
  still works; the copy is made again).
- On Windows and Mac no copies are needed. If your recording was noisy and its voice was cleaned, Resolve's voice track
  plays the cleaned voice there too (a sound file next to your video, linked to it; 0.14.0).

### 4. The full edit (when you asked for it)
- First **a short plan** (1.3.0), a few minutes after you start: Claude looks at you line by line (your face, your
  hands, how you say it) and writes about 15 lines: **what I understood** (what the video is, its mood, the funniest
  moments), **how I'll edit it** (the opening, how much of your face, what your jokes, scenes and introductions get,
  effects where your hands call for one), **where I'll look for clips**, and **what I'm not sure about**. Then one
  question: "Does this plan look right?" Say **"yes, start"** (or "theek hai, start karo"), or what to change:
  "change: open with the Hanuman line", "1:35 is just a joke", "Ram: only trailer clips". Nothing expensive (the clip
  search, the downloads) starts before your yes. Don't want the plan? Say **"no plan, just edit"**: then two quick
  choices, the **direction** and the **opening** (as recorded, a stronger first line, or a **cold open**: a strong line
  from later plays first).
- **Story order** (only when you ask): you talked about topic 1, then 2, then 1 again, or recorded the video in several parts?
  Say **"put it in story order"** with your request. The plan then shows, in a few lines, which topic plays when and which later
  thoughts join it, and can open with 3 to 6 short lines like a trailer. After your yes the video plays in that order, with every
  line you kept. **"Use the recorded order"** puts it back. Nobody asked? Then your order is never touched.
- **"Make it 10 minutes"** (only when you ask): say the length with your request. With the plan you get a list of what could go, the least
  important first: "The popcorn and the parking, 7:40 in your 22:10 video, not about the film, then it is 12:50". Say **"yes"**, or
  **"keep 2 and 5"**, or tick the boxes on a page. Nothing leaves before that. If the length would cost you a real point, it says so:
  "11:30 is the honest limit". The full version stays too, as a second timeline in Resolve; "polish the full one too" is possible and
  takes extra time. **"The full length after all"** puts everything back.
- **Your hands and face** (1.6.0): while it looks at you, code also watches your hands and face, 10 times a second:
  a heart you make with both hands (even a quick one), fists crossed on your chest, a thumbs up, a hand resting on your
  heart, a hand on your face, a laugh, a big smile. The plan offers an effect where you made a heart or put a hand on
  your heart ("hearts at 2:00?"), and the hearts come out of your hands exactly. Pointing and counting on your fingers
  it leaves to Claude's eyes. Don't want it? Say **"no gesture effects"**.
- **Your colours** (2.0.0), asked once per channel with the plan: from your logo, from your room, or EditKaro's
  yellow. Every text pop-up and moving graphic is drawn in them.
- **A moment to copy** (2.0.0): "this video, 0:45-1:20: copy its motion graphics" (a link). EditKaro downloads only
  that stretch, Gemini watches it, and the plan says in one line what your edit copies from it. Your own videos are
  never sent anywhere.
- **Moving graphics** (2.0.0): a subscribe button that gets clicked where you ask people to subscribe, a list's
  numbers on a badge, a tag while a long part lasts, big words behind your head on the biggest moment, in your colours
  and font, on their own track in Resolve. About 3 sound effects a minute at most, and the music drops out just before
  a big reveal. Don't want the graphics? Say **"no motion graphics"**.
- Before you see it, **a fresh critic** (1.4.0) looks at pictures of the finished edit with your words under each:
  the wrong character, a black frame, text over your face, a clip over your punchline, a studio logo inside a clip, a
  grim clip under a joke, the same shot twice, your face gone too long, a clip much shorter than what you explain.
  Claude fixes what it finds; taste, and anything that goes against your plan, is left for you. 2.0.0: it gives the
  edit **a score out of 10**, and Claude keeps fixing until it reaches 9.5 (your rule; at most 3 rounds), then tells
  you the honest score. Don't want it? Say **"no critic"**. 2.1.0: a picture EditKaro couldn't find comes to you
  at once, as one short list; what you find goes in, "not found" leaves the best there is (or your face), and the
  critic never scores those places or your own files.
- **Researchers** (1.5.0) look for your clips the way you do: for each person, which films and shows give the best
  footage, how much the video needs (lots of variety, one exact scene, a short introduction), then a web search in
  your order (official, fan edits, scene packs, behind the scenes, GIFs, pictures). Every clip they find gets a map of
  what happens in it, kept for your next video about the same people. Say **"quick B-roll"** for the plain search.
- **Fresh footage.** Your B-roll library keeps every clip, but a studio may have put out a better scene since. So the titles of your
  video are checked for new official videos by themselves: every week for a new film, every month for an old one. What fits is shown
  to the judge next to your old clip, and the better one wins. Want everything checked now? Say **"fresh footage"**. A character you
  only have in a poor copy is searched again in every video, until there is an official clip. Your old clips are never deleted.
- **Before any clip is searched** (2.1.0), a **storyboard before B-roll**: the whole plan, beat by beat, named after
  your video ("Ramayana review: storyboard before B-roll"): a purple card wherever a picture will go (saying what it
  will show), the zooms, words on screen, effects, graphics, the cold open and the TV beep as they will look, and
  under each picture every line you say (tell Claude if a word is written wrong). Write in the box under any beat you
  want changed (for a pile of photos: the people you want), then press **Send my changes** or **Looks good, go
  ahead**. Nothing is searched before you say go ahead.
- **Green cards: proof for a fact you state** (EK-025). You say "the Ramayan has 24,000 verses": that page shows a green card at the
  line. **Under every beat are two boxes:** *Your feedback* (any wish, in your words) and, below it, one for a link or a file. At a green card
  paste the page that proves it (an article, a government page), or the path of a PDF or a picture on this computer; leave it empty and
  Claude looks for the source. No proof wanted there? Press **No proof here**. At every other beat the lower box is for a clip or a picture you
  found yourself. Opinions get no card, and a video without facts looks as before. "Beat 7: no proof" takes one out; "no proof cards" for
  the whole video.
- **What happens with it:** the real page comes on screen while you say the fact, runs down to the sentence and marks it, with the site's name
  and the date always there. Is your number not the one on the page? You are shown both first, and you decide; your words are never changed.
  A page that is blocked, paid or asks for a login is never shown and never gone around: your face stays, and the final storyboard says
  why. **You can read it yourself?** Save it as a PDF (Ctrl+P, "Save as PDF") and give the file's path. A photo of a form works too.
- **A blocked page is not the end** (EK-031): Claude has up to 4 spare pages a fact and opens the next one by itself. When none can be shown,
  you see all of them with the reason ("it asks for a login first"). Paste one of them again, and its box tells you so within a second or two; one
  click opens it once more.
- **In a vertical video** the page looks as on a phone: narrow, with its marked words as large as your captions (EK-031).
- **One page by hand:** `python run.py capture "<link or file>" --quote "<the words on it>"`.
- Then the **final storyboard**: the same page with the real clips (`storyboard/storyboard.html`), and at the top what
  came out different and the critic's short list, **"I'm not sure about these"**, by beat. Answer on the page the same
  way, or say **"approved"**, or change things by number: "Beat 7: no zoom". "Just open it" skips it.
- Then **one question: the room behind you, blurred or not?** You get one picture before, one after, your edge close up, and the
  minutes it takes for this video. "Yes", "no", or "yes, but not the scene where I show my room". Only the parts where you are on
  screen are blurred. Answer before you edit in Resolve: a blur made later comes in a new timeline. A plain wall: no question. With your
  first blur Claude also asks once about the better outline model (109 MB; its makers allow non-commercial use only). A no is fine: the
  other model does it.
- What EditKaro couldn't find (a picture, a clip) is never guessed: it becomes a **purple card** in Resolve and a line
  in `todo.md`. **Have it yourself?** Put the file into `output/<project>/mine/` named after the card (`P8.jpg`,
  `P8.mp4`) and say "I put my files in".

### 5. In DaVinci Resolve
Claude opens Resolve for you and lists what is left (each purple card: its time and what goes there).
1. **Workspace → Scripts → EditKaro** (any page). The very first time, restart Resolve once if it isn't in the menu.
2. It makes a **project named after your video** with two timelines:
   - **"v0 EditKaro - don't touch"**: the edit as EditKaro made it. Your safe starting point.
   - **"v1 my edit"**: your copy, already open. **Work here.**
3. **Save points, like git:** before a big change, right-click your timeline in the media pool → **Duplicate
   Timeline**, name it v2, and keep working. Gone too far? Open the older one. (Ctrl+Z only goes back so far, each
   page has its own list, and it's lost when Resolve closes; Redo is **Ctrl+Shift+Z**, not Ctrl+Y.)
4. Go from marker to marker: **purple** = put your clip on V2 right over the purple card, the same length;
   **yellow** = EditKaro wasn't sure, watch it; **red** = something was removed (hover to read what).
5. The basics of editing in Resolve in plain words: [resolve.md](resolve.md), section 7.

### 6. Export
**Before you export** (2.0.0), with your finished "v1 my edit" open: **Workspace → Scripts → EditKaro save my edit**.
It saves what you changed, so later you can say **"learn from my edit"**: the changes you made again and again
(every title earlier, the sounds taken out ...) are offered as rules, one by one; only your yes adds one.
In a gaming video, a tutorial or a podcast it also sees **who is on screen** (EK-035): "2:15 your face stays small. EditKaro had made it
large for a smile." The third time, or in the second video, it asks: "Don't make my face large for a small smile, in gaming videos. Yes or
no?" After your yes the next video does it by itself, and the storyboard names your rule. Best way to change it in Resolve: click the clip and
press **D** (switched off) or **Delete**, or drag its end; a compound clip can't be read.

On the **Deliver** page the folder (`output/<project>/final/`) and the name are already set by the button. Check, then
**Add to Render Queue** → **Render All**.
- **Windows and Mac:** you get an MP4, ready to upload.
- **Linux (the free Resolve):** it can't make MP4, so it saves a big file (the button picks a format that fits on your
  disk, and warns you when space is short). EditKaro turns it into the MP4 in the next step.

### 7. Tell Claude "done"
Say **"done"**, "exported" or "I exported it". (Even days later, in a new chat: Claude looks for finished exports when
you start.) Claude:
1. finds your export and checks it is finished (a file Resolve is still writing is left alone);
2. makes **`<project>-upload.mp4`**, the video you upload: picture as YouTube recommends, sound evened to YouTube's
   loudness (-14 LUFS). An MP4 from Windows or Mac that is already right is used as it is;
3. asks whether to **clean up**.

### 8. Post it: YouTube, Facebook, and a teaser on Instagram
Say **"post it"** (Claude offers it after "done"). Claude:
1. writes the texts: the YouTube title, description, tags and **chapters** (the clickable parts under the video), the
   Facebook text, and the clips' credits (who owns the trailers and pictures you showed) at the end;
2. makes a **teaser** for Instagram with ClipKaro: a 15-45 second vertical clip, your strongest moment (or a few
   from different parts), with captions, ending with "full video on YouTube" and the link;
3. gives you PostKaro's **"Post it"** link. Check the texts, pick the time, press **Schedule**.

PostKaro then uploads the long video to YouTube (as a normal video) and to your Facebook Page (as a normal Page
video). It **holds the Instagram teaser** until the YouTube video is up, writes the video's link into its caption, and
posts it at least 15 minutes after the video goes public, so the link always works. Instagram doesn't make links in
captions clickable: put the link in your Instagram bio too. Say "no teaser" to post only on YouTube and Facebook.

### 9. Clean up (Claude always asks first)
| Say | What goes | What stays |
|---|---|---|
| **"clean up, keep the edit"** (suggested) | edit copies, saved videos, Resolve's big export (once the upload video exists), B-roll downloads only this video used | your upload video, the plan files (a few MB): the edit can be built again later |
| **"delete the whole project"** | everything else | your upload video, `credits.md` (who to credit for the B-roll), `project.json` |
| "not now" | nothing | everything |

On Windows, **close Resolve before the clean-up**: Windows can't delete a file a program still has open. If you forget,
nothing breaks: the clean-up deletes everything else and tells you which files to try again after closing Resolve.

Your recordings are **never** touched. After a clean-up the Resolve project shows its clips as missing (red); delete
that project in Resolve's Project Manager if you don't need it. To see the sizes first: "what would a clean-up
delete?". On the Ramayana demo (a 6:28 4K recording) "keep the edit" would free about 25 GB.

## What to say
| You say | What happens |
|---|---|
| "edit this video: <path>" | Claude asks once: just the mistakes out, or the full edit? |
| "just remove the mistakes: <path>" / "clean cut: <path>" | the clean cut, checked, then Resolve opens with the edit one click away |
| "edit the whole video: <path>" / "full edit: <path>" | the clean cut, a short plan for your yes, B-roll, polish, the storyboard, then Resolve |
| "yes, start" / "theek hai, start karo" · "change: ..." | your answer to the plan |
| "edit this stream: (link), from 1:02:00 to 1:07:00" | only that piece; the times are the stream's own |
| "edit this stream: (link)" · "edit this stream, 10 minutes: (link or file)" | the whole stream is read and its best scenes become the finished video, without a question |
| "is there more in this stream?" · "make the second one too" · "only one video from this stream" | another video from the same stream, only when it is really there |
| "show me the list first" · "ask me" | you tick the scenes; the video waits for your yes |
| "autopilot" · "edit this video on autopilot: (path)" | any video without a question: the finished video, and a list of what was decided for you |
| "show me the finished video" | the watch page: the video, its storyboard, a box under every picture, one button that sends your notes to Claude |
| "edit the whole video: (a voice recording)" | EK-032: a documentary from your voice alone: every second gets a picture, old ones first; maps and dates where they help |
| "no maps" · "that place is wrong on the map" | a documentary without maps · the map is made again from another source |
| "treat it as a normal video" · "my webcam is at the top left" | a gaming video corrected |
| "no memes in this one" · "only sounds and jokes, no meme clips" · "take U3 out" · "a meme at 4:12" | the fun of a gaming video |
| "my memes are in (folder)" · "never use this meme again" | your own memes come first; one taken off the shelf for good |
| "fill the gaming library now" · "remove the gaming library" | the first memes, sounds and music before your first gaming video; or all of them away (the size first, then your yes) |
| "my face large at 3:24" · "my face stays small at 0:41" · "no attempt counter" | a gaming video: one large face more or less, no "Attempt 2" text |
| "these two belong together: (camera), (screen)" | a tutorial or a podcast from two recordings, cut together |
| "these belong together: (camera 1), (camera 2) and (screen 1), (screen 2)" | the same when a recording is in several files |
| "Beat 4: show my face" · "Beat 9: show the guest" · "leave E2 visible" | two recordings: another view there; something on your screen stays readable |
| "no plan, just edit" | a full edit without the plan (the direction and the opening to pick instead) |
| "no critic" | a full edit without the critic's look before the storyboard |
| "quick B-roll" · "no Gemini" | a full edit with the plain clip search, no researchers · without Gemini's maps |
| "sort my library" | Claude's helpers read the titles of the clips that are on no shelf yet, once each, and put the sure ones under their film, show, anime or game ([docs/library.md](library.md)) |
| **"fresh footage"** | every film, show and game of this video is checked for new official clips now, whatever the date |
| "no gesture effects" | a full edit where code doesn't look at your hands and face (no hearts or heartbeats offered from them) |
| "no motion graphics" | 2.0.0: a full edit without the moving graphics (the plain text pop-ups stay) |
| "this video, 0:45-1:20: copy its motion graphics" · "use its colours" | 2.0.0: a moment of another video to copy from; its colours for your pop-ups |
| "learn from my edit" | 2.0.0: after **EditKaro save my edit** in Resolve: your repeated changes offered as rules (EK-035: also whose face or which recording you put on the screen) |
| **"save the video"** / "save the preview" / "render it" / "mp4 de do" / "I want to watch it here" | a video file of the edit, here in `output/<project>/` (`clean.mp4`, and `preview.mp4` with B-roll and polish). Only when you say so: a video saved before you finished in Resolve still has the purple cards, and it takes GB |
| "open it in Resolve" | Resolve starts with the latest edit in the button |
| "keep #12" / "remove 3:12 to 3:15" / "that word is wrong: X should be Y" | the change, then the edit is made again; click the button again in Resolve (new "(2)" timelines appear; your old v1 stays) |
| "make the Resolve copies" / "kept parts only" | the edit copies (Linux) |
| **"done"** / "exported" | your export is found and the upload video made, then Claude asks about the clean-up |
| **"post it"** / "no teaser" | the texts with chapters, the Instagram teaser (or not), and PostKaro's "Post it" link |
| "what did my viewers do?" | SH-004: where people went back in your uploaded video and where they left, over your edit (from about 1,000 plays on, for a video posted with PostKaro) |
| "basic mode" · "standard mode" · "advanced mode" | EK-048: how much work goes into a video, and so how much of your Claude limit it takes ([usage.md](usage.md), "mode") |
| "make my voice: (a recording of the 11 lines)" | EK-047: a copy of your own voice, on this computer only ([your-voice.md](your-voice.md)) |
| **"clean up, keep the edit"** / **"delete the whole project"** | the clean-up (Claude shows the list and sizes first) |
| "what would a clean-up delete?" | the list with sizes; nothing is deleted |
| "let me review it" | the review studio in your browser (it makes its own small video to play) |
| "add to my preferences: ..." | a line in `CLAUDE.local.md` (private), followed every time |

## Keep your laptop happy: disk space and memory
Video work is heavy. These habits avoid a full disk and crashes:
- **Know the sizes.** Your phone's 4K 60 fps video is about 450 MB a minute. Edit copies are much bigger: about
  2.8 GB a minute at 4K 60 fps in DNxHR LB, about three times that in DNxHR SQ. Resolve's export on Linux is about the
  same as LB, or more (ProRes 422 HQ, Resolve's own suggestion, would be about 50 GB for a 5-minute 4K 60 fps video: the
  EditKaro button picks a smaller one).
- **Keep 20-30 GB free** before you start a video, more for long 4K ones. Claude shows the free space before every
  big step.
- **Clean up after every published video** ("clean up, keep the edit"). Don't let old projects pile up: on this laptop
  one forgotten 4K project took 25 GB.
- **Save a video file only when you need one:** Resolve already shows you the edit.
- **One heavy job at a time:** transcription, edit copies, exports, a saved video. Don't export in Resolve while
  Claude makes edit copies.
- **Close heavy apps** (lots of Chrome tabs, games) while Claude works or Resolve exports.
- On Windows, keep the EditKaro folder out of OneDrive (it would upload many GB).

## Things to know
- **Your original files must stay where they are.** EditKaro and Resolve point at them. Moved a file? Put it back,
  or tell Claude the new path.
- **Your recordings stay on your computer.** Claude reads the words and looks at small pictures from them; the cutting, the
  models and the edit run on your computer. What it downloads: the speech models (the first time) and the B-roll it finds.
- **Captions** come as a file (`resolve/captions.srt`): in Resolve File → Import → Subtitle; on YouTube Subtitles →
  Upload file.
- **Your preferences:** "add to my preferences: ..." and Claude follows it every time (`CLAUDE.local.md`: yours,
  on this computer only; EditKaro's own defaults are in CLAUDE.md, "My preferences").
  2.1.0: your preferences are also written into the B-roll planner's, the clip judge's and the take decider's files by
  code, so none of them can miss one (about 1,000 Claude tokens a helper; settings `"preferences_to_helpers": false`
  leaves them out).

## If something goes wrong
| What you see | What to do |
|---|---|
| EditKaro isn't in Resolve's Scripts menu, or nothing happens when you click it | restart Resolve once; then [resolve.md](resolve.md), section 9 |
| Resolve shows red "media offline" clips | on Linux the edit copies are missing (say "make the Resolve copies"), or a recording was moved; [resolve.md](resolve.md), section 5 |
| "Your disk is nearly full" | say "what would a clean-up delete?" for this or an older project; empty the Trash |
| The laptop froze or Chrome crashed during a step | close heavy apps and tell Claude "continue": it picks up where it stopped |
| Claude says the GPU can't be used | it still works, slower. Ask Claude to run `python run.py gpu` (`python3` on Linux and Mac) and follow what it says |
| An edit takes too long | ask Claude "where did the time go?" (`python run.py timing <project>`): every step with its minutes |
| A line you said once is missing | say "keep #N" (find N in review.md), and tell Claude it was a real line |
| Resolve plays slowly | [resolve.md](resolve.md), section 9 (lower the playback resolution) |
| You pressed Ctrl+Z too often in Resolve | Edit → History → Open History Window, click the bottom line (only while Resolve is open); or click the EditKaro button again |
| Claude says "YouTube needs a new login file" | Make one (2 minutes) and paste its path: see below. The search goes on meanwhile |

### YouTube asks you to sign in
Sometimes YouTube asks a computer to prove it is a person ("Sign in to confirm you're not a bot"). EditKaro then needs
your YouTube login, saved as a small file. Claude tells you when, and the work goes on meanwhile: other places, other
sites, GIFs and your library. The videos YouTube refused are tried again when the new file is there, and at the end.

**Do I need this every time? No.** Most videos need no login at all. One file keeps working until YouTube ends that
login (nobody can say how long: days or weeks); then you make a new one the same way. Claude watches for it and asks you:
before a long search, when it sees that no login is left in your file, or in the middle of one, when YouTube asks.

**Making the file (about 2 minutes):**
1. Once: add the extension **Get cookies.txt LOCALLY** to your browser. Open its details page (right-click its icon →
   Manage extension) and switch on **Allow in Incognito**.
2. Open a new private (incognito) window and log in to YouTube there. Then open `https://www.youtube.com/robots.txt` in
   that same tab. Have no other private tab open.
3. Click the extension and press **Export**. It saves `www.youtube.com_cookies.txt`.
4. Close the private window. Don't log out: logging out ends the login in the file too.
5. Paste the path of the file to Claude ("C:\Users\...\Downloads\www.youtube.com_cookies.txt"). Without Claude:
   `python run.py login "<the path>"`. A search that is running finds the new file by itself.

Why a private window: YouTube changes the login of an open tab every now and then, and the exported file stops working.
A private window you close stays as it was.

- `python run.py login` says whether the file still has a login in it. It never shows what is in the file.
- Your login is sent only for a video that asks for it, so most downloads never use it. EditKaro works with a copy: your
  file stays as you exported it.
- YouTube doesn't like many downloads with one login and can limit an account. That is why EditKaro uses it so little. A
  second Google account, only for this, is the safer choice.
- The file is never put on GitHub. Keep it as safe as a password: it opens your YouTube account.
- Already made one for ClipKaro? EditKaro uses that one too (ClipKaro's folder, next to EditKaro).
- If YouTube asks again later, it has ended that login: make a new file the same way.
- "Too many requests" is something else: nothing for you to do. EditKaro lets YouTube rest and comes back by itself.
- On Windows, Chrome, Edge and Brave lock their logins, so the file is the way that always works.
