# Phase 5: the review studio and learning

> **Status: built (0.5.0, 24 Nov 2026), tried on a public conversation through the real server.** Differences from the
> plan below:
> - Your B-roll choices go to `broll/owner-picks.json` (laid over the judges' answers), so a new `broll --place` keeps
>   them; an item you remove is marked `removed_by_you` in `plan.json`. A wish becomes a plan item `W1`, `W2` ... (a
>   purple marker) and waits in `for-claude.json` for its search.
> - Each punch-in on the timeline records which `polish.json` zoom it came from (`beat`), so the studio lists them as
>   Z1, Z2 ...
> - A failed step (say `cut --check` after a take swap that loses your only complete line) takes your change back by
>   itself: the files as before, built again; the page says why.
> - Corrections remember which apply they came from; an undone apply's corrections are marked "(undone)" for Claude.
> - The planners get only active rules (retired ones left out); `studio --rules --add / --retire` change `rules.md`.
> - Library versions (24 Nov 2026): Starlette 1.10.0, uvicorn 0.54.0, httpx 0.28.1 (tests), all BSD-3-Clause, the same
>   PostKaro uses.
> - Not built yet: YouTube retention (waits for PostKaro's read-back), dragging B-roll edges on the strip (trim by
>   numbers), keeping a pause from the page.
>
> Below: the plan as written on 2026-11-17.

- **Command:** `python run.py studio <project>`
- **Build time:** about 1 week
- **Helper agent:** none new. The studio itself never calls Claude; Claude reads your corrections in
  your normal Claude Code session (section 3.5).
- Editing words (marker, take, B-roll, render ...) are explained in `glossary.md`.

---

## 1. The goal in plain words

Until Phase 5, you check EditKaro's work by reading `review.md`, watching the preview, and telling
Claude what to change ("keep #12"), or by fixing things in Resolve. That works, but it is slow, and
EditKaro doesn't learn from it.

Phase 5 adds a **review page on your own laptop** (it opens in your browser, and nothing goes on the
internet):

- **See every decision** EditKaro made, in one list and on a timeline strip with thumbnails: every
  removal, every B-roll, every GIF slot, every sound effect, zoom and text pop-up.
- **For each one:** play it, then **approve** it, **swap** it (the next take, the next candidate clip,
  another sound) or **remove** it.
- **Apply:** your changes are written into EditKaro's files (`cut.json`, `plan.json`, `polish.json`) and
  the video is re-rendered. Undo is one click.
- **Learn:** every correction is saved. Claude turns patterns in your corrections into **rules**, in
  plain words, in `rules.md` (for example "no memes during serious story parts"). You approve each
  rule. The next video follows them.
- **Measure:** blind A/B tests (you watch two versions without knowing which is which, and pick the
  better one), and later your real YouTube audience retention, read back through PostKaro.
- **Shorts:** when the long video is finished, hand it to ClipKaro to make shorts. This is where your
  two tools meet.

The studio comes before Resolve: use it to get EditKaro's draft right, then finish in Resolve.

---

## 2. Inputs and outputs

### 2.1 Inputs

| Input | Where it comes from |
|---|---|
| The project's decisions | `cut.json`, `takes.json` (Phase 1); `plan.json`, `finds.json`, `picks.json` (Phase 3); `polish.json` (Phase 4) |
| The timeline and reports | `timeline.json`, `review.md`, `todo.md`, `style-check.txt` |
| The preview | `preview.mp4` (or `clean.mp4` if only Phase 1 has run) |
| Your rules | `rules.md` in the EditKaro folder |
| For A/B tests | two versions, made by the studio from two settings |
| Later: retention | `retention.json`, written from PostKaro's read-back (section 3.7) |

The studio works with whatever phases have run: after Phase 1 it shows only removals; after Phase 4 it
shows everything.

### 2.2 Outputs

```
EditKaro/
  rules.md                  the rules learned from you (plain words; you can edit it)
output/<project>/
  studio/
    proxy.mp4 or proxy.webm a small copy of the preview (540p) that plays smoothly in your browser
    strip-001.jpg ...       thumbnail strips, one picture every 2 s
    strip.json              which thumbnail is where
    changes.json            your changes, waiting to be applied (the apply format, section 2.4)
    history/<time>/         the files as they were before each apply (for undo)
    corrections.jsonl       every change you ever made here, with its context (for learning)
    for-claude.json         work that needs Claude (new B-roll wishes, "another idea", rule proposals)
  abtest/<name>/abtest.json and the excerpts
  retention.json            (later) from PostKaro
  shorts-hints.md           the strongest moments, for ClipKaro
```

`rules.md` stays on this computer (2.0.0: it is in `.gitignore`, like your `CLAUDE.local.md`; moving to a new
computer, copy it too); everything in `output/` stays out of git, as always.

### 2.3 Timeline tracks and markers

The studio never writes tracks itself. **Apply** changes the decision files and then re-runs the
steps that build the tracks (`cut` for V1/A1, `find --place` for V2, `polish --build` for V3/A2/A3), so
every track stays consistent. The markers change with them:

| Your action | What happens to markers |
|---|---|
| Approve an unsure item | its yellow marker is removed |
| Restore a removal | its red marker is removed; the line is back on V1/A1 |
| Remove a stretch by hand | a new red marker ("removed by you") |
| Remove a B-roll | the clip leaves V2 (no marker: your face stays on purpose) |
| Fill or drop a GIF slot | its blue marker is removed |
| Swap a weak B-roll to a candidate you like | its purple marker is removed; the clip goes on V2 |

### 2.4 The apply format: `studio/changes.json`

```json
{
  "version": 1,
  "project": "ramayana-review",
  "made": "2026-12-20T18:04:11",
  "base": {"cut": "sha1:4f2a...", "plan": "sha1:9c1e...", "picks": "sha1:07bd...", "polish": "sha1:e3d0..."},
  "changes": [
    {"id": "c1", "kind": "removal", "target": "#12", "action": "restore", "note": "this line was needed"},
    {"id": "c2", "kind": "take", "target": "G7", "action": "swap", "to": "A", "note": "A had more energy"},
    {"id": "c3", "kind": "removal", "target": "new", "action": "remove", "range": [812.40, 815.00],
     "note": "I said the wrong name here"},
    {"id": "c4", "kind": "broll", "target": "P12", "action": "swap", "to": "C3"},
    {"id": "c5", "kind": "broll", "target": "P20", "action": "trim", "in": 63.50, "out": 65.50},
    {"id": "c6", "kind": "broll", "target": "P15", "action": "remove", "note": "no memes in the story part"},
    {"id": "c7", "kind": "broll", "target": "new", "action": "wish", "at_line": "L171",
     "what": "the poster of the film I mention here", "note": "you missed this one"},
    {"id": "c8", "kind": "gif_slot", "target": "G3", "action": "approve"},
    {"id": "c9", "kind": "sfx", "target": "S08", "action": "swap", "to": "funny/boing-02.wav"},
    {"id": "c10", "kind": "sfx", "target": "S09", "action": "remove", "note": "too loud"},
    {"id": "c11", "kind": "text", "target": "T02", "action": "edit", "text": "3.5 / 5 stars"},
    {"id": "c12", "kind": "zoom", "target": "Z31", "action": "remove"},
    {"id": "c13", "kind": "music", "target": "section 3", "action": "swap", "to": "suspense"}
  ]
}
```

| Kind | Actions | What it changes |
|---|---|---|
| `removal` | `approve`, `restore` (like `keep N`), `remove` (a new stretch, like `remove a-b`) | `cut.json` |
| `take` | `approve`, `swap` (another take of the same group) | `cut.json` |
| `pause` | `keep` (a pause you want back) | `cut.json` → `keep_pauses` |
| `broll` | `approve`, `swap` (another candidate), `trim`, `remove`, `wish` (a new B-roll you want) | `picks.json`, `plan.json` |
| `gif_slot` | `approve`, `swap` (another emotion), `remove` | `plan.json` |
| `sfx`, `zoom`, `text`, `music`, `transition` | `approve`, `swap`, `edit` (text), `remove` | `polish.json` |

`approve` changes nothing in the edit; it is recorded because "this was right" is useful for learning
too. `base` holds a fingerprint of each file as the page loaded it, so a file changed meanwhile (for
example by Claude in another window) is noticed before anything is overwritten.

### 2.5 `studio/corrections.jsonl` (one line per change, kept forever)

One correction, shown here on three lines for reading (in the file it is a single line):

```json
{"when": "2026-12-20T18:05:02", "project": "ramayana-review", "kind": "broll", "action": "remove", "target": "P15",
 "had": {"type": "gif_slot", "what": "a laughing meme", "reason": "joke about the villain"},
 "context": {"line": "L160", "say": "aur jab Jatayu marta hai...", "section": "the story", "style": "movie-review"},
 "note": "no memes in the story part"}
```

### 2.6 `rules.md`

```markdown
# Rules EditKaro learned from you
Claude reads these before every decision. Edit freely: plain words are enough.

## Clean cut
- **R1** Keep "dekho" at the start of a line: it is your style, not a fumble.
  (2026-12-20, ramayana-review; seen 3 times)

## B-roll and GIFs
- **R2** No memes during serious story parts (a death, an emotional scene).
  (2026-12-20, ramayana-review; you removed 4 of 5 memes there)
- **R3** For the film you review, prefer the official trailer over song videos.
  (2026-12-20; you swapped 3 song clips for trailer clips)

## Polish
- **R4** No sound effects during the verdict. (2026-12-21; you said "always")

## Retired
- ~~R5 Always show the poster on the first mention~~ (retired 2027-01-10: you prefer a clip)
```

### 2.7 `abtest/<name>/abtest.json`

```json
{
  "name": "punch-ins",
  "made": "2027-01-05",
  "a": {"label": "punch-ins on", "settings": {"jump_zoom": true}},
  "b": {"label": "punch-ins off", "settings": {"jump_zoom": false}},
  "excerpts": [
    {"n": 1, "clean": [192.0, 260.0], "shown_as": {"1": "b", "2": "a"}, "choice": "2", "note": "feels more alive"},
    {"n": 2, "clean": [610.0, 671.0], "shown_as": {"1": "a", "2": "b"}, "choice": "1", "note": ""}
  ],
  "result": {"a": 2, "b": 0, "same": 0},
  "revealed": true
}
```

`shown_as` (which version was "1" and which "2") is hidden from the page until you have judged every
excerpt.

### 2.8 `retention.json` (later, from PostKaro)

```json
{
  "video_id": "<YouTube video id>",
  "project": "ramayana-review",
  "read": "2027-01-20",
  "duration": 1810.0,
  "columns": ["elapsed_ratio", "audience_watch_ratio", "relative_performance"],
  "points": [[0.00, 1.00, 0.62], [0.01, 0.91, 0.58], [0.02, 0.88, 0.57]]
}
```

The columns follow YouTube's audience-retention report (elapsed share of the video, the share of
viewers still watching, and how that compares with similar videos).

