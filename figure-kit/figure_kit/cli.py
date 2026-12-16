# -*- coding: utf-8 -*-
"""Command line entry point for figure-kit."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .checks import run_checks, summarize_report
from .contracts import validate_files
from .design import render_style_board, render_wireframe
from .export import (DrawioNotFoundError, ExportError, doctor, export_diagram, layout_drawio,
                     normalize_drawio)
from .manifest import FigureProject, load_json, save_json
from .visual import crop_regions, overlay_grid, side_by_side


def _print(obj: Any) -> None:
    if isinstance(obj, str):
        print(obj)
    else:
        print(json.dumps(obj, ensure_ascii=False, indent=2))


def cmd_doctor(args: argparse.Namespace) -> int:
    info = doctor(args.drawio_cli)
    _print(info)
    return 0 if info["status"] == "ok" else 0  # degraded is still a valid diagnostic; check exit stays 0


def cmd_check(args: argparse.Namespace) -> int:
    root = Path(args.project_dir).resolve()
    manifest_path = Path(args.manifest).resolve() if args.manifest else root / "figure_manifest.json"
    if not manifest_path.is_file():
        print(f"Manifest not found: {manifest_path}", file=sys.stderr)
        return 2
    manifest = load_json(manifest_path)
    proj = FigureProject(root, manifest_path)
    expected_pdf = args.expected_pdf_pt
    if expected_pdf is None and (manifest.get("template") or {}).get("expected_pdf_pt"):
        expected_pdf = manifest["template"]["expected_pdf_pt"]
    report = run_checks(root, manifest, expected_pdf_pt=expected_pdf, run_reexport=args.reexport,
                        drawio_cli=args.drawio_cli,
                        visual_reviewed=True if args.visual_reviewed else None)
    if args.json_out:
        save_json(args.json_out, report)
    if args.update_manifest and proj.manifest is not None:
        proj.record_checks(report, save=True)
    print(summarize_report(report))
    if args.json_out:
        print(f"report: {Path(args.json_out).resolve()}")
    return 0 if report["overall"] == "pass" else 1


def cmd_export(args: argparse.Namespace) -> int:
    try:
        fmts = [f.strip() for f in args.formats.split(",") if f.strip()]
        result = export_diagram(args.drawio, args.out, basename=args.name, formats=fmts, scale=args.scale,
                                embed=not args.no_embed, embed_svg_fonts=not args.no_embed_svg_fonts,
                                normalize=args.normalize, layout=args.layout, uncompressed=args.uncompressed,
                                theme=args.theme, drawio_cli=args.drawio_cli)
        _print(result)
        return 0
    except (DrawioNotFoundError, ExportError, FileNotFoundError, ValueError) as exc:
        print(f"EXPORT ERROR: {exc}", file=sys.stderr)
        return 1


def cmd_normalize(args: argparse.Namespace) -> int:
    try:
        res = normalize_drawio(args.drawio, args.out, drawio_cli=args.drawio_cli)
        _print(res)
        return 0
    except Exception as exc:
        print(f"NORMALIZE ERROR: {exc}", file=sys.stderr)
        return 1


def cmd_layout(args: argparse.Namespace) -> int:
    try:
        res = layout_drawio(args.drawio, args.out, layout=args.layout, normalize=not args.no_normalize,
                            drawio_cli=args.drawio_cli)
        _print(res)
        return 0
    except Exception as exc:
        print(f"LAYOUT ERROR: {exc}", file=sys.stderr)
        return 1


def cmd_visual(args: argparse.Namespace) -> int:
    try:
        if args.visual_cmd == "crops":
            regions = load_json(args.boxes)
            res = crop_regions(args.image, regions, args.out, scale=args.scale, prefix=args.prefix)
            _print(res)
        elif args.visual_cmd == "compare":
            res = side_by_side(args.reference, args.redraw, args.out, target_height=args.target_height,
                               labels=(args.left_label, args.right_label))
            _print(res)
        elif args.visual_cmd == "grid":
            res = overlay_grid(args.image, args.out, step=args.step, scale=args.scale)
            _print(res)
        else:
            return 2
        return 0
    except Exception as exc:
        print(f"VISUAL ERROR: {exc}", file=sys.stderr)
        return 1


def cmd_contracts(args: argparse.Namespace) -> int:
    try:
        if args.contracts_cmd == "validate":
            report = validate_files(args.style, args.layout, args.content,
                                    write_accessibility=args.write_accessibility, report_path=args.report)
            print(json.dumps({"ok": report["ok"], "summary": report["summary"],
                              "schema_errors": report["schema_errors"], "errors": report["errors"],
                              "warnings": report["warnings"], "capacity": report["capacity"]},
                             ensure_ascii=False, indent=2))
            return 0 if report["ok"] else 1
        if args.contracts_cmd == "styleboard":
            style = load_json(args.style)
            res = render_style_board(style, args.out, name=args.name, export=not args.no_export,
                                     formats=tuple(args.formats.split(",")), drawio_cli=args.drawio_cli)
            print(json.dumps({"ok": res["ok"], "drawio": res["drawio"], "exports": res["exports"]},
                             ensure_ascii=False, indent=2))
            return 0
        if args.contracts_cmd == "wireframe":
            layout = load_json(args.layout)
            content = load_json(args.content) if args.content else None
            res = render_wireframe(layout, content, args.out, name=args.name, export=not args.no_export,
                                   formats=tuple(args.formats.split(",")), drawio_cli=args.drawio_cli)
            print(json.dumps({"ok": res["ok"], "drawio": res["drawio"], "exports": res["exports"]},
                             ensure_ascii=False, indent=2))
            return 0
        return 2
    except Exception as exc:
        print(f"CONTRACTS ERROR: {exc}", file=sys.stderr)
        return 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="figure-kit", description="Shared toolkit for figure-redraw / figure-compose")
    p.add_argument("--version", action="version", version=f"figure-kit {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("doctor", help="probe draw.io CLI, Python packages and capabilities")
    sp.add_argument("--drawio-cli", default=None)
    sp.set_defaults(func=cmd_doctor)

    sp = sub.add_parser("check", help="run hard checks on a figure project")
    sp.add_argument("project_dir")
    sp.add_argument("--manifest", default=None)
    sp.add_argument("--expected-pdf-pt", nargs=2, type=float, default=None, metavar=("W", "H"))
    sp.add_argument("--reexport", action="store_true")
    sp.add_argument("--json-out", default=None)
    sp.add_argument("--update-manifest", action="store_true")
    sp.add_argument("--visual-reviewed", action="store_true", help="record that the reviewer inspected full export + crops")
    sp.add_argument("--drawio-cli", default=None)
    sp.set_defaults(func=cmd_check)

    sp = sub.add_parser("export", help="export .drawio to PNG/SVG/PDF")
    sp.add_argument("drawio")
    sp.add_argument("--out", required=True)
    sp.add_argument("--name", default=None)
    sp.add_argument("--formats", default="png,svg,pdf")
    sp.add_argument("--scale", type=float, default=2)
    sp.add_argument("--no-embed", action="store_true")
    sp.add_argument("--no-embed-svg-fonts", action="store_true")
    sp.add_argument("--normalize", action="store_true")
    sp.add_argument("--layout", default=None)
    sp.add_argument("--uncompressed", action="store_true")
    sp.add_argument("--theme", default=None)
    sp.add_argument("--drawio-cli", default=None)
    sp.set_defaults(func=cmd_export)

    sp = sub.add_parser("normalize", help="run drawio --normalize and write XML")
    sp.add_argument("drawio")
    sp.add_argument("--out", default=None)
    sp.add_argument("--drawio-cli", default=None)
    sp.set_defaults(func=cmd_normalize)

    sp = sub.add_parser("layout", help="run drawio --layout (ELK) and write XML")
    sp.add_argument("drawio")
    sp.add_argument("--layout", default="verticalFlow")
    sp.add_argument("--out", default=None)
    sp.add_argument("--no-normalize", action="store_true")
    sp.add_argument("--drawio-cli", default=None)
    sp.set_defaults(func=cmd_layout)

    sp = sub.add_parser("visual", help="visual QA helpers (Pillow)")
    vsub = sp.add_subparsers(dest="visual_cmd", required=True)
    c = vsub.add_parser("crops")
    c.add_argument("image")
    c.add_argument("--boxes", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--scale", type=float, default=2.0)
    c.add_argument("--prefix", default="crop")
    c.set_defaults(func=cmd_visual)
    c = vsub.add_parser("compare")
    c.add_argument("reference")
    c.add_argument("redraw")
    c.add_argument("--out", required=True)
    c.add_argument("--target-height", type=int, default=900)
    c.add_argument("--left-label", default="Reference")
    c.add_argument("--right-label", default="Redraw")
    c.set_defaults(func=cmd_visual)
    c = vsub.add_parser("grid")
    c.add_argument("image")
    c.add_argument("--out", required=True)
    c.add_argument("--step", type=float, default=50.0)
    c.add_argument("--scale", type=float, default=2.0)
    c.set_defaults(func=cmd_visual)

    sp = sub.add_parser("contracts", help="validate compose contracts and render style board/wireframe")
    csub = sp.add_subparsers(dest="contracts_cmd", required=True)
    c = csub.add_parser("validate")
    c.add_argument("--style", required=True)
    c.add_argument("--layout", required=True)
    c.add_argument("--content", required=True)
    c.add_argument("--report", default=None)
    c.add_argument("--write-accessibility", action="store_true")
    c.set_defaults(func=cmd_contracts)
    c = csub.add_parser("styleboard")
    c.add_argument("--style", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--name", default="style_board")
    c.add_argument("--formats", default="png,svg")
    c.add_argument("--no-export", action="store_true")
    c.add_argument("--drawio-cli", default=None)
    c.set_defaults(func=cmd_contracts)
    c = csub.add_parser("wireframe")
    c.add_argument("--layout", required=True)
    c.add_argument("--content", default=None)
    c.add_argument("--out", required=True)
    c.add_argument("--name", default="wireframe")
    c.add_argument("--formats", default="png,svg")
    c.add_argument("--no-export", action="store_true")
    c.add_argument("--drawio-cli", default=None)
    c.set_defaults(func=cmd_contracts)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
