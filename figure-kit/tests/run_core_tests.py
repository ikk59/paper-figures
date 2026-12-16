# -*- coding: utf-8 -*-
"""Core, dependency-free tests for figure-kit and the bundled skills.

Run from the repository root:
    python figure-kit/tests/run_core_tests.py
"""
from __future__ import annotations

import os as _os
import sys as _sys

_os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
_sys.dont_write_bytecode = True

import copy
import hashlib
import json
import sys
import tempfile
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
KIT_ROOT = TESTS_DIR.parent
REPO_ROOT = KIT_ROOT.parent
sys.path.insert(0, str(KIT_ROOT))
sys.path.insert(0, str(TESTS_DIR))

import _support  # noqa: E402
from figure_kit.builder import DrawioBuilder  # noqa: E402
from figure_kit.checks import DrawioDoc, structural_checks  # noqa: E402
from figure_kit.contracts import load_schema, validate_contracts, validate_schema  # noqa: E402
from figure_kit.manifest import FigureProject, SourceModifiedError, sha256_file  # noqa: E402
from figure_kit.routing import route_slots  # noqa: E402

FAILS: list[str] = []
CHECKS = 0


def check(cond: bool, msg: str) -> None:
    global CHECKS
    CHECKS += 1
    if not cond:
        FAILS.append(msg)


def test_builder(tmp: Path) -> None:
    b = DrawioBuilder(300, 200, diagram_id="unit", diagram_name="Unit")
    tid = b.text(20, 20, 120, 20, "A & B < C > D")
    rid = b.rich_text(20, 50, 120, 20, "<b>Bold</b> &amp; <i>italic</i>")
    b.vtext(150, 100, 160, 12, "Rotated label", fs=9, bold=True)
    with b.group("grp_test", 10, 100, 80, 60):
        b.rect(20, 110, 30, 20, fill="#FFFFFF", value="inside", hint="inside_rect")
        b.edge([(20, 140), (50, 160)], end="block")
    out = b.save(tmp / "unit.drawio")
    doc = DrawioDoc(out)
    vals = {c["id"]: c["value"] for c in doc.cells}
    check(vals.get(tid) == "A &amp; B &lt; C &gt; D", f"plain text escaping wrong: {vals.get(tid)!r}")
    check(vals.get(rid) == "<b>Bold</b> &amp; <i>italic</i>", f"rich text value wrong: {vals.get(rid)!r}")
    vt = next(c for c in doc.cells if c["id"].startswith("lbl_rotated_label"))
    check(vt["geometry"]["width"] == 160 and vt["geometry"]["height"] == 12 and vt["style_map"].get("rotation") == "270",
          "vtext geometry/rotation not swapped as required")
    check(doc.by_id["grp_test"].get("geometry") is not None, "group cell missing")
    inside = doc.by_id.get("box_inside_rect")
    check(inside is not None and inside["parent"] == "grp_test" and inside["geometry"]["x"] == 10 and inside["geometry"]["y"] == 10,
          f"group child coordinates not parent-relative: {inside and inside['geometry']}")
    items, _ = structural_checks(out)
    bad = [i for i in items if i["severity"] == "hard" and i["status"] == "fail"]
    check(not bad, f"structural checks failed on synthetic builder doc: {bad}")

    for badid in ("ok id", "1", "grp_test"):
        try:
            b.text(0, 0, 10, 10, "x", id=badid)
            check(False, f"id '{badid}' should be rejected")
        except ValueError:
            check(True, "")


