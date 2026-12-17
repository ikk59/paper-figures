# Provenance

This file records the origin of every part of the public package. The intent is
that all files are original work covered by the root MIT `LICENSE`, with no
copied open-source code or third-party creative assets.

## Origin ledger

| Path | Origin | Notes |
|---|---|---|
| `figure-kit/figure_kit/**` | Original implementation | Written for this project using the Python standard library. Optional third-party packages are called through documented public APIs only. |
| `figure-kit/figure_kit/schemas/*.json` | Original JSON Schemas | Authored for `figure-kit`; they are not copied from another schema registry. `$id` values use URNs owned by this project. |
| `figure-kit/README.md`, `README.md` | Original documentation | Describes this project's own behavior. |
| `skills/figure-redraw/**`, `skills/figure-compose/**` | Original skill text and scripts | The vendored `scripts/figure_kit/` copies are byte-identical copies of this project's `figure-kit/figure_kit/`. |
| `scripts/sync-figure-kit.ps1` | Original helper | Keeps the two self-contained skill bundles in sync with the authoritative package. |
| `figure-kit/tests/**` | Original tests and synthetic fixtures | Fixtures are authored inside `_support.py` or generated at test runtime. No real datasets, reference figures or third-party images are used. |
| `examples/**` | Original synthetic examples | Labels, data values, formulas, SVG icons and style/layout/symbol anchors are authored for this repository and marked illustrative; confirmation gates in the compose example are simulated. No real paper figures, datasets or third-party assets are used. |
| `docs/previews/*.png` | Generated previews of the synthetic examples | Rebuilt from the synthetic examples by `scripts/build_examples.py --previews`; the only whitelisted binary files in the public source tree. |
| `scripts/build_examples.py` | Original helper | Copies examples to a scratch directory, builds them there and optionally refreshes `docs/previews/`. |
| `figure-kit/tests/run_examples_tests.py` | Original test | Builds the synthetic examples in a temporary directory and validates their outputs and contracts. |
| `integrations/opencode/paper-figures.example.json`, `integrations/opencode/README.md` | Original configuration example | Lists optional external skill identifiers only; contains no external code. |
| `LICENSE`, `THIRD_PARTY_NOTICES.md`, `PROVENANCE.md` | Original project documents | MIT license text is the standard template. |

## Provenance rules for future contributions

1. Do not copy code, text, images, icons, fonts, datasets or figures from other
   repositories without explicit license compatibility and a corresponding
   notice. For this v0.1 release the rule is stricter: **no third-party content
   is accepted into the repository**.
2. New examples and test fixtures must be synthetic and authored here. Do not
   add reference paper figures, screenshots or exported copies of them. Example
   previews must be generated from those synthetic examples only.
3. Record new files in this ledger. If a file is generated, describe the source
   and generation command. Only the curated previews listed in the ledger (and
   allow-listed in `run_public_hygiene.py`) may be binary files in the public
   source tree; all other generated outputs stay outside the repository.
4. Run `python figure-kit/tests/run_public_hygiene.py --root .` before every
   release. It rejects binary/generated artifacts, private paths, stray license
   files and references to local-only material.
5. The copyright holder in `LICENSE` must match the actual rights holder. The
   initial placeholder `paper-figures contributors` may be replaced before the
   first public release by the maintainer or legal entity that owns the work.

## Audit statement

The initial package was assembled in a fresh directory without copying Git
history from any other repository. No upstream source tree was vendored, and no
third-party license header or source archive is present. A web spot-check of
unique identifiers found no verbatim external matches, but a spot-check is not
a legal guarantee: maintainers must be able to attest that every contribution
is original or separately licensed.
