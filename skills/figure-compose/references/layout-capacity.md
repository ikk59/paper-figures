# Layout skeleton, slots, capacity & wireframe

Fill `contracts/layout_skeleton.json` from confirmed reference B (or the user's layout constraints). The skeleton is independent from colors and typography.

## Geometry keywords

- **Canvas**: `canvas.width/height` px + optional `background`; must match `constraints.canvas_size`. For PPT 16:9 use separate canvas (e.g. 1280×720) — never scale a paper figure.
- **Panels**: major regions (`bbox [x,y,w,h]`, `role`, unique `reading_order` starting at 1, `capacity` = max slots/items). Panel titles optional (`title`), header/title panels may use role `title`.
- **Slots**: placement cells inside panels (`id`, `type`, `bbox`, `max_items`, optional `max_chars`, `aspect`, `required`, `placeholder`). Types: `text`, `node`, `group`, `image`, `formula`, `metric`, `chart`, `note`, `diagram`.
- **Flow**: directed connections between **slot ids** (`from`, `to`, optional `label`, `kind`: `arrow`/`line`/`dashed`). Content edges connect module ids separately.
- **Constraints**: `canvas_size`, `margin` (safe margin; panels/slots must stay inside canvas margins), `grid`, `min_font_pt`.
- **source_refs**: borrow/do-not-borrow/use for the layout anchor (e.g. B).

## Validation rules enforced

- Panel ids unique; panel bbox inside `margin`; reading order unique; all ids referenced by slots/flow exist.
- Slot bbox inside canvas and inside its panel; aspect within ~8% of bbox aspect (else warning).
- Panel slot count > panel `capacity` → warning; slot items/chars > slot capacity → warning; required empty slot → warning.
- Content references must exist: module `slot_id`, edge module ids, annotation/data slot ids. Exact labels must occur in rendered text; missing exact-label manifest entries warn.
- Overlaps of sibling slots inside a panel are reported as warnings.

## Capacity decision guide

| Situation | Action |
|---|---|
| Slot items > `max_items` | Split into another slot/panel, increase bbox, or ask user to cut content. Never stack overlapping cards. |
| Chars > `max_chars` or text wraps awkwardly | Widen/taller slot, shorten detail text with user approval, or use two lines if height permits. Never drop below minimum font size. |
| 3 routes don't fit a narrow column | Use 2 columns, wider panel, or list layout variant after skeleton confirmation. |
| Dense flow crosses unrelated slots | Change geometry/reading order; the bundled router only handles simple stacked/gutter cases, not arbitrary obstacles. |
| Reference layout has 4+ panels | Keep the reading order; don't merge just because PPT space is tight — confirm a separate PPT skeleton. |

## Wireframe gate

```powershell
python scripts/compose_tools.py wireframe --layout contracts/layout_skeleton.json --content contracts/content.json --out out
```

Produces a grayscale graybox (`wireframe.drawio/.png/.svg`) with panel ids/roles/orders/capacity and slot ids + assigned labels. Confirm:
1. reading order and grouping match the intended story;
2. every required module has a slot and fits capacity;
3. labels are exact and readable; no slot is buried/overlapping;
4. if the wireframe needs different geometry, update `layout_skeleton.json` and rerun; do not proceed to variants until confirmed.

## Variants

`compose_tools.py variants` renders 2–3 style variants over the **same confirmed skeleton and content**:
- `v1` token-faithful cards: top accent bars, semantic outline, numbered badges, block arrows.
- `v2` quiet outline: neutral card borders + left accent bars (less color dominance).
- `v3` tinted pill nodes: light tinted panels/cards, pill node grammar, semantic outline.

Variants change symbol/emphasis treatment only (C grammar + tokens); geometry/reading order/labels/content stay identical unless the user explicitly asks for layout alternatives. Review and pick `v1`/`v2`/`v3`.
