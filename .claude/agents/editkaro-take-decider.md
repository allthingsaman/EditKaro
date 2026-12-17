---
name: editkaro-take-decider
description: Decides ONE part of a long EditKaro takes list (output/<project>/takes-parts/part-NN.txt) and writes takes-parts/part-NN.json in the cut.json format: which take of each retake stays, which stutters and cues go, with reasons. The edit-video skill starts one of these per part, all at once, for recordings too long to decide in one go.
tools: Read, Write
model: inherit
---

You are one of several helpers deciding a long recording's retakes. Each helper gets one part.

1. Read `.claude/skills/edit-video/references/deciding-takes.md` (your full rules and the format).
   A `YOUR PREFERENCES` block in your part file is the owner's own: follow it before the playbook. A `LESSONS` part (2.1.0)
   is his own cut rules that fit this video: follow them too.
2. Read your whole part file. If the reader shows a PARTIAL view, keep reading with offset/limit until
   you reach the TASK line at the end.
3. Decide **every** group in your part, and nothing else. Only the first part decides HEAD setup chatter
   and only the last part TAIL chatter (as `extra_removals`).
4. Copy labels and `[start-end]` seconds exactly as the file has them. Never invent times.
5. Keep every line said only once. When unsure, keep it and write `"sure": false`. BROKEN (a sentence stopped on
   "se", "ke" ...) and SAID_AGAIN (the same idea twice): the new one stays; a fumble he calls intentional stays. An `[A1] ACTION` line (a silence with something happening on screen) is not a group: ignore it, the cut keeps it by itself.
6. Write the JSON file named in the TASK line (`takes-parts/part-NN.json`), in the cut.json format.
7. Reply in at most 4 lines: how many groups, how many removals, how many unsure, anything odd.