def test_contracts() -> None:
    style = _support.style_tokens()
    layout = _support.layout_skeleton()
    content = _support.content_fixture()
    rep = validate_contracts(style, layout, content, update_accessibility=True)
    check(rep["ok"] and not rep["errors"], f"synthetic contracts should validate cleanly: {rep['errors']}")
    check(not rep["warnings"], f"synthetic contracts should have no warnings: {rep['warnings']}")
    check(all(r["pass"] for r in rep["accessibility"]["contrast_results"]), "contrast checks should pass")
    check(all(r["pass"] for r in rep["accessibility"]["grayscale_results"]), "grayscale checks should pass")

    bad = copy.deepcopy(style)
    bad["color_roles"]["primary_accent"] = "#BBBBBB"
    rep_bad = validate_contracts(bad, layout, content)
    check(not rep_bad["ok"] and any("contrast" in e for e in rep_bad["errors"]), "low contrast should be an error")

    missing = copy.deepcopy(style)
    del missing["color_roles"]["warning"]
    rep_schema = validate_contracts(missing, layout, content)
    check(not rep_schema["ok"] and rep_schema["schema_errors"]["style"], "missing color role should fail schema")

    bad_layout = copy.deepcopy(layout)
    bad_layout["flow"].append({"id": "bad", "from": "slot_nope", "to": "slot_build"})
    rep_l = validate_contracts(style, bad_layout, content)
    check(not rep_l["ok"] and any("unknown slot" in e for e in rep_l["errors"]), "flow to unknown slot should error")

    bad_content = copy.deepcopy(content)
    bad_content["modules"][1]["slot_id"] = "slot_missing"
    rep_c = validate_contracts(style, layout, bad_content)
    check(not rep_c["ok"] and any("slot_id 'slot_missing'" in e for e in rep_c["errors"]),
          "module unknown slot should error")

    capacity = copy.deepcopy(content)
    extra = copy.deepcopy(capacity["modules"][1])
    extra["id"] = "m_extra"
    extra["label"] = "Extra module"
    capacity["modules"].append(extra)
    capacity["labels_exact"].append("Extra module")
    rep_cap = validate_contracts(style, layout, capacity)
    check(rep_cap["ok"] and any(w.startswith("slot 'slot_input':") for w in rep_cap["warnings"]),
          "slot over-capacity should warn, not error")
    check(any(w["scope"] == "slot_items" and w["id"] == "slot_input" for w in rep_cap["capacity"]["warnings"]),
          "capacity warning detail missing")

    bad_label = copy.deepcopy(content)
    bad_label["labels_exact"].append("A label that does not exist")
    rep_lab = validate_contracts(style, layout, bad_label)
    check(not rep_lab["ok"] and any("does not occur" in e for e in rep_lab["errors"]),
          "unmatched exact label should error")

    unconfirmed = copy.deepcopy(content)
    unconfirmed["confirmed_by_user"] = False
    rep_u = validate_contracts(style, layout, unconfirmed)
    check(any("confirmed_by_user" in w for w in rep_u["warnings"]), "unconfirmed content should warn")

    for name in ("style", "layout", "content", "manifest"):
        schema = load_schema(name)
        check(str(schema.get("$id", "")).startswith("urn:figure-kit:schemas:"), f"{name} schema $id is not public/stable")
    check(validate_schema(_support.content_fixture(), load_schema("content")) == [], "raw schema validation failed")


