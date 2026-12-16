# Spec 003: Your links first

Read [task.md](task.md) first. This spec is a plan, not a contract: a better way found while building wins (write it
under "Changes while building").

## What we know

### Research
No outside research is needed. Both causes are in EditKaro's own code.

### The code today (`editkaro/broll.py`)
- **His links are pushed out.**
  - In `search_item` (~567), the source map is placed at ~666:
    `cands = (cands[:1] + mapped + cands[1:]) if status == 'strong' else _into_top(cands, mapped, given_ids, SHEET_SHOWN, keep_others=2)`.
  - On a 'strong' match, the mapped stretches go in after the first candidate with no thought for `given_ids`. So
    his links can fall past `SHEET_SHOWN` (4, ~839), and the judge never sees them.
  - `with_given` (~860) and `with_given_pictures` (~868) already keep given links in the top; the 'strong' path
    skips them.
- **A later link never reaches its places.**
  - An item's links come only from its own `sources`, which the planner wrote.
  - project.json `references` (`[{"for": "<name>", "url": "..."}]`) reach items only through the planner. A
    reference added after the plan, or one the planner didn't copy to every place of that person, is never searched.

### The evidence (local)
`output/fresh-test/studio/corrections.jsonl` (15 Dec) and `project.json` `references`. Find the two people whose
links went unused, and check their plan items' `sources`.

## The plan
1. **The top 4.** In the 'strong' branch, use the same rule as the others: given ids first, then the mapped
   stretches, then the rest, all through `_into_top(...)`. Then make sure `with_given` runs last for every item, so
   no later step can push a given link out. Write the rule once (a small `given_first(cands, given_ids)`) and call it
   at the end of `search_item`.
2. **References reach every place.**
   - At search time (and in `broll --check`), give an item a project.json reference when the reference's "for"
     matches the item's subject or a name in its `what` / `look_for`. Match case-insensitively, on the whole name or
     its main word ("Hanuman" matches "Hanuman (Sunny Deol)").
   - The match adds the url to the item's `sources` (marked `"from": "references"`), so the judge sheet shows it as
     his.
3. **A later link means a new search.**
   - `broll` (and `broll --check`) compares the references with the last search's (store a hash in the search's
     state).
   - A reference that is new or changed marks the places of that person to be searched again (the existing
     `--again` path). It says so: "a new link for Hanuman: 3 places searched again".
   - Answers the judges gave about other places stay (commit e8a8b3e already keeps them).

## Tests
- **Unit tests:**
  - a 'strong' item with a given link keeps it in the first 4;
  - a reference for "Sita" reaches every item whose subject is Sita, and none other;
  - a new reference marks only those items to be searched again.
- **On a copy of fresh-test** (`project.json`, `plan.json`, `broll/` state files only, no media):
  - the two people's places list their links;
  - `broll --check` reports what would be searched again.
  - Don't run the search itself (downloads) without his go-ahead.

## Docs to update
- The broll skill (references now reach every place).
- `docs/` on links ("Use the links I give you"; find the page from `docs/README.md`).
- CHANGELOG.md.

## Cost and risk
- **Time:** about 1 hour.
- **Risk:** a loose name match giving a link to the wrong person ("Ram" inside "Ramayan"). Match whole words, and
  prefer the item's `subject` when it is set.

## Changes while building
- No hash in the search state and nothing written to plan.json: the references are added to each place's `sources`
  in memory (`effective_sources`) when the search runs. The search already compared an item's `sources` with the ones
  its last search used, so a new or changed link searches exactly the places of that person again (`links_news` says
  "a new link for X: N places searched again"; `broll --check` says it first). The judges' answers about other places
  stay (the `--again` path).
- `given_first(cands, given_ids, mine)` runs last in `search_item`: one candidate per link in the first 4, at most 3
  places for his links, one other find stays. The strong branch itself is unchanged.
- Matching (`reference_links`): whole words; the place's subject (who, title) wins, its `what` and `look_for` only
  when no subject is named; "Name (Actor)" matches by the full text, the name or the actor; "general" is skipped.
- The "from": "references" mark is not stored: the sheet already marks every link of his as his own.
