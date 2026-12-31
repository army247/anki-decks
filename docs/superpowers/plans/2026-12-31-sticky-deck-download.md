# Sticky English Cards Implementation Plan
**Goal:** Download checked English grammar batches from native Sticky Plugins.
**Architecture:** Public static JSON catalog plus immutable APKGs; daily collector commits cards/catalog/package together.
**Tech Stack:** CrossNext device.json, Python 3/genanki 0.13.1, GitHub Git Data API.
**Spec:** docs/superpowers/specs/2026-12-31-sticky-deck-download-design.md
## Global constraints
Never mutate original package bytes or any already published package; exact source IDs and text; no secret, private chat or token in repo. No stale tree overwrite. Native import of exact candidate and batch required before publish.
## Tasks
- [ ] Reuse existing APKG: verify SHA, ZIP metadata/SQLite, exact source notes and native import.
- [ ] Write tests for publisher: initial exact seed; subsequent new-only batch; re-run no change; fail on corrupted package, altered previous card, duplicate card ID or prompt, invalid catalog/destination; implement and rerun.
- [ ] Create manifest/ZIP, verify destination with tagged source, map catalog fields, test local HTTP download and native import.
- [ ] Publish GitHub files in one non-forced ref update based on current HEAD, confirm raw download bytes and catalog.
- [ ] Update existing collector to use full-candidate preflight, prepare exact new-only APKG, and atomically commit validated package + catalog + cards. Verify saved prompt; no live device claim.
