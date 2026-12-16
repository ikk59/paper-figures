# -*- coding: utf-8 -*-
"""End-to-end figure-compose tests on a freshly authored synthetic fixture.

Requires draw.io Desktop CLI and Pillow. Run via:
    uv run --python 3.12 --with pillow --with matplotlib --with numpy --with pypdf python figure-kit/tests/run_compose_tests.py
"""
from __future__ import annotations

import os as _os
import sys as _sys

_os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
_sys.dont_write_bytecode = True

import html
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
KIT_ROOT = TESTS_DIR.parent
REPO_ROOT = KIT_ROOT.parent
SKILL = REPO_ROOT / "skills" / "figure-compose"
TOOLS = SKILL / "scripts" / "compose_tools.py"
sys.path.insert(0, str(KIT_ROOT))
sys.path.insert(0, str(TESTS_DIR))

import _support  # noqa: E402
from figure_kit.checks import DrawioDoc, run_checks  # noqa: E402
from figure_kit.export import doctor  # noqa: E402

FAILS: list[str] = []
NOTES: dict = {}


def check(cond: bool, msg: str) -> None:
    if not cond:
        FAILS.append(msg)


def _run(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run([sys.executable, str(TOOLS), *args], cwd=str(cwd) if cwd else None,
                          capture_output=True, text=True, timeout=300, env=env)


def main() -> int:
    info = doctor()
    NOTES["doctor_status"] = info["status"]
    if info["status"] != "ok":
        FAILS.append("draw.io Desktop CLI is required for compose tests")
    if not info["dependencies"].get("PIL", {}).get("present"):
        FAILS.append("Pillow is required for compose image checks")
    if FAILS:
        print(json.dumps({"ok": False, "test": "compose", "failures": FAILS, "notes": NOTES}, ensure_ascii=False, indent=2))
        return 1

    tmp = Path(tempfile.mkdtemp(prefix="figure-compose-"))

    # 0) Gate: missing brief sections must stop before rendering/finalizing.
    incomplete = tmp / "incomplete"
    _support.write_contract_fixture(incomplete, with_brief=False)
    (incomplete / "reference" / "brief.md").write_text("# Brief\n\n## 1. Story\nOnly a story.\n", encoding="utf-8")
    rb = _run(["check-brief", "--brief", str(incomplete / "reference" / "brief.md")])
    check(rb.returncode == 1 and "missing brief section" in rb.stdout, "check-brief should reject an incomplete brief")
    rf = _run(["finalize", "--project", str(incomplete), "--variant", "v1"])
    check(rf.returncode == 2 and "BRIEF GATE FAILED" in rf.stderr,
          f"finalize should refuse an incomplete brief (exit {rf.returncode})")
    check(not (incomplete / "figure.drawio").exists(), "incomplete brief must not render/finalize")
    NOTES["missing_brief_gate"] = rf.returncode

    # 1) Fixture + brief/contracts validation
    proj = tmp / "synthetic-demo"
    paths = _support.write_contract_fixture(proj)
    r = _run(["check-brief", "--brief", str(paths["brief"])])
    check(r.returncode == 0, f"valid brief failed gate: {r.stdout} {r.stderr}")
    (proj / "review").mkdir(exist_ok=True)
    r = _run(["validate", "--style", str(paths["style"]), "--layout", str(paths["layout"]),
              "--content", str(paths["content"]), "--report", str(proj / "review" / "contracts_report.json"),
              "--write-accessibility"])
    check(r.returncode == 0, f"contracts validation failed: {r.stdout[-800:]} {r.stderr[-500:]}")
    rep_path = proj / "review" / "contracts_report.json"
    if rep_path.is_file():
        rep = json.loads(rep_path.read_text(encoding="utf-8"))
        check(rep["ok"] and not rep["schema_errors"]["style"] and not rep["schema_errors"]["layout"] and
              not rep["schema_errors"]["content"], "schema validation errors present")
        check(all(x["pass"] for x in rep["accessibility"]["contrast_results"]) and
              all(x["pass"] for x in rep["accessibility"]["grayscale_results"]),
              "fixture accessibility checks should pass")

    # 2) Style board + wireframe gates
    r = _run(["styleboard", "--style", str(paths["style"]), "--out", str(proj / "out")])
    check(r.returncode == 0 and all((proj / "out" / f"style_board.{ext}").is_file() for ext in ("drawio", "png", "svg", "json")),
          f"style board outputs missing: {r.stdout[-500:]} {r.stderr[-300:]}")
    r = _run(["wireframe", "--layout", str(paths["layout"]), "--content", str(paths["content"]), "--out", str(proj / "out")])
    check(r.returncode == 0 and all((proj / "out" / f"wireframe.{ext}").is_file() for ext in ("drawio", "png", "svg", "json")),
          f"wireframe outputs missing: {r.stdout[-500:]} {r.stderr[-300:]}")
    from PIL import Image
    with Image.open(proj / "out" / "style_board.png") as im:
        NOTES["style_board_png"] = list(im.size)
    with Image.open(proj / "out" / "wireframe.png") as im:
        NOTES["wireframe_png"] = list(im.size)

    # 3) Variants + review evidence
    r = _run(["variants", "--style", str(paths["style"]), "--layout", str(paths["layout"]),
              "--content", str(paths["content"]), "--out", str(proj / "out")])
    check(r.returncode == 0, f"variants failed: {r.stdout[-500:]} {r.stderr[-500:]}")
    variants_path = proj / "out" / "variants.json"
    if variants_path.is_file():
        variants = json.loads(variants_path.read_text(encoding="utf-8"))["variants"]
        check(len(variants) == 3, f"expected 3 variants, got {len(variants)}")
        for v in variants:
            for fmt in ("drawio", "png", "svg"):
                check((proj / "out" / f"{v['variant']}.{fmt}").is_file(), f"missing variant file {v['variant']}.{fmt}")
        NOTES["variants"] = [v["variant"] for v in variants]
    _support.write_json(proj / "review" / "defects.json", {
        "case": "synthetic-demo automated fixture",
        "how_reviewed": "Automated export and geometry checks; bbox coordinates are in 960x540 page space.",
        "rounds": [{
            "round": 1,
            "artifacts": ["out/style_board.png", "out/wireframe.png", "out/v1.png", "out/v2.png", "out/v3.png"],
            "defects": [{
                "id": "D1", "variant": "v1", "severity": "minor", "bbox": [40, 110, 880, 382],
                "finding": "Lower panel area is intentionally left as whitespace for readability.",
                "evidence": "out/v1.png and out/wireframe.png.", "action": "preserve", "status": "accepted",
                "resolution": "Kept; all slots remain inside safe margins.",
            }],
        }],
        "critical_defects_found": 0,
        "selected_variant": "v1",
        "selection_reason": "v1 keeps the declared role colors, reading order and exact labels.",
    })
    _support.write_json(proj / "review" / "preserve_revision.json", {
        "preserve": [{
            "id": "P1", "item": "Palette roles, 16:9 geometry and reading order",
            "evidence": "contracts/style_tokens.json; contracts/layout_skeleton.json; out/style_board.png",
        }],
        "revisions": [{
            "kind": "label", "target": "m_title", "value": "Synthetic pipeline demo",
            "note": "Confirmed in the synthetic content contract.",
        }],
        "selected_variant": "v1",
    })

    # 4) Finalize, hard checks, quality report
    r = _run(["finalize", "--project", str(proj), "--variant", "v1"])
    check(r.returncode == 0, f"finalize failed: {r.stdout[-700:]} {r.stderr[-700:]}")
    if r.returncode == 0:
        manifest = json.loads((proj / "figure_manifest.json").read_text(encoding="utf-8"))
        check(manifest["mode"] == "compose", "manifest mode should be compose")
        check(manifest["checks"]["overall"] == "pass" and manifest["checks"]["hard_failures"] == 0,
              "final manifest checks not pass")
        for fmt in ("png", "svg", "pdf"):
            check((proj / "exports" / f"figure.{fmt}").is_file(), f"missing final export figure.{fmt}")
        for key in ("styles", "layout", "content"):
            ref = manifest.get(key)
            check(bool(ref and ref.get("sha256") and ref.get("path", "").startswith("contracts/")),
                  f"compose contract reference '{key}' incomplete")
        doc = DrawioDoc(proj / "figure.drawio")
        values = {html.unescape(c["value"]) for c in doc.cells}
        content = json.loads(paths["content"].read_text(encoding="utf-8"))
        missing = [lab for lab in content["labels_exact"] if lab not in values]
        check(not missing, f"labels_exact missing from final drawio: {missing}")
        with Image.open(proj / "exports" / "figure.png") as im:
            NOTES["final_png"] = list(im.size)
            check(im.size == (1922, 1082), f"final PNG size {im.size} != (1922, 1082)")
        readme = (proj / "README.md").read_text(encoding="utf-8") if (proj / "README.md").is_file() else ""
        check("figure_manifest.json" in readme and "v1" in readme, "README content incomplete")
        check(not any(p.is_dir() and p.name == ".venv" for p in proj.rglob(".venv")), "unexpected .venv in project")
        hc = run_checks(proj, manifest, export_files={fmt: proj / "exports" / f"figure.{fmt}" for fmt in ("png", "svg", "pdf")},
                        run_reexport=True)
        check(hc["overall"] == "pass", "independent run_checks not pass")
        r = _run(["report", "--project", str(proj), "--variant", "v1",
                  "--visual-reviewed", "Automated acceptance check of synthetic v1 export, style board and wireframe."])
        check(r.returncode == 0, f"quality report failed: {r.stdout[-600:]} {r.stderr[-400:]}")
        qr_path = proj / "review" / "transfer_quality_report.json"
        if qr_path.is_file():
            qr = json.loads(qr_path.read_text(encoding="utf-8"))
            check(qr["token_exact_hit"] and qr["layout_check"]["ok"] and qr["content_check"]["ok"],
                  "quality report checks not all true")
            check(qr["visual_review"]["status"] == "inspected", "visual review evidence not recorded")
            NOTES["quality_report"] = {
                "token_exact_hit": qr["token_exact_hit"], "layout_ok": qr["layout_check"]["ok"],
                "content_ok": qr["content_check"]["ok"], "exact_labels": qr["content_check"]["exact_labels_in_text_cells"],
                "flow_edges": qr["layout_check"]["flow_edges"],
            }
        NOTES["manifest_checks"] = {"overall": manifest["checks"]["overall"],
                                    "hard_failures": manifest["checks"]["hard_failures"]}

    result = {"ok": not FAILS, "test": "compose", "failures": FAILS, "notes": NOTES, "temp_dir": str(proj)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    raise SystemExit(main())
