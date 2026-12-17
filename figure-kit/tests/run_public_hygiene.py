# -*- coding: utf-8 -*-
"""Public-release hygiene checks: no private paths, snapshots, binaries or stray licenses.

Run from anywhere:
    python figure-kit/tests/run_public_hygiene.py --root .
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
DEFAULT_ROOT = TESTS_DIR.parent.parent
SELF_REL = "figure-kit/tests/run_public_hygiene.py"

REQUIRED = [
    "LICENSE", "THIRD_PARTY_NOTICES.md", "PROVENANCE.md", "README.md", ".gitignore",
    "figure-kit/README.md",
    "figure-kit/figure_kit/__init__.py", "figure-kit/figure_kit/cli.py",
    "figure-kit/figure_kit/builder.py", "figure-kit/figure_kit/checks.py",
    "figure-kit/figure_kit/contracts.py", "figure-kit/figure_kit/design.py",
    "figure-kit/figure_kit/export.py", "figure-kit/figure_kit/manifest.py",
    "figure-kit/figure_kit/presets.py", "figure-kit/figure_kit/routing.py",
    "figure-kit/figure_kit/visual.py", "figure-kit/figure_kit/__main__.py",
    "figure-kit/figure_kit/schemas/style_tokens.schema.json",
    "figure-kit/figure_kit/schemas/layout_skeleton.schema.json",
    "figure-kit/figure_kit/schemas/content.schema.json",
    "figure-kit/figure_kit/schemas/figure_manifest.schema.json",
    "skills/figure-redraw/LICENSE", "skills/figure-redraw/SKILL.md",
    "skills/figure-redraw/scripts/fig_cli.py", "skills/figure-redraw/scripts/figure_kit/__init__.py",
    "skills/figure-compose/LICENSE", "skills/figure-compose/SKILL.md",
    "skills/figure-compose/scripts/compose_tools.py", "skills/figure-compose/scripts/fig_cli.py",
    "skills/figure-compose/scripts/figure_kit/__init__.py",
    "scripts/sync-figure-kit.ps1",
    "scripts/build_examples.py",
    "examples/README.md",
    "examples/minimal-api/README.md", "examples/minimal-api/build.py",
    "examples/minimal-api/assets/icon_pipeline.svg",
    "examples/paper-framework/README.md", "examples/paper-framework/src/build.py",
    "examples/paper-framework/src/formulas.json", "examples/paper-framework/src/labels.json",
    "examples/paper-framework/data/bars.json", "examples/paper-framework/data/matrix.json",
    "examples/report-template/README.md", "examples/report-template/build.py",
    "examples/report-template/reference/brief.md",
    "examples/report-template/contracts/style_tokens.json",
    "examples/report-template/contracts/layout_skeleton.json",
    "examples/report-template/contracts/content.json",
    "examples/report-template/review/defects.json",
    "examples/report-template/review/preserve_revision.json",
    "docs/previews/minimal-api.png", "docs/previews/paper-framework.png",
    "docs/previews/report-template.png",
]

FORBIDDEN_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".drawio", ".pyc", ".pyo",
    ".zip", ".tar", ".gz", ".whl", ".exe", ".dll", ".so", ".dylib",
}
# Curated previews rebuilt from the synthetic examples by scripts/build_examples.py --previews.
# Every other binary/generated artifact remains rejected by FORBIDDEN_SUFFIXES.
ALLOWED_PREVIEWS = {
    "docs/previews/minimal-api.png",
    "docs/previews/paper-framework.png",
    "docs/previews/report-template.png",
}
FORBIDDEN_DIR_NAMES = {".venv", "venv", "__pycache__", "_qa", "_work", ".figure_kit", "node_modules", ".pytest_cache"}
ALLOWED_SKILLS = {"figure-redraw", "figure-compose"}
ALLOWED_EXAMPLES = {"minimal-api", "paper-framework", "report-template"}
EXAMPLE_FORBIDDEN_DIRS = {"exports", "out"}
EXAMPLE_FORBIDDEN_FILES = {
    "figure_manifest.json", "contracts_report.json", "final_check.json",
    "transfer_quality_report.json", "variants.json",
}
FORBIDDEN_TEXT = [
    (re.compile(r"agent-toolbox", re.I), "old toolbox name"),
    (re.compile(r"workflow-assets", re.I), "local workflow-assets reference"),
    (re.compile(r"requirements-v0\.2", re.I), "internal requirements reference"),
    (re.compile(r"fig3_redraw|fig3|Fig\.\s*3", re.I), "Fig. 3 reference"),
    (re.compile(r"workflow-transfer", re.I), "old example reference"),
    (re.compile(r"workflow notes", re.I), "local notes reference"),
    (re.compile(r"Elsevier", re.I), "publisher figure reference"),
    (re.compile(r"Obsidian", re.I), "knowledge-base reference"),
    (re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9._-]+"), "absolute Windows user path"),
    (re.compile(r"[A-Za-z]:\\Dev\\"), "absolute local development path"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "email address"),
    (re.compile(r"SPDX-License-Identifier:\s*(?!MIT\b)", re.I), "non-MIT SPDX identifier"),
]
LICENSE_FILES = {"LICENSE", "skills/figure-redraw/LICENSE", "skills/figure-compose/LICENSE"}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(DEFAULT_ROOT))
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    errors: list[str] = []
    files_scanned = 0
    if not root.is_dir():
        errors.append(f"root not found: {root}")
    else:
        rels: list[str] = []
        for p in sorted(root.rglob("*")):
            rel = p.relative_to(root).as_posix()
            parts = rel.split("/")
            if ".git" in parts or rel.startswith(".git/"):
                continue
            if rel == ".git":
                continue
            if p.is_symlink():
                errors.append(f"symlink not allowed: {rel}")
                continue
            if p.is_dir():
                if p.name in FORBIDDEN_DIR_NAMES:
                    errors.append(f"forbidden directory: {rel}")
                continue
            rels.append(rel)
            if p.name in FORBIDDEN_DIR_NAMES:
                errors.append(f"forbidden cache/workspace artifact: {rel}")
            if p.suffix.lower() in FORBIDDEN_SUFFIXES and rel not in ALLOWED_PREVIEWS:
                errors.append(f"binary/generated artifact not allowed in public source tree: {rel}")
            if p.name.upper().startswith("LICENSE") and rel not in LICENSE_FILES:
                errors.append(f"unexpected license file: {rel}")
            if rel in ALLOWED_PREVIEWS:
                if p.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
                    errors.append(f"whitelisted preview is not a PNG file: {rel}")
                files_scanned += 1
                continue
            if rel == SELF_REL:
                continue
            try:
                text = p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                errors.append(f"non-UTF-8/binary file not allowed: {rel}")
                continue
            files_scanned += 1
            for lineno, line in enumerate(text.splitlines(), 1):
                for pattern, label in FORBIDDEN_TEXT:
                    if pattern.search(line):
                        errors.append(f"{rel}:{lineno}: {label}: {line.strip()[:160]}")
                        break

        for rel in REQUIRED:
            if not (root / rel).is_file():
                errors.append(f"required file missing: {rel}")

        if (root / "figure-kit/examples").exists():
            errors.append("examples directory must live at repository root, unexpected: figure-kit/examples")
        examples_dir = root / "examples"
        if examples_dir.exists():
            if not examples_dir.is_dir() or not (examples_dir / "README.md").is_file():
                errors.append("examples directory must include README.md")
            else:
                actual_examples = sorted(p.name for p in examples_dir.iterdir() if p.is_dir())
                if actual_examples != sorted(ALLOWED_EXAMPLES):
                    errors.append(f"unexpected examples in public package: {actual_examples}")
                for ex in actual_examples:
                    ex_dir = examples_dir / ex
                    if not (ex_dir / "README.md").is_file():
                        errors.append(f"example missing README.md: examples/{ex}")
                    for bad_dir in sorted(EXAMPLE_FORBIDDEN_DIRS):
                        if (ex_dir / bad_dir).exists():
                            errors.append(f"generated directory not allowed in example source: examples/{ex}/{bad_dir}")
                    for gen in sorted(ex_dir.rglob("*")):
                        if gen.is_file() and gen.name in EXAMPLE_FORBIDDEN_FILES:
                            errors.append(f"generated artifact not allowed in example source: "
                                          f"{gen.relative_to(root).as_posix()}")
        skills_dir = root / "skills"
        if skills_dir.is_dir():
            actual = sorted(p.name for p in skills_dir.iterdir() if p.is_dir())
            if actual != sorted(ALLOWED_SKILLS):
                errors.append(f"unexpected skills in public package: {actual}")
            for skill in actual:
                for sub in ("examples", "out", "exports", "review"):
                    if (skills_dir / skill / sub).exists():
                        errors.append(f"generated/example directory not allowed: skills/{skill}/{sub}")

        root_license = root / "LICENSE"
        if root_license.is_file():
            for rel in sorted(LICENSE_FILES - {"LICENSE"}):
                p = root / rel
                if p.is_file() and p.read_text(encoding="utf-8") != root_license.read_text(encoding="utf-8"):
                    errors.append(f"license copy differs from root LICENSE: {rel}")
            lic_text = root_license.read_text(encoding="utf-8")
            if "MIT License" not in lic_text:
                errors.append("root LICENSE is not the expected MIT License text")
            if "Copyright (c) 2026" not in lic_text:
                errors.append("root LICENSE is missing the 2026 copyright line")

        for rel in ("figure-kit/figure_kit/schemas/style_tokens.schema.json",
                    "figure-kit/figure_kit/schemas/layout_skeleton.schema.json",
                    "figure-kit/figure_kit/schemas/content.schema.json",
                    "figure-kit/figure_kit/schemas/figure_manifest.schema.json"):
            p = root / rel
            if p.is_file():
                try:
                    data = json.loads(p.read_text(encoding="utf-8"))
                    if not str(data.get("$id", "")).startswith("urn:figure-kit:schemas:"):
                        errors.append(f"schema $id is not a stable public URN: {rel}")
                except Exception as exc:
                    errors.append(f"schema JSON invalid: {rel}: {exc}")

    result = {"ok": not errors, "test": "public_hygiene", "root": str(root),
              "files_scanned": files_scanned, "errors": errors}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