### 2.9 The page's small API (for the builder)

| Request | Does |
|---|---|
| `GET /` | the page |
| `GET /api/project` | name, lengths, which phases have run, pending changes |
| `GET /api/decisions` | every decision, from all the files, in one list |
| `GET /api/candidates/<item>` | the other candidates or takes for a swap |
| `POST /api/changes` | saves `changes.json` (not applied yet) |
| `POST /api/apply` | starts the apply job |
| `POST /api/undo` | restores the last history folder and re-runs the steps |
| `GET /api/job` | progress of the running job |
| `GET /media/<name>` | the proxy video (with Range support, for seeking) and thumbnail strips |

---

## 3. The steps

### 3.1 Commands

```
python run.py studio <project>                         # start the page on 127.0.0.1 and open your browser
python run.py studio <project> --port 8765             # a fixed port
python run.py studio <project> --abtest punch-ins --a jump_zoom=true --b jump_zoom=false
python run.py studio <project> --shorts                # the hand-off to ClipKaro (section 3.8)
python run.py studio --rules                           # show rules.md
```

The page stays open while you work. Stop it with Ctrl+C in the terminal (or the page's "Close" button).

### 3.2 What the page looks like

```
+--------------------------------------------------------------------------------+
| ramayana-review   raw 41:20 -> clean 30:10      12 changes waiting   [Apply]   |
|                                                                                |
|  +-------------------------------+   P12  5:12.6  B-roll, 3.0 s                |
|  |                               |   "Take the new Batman movie..."            |
|  |         video player          |   The Batman (2022): Batman in the rain     |
|  |                               |   why: named film                           |
|  +-------------------------------+   [Play] [Approve] [Swap] [Remove]  note: _ |
|                                                                                |
|  strip: [thumb][thumb][thumb][thumb][thumb][thumb][thumb][thumb][thumb] ...    |
|         red|  yellow|   ====B-roll====   blue|  purple|   * sfx  ^ zoom  T text  |
|                                                                                |
|  show: [unsure first] [removals] [B-roll] [GIF slots] [sounds] [zooms] [all]  |
|  #4  2:10.2  removal   "Ravan ne Sita ko uthaya aur... nahi"     approved      |
|  G7  3:12.4  take      kept B of 2                               ?             |
|  P12 5:12.6  B-roll    The Batman (2022): Batman in the rain     ?             |
+--------------------------------------------------------------------------------+
```

- **The strip** shows a thumbnail every 2 s, with coloured marks for every decision (the same colours
  as the Resolve markers). Click a mark to open its card; drag a B-roll's edges to trim it.
- **The list** starts with the unsure items (yellow), then purple and blue ones, then the rest, in time
  order. Filters show one kind at a time.
- **Keys:** Space plays, A approves, S swaps, R removes, J and K go to the previous and next decision.

### 3.3 Every decision, and what the buttons do

| Decision | Play shows | Approve | Swap | Remove |
|---|---|---|---|---|
| Removal (retake, fumble, dead air) | 2 s before the cut, the removed part, 2 s after | keeps it removed; clears a yellow marker | — | restores it (like `keep N`) |
| Take choice (a repeated line) | each take, one after the other | keeps the chosen take | uses another take of the same group | — |
| B-roll | the stretch with the B-roll | keeps it | the next candidate (C2, C3 ... from `finds.json`), or "ask Claude for another idea" | no B-roll here; your face stays |
| Weak or missing B-roll (purple) | the stretch, with the placeholder card | — | a weak candidate, if you like it | drops the wish |
| GIF slot (blue) | the stretch, with the card | keeps the slot | another emotion | no GIF here |
| Sound effect | 1 s before to 1 s after | keeps it | another file of the mood, or another mood | none here |
| Zoom | the beat | keeps it | — | no zoom here |
| Text pop-up | the pop-up | keeps it | — (edit the text in place) | none here |
| Music section | the section's start | keeps it | another track or mood | no music here |

You can also **add**: select a stretch on the strip and choose "remove this" (a new removal) or
"show something here" (a new B-roll wish, with a few words about what).

### 3.4 Apply: what happens

1. The page sends `changes.json`.
2. **Checks** (code): no file changed since the page loaded (else: "the files changed; reload first");
   every target exists; ranges are inside the recording; a new removal that would lose a line you said
   only once gets Phase 1's "said once" **warning**, and is applied only after you confirm (warn, never
   block).
