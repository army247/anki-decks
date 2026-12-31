# English Cards for CrossNext-for-Sticky

Install once: extract English-Cards-Plugin.zip at the root of your SD card (it contains /plugins/english-cards). Open Settings > Connectivity > Plugins, then Home > Plugins > English Cards. Select a new batch; downloads are stored under /FLASHCARDS. Return Home > Apps > Flashcards to study.

The first 56-card package, English-Grammar-Sticky.apkg, is the exact previously delivered archive. Keep this filename, path, and bytes unchanged if already studying it. Subsequent packages contain only new card IDs: the catalog is newest first, existing packages never rebuilt. CrossNext direct import uses path and fingerprint for its local schedule, not Anki GUIDs. Do not delete cache or rename packages.

The daily Dot collector owns publication: existing full candidate native import preflight, then exact new-only package native import, catalog validation, and a single non-forced GitHub ref update. No additional Actions workflow or server is required. Catalog SHA-256 is verified by publisher; native device catalog does not independently validate that digest. No authentication, tracking or review synchronization. 

For maintainers: `publisher.py prepare cards.json sticky/catalog.json sticky/decks --native /path/to/check-import` (Python genanki 0.13.1, run in a fresh staging copy). `verify` checks all deck contents against the card JSON, exact hashes, IDs and native text import. `python -m unittest discover -s tests -v` tests immutable generation and error handling. The native executable is a host test of CrossNext pinned text-import code using storage and archive adapters, not a full device emulator. Never publish if that gate fails or isn't available.
