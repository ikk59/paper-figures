# draw.io pitfalls (figure-redraw / figure-kit)

## Rotated text (`vtext`)

- draw.io rotates around the **cell centre**. A long label placed in a narrow unrotated box wraps *before* rotation and can push graph bounds outside the page (in extreme cases multi-page export).
- Always swap width/height first, then set `rotation=270`:
  `text(cx - length/2, cy - thickness/2, length, thickness, ..., rot=270)` — use `builder.vtext(cx, cy, length, thickness, label, ...)`.
- The page-bounds check accounts for rotation; the export acceptance tests cover this.

## Escaping & rich labels

- `builder.text(...)` treats values as **plain text** by default: `&`, `<`, `>` are HTML-escaped, then XML-attribute-escaped, so `A & B < C` renders literally.
- Pass `html=True` (or `builder.rich_text(...)`) only for trusted draw.io rich markup: `<b>`, `<i>`, `<sub>`, `<sup>`, `<br>`, `<div style="line-height:...">`. Values are still XML-attribute-escaped.
- Do not mix raw `&` into rich markup; escape literal ampersands as `&amp;` inside trusted HTML.

## Embedded images

- data URI format in draw.io style has **no `;base64`**: `image=data:image/svg+xml,<base64>` / `data:image/png,<base64>` / `data:image/jpeg,<base64>`. Never use external `http(s)://` or file paths.
- `fit="contain"`: image cell geometry is the centered inner box (letterboxed); resolution threshold is 2× the displayed inner size.
- `fit="cover"`: center-cropped to the slot aspect ratio so photos never stretch:
  - SVG: viewBox is cropped and re-embedded as SVG;
  - PNG/JPEG: requires Pillow; crop is embedded as PNG (`derived_mime=image/png`).
- Raster minimum: natural/cropped pixels ≥ 2× slot pixels (asserts 2× export uses no upscaling). SVG is vector and passes.
- Never embed the reference figure itself or trace its pixels; mock-ups/assets must be original or licensed user-provided images under `assets/real/`.

## Page bounds & grouping

- Page size in `mxGraphModel` is `pageWidth`/`pageHeight`; visible vertices and edge points must stay inside `[0,W]×[0,H]` (tolerance 0.6 px).
- Group children use coordinates **relative to the group**. `builder.group(...)` keeps Python calls in absolute coordinates and converts automatically; nested scopes subtract the group origin.
- draw.io `--size page -s 2` PNG adds a 1-px page border at 1×, so 841×870 → **1684×1742** px (expected formula `(page+1)*scale`; template may pin `expected_png_size`).

## CLI export flags (draw.io Desktop 32.8.0 verified)

- PNG: `-x -f png -o out.png --size page -s 2 -e <in.drawio>`
- SVG: `-x -f svg -o out.svg --size page --embed-svg-fonts true -e <in.drawio>`; add `-u` for uncompressed XML when needed
- PDF: `-x -f pdf -o out.pdf --crop -e <in.drawio>`
- XML transforms: `-x -f xml --normalize -o out.drawio in.drawio`; `--layout verticalFlow ...` (ELK; applies to XML-authored diagrams). These wrappers live in `figure_kit.export` / CLI `normalize`, `layout`.
- `-e` embeds editable diagram XML in PNG (zTXt) and SVG. PDF `-e` is passed by the kit; its embedded data is compressed and not plain-text detectable.
- `--embed-svg-images` is for externally referenced images; our builder always embeds data URIs.

## Determinism & re-export checks

- draw.io SVG export uses random `drawio-svg-*` ids per run; normalize them before byte comparison. PNG is byte-identical on re-export (with same flags); PDF content streams are identical but container bytes can differ by metadata/object packing.
- `figure_kit` re-export compares PNG bytes exactly, SVG after normalizing random ids, and PDF page count/size/content stream hash (when `pypdf` is available).
- Matplotlib SVG formula rendering must be byte-stable: no `dc:date`, fixed `svg.hashsalt` (set `metadata={"Date": None}` and a fixed `svg.hashsalt` in your own asset script).

## Source protection

- `FigureProject.prepare_build(..., force=False)` compares the current `.drawio` SHA-256 with manifest `checksums.last_generated_drawio_sha256` / `checksums.drawio` and raises `SourceModifiedError` if they differ. A snapshot of the previous drawio/manifest/exports is stored under `.figure_kit/history/<timestamp>/`.
- `--force` overwrites after keeping that snapshot; manually-edited copies remain recoverable in the backup. Do not add force to unattended loops.

## Fonts

- Paper preset: `Times New Roman` (fallbacks Arial / Helvetica / Symbol); PPT: Arial/Helvetica. Keep at most 3 font-size levels.
- `figure_kit` probes installed fonts via tkinter; missing fonts fail the `fonts_installed` check instead of silently falling back. If probing is unavailable it reports `skip` (not a silent pass).
- Check label sizes at **final placed size**; venue-specific point sizes stay `pending_venue` until confirmed.
