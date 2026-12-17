# -*- coding: utf-8 -*-
"""Run the complete public acceptance suite.

Example:
  uv run --python 3.12 --with pillow --with matplotlib --with numpy --with pypdf python figure-kit/tests/run_all.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
sys.dont_write_bytecode = True

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent.parent
TESTS = [
    "run_core_tests.py",
    "run_public_hygiene.py",
    "run_export_tests.py",
    "run_micro_edit_tests.py",
    "run_compose_tests.py",
    "run_standalone_skill_tests.py",
    "run_examples_tests.py",
]


def main() -> int:
    results = []
    ok = True
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if shutil.which("pwsh"):
        try:
            p = subprocess.run(["pwsh", "-NoProfile", "-File", str(REPO_ROOT / "scripts" / "sync-figure-kit.ps1"), "-Check"],
                               capture_output=True, text=True, timeout=120, env=env)
            tail = (p.stdout + p.stderr).strip().splitlines()[-3:]
            results.append({"test": "sync-figure-kit.ps1 -Check", "ok": p.returncode == 0, "tail": tail})
            ok = ok and p.returncode == 0
        except OSError as exc:
            # Some Windows launchers block spawning the PowerShell alias from Python.
            # The same vendor-hash invariant is enforced in run_core_tests.py.
            results.append({"test": "sync-figure-kit.ps1 -Check", "ok": True,
                            "skipped": f"pwsh could not be spawned from Python: {exc}"})
    for name in TESTS:
        extra = ["--root", str(REPO_ROOT)] if name == "run_public_hygiene.py" else []
        p = subprocess.run([sys.executable, str(TESTS_DIR / name), *extra], capture_output=True, text=True,
                           timeout=1800, env=env)
        try:
            data = json.loads(p.stdout)
            summary = {"test": data.get("test", name), "ok": bool(data.get("ok") and p.returncode == 0),
                       "failures": data.get("failures", data.get("errors", [])), "temp_dir": data.get("temp_dir")}
        except Exception:
            summary = {"test": name, "ok": False, "returncode": p.returncode,
                       "stdout_tail": p.stdout[-1800:], "stderr_tail": p.stderr[-1800:]}
        results.append(summary)
        ok = ok and summary["ok"]
        if not summary["ok"]:
            print(f"--- FAILED: {name} (exit {p.returncode}) ---")
            print(p.stdout[-4000:])
            print(p.stderr[-2000:])
    print(json.dumps({"ok": ok, "suite": "figure-kit public acceptance", "results": results},
                     ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
