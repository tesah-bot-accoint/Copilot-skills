---
name: check-orthogonality
description: Keep the project's ONTOLOGY.md orthogonal (each name means one thing, each Action Type changes one thing, no two entries overlap) and catch side effects a change makes beyond its Action Type's declared Effects. Use when the user asks to check, audit or tidy the ontology, after an Action Type is added or changed, and before applying a script, migration or diff that changes Objects.
---

# Check orthogonality

Two things are orthogonal when changing one doesn't affect the other. In an ontology that means:

- **One name, one concept.** No word on one entry's _Avoid_ list names or is avoided by another entry of the same kind.
- **One Action, one change.** Each Action Type changes its own Properties or Links, and no other Action Type changes the same ones. A shortcut that only chains other Actions is a composite, not a new kind of change.
- **One fact, one Property.** No Property restates another (`merged` beside `state: merged`), and a Property that points at another Object is a Link Type.

This skill has two jobs. Pick the one the request needs.

## Job 1: audit the ontology

1. **Run the checker** on the project's ontology:

   ```sh
   python3 <this skill's folder>/overlap.py ONTOLOGY.md
   ```

   Without Python, apply the rules in the list above by hand, entry by entry.
2. **Read the findings.** `WARN` lines are overlaps; `NOTE` lines (an Action that changes several things, Effects the script couldn't read) need a look but are often fine. The script only reads the file, so also check the definitions themselves for two entries that describe the same thing in different words.
3. **Propose one fix per finding**, with your recommendation:
   - name-collision or avoid-collision: rename the entry, or move the word to one _Avoid_ list.
   - shared-effect: merge the two Action Types, or narrow one so their Effects don't meet.
   - composite: drop it and chain the parts, or keep it as an accepted shortcut.
   - derived-property: drop the copy and filter on the original.
   - property-is-link or foreign-effect: replace it with a Link Type, or move the effect to an Action Type on the right Object.
4. **Ask one question at a time**, quoting the entries involved, as `resolve-terms` does.
5. **Record the answer.** Show the exact `ONTOLOGY.md` lines and write them only after the user agrees. When the user keeps an overlap on purpose, add a bullet under **Flagged ambiguities** that starts `Accepted overlap:` and names the entries, for example `- Accepted overlap: Triage Issue is a shortcut for Label Issue then Assign Issue.` The checker then stays quiet about it.
6. **Re-run the checker** and report what's left.

## Job 2: check a change for side effects

Use this before `apply-action` runs a script, migration, API call or diff that changes Objects, and on a diff the user asks you to review.

1. **Find the Action Type** the change claims to perform. If it claims none, hand over to `apply-action`, which handles undeclared changes.
2. **List the change's footprint** by reading the code or the diff: every Object Type, Property and Link it creates, changes or deletes, including through helper functions, defaults, cascades and hooks.
3. **Compare** the footprint with the Action Type's Effects line. Anything in the footprint that the Effects line doesn't name is a side effect.
4. **Report each side effect** in one line and ask one question: drop it from the change, or propose a new Action Type for it (in the file's format). Don't run the change until it's answered.
5. **Clean footprint:** say so in one line and carry on with `apply-action`.

## Don'ts

- Don't edit `ONTOLOGY.md` without the user's approval, even to fix an obvious overlap.
- Don't treat a clean checker run as proof. It reads names and backticked Properties, not meaning.
- Don't silence a finding by rewording an entry so the script misses it. Fix it or record it as an accepted overlap.
