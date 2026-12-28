---
name: model-ontology
description: Create or extend the project's ONTOLOGY.md in the Palantir Ontology style (Object Types, Properties, Link Types, Action Types) by interviewing the user and reading the code. Use when a project has no ontology yet, when the user wants to add or rename a concept, or when resolve-terms or apply-action found a term or change the ontology doesn't cover.
---

# Model the ontology

Build `ONTOLOGY.md` at the repo root so other skills can resolve terms and apply changes against it. If the file is missing, start from [ONTOLOGY.template.md](./ONTOLOGY.template.md).

## Steps

1. **Read before asking.** Look at the code, schemas, API types, issue labels and docs for the concepts that already exist. Draft candidate entries from them. Don't ask the user about anything you can read.
2. **Object Types first.** For each candidate, settle the name (a singular noun), a one-sentence definition, its primary key and its Properties with types. Collect synonyms people use into _Avoid_.
3. **Then Link Types.** For each pair of Object Types that relate, name the link as a verb read from the From side, and give its cardinality.
4. **Then Action Types.** For each way the project changes Objects, record Acts on, Parameters, Submission criteria and Effects. Name actions as verb plus Object Type (for example "Close Issue").
5. **Interview one question at a time.** When a definition or boundary is unclear, ask one question, name the options and give your recommendation. Watch for one word covering two concepts: split it into two entries and add a line under **Flagged ambiguities**.
6. **Check for overlaps.** Write the draft to a scratch copy (not `ONTOLOGY.md` itself), run the `check-orthogonality` skill on it, and raise anything it finds in the interview.
7. **Show the diff** of `ONTOLOGY.md` before writing it, and write only after the user agrees.

## Rules for entries

- One canonical name per concept. Every other name goes under _Avoid_.
- Properties belong to exactly one Object Type. A Property that points at another Object is a Link Type instead.
- An Action's Effects list every change it makes. Nothing else changes.
- No two Actions make the same change. A shortcut that only chains other Actions is kept only as an accepted overlap (see `check-orthogonality`).
- No Property restates another (a `merged` flag beside `state: merged`).
- Each word on an _Avoid_ list points to one entry of its kind. Qualify it if two need it, for example "bug (when it means a crash report)". A noun and its verb may share one (Label and Label Issue both avoid "tag").
- Keep definitions to one sentence. Put examples in Flagged ambiguities, not in the definition.
