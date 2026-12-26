# Assets and copyright: where pictures come from, and what you may use

This page explains where EditKaro finds movie clips, images, memes, music and sound effects, what each
source allows, and how EditKaro keeps a record of everything it uses. It matters from Phase 3 (B-roll)
onwards; Phase 1 uses only your own footage.

Words like B-roll, Content ID and GIF slot are explained in `glossary.md`.

> **This is not legal advice.** It is a plain summary of the sources' own terms, as they were on the day
> they were checked (2026-11-17), so you can make informed choices. Terms change: when something
> matters a lot (a big video, a sponsor, a strike on your channel), read the source's own page again.

---

## 1. The short version

- **Your own footage and your own folders** (memes, GIFs, music, sound effects) are yours to manage.
  EditKaro uses them as you set them up.
- **Movie clips, trailers, songs, posters and stills belong to the studios.** They are not free. Reviewers
  use short pieces of them for commentary, and YouTube's Content ID can still claim such videos.
- **Stock sites** (Pexels, Pixabay) are free to use in videos, with a few limits. Credit is optional
  but kind.
- **Wikimedia Commons** has many public-domain and openly licensed pictures (for example old Ramayana
  paintings). Each file has its own licence; some require credit.
- **GIFs:** EditKaro does not search any GIF service. It places **GIF slots** (blue markers) for you to
  fill, and uses your own meme folder only when a file clearly fits.
- **Warn, never block.** EditKaro tells you about every risk it can see, in the review report. It never
  stops you: you decide.
- **Everything used is written down** in `output/<project>/credits.md`.

---

## 2. Where clips and images come from (in the order EditKaro tries them)

