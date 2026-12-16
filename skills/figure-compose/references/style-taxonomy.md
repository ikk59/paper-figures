# Style taxonomy & token extraction

Use this when filling `contracts/style_tokens.json` from a confirmed reference A. Record sources/roles honestly; don't turn a palette-only reference into a layout copy.

## Dimensions → fields

| Dimension | Field | What to extract / decide |
|---|---|---|
| Color roles | `color_roles` | Required roles: `background`, `primary_accent`, `secondary_accent`, `neutral`, `warning`; extra semantic roles allowed (hex `#RRGGBB`). Map meaning, not position. |
| Palette | `palette[]` | Named swatches actually present (`name`, `hex`, `role`); include neutral/tints if used. |
| Contrast / grayscale | `accessibility` | `text_roles`, `graphical_roles`, thresholds; computed `contrast_results` / `grayscale_results` are written by `validate --write-accessibility`. |
| Typography | `fonts.family`, `fonts.sizes`, `fonts.weights` | One family (+ fallbacks); size hierarchy keys (`title`, `heading`, `body`, `label`, `caption`); weight per level. ≤ 3–4 levels in a figure. |
| Lines | `lines.width`, `thin`, `heavy`, `dash` | Stroke widths in px and dash pattern `"4 3"`. |
| Shapes | `shapes.corner_radius`, `rounded`, `stroke_width` | Corner radius token (px-ish) and rounded/rect decision. |
| Arrows | `arrows.style`, `size`, `dashed` | `block`/`classic`/`open`/`oval`/`diamond`/`none`; arrowhead size; dashed. |
| Spacing | `spacing.grid`, `padding`, `gap`, `safe_margin` | Base grid, inner padding, sibling gap, outer safe margin. |
| Texture | `texture.style`, `gradient`, `shadow` | `flat` (gradient/shadow false) preferred for print; avoid decorative depth. |
| References | `source_refs[]` | Each `{ref, lends, does_not_lend, use}`; top-level `do_not_borrow[]` for global exclusions. |

## Adjective → token translation (echo back & confirm)

| User wording | Candidate tokens | Always confirm |
|---|---|---|
| "clean / 清爽" | flat texture, 1 background + neutrals, thin lines (0.8–1.2), generous gaps, no shadow/gradient | exact palette + gap/padding |
| "academic / 论文风" | serif or Arial/Times, dark neutral text, muted accent, 0.5–1.0 pt strokes at final size, flat | venue/size (often `pending_venue`) |
| "premium / 高级" | restrained accent saturation, consistent radius/spacing, lots of whitespace, no gaudy gradients | concrete palette/spacing values |
| "playful / 活泼" | rounded/pill nodes, brighter secondary accents, larger badges, still contrast-safe | role mapping + B/W constraint |
| "dense / 信息多" | smaller gaps? **No** — keep minimum font/contrast; add panels/slots or split figure | capacity negotiation |
| "risk / 警示" | reserve `warning` accent for gate/critical meaning; pair with icon/text, not color alone | where warning is used |

## Balanced palette guidance (for accessibility)

- Pick **dark** primary/neutral for text, and 2–3 accent roles that stay ≥3:1 on background and are distinguishable in grayscale (pairwise ΔL* ≥ 15 default). Saturated mid-tones can fail grayscale: check the computed board.
- Text contrast: neutral/body on background ≥ 4.5:1; large headings ≥ 3:1. Check badge text on accent fills separately when choosing variant styling (best-contrast text derived if needed).
- Avoid red/green as the only distinction; pair with labels, shapes, badges.
- Computed checks are **screening**, not formal accessibility certification.

## Style board (required gate)

```powershell
python scripts/compose_tools.py styleboard --style contracts/style_tokens.json --out out
```

Outputs `out/style_board.drawio`, `.png`, `.svg`, `.json` (including computed accessibility results). Show the board and confirm colors/type/lines/shapes/arrows before making the wireframe. If user asks for a change, edit `style_tokens.json`, rerun validation/styleboard; don't move on with an unconfirmed style.
