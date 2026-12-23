# Spec 015: A thumbnail, titles and a description that earn the click

Read [task.md](task.md) first: it says what is wanted. This spec says how. It is a plan, not a contract: if you find
a better way while building (newer research, a simpler design, a fact this spec got wrong), take it and write it
under "Changes while building", with why. A change to *what* the task does needs the owner's yes first (CLAUDE.md,
rule 2).

Five phases, one fresh window each ("Build vision/pending/015-title-thumbnail-description, phase N"). Other creators'
and designers' names never go into the repo: channels are channel-1/2/3 here, their links live in
`styles/<niche>/sources.json` (local only), as for the style card.

## What we know

### Research (all read on 23 Dec 2026)

**1. What the admired thumbnails do (looked at directly, not read about).** The 24 most-watched of the last 80
uploads of channel-1 (Hindi movie explainers, 0.2-3 M views each) and 12 from three big Hindi gaming channels
(5-44 M views each), on contact sheets.

| | Movies / entertainment (channel-1) | Gaming (channels 2-4) |
|---|---|---|
| The idea | One "scene that never happened", understood in a second: the host's hands around a globe; the host crying behind the film's poster; a villain's metal hand on an actor's throat | The host placed inside the game's world at a story moment: beside a supercar chased by police; in a hospital bed with a countdown and the game's box |
| The host | In 7 of 24. When there, he acts in the scene (hands over a planet, holding the poster), the face 40-70 % of the height, with a strong posed feeling (crying, shock) | In every one: the right third, smiling or shocked; or made into a character of the game |
| Other faces | Film characters or actors very big, often changed (tears, blood, green light) | Game characters, full body, in action |
| Colour | Dark, cinematic; one colour rules (red, green or blue), a light edge on faces | Bright daylight, saturated, many colours |
| Words | 0-3. Heavy yellow letters on black bars, a little tilted ("LEAK", "DONE", "WHY HULK ?"); never the title again | Either none, or a top band of 3-4 words in three colours with the episode number big at the bottom left |
| Repeats | A small channel mark bottom left; one fixed design for reviews (the host holding a "MOVIE REVIEW" poster) | The game's logo top left; the same face position every time |
| Titles | Median 40 characters; the film first, then the angle; English or Hinglish in Latin letters; some very short ("Why Hulk?") | "I + what happened \| GAME GAMEPLAY #n" in capitals; or a sentence with one or two capital words |

None is a photo with the title written on it. Each needs an idea first, then a picture made for that idea: that is
why the cut-out-and-glow thumbnail of 15 Dec looked amateur. The two designers' pictures could not be opened by a
program (Instagram gives only the words; see "Still unknown"). The words say: one calls himself an "AI thumbnail
designer" and describes his way as a sketch, then AI, then finishing by hand ("around 10 % of the work"), with face
consistency his weak point; the other mostly remakes gaming thumbnails with AI. So the road here (an idea, a sketch,
a picture model, words and checks by code) is the road they take.

**The tech and gaming channels he named** (channel-5 and channel-6, one creator; 12 most-watched thumbnails each,
looked at directly): the host is in every one.
- Tech: he holds the product toward the camera with both hands, so it is as big as his face; a posed face (shock,
  one eyebrow up, hands on his head); a clean studio background in one soft colour; 1-2 huge words with a question
  mark in a heavy white slanted font with one coloured word ("BETTER?", "FREE AI?"), sometimes behind his head;
  price tags and small labels with thin arrows.
- Gaming: his face at one side, 40-50 % of the height, over the game's own art with its official logo; labels made
  like chat comments (a red name tag over a white box with a short Hinglish line); an episode number in a corner;
  some with no words but the logo.

So his "my face only when the idea needs it" meets niches where the face nearly always wins: the idea step says for
each idea whether he is in it and why, and the card's numbers are shown beside it.