| # | Source | What EditKaro takes from it | How | Key or account needed |
|---|---|---|---|---|
| 1 | **The film you are reviewing** | its official trailers, teasers, songs and clips on YouTube; or your own copy of the film, if you give one | yt-dlp (YouTube); your file, read in place | none (YouTube); none (your copy) |
| 2 | **Films and shows you mention** ("the new Batman") | a YouTube video of that exact scene if one exists, else the official trailer, and the matching moment inside it | yt-dlp search, then the moment finder (see `phase-3-broll.md`) | none |
| 3 | **Stills: TMDB** (The Movie Database) | posters, backdrops (wide film stills) and photos of a film | TMDB's API | a free TMDB API key |
| 3 | **Stills: Wikimedia Commons** | public-domain and openly licensed art and photos (for example Raja Ravi Varma's Ramayana paintings, which are old enough to be public domain) | Wikimedia's API | none |
| — | **Old pictures for a documentary** (EK-032) | paintings, manuscripts, photos, objects that are free to use: Wikimedia Commons, the Metropolitan Museum, the Cleveland Museum of Art, the Rijksmuseum; free films of the Internet Archive | their own open APIs | none |
| — | **Maps** (EK-032) | coasts, rivers, towns, today's countries (Natural Earth); the borders of old states (Cliopatria) | files fetched once | none |
| 4 | **Generic visuals: Pexels and Pixabay** | stock videos and photos of everyday things ("rain on a window", "a crowd in a cinema") | their APIs | a free key for each |
| 5 | **Your own meme and GIF folder** | reaction memes and GIFs, sorted by emotion | read from your folder | none |
| — | **Pages that prove a fact you state** (EK-025) | a picture of the open web page, PDF or photo you give, or one that a helper finds: the page as it is, one or two sentences marked | a browser without a window, with no login and no cookies | none |
| — | **Music and sound effects** (Phase 4) | only from your own folders (`music/<mood>/`, `sounds/<mood>/`) | read from your folders | none |

**Which YouTube videos count as official:** the studios', streaming services' and music labels' own channels, and
the licensed clip channels that post studio scenes and trailers with permission (Movieclips, Movieclips Classic
Trailers, Rotten Tomatoes Trailers). The list is `data/official_channels.txt`; add the channels you trust. Since EK-024 a name can carry the channel's
id (`Marvel Entertainment = UC...`): then its newest videos can be asked for when a title is checked for fresh footage. A name in
quotes counts only as exactly that name (`"Disney"`, not every channel with Disney in it). A
video only counts for a film when its title names that film (and no other year): an official trailer of another
film never stands in. A title in Hindi letters counts too, by sound ("रामायण कथा - जटायु ..." names Ramayan and
Jatayu): Tilak, the official channel of Ramanand Sagar's 1987 Ramayan, titles its scenes this way.

**When nothing official shows it (your rule, 25 Nov 2026):** official sources always come first. When none shows the
moment, an unofficial source is used: an unofficial upload of the real footage, or **fan art, a fan edit or a fan
video** (a character only teased, a cameo of a film not out yet): something suitable is better than nothing. Other
creators' reviews and reactions are never used (their face and opinion would be in your video), nor the wrong film
or person. `credits.md` marks such a clip "fan-made, not official". Settings `"broll_fan_material": false` leaves
fan material out (as before 0.9.2).

**The researchers (1.5.0):** before the search, a helper looks for each person's or film's best footage on the web
(official videos, fan edits, scene packs, compilations, behind the scenes, GIFs, pictures) and gives links and
YouTube searches; code fetches them like your own links (each marked "found by the researcher" in `credits.md`,
copyright unclear unless it comes from an official channel). The same rules hold: no other creator's review or
reaction, adults only, no pirated full films.

**Gemini (1.5.0, with your free key):** it maps B-roll taken from the internet: a public YouTube video by its link,
another internet clip (a post on X) uploaded and deleted right after its answer. **Your own recordings are never
sent**, also when you start an edit from a link to your own video: only sources in the asset library that came from
YouTube, X or a web link can be sent, whatever asks. On Google's free tier, Google may use what it is sent to improve
its products (that is only public internet footage); every request asks Google not to keep it (`store: false`).

EditKaro keeps every asset it downloads in its **asset library** (by default `~/.cache/editkaro/assets`,
or the folder named in `settings.json`), with its source URL, title, licence and where it was used, so
the same trailer is not downloaded twice. 1.5.0: a source's map (what happens when), so the next video about the same
person starts with it. 010: these records live in `~/.cache/editkaro/library.db`, next to the downloads; deleting a
download keeps its record (where it came from, its licence, its map), so a later video can find it again. The library
is never committed to git or uploaded anywhere.

010, phase 2: when a file is deleted (by you, `cleanup` or `library --clean`) and a later video needs that clip, EditKaro
downloads it again from its saved link, only the seconds needed, and checks it is the same video. A video the site says is
gone (private, removed, not available) is marked gone with the site's own words and is not asked again for 30 days;
EditKaro looks for another source for that place and never copies a gone video from someone else's upload without a judge
looking at it as a new source. A network error never marks a video gone. Only a site's own terms delete a record (TMDB's
6 months below).

API keys are stored in a private file on your computer (never in git, never in the docs). EditKaro asks
for each key the first time it needs it.

---

## 3. What each source allows

### 3.1 Movie clips, trailers, songs and your own copy of a film

- **Who owns them:** the studio or music label. A trailer being free to watch on YouTube does not make
  it free to reuse. Owning a copy of a film (a disc or a download you bought) does not give you the
  right to publish clips from it either.
- **Why reviewers still use them:** the law in many countries allows short quotes of a work for
  criticism and review (section 5). That is a defence you argue after a dispute, not a licence.
