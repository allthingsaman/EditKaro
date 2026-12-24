# Phase 1: the clean cut

> **Status: built (2026-11-17).** Tested on made-up video (47 fast tests + one start-to-end test) and on
> your Hinglish voice sample with one retake spliced in. The test on your raw Ramayana footage waits
> for the file. This page is the spec as built; where the build changed the first plan, it says so.

Editing words (take, jump cut, marker, frame grid, LUFS ...) are explained in [glossary.md](glossary.md).

## 1. The goal in plain words
Take your raw recording (one long take, or a few parts), and remove what a viewer shouldn't see:
- the bad takes of a line you said again, keeping the best (normally the last complete one);
- sentences you stopped halfway and started again;
- clear stumbles ("ki ki ki", "Lan- Lanka");
- you talking to yourself ("ek baar phir se", "galat bola", "wait, let me redo that");
- dead air at the start and end, setup chatter ("recording on hai?"), and long pauses (shortened, not removed).

**Keep everything else, in the order you said it.** A line said once is never removed without a
written reason. When in doubt, it stays and is marked for you to check.

You get `clean.mp4` (a preview), `review.md` (every removal, numbered) and a DaVinci Resolve timeline
where every cut is editable.

## 2. Inputs and outputs
**In:** one or more video files, in recording order (any format ffmpeg reads: mp4, mov, mkv ...).
They are used where they are: never copied, moved or changed.

**Out:** the folder `output/<project>/`:
```
project.json              the files (in order), their offsets, frame rates, sizes, VFR check, language
audio16k.wav              the sound of all parts, 16 kHz mono, one continuous "recording time"
transcript/words.json     every word: w (text), s, e (start, end: recording seconds), p (confidence 0-1),
                          part (which file), unsure (true when the speech model was guessing)
transcript/sentences.json the words grouped into numbered lines
transcript/transcript.txt the lines as Claude reads them: "L12 3:12.4 [192.40-199.80] text"
sounds.json               claps, coughs, laughter, noises, music (YAMNet)
takes.json / takes.txt    the candidate problems in groups G1, G2 ... (takes.txt is what Claude reads)
takes-parts/part-NN.txt   (long footage only) takes.txt in parts, for helper agents; their answers part-NN.json
takes-meaning/read-NN.txt the lines that stay so far, read once for thoughts said twice in other words; thoughts.json: found
cut.json                  Claude's decisions, plus your changes (restored, manual_removals)
timeline.json             the clean timeline (the format: architecture.md)
removals.json             every removal, numbered as in review.md (what `keep` uses)
review.md                 the review report
clean.mp4                 the preview
resolve/timeline.otio     the clean timeline for DaVinci Resolve (OpenTimelineIO) - import this one
resolve/timeline.xml      the same as Final Cut Pro 7 XML (the second way in)
resolve/removed.otio      every removed piece in order, to drag one back
resolve/media/            edit copies (Linux; DNxHR SQ by default)
qa.txt                    the automatic check
```

**"Recording time".** With several files, part 2 starts where part 1 ends, as if they were one file.
Words, takes and cut.json use recording seconds; each piece of the timeline knows its file and its
time inside that file.

**A part can be a stretch of a file (1.1.0).** `move` re-orders the recording: a passage recorded again
later is played next to the old one. Then a part is a stretch of a file: project.json gives its `"in"`
(where it starts inside the file) and `"file_duration"`, and `project.json` keeps `"recorded_order"` and
`"moves"` so `move --undo` can put it back. File time = recording time - (offset - in). The words, the
16 kHz sound and the sound events are re-ordered with it (no new transcription). The same file can then
be several parts: its media in the Resolve files is shared, and the voice is cleaned once per file.

## 3. The steps

### 3.1 `ingest` (code)
- Probes each file (ffprobe): length, exact frame rate, size after rotation, codecs, sound tracks.
- **Variable frame rate (VFR)**: phones often record that way and Resolve drifts out of sync on it.
  Two signs, either is enough: the nominal and average frame rates differ by more than 0.5 %, or more
  than 2 % of the frame steps (sampled 10 s at the start, middle and end) are 10 % off the usual step.
  A VFR file gets the standard frame rate nearest its average for the timeline (25, 29.97, 30 ...), and
  `export` makes constant-frame-rate copies of it **on every system**.
