<img src="./assets/banner.svg" alt="Reverse Engineer: a pink detective desk with a magnifying glass wearing a bow" width="100%">

# 🎀 Reverse Engineer

**She reads the code. She keeps the receipts.** 💅

Every codebase has a past. The developer who wrote it left, the docs never existed, and now it's your problem. Think of this GitHub Copilot plugin as the friend who can find out *everything* about someone from one blurry photo, except it's for software.

It studies a project's source code **without running it**, then helps Copilot write the missing documentation, with a source line behind every requirement.

## 💄 Get ready with me: install

You need [GitHub Copilot CLI](https://docs.github.com/copilot/concepts/agents/copilot-cli/about-cli-plugins) and Python 3.10 or newer. Nothing else to install.

```sh
copilot plugin marketplace add tesah-bot-accoint/Copilot-skills
copilot plugin install reverse-engineer@copilot-skills
```

Then open your project and ask Copilot:

> Reverse engineer this repo and write the missing docs.

## 💌 What to ask her

| You want to | Say |
| --- | --- |
| Understand it | "How does this system work?" |
| Get the docs back | "Recover the requirements and design from this code." |
| Fix it | "Trace what happens when an order is cancelled." |
| Check it's safe | "Where does outside data get in, and can it reach anything risky?" |
| Move the database | "Work out the data model and who writes to each table." |
| Reuse the good bits | "Which parts could we lift into another project?" |

## 🔍 The eight-step routine

Like skincare, the order matters.

| Step | What happens | What you get |
| --- | --- | --- |
| 1. 🧼 Collect | Finds the code, docs, dependencies and git history | `01-information.md` |
| 2. 🪞 Examine | Finds where it starts, what decides most, what looks unused | `02-examination.md` |
| 3. 🩰 Structure | Draws the block diagram, file dependencies and structure chart | `03-structure.md` |
| 4. 📖 Functionality | Turns each routine's logic into decision tables | `04-functionality.md` |
| 5. 💧 Data flow | Shows what comes in, what goes out, and who hands what to whom | `05-data-flow.md` |
| 6. 🎢 Control flow | Draws flowcharts of the trickiest routines | `06-control-flow.md` |
| 7. 💋 Document | Copilot writes the overview, requirements, design and history | four documents |
| 8. 👯 Review | Checks for gaps, broken evidence and out-of-date docs | a list of what to fix |

You also get `07-data-structures.md`: classes, groups of values that belong together, and a database diagram with keys and relationships.

Everything lands in a `reverse-engineering/` folder inside your project. The tool makes the pages in `generated/`; the four documents next to it belong to you and Copilot, and a new scan never overwrites them.

## 👛 What's in her bag: languages

| How it reads them | Languages |
| --- | --- |
| With a real parser | Python |
| By matching patterns, so double-check | JavaScript, TypeScript, Java, C, C++, C#, Go, PHP |
| Tables, keys and links | SQL |

Any other language it recognises is listed as "not analysed", so you always know what's missing.

## 🖥️ Use it without Copilot

```sh
cd plugins/reverse-engineer/skills/reverse-engineer
python3 revkit scan path/to/project
python3 revkit show path/to/project some_function
python3 revkit review path/to/project
```

On Windows, type `python` instead of `python3`.

## 🚩 Red flags: what she can't do

- **Compiled programs.** She reads source code only. For `.exe` files and similar, use a tool like Ghidra.
- **Certainty.** Calls marked "likely" are matched by name. Code called by a framework, HTML or reflection can look unused when it isn't.
- **Security verdicts.** Security leads are places to look, not confirmed problems.
- **Mind reading.** Requirements describe what the code *does*, which may not be what anyone *meant*.
- **Judging her own essays.** The review step proves the cited lines exist, not that each sentence is true. Give the important ones a read yourself.

## 🤫 She can keep a secret

- Your project's code is never run, and the tool itself sends nothing anywhere. Copilot does see the code it reads, as usual.
- Hidden files such as `.env` are skipped, and values that look like passwords or keys are hidden in the generated pages. That's a safety net, not a guarantee, so look before you share.

## 💕 Credits

The steps follow the classic software reverse engineering process, as described by [GeeksforGeeks](https://www.geeksforgeeks.org/software-engineering/software-engineering-reverse-engineering/).

[MIT license](../../LICENSE). Made for the girlies, and anyone else with a legacy codebase. 🎀