- **What EditKaro does:** keeps movie snippets short (the style card decides; usually 2-5 seconds),
  talks over them (your voice continues on A1, the clip's own sound is off by default), logs each one
  in `credits.md`, and warns you about the risky ones (section 6).
- **Looking for newer official videos (EK-024, checked 2026-12-25)** opens no video page and needs no login. EditKaro reads the
  channel's public news list (`youtube.com/feeds/videos.xml`: its 15 newest videos, made by YouTube for feed readers) and asks
  YouTube's public "who made this" address (`youtube.com/oembed`) for a video's title and channel. A few questions a video of yours,
  4 at a time. The news list sometimes fails for hours: then it is asked again at your next video. Only a new video that fits a
  place of yours is downloaded, small first, at the steady pace of every B-roll search.
- **Downloading from YouTube:** YouTube's Terms of Service say you may not "access, reproduce, download,
  distribute ... any Content except: (a) as expressly authorized by the Service; or (b) with prior
  written permission from YouTube and, if applicable, the respective rights holders"
  (https://www.youtube.com/t/terms, checked 2026-11-17). Using yt-dlp to download trailers is
  therefore against YouTube's terms, even though it is common among reviewers. This was your decision
  (decision 3 in `decisions.md`); EditKaro keeps the downloads small (low resolution for searching, then
  only the short pieces it uses, at full quality) and never re-uploads whole videos.

### 3.1b Articles, official pages and documents shown as proof (EK-025)

- **Who owns them:** the newspaper or the writer. Many government pages may be used freely with their source named; an article may not.
- **Why a short look is usually fine:** India's law (Copyright Act, section 52) and the USA's fair use both allow showing a part of a work
  to comment on it or report on it. Neither gives a number of words that is always safe. What counts: only the part your point needs, your
  own words about it, and the source named.
- **What EditKaro does:** one or two sentences are marked, the page is on screen a few seconds, the source, its date and the day it was captured
  stay on screen the whole time, and the link goes into `credits.md` with a "Sources" list for your description. A quote longer
  than 320 letters gets a note, never a stop.
- **What it never does:** draw, rebuild or complete an article, a headline or a number; go around a paywall, a login, a robot check or a
  cookie wall; use a copy of a blocked page from somewhere else. A page like that is not shown, and you are told.
- **Something you photographed or saved yourself** (a form, a letter, a page you pay for): look at it once before the video goes out. No
  phone number, ID number, address or name of a private person should be readable. A page you pay for: its terms may not allow
  showing it, you decide.

### 3.2 TMDB (posters, backdrops, stills)

Checked 2026-11-17: https://www.themoviedb.org/api-terms-of-use and
https://developer.themoviedb.org/docs/faq

- **Free for non-commercial use, with credit.** The FAQ says: "Our API is free to use for non-commercial
  purposes as long as you attribute TMDB." Commercial use needs a separate agreement with TMDB (email
  sales@themoviedb.org), which may involve fees.
- **What counts as commercial:** the FAQ says a project is commercial "if the primary purpose is to
  create revenue for the benefit of the owner"; the terms list examples such as using TMDB on a site
  to drive traffic or earn ad revenue. **A monetised YouTube channel may count as commercial.** EditKaro will
  warn you about this the first time it uses TMDB; if your channel earns money, consider writing to
  TMDB before relying on it, or use TMDB only to find the right film and pick stills from other sources.
- **The images are not TMDB's.** The FAQ says: "We do not claim ownership of any of the images or data
  in the API." A poster or a still still belongs to the studio, so it carries the same risk as a movie
  clip (section 3.1).
- **Credit:** TMDB asks for its logo and this notice in an "About" or "Credits" place: "This product
  uses the TMDB API but is not endorsed or certified by TMDB." EditKaro puts that line in `credits.md`
  and in the ready-to-paste description block (section 7).
- **Cache limit:** the terms say you may not cache TMDB information "for longer than 6 months".
  EditKaro's asset library gives every TMDB item an expiry date six months after download and deletes
  it after that, its file and its record: the one exception to "the library keeps what it learned" (010). The next
  use downloads it again.
- **Which franchise a title belongs to (EK-023, checked 2026-12-25).** For `library --tree` EditKaro asks TMDB for a film or show
  by its title and year: its type, its film series, the shared film world and "anime" keywords, its actors. Only titles are
  sent (also the ones a helper read out of your clips' titles, EK-031), never anything of yours. The answer is kept with its date; after 6 months it is forgotten and asked again.

- **A title's official videos (EK-024, checked 2026-12-25).** In the same way EditKaro asks TMDB for the list of a title's videos. It
  gets names, dates and links to YouTube, never the videos. What the library remembers of a check is replaced by the next one, and forgotten after 6 months.

### 3.3 Wikimedia Commons

Checked 2026-11-17: https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia

- **Every file has its own licence**, shown on its file page. EditKaro reads it from the API and writes
  it into the asset library and `credits.md`.
- **Public domain** (for example very old paintings): free to use. Credit is not strictly required, but
  Wikimedia recommends it, and EditKaro always logs it.
- **CC BY:** free to use with credit to the creator (the "author" on the file page, not the uploader),
  the licence name, and a link.
- **CC BY-SA:** the same, plus "share-alike": changed versions should carry the same licence. How that
  applies to a whole YouTube video is unclear, so EditKaro uses CC BY-SA files only with a warning, and
  prefers public-domain, CC0 and CC BY files.
- **Not used automatically:** licences with "NC" (no commercial use) or "ND" (no changes).
- **People in photos:** "personality rights" can still apply, especially for commercial use. EditKaro
  warns when a Commons photo shows an identifiable person.

**Wikidata (EK-023, checked 2026-12-25)** says which series a game (or a film TMDB cannot place) belongs to. It is free, needs no key,
and its facts are public domain (CC0), so they may be kept. EditKaro asks one question a second, waits when it is told to, and sends
only the title.

### 3.3b Museums, and the maps of a documentary (EK-032)

Checked 2026-12-26.
- **The Metropolitan Museum of Art** (https://metmuseum.github.io/) and **the Cleveland Museum of Art** (https://openaccess-api.clevelandart.org/)
  give away their pictures of works that are in the public domain (CC0): free for every use, no credit needed. EditKaro takes only works
  marked so and names the museum all the same.
- **The Rijksmuseum** (https://data.rijksmuseum.nl/): public-domain works, each with its own licence line, which EditKaro reads.
- **Wikimedia Commons:** as above, and for a documentary a **CC BY-SA** picture is used too (many photos of old places have it). The
  description then has one line for each such picture with its maker, its licence and its page. Left out: GFDL-only files, files with NC or ND,
  and pictures made by an AI.
- **Natural Earth** (https://www.naturalearthdata.com/about/terms-of-use/): public domain. EditKaro uses its file of today's countries **from India's
  point of view**, and refuses to draw a map of today when India's outline in it leaves out any of seven places in Jammu and Kashmir,
  Ladakh and Arunachal Pradesh. In India, publishing a map with a wrong outline can be an offence. No official file of the outline that a
  program may use was found, so **look at the first map of today once yourself** next to the Survey of India's map
  (https://surveyofindia.gov.in).
- **Cliopatria** (https://github.com/Seshat-Global-History-Databank/cliopatria), the borders of old states: **CC BY 4.0**: name it, link it, say it was changed. The
  map shows "Borders: Cliopatria", and the description gets the whole line by itself. Borders of the past are never exact: historians
  disagree, and the screen says "about" when the year is not in the file.
- **A slideshow is not enough for YouTube's money:** its rules for earning money name "image slideshows, templated storylines, or scrolling
  text with minimal or no narrative, commentary, or educational value" as content that can't earn (https://support.google.com/youtube/answer/1311392). Your own voice with your
  own story is what makes the difference.

### 3.4 Pexels

Checked 2026-11-17: https://www.pexels.com/license/ and https://www.pexels.com/api/documentation/

- **Free to use, credit optional:** "All photos and videos on Pexels are free to use." Credit is not
  required, but it is appreciated. You may change them.
- **Not allowed:** selling unaltered copies; showing identifiable people in a bad or offensive light;
  suggesting that people or brands in the picture endorse you; redistributing them on other stock or
  wallpaper sites; using them as a trademark or logo.
- **API rules:** 200 requests per hour and 20,000 per month by default. API users should show a link to
  Pexels ("Photos provided by Pexels") and credit the photographer where possible ("Photo by John Doe
  on Pexels"). EditKaro puts both in `credits.md`.

### 3.5 Pixabay

Checked 2026-11-17: https://pixabay.com/service/license-summary/ and https://pixabay.com/api/docs/

- **Free to use, no credit required,** and you may change the content.
- **Not allowed:** selling or distributing it unaltered "on a Standalone basis"; commercial use of
  content that shows recognisable trademarks, logos or brands for goods or services; misleading use;
  immoral or illegal use, especially with recognisable people; using it as a trademark or logo.
- **Your responsibility:** Pixabay says some content may carry other rights (trademark, privacy,
  property) and it is up to you to check.
- **API rules:** 100 requests per 60 seconds; requests must be cached for 24 hours; images must be
  downloaded, not linked permanently; when search results are shown, say they come from Pixabay.
  EditKaro follows all four (it downloads what it uses, caches searches for 24 hours, and its contact
  sheets and `credits.md` name the source).

### 3.6 Your own meme and GIF folder

- Most memes and reaction GIFs are cut from films, shows or photos that someone else owns. EditKaro
  can't know where your files came from, so it logs them as "your folder, licence unknown" and warns
  you once per video if any are used.
- It places a file from your folder **only on a clear match** (see `phase-3-broll.md`); otherwise it
  leaves a GIF slot for you.

### 3.7 Music and sound effects (Phase 4)

- EditKaro ships no music. It uses only the tracks you put in your own `music/<mood>/` folders.
- Songs are the most claimed thing on YouTube. Use tracks you have the right to use, for example from
  the YouTube Audio Library (check each track's licence) or Pixabay's music section.
- A film's own songs (from its official song videos) are the highest Content ID risk of all: EditKaro
  keeps their sound off unless you ask for it, and warns when you do.

---

## 4. The GIF situation (why EditKaro doesn't search for GIFs)

- **Tenor's API is gone.** Google stopped giving out new Tenor API keys in January 2026 and switched off
  the API for all outside apps on **30 June 2026** (reported by several outlets, for example
  https://9to5google.com/2026/06/30/google-tenor-api-gif-updates/, checked 2026-11-17). The Tenor
  website still works for people, but programs can't search it any more.
- **GIPHY's API is paid.** GIPHY's own help page says that after you apply, the GIPHY team contacts you
  to discuss pricing (https://support.giphy.com/hc/en-us/articles/10389869671322-Is-there-a-fee-for-using-GIPHY-s-API,
  checked 2026-11-17).
- **So EditKaro builds on neither.** Instead:
  - it places **GIF slots**: a blue marker in the Resolve timeline, with a length, plus a to-do line
    such as "7:45, about 1.5 s: a facepalm GIF (the joke about the VFX)";
  - the MP4 preview shows a small labelled card there, so you see the gap while watching;
  - you add the GIF yourself in Resolve, from wherever you like;
  - it uses your own folder of general-purpose memes and GIFs when one **clearly** fits.

---

**Update (2.1.0): the page reader.** GIPHY's free keys work now (section 2), and a GIF on any page can be used:
EditKaro opens **one page, once, like a browser** (or the share preview in a chat app), reads the GIF or clip the page
itself offers for sharing, and downloads that one file. It never crawls, never signs in, and skips a page that asks for
a sign-in or refuses programs (Tumblr's post pages do, for now). A GIF of a film is studio material, like a clip: used
as a short, credited review clip, copyright with its owner, you decide (warn, never block). `credits.md` names the
site and the page.

**Update (2.1.0, phase 2): Tumblr and KLIPY.**
- **Tumblr** (your free key; its own interface, `/v2/tagged`): fans post film and TV scenes as GIFs there. The GIFs
  belong to the film's owner and the fan made them: EditKaro marks them fan-made, credits the blog and links the post in
  `credits.md`, and warns as for any fan edit (you decide). Only public posts found by a tag; nothing is posted or
  followed.
- **KLIPY** (your free key): GIFs from its library. `credits.md` says "GIFs via KLIPY". Whether KLIPY stays free is
  not certain: if it refuses, the key rests a day and the other sources go on.
- **Not kept for ever:** both services' rules say results are not to be stored beyond use, so the library forgets
  their GIFs and records after 30 days (a later video fetches them again).
- **The GIF hunt's pages** are read by the page reader, as above.

**Update (2.1.0, phase 3): Dailymotion and the Internet Archive.**
- **Dailymotion** (no key): public videos found with its public interface and downloaded for short review clips, like a
  YouTube upload. Most are uploads by fans or channels, not the rights owner: `credits.md` says "an upload on Dailymotion:
  copyright unclear" and names the uploader; an official channel (the list in `data/official_channels.txt`) is official.
- **The Internet Archive** (no key): old films, serials, public-domain and community uploads. When an item states a
  licence (for example a Creative Commons one) `credits.md` gives it, with the creator; when it states none it says the
  copyright is with its owner and unclear. A licence such as "NonCommercial" or "NoDerivatives" can matter for a
  monetised video: you decide (warn, never block).
- As for every clip: short pieces, credited, for review and commentary, and you decide. Nothing is posted anywhere and no
  account is used.

## 5. Content ID and fair use, in plain words

**Content ID** is YouTube's robot. Rights owners (studios, music labels) give YouTube their films, trailers
and songs, and the robot compares every new upload with them. When it finds a match it applies the
owner's chosen rule, usually one of these:

- **claim the money:** your video stays up, but the ads' money goes to the rights owner;
- **block** the video in some countries, or everywhere;
- **mute** the matched sound;
- **just track** the views.

A Content ID **claim** is not a copyright **strike**. A strike comes from a formal takedown request and
counts against your channel; a claim usually only affects the money or visibility of one video.

**Fair use** (USA) and **fair dealing** (India's Copyright Act allows fair dealing with a work for
criticism or review) let you quote parts of a work when you comment on it. A movie review is the
classic example. But:

- **the robot can't judge fair use.** YouTube's own page says automated systems like Content ID can't
  decide fair use, and that a claim can block your earnings even if you use only a few seconds
  (https://support.google.com/youtube/answer/9783148, checked 2026-11-17);
- **credit and disclaimers don't make a use fair.** Writing "I do not own this" or "no copyright
  infringement intended" changes nothing, YouTube says;
- **what helps** (YouTube's four factors, in plain words): you add something new (your opinion, your
  explanation); you use small pieces, not the "heart" of the work (not the film's big reveal in full);
  your video doesn't replace watching the film;
- **you can dispute a claim** that you think is wrong. While a dispute is open, the video can keep
  earning, and the money is held until it is settled.

**What EditKaro does to keep the risk lower** (it reduces risk; it can't remove it):

- movie snippets stay short: the style card's length, usually 2-5 seconds, with a hard warning above
  about 8 seconds;
- your voice runs over them (commentary), and the clip's own sound is off by default;
- no full scenes, no full songs, no whole trailers;
- the film's song audio is never used unless you turn it on for one clip;
- the review report shows the totals: how much film footage is in the video, the longest piece, and
  which clips come from music videos.

---

## 6. The rule: warn, never block

This is your rule from PostKaro, and EditKaro follows it everywhere. EditKaro **tells** you about a risk
and **never refuses** to place or export something because of it. You decide.

The warnings appear in `review.md` (under "Copyright and credits") and in the `qa` report. Examples:

| Warning | When |
|---|---|
| "Film footage: 4 min 12 s (14 % of the video); longest piece 7.5 s (P31)." | always, as a summary |
| "P31 is longer than 8 s: Content ID claims are more likely on long pieces." | a movie clip over the warning length |
| "P18 uses sound from an official song video: the highest Content ID risk." | a clip from a song with its sound on |
| "TMDB images in a video that may earn money: see TMDB's commercial-use terms." | the first TMDB use in a project |
| "P22 is CC BY-SA (share-alike): credit is required; check the licence." | a Wikimedia file with a share-alike licence |
| "3 files from your meme folder: licence unknown." | your own folder was used |
| "P40's source is not an official channel (a fan upload)." | a clip from an unofficial YouTube channel |

Nothing is ever deleted or skipped because of a warning. If you want stricter limits, change them in
`settings.json` (for example `max_movie_clip`), or tell Claude ("no clips longer than 4 seconds").

---

## 7. `credits.md`: the record of everything used

Every project gets `output/<project>/credits.md`. EditKaro writes it each time B-roll is placed, and
updates it when you change something in the review studio (Phase 5). It logs, for every asset:

- **source URL** (the YouTube link, the TMDB page, the Wikimedia file page, the Pexels or Pixabay page,
  or "your folder: memes/facepalm/02.gif");
- **title** (of the video, film or file) and the **channel or author**;
- **licence** (for example "studio copyright, used for review", "Pexels License", "Public domain",
  "CC BY 4.0, by <author>");
- **times used:** where it appears in your video and which part of the source was used;
- **official or not** (for YouTube sources).

It ends with a **ready-to-paste block** for your YouTube description, holding the credits that the
sources ask for (Wikimedia CC BY authors, Pexels and Pixabay creators, and TMDB's notice). Example:

```markdown
# Credits: ramayana-review (made 2026-12-10)

| # | Used at (your video) | Source part | Title | Source | Licence |
|---|---|---|---|---|---|
| P12 | 5:12.6-5:15.6 | 1:03.0-1:06.0 | The Batman: Main Trailer (official channel) | https://www.youtube.com/watch?v=... | studio copyright, used for review |
| P14 | 6:02.0-6:05.0 | painting | Ram and Sita in the forest, by Raja Ravi Varma | https://commons.wikimedia.org/wiki/File:... | Public domain |
| P20 | 8:40.2-8:43.0 | 0:00-0:02.8 | Rain on a window, by A. Photographer | https://www.pexels.com/video/... | Pexels License |
| G3 | 7:45.0-7:46.5 | whole file | memes/facepalm/02.gif | your folder | licence unknown |

## For your YouTube description
Some images: Wikimedia Commons (Raja Ravi Varma, public domain).
Stock video: A. Photographer on Pexels.
This product uses the TMDB API but is not endorsed or certified by TMDB.
Film clips are used for the purpose of review and commentary.
```

The last line is a courtesy, not a protection: as section 5 says, it does not make a use fair.

---

## 8. The style channels' videos: analysed only, never reused

In Phase 2, EditKaro downloads the latest 2-3 videos of each reference channel (small, 480p or 720p),
measures how they are edited, and **deletes the videos** when the measuring is done. It keeps only
numbers, contact sheets (small thumbnails, for Claude to read) and notes, inside `styles/<niche>/`.
None of their footage is ever placed in your videos, and the contact sheets stay on your computer
(they are kept out of git). See `phase-2-style-card.md`.

---

## 9. Sources checked (2026-11-17)

| What | Page |
|---|---|
| TMDB API terms | https://www.themoviedb.org/api-terms-of-use |
| TMDB FAQ (cost, commercial use, image ownership, credit) | https://developer.themoviedb.org/docs/faq |
| Wikidata data access and licence | https://www.wikidata.org/wiki/Wikidata:Data_access |
| Pexels licence | https://www.pexels.com/license/ |
| Pexels API rules | https://www.pexels.com/api/documentation/ |
| Pixabay content licence | https://pixabay.com/service/license-summary/ |
| Pixabay API rules | https://pixabay.com/api/docs/ |
| Wikimedia Commons reuse | https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia |
| YouTube fair use | https://support.google.com/youtube/answer/9783148 |
| YouTube Terms of Service | https://www.youtube.com/t/terms |
| Tenor API shutdown (30 June 2026) | https://9to5google.com/2026/06/30/google-tenor-api-gif-updates/ |
| GIPHY API fees | https://support.giphy.com/hc/en-us/articles/10389869671322-Is-there-a-fee-for-using-GIPHY-s-API |

When Phase 3 is built, check these pages again and update the dates here.
