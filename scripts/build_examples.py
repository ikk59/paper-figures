# -*- coding: utf-8 -*-
"""Build the synthetic examples in a scratch directory and optionally refresh previews.

Examples are copied out of the source tree before building, so generated files
(``figure.drawio``, ``figure_manifest.json``, ``exports/``, ``out/``, ``_qa/``,
``.figure_kit/``) never appear in the repository.

Usage (from the repository root):
    python scripts/build_examples.py
    python scripts/build_examples.py --only minimal-api,paper-framework --out <scratch>
    python scripts/build_examples.py --previews
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

EXAMPLES = {
    "minimal-api": {
        "script": "build.py",
        "preview": "exports/figure.png",
        "description": "figure-kit Python API in one small script (640 x 360 figure).",
    },
    "paper-framework": {
        "script": "src/build.py",
        "preview": "exports/figure.png",
        "description": "Paper-style framework figure with figure-redraw building blocks (860 x 620).",
    },
    "report-template": {
        "script": "build.py",
        "preview": "exports/figure.png",
        "description": "figure-compose template transfer with contracts, gates and variants (960 x 540).",
    },
}


def child_env() -> dict[str, str]:
    env = dict(os.environ)
    kit = str(REPO_ROOT / "figure-kit")
    old = env.get("PYTHONPATH")
    env["PYTHONPATH"] = kit + (os.pathsep + old if old else "")
    env["PAPER_FIGURES_REPO"] = str(REPO_ROOT)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def parse_selection(raw: str | None) -> list[str]:
    if not raw:
        return list(EXAMPLES)
    names = [part.strip() for part in raw.split(",") if part.strip()]
    unknown = [name for name in names if name not in EXAMPLES]
    if unknown:
        raise SystemExit(f"unknown example(s): {', '.join(unknown)}; available: {', '.join(EXAMPLES)}")
    ordered: list[str] = []
    for name in names:
        if name not in ordered:
            ordered.append(name)
    return ordered


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default=None, help="comma-separated example ids (default: all)")
    ap.add_argument("--out", default=None,
                    help="scratch output directory (default: a new system temp directory)")
    ap.add_argument("--previews", action="store_true",
                    help="copy rebuilt preview PNGs to docs/previews/<id>.png")
    ap.add_argument("--list", action="store_true", help="list available examples and exit")
    args = ap.parse_args(argv)

    if args.list:
        for name, meta in EXAMPLES.items():
            print(f"{name}: {meta['description']}")
        return 0

    selected = parse_selection(args.only)
    out_root = Path(args.out).resolve() if args.out else Path(tempfile.mkdtemp(prefix="paper-figures-examples-"))
    out_root.mkdir(parents=True, exist_ok=True)

    env = child_env()
    results: list[dict] = []
    ok = True
    for name in selected:
        meta = EXAMPLES[name]
        src = REPO_ROOT / "examples" / name
        dst = out_root / name
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        script = dst / meta["script"]
        if not script.is_file():
            ok = False
            results.append({"id": name, "ok": False, "error": f"missing build script: {meta['script']}"})
            print(f"[FAIL] {name}: missing build script {meta['script']}", file=sys.stderr)
            continue
        proc = subprocess.run([sys.executable, str(script)], cwd=str(dst), env=env,
                              capture_output=True, text=True, timeout=900)
        entry: dict = {
            "id": name,
            "ok": proc.returncode == 0,
            "scratch_dir": str(dst),
            "outputs": {
                "drawio": str(dst / "figure.drawio"),
                "manifest": str(dst / "figure_manifest.json"),
                "exports": str(dst / "exports"),
            },
        }
        if proc.returncode != 0:
            ok = False
            entry["stdout_tail"] = proc.stdout[-1800:]
            entry["stderr_tail"] = proc.stderr[-1800:]
            print(f"[FAIL] {name} (exit {proc.returncode})", file=sys.stderr)
            print(proc.stdout[-1800:], file=sys.stderr)
            print(proc.stderr[-1800:], file=sys.stderr)
        else:
            preview_src = dst / meta["preview"]
            if args.previews:
                preview_dst = REPO_ROOT / "docs" / "previews" / f"{name}.png"
                preview_dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(preview_src, preview_dst)
                entry["preview"] = str(preview_dst)
            print(f"[ok] {name} -> {dst}")
        results.append(entry)

    summary = {"ok": ok, "out": str(out_root), "examples": results}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
