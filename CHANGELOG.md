# Changelog

## Unreleased

- Add `check-orthogonality`: audit `ONTOLOGY.md` for overlapping names, shared or composite Action Types and duplicated Properties (`overlap.py`), and check a change for side effects beyond its Action Type's Effects.
- Add an audio walkthrough of the new skill in `audio/`.

## 0.3.0 (2026-11-15)

- Add an MIT license, tests for the helper scripts, and a CI workflow.
- Add a worked example ontology and memory for an issue tracker in `examples/issue-tracker/`.
- Fill in this repo's own `ONTOLOGY.md`, so the plugin is built with the method it ships.
- Rewrite the README for first-time readers.

## 0.2.0 (2026-11-15)

- Add `remember` and `consolidate-memory`: a `MEMORY.md` that fades on a forgetting curve and promotes long-lived entries into `ONTOLOGY.md` with approval.
- Add `vet-skill`: quarantine and scan outside skills before they are installed.
- Add `tone-mode`: focused, exploratory, careful and default modes.

## 0.1.0 (2026-11-15)

- First release as a Copilot CLI plugin with `resolve-terms`, `apply-action` and `model-ontology`.
- Restructure the original glossary into a Palantir-style `ONTOLOGY.md`.
