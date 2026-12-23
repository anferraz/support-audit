# Contributing

Issues and pull requests are welcome. A few rules keep the tool honest.

1. **No real tickets in the repo, ever.** Fixtures and examples are invented, and no business is named, real or made up (use "Your Store", "the brand"). A person's first name appears only where a masking test needs one, never in the README, SKILL.md, references or examples. Use `.example` domains, phone numbers from ranges reserved for fiction. Do not paste a real message into an issue either. Describe the pattern and invent an example.
2. **Redaction only gets stricter.** No change may let a planted item in `evals/fixtures/pii/planted.json` survive, remove the second-pass check, or write unredacted text to disk. If masking is too aggressive for your data, add to `--keep`, not to the code.
3. **A missed pattern is a bug report with a fixture.** Add the invented example to `planted.json` (or to the probes in `evals/run_evals.py`) in the same pull request as the fix.
4. **Formats and variables carry a source and a date.** Field names, variable strings and JSON shapes come from the vendor's own documentation. Link the page in `references/sources.md` with the date you read it. Anything you could not read at the source is marked UNVERIFIED. Blog posts and forum answers are not sources.
5. **`rules.json` is generated.** Edit `scripts/make_rules.py`, run `python3 scripts/make_rules.py skills/support-voice/references/rules.json`, and change the matching `.md` file in the same pull request. The evals fail if they drift.
6. **No variable from memory.** A helpdesk variable goes into `make_rules.py` only with a link to the page that prints it. An undocumented variable stays a `[FILL]`.
7. **Counts come from scripts.** The guide check must keep failing a rule whose count, confidence or quote does not match the data.
8. **Scripts stay on the Python standard library** and must run on Python 3.8.
9. **Fixtures are generated.** Edit `scripts/make_audit_examples.py` (audit examples) or `scripts/make_examples.py` (fixtures for the optional modes) and run it. Then regenerate the outputs as described in `examples/README.md`.
10. **Run the evals** before opening a pull request: `python3 evals/run_evals.py`.
11. **No helpdesk API calls and no scrapers.** Not as code, not as a dependency, not as a suggestion in the docs. The skill reads files the user exported.
12. **No vendor macro templates.** Macro text comes from the user's own replies. Do not add a library of ready-made replies.

Adding a platform: an entry in `make_rules.py` (tokens, allowed variables, fallback, what is unverified, import route), a section in `references/macro-variables.md`, rows in `sources.md`, a JSON shape in `macros.py`, and cases in `evals/fixtures/macros-planted/expected.json`.

Adding an input format: a parser in `ingest.py`, a renderer in `scripts/make_examples.py` so the same twelve tickets exist in the new layout, a case in `evals/fixtures/formats/expected.json`, and a section in `references/export-formats.md`.

Keep `SKILL.md` under 20,000 characters. Detail belongs in `references/`.
