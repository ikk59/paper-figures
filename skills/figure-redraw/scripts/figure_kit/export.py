# -*- coding: utf-8 -*-
"""draw.io Desktop CLI detection, doctor and export wrappers."""
from __future__ import annotations

import importlib.util
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from . import __version__ as KIT_VERSION

SUPPORTED_FORMATS = ("png", "svg", "pdf")
DEFAULT_EXPORT_OPTIONS: dict[str, Any] = {
    "formats": ["png", "svg", "pdf"],
    "scale": 2,
    "size": "page",
    "embed": True,
    "embed_svg_fonts": True,
    "normalize": False,
    "layout": None,
    "uncompressed": False,
}


class DrawioNotFoundError(RuntimeError):
    pass


class ExportError(RuntimeError):
    def __init__(self, message: str, result: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.result = result or {}


def drawio_candidates() -> list[str]:
    out: list[str] = []
    env = os.environ.get("DRAWIO_CLI")
    if env:
        out.append(env)
    if os.name == "nt":
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                     os.environ.get("LOCALAPPDATA")):
            if not base:
                continue
            out.append(str(Path(base) / "draw.io" / "draw.io.exe"))
            if base == os.environ.get("LOCALAPPDATA"):
                out.append(str(Path(base) / "Programs" / "draw.io" / "draw.io.exe"))
    elif sys.platform == "darwin":
        out.append("/Applications/draw.io.app/Contents/MacOS/draw.io")
    for name in ("drawio", "draw.io"):
        found = shutil.which(name)
        if found:
            out.append(found)
    seen: list[str] = []
    for c in out:
        if c not in seen:
            seen.append(c)
    return seen


def find_drawio(explicit: str | os.PathLike[str] | None = None) -> str | None:
    if explicit:
        p = Path(explicit)
        return str(p) if p.is_file() else None
    for cand in drawio_candidates():
        if Path(cand).is_file():
            return cand
    return None


def drawio_version(exe: str | None) -> str:
    if not exe:
        return "not-found"
    try:
        proc = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=20)
        text = (proc.stdout or "") + "\n" + (proc.stderr or "")
        m = re.search(r"\b(\d+\.\d+\.\d+(?:\.\d+)?)\b", text)
        if m:
            return m.group(1)
        return text.strip() or "unknown"
    except Exception:
        return "unknown"


