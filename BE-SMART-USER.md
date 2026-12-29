# Be a smart user: EditKaro

How to get a pro edit **and** use as little of your Claude plan, your disk and your laptop's memory as possible:
what to ask for, when, and the habits that make every next video easier.

**Where the cost is.** EditKaro's own programs (writing down your words, cutting, the checks, the files for
Resolve) run on your computer and use none of your Claude plan. **Claude's reading and deciding** is what costs
usage, and the B-roll search is the biggest part of it. Your **disk** fills with video copies, and your **memory**
(14 GB on this laptop) with heavy jobs run at the same time.

---

## 1. The biggest saver: record smart

A clean recording needs less fixing, less deciding, less usage.

| Habit | Why it helps |
|---|---|
| Messed up a line? **Pause a second, then say the whole sentence again from its start.** | EditKaro finds the retake for sure and keeps the complete take. |
| Say **"ek baar phir se"** (or clap once) before a retake | Makes it even surer, with fewer unsure (yellow) markers to check. |
| Say your edit wishes **while recording**: "yahan zoom karo", "yahan meri website dikhana", "screen pe likh dena 50 crore", "ye part hata dena" | Claude doesn't have to guess: the words are cut out and the wish is done. |
| Record in a quiet place, mic close | No voice cleanup needed (it's automatic when noisy, but clean sound is always better). |
| **Streaming or recording a game? Record your voice and the game on separate sound tracks** (your recording program's settings: the mic on track 2, the game on track 1), and the webcam as its own file too when you can | One mixed sound can't be taken apart: the game can't be made quieter under your words, and a small webcam gets soft when it is shown large. EditKaro edits the mixed one today; separate files are the next step. |
| **Two recordings at once (a tutorial, a podcast)? Clap once at the start**, and let the screen recorder record your microphone too. For a podcast: a microphone for each person | Both are lined up by their sound, for sure and in seconds; and who talks is clear without a question |
| HDR and Log off on the phone (unless you'll grade colour) | No washed-out picture to fix. |
| Keep the recording files where they are until the video is posted | EditKaro and Resolve read them there. |

---

## 2. Ask for the right amount of editing

| You want | Say | What happens | Claude usage |
|---|---|---|---|
| **Just remove the mistakes** | "just remove the mistakes: (path)" (or "edit this video", then pick it) | The clean cut: retakes, stumbles, long pauses out. Resolve opens with it. | **lowest** (Claude reads only a short list of likely mistakes, not your whole transcript) |
| **The full pro edit** | "edit the whole video: (path)" | Clean cut; Claude looks at you line by line and shows a short plan for your yes (1.3.0); then researchers look for each person's best clips (1.5.0), B-roll, zooms, text, sounds, music if it fits; a fresh critic checks the edit and Claude fixes what it finds (1.4.0); a storyboard to approve, then Resolve. | **highest** (B-roll is most of it; the plan adds a little, and saves usage when it catches a wrong direction early) |
| **A shorter video** | say the length in the **first** message: "edit the whole video, make it 10 minutes: (path)" | You see a list of what could go and tick it, before any clip is searched. The full version stays too. | one short extra reading, and **less B-roll to search**; asked after the B-roll, the clips of the lines that go were searched for nothing |
| Only pictures of what you name | "add B-roll" (after the clean cut) | Trailers, scenes, pictures of what you talk about; purple cards where nothing was found. | high |
| Only zooms, text, sounds | "polish it" | No B-roll search: much lighter than the full edit. | low-medium |
| Your own style, learned once | "make the style card" | Measures how the channels you like edit; every later video follows it. | once per set of channels, not per video |
| Your gaming style, learned once | "learn how these gaming videos are edited: (2 or more links)" | A table: what EditKaro does, what they do. You say yes line by line; every gaming video you begin after that follows it. | once: one short helper per video |
| To review in the browser | "let me review it" | Every decision on one page: approve, swap, remove; your corrections become rules. | low, and the rules save usage later |

### What an edit really uses (measured on real videos, December 2026)

Be ready for this before you start: a full edit is a lot of work for Claude, much more than cutting clips from a video.

| The edit | Claude usage (tokens written and read new) | Time |
|---|---|---|
| **The mistakes out** of a 24-minute recording | about 0.8 million (some parts were moved around too) | under an hour |
| **The full edit** of the same recording: a 16-minute film review with 131 places for B-roll | about **13 million**: two thirds of it for the B-roll, about 65,000 for each place | 4 to 5 hours, most of it the B-roll search |
| **A live stream of about an hour** to a funny video of 10 to 15 minutes | about **6 to 9 million**; reading the stream is only about 0.5 million of it, the jokes and the polish are half | 3½ to 9 hours, 5¾ on average (several were made side by side) |
| A stream of 2.6 hours to a video of the same length | about 11 million | the same, and a longer first step |

- **What is counted:** what Claude writes and what it reads for the first time. On top it looks again and again at what it already knows (50 to 140 million tokens in one edit); that costs much less, but it
  isn't free. The window that leads several edits at once is not in the stream numbers.
- **What it means for your plan:** nobody outside can see that. Type `/usage` before and after your first edit, then you know your own number. On a small plan start with "just remove the mistakes", because a
  full edit can reach your usage limit in the middle. Nothing is lost then: every step is saved, say "go on" when the limit is back.
- **What makes it cheaper:** fewer pictures ("B-roll only for the films I name"), your own files in `mine/`, a second video about the same films (the library knows the clips already), all your wishes in the first
  message. **What makes it dearer:** doing a finished video again costs nearly the whole edit once more.
- The review was measured before the B-roll search got leaner (24 Dec 2026), so the next one should need less. The time is from a laptop with a 4 GB graphics card.

### Which request for which video

| Your video | Smart choice |
|---|---|
| A quick talking-head update, a vlog you'll finish yourself | "edit this video": the clean cut, then add what you like in Resolve. |
| A review or explainer you want to look pro | "edit the whole video". |
| A long video (40+ minutes) on a small plan | "edit this video" + "polish it": B-roll only where it matters ("B-roll only for the films I name"). |
| You already have the pictures and clips | Put them into `output/<project>/mine/` **before** "add B-roll" (best named in the order you talk about them: `01-website.mp4`, `02-dashboard.png`): no searching or judging needed for those. |
| A piece of a long stream | "edit this stream: (link), from 1:02:00 to 1:07:00": only that piece is downloaded and read. |
| A whole live stream | "edit this stream, 10 minutes: (link or file)": it is read from start to end, and you get its best scenes as one story, with tick boxes. Do it soon: Twitch deletes old streams after days or weeks. It costs more of your Claude plan than a piece (a stream of 2.5 hours: 6 helpers read it), and about 12 GB of free disk. |
| A story you only tell, without a camera | Record your voice as one sound file: "edit the whole video: (the wav)". Every second gets a picture, so it costs more pictures to look at than a review: 5 to 10 minutes is a good start. Say the years and the places out loud: they become the cards and the maps. |
| A vertical video for Shorts / Reels | Just record it vertical: EditKaro edits it as vertical (titles clear of the apps' buttons, B-roll as a band). |

---

## 3. What is on by itself, and what you ask for

**On by itself.** You do nothing. Don't want it? Say the words on the right in your first message, or change the setting for good
(`settings.local.json`; every key: [docs/usage.md](docs/usage.md#settingsjson)).

| What | When | To switch it off |
|---|---|---|
| Retakes, stumbles and long pauses out | every edit | - ("keep #12" brings one back) |
| A small zoom on every other piece, your face in the middle | every edit | `"jump_zoom": false`, `"center_face": false` |
| A noisy recording's voice cleaned | when it is measured as noisy | `"voice_clean": "off"` |
| A game with your webcam noticed, and cut as one | when it sees one | "treat it as a normal video" |
| The short plan, and the storyboard before B-roll | full edit | "no plan, just edit" |
| B-roll, full screen; the library first, then the internet | full edit | "B-roll only where I name someone", "quick B-roll" |
| Your library's clips sorted by film, show, anime and game | the new clips, in every video | `"library_tree": false` |
| New official videos of your films looked for | every 7 days for a new film, every 30 for others | `"library_fresh": false` |
| **Proof cards:** the real page for a fact you state | full edit, any kind of video, about one a minute | "no proof cards", or **No proof here** at one beat |
| Effects on your hands, moving graphics, words behind you, sounds | full edit | "no gesture effects", "no motion graphics", "no sound effects" |
| The hook in black and white with "COMING UP" | a video over 10 minutes that opens with later lines | `"teaser_look": "none"` |
| The critic | full edit | "no critic" |

**It asks you first.** Nothing happens before your yes.

| What | When it asks | To answer early |
|---|---|---|
| **The background blur** | once, at the very end, when you approved the edit: one picture before, one after, and the minutes | "blur the room behind me" or "no blur" in your first message |
| The better outline model for the blur (109 MB, non-commercial use only) | once, with your first blur | "yes, get the better blur model" / "no, keep the other one" |
| The colours of your channel | once a channel | "my colours are yellow and black" |
| Cleaning up after your export | after every video | "clean up, keep the edit" |

**Only when you say it.**

| Say | What you get |
|---|---|
| "make it 10 minutes" | a list of what could go; nothing leaves before your yes, the full version stays |
| "put it in story order" | your topics in order, a short list first |
| "fresh footage" | everything checked for newer official clips now |
| "sort my library" | the clips whose title only a person understands are read once and get their shelf |
| "fill the gaming library now" | the first set of memes, sounds and music (about 105 MB, 50 minutes) before your first gaming video, instead of beside it |
| "remove the gaming library" | you see how big it is, and only your yes deletes it; your own memes stay, and the next gaming video brings it back |
| "save the video" | a video file (else you export in DaVinci Resolve) |
| "this video, 0:45-1:20: copy its motion graphics" | a moment of another video as the example |
| "small pictures beside me" | B-roll in a corner instead of full screen, where you ask for it |
| "post it", "clip this" | the posting texts; shorts (with PostKaro and ClipKaro) |
| "try the sample" | a made-up recording edited in a few minutes, to see how it works |

---

## 4. Edit like a pro

1. **Read the plan, then say "yes, start"** (1.3.0): a minute of your time before the expensive part. Correct what it
   got wrong ("1:35 is just a joke", "open with the Hanuman line"): every later step follows it. (With "no plan, just
   edit": **pick the direction and the opening** when Claude offers them: "tight and punchy" vs "a calm conversation"
   changes how short the pauses are and how many zooms and sounds.) A **cold open** (a strong line from later, played
   first) is the pro hook for reviews.
2. **Approve the storyboard by beat number:** "Beat 7: no zoom", "Beat 12: another clip". Change only what's wrong:
   the rest stays, and nothing is searched again. Start with the critic's list at the top ("I'm not sure about
   these", 1.4.0): the critic already caught and fixed the plain mistakes; those are the calls left for you.
3. **Paste the proof while you look at the first storyboard** (EK-025). A fact you state gets a green card with a box. You read it somewhere
   this week? Paste that link: it is faster and surer than a search. Is it a paid article, or a site that turns programs away? Save the
   page as a PDF first and paste the file's path. Give the official page when there is one. Your number is not the page's number? You see
   both and decide. Say the fact with its number and you get the best cards: "24,000 verses", not "a lot of verses". It works in every kind of
   video: a review, news, an explainer, a podcast. No proof wanted at one beat? Press **No proof here**, or write it in the feedback box.
4. **The blurred background: decide once, at the end** (EK-022). When you approve the edit you see one moment before and
   after and the minutes, and say yes or no, before Resolve opens. Why not earlier: it is the slowest step of all, about
   5 minutes for each minute you are on screen in 4K 60 fps (almost an hour for a 16-minute video). If you like
   the video better without it, that time is saved, and a part you change is not blurred twice. Say it before you edit in
   Resolve: a blur made later comes in a new timeline, without your changes. Record with something light behind your hair and hands:
   black in front of black is the one thing the blur still gets wrong for a moment (a dark watch in front of a black bag; its lit face is kept, EK-031).
5. **In Resolve, work in "v1 my edit"**; "v0 EditKaro - don't touch" is your safe starting point. Before a big change,
   right-click your timeline → Duplicate Timeline (v2, v3 ...): your save points.
6. **Go marker to marker:** purple = put your clip over the purple card, the same length; yellow = EditKaro wasn't
   sure, watch it; red = something was removed (hover to read what).
7. **Export from the Deliver page** the button set up, then say **"done"**: EditKaro makes the video to upload at
   YouTube's loudness and checks it.
8. **"Post it"**: the YouTube and Facebook texts with chapters, and a vertical teaser for Instagram.
9. **Teach it once:** "add to my preferences: never cut my intro 'Namaste dosto'", "keep pauses shorter",
   "my videos are in Hinglish". Every later edit follows them, with no questions.
10. **Show, don't describe** (2.0.0): a moment you love in another video says more than a paragraph: "this video,
   0:45-1:20: copy its motion graphics". The plan tells you what it will copy.
11. **Let it learn from your Resolve work** (2.0.0): before exporting, Workspace > Scripts > EditKaro save my edit;
   later "learn from my edit". What you fix again and again becomes a rule, with your yes, so the next edit needs
   less fixing.

---

## 5. Save tokens: the habits

1. **Choose the lightest request** that gives the video what it needs (section 2). A clean cut plus your own touches
   in Resolve is often enough.
2. **All your wishes in one message:** "edit the whole video: (path), the film is Ramayana (2026), cold open, no
   music". Fewer questions back and forth.
3. **Tell it the film or topic up front** ("the film is Ramayana (2026)"): B-roll doesn't have to ask.
4. **Fewer B-roll items = much less usage:** "B-roll only where I name a film or a person".
5. **Change one thing, not everything:** "Beat 7: another clip", "keep #12", "remove 3:12 to 3:15". Never "redo
   the B-roll": that searches and judges every item again.
6. **Your own files in `mine/`** instead of searching.
7. **The style card once** for your reference channels; it's reused for every video.
8. **A new chat for each video.** A long chat carries everything before it.
9. **Don't ask for a saved video** ("save the video") unless you need one: Resolve shows you the edit, and a saved
   video costs time and GB (no Claude usage, but your laptop's).
10. **`qa --listen` once**, on the version you'll export, not after every small change (Claude knows this).

---

## 6. Disk and memory: no sudden "disk full" or crash

| Habit | Why |
|---|---|
| Keep **20-30 GB free** before a video, more for long 4K ones | On Linux, Resolve needs **edit copies**: about 2.8 GB a minute at 4K 60 fps (DNxHR LB), about three times that in SQ. Claude shows the size and asks first. |
| **"kept parts only"** when space is short | Copies about a third smaller (a removed take can't be dragged back in Resolve then). |
| **One heavy job at a time** | Writing down words, edit copies, a Resolve export, a saved video: each can take GBs of memory. Two at once crashed this laptop. |
| Close heavy apps (many Chrome tabs, games) during heavy steps | Memory for EditKaro and Resolve. |
| **Clean up after every posted video**: "clean up, keep the edit" | Frees the copies, Resolve's big export, saved videos and unused B-roll downloads (the Ramayana demo: 25 GB). The plan files stay: the edit can be built again. |
| "delete the whole project" for a video you're done with for good | Only the final video, the credits and the posting texts stay. |
| Don't let projects pile up | One forgotten 4K project took 25 GB. Ask "what would a clean-up delete?" any time. |

On Windows and Mac no edit copies are needed and Resolve makes the MP4 itself: much less disk.

---

## 7. Everything you can say, at a glance

| Say | When |
|---|---|
| "try the sample" | No recording ready? See a real edit in a few minutes |
| "edit this video: (path)" / "edit these, part 1 first: (path) (path)" | Start (Claude asks once: just the mistakes out, or the full edit?) |
| "just remove the mistakes: (path)" | The clean cut, no question |
| "edit the whole video: (path)" | The full pro edit (a link works too: "edit the whole video: https://...") |
| "it's a funny parody" · "keep my face most of the time" · "real movie scenes" · "fast and punchy" · "cold open" | With the request: followed in the plan |
| "yes, start" · "theek hai, start karo" · "change: ..." · "no plan, just edit" | The plan before a full edit (1.3.0) |
| "no critic" | A full edit without the critic's look before the storyboard (1.4.0) |
| "make it 10 minutes" · "keep 2 and 5" · "the full length after all" | A shorter video: a list first, your yes, the full version stays |
| "put it in story order" · "use the recorded order" | Your topics in order, only when you ask |
| "quick B-roll" | A full edit with the plain clip search: no researchers (1.5.0; cheaper, fewer fan edits) |
| "fresh footage" | Check every title of this video for new official clips now (by itself: every 7 days for a new title, every 30 for others) |
| "no Gemini" | The researchers' clips mapped by Claude's sheets alone, not by Gemini (1.5.0) |
| "no gesture effects" | A full edit where code doesn't watch your hands and face: no hearts or heartbeats offered from your gestures (1.6.0) |
| "no motion graphics" | A full edit without the moving graphics (2.0.0; the plain text pop-ups stay) |
| "this video, 0:45-1:20: copy its motion graphics" | A moment of another video to copy from (2.0.0; a link; your own videos are never sent) |
| "learn from my edit" | After Workspace > Scripts > EditKaro save my edit in Resolve: your repeated changes offered as rules (2.0.0) |
| "edit this stream: (link), from 1:02:00 to 1:07:00" · "treat it as a normal video" | A piece of a stream or a long recording; a gaming video corrected |
| "edit this stream, 10 minutes: (link or file)" · "without scene 4" · "take 9 too" · "make the other one too" | A whole stream becomes a video; your changes to its list |
| "edit the whole video: (a voice recording)" · "no maps" | A documentary from your voice: old pictures from museums, maps, dates; or without the maps (EK-032) |
| "learn how these gaming videos are edited: (links)" · "yes to 1, 3 and 4" · "without the card in this video" | Your gaming card: made, said yes to, left out once |
| "my face large at 3:24" · "my face stays small at 0:41" · "not so sudden" · "no attempt counter" | A gaming video: a large face added or taken out, a softer movement, the "Attempt 2" text off |
| "these two belong together: (camera), (screen)" · "a podcast: (Ram's camera), (Sita's camera)" | Two recordings at once: a tutorial or a podcast, lined up and cut together (EK-029) |
| "these belong together: (camera 1), (camera 2) and (screen 1), (screen 2)" · "leave screen 2 out" · "camera 2 0:42 is screen 1 10:12" | One of them in several files, or paused in between: every file finds its place, or you give one moment (EK-036) |
| "Beat 4: show my face" · "Beat 9: show the guest" · "both there" · "keep me in the top left corner" | Which of the two is seen, or where you sit on your screen |
| "leave E2 visible" · "blur my screen at 1:20" | Something found on your screen stays readable, or one more place is blurred |
| "the film is (name, year)" | Reviews: tell it up front |
| "Brand: allthings" | Which channel the video is for (its logo, outro, fonts): tell it up front when you have several |
| "add B-roll" · "polish it" · "make the style card" · "let me review it" | Add one layer |
| "approved" · "Beat 7: no zoom" · "just open it" | The storyboard |
| "Beat 7: https://..." · "Beat 7: no proof" · "show it anyway" · "no proof cards" | The page that proves a fact you state (EK-025). A page that was tried and did not work is named, so you don't send it again; the same page saved as a PDF works |
| "blur it" · "no blur" · "blur it, but not the scene where I show my room" | The room behind you: asked once, after "approved"; said in your first message, you are not asked |
| "keep #12" · "remove 3:12 to 3:15" · "that word is wrong: X should be Y" | Fix the cut |
| "ask me the unclear words" · "no questions about words" · "this is a Lanka 2 video" | A page with the few words that were hard to hear; corrected names are right by themselves in the next video of that game |
| "make the Resolve copies" · "kept parts only" | Linux edit copies |
| "open it in Resolve" | Resolve with the edit one click away |
| "save the video" · "mp4 de do" · "I want to watch it here" | A video file here (only when you need one) |
| "done" · "exported" | After your export: the video to upload |
| "post it" · "no teaser" | YouTube + Facebook, and the Instagram teaser (or not) |
| "clean up, keep the edit" · "delete the whole project" · "what would a clean-up delete?" | Free the disk |
| "add to my preferences: ..." | Teach it once |

---

## 8. With the other two apps

- **DaVinci Resolve** (free): where you check, finish and export. EditKaro opens it with the edit one click away.
- **ClipKaro** makes the vertical Instagram teaser from your finished video (and Shorts if you like: "clip this:
  (path to the finished video)" in ClipKaro). Its own guide: `BE-SMART-USER.md` in the ClipKaro folder.
- **PostKaro** posts: the long video to YouTube and your Facebook Page, the teaser to Instagram after the YouTube
  video is public. Its own guide: `BE-SMART-USER.md` in the PostKaro folder.

More: step by step in [docs/user-guide.md](docs/user-guide.md), every command in [docs/usage.md](docs/usage.md).
