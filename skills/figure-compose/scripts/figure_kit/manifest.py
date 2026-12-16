# -*- coding: utf-8 -*-
"""Manifest, checksum/source protection, version history and README helpers."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from . import __version__ as KIT_VERSION
from .builder import sha256_file
from .export import drawio_version, find_drawio

VALID_STATUSES = ("verified", "user_provided", "illustrative", "needs_review", "unverified", "pending_venue")
VALID_MODES = ("redraw", "new", "compose", "edit")


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def relpath(path: str | os.PathLike[str], root: str | os.PathLike[str]) -> str:
    p = Path(path).resolve()
    r = Path(root).resolve()
    try:
        return p.relative_to(r).as_posix()
    except ValueError:
        # Keep manifests portable when a tool script lives outside the figure project.
        return p.name


def atomic_write_text(path: str | os.PathLike[str], text: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + f".tmp-{os.getpid()}")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, p)


def load_json(path: str | os.PathLike[str]) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_json(path: str | os.PathLike[str], data: Any) -> None:
    atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


class SourceModifiedError(RuntimeError):
    """Raised when a manual .drawio edit would be overwritten."""


def new_manifest(figure_id: str, title: str, mode: str = "redraw", venue: Any = "pending_venue") -> dict[str, Any]:
    if mode not in VALID_MODES:
        raise ValueError(f"mode must be one of {VALID_MODES}")
    ts = now_iso()
    return {
        "schema_version": "1.0",
        "figure_id": figure_id,
        "title": title,
        "created_at": ts,
        "updated_at": ts,
        "mode": mode,
        "source_of_truth": {"primary": None, "build_script": None, "method": "script_rebuild"},
        "checksums": {"drawio": None, "last_generated_drawio_sha256": None, "files": {}},
        "objects": [],
        "data": {"source": "none", "transform": [], "sha256": None, "files": []},
        "formulas": [],
        "assets": [],
        "styles": None,
        "layout": None,
        "content": None,
        "venue": venue,
        "checks": {"validator": "figure-kit", "validator_version": KIT_VERSION, "checked_at": None,
                   "overall": "pending", "items": []},
        "tools": {"figure_kit": KIT_VERSION},
        "exports": [],
        "template": {},
    }


def file_ref(path: str | os.PathLike[str], root: str | os.PathLike[str]) -> dict[str, Any]:
    p = Path(path)
    return {"path": relpath(p, root), "sha256": sha256_file(p), "bytes": p.stat().st_size}


def _contract_ref(path: str | os.PathLike[str] | None, root: str | os.PathLike[str]) -> dict[str, Any] | None:
    if not path:
        return None
    p = Path(path)
    ref = file_ref(p, root)
    if p.suffix.lower() == ".json":
        try:
            data = load_json(p)
            if isinstance(data, dict) and "schema_version" in data:
                ref["version"] = str(data["schema_version"])
        except Exception:
            pass
    return ref


def _normalize_data(root: Path, data: Mapping[str, Any] | None) -> dict[str, Any]:
    out = {"source": "none", "transform": [], "sha256": None, "files": []}
    if data:
        out["source"] = data.get("source", "none")
        out["transform"] = list(data.get("transform") or [])
        files = []
        for item in data.get("files") or []:
            p = Path(item["path"] if isinstance(item, Mapping) else item)
            if not p.is_absolute():
                p = root / p
            if p.is_file():
                files.append(file_ref(p, root))
        out["files"] = files
        if files:
            out["sha256"] = sha256_text("\n".join(f"{f['path']}:{f['sha256']}" for f in files))
    return out


def _normalize_formulas(formulas: Iterable[Mapping[str, Any]] | None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for f in formulas or []:
        rec = dict(f)
        rec.setdefault("status", "needs_review")
        if rec["status"] not in VALID_STATUSES:
            raise ValueError(f"Invalid formula status: {rec['status']}")
        out.append(rec)
    return out


class FigureProject:
    """A per-figure project directory with a protected manifest and history."""

    def __init__(self, root: str | os.PathLike[str], manifest_path: str | os.PathLike[str] | None = None) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.manifest_path = Path(manifest_path).resolve() if manifest_path else self.root / "figure_manifest.json"
        self.history_root = self.root / ".figure_kit" / "history"
        self.manifest: dict[str, Any] | None = None
        self._last_backup: Path | None = None
        if self.manifest_path.is_file():
            self.manifest = load_json(self.manifest_path)

    # ------------------------------------------------------------------
    # persistence
    # ------------------------------------------------------------------
    def reload(self) -> dict[str, Any] | None:
        if self.manifest_path.is_file():
            self.manifest = load_json(self.manifest_path)
        return self.manifest

    def save(self) -> None:
        if self.manifest is None:
            raise RuntimeError("No manifest loaded")
        self.manifest["updated_at"] = self.manifest.get("updated_at") or now_iso()
        save_json(self.manifest_path, self.manifest)

    # ------------------------------------------------------------------
    # protection / backups
    # ------------------------------------------------------------------
    def guard_drawio(self, drawio_path: str | os.PathLike[str], *, force: bool = False) -> dict[str, Any]:
        """Refuse to overwrite a .drawio that was manually modified."""
        p = Path(drawio_path)
        if not p.is_absolute():
            p = self.root / p
        if not p.exists():
            return {"exists": False, "ok": True}
        current = sha256_file(p)
        if self.manifest is None:
            if force:
                return {"exists": True, "ok": True, "forced": True, "reason": "no manifest"}
            raise SourceModifiedError(
                f"Refusing to overwrite {p.name}: file exists but figure_manifest.json is missing. "
                "Re-run with --force to overwrite (a backup is kept).")
        recorded = (self.manifest.get("checksums") or {}).get("last_generated_drawio_sha256") or \
                   (self.manifest.get("checksums") or {}).get("drawio")
        if recorded is None:
            if force:
                return {"exists": True, "ok": True, "forced": True, "reason": "no recorded drawio hash"}
            raise SourceModifiedError(
                f"Refusing to overwrite {p.name}: manifest has no recorded generated hash. "
                "Re-run with --force to overwrite (a backup is kept).")
        if current != recorded and not force:
            raise SourceModifiedError(
                f"Refusing to overwrite {p.name}: it was modified after the last build "
                f"(recorded {recorded[:12]}..., current {current[:12]}...). "
                "Export/save your manual edits elsewhere or re-run with --force to overwrite.")
        return {"exists": True, "ok": True, "modified": current != recorded, "forced": bool(force and current != recorded),
                "current": current, "recorded": recorded}

    def backup_current(self, drawio_path: str | os.PathLike[str]) -> Path | None:
        """Copy current drawio, manifest and exports into .figure_kit/history/<ts>/."""
        p = Path(drawio_path)
        if not p.is_absolute():
            p = self.root / p
        candidates: list[Path] = []
        if p.is_file():
            candidates.append(p)
        if self.manifest_path.is_file():
            candidates.append(self.manifest_path)
        exports = self.root / "exports"
        if exports.is_dir():
            candidates += [f for f in exports.rglob("*") if f.is_file()]
        if not candidates:
            return None
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        bdir = self.history_root / ts
        meta_files: list[str] = []
        for f in candidates:
            try:
                rel = f.resolve().relative_to(self.root)
            except ValueError:
                continue
            dest = bdir / "files" / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest)
            meta_files.append(rel.as_posix())
        save_json(bdir / "meta.json", {"created_at": now_iso(), "files": sorted(set(meta_files))})
        self._last_backup = bdir
        return bdir

    def prepare_build(self, drawio_path: str | os.PathLike[str], *, force: bool = False) -> dict[str, Any]:
        """Run source protection and snapshot the previous version."""
        guard = self.guard_drawio(drawio_path, force=force)
        backup = self.backup_current(drawio_path) if guard.get("exists") else None
        return {"guard": guard, "backup": str(backup) if backup else None}

    def backups(self) -> list[Path]:
        if not self.history_root.is_dir():
            return []
        return sorted([p for p in self.history_root.iterdir() if p.is_dir()])

    def rollback(self, backup_dir: str | os.PathLike[str] | None = None) -> Path:
        """Restore a previous snapshot (latest by default)."""
        if backup_dir is None:
            dirs = self.backups()
            if not dirs:
                raise RuntimeError("No backup available")
            bdir = dirs[-1]
        else:
            bdir = Path(backup_dir)
        meta = load_json(bdir / "meta.json")
        for rel in meta.get("files", []):
            src = bdir / "files" / rel
            dest = self.root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
        self.reload()
        return bdir

    # ------------------------------------------------------------------
    # commit build
    # ------------------------------------------------------------------
    def commit_build(
        self,
        builder: Any,
        drawio_path: str | os.PathLike[str],
        *,
        figure_id: str | None = None,
        title: str | None = None,
        mode: str | None = None,
        venue: Any = None,
        data: Mapping[str, Any] | None = None,
        formulas: Iterable[Mapping[str, Any]] | None = None,
        assets_extra: Iterable[Mapping[str, Any]] | None = None,
        styles: str | os.PathLike[str] | None = None,
        layout: str | os.PathLike[str] | None = None,
        content: str | os.PathLike[str] | None = None,
        template: Mapping[str, Any] | None = None,
        build_script: str | os.PathLike[str] | None = None,
        tools_extra: Mapping[str, Any] | None = None,
        purpose: str | None = None,
        save: bool = True,
    ) -> dict[str, Any]:
        p = Path(drawio_path)
        if not p.is_absolute():
            p = self.root / p
        drawio_path_abs = builder.save(p)
        old = self.manifest
        if old is None:
            manifest = new_manifest(figure_id or p.stem, title or p.stem, mode or "redraw",
                                    venue if venue is not None else "pending_venue")
        else:
            manifest = copy.deepcopy(old)
        manifest["mode"] = mode or manifest.get("mode") or "redraw"
        if figure_id:
            manifest["figure_id"] = figure_id
        if title:
            manifest["title"] = title
        elif not manifest.get("title"):
            manifest["title"] = p.stem
        if venue is not None:
            manifest["venue"] = venue
        manifest["updated_at"] = now_iso()
        rel_drawio = relpath(drawio_path_abs, self.root)
        manifest["source_of_truth"] = {
            "primary": rel_drawio,
            "build_script": relpath(build_script, self.root) if build_script else manifest.get("source_of_truth", {}).get("build_script"),
            "method": "script_rebuild",
        }
        new_hash = sha256_file(drawio_path_abs)
        files: dict[str, str] = {}
        files[rel_drawio] = new_hash
        if build_script:
            bs = Path(build_script)
            if not bs.is_absolute():
                bs = self.root / bs
            if bs.is_file():
                files[relpath(bs, self.root)] = sha256_file(bs)
        # assets (embedded/source files)
        assets = []
        for a in builder.asset_records():
            rec = dict(a)
            ap = Path(rec.get("path", ""))
            if not ap.is_absolute():
                ap = self.root / ap
            if ap.is_file():
                rec["path"] = relpath(ap, self.root)
                rec["sha256"] = sha256_file(ap)
                files[rec["path"]] = rec["sha256"]
            assets.append(rec)
        if assets_extra:
            existing = {a["name"] for a in assets}
            for a in assets_extra:
                rec = dict(a)
                if rec.get("name") not in existing:
                    assets.append(rec)
                    if rec.get("path"):
                        ap = Path(rec["path"])
                        if not ap.is_absolute():
                            ap = self.root / ap
                        if ap.is_file():
                            rec["path"] = relpath(ap, self.root)
                            rec["sha256"] = sha256_file(ap)
                            files[rec["path"]] = rec["sha256"]
        manifest["assets"] = assets
        manifest["objects"] = builder.objects
        manifest["data"] = _normalize_data(self.root, data)
        for f in (manifest["data"].get("files") or []):
            files[f["path"]] = f["sha256"]
        manifest["formulas"] = _normalize_formulas(formulas)
        manifest["styles"] = _contract_ref(styles, self.root)
        manifest["layout"] = _contract_ref(layout, self.root)
        manifest["content"] = _contract_ref(content, self.root)
        for ref in (manifest["styles"], manifest["layout"], manifest["content"]):
            if ref:
                files[ref["path"]] = ref["sha256"]
        if template is not None:
            manifest["template"] = dict(template)
        manifest["checksums"] = {
            "drawio": new_hash,
            "last_generated_drawio_sha256": new_hash,
            "files": files,
        }
        manifest["exports"] = []
        manifest["checks"] = {"validator": "figure-kit", "validator_version": KIT_VERSION,
                             "checked_at": None, "overall": "pending", "items": []}
        if purpose:
            manifest["purpose"] = purpose
        tools = dict(manifest.get("tools") or {})
        tools.update({
            "figure_kit": KIT_VERSION,
            "python": sys.version.split()[0],
            "drawio": drawio_version(find_drawio()),
        })
        if tools_extra:
            tools.update(tools_extra)
        manifest["tools"] = tools
        manifest.setdefault("template", {})
        if venue is None and not manifest.get("venue"):
            manifest["venue"] = "pending_venue"
        self.manifest = manifest
        if save:
            self.save()
        return manifest

    # ------------------------------------------------------------------
    # exports / checks
    # ------------------------------------------------------------------
    def record_exports(self, export_result: Mapping[str, Any], *, save: bool = True) -> None:
        if self.manifest is None:
            raise RuntimeError("No manifest loaded")
        files: dict[str, str] = dict((self.manifest.get("checksums") or {}).get("files") or {})
        exports = []
        for fmt, path in (export_result.get("files") or {}).items():
            p = Path(path)
            if not p.is_file():
                continue
            rel = relpath(p, self.root)
            h = sha256_file(p)
            files[rel] = h
            exports.append({"format": fmt, "path": rel, "sha256": h, "bytes": p.stat().st_size})
        exports.sort(key=lambda x: x["path"])
        self.manifest.setdefault("checksums", {})["files"] = files
        self.manifest["exports"] = exports
        opts = export_result.get("options")
        if opts:
            self.manifest["template"]["export_options"] = opts
        self.manifest["tools"]["drawio"] = export_result.get("drawio_version") or self.manifest.get("tools", {}).get("drawio")
        self.manifest["updated_at"] = now_iso()
        if save:
            self.save()

    def record_checks(self, report: Mapping[str, Any], *, save: bool = True) -> None:
        if self.manifest is None:
            raise RuntimeError("No manifest loaded")
        self.manifest["checks"] = {
            "validator": report.get("validator", "figure-kit"),
            "validator_version": report.get("validator_version", KIT_VERSION),
            "checked_at": report.get("checked_at", now_iso()),
            "overall": report.get("overall", "fail"),
            "hard_failures": report.get("hard_failures", 0),
            "warnings": report.get("warnings", 0),
            "items": report.get("items", []),
        }
        if save:
            self.save()

    def write_readme(self, **kwargs: Any) -> Path:
        if self.manifest is None:
            raise RuntimeError("No manifest loaded")
        text = render_readme(self.manifest, **kwargs)
        out = self.root / "README.md"
        atomic_write_text(out, text)
        return out


def _md_escape(value: Any) -> str:
    return str(value if value is not None else "").replace("|", "\\|").replace("\n", " ")


def _table(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
    if not rows:
        return "_无_\n"
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(_md_escape(c) for c in row) + " |")
    return "\n".join(lines) + "\n"


def render_readme(
    manifest: Mapping[str, Any],
    *,
    purpose: str | Sequence[str] = "",
    boundary: Sequence[str] = (),
    citation: str = "",
    acceptance_commands: Sequence[str] = (),
    build_command: str | None = None,
    overrides: Sequence[Mapping[str, Any]] | None = None,
    extra_sections: Sequence[tuple[str, str]] | None = None,
) -> str:
    """Render a project README from manifest + task-specific notes."""
    m = manifest
    title = m.get("title") or m.get("figure_id") or "Figure"
    out: list[str] = [f"# {title}\n"]
    out.append(f"- figure_id: `{m.get('figure_id')}`\n- mode: `{m.get('mode')}`\n"
               f"- venue: `{m.get('venue')}`\n- updated_at: `{m.get('updated_at')}`\n"
               f"- source_of_truth: `{(m.get('source_of_truth') or {}).get('primary')}`\n")

    out.append("## 1. 用途与场景\n")
    if isinstance(purpose, (list, tuple)):
        out.append("\n".join(f"- {p}" for p in purpose) + "\n")
    elif purpose:
        out.append(str(purpose) + "\n")
    else:
        out.append("_未填写用途与场景。_\n")

    out.append("\n## 2. 可编辑源与构建\n")
    sot = m.get("source_of_truth") or {}
    out.append(f"- 主源: `{sot.get('primary')}`（{sot.get('method')}）\n")
    if sot.get("build_script"):
        out.append(f"- 构建脚本: `{sot.get('build_script')}`\n")
    if build_command:
        out.append("\n```powershell\n" + build_command.strip() + "\n```\n")
    objs = m.get("objects") or []
    counts: dict[str, int] = {}
    for o in objs:
        counts[o.get("type", "unknown")] = counts.get(o.get("type", "unknown"), 0) + 1
    count_txt = "、".join(f"{k} {v}" for k, v in sorted(counts.items())) or "无"
    out.append(f"\n对象统计: {len(objs)} 个（{count_txt}）。\n")
    out.append("\n> 重建前会检查 `.drawio` 的 SHA-256 是否与上次生成一致；若已手工修改，构建会拒绝覆盖并保留备份，"
               "需显式 `--force`（备份仍保留在 `.figure_kit/history/`，可回滚）。\n")

    out.append("\n## 3. 数据来源与状态\n")
    data = m.get("data") or {}
    out.append(f"- 数据来源类型: `{data.get('source', 'none')}`\n")
    if data.get("sha256"):
        out.append(f"- 数据组合 SHA-256: `{data.get('sha256')}`\n")
    if data.get("transform"):
        out.append("- 变换/示意说明:\n" + "\n".join(f"  - {t}" for t in data["transform"]) + "\n")
    rows = [[f.get("path"), f.get("sha256"), f.get("bytes")] for f in data.get("files") or []]
    out.append("\n" + _table(["数据文件", "SHA-256", "bytes"], rows))

    out.append("\n## 4. 公式来源与状态\n")
    frows = [[f.get("id") or f.get("name"), f"`{f.get('source')}`", f.get("status"), f.get("note", "")]
             for f in m.get("formulas") or []]
    out.append(_table(["公式", "源字符串", "状态", "说明"], frows))

    out.append("\n## 5. 素材来源与状态\n")
    arows = []
    for a in m.get("assets") or []:
        arows.append([
            a.get("name"), a.get("path"), a.get("type"),
            a.get("source"), a.get("status") or "-",
            "是" if a.get("mockup") else "否",
            "是" if a.get("user_provided") else "否",
            "OK" if a.get("min_resolution_ok", True) else "LOW",
        ])
    out.append(_table(["素材", "路径", "类型", "来源", "状态", "原创 mock-up", "用户提供", "2× 分辨率"], arows))

    if overrides:
        out.append("\n## 6. 当前编辑覆盖（revision）\n")
        out.append(_table(["类型", "目标", "当前值", "状态/说明"],
                          [[o.get("kind"), o.get("target"), o.get("value"), o.get("note", "")] for o in overrides]))

    out.append("\n## 7. 重绘 / 迁移边界与说明\n")
    if boundary:
        out.append("\n".join(f"- {b}" for b in boundary) + "\n")
    else:
        out.append("_未填写。_\n")

    out.append("\n## 8. 引用与版权提示\n")
    out.append((citation.strip() + "\n") if citation else "_未填写。_\n")

    out.append("\n## 9. 验收命令与结果摘要\n")
    if acceptance_commands:
        out.append("```powershell\n" + "\n".join(acceptance_commands) + "\n```\n")
    checks = m.get("checks") or {}
    out.append(f"- 最近检查: `{checks.get('checked_at')}`，overall=`{checks.get('overall')}`，"
               f"hard failures={checks.get('hard_failures', 0)}，warnings={checks.get('warnings', 0)}\n")
    items = [i for i in checks.get("items") or [] if i.get("severity") == "hard"]
    out.append("\n" + _table(["检查项", "状态", "说明"],
                             [[i.get("id"), i.get("status"), i.get("message")] for i in items]))

    if extra_sections:
        n = 10
        for heading, body in extra_sections:
            out.append(f"\n## {n}. {heading}\n\n{body.strip()}\n")
            n += 1
    out.append("\n---\n\n本文件由 `figure-kit` 的 `render_readme` 依据 `figure_manifest.json` 生成；"
               "手工改动会在下次重建时被覆盖。\n")
    return "".join(out)
