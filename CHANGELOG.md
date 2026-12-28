# Changelog

## Unreleased

- Add `check-orthogonality`: audit `ONTOLOGY.md` for duplicate entries, clashing names, Action Types that make the same change or only chain others, and Properties that restate each other or should be Link Types (`overlap.py`, each finding with its fix).
- `apply-action` now lists a scripted change's side effects and settles them before its preview.
- `model-ontology` checks its draft for overlaps, and its Rules for entries cover shared changes, duplicated Properties and shared Avoid words. The template no longer shows a Property that should be a Link Type.
- Add golden-file tests for `overlap.py`, tests that every referenced skill exists and is in the README, and the `examples/orthogonality-drill/` session for testing the skills in Copilot.
- Add a guide to the skill, `docs/check-orthogonality.md`.
- Add a second plugin, `reverse-engineer`, in `plugins/`: recovers structure, functionality, data flow, control flow, data models and documentation from source code. Installed through the new `.github/plugin/marketplace.json`; the `ontology` plugin is unchanged.
- Give the README a cafe lounge theme, with a banner in `assets/`.
- Add weekly Dependabot updates for the GitHub Actions the tests use.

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
