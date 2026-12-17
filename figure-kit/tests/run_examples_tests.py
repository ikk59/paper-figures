# -*- coding: utf-8 -*-
"""Build the synthetic public examples in a temp directory and validate them.

Requires draw.io Desktop CLI, Pillow, matplotlib and pypdf. Run via:
    uv run --python 3.12 --with pillow --with matplotlib --with numpy --with pypdf python figure-kit/tests/run_examples_tests.py
"""
from __future__ import annotations

import os as _os
import sys as _sys

_os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
_sys.dont_write_bytecode = True

import json
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
KIT_ROOT = TESTS_DIR.parent
REPO_ROOT = KIT_ROOT.parent
sys.path.insert(0, str(KIT_ROOT))

from figure_kit.export import doctor  # noqa: E402

EXAMPLE_IDS = ["minimal-api", "paper-framework", "report-template"]
EXPECTED_PREVIEW_SIZE = {
    "minimal-api": (1282, 722),
    "paper-framework": (1722, 1242),
    "report-template": (1922, 1082),
}
FAILS: list[str] = []
NOTES: dict = {}


def check(cond: bool, msg: str) -> None:
    if not cond:
        FAILS.append(msg)


def png_size(path: Path) -> tuple[int, int] | None:
    try:
        head = path.read_bytes()[:24]
        if head[:8] != b"\x89PNG\r\n\x1a\n":
            return None
        return struct.unpack(">II", head[16:24])
    except OSError:
        return None


def check_no_generated_files_under_examples() -> None:
    examples = REPO_ROOT / "examples"
    bad_dirs = {"exports", "out", ".figure_kit", "_qa", "_work"}
    bad_names = {"figure_manifest.json", "figure.drawio", "contracts_report.json", "final_check.json",
                 "transfer_quality_report.json", "variants.json"}
    for p in examples.rglob("*"):
        rel = p.relative_to(REPO_ROOT).as_posix()
        if p.is_dir() and p.name in bad_dirs:
            FAILS.append(f"generated directory present in example source: {rel}")
        elif p.is_file() and p.name in bad_names:
            FAILS.append(f"generated file present in example source: {rel}")