3. **History:** the current `cut.json`, `plan.json`, `picks.json` and `polish.json` are copied into
   `studio/history/<time>/`.
4. **The changes** are written into the decision files. This is mechanical: no Claude is needed.
5. **Corrections:** one line per change goes into `corrections.jsonl`, with its context.
6. **Work for Claude** (new B-roll wishes, "ask Claude for another idea") is written to
   `for-claude.json`. Until Claude handles it, a new wish shows as a purple marker and placeholder.
7. **Re-build,** in the background, one heavy job at a time, only the steps that need it: `cut` (if
   `cut.json` changed) → `find --place` → `polish --build` → `render` → `export` → `qa`. The page shows
   progress.
8. **Fast preview first:** the re-render is a 540p preview, so you see the result in minutes. "Full
   render" makes the full-quality preview when you are done.
9. **Undo** restores the last history folder and re-builds.

Nothing you did in Resolve is seen by the studio. Use the studio first, then Resolve for the final
touches. (Reading a Resolve timeline back into EditKaro is a later idea, to research.)

### 3.5 Learning: from corrections to rules

1. **Everything is recorded:** each change, what EditKaro had decided and why, the words around it,
   the part of the video, and your note if you wrote one (`corrections.jsonl`).
2. **Claude reads the new corrections** when you next work with Claude ("I made changes in the
   studio", or at the end of a skill run). It reads a compact summary: one line per correction.
3. **Claude proposes rules,** in plain words, each with its evidence: "You removed 4 of 5 memes in
   serious story parts. Rule: no memes during serious story parts?"
4. **A rule needs a pattern or your word:** something seen at least 2-3 times, or a note where you say
   "always" or "never". A one-off fix is not a rule. (2.1.0: code counts the patterns across videos,
   `python run.py learn --rules`, and Claude puts each offer into words; see "Offers with a reach" below.)
5. **You decide:** approve, edit or reject each proposal (in chat, or in the studio's Rules panel,
   which shows the proposals waiting in `for-claude.json`).
6. **Approved rules go into `rules.md`,** with a number, the date, where they came from, and a scope
   (clean cut, B-roll and GIFs, polish; all videos or one niche).
7. **The skill reads `rules.md` before every decision step** (the take decisions, the B-roll plan, the
   polish plan), and decisions name the rule they followed ("reason: rule R2").
8. **Rules stay few and clear:** at most about 40; Claude merges similar ones and asks you when two
   rules disagree. A rule you no longer want is retired, not deleted, so it isn't proposed again.
9. **Is it working?** The page's header shows your changes per 10 minutes of video, for this video and
   the last few. It should fall over time.

**Lessons at every step (2.1.0, vision 011 phase 3).** The rules you said yes to no longer go to every helper whole. Each helper's input
file gets a short LESSONS part, chosen by code for this video and this helper's step: the take decider gets the cut rules, the
planner and the clip judge the B-roll rules, the researcher the search rules and a note about each person from earlier research,
polish the finishing rules, the critic the rules that fit plus a CHECK AGAIN line. A rule shows only when its reach fits (this
video, a person in it, this kind of video, every video), strongest fit first, then the mistake that happens most, then the newest;
at most 8 lines (about 400 tokens). CHECK AGAIN lists the 3 to 5 kinds of mistake that came up most in your last videos of this
kind (seen in at least 2), never what was fixed, so the critic still looks fresh. Setting `"lessons_to_helpers": false` gives the
old files.

**Offers with a reach (2.1.0, vision 011 phase 2).** The learning round (`studio <project> --corrections`, then
`learn --rules`) now ends with a short list of **rules to offer**, counted by code from every video's findings, not guessed.
- **When something is offered:** the same kind of mistake in 2 or more videos, or in 3 places of one video; the same kind
  at one person or film twice ("Hanuman: check who is in front"); or your own "always" / "every time" at once. One
  correction alone is kept and never offered. At most 5 offers a round; the rest wait.
- **Each offer shows:** the rule in a line (Claude words it with you), its **reach** (every video, this kind of video,
  this person or film, this video; always the narrowest that fits what was seen), the evidence (which videos and places) and
  what it would change.
- **Only your yes writes a rule** (`learn --rules --yes N --as "..."`); a no is remembered.
- **A rule is checked afterwards.** Each rule keeps how many videos it was given to and in how many its kind of mistake did
  not come back (held) or did (broke). When a later change of yours undoes what a rule did, that is a vote against it;
  after 2 votes, or when it broke 2 of 3 times, the round offers to change, narrow or retire it. A retired rule stays
  listed with why. `learn --rules` shows all of it.
- When rules disagree, the first wins: what you said for this video, your preferences (`CLAUDE.local.md`), this video's
  rules, rules for a person or film, rules for this kind of video, rules for every video, the playbook.
- The test video's findings count only after `learn --release-test`.

**What your answers do for each clip (2.1.0, vision 010 phase 4).** Each clip's story is kept in the B-roll library:
what you answered about it on the storyboard (nothing = approved; "swap it" = replaced; "remove it" = removed; "make it full
screen" = a change asked for), the critic's flags, and what you changed in Resolve (`learn`). `python run.py library --history
<video>` shows it clip by clip. The same change 3 or more times in videos of one kind becomes a hint for the planner and the
judge ("you replaced 3 grim Ravan clips"), never a rule: a rule still needs your yes here, as before.

### 3.6 Blind A/B tests (as ClipKaro did)

- **What to compare:** two settings (punch-ins on or off; more or fewer memes; one channel's style or
  another's), or EditKaro's edit against your own hand edit of the same footage.
- **How:**
  1. `studio <project> --abtest <name> --a ... --b ...` renders both versions of about 5 excerpts of
     45-90 s, chosen where the two versions differ most (fast 540p).
  2. The page shows each pair as "1" and "2", in a random order that is saved but hidden.
  3. You watch both and choose: 1 is better, 2 is better, or the same, with an optional note.
  4. After the last pair, the page reveals which was which and the score ("punch-ins on won 4 of 5").
- **Honest numbers:** 5 excerpts is a small test. The result is a hint; repeat it on another video
  before changing a default. Changing a default is a behaviour change, so Claude asks you first
  (rule 11.2 in `CLAUDE.md`).

### 3.7 YouTube retention (later, through PostKaro)

- **What it is:** YouTube's audience-retention curve: for each moment of your video, the share of
  viewers still watching. YouTube's Analytics API offers it per video (by elapsed share of the video:
  the audience watch ratio and the relative retention performance).
- **Where it comes from:** PostKaro already has your YouTube login. When PostKaro can read retention
  back (not built yet), it writes `retention.json` (section 2.8) into the project.
- **What the studio does with it:** draws the curve under the strip, and marks sharp drops. Claude
  reads the drops together with the decisions around them (compact text) and may propose rules
  ("viewers leave during face stretches over 20 s").
- **Careful:** retention depends on many things (the topic, the title, the thumbnail). A drop at a
  moment is a hint, never proof; patterns need several videos.
- **Times:** the curve matches EditKaro's timeline only if your final video follows it. If you changed
  a lot in Resolve, matching by the final video's words is a later option.

### 3.8 Hand-off to ClipKaro for shorts

1. When the long video is final, `studio <project> --shorts` (or the page's "Make shorts" button)
   asks which file to use: your final render from Resolve (preferred: it has your Resolve changes), or
   EditKaro's preview.
2. It writes `shorts-hints.md`: the strongest moments EditKaro knows of (your punchlines, reveals, the
   verdict, moments around famous films), with times in that file.
3. It prints the exact command to run in your ClipKaro folder, quoted correctly for your system:
   `python run.py fetch "<final video>"`, or what to tell Claude there ("make shorts from <file>; the
   hints are in <shorts-hints.md>").
4. The two tools stay separate: only files and commands pass between them, never code.

### 3.9 The page's safety (copied from PostKaro)

- It listens on **127.0.0.1 only**: other devices on your Wi-Fi can't reach it.
- It checks the Host header (127.0.0.1 or localhost with the right port), which blocks a trick where a
  website pretends to be local.
- A **key** is created at start: the link carries it once, then a cookie that other websites can't send
  (SameSite=Strict). Every change also needs the key in a header, and no foreign Origin.
- The page sends **ids**, never file paths; the server decides which files to touch.
- No internet: the page loads nothing from outside (no web fonts or scripts from other sites).

---

## 4. What Claude decides and what code does

| Claude decides (judgment) | Code does (mechanics) |
|---|---|
| Which patterns in your corrections deserve a rule, and how to word it | The page, the player, the strip, the decision list, the keys |
| When two rules disagree, the question to ask you | Writes every change into the right file; the "said once" warning |
| New B-roll wishes and "another idea" (as Phase 3's planner and judge) | History, undo, the background job that re-builds, one at a time |
| Which retention drops are worth a rule (later) | Records every correction with its context |
| The strongest moments for `shorts-hints.md` | A/B excerpts, random order, the hidden key, the score |
| | Reads `retention.json`; draws the curve; prints the ClipKaro command |

**You** decide every rule, every A/B conclusion, and every change of a default.

---

## 5. Libraries (to research first)

Versions are confirmed when the phase is built, and recorded in `docs/research.md` with the date. The
studio is light: no AI model, a few MB of Python, so it fits **14 GB RAM** easily and needs **no GPU**.
Check that each part works on **Windows, macOS and Linux** with Python 3.10-3.14.

| Library or tool | Used for | What to check |
|---|---|---|
| Starlette | the local web server | BSD-3-Clause licence. PostKaro requires 0.49.1 or newer (it fixes CVE-2025-62727, a bug in Range header parsing); start from the same. Range support in `FileResponse` (needed to jump around in the video) was added in 0.39.0 |
| uvicorn | runs the server | BSD-3-Clause; a plain install without extras, as PostKaro does |
| httpx | tests only (Starlette's test client) | BSD-3-Clause |
| The page itself | plain HTML, CSS and JavaScript | no front-end framework and nothing loaded from the internet; PostKaro's `web/` look (fonts, colours) as the starting point |
| ffmpeg (already required) | the browser proxy and thumbnail strips | which proxy format your browser plays: Fedora's Firefox may not play H.264 MP4 without extra codecs, so the page asks the browser and the proxy is made as H.264 MP4 or VP9 WebM accordingly; test on Fedora Firefox, Chrome, and Windows Edge |
| JSON files | all storage | no database needed |

---

## 6. Risks

| Risk | What could go wrong | What we do |
|---|---|---|
| Files out of step | Claude or another window changes `plan.json` while the page is open | fingerprints in `base`; apply refuses and asks you to reload |
| Slow apply | a full re-render after every small change | only the needed steps; a fast 540p preview first; one job at a time |
| The video won't play | the browser lacks a codec (Fedora Firefox and H.264) | the browser is asked; the proxy is made in a format it plays |
| Wrong rules | one odd correction becomes a rule | a pattern (2-3 times) or your explicit "always"; you approve every rule; retire easily |
| Too many rules | `rules.md` grows and costs Claude usage on every step | about 40 at most; merging; retiring |
| Small A/B tests | 5 excerpts can mislead | results shown as hints; repeat before changing a default; ask first |
| Retention noise | a drop has other causes | hints only; several videos; you decide |
| Resolve changes unseen | the studio doesn't know what you changed in Resolve | studio first, Resolve last; reading Resolve timelines back is a later idea |
| Safety | another program or website talks to the page | PostKaro's protections: 127.0.0.1, Host check, key, no foreign Origin |

---

## 7. Claude usage

The studio itself uses **no Claude at all**: playing, approving, swapping, removing, applying,
re-rendering and A/B tests are all code. Claude is used only for:

| Work | Tokens (rough) |
|---|---|
| Turning a review session's corrections into rule proposals (one line per correction, plus `rules.md`) | ~5,000-15,000 per session |
| `rules.md` read before each decision step of later videos (kept to about 40 rules) | ~2,000-3,000 per step, about 3 steps per video |
| A new B-roll wish or "another idea" (Phase 3's planner and judge, for that item only) | ~1,000-3,000 per item |
| Reading retention drops with the decisions around them (later) | ~5,000 per video |
| `shorts-hints.md` | ~3,000-5,000 per video |

So the cost follows how much you correct, not the length of the footage: a typical review session is
**about 10,000-30,000 tokens**, and it should shrink as the rules do their work.

How it is kept low: compact one-line corrections; the studio never sends video or pictures to Claude;
rules are short and few; Claude-dependent work is queued in `for-claude.json` and done in one go.

---

## 8. Time estimate

**Building it: about 1 week (6-7 working days).**

| Part | Days |
|---|---|
| The server and its safety (copied from PostKaro) | 0.5 |
| Browser proxy and thumbnail strips | 0.5 |
| The page: player, strip, decision list, cards, keys | 2 |
| Apply: checks, history, undo, the re-build job | 1 |
| Learning: corrections, proposals, `rules.md`, the skill reading the rules | 1 |
| Blind A/B tests | 0.5 |
| The ClipKaro hand-off | 0.25 |
| Tests and docs | 1 |

Retention is added later, in about a day, once PostKaro can read it back.

---

## 9. Tests

All tests run without internet and without the speech model, using Starlette's test client.

- **Safety:** the server listens on 127.0.0.1 only; a wrong Host is refused; no key gives 403; a
  foreign Origin is refused (as PostKaro's tests do).
- **Video seeking:** a Range request on the proxy returns 206 with the right bytes.
- **The decision list:** matches the files exactly (every removal, take, B-roll, slot, sound, zoom,
  text, music section).
- **Apply, one test per kind and action:** each changes the right file in the right way (for example
  `restore #12` equals `keep 12`; `swap P12 C3` puts C3's times in `picks.json` and on V2).
- **Conflicts:** a file changed after the page loaded makes apply refuse with a clear message.
- **"Said once":** a new removal of a once-said line gives the warning; it is applied after you
  confirm.
- **History and undo:** undo restores the files exactly and re-builds.
- **Jobs:** a second apply waits for the first; never two heavy jobs at once.
- **Corrections:** one line per change, with its context.
- **Rules:** an approved proposal is added with its number and date; a retired rule keeps its place;
  the skill's rule reader reads the file back.
- **A/B:** the order is random and saved; the key is hidden until the end; the score is right.
- **Retention:** a made-up `retention.json` is read and placed on the strip at the right times.
- **Hand-off:** the ClipKaro command is printed with the right path, quoted for each system.
- **End-to-end (`test --full`):** the Phase 1 made-up project; in the test client, restore one removal
  and swap one decision; apply; the new preview is longer by the restored piece (±1 frame) and `qa`
  passes.

---

## 10. Done when

- You have reviewed your Ramayana video in the studio: every kind of decision shown and played;
  approve, swap and remove used; apply re-built it correctly; undo worked.
- One round of learning is done: Claude proposed rules from your corrections, you approved some,
  `rules.md` exists, and the next video's decisions name the rules they followed.
- One blind A/B test is done and its result written down.
- The hand-off to ClipKaro has been tried once.
- The page works in your browser on Fedora (and on Windows when you use it there); the safety tests
  pass.
- The `retention.json` format is agreed with PostKaro (building the read-back itself is not needed for
  "done").
- Every test passes; `usage.md`, `user-guide.md`, `roadmap.md` and `CHANGELOG.md` are updated; the work
  is committed locally.