- A separate microphone track (some cameras and recorders write two) is found and used for the words
  (ClipKaro's `mic_track`); clean.mp4 uses the first sound track.
- Writes `audio16k.wav`: every part padded or trimmed to its exact length, so a time in the wav is the
  recording time.
- Then runs `transcribe`.

### 3.2 `transcribe` (code)
Copied from ClipKaro (it works): the language is found by itself (Hindi, Hinglish or English only; a
guess of any other language becomes the nearest of the three). On an NVIDIA card a Hinglish speech
model (Hub84/faster-whisper-hinglish-prime) writes Hindi in English letters; without one,
large-v3-turbo writes Hindi in Devanagari. Long audio is heard in pieces (memory stays flat), skipped
speech is heard again, stretched words are repaired, and unclear stretches are marked `unsure`.
`condition_on_previous_text=False`, word timestamps on.

**EditKaro changes:**
- every word gets its `part`, and is never stretched over the join of two files;
- **stutters are kept**: ClipKaro drops a word said a 4th time in a row (Whisper loops); EditKaro keeps
  up to 5 in a row, because "ki ki ki ki" is what the retake finder must see;
- a **"verbatim" option** (`--verbatim`, settings `"verbatim": true`) primes Whisper with a filler-rich
  prompt so it writes more "um", repeats and restarts. **Off** until measured on your footage: research
  found such prompts can make the model loop ([research.md](research.md)). The retake finder does not
  depend on it.
- **Sound events** (YAMNet, 521 sound classes): claps (a take marker), coughs, laughter, noises (door,
  knock, bang, phone, dog, horn), music. Then `tidy` marks words Whisper made up during laughter or
  noise as unsure (it never removes a word).

Measured: 2:36 of Hinglish on the RTX 3050: 40 s on the GPU, 4 min on the processor.

### 3.3 `takes`: finding the problems (code)
Every word gets a **sound key** ("kya" = "क्या", "mein" = "में"; ClipKaro's `sound_key`), because
Hinglish is written both ways and two takes of one line can come back spelt differently. Fillers (um,
uh) are left out of the comparison.

| Kind | How it is found | The thresholds (all in `editkaro/takes.py`, each with its reason) |
|---|---|---|
| RETAKE | each line (3+ words) is compared with the lines that follow within `retake_window` (180 s): the share of its words found again **in order** (matching blocks on sound keys). Lines that move on together ((5,9), (6,10), (7,11)) become one **passage** retake; takes that share a line form one group A, B, C | 60 % of the words found again; the match must start at the beginning of both lines (only small words like "toh" before it), except when 80 % match; lines of 5 words or fewer need 80 %. "Pehla point ye hai / Doosra point ye hai" is a pattern, not a retake |
| RESTART | the first 2-6 words of a sentence come again within 12 words and 12 s | the stopped attempt has no finished sentence inside; its other words are chatter or come again next; the new attempt says **more** than the stopped one (a phrase repeated on purpose, as in a quote, says less: found on your voice sample); a 2-word restart needs a 0.3 s pause or a cue before it |
| FUMBLE | the same word 2+ times in a row; a 2-word stutter; a word cut off and said again ("Lan- Lanka") | a doubled word counts only if it's a small word, has a 0.25 s stop between, or a low-confidence copy; Hindi doubles on purpose ("dhire dhire", "alag alag", "kabhi kabhi") are not stutters |
| BROKEN (2.1.0) | a stretch stops on a joining word (`data/joining_words.txt`: "se", "ke", "ki", "and", "of" ...) with a 0.5 s pause (or a mumble) after it, and a new start comes within 10 s: A is the stopped piece, B the new start. The stopped piece begins where the new start's first word was said before | a word that can end a real sentence ("ka?", "ko?", "to?", "bhi?", "yaar?" in the file) counts only when the new start says one of its words again; a hesitation word alone ("To,") is not a broken sentence; "tha" and "the" are different words. The last take stays |
| SAID_AGAIN (2.1.0) | two lines within a minute that share a run of 3+ content words in order (not small words, not fillers): the same idea said again. Lines linked in a chain are one group | a run that 4 or more lines of the video have is what the video is about, not a repeat; lines already taken out by another group are left out. A line over 25 words is taken from the clause where the run starts. The last one stays, unless an earlier one says more |
| FUMBLE (2.1.0, more) | a phrase of 3-4 words said twice in a row ("Dark Dimension ki, Dark Dimension ki"); a stray word: a content word alone, a pause of 0.5 s, then the same word within 4 words | stays a group of its own when it sits in the take that is kept |
| CUE | the phrases in `data/retake_cues.txt` (you can add your own); a clap (YAMNet) in a pause | a one-word cue ("wait", "ruko", "chalo") counts only when it stands alone: a 0.7 s pause around it, or a line of at most 3 words |
| ACTION (2.1.0) | not a group but one line in the header of `takes.txt` (with the path of a picture strip: the picture before, at the most, and at the end): a pause of 2 s or more, or the stretch after the last word, where about a third of the picture changes (you walk out, hold something up). It is found by looking at 2 tiny pictures a second of those pauses only, no model. The cut keeps it by default when it ends the video or comes after the goodbye (only the first move of a pause; the rest of the silence is still trimmed); one in the middle of the talk is kept only with `keep_pauses`; `"trim_actions": ["A1"]` in `cut.json` trims one; settings `"keep_action": false` turns it off | The first move of a long silence after the goodbye can be you reaching for the camera: answer with `trim_actions` |
| UNCLEAR | 3+ words over 1.5 s that the speech model was unsure of (mean confidence under 0.45) | |
| INSTRUCTION (0.6.0) | something you tell your editor while recording ("yahan zoom karo", "Cursor ki website yahan dikhana", "put a text here", "isko hata dena"): the patterns in `data/edit_cues.txt` (a type, then words in order) | the words at most 5 apart, in one line; a line of 12 words or fewer is all instruction, otherwise its clause (up to 6 words each side, to a comma or full stop). Never folded into another group. Claude removes X and writes `"instruction"` (what to do) when it was for the editor, or keeps it ("main aapko yahan dikhana chahta hun" is for the viewer); a removed instruction needs no "said once" excuse. The B-roll planner gets the `show` ones, polish the zoom, text, sound and music ones |
| THOUGHT (EK-019) | the same thought said again **in other words** (`editkaro/thoughts.py`), the M groups at the end of `takes.txt` (M49 starts on line 49). Two ways: code compares every two clauses within 90 s, by meaning (the small model of the library's search, already on the computer) plus the rare words they share; and a helper reads the lines that stay so far once (`takes-meaning/read-NN.txt`) and says which thoughts come twice and which of code's guesses are wrong. `takes <project> --by-meaning` then shows the M groups alone | closeness (0-1) + 0.06 x the rarity of the shared words (at most 16) must reach 1.4: on a 24-minute recording that gave 7 pairs (the reading agreed with 4) and the reading 23. An offer, never a cut: one left undecided stays whole; one take of a thought always stays; a removal needs a reason. Settings `"retakes_by_meaning": false` turns it off |
| HEAD / TAIL | the first 5 lines (first minute) and the last 4 lines, and the silence at both ends | |

A smaller find inside a bigger group becomes a note of that group ("a stutter at 3:14", "cue 'phir
se'"). **Chatter between two takes** ("nahi nahi, ek baar phir se") belongs to the earlier take, so it
goes with it; only cue words, small words and exclamations count as chatter, never a real word.

Each take gets plain facts as notes: complete or not (a sentence end), the pause after it, cues, a
cough or noise inside, unclear words, and **"+3 dB louder"** (more energy) compared with the other take.
Each group gets a **hint** (normally "keep B (the last complete take)"; "maybe said twice on purpose?"
when every take is complete and nothing says "retake").

**takes.txt** looks like this (from the voice-sample test):
```
[G1] RETAKE, 2 takes                                                     0:04.7-0:10.7  (L2-L3)
  A [4.65-6.33] "Mera naam aman hai aur aaj main"   no sentence end; then 1.4 s pause
  B [7.69-10.69] "Mera naam aman hai aur aaj main apni voice recording kar raha hoon."   complete
  before: "Hello everyone kaise ho aap sab?"   after: "Is recording ka purpose yah hai ki ek AI model ..."
  hint: keep B (the last complete take)
```
Its header gives the counts, the pause summary ("312 pauses over 0.6 s are shortened by itself, 4:51
saved"), the first and last lines, and the longest pauses. With several files it also flags
`[AFTER THE GOODBYE]` (a new file recorded after a goodbye line: "bye bye", "milte hain agli video
mein") and `[RECORDED AGAIN?]` (a later file says at least 2 lines of an earlier file again, beyond
the 180 s retake window). Either is usually a re-recorded passage: Claude reads both by meaning and
puts it in its place with `move` before deciding.

**Long footage:** a takes.txt over about 15,000 tokens is also split into `takes-parts/part-NN.txt`
(groups never cross a part; HEAD in the first part, TAIL in the last), each ending with a TASK line.
Helper agents decide the parts at the same time; `cut --merge` joins their answers.

### 3.4 Claude decides: `cut.json`
The rules (in the skill, `.claude/skills/edit-video/references/deciding-takes.md`):
- keep every line said only once;
- which take stays: normally the last complete take; an earlier one only when clearly better
  (complete, no stumble, more energy), with the reason;
- a passage retake longer or shorter: the take that fits the lines around it;
- when unsure, keep it and mark `"sure": false`;
- never change the order; never cut inside a word;
- "talking to himself" goes only when it is clearly not for the viewer.

```json
{"decisions": [
   {"group": "G7", "keep": ["B"], "reason": "A stops halfway; B is complete", "sure": true},
   {"group": "G9", "remove": ["X"], "reason": "retake cue, talking to himself", "sure": true,
    "said_once_ok": "not for the viewer"},
   {"group": "G12", "keep": "all", "reason": "said twice on purpose", "sure": false}],
 "extra_removals": [{"range": [1.2, 9.8], "reason": "setup chatter before the intro", "sure": true}],
 "keep_pauses": [{"range": [612.0, 613.4], "reason": "dramatic pause before the reveal"}],
 "notes": "anything the owner should know"}
```
- `keep`: the take labels that stay; the other takes (with their chatter) go. `"all"` keeps everything.
- `remove`: labels (`"A"`, `"X"`) or exact ranges `[[192.4, 199.8]]` in recording seconds. When given,
  it is what goes (`keep` is then only checked against it).
- `extra_removals`: anything outside the groups (setup chatter); a `reason` is required.
- `keep_pauses`: pauses not to shorten.
- Added by your commands: `restored` (`keep 4`) and `manual_removals` (`remove 31.2-33.0`).

*Changed from the first plan:* decisions can name takes (`"keep": ["B"]`) instead of copying ranges,
which is less error-prone; ranges still work.

### 3.5 `cut --check` and `cut` (code)
**The check** (prints every problem; `cut` refuses to build while there is one):
- every group decided, exactly once; every label exists; every range is inside the recording;
- nothing kept is also removed;
- **"said once" protection**: for each removal, its real words (no fillers, no cue words, no unsure
  words) must be found again, in order, at least 60 % (in the best window of what stays within the
  retake window). If not, it is a PROBLEM, unless the decision says `"said_once_ok": "<why>"`
  (`extra_removals`: their reason). Removals of 2 words or fewer (stutters) are not checked.
- **"said once" at the edges (2.1.0)**: even when most of a removal is said again, two words in a row among its first (or
  last, when it ends a sentence the speech model was sure of) 3 real words that nothing kept within 20 s says, not even
  one of them, are named and stop the check: start the removal after them, or `"edge_ok": "<why>"`
  (`said_once_ok` does not silence this one; head and tail chatter, cues, instructions and removals by hand are not
  checked).
- warnings: a removal over 60 s, overlapping removals, a missing `sure`.

**Building:**
1. **Whole words decide:** a word at least half inside a removal goes; the others stay whole.
2. Each removal edge sits in the quiet between a kept word and a removed one: **0.25 s of air** stays
   after the kept word before (`pad`), **0.15 s** before the kept word after (60 % of pad: a breath in
   is shorter than a word dying away). A removal with no words (a cough, dead air) is cut as given, but
   never into a word.
3. Dead air: the clean video starts 0.3 s before the first kept word and ends 0.6 s after the last.
   Both are numbered removals ("dead air"), so `keep` can bring them back.
4. **Pauses**: a pause over `max_pause` (0.6 s) between kept words becomes 0.25 s + 0.15 s = 0.4 s,
   but only when that saves at least 0.3 s (a jump for less looks like a glitch). "um"/"uh" between two
   words are cut out with the pause (`cut_fillers`); "aa" ("maja aa raha hai") is a word, and only a drawn-out "aaa"
   (0.5 s and more, EK-019) a sound; "matlab", "toh", "like" are real words and never
   dropped by the code. Never across a laugh, never in a `keep_pauses` range. A pause cut that would
   leave a piece shorter than 0.7 s is given up (it would flicker).
5. Pieces never cross the join of two files.
6. **Frames:** every edge is snapped to its file's frame grid, so picture and sound of a piece share the
   same in and out frames (Resolve keeps them linked). Rounding never moves an edge into a kept word.
7. **Fades:** every join gets a short sound fade (a few ms at a plain cut, 30-80 ms where the room
   sound changes, from ClipKaro's `join_fade`), always inside the quiet, never over a word.
8. **Markers:** each removal gets a red marker at its join in the clean timeline (yellow if unsure);
   each unsure "keep" gets a yellow marker. Two markers never share a frame (Resolve keeps one marker
   per frame).
9. **Numbers:** every removal, also restored ones, is numbered in time order, so the numbers stay put
   after a `keep`.

Writes `timeline.json`, `removals.json` and `review.md`.

### 3.6 `render`: clean.mp4 (code)
- Same picture size and frame rate as the recording; H.264 (the NVIDIA encoder when a test encode
  works, else libx264) and AAC sound, **-14 LUFS** with a limiter, true peak under -1.2 dB after
  encoding (ClipKaro's mix chain: high-pass, gentle compressor, loudness, limiter; re-encoded up to 3
  times if the AAC encoder pushes a peak over).
- **Memory stays small for any length:** the picture is made in chunks (at most 150 s of a file or 60
  pieces), each one ffmpeg run that picks the kept frames by number (frame-exact); the chunks are
  joined without re-encoding. The sound is cut to the sample in Python, faded, written once, then
  evened and limited.
- **Jump zoom** (`"jump_zoom": true`, your choice): every other piece is 8 % closer, centred a little
  above the middle (faces sit in the upper half). Only in clean.mp4; the Resolve timeline gets plain
  cuts.
- Always from your original files, never from the edit copies.
- `--size 1080` makes a smaller preview of a 4K recording.

Measured: 2:26 of 720p in 23 s (NVIDIA encoder).

### 3.7 `export`: DaVinci Resolve (code)
- **timeline.otio** (OpenTimelineIO): V1 picture and A1 sound with the same in/out frames; the timeline
  starts at 00:00:00:00 so times match clean.mp4; markers on the timeline ruler with colour (RED,
  YELLOW, BLUE, PURPLE) and the note in both the marker comment and `Resolve_OTIO.Note` (the field
  Resolve reads). Media paths as `file:///` addresses with spaces and Hindi letters %-encoded (the
  form tested to work in Resolve 21.1); `EDITKARO_OTIO_PATHS=plain` writes plain paths instead.
- **timeline.xml** (Final Cut Pro 7 XML): written by EditKaro itself, with the picture size, the sound
  format, picture and sound linked, and markers with notes. *Changed from the first plan:* the
  ready-made writer (otio-fcp-adapter) left those out, so it is not used.
- **removed.otio**: every removed piece in time order, 1 s apart, each with a red marker "#N".
- **Edit copies** (`"resolve_copies": "auto"`: on for Linux, off on Windows/macOS; always for VFR or
  mixed frame rates): DNxHR or ProRes picture in .mov, PCM 48 kHz sound, constant frame rate, at the
  timeline's frame rate. Six formats (`dnxhr_lb`, `dnxhr_sq` (yours), `dnxhr_hq`, `prores_proxy`,
  `prores_lt`, `prores_422`).
  - They are **made only when asked** (`--make-copies`): `export` first shows the size, measured by
    encoding 4 s of your own video, and the free disk space. `--estimate` shows all six formats.
  - `--used-only`: only the kept parts plus 2 s around each. The timeline then maps every time into the
    shorter copy (`edit_copy_map`). After a `keep` brings back something outside it, the copy is made
    again. removed.otio then points at the originals.
  - Measured: DNxHR SQ of 2:38 of 720p30: 1.29 GB (about 29 GB an hour), made in 7 s.

### 3.8 `review.md` (code)
- The top: raw length → clean length (% shorter), the number of removals and of shortened pauses
  (and the time saved), a table by kind.
- Claude's notes.
- **Unsure first**, then every removal: number, kind, raw time (and part), clean-video time, length,
  the words, the reason ("said only once, removed because: ..." when that applies), and "To restore:
  `python run.py keep <project> N` (or tell Claude "keep #N")".
- **Please check by watching:** the 3-5 riskiest cuts (unsure first, then words least clearly said
  again, then the longest).

### 3.9 `qa` (code)
Writes `qa.txt` (FAIL / check / ok); exit status 1 on any FAIL.
- no cut 0.12 s or more inside a kept word;
- no click at a join (a jump in the sound 12x bigger than the usual step around it, and at least 0.08);
- picture and sound the same length, and clean.mp4 within a frame of the timeline;
- loudness within 3 dB of -14 LUFS (check at 1.5 dB), true peak under -1 dBTP;
- no black stretch of 0.3 s or more;
- timeline.otio reads back, its length equals clean.mp4 (±1 frame); timeline.xml parses with the right
  number of clips;
- markers = removals + unsure decisions (in timeline.json and in timeline.otio);
- every file the timeline points at exists;
- clean.mp4 and the Resolve files are not older than the cut they came from;
- check: a removal over 60 s, pieces under 0.3 s.

### 3.10 Your changes
`keep <project> 4,12` (restore), `remove <project> 31.2-33.0` (by hand; `--part 2` for a time inside
part 2; `1:31.2-1:33` works too), `remove <project> 4` (take a restored #4 out again). Then `cut`,
`render`, `export`, `qa` again. See [usage.md](usage.md).

## 4. What Claude decides and what code does
| Claude | Code |
|---|---|
| Which take of each retake stays, and why | Writing down the words with times; the sound events |
| Whether a stumble is worth a cut | Finding every candidate problem, with facts (complete? louder? cue?) |
| Whether a cue or a line is "talking to himself" (with `said_once_ok`) | The "said once" protection, and every other check of cut.json |
| Setup chatter at the start and end | Dead air at the ends, long pauses, um/uh |
| Which pauses are dramatic (keep_pauses) | Snapping to words and frames, fades, markers, numbers |
| A note for you, if something matters | Rendering, the Resolve files, edit copies, the quality check |

## 5. Libraries
| Library | Version used | Licence | For |
|---|---|---|---|
| faster-whisper | 1.2.1 (CTranslate2 4.9.0) | MIT | speech to text with word times |
| onnxruntime | 1.32.0 | MIT | YAMNet sound events, the voice detector |
| soundfile, numpy | 0.14, 2.5 | BSD | sound files |
| opentimelineio | 0.18.1 | Apache 2.0 | timeline.otio, removed.otio |
| rapidfuzz | 3.14.6 | MIT | installed for later phases; the retake finder uses Python's difflib matching on sound keys (in-order matching was what mattered) |
| yt-dlp | 2026.10.26 | Unlicense | testing with public videos only |
| ffmpeg (system) | 7.1 here | LGPL/GPL | everything with picture and sound |
Why each was chosen: [research.md](research.md).

## 6. Risks
| Risk | What EditKaro does |
|---|---|
| A real line removed by mistake | the "said once" check; unsure = keep + yellow marker; review.md lists every removal with a one-word way back |
| Whisper tidies away a stutter or a false start | retakes are found from whole sentences said again, which survive tidying; the verbatim option can be measured on your footage |
| A deliberate repeat taken for a retake (emphasis, a quote, a pattern) | the start rule and "goes further" rule; the hint "maybe said twice on purpose?"; Claude keeps when unsure |
| Resolve drifts out of sync on phone video | VFR is detected and gets constant-frame-rate copies |
| Resolve on Linux can't open your files | edit copies; the size is shown first |
| Resolve shows clips offline | file:/// paths (tested form); plain-path fallback; timeline.xml as a second way in |
| Disk space (copies are tens of GB) | size and free space shown before; kept-parts-only option |
| The laptop runs out of memory | every heavy step streams or works in chunks; one heavy job at a time |
| Several files in the wrong order | you say the order; `ingest --force` redoes it (old results kept aside) |

## 7. Claude usage
About **20-35k tokens per hour of footage** (estimate; to be measured on your first video): takes.txt
is about 100 tokens per group (the voice sample: 2 groups, 600 tokens with the header), plus the skill
and rules (~5k), cut.json (~40 tokens per decision) and command outputs. Long footage: helper agents
each read one part, in parallel. Claude never reads the raw transcript unless a group needs more context.

## 8. Time (on your laptop, per hour of 1080p footage; estimates from the measurements above)
| Step | Time |
|---|---|
| ingest + transcribe (GPU) | about 15-20 min (CPU: 1-2 hours) |
| takes, cut | seconds |
| Claude's decisions | a few minutes |
| render | about 10-20 min |
| export edit copies (DNxHR SQ) | about 5-10 min, about 52 GB (25 fps) |
| qa | about 3-5 min |

## 9. Tests (`python run.py test`, `--full`)
Fast (no speech model, no internet): sound keys across scripts; retakes in English, Roman Hinglish
(spelt differently) and mixed Devanagari/Roman; three takes in one group; a passage retake with its
chatter; unrelated lines not taken; false starts; a finished sentence and a quoted phrase not taken
as restarts; stutters; Hindi doubles not taken; a cut-off word; phrase and one-word cues; a clap in a
pause; the cue file; the "said once" check (refuses, then accepts with a reason); undecided groups;
keep-and-remove contradictions; pause shortening (air kept, never inside a word), tiny savings left,
fillers, keep_pauses and laughter, slivers; removals snapped to words; frame snapping (25 and 29.97
fps), rounding never into a word, clean-time mapping; parts (the join, source times, words' parts);
keep/remove; long footage split into parts and merged; the OTIO round trip (clips, times, markers,
colours, notes, %-encoded paths); FCP 7 XML validity (Hindi and "&" in a file name); VFR detection on a
made-up variable-rate file; the click detector; kept-parts-only edit copies showing the same frames.
Full: a 16 s drawn video with a hand-written retake and a long pause, through ingest, takes, cut,
render, export and qa, the length checked to ±1 frame, then `keep` and the numbers staying put.

## 10. Done when
- [x] every test passes;
- [x] the docs are written;
- [x] everything is committed locally;
- [ ] your Ramayana footage went through ingest → takes → decisions → cut → render → export → qa;
- [ ] you checked by hand: importing into Resolve on Fedora, the unsure cuts, the edit-copy quality.