def doctor(drawio_cli: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    exe = find_drawio(drawio_cli)
    ver = drawio_version(exe)
    deps: dict[str, dict[str, Any]] = {}
    for mod, purpose, required in (
        ("PIL", "visual crops / side-by-side / cover for raster images", False),
        ("matplotlib", "mathtext SVG asset rendering (e.g. formulas)", False),
        ("numpy", "used by some formula/asset scripts", False),
        ("pypdf", "PDF page inspection (fallback parser exists)", False),
    ):
        present = importlib.util.find_spec(mod) is not None
        deps[mod] = {"present": present, "purpose": purpose, "required": required}
    try:
        import tkinter  # noqa: F401
        tk_ok = True
    except Exception:
        tk_ok = False
    status = "ok" if exe else "degraded"
    notes: list[str] = []
    if not exe:
        notes.append("draw.io Desktop CLI not found: can generate .drawio and run structural checks only; "
                     "rendering/visual verification unavailable.")
        notes.append("Set DRAWIO_CLI or install draw.io Desktop; candidate paths: " + "; ".join(drawio_candidates()[:4]))
    for name, d in deps.items():
        if not d["present"]:
            notes.append(f"optional Python package '{name}' missing: {d['purpose']}")
    return {
        "status": status,
        "figure_kit_version": KIT_VERSION,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "drawio": {"path": exe, "version": ver, "candidates": drawio_candidates()},
        "capabilities": {
            "generate_drawio": True,
            "structural_checks": True,
            "render_png_svg_pdf": bool(exe),
            "visual_crops_compare": bool(deps["PIL"]["present"]),
            "cover_raster": bool(deps["PIL"]["present"]),
            "normalize_layout": bool(exe),
            "font_probe": tk_ok,
        },
        "dependencies": deps,
        "notes": notes,
    }


def _run(cmd: Sequence[str], timeout: int = 180) -> subprocess.CompletedProcess[str]:
    return subprocess.run(list(cmd), capture_output=True, text=True, timeout=timeout)


def _format_args(fmt: str, opts: Mapping[str, Any]) -> list[str]:
    embed = bool(opts.get("embed", True))
    args: list[str] = []
    if fmt == "png":
        args += ["--size", str(opts.get("size", "page")), "-s", str(opts.get("scale", 2))]
        if embed:
            args.append("-e")
    elif fmt == "svg":
        args += ["--size", str(opts.get("size", "page"))]
        args += ["--embed-svg-fonts", "true" if opts.get("embed_svg_fonts", True) else "false"]
        if embed:
            args.append("-e")
        if opts.get("uncompressed"):
            args.append("-u")
    elif fmt == "pdf":
        args.append("--crop")
        if embed:
            args.append("-e")
    else:
        raise ExportError(f"Unsupported export format: {fmt}")
    if opts.get("theme"):
        args += ["--theme", str(opts["theme"])]
    if opts.get("normalize"):
        args.append("--normalize")
    if opts.get("layout"):
        args += ["--layout", str(opts["layout"])]
    return args


def export_diagram(
    drawio_path: str | os.PathLike[str],
    out_dir: str | os.PathLike[str],
    *,
    basename: str | None = None,
    formats: Iterable[str] = ("png", "svg", "pdf"),
    scale: float = 2,
    embed: bool = True,
    embed_svg_fonts: bool = True,
    normalize: bool = False,
    layout: str | None = None,
    uncompressed: bool = False,
    theme: str | None = None,
    size: str = "page",
    drawio_cli: str | os.PathLike[str] | None = None,
    timeout: int = 180,
) -> dict[str, Any]:
    src = Path(drawio_path).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"drawio source not found: {src}")
    exe = find_drawio(drawio_cli)
    if not exe:
        raise DrawioNotFoundError("draw.io Desktop CLI not found; .drawio was generated, rendering skipped.")
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    base = basename or src.stem
    formats = [str(f).lower() for f in formats]
    invalid = [f for f in formats if f not in SUPPORTED_FORMATS]
    if invalid:
        raise ExportError(f"Unsupported export format(s): {invalid}; supported: {list(SUPPORTED_FORMATS)}")
    opts = {
        "formats": formats, "scale": scale, "size": size, "embed": embed,
        "embed_svg_fonts": embed_svg_fonts, "normalize": normalize, "layout": layout,
        "uncompressed": uncompressed, "theme": theme,
    }
    files: dict[str, str] = {}
    commands: list[list[str]] = []
    for fmt in formats:
        final = out / f"{base}.{fmt}"
        tmp = out / f".{base}.tmp-{os.getpid()}.{fmt}"
        if tmp.exists():
            tmp.unlink()
        cmd = [exe, "-x", "-f", fmt, "-o", str(tmp)] + _format_args(fmt, opts) + [str(src)]
        commands.append(cmd)
        try:
            proc = _run(cmd, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            if tmp.exists():
                tmp.unlink()
            raise ExportError(f"draw.io timed out after {timeout}s for {fmt}", {"commands": commands}) from exc
        if proc.returncode != 0 or not tmp.is_file() or tmp.stat().st_size == 0:
            if tmp.exists():
                tmp.unlink()
            raise ExportError(
                f"draw.io export failed for {fmt} (exit {proc.returncode}): {(proc.stderr or proc.stdout or '').strip()[:500]}",
                {"commands": commands, "returncode": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr},
            )
        os.replace(tmp, final)
        files[fmt] = str(final)
    return {
        "ok": True,
        "drawio": str(src),
        "out_dir": str(out),
        "files": files,
        "commands": commands,
        "options": opts,
        "drawio_version": drawio_version(exe),
    }


def _xml_transform(drawio_path: str | os.PathLike[str], out_path: str | os.PathLike[str] | None, *,
                   normalize: bool = False, layout: str | None = None,
                   drawio_cli: str | os.PathLike[str] | None = None, timeout: int = 120) -> dict[str, Any]:
    src = Path(drawio_path).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"drawio source not found: {src}")
    exe = find_drawio(drawio_cli)
    if not exe:
        raise DrawioNotFoundError("draw.io Desktop CLI not found; cannot normalize/layout.")
    dest = Path(out_path).resolve() if out_path else src
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.tmp-{os.getpid()}")
    cmd = [exe, "-x", "-f", "xml", "-o", str(tmp)]
    if normalize:
        cmd.append("--normalize")
    if layout:
        cmd += ["--layout", str(layout)]
    cmd.append(str(src))
    proc = _run(cmd, timeout=timeout)
    if proc.returncode != 0 or not tmp.is_file() or tmp.stat().st_size == 0:
        if tmp.exists():
            tmp.unlink()
        raise ExportError(f"draw.io XML transform failed (exit {proc.returncode}): "
                          f"{(proc.stderr or proc.stdout or '').strip()[:500]}", {"command": cmd})
    os.replace(tmp, dest)
    return {"ok": True, "output": str(dest), "command": cmd, "drawio_version": drawio_version(exe)}


def normalize_drawio(drawio_path: str | os.PathLike[str], out_path: str | os.PathLike[str] | None = None, *,
                     drawio_cli: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    return _xml_transform(drawio_path, out_path, normalize=True, drawio_cli=drawio_cli)


def layout_drawio(drawio_path: str | os.PathLike[str], out_path: str | os.PathLike[str] | None = None, *,
                  layout: str = "verticalFlow", normalize: bool = True,
                  drawio_cli: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    return _xml_transform(drawio_path, out_path, normalize=normalize, layout=layout, drawio_cli=drawio_cli)


def embedded_diagram_present(export_path: str | os.PathLike[str]) -> bool:
    """Best-effort check that a render carries editable draw.io XML (``-e``)."""
    p = Path(export_path)
    if not p.is_file():
        return False
    data = p.read_bytes()
    needles = (b"mxfile", b"mxGraphModel", b"drawio")
    return any(n in data for n in needles)
