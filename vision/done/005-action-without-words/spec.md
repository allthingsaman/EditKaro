# Spec 005: An action without words stays

Read [task.md](task.md) first. This spec is a plan, not a contract: a better way found while building wins (write it
under "Changes while building").

## What we know

### Research
- **Seeing that the picture changed** is a solved problem, and EditKaro already has two tools for it:
  - **PySceneDetect** (`editkaro/shots.py`, the adaptive detector) finds cuts and big changes.
  - **The 1.6.0 gestures pass** (`editkaro/gestures.py`) writes his face and hands 5-10 times a second
    (face-hands.json): when the face leaves the frame, or the hands move a lot, while he says nothing, that is an
    action.
- ffmpeg's `scdet` filter (scene change score per frame) is a third option. It needs no Python model and reads only
  the pause's seconds.
- **Choose the cheapest that works:** the face data when `read` has run (no new pass), else `scdet` on just the
  pauses longer than 1.5 s (seconds of work).

### The code today
- `editkaro/takes.py`:
  - `pause_info` (~737) and `head_tail_info` (~727) measure pauses and the head and tail;
  - `after_goodbye` (~350) finds what comes after the goodbye.
  - A long pause is shortened, and the tail after the last words is trimmed, whatever happens in the picture.
- `cut.json` `keep_pauses` (a list of [start, end] in raw seconds) keeps a pause whole. He used it for the walk-out.

### The evidence (local)
`output/fresh-test/cut.json` `keep_pauses` [671.845, 674.5], the end walk-out. Check in the transcript whether words
follow it, to see which of the two cases in the task it is.

## The plan
1. **Measure the picture in long pauses.**
   - For every pause of 1.5 s or more, and the tail after the last words, score how much the picture changes:
     - face-hands.json when it exists: the face lost or found, or the hands moving by more than a threshold;
     - else ffmpeg `scdet` on that stretch only (`-ss`/`-t`, a low resolution).
   - Keep the score in `takes.json` (time, score, why).
2. **List it.**
   - A pause with a big change is an `ACTION` entry in takes.txt, with a small picture (a strip of 3 frames, like the
     reader's sheets, in `takes-actions/`).
   - The decider's note: "you walk out of the frame: keep?"
3. **Keep it by default** when it is the video's end, or when more words follow it after the goodbye. Write it into
   cut.json `keep_pauses`, so the owner sees it and can remove it.
4. **The switch.** settings `"keep_action": true`. False: as before.
5. **The decider and the skill.** One short line on ACTION in `.claude/agents/editkaro-take-decider.md` and the
   edit-video skill.

## Tests
- **Unit tests:**
  - a fake face-hands track where the face leaves during a pause gives an ACTION;
  - a still pause gives none;
  - the end action lands in keep_pauses;
  - `"keep_action": false` changes nothing.
- **On a copy of fresh-test** (the transcript, `project.json`, `sounds.json`, the read files; it needs the raw video
  for `scdet`, read in place, never copied):
  - `takes` lists the walk-out near raw 671.8 as an ACTION.
  - Count the other ACTION entries (false alarms) and report them.

## Docs to update
- The takes list's doc.
- `docs/usage.md` (the setting).
- The edit-video skill.
- The take decider.
- CHANGELOG.md.

## Cost and risk
- **Time:** about 1.5-2 hours.
- **The `scdet` pass:** seconds for a 10-minute video (only the pauses).
- **Risk:** a room where something moves behind him (a fan, a pet) looks like an action. Prefer the face data, and
  report the count of ACTION entries.

## Changes while building
- **Pictures, not face data.** The face and hands track (`read`) runs after the cut and only covers the kept stretches,
  so it cannot see a silence that is about to be trimmed. `takes` looks at the pauses itself: ffmpeg, 2 tiny grey
  pictures a second, only in pauses of 2 s or more (1.5 s was mostly nods) and after the last word. No `scdet`, no
  model: the share of the picture that changed a lot since the pause began.
- **The line is a third of the picture.** 4 % found 35 of the 37 long pauses (he moves while he thinks). The real
  actions scored 55-80 %, the loudest other pause 24 %. A closer or wider framing may need another number
  (`CHANGED` in `editkaro/actions.py`).
- **Only the action stays, not the silence.** A silence is a stretch with movements in it. The action lasts while the
  picture moves (a stillness of 1.5 s ends it); two moves in one silence are two ACTIONs, and only the first is kept by
  itself (what follows in a long silence is often the camera). The rest of the pause is still shortened, before and
  after the action (`pause_cuts(..., around=)`); `keep_pauses` still keeps a whole pause, as before.
- **Kept by default in `cut`, not in cut.json.** `cut` adds the kept actions of takes.json by itself; the decider need
  not write anything. `"trim_actions": ["A1"]` (or `true`) in cut.json undoes one. The tail dead air also stops at a kept
  action (`head_tail(keep=)`).
- **In takes.txt** an ACTION is one header line with the picture strip's path, not a group (the decider ignores it).

