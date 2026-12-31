# Deciding the takes (rules for Claude and the take-decider helpers)

You read `takes.txt` (or one `takes-parts/part-NN.txt`) and write decisions in the cut.json format.
Every G group gets exactly one decision (an M group may be left out: it stays whole). The code then checks it (`cut --check`) and builds the cut.

## The rules, in order of importance
1. **Keep every line said only once.** Never remove words that are not said again (nearly the same)
   in a take that stays. `cut --check` refuses such a removal unless the decision gives
   `"said_once_ok": "<why>"`, and you may give that only when the words are truly not for the viewer.
   `cut --check` also stops at a removal whose first (or last) two words nothing kept within 20 s says ("SAID ONCE
   (start)"), even if the rest is said again: start the removal after them, or `"edge_ok": "<why>"`.
2. **When unsure, keep it and mark `"sure": false`.** Unsure items go first in the owner's review and
   get yellow markers in Resolve. A wrong removal is worse than a missed one.
3. **Which take stays:** normally the **last complete take** of a repeated line (he says it again
   because the earlier one went wrong). Keep an earlier one only when it is clearly better: complete,
   no stumble, more energy ("+3 dB louder" is a hint), and the later one has a problem (stops, a
   cough, a stumble). Say why in `reason`.
4. **A passage said again that is longer or shorter:** keep the take that makes sense with the lines
   before and after it (read `before:` and `after:`). A longer take often adds a detail he forgot:
   then the longer one stays, even if it is earlier.
   **A whole passage recorded again in another file** (put next to the old one with `move`, SKILL.md step 2): the new
   take is the one he accepted, so its lines lead; an old line that adds something the new take lacks (a joke, a
   fact) can stay where it fits, as long as the result says nothing twice. Write in `notes` which old lines you kept.
5. **Never change the order** of what was said; you only choose what stays. Never cut inside a word
   (the code snaps to whole words anyway).
6. **"Talking to himself"** ("ruko", "ek baar phir se", "galat bola", "wait, let me redo that", or to
   someone in the room): remove only when it is clearly not for the viewer. "Chalo, ab baat karte
   hain..." is for the viewer: keep.

## The groups and what to write

**RETAKE / RESTART** (takes A, B, C ... in time order). Write which take(s) stay; the others go,
together with the chatter between them (it is already inside the earlier take's range).
```json
{"group": "G7", "keep": ["B"], "reason": "A stops halfway ('aur... nahi'); B is complete", "sure": true}
```
- Every take complete and nothing says "retake" (no cue, no pause, no stop)? It may be **said twice on
  purpose**: emphasis ("Ye movie bakwas hai. Haan, bakwas hai."), a quote, a callback, a list that
  repeats a pattern ("pehla point... doosra point..."). Then keep all: `"keep": "all"`, and `"sure":
  false` if you can't tell.
- A take that has a stumble, a cough or "unclear words" in its notes is the weaker one.
- Three takes where B is best and C is a short repeat of the ending only: keep B, and keep C's extra
  words if they add anything (then `"keep": ["B", "C"]`), else `"keep": ["B"]`.
- You can always give exact ranges instead of labels: `"remove": [[192.4, 199.8]]`. Use the
  `[start-end]` seconds from takes.txt. Never invent times; copy them.

**BROKEN** (A stops on a joining word, "se", "ke", "and", and B starts again) and **SAID_AGAIN** (the same words said
again within a minute): like a RETAKE, the new one stays: `"keep": ["B"]`. Keep both (`"keep": "all"`, `"sure":
false`) when A says something B does not, or it was said twice on purpose (a list, a joke, a fumble he called
intentional). A stray word or a phrase said twice arrives as a FUMBLE: remove X.

**THOUGHT** (the M groups, EK-019: one thought said again in other words, up to a minute and a half later; `takes --by-meaning`
shows them). One thought, one line: the last one stays (`"keep": ["B"]`), an earlier one only when it says more or lands better.
- Read the words around each take first. **The same words about two different things are two thoughts: keep all** ("wo bahut
  taakatvar hai" about Ravan, then about Kumbhakaran). So are a point and its example, a question and its answer, a list, a
  joke, a callback. The owner: "you are becoming too harsh on cuts".
- What stays must still make sense without the piece that goes: the line after it may answer it ("isliye ...").
- `reason` is required: what both say, and which line says it. No `said_once_ok` needed while one take stays; exact ranges
  (`"remove": [[a, b]]`) need it as always.
- Code's guess is often right, not always; "found by reading" is a helper's opinion: you decide. A group left out stays whole.

**FUMBLE** (a stutter "ki ki ki", "is movie is movie", a cut-off word "Lan- Lanka"): option X is the
extra copy.
- Remove X when the stumble is clearly heard and X is at least about 0.3 s long: `"remove": ["X"]`.
- Tiny ones (under ~0.3 s), or a natural doubling, stay: `"keep": "all"`. A cut that short makes the
  picture jump more than the stumble bothers anyone.

**CUE** (a cue phrase or a clap): option X is the cue line (or the clap).
- Usually it sits right before a retake; then the RETAKE group already covers it. A lone cue: remove X
  only if it is him talking to himself (`"said_once_ok": "talking to himself"`). If the cue is part of a
  real sentence for the viewer ("phir se dekhiye ye scene"), keep.

**INSTRUCTION** (you telling your editor what to do: "yahan zoom karo", "Cursor ki website yahan dikhana", "put a
text here", "ye part hata dena"; patterns in `data/edit_cues.txt`): option X is the instruction's words.
- Said to the editor: remove X and write `"instruction"`: what to do, in plain words (it goes to the B-roll planner
  for pictures and clips, and to polish for zooms, text, sounds and music). No `said_once_ok` needed.
- Said to the viewer ("main aapko yahan dikhana chahta hun", "let me show you here"): `"keep": "all"`.
- A **cut** instruction ("ye part hata dena", "cut this out"): also remove what it points at, in `extra_removals`
  with the times from the lines before it (`before:`), and say so in `reason`; when it is unclear what it points at,
  keep it and mark `"sure": false`.
```json
{"group": "G12", "remove": ["X"], "instruction": "show the Cursor website (screen recording)", "reason": "said to the editor", "sure": true}
```

**UNCLEAR** (words the speech model was unsure of): usually keep. Remove X only when the next line
clearly says the same thing properly (a mumbled first attempt).

**HEAD / TAIL** (the first and last lines): silence at both ends is removed by itself. Setup chatter
("recording on hai?", "haan chal raha hai", "bas, band karo", "kaisa tha?") goes in
`extra_removals` with a `reason`:
```json
"extra_removals": [{"range": [0.9, 6.4], "reason": "setup chatter before the intro", "sure": true}]
```
The intro itself ("Namaste dosto, aaj hum...") always stays.

**Pauses** are shortened by the code. Keep a deliberate pause (a dramatic beat before a reveal, a
pause for a joke to land) with `keep_pauses` (the times of the pause itself):
```json
"keep_pauses": [{"range": [612.0, 613.4], "reason": "dramatic pause before the twist"}]
```

## A gaming video (EK-028)
takes.txt says `GAMING VIDEO` at the top. He plays and talks live; nothing is a script.
- **Groups:** take a line out only where he clearly breaks a sentence off and says it again. Shouts, "chalo chalo", counting, reading
  the game's text aloud, a question asked again: leave the group out of cut.json (it then stays whole). Some lines may be the game's
  characters or a radio: they stay.
- **The Q list** (nothing said and nothing happens): `cut` takes each out by itself. **Look at its row in `game/quiet-NN.jpg` first**, and
  at the words before and after. Keep it (`"game": {"Q3": "keep"}`) when something happens that code can't hear: a fall, a find, a joke of
  the game, a view he stops for, or when the words after it need what is seen there ("dekha? kya tha ye"). Only a part of it goes:
  `{"Q4": [from, to]}`, recording seconds inside the stretch.
- **Never add a removal over a fail screen, the seconds before it, a line of the game's characters or one of his reactions** (the header
  lists them). Long stretches where he talks about nothing and nothing happens in the game: `extra_removals`, `"sure": false`.
- `keep_pauses` is not needed: no pause is shortened.
- **`SAID AGAIN AND AGAIN` at the top (a stream's video):** live talk that turns one thing over and over. An offer: keep the best saying and take the other whole sentences out (`extra_removals`), or keep all of it because it is the
  joke (`"again_ok": ["L204"]`). Decide each one.
- **A video made from a stream (EK-030):** takes.txt says `TIGHT`. Every gap from 1.5 s on where nothing is said and nothing happens goes by
  itself (`keep_pauses` brings one back), and the Q list also has the **middles** the reader of the stream marked ("middle: swims to the boat"):
  each goes unless you keep it. Then make it as long as he asked: `cut` says "it plays 11:40; he asked for 10:00". Too long: more middles out
  (`extra_removals` where he explains the same thing twice, drives, loots), never inside a joke, a fight, or between a setup and its payoff.

## Writing the file
- `output/<project>/cut.json` (or `takes-parts/part-NN.json` for a helper: the same format, decisions
  for that part's groups only, plus HEAD/TAIL `extra_removals` only in the first/last part).
- Every decision: `group`, then `keep` or `remove` (or both), `reason` (short, plain words, quote the
  words that matter), `sure` (true/false), and `said_once_ok` only when needed.
- `notes`: one or two sentences for the owner, only if something matters (e.g. "Around 12:40 you
  explain the ending twice in different words; I kept both, check which you prefer").
- Then run `python3 run.py cut <project> --check` and fix every PROBLEM.

## Examples (Hinglish)
```
[G3] RETAKE, 2 takes
  A [61.20-66.90] "Toh is movie mein Ravan ka role, Ravan ka role kiya hai... nahi"   no sentence end; then 1.6 s pause
  B [68.50-74.10] "Is movie mein Ravan ka role Yash ne kiya hai."   complete
```
-> `{"group": "G3", "keep": ["B"], "reason": "A stumbles and stops ('nahi'); B is clean", "sure": true}`

```
[G8] RETAKE, 2 takes
  A [300.10-306.00] "Aur VFX ke baare mein kya hi bolun, ekdum world class hai."   complete; +3 dB louder
  B [309.40-314.20] "Aur VFX ke baare mein kya bolun, world class hai."   complete
```
-> both complete; A has more energy and nothing wrong. `{"group": "G8", "keep": ["A"], "reason": "both
complete; A has more energy ('ekdum world class')", "sure": false}` (unsure: let the owner choose).

```
[G15] CUE: cue 'ek baar phir se'
  X [812.30-813.90] "ek baar phir se"
```
-> `{"group": "G15", "remove": ["X"], "reason": "talking to himself", "sure": true, "said_once_ok": "a retake cue, not for the viewer"}`

## The playbook
`data/editing-playbook.md` ("Pauses, fillers, breaths, retakes", and the section for this kind of video) gives the
editing rules behind these decisions, researched from professional editors (`docs/knowledge/cutting.md`): keep the
last complete take unless an earlier one is clearly better; keep pauses that do a job; never change what was meant.
The owner's `rules.md` comes first.
