# Finding B-roll like a human editor (the owner's review, 12 December 2026)

What the owner's review of his first full edit taught (a Hinglish parody, 5:40, 61 B-roll
items; the names from it are left out here, in brackets, since that video is EditKaro's test), what EditKaro does about it since 1.1.0, and the plan for a researcher that searches the way he does. The
rules themselves are in `data/editing-playbook.md` (rules 8, 10-10c, 12-12a, 17, 19, 25a, 27a); this note keeps the
why. Section 6 has what his six later looks at the same edit taught (1.1.1-1.2.0).

## 1. What went wrong, and why

| What he saw | The real cause | Since 1.1.0 |
|---|---|---|
| "A blank screen" at the start of an important part | Two trailer clips with black bars baked into the picture, full screen over his face: Resolve showed the bars (and the saved preview a blurred frame), so the part began on a mostly black frame, and the joke, told with his face and hands, was lost | A clip of another shape, or with bars, is shown whole over a blurred copy of itself in Resolve too (`broll_fit`); where his face tells the joke, small pictures go in a corner instead (`layout: corner`) |
| A line said twice ([a short line]) | Back to back, the same short line: the takes step kept both as possible emphasis; the cold open copies that passage, so the repeat came twice | For this owner a line said twice in a row is a retake: keep the last (his preference, playbook rule 8). The cold open always copies the cut, so fixing the cut fixes it |
| Yellow film titles over his face | A title stayed 3.7 s from the word, but its clip showed for 0.2-0.9 s | A title shows exactly while its film's clips are on screen, and is left out when they never show (`titles_follow_footage`) |
| A jump in loudness between two takes | One take recorded 10 dB louder than the next (he moved, or spoke up) | Where a removed take meets the next one and the voice jumps 6 dB or more, the clip further from his usual level moves 3-10 dB towards it (`level_voice`; in Resolve each clip's volume) |
| A film shown on its name, not on the scene he describes | The planner anchored on the first mention | B-roll goes on the line that explains or shows the thing; a quick flash on the name only when the name is the joke (playbook rule 10). Of the 61 items, 3 moved |
| Weak or missing pictures for some characters | The search tried official trailers first; the film was not out, so there was nothing official | His own links come first (`sources`, project.json `references`); the actor's other films and shows, fan edits, scene packs, ads and photoshoots are searched too |

## 2. How he searches (his own words, summed up)

1. **YouTube fan edits of the person**, often set to a song ("<actor> edit", "<actor> <song> edit"): someone has
   already picked the best-looking seconds of every film, at high resolution.
2. **Scene packs** ("<actor> scenepack 4k", "<character> scenes"): clean clips with no music, made for editors.
3. **Ads and photoshoots** ("<actor> commercial", "<brand> campaign behind the scenes"): sharp, well-lit, flattering.
4. **The media tab of posts on X:** short clips and photos posted by fan accounts.
5. **Picture and GIF searches on the web**, for reactions and stills.
6. **Other films and shows of the same actor** when the film he talks about has nothing yet.

He judges each find like this: the **resolution** (1080p or more), **sharpness** (no blur, no smearing in motion),
**compression** (no blocks in dark areas), and the **watermark**: none is best, a small one in a corner can pass, one
over the face or the middle cannot. He said plainly: respect copyright, and never assume a watermark can be removed.

## 3. What EditKaro does now (1.1.0)

- **His links:** project.json `"references"` -> the planner gives each item its `"sources"` -> the search looks
  through each linked video whole (YouTube, other pages yt-dlp reads), a post on X (its video, or its photos, through
  X's public embed data, no login needed: tested on two of his links) and a picture's address. Up to 2 of the 4
  places on the judge's sheet go to his links; the sheet marks them "THE OWNER'S OWN LINK" and shows each clip's
  height.
- **The planner** writes searches the way he does (section 2), adds `"layout": "corner"` where his face and hands
  must stay, and anchors on the explanation.
- **The judge** prefers his links when they show the moment, a sharper and higher clip over a blurry one, a
  watermark-free one over a marked one, and a flattering frame (eyes open, face clear). Adults only, nothing nude,
  never a role where the actor plays a child under a glamour line.
- **Corner pictures:** 30 % of the frame, 4 % from the edges; several in a row alternate corners where his hands
  aren't.

## 4. A researcher that searches like him (built in 1.2.0, after his ask: "make EditKaro better")

Built: the ladder (his links, official, fan edits and scene packs of the character, GIFs from GIPHY, pictures, a
purple card), his search phrases for fan material, the quality numbers on every find (height, sharp or soft, a logo in
a corner) with a clean source ranked first, a sheet of every shot of a trailer for a scene not found (the trailer
lesson), and ready search links in `todo.md` (`docs/research.md`, section 19). Still open: compression measured on its
own, search pages on X (they need a login), and learning from his swaps (5). The plan as it was written:

1. **More places to search.** Picture and GIF searches on the web (which service has a free, allowed way in:
   to research); search pages on X need a login, so only posts he links work today; GIF libraries with free keys.
2. **His search phrases, by kind of item:** for a person "<name> edit", "<name> scenepack 4k", "<name> photoshoot",
   "<name> commercial"; for a character "<character> transformation scenes", "<character> edit"; for a film not out
   yet, the actor's earlier roles (adult roles only).
3. **Frame checks on every find**, so the judge sees numbers, not only pictures:
   - sharpness: how much fine detail the face area has (a blurred or upscaled clip has little);
   - compression: blockiness in the dark areas;
   - the real height of the picture (a 1080p file can hold an upscaled 480p picture);
   - a watermark: a small area that stays the same over many shots, or text found in a corner;
   - black bars (measured already, for the blurred background).
4. **Ranking:** his link > official > a sharp fan edit or scene pack > other uploads; a watermark over the subject,
   a picture under 720p or a heavy blur drops a find below the line (a purple card is better than a bad clip).
5. **Learning from his swaps:** when he replaces a clip in Resolve or the studio, the reason becomes a line in
   `rules.md` (Phase 5 already does this for the cut).

## 5. Warnings he should hear each time (never a block)

- Fan edits, scene packs and posts on X are other people's uploads of studio footage: a copyright claim on YouTube
  is possible (`credits.md` lists them).
- An AI-made fan trailer shows a real person in scenes that never happened: YouTube asks creators to say so when they
  upload (the "altered or synthetic content" question). Better avoided; when used, he ticks that box.

## 6. His later looks at the same edit (12 December 2026, 1.1.1-1.2.0)

Seven rounds in all, each from screenshots of Resolve. What each taught, for every later video:

| Round | What he said (short) | The lesson | Where it lives |
|---|---|---|---|
| 2 | The first 2 s had no picture; corner photos stayed 5 s | Resolve 21 places a still for 5 s and links a clip's sound: the button trims every clip where it is | the button (1.1.1) |
| 2 | "A TV beep, not a whoosh" after the hook | A cold open ends on a TV break | playbook 19, preference |
| 2-3 | "This full line should contain the same length of clip" ([two films named in one sentence]) | A clip lasts the whole explanation (`until`) and shows both people named | playbook 10-11, planner 14 |
| 3 | "If you can't find it on YouTube, a high quality GIF" | A GIF of the moment in `mine/`, looped as long as the words | broll skill, preference |
| 4 | "Too much B-roll in [one character's] part ... my face should remain the primary visual" | Face first: about 60 % face (40 % clips); 23 s of clips in a row was far too long | playbook 12a, planner 19, `broll --place` NOTE |
| 4 | "Show [her] smiling, having fun ... the exact scene when I describe one" | Type A (a described event: that exact scene) and Type B (a person introduced: the video's mood; in a parody, cheerful, cute, behind-the-scenes) | playbook 10b, planner 18, judge |
| 5 | "A heart coming out between my hands"; "[a studio's name] written on screen is unnecessary"; "[a character] in his peak form: [that exact moment]"; "[a character] losing or panicking" on a joke about him | Small effects on gestures; a clip starts and ends on its subject; the words' meaning picks the moment; a joke gets a funny clip | effects.py, playbook 10b-10c, 25a |
| 5 | "A little bit less [B-roll] than that, a little bit more than now" | The balance he wants sits between the two versions: 58-60 % face, 57 % clips in the busiest minute, 8 s the longest run | playbook 12a (the numbers) |
| 6 | "The hook was fine the way it was; the change was only for the later part" | A change asked for a passage that plays twice changes only where he points | playbook 19, storyboard skill, preference |
| 6 | "Instead of the [short] sound, the [meme song] soundtrack, and a still until it ends" | A song can end the video whole, the last frame held | polish (`whole`, `hold_end`) |
| 7 | "Use the [actress's] clip you had before: that was good" | Never swap a clip he praised | storyboard skill, preference |
| 7 | "The soundtrack is not audible" | A song played whole sits about as loud as the voice, not at an effect's level | polish (1.1.5) |
| 7 | "Blur the background of my talking clips ... not my body edges" | A busy room is blurred by default, his edges sharp, only his talking clips | `blur` (1.1.5), by default from 1.2.0 to 2.2.0, since EK-022 only after his yes (`blur --offer`), playbook 27a |

**How he works with the editor:** he reviews in Resolve and answers with numbered screenshots and the fix for each;
he praises what works ("that was good", "it's also good clip") as clearly as what doesn't, and both are rules. While he
edits a video he answers the edit, not side questions: proposed rules wait for the end of the session, when he asks
for them all at once (this section and 1.2.0).