**The layouts seen** (a second look at 6 recent thumbnails each of 14 more Indian and anime channels); the analyst's
fixed list in phase 2 starts from these:
1. a "what if" story moment (1-2 character faces in an invented scene, one colour, no words);
2. one giant word on a strip over a scene (news, a death, a leak);
3. the host holds the poster (reviews: a banner, his verdict face);
4. the host as an actor in the scene (his hands on a thing from the film);
5. a scene with the host's reaction in a corner and a two-line Hinglish box (daily film news);
6. a torn-paper collage of 3-5 stills with a tilted banner (gossip about several films);
7. two faces against each other, or a split (comparisons);
8. a grid of 4 raw screenshots (leaks);
9. a film-like frame with a made-up subtitle line;
10. a series design (a top strip with the game's logo and a title, the episode number bottom left, the host in a
    corner, a bright scene);
11. the host inside the game's world, no words (story games, horror);
12. a reaction face with a circle or an arrow and a 1-2 word label;
13. a made-up screen (a store page, a chat) with a face;
14. one character with 1-3 giant words (anime reactions);
15. the host with outlined characters, name tags and a two-line title below (Hindi anime chapters).

**2. What the numbers say** (all correlations from tool makers; each says so itself).
- Short titles: 30 characters or fewer got about 60 % more views, about 70 characters the fewest, 5 words the best
  ([1of10, about 300,000 videos of 2025](https://1of10.com/blog/what-actually-makes-a-youtube-video-go-viral-in-2025));
  30-50 characters the steadiest, under 30 best in gaming and entertainment
  ([AIR, 18,080 channels](https://air.io/en/audience-growth/how-to-write-a-youtube-title-that-gets-clicked-research-across-11-niches)).
- Words on the thumbnail: 84 % have them, and those got about 19 % fewer views; best is none, or under 10 characters
  (1of10).
- Faces: on 69 % of 500 breakout videos, 80 % of the top 50, about a third of the frame
  ([vidIQ, June 2026](https://vidiq.com/research/youtube-thumbnail-study/)); but across 11,223 covers of big channels
  the best and the rest hardly differ (72 % against 70 %), and in gaming only 47 % show a face; a shocked face is on
  1 in 10 (1 in 4 in gaming); channels over 2 M subscribers more often use no words (32 % against 19 %) and fewer
  arrows ([Thumbnail Bench, Sept 2026](https://www.netinfluencer.com/youtube-thumbnail-study-of-100k-channels-finds-shocked-faces-on-just-1-in-10-covers/)).
  So "always a shocked face" is not a rule: the niche card decides.
- In India 87 % of YouTube time is on phones
  ([report](https://bestmediainfo.com/insights/socials-new-prime-time-is-tv-youtube-ctv-time-up-219-in-india-10445366)):
  phone size first.
- Negative framing about 22 % more views than positive (1of10); questions 0.82 times the average, weak in gaming
  ([vidIQ, 4 M uploads of 2026](https://vidiq.com/research/youtube-title-formulas-study/)); capitals help in gaming
  and entertainment; numbers help only as a clear promise (AIR).
- Script: 0 of about 330 recent titles on 11 big Indian channels used Devanagari. Seen, not measured reach.
- YouTube's own advice: accurate, short, the most important words first, "limit ALL CAPS and emoji", the title and
  the thumbnail "work together to tell a story"
  ([help](https://support.google.com/youtube/answer/12340300?hl=en)).
- Half of all channels have a click rate between 2 % and 10 %; a click rate alone misleads (few impressions look
  better; clickbait with weak watch time is shown less) ([help](https://support.google.com/youtube/answer/7628154?hl=en)).

**3. YouTube itself.**
- **Test & compare:** up to 3 thumbnails, 3 titles, or both, on a long video; the winner by share of watch time, not
  clicks; a few days to 2 weeks; desktop Studio only, needs "advanced features"; any thumbnail under 1280 x 720 makes
  all of them 480p; near-identical ones take longer; no way to start it from a program
  ([help](https://support.google.com/youtube/answer/16391400?hl=en)).
- **Dynamic thumbnails** (rolling out from 9 Dec 2026): 2-3 thumbnails stay live and different viewers see different
  ones ([report](https://9to5google.com/2026/12/10/youtube-dynamic-thumbnails-rolling-out/)). Three truly different
  ones (say: led by him, by the character, by a word) serve both this and the test.
- **Blood and gore meant to shock** in a thumbnail can get the video age-restricted; a thumbnail that shows what the
  video doesn't have can be removed ([help](https://support.google.com/youtube/answer/9229980?hl=en)). The admired
  look uses blood often: a warning in the checks (phase 4), he decides.
- **Limits:** title 100 characters, no `<` `>`; description 5,000; tags "play a minimal role"
  ([help](https://support.google.com/youtube/answer/146402?hl=en)); more than 60 hashtags and all are ignored, up to
  3 show by the title ([help](https://support.google.com/youtube/answer/6390658?hl=en)); chapters: first at 0:00, at
  least 3, each 10 s or more (already in `post`). Thumbnail: 16:9, at least 640 wide, 3840 x 2160 recommended, up to
  50 MB since September 2026 ([help](https://support.google.com/youtube/answer/72431?hl=en)).
- **Description:** "search terms are matched with the video and the text in the description"; 1-2 main words in both
  title and description; the first lines describe the video; unique per video
  ([help](https://support.google.com/youtube/answer/12948449?hl=en)). No number is published for how much shows
  before "more". A credit does not make a clip fair use
  ([help](https://support.google.com/youtube/answer/9783148?hl=en)).
- **Clickbait rule (India, 18 Dec 2024):** a title or thumbnail promising what the video doesn't deliver can be
  removed ([Google India](https://blog.google/intl/en-in/products/platforms/strengthening-enforcement-against-egregious-clickbait-on-youtube/)).
- **YouTube's rules for programs** forbid making "new or derived data or metrics" from its numbers and keeping public
  numbers over 30 days ([developer policies](https://developers.google.com/youtube/terms/developer-policies)). The
  study below reads public pages with yt-dlp, as the B-roll search does, and keeps the card, not the numbers. A risk
  to name when this is open-sourced.

**4. Making the picture.**
- **Gemini's free key for programs makes no pictures at all** ("Not available" on every picture model,
  [rate limits](https://aistudio.google.com/docs/rate-limits.md.txt)). Paid: about $0.03-0.05 a picture at 2K with
  the newest model ([pricing](https://aistudio.google.com/docs/pricing)).
- **A Google AI Pro plan** gives pictures in the Gemini app and in AI Studio's web page, not through a key
  ([Google AI plans](https://ai.google.dev/gemini-api/docs/google-ai-plans)). How many a day is not stated plainly
  (reports: about 100 a day, or a 5-hour allowance); far more than the 3-9 a video needs.
- The newest Gemini picture model takes up to 4 pictures of a person and 10 of things, makes 16:9 at 1K / 2K / 4K,
  and is at or near the top for joining several pictures and for English words
  ([docs](https://aistudio.google.com/docs/image-generation),
  [board](https://arena.ai/leaderboard/image-edit/multi-image-edit)). Keeping a face the same is every model's weakest
  point ([test](https://img.ly/ai-benchmarks/findings/consistency/)): the face must be checked. Hindi letters come
  out wrong often enough at small sizes that code should draw them.
- **On this computer:** nothing fits. The card has 4 GB; the smallest openly licensed model that keeps a face needs
  about 13 GB.
- **Words:** the headless Chrome that the moving graphics already use shapes Hindi exactly as a browser does. Free
  fonts with Hindi and Latin (OFL): Anek Devanagari, Poppins, Mukta, Teko, Khand, Baloo 2, Rozha One
  ([list](https://api.fontsource.org/v1/fonts?subsets=devanagari)).
- **Is it still him:** OpenCV's face-match model (SFace, in the OpenCV model zoo EditKaro already downloads from;
  check its licence and threshold when building).
- **No score predicts clicks:** no open model or data exists; the paid tools don't publish how theirs work.
- **Others' open thumbnail makers** (three small Claude Code skills, 1-10 stars): a prompt and headshots to a picture
  model, 4 pictures. None picks frames from the video, measures a niche, draws the words itself, checks the result or
  handles Hindi. Nothing to copy.
- **Film and game pictures:** TMDB (already used; free for non-commercial use, its terms forbid "derivatives": a
  warning, he decides, rule 9), the B-roll library's own stills, the game's official art found by the researcher's
  web search. IGDB and RAWG are free for non-commercial use, each with a key: only if the web search proves too weak.

### The code today
- `editkaro/post.py:92` `texts()`: reads Claude's `final/post-texts.json` (`youtube.title`, one title), checks
  lengths, adds chapters and the credits. Nothing about what makes a title good.
- `editkaro/style.py`: reference channels per niche (`--add`, `--list --best` = the most-viewed of the latest 60),
  `styles/<niche>/sources.json` local only. The study reuses the channel list.
- `editkaro/reader.py`, `read/reader.json`: what the video is, its mood, the people and films, the openings. The
  ideas start here.
- `editkaro/gestures.py:197` `expressions()`: his expression five times a second (laugh, big smile); `facecheck.py`:
  YuNet faces. The photo picker reuses both.
- `editkaro/brand.py`, `colours.py`: his fonts and colours. `graphics.py`: pages turned into pictures by a headless
  Chrome (`assets/graphics/*.html`). `boardserver.py`, `firstboard.py`: a page with answer boxes and one Submit.
- `editkaro/youtube.py`: the one way to run yt-dlp. `library.py`: `library.db`, where learning across videos lives.
- No thumbnail code. After `final`, Claude saves frames to `final/thumbnail-photos/` by hand.

### The evidence
- `output/fresh-test/final/thumbnail-photos/`: the 8 photos picked by hand on 15 Dec (the picker should find these
  or better). `output/fresh-test/read/reader.json`: what the ideas are made from.
- The contact sheets of 23 Dec are not kept; phase 2 makes them again.

## The plan

### Phase 1: the rules, the titles, the description
1. `docs/knowledge/packaging.md`: the research above, in simple words, with the links.
2. `data/packaging-playbook.md`, numbered rules, "Universal" then "Gaming" then "Movies, entertainment, anime", each
   with its source. The starting set:
   - **The pair:** the title and the thumbnail are one message in two halves; the thumbnail never repeats the title.
   - **Thumbnail:** one idea, readable in a second at phone size; one main face or thing, at most three things in
     all; a face shows a feeling that fits the video; one strong colour; 0-3 words (none is fine), big, in the
     brand's font; nothing important in the bottom right corner (the time sits there); it shows what the video has.
   - **Title:** 30-50 characters when it can; the film or game first; one angle; Latin letters for Hinglish; at most
     one or two words in capitals (gaming may use all capitals: its section); a number only as a promise; no emoji
     unless the niche card shows it winning; true.
   - **Three pairs differ in the idea,** not in a colour: e.g. the claim, the question, the feeling.
   - **Description:** two lines that say what the video is, with the film's or game's name and the one or two words
     people search; then chapters; links; credits; up to 3 hashtags; nothing copied from the last video.
3. `post-texts.json` gets `youtube.titles` (a list of 3; `title` alone still works) and `youtube.hashtags`.
   `post.py` checks: length (warn over 60, refuse over 100), the same first word in all three (warn: the film's name
   may be), capitals, hashtags (over 3 warn, over 60 refuse), the first two lines name the subject. Warn, never
   block (rule 9), except YouTube's hard limits. The kit for PostKaro carries title A; B and C are listed for the
   test. Setting `"titles": 3`.
4. The `edit-video` skill (step 8) and `full-edit`: write the texts by the playbook.

### Phase 2: what works right now (the thumbnail card)
5. `editkaro/thumbstudy.py`, `python run.py thumbnail --study <niche> [--add <channel link>]`:
   - channels: the niche's `sources.json`; none: Claude proposes 5 by a web search and he confirms (as `style --add`);
   - per channel the last 50 long videos (yt-dlp's flat list: id, views, length, title; 80 videos came in about 20 s
     on 23 Dec, but some views were missing: fill those one by one, or find out why);
   - **outlier** = views / the channel's median views; skip videos under 7 days old; "winners" = the top 8 by that
     number, "ordinary" = 8 around the median;
   - thumbnails from YouTube's picture address, two sheets per channel (winners, ordinary), kept under
     `styles/<niche>/thumbnails/` (local only).
6. A new helper `editkaro-thumbnail-analyst` (Read, Write), one per channel, all at once: looks at both sheets and
   the titles and writes `labels.json`: per thumbnail the layout (from a fixed list), words, colours, face size,
   whose face; and what the winners have that the ordinary ones lack.
7. Code joins them into `styles/<niche>/thumbnails.json` and `thumbnails.md` (simple words: the 5-6 layouts that
   win, with how often; words; colours; title shapes and lengths). The card says how many videos it stands on. Over
   30 days old: one line offering to look again. Setting `"thumbnail_study": true`.

### Phase 3: his photos
8. `editkaro/thumbphotos.py`, `python run.py thumbnail <project> --photos`: candidates from the gesture marks
   (laugh, big smile, a hand on the face, pointing) and every 2 s elsewhere; scored by sharpness, eyes open, face
   size, facing the camera, how strong the expression is; the best 8, each a different expression, as full frames
   and close crops from the raw recording (never from an edit copy) in `final/thumbnail/photos/`.
9. **The face bank:** `python run.py thumbnail --faces "<a clip of expressions>"` picks the same way and keeps the
   photos with their expression names in the EditKaro material folder (`faces/`, on D for him), reused by every
   video. He says each expression's name before making it ([face-bank-guide.md](face-bank-guide.md), which moves to
   `docs/face-bank.md`): the transcript's word times name the photos; an expression without a spoken name is named
   by the expression model, marked unsure.

### Phase 4: three ideas, three thumbnails
10. **Ideas.** `python run.py thumbnail <project> --ideas` writes `final/thumbnail/ideas-input.txt` (what the video
    is from reader.json, the hook, the people and films, the niche card's winning layouts, the playbook rules, the
    photos on hand). Claude writes `ideas.json`: 3 pairs, each `{title, idea in one line, layout, feeling, things
    shown, words (0-3), colour, which photo of him, what to find, why}`.
11. **The page.** `thumbnail <project> --ideas --open`: the three ideas as rough sketches (boxes for the face, the
    character, the words; drawn by the headless Chrome), a box to answer under each, one Submit (`boardserver.py`).
12. **The folder for the picture.** For each idea kept: `final/thumbnail/A/attach/` (his photo first, then the film
    or game pictures, at most 6) and `prompt.txt` (which picture is which; keep the man's face exactly as in
    picture 1; the scene, the light, the one colour; 16:9; where the empty space for words is; no letters in the
    picture). Film and game pictures: the B-roll library's stills, TMDB, the researcher's web search.
13. **Making it, with his plan.** `thumbnail <project> --make A` opens the folder and the page where his plan makes
    pictures, with the prompt on the clipboard; he attaches, sends, downloads into `A/in/`. Which page (AI Studio's
    web page lets him choose 16:9 and 2K; the Gemini app is simpler) is decided with him in this phase, on his
    account. Setting `"thumbnail_maker": "app"`; the code keeps one small function per maker so a paid key
    (`"api"`) can be added later without touching the rest.
14. **The words.** `assets/thumbnail/words.html` + the headless Chrome: the brand's font and colours, the niche
    card's style of words (bars, a tilt, an outline), over the picture; 2560 x 1440 JPEG and a 1280 x 720 one.
    `"thumbnail_words": "code"` ("model" lets the picture model write them: English only).
15. **The checks**, `thumbnail <project> --check`, facts from code: the size; his face matches his photo (the
    face-match model; fails -> "make it again", with the prompt changed); the face's share of the height; the words'
    count and their height at 320 x 180; the bottom right corner empty; the words differ from the title.
16. **Among today's thumbnails.** A page like YouTube's home (light and dark, phone width) with A, B and C among 12
    of the niche card's recent thumbnails. A new blind helper `editkaro-thumbnail-critic` (Read, Write) gets that
    picture only: which three it would click first, what each of ours says in a second, what is hard to read. A
    thumbnail it can't read or never picks gets one more round (at most 2). His page shows A, B, C, the checks, and
    the critic's words.
17. A new skill `thumbnail` (and a step in `full-edit` after the final storyboard, in `edit-video` step 8): the
    order above, when to ask him, what to say when the face check fails. It warns, never blocks: a real person's
    face changed (tears, blood), blood that may age-restrict the video, a child, a poster used whole.

### Phase 5: learning
18. `thumbnail <project> --won B [--title C]`: kept in `library.db` (a new table: project, niche, the three ideas'
    layouts, words, colours, which won). `learn --progress` shows it. From 3 videos on, `--ideas` gets "on your
    channel, X won 3 of 4" as hints, never rules (as the clip history does). Rules only with his yes.

## Tests
- Unit tests (made-up Ramayan examples): the outlier number and the 7-day skip; the title and hashtag checks; the
  ideas file's shape; the words' height at phone size; the corner check on drawn pictures; the photo picker's
  "different expressions" rule on made-up scores; the won table.
- Real checks, on a copy of `fresh-test`, never the original: phase 1, three titles and a description that pass;
  phase 2, a card for one niche from 3 channels (about 150 thumbnails, about 20 MB, deleted after unless he keeps
  it); phase 3, the 8 photos beside the 8 picked by hand; phase 4, A, B and C made with him.
- Count the false alarms of each check and report them; don't tune the numbers to one video.

## Docs to update
`docs/usage.md` (the commands and settings), a new `docs/thumbnail.md` (simple words, with pictures of the pages),
`docs/README.md`, `docs/test.md` (what he tests), the `edit-video`, `full-edit` and new `thumbnail` skills,
`CHANGELOG.md`, CLAUDE.md (the status line and "use the `thumbnail` skill").

## Cost and risk
- **Windows:** five, about one session each; phase 4 is the largest and may need two.
- **Claude usage per video:** the ideas (small), one critic look (one picture), at most two rounds. **Per niche, once
  a month:** one analyst per channel (two sheets each).
- **Money:** none. **His time:** about a minute per picture in his plan's page, 3 pictures.
- **Heavy jobs:** none (the photo picker reads frames like `gestures` does).
- **Risks:**
  - His plan ends in about three months; then the paid key (about ₹10-15 a video) or another free way.
  - The picture model may refuse to change a real actor's face, or may change his. The face check catches the second;
    the first needs ideas built on characters, posters and things instead.
  - A picture made in the app may carry a small mark in a corner, or come under 1280 wide: check on his account.
  - TMDB's terms and YouTube's rules for programs (above): warnings he decides on.
  - Copying one channel's look too closely: the card mixes several channels, and his brand's colours and font.
  - It cannot promise views. The docs say so.

## Still unknown
- The two designers' own posts (Instagram gives a program only the words). Three ways, his choice:
  1. he saves the posts he likes as screenshots (and sends the links of any "how I made it" reels) into
     `styles/<niche>/thumbnails/liked/`; the analyst reads them. Sure, and about ten minutes of his time;
  2. Instagram's own interface for programs ("Business Discovery": an Instagram professional account joined to a
     Meta app may read another professional account's posts;
     [docs](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-facebook-login/business-discovery)).
     Free. Since June 2026 a post's picture or video is left out when its owner turned downloads off or a copyright
     check stops it, and it is not confirmed that the picture's address comes back at all: try it on one account
     before building anything on it;
  3. Claude's Chrome extension looking at the pages in his own browser, signed in as him.
  Not done: a downloader signed in with his Instagram login (against Instagram's rules; his account could be
  limited).
- What his Google plan's page gives (size, a mark in a corner, how many a day): checked with him in phase 4.
- How well the newest picture model keeps his face from frames of a recording.

## Changes while building
