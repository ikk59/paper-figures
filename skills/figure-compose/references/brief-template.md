# Brief template (figure-compose)

The brief is **required** before any rendering. If a field is missing, ask the user first; do not infer it. Save the completed brief as `reference/brief.md`.

## Required fields

| Section | Must state | Blocks start if missing? |
|---|---|---|
| 1. Story / claim | One-sentence point the figure must make | Yes |
| 2. Output scene | paper / report / PPT; exact venue/template if known or `pending_venue`; language; final dimensions/orientation | Yes (venue can be `pending_venue` explicitly) |
| 3. Must-have content + sources | Modules, exact labels, relationships, data, claims, and where each comes from | Yes |
| 4. Reference table | For each reference A/B/C…: source file/name, **lend (borrow)**, **do-not-lend**, **use** | Yes (if references used) |
| 5. Hard constraints | canvas px/in, margins, font family, min font size, color/B&W print, accessibility (contrast/grayscale/CVD), editable objects requirement | Yes |
| 6. Out of scope / non-goals | What not to include/change; known `do_not_borrow` | Recommended |
| 7. Gate log | Confirmation time/status for brief, style board, wireframe, variants, selection | Updated through workflow |

## Template (copy and fill)

```markdown
# Compose brief — <figure-id>

## 1. Story / claim
<one sentence: what the viewer must understand>

## 2. Output scene
- Primary: <paper figure / report / PPT> — <final width × height, unit, orientation>
- Venue/template: <exact journal/venue or pending_venue>
- Language: <labels language>; separate paper/PPT files required? <yes/no>

## 3. Must-have content + sources
- Modules and **exact labels**: <list, or attach contracts/content.json>
- Relationships/flow: <list>
- Claims → sources: <claim → citation/file/section>
- Data: <none / real data file path + owner / illustrative allowed with label>
- Content owner/confirmation: <user name/date; confirmed_by_user = true/false>

## 4. Reference roles
| Ref | Anchor (path/name + status: user-provided / synthetic illustrative) | Borrow | Do NOT borrow | Use |
|---|---|---|---|---|
| A | <file> | palette, semantic roles, texture | layout, icons, text | style_tokens |
| B | <file> | layout skeleton, reading order, proportions | colors, typography, text | layout_skeleton |
| C | <file> | symbol grammar, badges, arrowheads, node shapes | brand marks, icon art, text | variants |

## 5. Hard constraints
- Canvas: <W × H px>, safe margin <px>, aspect <…>
- Typography: family <…>; title/heading/body/caption sizes; minimum font <pt/px>
- Accessibility: text contrast ≥ 4.5:1, graphics ≥ 3:1, grayscale-distinct key accents, no red/green-only encoding
- Export: editable `.drawio` + PNG 2× + SVG + single-page PDF
- Delivery flags: print B/W? <yes/no>; CJK? <yes/no>; other: <…>

## 6. Out of scope / do-not-borrow
- <items / styles / claims explicitly excluded>

## 7. Gate log (confirmations)
- [ ] Brief confirmed (<date/who>)
- [ ] Style board confirmed (path) (<date/who>)
- [ ] Wireframe confirmed (path) (<date/who>)
- [ ] Variants reviewed, chosen: <v1/v2/v3> (<date/who>)
- [ ] Final package checked (`check --reexport`) (<date/who>)
```

## Rules for filling

- **"Clean / premium / academic" is not a token.** Translate it into palette, line widths, radius, whitespace, texture rules and echo them back for confirmation (see `style-taxonomy.md`).
- Reference table must be filled for **every** reference; write "do not borrow: layout/text/icons" even for a palette-only reference.
- Any item not supplied by the user must not appear in `content.json`; illustrative data/assets are allowed only when explicitly labelled, with status `illustrative`.
- `confirmed_by_user` is a real confirmation flag; automated test fixtures must state in their README that confirmation was simulated by the fixture author/test harness.
