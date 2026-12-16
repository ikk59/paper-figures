# Optional `paper-figures` profile example

`paper-figures.example.json` is a configuration example for agent toolboxes that use JSON skill profiles. Rename it to `paper-figures.json` only if the target toolbox expects that filename.

## What this repository provides

- `figure-redraw`
- `figure-compose`
- the shared `figure-kit` library vendored inside both skill directories

## What it does **not** provide

The example also lists the following skill identifiers. They are independent external projects and are **not bundled, required, or licensed by this repository**:

- `project-docs`
- `context-handoff`
- `scientific-visualization`
- `matplotlib`
- `seaborn`
- `drawio`

A profile that references missing skills will not work out of the box. Install those skills from their own sources, or remove their identifiers from the profile, before using it. `figure-redraw` and `figure-compose` themselves do not require those skills to run; their tests and CLIs are self-contained.

If you use a toolbox that copies skills into a project, copy each skill directory as a whole so that `SKILL.md`, `LICENSE`, `scripts/figure_kit/` and any references stay together.
