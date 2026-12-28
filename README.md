<img src="./assets/cafe-banner.svg" alt="Copilot-skills: a cafe counter with a chalkboard menu" width="100%">

# Copilot-skills: an ontology plugin for GitHub Copilot

[![test](https://github.com/tesah-bot-accoint/Copilot-skills/actions/workflows/test.yml/badge.svg)](https://github.com/tesah-bot-accoint/Copilot-skills/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE)

**Stop Copilot from guessing what you mean.**

A good barista knows that "the usual" means a flat white, and asks when they aren't sure. This plugin teaches Copilot to do the same with your project.

Ask an AI coding agent to "close the stale tickets" and it has to guess: which tickets, what counts as stale, close how? This plugin gives Copilot a small, explicit model of your project (an ontology) and a memory that learns from use, so it maps vague requests onto defined terms, asks one sharp question when it can't, and changes things only through actions you've declared.

It's a neurosymbolic setup in miniature. The language model handles the fuzzy part (understanding what you said); a plain Markdown ontology supplies the symbolic part (what words mean and what's allowed).

## ☕ Behind the counter: how it works

```mermaid
flowchart LR
    R["Your request"] --> T["resolve-terms<br/>map words onto the ontology"]
    T -- "ambiguous or unknown" --> Q["Ask one question"]
    Q --> T
    T -- "clear" --> A["apply-action<br/>preview, then change"]
    O[("ONTOLOGY.md<br/>fixed: changes only<br/>with your approval")] --> T
    O --> A
    M[("MEMORY.md<br/>fluid: Copilot writes,<br/>entries fade unless used")] --> T
    M -- "consolidate-memory<br/>proven entries" --> O
```

Two files per project, with different jobs. Think of them as the printed menu and the barista's notebook of regulars:

- **`ONTOLOGY.md`, the fixed half.** Modeled on the Palantir Ontology: **Object Types** (the things, with their Properties), **Link Types** (typed relationships) and **Action Types** (the only sanctioned ways to change things, each with parameters, preconditions and effects). Synonyms to avoid and settled ambiguities live here too.
- **`MEMORY.md`, the fluid half.** Corrections, preferences and approaches that worked. Copilot writes it freely. Each entry fades on a forgetting curve unless it keeps being used; the ones that prove themselves are proposed for the ontology.

## 🚪 Come on in: install

Requires [GitHub Copilot CLI](https://docs.github.com/copilot/concepts/agents/copilot-cli/about-cli-plugins).

```sh
copilot plugin install tesah-bot-accoint/Copilot-skills
```

Update with `copilot plugin update ontology`; remove with `copilot plugin uninstall ontology`. To try a local checkout without installing, run `copilot --plugin-dir path/to/Copilot-skills`.

The helper scripts need Python 3 (standard library only). Without Python, the skills fall back to applying the same rules by hand.

## 🛎️ Your first order: quick start

1. In your project, ask Copilot: **"Set up an ontology for this repo."** It reads your code, drafts `ONTOLOGY.md`, and asks you one question at a time where things are unclear. Or start from the [issue-tracker example](./examples/issue-tracker/ONTOLOGY.md).
2. Ask something vague: **"Close the stale tickets."** Copilot maps "tickets" to Issue, asks what "stale" means if the ontology doesn't say, then runs the Close Issue action with a preview first.
3. Work as usual. When you correct Copilot, it notes the correction in `MEMORY.md`.
4. Now and then, ask: **"Consolidate memory."** Faded entries are dropped and proven ones are offered for the ontology.
5. As the ontology grows, ask: **"Check the ontology for orthogonality."** Copilot flags overlapping names and Action Types that make the same change, and asks how to untangle them. Practise on the [orthogonality drill](./examples/orthogonality-drill/README.md).

## 📋 The menu: skills

| Skill | What it does |
| --- | --- |
| [resolve-terms](./skills/resolve-terms/SKILL.md) | Maps a request's nouns and verbs onto `ONTOLOGY.md`, and asks one question instead of guessing when a term is ambiguous or unknown. |
| [apply-action](./skills/apply-action/SKILL.md) | Changes things only through a declared Action Type, after filling its parameters, checking its preconditions and flagging side effects it doesn't declare. |
| [model-ontology](./skills/model-ontology/SKILL.md) | Creates or extends `ONTOLOGY.md` by reading the code and interviewing you one question at a time. |
| [remember](./skills/remember/SKILL.md) | Records facts, preferences, corrections and working patterns in `MEMORY.md`, and refreshes entries each time they prove useful. |
| [consolidate-memory](./skills/consolidate-memory/SKILL.md) | Scores memory on a forgetting curve, drops what has faded, merges duplicates, and proposes long-lived entries for the ontology. |
| [vet-skill](./skills/vet-skill/SKILL.md) | Quarantines and scans an outside skill for prompt injection and risky capabilities, and installs it only after you approve. |
| [check-orthogonality](./skills/check-orthogonality/SKILL.md) | Audits `ONTOLOGY.md` for overlaps, so each name means one thing and each Action Type makes one change, and settles each one with you. Guide: [docs/check-orthogonality.md](./docs/check-orthogonality.md). |
| [tone-mode](./skills/tone-mode/SKILL.md) | Switches between focused, exploratory, careful and default modes that set how terse, curious and cautious Copilot is. |

## 🎀 Also at the counter: reverse-engineer

A separate plugin for code nobody can explain any more. It reads a codebase without running it, then gives Copilot the diagrams, decision tables and data models it needs to write the missing documentation, with a source line behind every requirement. See [its README](./plugins/reverse-engineer/README.md).

```sh
copilot plugin marketplace add tesah-bot-accoint/Copilot-skills
copilot plugin install reverse-engineer@copilot-skills
```

## 🫖 Coffee goes cold: the forgetting curve

_A regular's order stays fresh in mind. One from months ago fades._

Each memory entry records when it was first and last used and how often. Its retention is

```
R = exp(-days since last use / (7 × uses))
```

so every use makes it fade more slowly. Entries below R = 0.2 are forgotten, pinned entries never are, and entries used at least 3 times over at least 2 days are proposed for the ontology. The rule lives in [score.py](./skills/consolidate-memory/score.py) so it gives the same answer every time. Try it on the example:

```sh
python3 skills/consolidate-memory/score.py examples/issue-tracker/MEMORY.md --today 2026-11-15
```

## 🧯 House rules: safety

- `ONTOLOGY.md` is never changed without your approval, including by consolidation.
- Changes go through declared actions with a preview; destructive or bulk changes wait for confirmation.
- Outside skills go through `vet-skill`: quarantine, a scan for instruction overrides, self-spreading text, hidden characters, pipe-to-shell and network calls ([scan.py](./skills/vet-skill/scan.py)), a full read, and your approval. A clean scan narrows the review; it isn't proof of safety.

## 🗄️ The back room: repo layout

```
.github/plugin/plugin.json      plugin manifest
.github/copilot-instructions.md rules for Copilot when working on this repo
skills/<name>/SKILL.md          the skills, plus templates and helper scripts
plugins/reverse-engineer/       a second plugin, with its own manifest and skill
examples/issue-tracker/         a worked ONTOLOGY.md and MEMORY.md
examples/orthogonality-drill/   an ontology with planted overlaps, and a drill for Copilot
docs/                           guides to individual skills
ONTOLOGY.md                     this repo's own ontology (the plugin uses its own method)
tests/                          tests for the helper scripts
```

## Testing

- **Scripts and repo checks:** `python3 -m unittest discover -s tests`. CI runs the same. The tests also fail if a skill named in any doc doesn't exist, or a skill is missing from the README.
- **`overlap.py` golden files:** each ontology in `tests/fixtures/orthogonality/` and `examples/*/` is checked against its expected `.out` file. To add a case, add a `.md` there, run `UPDATE_GOLDEN=1 python3 -m unittest discover -s tests`, and read the new `.out` before committing it.
- **Skill behaviour in Copilot:** follow the [orthogonality drill](./examples/orthogonality-drill/README.md), a scripted session with a pass condition for each step.

## 🤎 Thanks to our roasters: credits

- The ontology structure (Object, Link and Action Types) follows the concepts of the [Palantir Foundry Ontology](https://www.palantir.com/docs/foundry/ontology/overview/). This project isn't affiliated with Palantir.
- The fixed-rules versus fluid-memory split, decay-based consolidation and skill quarantine are adapted from ideas shared by the authors of [Bitterbot](https://github.com/Bitterbot-AI/bitterbot-desktop). No code is copied from it.

## License

[MIT](./LICENSE)