def test_manifest_protection(tmp: Path) -> None:
    root = tmp / "proj"
    root.mkdir()
    (root / "src").mkdir()
    (root / "src" / "build.py").write_text("# synthetic test build\n", encoding="utf-8")
    b = DrawioBuilder(200, 100, diagram_id="p", diagram_name="P")
    b.rect(10, 10, 80, 30, fill="#EEEEEE", value="x", hint="box_x")
    drawio = root / "figure.drawio"
    proj = FigureProject(root)
    proj.prepare_build(drawio)
    manifest = proj.commit_build(b, drawio, figure_id="p", title="P", mode="new", data={"source": "none", "files": []},
                                 build_script=root / "src" / "build.py", template={"page_size": [200, 100], "export_scale": 2})
    check(validate_schema(manifest, load_schema("manifest")) == [], "manifest schema validation failed")
    h1 = sha256_file(drawio)
    check(manifest["checksums"]["last_generated_drawio_sha256"] == h1, "manifest generated hash mismatch")
    with open(drawio, "a", encoding="utf-8") as fh:
        fh.write("\n<!-- tamper -->\n")
    try:
        proj.guard_drawio(drawio, force=False)
        check(False, "guard should refuse tampered drawio")
    except SourceModifiedError:
        check(True, "")
    prep = proj.prepare_build(drawio, force=True)
    check(prep["backup"] is not None and Path(prep["backup"]).is_dir(), "backup not created")
    b2 = DrawioBuilder(200, 100, diagram_id="p", diagram_name="P")
    b2.rect(20, 20, 80, 30, fill="#EEEEEE", value="y", hint="box_y")
    proj.commit_build(b2, drawio, figure_id="p", title="P", mode="edit", data={"source": "none", "files": []},
                      build_script=root / "src" / "build.py", template={"page_size": [200, 100], "export_scale": 2})
    h2 = sha256_file(drawio)
    check(h2 != h1, "commit did not change drawio")
    proj.rollback()
    check(sha256_file(drawio) == sha256_file(Path(prep["backup"]) / "files" / "figure.drawio"),
          "rollback did not restore backup")
    check(FigureProject(root).manifest["checksums"]["last_generated_drawio_sha256"] == h1,
          "manifest not restored on rollback")


def test_routing() -> None:
    a = [58, 160, 224, 70]
    b = [58, 252, 224, 50]
    c = [58, 314, 224, 50]
    d = [350, 168, 240, 78]
    p1 = route_slots(a, b, [c])
    check(p1 == [(170.0, 230.0), (170.0, 252.0)], f"direct route unexpected: {p1}")
    p2 = route_slots(a, c, [b])
    check(len(p2) == 4 and p2[1][0] < 58, f"stacked route should detour left corridor: {p2}")
    p3 = route_slots(b, d, [a, c, a])
    check(len(p3) == 4 and p3[0][0] == 282 and p3[-1][0] == 350 and abs(p3[1][0] - 316.0) < 0.1,
          f"right gutter route unexpected: {p3}")


def _tree_hashes(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
            out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def test_vendor_sync_and_skill_files() -> None:
    src = _tree_hashes(KIT_ROOT / "figure_kit")
    check(len(src) >= 16, f"unexpected figure_kit file count: {len(src)}")
    for skill in ("figure-redraw", "figure-compose"):
        base = REPO_ROOT / "skills" / skill
        vend = _tree_hashes(base / "scripts" / "figure_kit")
        check(vend == src, f"vendored figure_kit in {skill} is not hash-identical to authoritative source")
        check((base / "SKILL.md").is_file(), f"missing SKILL.md for {skill}")
        check((base / "LICENSE").is_file(), f"missing LICENSE in skill {skill}")
        root_license = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
        check((base / "LICENSE").read_text(encoding="utf-8") == root_license, f"{skill}/LICENSE differs from root LICENSE")
    check(not (KIT_ROOT / "figure_kit" / "SKILL.md").exists(), "figure_kit must not be a skill")
    check((REPO_ROOT / "THIRD_PARTY_NOTICES.md").is_file(), "THIRD_PARTY_NOTICES.md missing")
    check((REPO_ROOT / "PROVENANCE.md").is_file(), "PROVENANCE.md missing")
    check((REPO_ROOT / "LICENSE").is_file(), "root LICENSE missing")


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="figure-kit-core-"))
    for fn, args in (
        (test_builder, (tmp,)),
        (test_contracts, ()),
        (test_manifest_protection, (tmp,)),
        (test_routing, ()),
        (test_vendor_sync_and_skill_files, ()),
    ):
        try:
            fn(*args)
        except Exception as exc:
            import traceback
            FAILS.append(f"{fn.__name__} crashed: {type(exc).__name__}: {exc}\n{traceback.format_exc()}")
    print(json.dumps({"ok": not FAILS, "test": "core", "checks": CHECKS, "failures": FAILS,
                      "temp_dir": str(tmp)}, ensure_ascii=False, indent=2))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    raise SystemExit(main())
