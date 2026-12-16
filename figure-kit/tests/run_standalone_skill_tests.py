# -*- coding: utf-8 -*-
"""Verify each copied skill directory is self-contained outside this repository.

Requires draw.io Desktop CLI. Run via:
    uv run --python 3.12 --with pillow --with matplotlib --with numpy --with pypdf python figure-kit/tests/run_standalone_skill_tests.py
"""
from __future__ import annotations

import os as _os
import sys as _sys

_os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
_sys.dont_write_bytecode = True

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
KIT_ROOT = TESTS_DIR.parent
REPO_ROOT = KIT_ROOT.parent
sys.path.insert(0, str(KIT_ROOT))
sys.path.insert(0, str(TESTS_DIR))

import _support  # noqa: E402
from figure_kit.export import doctor  # noqa: E402

FAILS: list[str] = []
NOTES: dict = {}


def check(cond: bool, msg: str) -> None:
    if not cond:
        FAILS.append(msg)


def _clean_env() -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.pop("PYTHONPATH", None)
    return env


def _run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=str(cwd), env=_clean_env(), capture_output=True, text=True, timeout=300)


def _copy_skill(src: Path, dst: Path) -> None:
    def ignore(_dir: str, names: list[str]) -> set[str]:
        return {n for n in names if n == "__pycache__" or n.endswith(".pyc")}
    shutil.copytree(src, dst, ignore=ignore)


def main() -> int:
    info = doctor()
    NOTES["doctor_status"] = info["status"]
    if info["status"] != "ok":
        FAILS.append("draw.io Desktop CLI is required for standalone-skill tests")
        print(json.dumps({"ok": False, "test": "standalone_skills", "failures": FAILS, "notes": NOTES}, ensure_ascii=False, indent=2))
        return 1

    tmp = Path(tempfile.mkdtemp(prefix="figure-kit-standalone-"))
    skills = tmp / "skills"
    skills.mkdir()
    for name in ("figure-redraw", "figure-compose"):
        src = REPO_ROOT / "skills" / name
        dst = skills / name
        _copy_skill(src, dst)
        check((dst / "SKILL.md").is_file(), f"{name}: SKILL.md missing after copy")
        check((dst / "LICENSE").is_file(), f"{name}: LICENSE missing after copy")
        check((dst / "scripts" / "figure_kit" / "__init__.py").is_file(), f"{name}: vendored figure_kit missing after copy")
        check(not any(p.name == "__pycache__" for p in dst.rglob("__pycache__")), f"{name}: copied skill contains cache")

    # Redraw skill: doctor + check via copied wrapper, with no PYTHONPATH.
    py = sys.executable
    redraw_cli = skills / "figure-redraw" / "scripts" / "fig_cli.py"
    r = _run([py, str(redraw_cli), "doctor"], cwd=tmp)
    check(r.returncode == 0, f"copied fig_cli doctor failed: {r.stderr[-500:]}")
    if r.returncode == 0:
        try:
            doc = json.loads(r.stdout)
            NOTES["copied_doctor"] = {"status": doc.get("status"), "version": doc.get("figure_kit_version")}
            check(doc.get("status") in ("ok", "degraded") and doc.get("figure_kit_version") == "1.0.0",
                  "copied doctor output unexpected")
        except Exception as exc:
            FAILS.append(f"copied doctor output not JSON: {exc}")

    # Compose skill: full validate -> finalize flow using only the copied skill.
    work = tmp / "compose-work"
    paths = _support.write_contract_fixture(work)
    compose_cli = skills / "figure-compose" / "scripts" / "compose_tools.py"
    r = _run([py, str(compose_cli), "check-brief", "--brief", str(paths["brief"])], cwd=tmp)
    check(r.returncode == 0, f"copied compose check-brief failed: {r.stdout[-300:]} {r.stderr[-300:]}")
    r = _run([py, str(compose_cli), "validate", "--style", str(paths["style"]), "--layout", str(paths["layout"]),
              "--content", str(paths["content"])], cwd=tmp)
    check(r.returncode == 0, f"copied compose validate failed: {r.stdout[-500:]} {r.stderr[-300:]}")
    r = _run([py, str(compose_cli), "finalize", "--project", str(work), "--variant", "v1"], cwd=tmp)
    check(r.returncode == 0 and (work / "figure.drawio").is_file() and (work / "exports" / "figure.png").is_file(),
          f"copied compose finalize failed: {r.stdout[-600:]} {r.stderr[-500:]}")
    if (work / "figure_manifest.json").is_file():
        manifest = json.loads((work / "figure_manifest.json").read_text(encoding="utf-8"))
        check(manifest.get("checks", {}).get("overall") == "pass" and
              manifest.get("checks", {}).get("hard_failures") == 0, "copied compose final checks not pass")
        # Cross-check the produced project via the copied redraw skill wrapper.
        r = _run([py, str(redraw_cli), "check", str(work), "--reexport"], cwd=tmp)
        check(r.returncode == 0, f"copied fig_cli check failed on compose output: {r.stdout[-600:]} {r.stderr[-400:]}")

    NOTES["copied_skills"] = ["figure-redraw", "figure-compose"]
    result = {"ok": not FAILS, "test": "standalone_skills", "failures": FAILS, "notes": NOTES, "temp_dir": str(tmp)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    raise SystemExit(main())
