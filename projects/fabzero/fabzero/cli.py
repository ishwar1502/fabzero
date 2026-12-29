"""FabZero command-line interface."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .exporter import build_html_report, build_velxio_board, build_wokwi_diagram
from .importer import load_kicad_project
from .safety_lint import run_safety_lint


def main() -> int:
    ap = argparse.ArgumentParser(prog="fabzero", description="Universal KiCad-to-Simulator bridge & pre-fabrication linter.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    insp = sub.add_parser("inspect", help="Parse a KiCad project, run safety lint, and export Velxio/Wokwi bundles.")
    insp.add_argument("kicad_dir", type=Path, help="Path to directory containing .kicad_pcb and .kicad_sch files")
    insp.add_argument("--out", type=Path, default=Path("out/fabzero_report"), help="Output directory")
    insp.add_argument(
        "--catalog",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "catalog" / "parts.json",
        help="Path to FabZero part catalog JSON",
    )

    args = ap.parse_args()
    if args.cmd == "inspect":
        out_dir: Path = args.out
        out_dir.mkdir(parents=True, exist_ok=True)
        board = load_kicad_project(args.kicad_dir, catalog_path=args.catalog)
        safety = run_safety_lint(board, catalog_path=args.catalog)
        velxio = build_velxio_board(board, safety)
        wokwi = build_wokwi_diagram(board)

        (out_dir / "board.json").write_text(json.dumps(board, indent=2) + "\n", encoding="utf-8")
        (out_dir / "safety_report.json").write_text(json.dumps(safety, indent=2) + "\n", encoding="utf-8")
        (out_dir / "velxio_board.json").write_text(json.dumps(velxio, indent=2) + "\n", encoding="utf-8")
        (out_dir / "wokwi_diagram.json").write_text(json.dumps(wokwi, indent=2) + "\n", encoding="utf-8")
        (out_dir / "wokwi.toml").write_text(
            '[wokwi]\nversion = 1\nfirmware = "firmware.bin"\nelf = "firmware.elf"\n',
            encoding="utf-8",
        )
        (out_dir / "report.html").write_text(build_html_report(board, safety), encoding="utf-8")

        s = safety["summary"]
        print(f"=== FabZero v0.1.0 — {board['project']} ===")
        print(f"Board     : {board['dimensions_mm']['width']} x {board['dimensions_mm']['height']} mm, {board['layer_count']}-layer")
        print(f"Parsed    : {board['component_count']} components, {board['net_count']} nets, {board['routing_stats']['segments_total']} segs, {board['routing_stats']['vias']} vias")
        print(f"I2C Found : {len(safety['i2c_devices'])} -> " + ", ".join(f"{d['address']}({d['ref']})" for d in safety["i2c_devices"]))
        print(f"Safety    : {s['pass']} PASS | {s['warn']} WARN | {s['fail']} FAIL")
        for ch in safety["checks"]:
            print(f"  [{ch['status']:4s}] {ch['rule']}: {ch['title']}")
        print(f"Wrote outputs to {out_dir}")
        return 1 if s["fail"] else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
