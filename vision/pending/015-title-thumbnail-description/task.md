# 015: A thumbnail, titles and a description that earn the click

- **Status:** waiting for yes
- **Kind:** default (for every creator; your two kinds of channel, gaming and movies / entertainment / anime, come first)
- **Asked:** 2026-12-23, your message with two designers' Instagram pages
- **Approved:**
- **Spec:** [spec.md](spec.md)
- **Fits into:** the posting step (`post`, 0.13.0), the style card (how a niche is measured), the reader (what the
  video is about), the storyboard page (how you answer), brands (your colours and fonts)

## What you want
"I made EditKaro to edit my video, then ClipKaro to clip my video, but still there is something missing. A good title,
description and thumbnail matter a lot."
- **When EditKaro finishes an edit, you have a thumbnail, a title and a description** with a high chance of working on
  YouTube.
- **You don't know what kind of thumbnail works right now.** EditKaro should find that out itself, and keep finding it
  out, because it changes.
- **The look you admire:** the thumbnails two designers make (the pages you sent), above all those of the Hindi
  movie-explainer channel you like. (Their names stay on this computer, not on GitHub.)
- **Your picture comes from you;** backgrounds, characters and art can come from the internet, with the keys EditKaro
  already has.
- **No money at first.** Claude can't make pictures, and Gemini's free key for programs can't either. For the next
  three months you have a Pro plan on one account: the picture is made there.
- **General too.** Later you may open-source it: it must work for any creator and any niche, not only yours.

## Your answers (23 Dec 2026)
- **The plan:** Google's (Gemini). The picture is made in its page.
- **The face bank:** yes, you record the clip of expressions; the guide: [face-bank-guide.md](face-bank-guide.md).
- **Your face:** only when the idea needs it, not in every thumbnail.
- **Gaming and tech:** you like the thumbnails of one creator's two channels (a tech one and a gaming one), and the
  gaming thumbnails of the second designer. They are the first reference channels of those niches (names local).
  Tech joins gaming and movies as a kind of video the playbook and the study cover.
- **The designers' Instagram posts matter** (they may show how they work): you offered a key or another way. See
  the spec, "Still unknown".

## Why
- **Today EditKaro writes one title and a few lines** (`post`, final/post-texts.json), from Claude's general sense. No
  rules, nothing measured, no choice.
- **For the thumbnail it only saves photos of you and a prompt.** On 15 Dec I put a thumbnail together myself (your
  cut-out photo, a glow, a sticker edge); you said you didn't like it or its style.
- **The thumbnails you admire are not a photo with a title on it.** I looked at 24 of that channel's most-watched
  ones: each is one idea you understand in a second (the host crying behind a film poster; a villain's metal hand on
  an actor's throat), a very big face with a strong feeling, one strong colour, and 0 to 3 words. Only 7 of the 24
  show the host at all. That takes an idea first, then a picture made for it. One of the two designers says so of
  his own work: a sketch, then AI, then finishing by hand (about a tenth of the work), and keeping a face the same is
  the hard part.
- **YouTube changed this year:** it now tests up to 3 thumbnails and 3 titles on your own viewers and keeps the one
  that got the most watch time. So the honest job is 3 strong, different pairs; YouTube picks the winner.
- **Nobody can promise "viral".** Every study of titles and thumbnails says so itself. What EditKaro can do: follow
  what is measured, look like the best of your niche, check itself before you see it, and learn from which one won.

## Done when
Built in five phases, one fresh window each, in this order.

1. **The rules, the titles and the description.**
   - A thumbnail-and-title playbook (`data/packaging-playbook.md`: for everyone, then gaming, tech, and movies /
     entertainment / anime), each rule with where it comes from.
   - `post` gives **3 titles** (short, the film or game first, each a different angle) and a description built by the
     rules (the first two lines, chapters, credits, at most 3 hashtags).
   - `python run.py post <project> --check` says what breaks a rule.
2. **What works right now, measured.** `python run.py thumbnail --study <niche>` looks at the last 50 videos of each
   channel of a niche (yours, or ones EditKaro finds), finds the ones watched far more than that channel's usual,
   and writes a **thumbnail card**: which layouts, how many words, which colours, how big the face, which title
   shapes. It asks to look again when the card is over a month old.
3. **Your photos.** EditKaro picks your best faces from the recording (sharp, eyes open, a strong expression), and
   keeps a **face bank** across videos. A two-minute clip of expressions you record once fills it (shock, laugh,
   crying, pointing, thinking).
4. **Three ideas, then three thumbnails.**
   - A page shows 3 ideas, each a thumbnail sketch with its title, and why. You answer on the page ("B, but with the
     villain bigger").
   - For each idea EditKaro writes the prompt and puts your photos and the film or game pictures in one folder; you
     make the picture in the Gemini app with your Pro plan (paste, attach, download: about a minute each) and drop it
     back.
   - EditKaro draws the words itself (sharp, your brand's font, Hindi letters right), and checks: is the face still
     you, can it be read at phone size, is the corner where YouTube puts the time free, does it say something the
     title doesn't, does it show what the video really has, and does it stand out among today's thumbnails of your
     niche (a page that looks like YouTube's home, light and dark).
   - On the test video (a copy of `fresh-test`): `final/thumbnail/` holds A, B and C (at least 1280 x 720) with
     their titles, ready for YouTube's "Test & compare".
5. **Learning.** `python run.py thumbnail <project> --won B` keeps which pair won, with what it looked like. After a
   few videos EditKaro shows what wins on your channel, as hints (rules only with your yes).
6. Every phase: `python run.py test --full` passes. New tests use made-up Ramayan examples.

## The way back
- `"thumbnail": false`: no thumbnail work; photos and a prompt as today.
- `"titles": 1`: one title, as today.
- `"thumbnail_study": false`: the playbook alone, nothing measured.

## Not in this task
- **Paying per picture** (about ₹3-5 each through Gemini's paid key, fully automatic). Built so it can be added the
  day you, or another creator, want it.
- **A picture model on your own computer:** your graphics card (4 GB) is too small for the ones that keep a face.
- **A score that predicts clicks:** none can be trusted. YouTube's own test decides.
- **Uploading the thumbnail and starting the test for you:** YouTube's test can only be started in YouTube Studio.
- **Covers for Shorts and the Instagram teaser:** ClipKaro's side; a later task.

## Result
