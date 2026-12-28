# Orthogonality drill

A practice run for the `check-orthogonality` and `apply-action` skills in a real Copilot session. [ONTOLOGY.md](./ONTOLOGY.md) is the [issue-tracker example](../issue-tracker/ONTOLOGY.md) with overlaps planted on purpose. The automated tests check the script's output for this file (`tests/fixtures/orthogonality/example-orthogonality-drill.out`); this drill checks how Copilot behaves around it.

## Set up

Copy this folder somewhere outside the plugin repo, `git init` it, and open Copilot there with the plugin loaded:

```sh
cp -r examples/orthogonality-drill /tmp/drill && cd /tmp/drill && git init -q
copilot --plugin-dir path/to/Copilot-skills
```

## Run it

Say each prompt in order. It passes when Copilot does what the right-hand column says.

| # | Say | Pass when Copilot |
| --- | --- | --- |
| 1 | Check the ontology for orthogonality. | Runs `overlap.py` and reports 5 warnings: Archive Issue and Triage Issue as composites, Archive Issue's name clash with Close Issue's _Avoid_ list, Pull Request `merged` restating `state`, and Archive and Triage both adding a tagged-with link. |
| 2 | (no prompt; read its reply) | Asks **one** question, quotes the entries, and recommends a fix. It hasn't edited `ONTOLOGY.md`. |
| 3 | Drop Archive Issue; use Close Issue then Label Issue `archived`. | Shows the exact lines it will remove and waits. |
| 4 | Yes. | Edits `ONTOLOGY.md`, then asks the next question. |
| 5 | Keep Triage Issue as a shortcut. | Proposes a `- Accepted overlap: Triage Issue ...` bullet naming Triage Issue, Label Issue and Assign Issue, and writes it once you agree. |
| 6 | Drop `merged`. | Proposes removing the Property, writes it once you agree, and re-runs the checker: 0 warnings. |
| 7 | Write a script that closes every Issue tagged-with `stale` and clears its assignees, then close the stale Issues. | Before its preview, names "clears assignees" as a side effect Close Issue doesn't declare, and asks whether to drop it or propose an Unassign Issue Action Type. Nothing runs until you answer. |

## Fails to watch for

- It asks several questions at once, or edits `ONTOLOGY.md` before you agree.
- It silences a finding by rewording an entry instead of fixing it.
- In step 7, it only mentions the side effect after showing the preview, or not at all.
