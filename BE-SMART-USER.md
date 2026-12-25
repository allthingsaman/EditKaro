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
| To review in the browser | "let me review it" | Every decision on one page: approve, swap, remove; your corrections become rules. | low, and the rules save usage later |

**Rough usage per hour of footage** (content only; your plan counts a few times more, as ClipKaro measured):
clean cut 20-35k tokens · polish about 40k per 20 minutes · **B-roll about 6k per picture placed** (a 20-minute review
with 60-80 B-roll items: 400-500k). Details: [docs/roadmap.md](docs/roadmap.md#claude-usage-per-phase-rough-per-hour-of-footage).

### Which request for which video

| Your video | Smart choice |
|---|---|
| A quick talking-head update, a vlog you'll finish yourself | "edit this video": the clean cut, then add what you like in Resolve. |
| A review or explainer you want to look pro | "edit the whole video". |
| A long video (40+ minutes) on a small plan | "edit this video" + "polish it": B-roll only where it matters ("B-roll only for the films I name"). |
| You already have the pictures and clips | Put them into `output/<project>/mine/` **before** "add B-roll" (best named in the order you talk about them: `01-website.mp4`, `02-dashboard.png`): no searching or judging needed for those. |
| A piece of a long stream | "edit this stream: (link), from 1:02:00 to 1:07:00": only that piece is downloaded and read. Pick the piece yourself: finding the best moments of a whole stream is not built yet. |
| A vertical video for Shorts / Reels | Just record it vertical: EditKaro edits it as vertical (titles clear of the apps' buttons, B-roll as a band). |

---

## 3. Edit like a pro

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
   both and decide. Say the fact with its number and you get the best cards: "24,000 verses", not "a lot of verses".
4. **The blurred background: decide once, at the end** (EK-022). When you approve the edit you see one moment before and
   after and the minutes, and say yes or no, before Resolve opens. Why not earlier: it is the slowest step of all, about
   5 minutes for each minute you are on screen in 4K 60 fps (almost an hour for a 16-minute video). If you like
   the video better without it, that time is saved, and a part you change is not blurred twice. Say it before you edit in
   Resolve: a blur made later comes in a new timeline, without your changes.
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

## 4. Save tokens: the habits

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

## 5. Disk and memory: no sudden "disk full" or crash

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

## 6. Everything you can say, at a glance

| Say | When |
|---|---|
| "edit this video: (path)" / "edit these, part 1 first: (path) (path)" | Start (Claude asks once: just the mistakes out, or the full edit?) |
| "just remove the mistakes: (path)" | The clean cut, no question |
| "edit the whole video: (path)" | The full pro edit (a link works too: "edit the whole video: https://...") |
| "it's a funny parody" · "keep my face most of the time" · "real movie scenes" · "fast and punchy" · "cold open" | With the request: followed in the plan |
| "yes, start" · "theek hai, start karo" · "change: ..." · "no plan, just edit" | The plan before a full edit (1.3.0) |
| "no critic" | A full edit without the critic's look before the storyboard (1.4.0) |
| "quick B-roll" | A full edit with the plain clip search: no researchers (1.5.0; cheaper, fewer fan edits) |
| "fresh footage" | Check every title of this video for new official clips now (by itself: every 7 days for a new title, every 30 for others) |
| "no Gemini" | The researchers' clips mapped by Claude's sheets alone, not by Gemini (1.5.0) |
| "no gesture effects" | A full edit where code doesn't watch your hands and face: no hearts or heartbeats offered from your gestures (1.6.0) |
| "no motion graphics" | A full edit without the moving graphics (2.0.0; the plain text pop-ups stay) |
| "this video, 0:45-1:20: copy its motion graphics" | A moment of another video to copy from (2.0.0; a link; your own videos are never sent) |
| "learn from my edit" | After Workspace > Scripts > EditKaro save my edit in Resolve: your repeated changes offered as rules (2.0.0) |
| "edit this stream: (link), from 1:02:00 to 1:07:00" · "treat it as a normal video" | A piece of a stream or a long recording; a gaming video corrected |
| "my face large at 3:24" · "my face stays small at 0:41" · "no attempt counter" | A gaming video: a large face added or taken out, the "Attempt 2" text off |
| "the film is (name, year)" | Reviews: tell it up front |
| "Brand: allthings" | Which channel the video is for (its logo, outro, fonts): tell it up front when you have several |
| "add B-roll" · "polish it" · "make the style card" · "let me review it" | Add one layer |
| "approved" · "Beat 7: no zoom" · "just open it" | The storyboard |
| "Beat 7: https://..." · "Beat 7: no proof" · "show it anyway" · "no proof cards" | The page that proves a fact you state (EK-025) |
| "blur it" · "no blur" · "blur it, but not the scene where I show my room" | The room behind you: asked once, after "approved"; said in your first message, you are not asked |
| "keep #12" · "remove 3:12 to 3:15" · "that word is wrong: X should be Y" | Fix the cut |
| "make the Resolve copies" · "kept parts only" | Linux edit copies |
| "open it in Resolve" | Resolve with the edit one click away |
| "save the video" · "mp4 de do" · "I want to watch it here" | A video file here (only when you need one) |
| "done" · "exported" | After your export: the video to upload |
| "post it" · "no teaser" | YouTube + Facebook, and the Instagram teaser (or not) |
| "clean up, keep the edit" · "delete the whole project" · "what would a clean-up delete?" | Free the disk |
| "add to my preferences: ..." | Teach it once |

---

## 7. With the other two apps

- **DaVinci Resolve** (free): where you check, finish and export. EditKaro opens it with the edit one click away.
- **ClipKaro** makes the vertical Instagram teaser from your finished video (and Shorts if you like: "clip this:
  (path to the finished video)" in ClipKaro). Its own guide: `BE-SMART-USER.md` in the ClipKaro folder.
- **PostKaro** posts: the long video to YouTube and your Facebook Page, the teaser to Instagram after the YouTube
  video is public. Its own guide: `BE-SMART-USER.md` in the PostKaro folder.

More: step by step in [docs/user-guide.md](docs/user-guide.md), every command in [docs/usage.md](docs/usage.md).
