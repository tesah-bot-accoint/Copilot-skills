---
name: check-orthogonality
description: Audit the project's ONTOLOGY.md for overlaps (two entries with one meaning, an avoided word pointing at two entries, Action Types that make the same change or only chain others, Properties that restate each other) and settle each with the user one question at a time. Use when the user asks to check, audit or tidy the ontology, or when model-ontology hands over a draft.
---

# Check the ontology for orthogonality

Two things are orthogonal when changing one doesn't affect the other. An ontology is orthogonal when it follows the **Rules for entries** in the [model-ontology skill](../model-ontology/SKILL.md): one name per concept, one change per Action Type, one Property per fact. This skill finds where an ontology breaks those rules. Side effects of a single change are checked by the `apply-action` skill, not here.

## Steps

1. **Run the checker** on the ontology (or on the draft copy `model-ontology` gave you):

   ```sh
   python3 <this skill's folder>/overlap.py ONTOLOGY.md
   ```

   Each finding prints with a `fix:` line. Exit code 0 means no warnings, 1 means warnings, 2 means the file couldn't be read or held no entries. Without Python, apply the Rules for entries by hand, entry by entry.
2. **Read beyond the script.** It matches names and backticked Properties, not meaning. Read the definitions too, for two entries that describe the same thing in different words.
3. **Settle each warning** one question at a time, as `resolve-terms` does. Quote the entries involved, offer the printed fix and any better one, and give your recommendation. Notes need a look but are often fine; mention them together at the end.
4. **Record the answer.** Show the exact `ONTOLOGY.md` lines and write them only after the user agrees. When the user keeps an overlap between entries on purpose, add a bullet under **Flagged ambiguities** that starts `Accepted overlap:` and names every entry involved, for example `- Accepted overlap: Triage Issue is a shortcut for Label Issue then Assign Issue.` The checker then stays quiet about it. A problem with one entry (like a duplicated Property) can't be accepted this way: fix it.
5. **Re-run the checker** and report what's left.

## Don'ts

- Don't edit `ONTOLOGY.md` without the user's approval, even to fix an obvious overlap.
- Don't treat a clean run as proof that the ontology is well designed.
- Don't reword an entry just so the script misses it. Fix it or record it as an accepted overlap.
