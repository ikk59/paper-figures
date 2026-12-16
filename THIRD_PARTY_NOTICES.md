# Third-Party Notices

## Bundled third-party material

**None.** This repository contains only original source code, documentation,
JSON Schemas and synthetic test fixtures authored for this project. It does not
bundle third-party source code, datasets, photographs, figures, icons, fonts or
documentation.

The `license` fields and routing advice in the documentation are original text.
References to external tools describe interoperability targets or optional
runtime dependencies; they do not incorporate their code or assets.

## Optional external tools (not distributed with this repository)

The following tools are detected or invoked at runtime and must be installed
separately by the user. They are not bundled, and their own licenses govern
their use:

| Tool | Role | Required? |
|---|---|---|
| Python (3.12+) | Runtime for `figure-kit` and the bundled skills | Yes |
| Tk / tkinter | Optional installed-font probing | Optional |
| draw.io Desktop CLI | Rendering PNG/SVG/PDF, XML normalize/layout | Optional; required for rendered exports and full acceptance |
| Pillow | Visual crops, comparisons, grid overlays, raster cover crops | Optional |
| matplotlib | Formula/asset SVG rendering in user build scripts | Optional |
| numpy | Used by some optional asset scripts | Optional |
| pypdf | PDF page inspection and content-stream comparison | Optional |

The Python packages above are imported through their public APIs when present;
their source code is not vendored here.

## Optional companion skills

`integrations/opencode/paper-figures.example.json` is an optional configuration
example. It lists other agent skills by identifier for users who already have
them installed. Those skills are not part of this repository, are not required
to use `figure-redraw` or `figure-compose`, and remain under their own licenses.

## Interoperability and trademarks

This project reads and writes the public draw.io XML format and invokes the
draw.io Desktop command-line interface when available. It is an independent
project and is not affiliated with or endorsed by the owners of draw.io,
Python, Pillow, matplotlib, numpy or pypdf. Product names and trademarks belong
to their respective owners.

## License texts

This file is informational. It does not replace the license terms of any
external tool you choose to install. No third-party license text is included
because no third-party work is redistributed in this repository.
