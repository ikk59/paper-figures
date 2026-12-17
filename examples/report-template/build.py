# -*- coding: utf-8 -*-
"""Synthetic template-transfer example driven through compose_tools.py.

Runs the documented figure-compose gates in order:
brief gate -> contract validation -> style board -> wireframe -> variants ->
finalize (v1) -> hard checks with re-export -> transfer quality report.

All anchors, labels and evidence are synthetic and authored for this example;
confirmation gates are simulated by the example author/build script.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_REPO = ROOT.parents[1] if len(ROOT.parents) > 1 else ROOT
REPO = Path(os.environ.get("PAPER_FIGURES_REPO", str(DEFAULT_REPO)))
COMPOSE_TOOLS = Path(os.environ.get(
    "FIGURE_COMPOSE_TOOLS", str(REPO / "skills" / "figure-compose" / "scripts" / "compose_tools.py")))
FIG_CLI = REPO / "skills" / "figure-compose" / "scripts" / "fig_cli.py"
VARIANT = "v1"


def pick_font() -> str:
    """Return an installed sans-serif family; the scratch copy records the chosen family."""
    try:
        import tkinter
        import tkinter.font as tkfont

        root = tkinter.Tk()
        root.withdraw()
        names = list(tkfont.families(root))
        root.destroy()
    except Exception:
        return "Arial"
    for preferred in ("Arial", "Helvetica", "Liberation Sans", "DejaVu Sans", "Segoe UI", "Calibri"):
        if preferred in names:
            return preferred
    return "Arial"


def prepare_contracts() -> str:
    """Substitute the probed font into the scratch style contract when needed."""
    style_path = ROOT / "contracts" / "style_tokens.json"
    style = json.loads(style_path.read_text(encoding="utf-8"))
    font = pick_font()
    if style["fonts"]["family"] != font:
        style["fonts"]["family"] = font
        style["fonts"]["fallbacks"] = [f for f in ("Arial", "Helvetica", "Liberation Sans", "DejaVu Sans")
                                       if f != font]
        style_path.write_text(json.dumps(style, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return font


def run_step(label: str, args: list[str]) -> None:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    p = subprocess.run([sys.executable, *args], cwd=str(ROOT), env=env, capture_output=True, text=True,
                       timeout=600)
    if p.returncode != 0:
        print(f"STEP FAILED [{label}] exit {p.returncode}", file=sys.stderr)
        print(p.stdout[-2500:], file=sys.stderr)
        print(p.stderr[-2500:], file=sys.stderr)
        raise SystemExit(p.returncode)


def main() -> int:
    if not COMPOSE_TOOLS.is_file() or not FIG_CLI.is_file():
        print(f"compose_tools/fig_cli not found under {REPO}; set PAPER_FIGURES_REPO", file=sys.stderr)
        return 2
    font = prepare_contracts()

    style = "contracts/style_tokens.json"
    layout = "contracts/layout_skeleton.json"
    content = "contracts/content.json"
    steps = [
        ("check-brief", [str(COMPOSE_TOOLS), "check-brief", "--brief", "reference/brief.md"]),
        ("validate", [str(COMPOSE_TOOLS), "validate", "--style", style, "--layout", layout, "--content", content,
                      "--report", "review/contracts_report.json", "--write-accessibility"]),
        ("styleboard", [str(COMPOSE_TOOLS), "styleboard", "--style", style, "--out", "out"]),
        ("wireframe", [str(COMPOSE_TOOLS), "wireframe", "--layout", layout, "--content", content, "--out", "out"]),
        ("variants", [str(COMPOSE_TOOLS), "variants", "--style", style, "--layout", layout, "--content", content,
                      "--out", "out"]),
        ("finalize", [str(COMPOSE_TOOLS), "finalize", "--project", ".", "--variant", VARIANT,
                      "--figure-id", "report-template", "--title", "Synthetic rain-garden service workflow"]),
        ("check", [str(FIG_CLI), "check", ".", "--reexport", "--json-out", "review/final_check.json"]),
        ("report", [str(COMPOSE_TOOLS), "report", "--project", ".", "--variant", VARIANT]),
    ]
    for label, args in steps:
        run_step(label, args)

    manifest = json.loads((ROOT / "figure_manifest.json").read_text(encoding="utf-8"))
    quality = json.loads((ROOT / "review" / "transfer_quality_report.json").read_text(encoding="utf-8"))
    ok = (manifest.get("checks", {}).get("overall") == "pass"
          and int(manifest.get("checks", {}).get("hard_failures", 1)) == 0
          and bool(quality.get("token_exact_hit"))
          and bool(quality.get("layout_check", {}).get("ok"))
          and bool(quality.get("content_check", {}).get("ok")))
    summary = {
        "ok": ok,
        "example": "report-template",
        "font": font,
        "selected_variant": VARIANT,
        "hard_checks": manifest.get("checks", {}).get("overall"),
        "hard_failures": manifest.get("checks", {}).get("hard_failures"),
        "token_exact_hit": quality.get("token_exact_hit"),
        "layout_ok": quality.get("layout_check", {}).get("ok"),
        "content_ok": quality.get("content_check", {}).get("ok"),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