def main() -> int:
    # 1) Source-side checks that do not need rendering.
    actual = sorted(p.name for p in (REPO_ROOT / "examples").iterdir() if p.is_dir())
    check(actual == EXAMPLE_IDS, f"unexpected examples directory set: {actual}")
    for ex in EXAMPLE_IDS:
        readme = REPO_ROOT / "examples" / ex / "README.md"
        text = readme.read_text(encoding="utf-8") if readme.is_file() else ""
        check(readme.is_file() and "Synthetic" in text and "illustrative" in text.lower(),
              f"example README missing synthetic/illustrative statement: examples/{ex}/README.md")
        preview = REPO_ROOT / "docs" / "previews" / f"{ex}.png"
        check(preview.is_file(), f"missing whitelisted preview: docs/previews/{ex}.png")
        if preview.is_file():
            size = png_size(preview)
            check(size == EXPECTED_PREVIEW_SIZE[ex],
                  f"preview size {size} != {EXPECTED_PREVIEW_SIZE[ex]} for {ex}")
            NOTES.setdefault("previews", {})[ex] = list(size) if size else None
    check_no_generated_files_under_examples()

    # 2) Rendering prerequisites.
    info = doctor()
    NOTES["doctor_status"] = info["status"]
    if info["status"] != "ok":
        FAILS.append("draw.io Desktop CLI is required for examples tests")
    for mod in ("PIL", "matplotlib", "pypdf"):
        if not info["dependencies"].get(mod, {}).get("present"):
            FAILS.append(f"required optional package missing: {mod}")
    if FAILS:
        print(json.dumps({"ok": False, "test": "examples", "failures": FAILS, "notes": NOTES},
                         ensure_ascii=False, indent=2))
        return 1

    # 3) Build all examples in a scratch directory.
    work = Path(tempfile.mkdtemp(prefix="paper-figures-examples-test-"))
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    p = subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "build_examples.py"), "--out", str(work)],
                       capture_output=True, text=True, timeout=1800, env=env)
    check(p.returncode == 0, f"build_examples failed (exit {p.returncode}): {p.stdout[-1200:]} {p.stderr[-1200:]}")
    if p.returncode != 0:
        print(json.dumps({"ok": False, "test": "examples", "failures": FAILS, "notes": NOTES,
                          "temp_dir": str(work)}, ensure_ascii=False, indent=2))
        return 1

    manifests = {}
    for ex in EXAMPLE_IDS:
        root = work / ex
        manifest_path = root / "figure_manifest.json"
        check((root / "figure.drawio").is_file(), f"{ex}: missing figure.drawio")
        check(manifest_path.is_file(), f"{ex}: missing figure_manifest.json")
        for fmt in ("png", "svg", "pdf"):
            check((root / "exports" / f"figure.{fmt}").is_file(), f"{ex}: missing exports/figure.{fmt}")
        if not manifest_path.is_file():
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifests[ex] = manifest
        checks = manifest.get("checks") or {}
        check(checks.get("overall") == "pass" and int(checks.get("hard_failures", 1)) == 0,
              f"{ex}: manifest checks not pass ({checks.get('overall')}, hard failures={checks.get('hard_failures')})")
        NOTES.setdefault("checks", {})[ex] = {"overall": checks.get("overall"),
                                             "hard_failures": checks.get("hard_failures"),
                                             "warnings": checks.get("warnings")}

    if "minimal-api" in manifests:
        m = manifests["minimal-api"]
        check(m.get("mode") == "new", "minimal-api: mode should be new")
        check((m.get("template") or {}).get("page_size") == [640, 360], "minimal-api: page_size should be [640, 360]")
        check((m.get("template") or {}).get("expected_image_cells") == 1, "minimal-api: expected_image_cells should be 1")
        png = png_size(work / "minimal-api" / "exports" / "figure.png")
        check(png == (1282, 722), f"minimal-api: PNG size {png} != (1282, 722)")

    if "paper-framework" in manifests:
        m = manifests["paper-framework"]
        check(m.get("mode") == "new", "paper-framework: mode should be new")
        check((m.get("template") or {}).get("page_size") == [860, 620],
              "paper-framework: page_size should be [860, 620]")
        check((m.get("data") or {}).get("source") == "illustrative", "paper-framework: data.source should be illustrative")
        formulas = m.get("formulas") or []
        check(any(f.get("id") == "score" and f.get("status") == "needs_review" for f in formulas),
              "paper-framework: formula score with needs_review missing")
        asset_names = sorted(a.get("name") for a in m.get("assets") or [])
        expected_assets = sorted(["sensor_icon.svg", "gateway_icon.svg", "records_icon.svg", "model_icon.svg",
                                  "review_icon.svg", "formula_score.svg"])
        check(asset_names == expected_assets, f"paper-framework: assets {asset_names} != {expected_assets}")
        obj_ids = {o.get("id") for o in m.get("objects") or []}
        for needed in ["title", "vlabel_band_collect", "vlabel_band_model", "vlabel_band_review",
                       "formula_score", "bar_1", "bar_5", "matrix_r1_c1", "matrix_r4_c4"]:
            check(needed in obj_ids, f"paper-framework: expected object id missing: {needed}")
        png = png_size(work / "paper-framework" / "exports" / "figure.png")
        check(png == (1722, 1242), f"paper-framework: PNG size {png} != (1722, 1242)")

    if "report-template" in manifests:
        m = manifests["report-template"]
        check(m.get("mode") == "compose", "report-template: mode should be compose")
        check((m.get("template") or {}).get("page_size") == [960, 540],
              "report-template: page_size should be [960, 540]")
        for key in ("styles", "layout", "content"):
            ref = m.get(key) or {}
            check(bool(ref.get("sha256")) and str(ref.get("path", "")).startswith("contracts/"),
                  f"report-template: contract ref '{key}' incomplete")
        qr_path = work / "report-template" / "review" / "transfer_quality_report.json"
        check(qr_path.is_file(), "report-template: missing transfer_quality_report.json")
        if qr_path.is_file():
            qr = json.loads(qr_path.read_text(encoding="utf-8"))
            check(bool(qr.get("token_exact_hit")), "report-template: token_exact_hit should be true")
            check(bool((qr.get("layout_check") or {}).get("ok")), "report-template: layout_check not ok")
            check(bool((qr.get("content_check") or {}).get("ok")), "report-template: content_check not ok")
            NOTES["quality_report"] = {
                "token_exact_hit": qr.get("token_exact_hit"),
                "layout_ok": (qr.get("layout_check") or {}).get("ok"),
                "content_ok": (qr.get("content_check") or {}).get("ok"),
                "exact_labels": (qr.get("content_check") or {}).get("exact_labels_in_text_cells"),
                "flow_edges": (qr.get("layout_check") or {}).get("flow_edges"),
            }
        for name in ("style_board", "wireframe", "v1", "v2", "v3"):
            check((work / "report-template" / "out" / f"{name}.png").is_file(),
                  f"report-template: missing out/{name}.png")
        for name in ("contracts_report.json", "final_check.json"):
            check((work / "report-template" / "review" / name).is_file(),
                  f"report-template: missing review/{name}")
        png = png_size(work / "report-template" / "exports" / "figure.png")
        check(png == (1922, 1082), f"report-template: PNG size {png} != (1922, 1082)")

    check_no_generated_files_under_examples()
    result = {"ok": not FAILS, "test": "examples", "failures": FAILS, "notes": NOTES, "temp_dir": str(work)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    raise SystemExit(main())
