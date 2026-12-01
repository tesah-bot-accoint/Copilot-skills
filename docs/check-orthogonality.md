# Orthogonality in the ontology

Two things are orthogonal when changing one doesn't affect the other. For a project ontology that means one name per concept, one change per Action Type and one Property per fact. When those hold, Copilot can map a vague request onto exactly one entry, and a change does only what its Action Type says.

The design follows three ideas from _The Pragmatic Programmer_ (Hunt and Thomas): **orthogonality** (eliminate effects between unrelated things), **DRY** (every piece of knowledge has one authoritative home) and **ETC** (keep things easy to change). The skill was reviewed against all three.

Prefer listening? There's a short [audio story](../audio/orthogonality-story.mp3) ([script](../audio/orthogonality-story.txt)) about using it.

## Where it runs

| When | Skill | What happens |
| --- | --- | --- |
| You ask "Check the ontology for orthogonality" | [check-orthogonality](../skills/check-orthogonality/SKILL.md) | Runs the checker, then settles each warning with you one question at a time. |
| Copilot drafts or extends `ONTOLOGY.md` | [model-ontology](../skills/model-ontology/SKILL.md) | Checks a scratch copy of the draft and raises findings in the interview. |
| A change runs through a script, migration or diff | [apply-action](../skills/apply-action/SKILL.md) | Before the preview, lists anything the code changes that the Action Type doesn't declare, and asks about each. |

The rules themselves live in one place: **Rules for entries** in [model-ontology](../skills/model-ontology/SKILL.md).

## Running the checker

```sh
python3 skills/check-orthogonality/overlap.py path/to/ONTOLOGY.md
```

It only reads the file. Each finding prints as `SEVERITY kind: message`, with a `fix:` line under it. Exit code 0 means no warnings, 1 means warnings to review, 2 means the file couldn't be read or held no Object or Action Types.

Try it on the [drill ontology](../examples/orthogonality-drill/ONTOLOGY.md), which has overlaps planted on purpose. The file [every-kind.md](../tests/fixtures/orthogonality/every-kind.md) triggers every finding below, and [every-kind.out](../tests/fixtures/orthogonality/every-kind.out) is what the checker says about it.

## Findings

The fix for each finding is printed by the checker, from the `KINDS` table in [overlap.py](../skills/check-orthogonality/overlap.py).

| Finding | Severity | Means |
| --- | --- | --- |
| `duplicate-entry` | warn | Two entries have the same name. |
| `unknown-object` | warn | An Action Type's _Acts on_ names no Object Type in the file. |
| `name-collision` | warn | An entry is named with a word another entry of the same kind says to avoid. |
| `avoid-collision` | warn | One avoided word points at two entries, so Copilot can't map it. |
| `shared-effect` | warn | Two Action Types make the same change: same Property to the same value, or the same Link added or removed. |
| `composite` | warn | An Action Type only repeats two or more others. |
| `derived-property` | warn | A boolean Property restates a value of another Property. |
| `property-is-link` | warn | A Property points at another Object Type or names a Link Type. |
| `foreign-effect` | warn | An Action Type changes a Property of an Object it doesn't act on. |
| `multi-effect` | note | An Action Type makes more than one change. Often fine. |
| `unparsed-effect` | note | The checker can't tell what an Action Type's Effects change. |
| `unknown-section` | note | A `##` section the checker doesn't read. |

## Writing Effects the checker can read

- Name Properties in backticks, with the new value after "to": ``sets `state` to closed``. Without a single value (``changes `priority` ``, "to open or closed"), the change overlaps every value of that Property.
- Name Links followed by the word "link", after a verb that says which way: "adds a tagged-with link", "removes the assigned-to link". Remove verbs are removes, deletes, drops, clears, unlinks and detaches; anything else counts as adding.
- Say "creates" or "deletes the _Object_" for changes to an Object's existence.
- To change another Object's Property, say whose: ``sets the Issue's `state` ``. The checker flags it as a foreign effect.

## Keeping an overlap on purpose

Some overlaps are deliberate, like a Triage Issue shortcut for Label Issue then Assign Issue. Add a bullet under **Flagged ambiguities** that starts `Accepted overlap:` and names every entry involved:

```markdown
- Accepted overlap: Triage Issue is a shortcut for Label Issue then Assign Issue.
```

This silences only overlaps between two or more entries, and only when the bullet names all of them. A problem with a single entry, like a duplicated Property, has to be fixed.

## What it doesn't catch

- Two entries that mean the same thing in different words. Copilot reads the definitions for that; the script doesn't.
- A word avoided by an Object Type and used in an Action Type's name, such as Label avoiding "tag" and an Action named Tag Issue. A noun and its verb are allowed to share a word.
- Link tables written without a leading `|`, and fields in formats other than `- Name: value` (bold names are fine).
- _Acts on_ with an irregular plural, such as "People" for Person. Use the Object Type's name.
- A change to another Object's Property that doesn't say whose with "_Object_'s", such as "sets `state` on each assigned Person".

## Testing

See [Testing](../README.md#testing) in the README for the automated tests and the [orthogonality drill](../examples/orthogonality-drill/README.md) for testing the skills in a Copilot session.
