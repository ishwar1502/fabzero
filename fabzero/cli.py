"""FabZero command-line interface."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import __version__
from .catalog import default_catalog_path, load_catalog, validate_catalog
from .dual_brain import run_dual_brain_demo
from .exporter import build_html_report, build_velxio_board, build_wokwi_diagram
from .importer import load_kicad_project
from .power_sim import run_default_scenarios
from .safety_lint import run_safety_lint
from .server import serve_forever
from .velxio_export import build_velxio_vlx, dump_velxio_vlx


def _cmd_inspect(args: argparse.Namespace) -> int:
    out_dir: Path = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    config = json.loads(args.config.read_text(encoding="utf-8")) if args.config else None

    board = load_kicad_project(args.kicad_dir, catalog_path=args.catalog)
    safety = run_safety_lint(board, catalog_path=args.catalog, config=config)
    velxio = build_velxio_board(board, safety, catalog_path=args.catalog)
    wokwi = build_wokwi_diagram(board, catalog_path=args.catalog)

    (out_dir / "board.json").write_text(json.dumps(board, indent=2) + "\n", encoding="utf-8")
    (out_dir / "safety_report.json").write_text(json.dumps(safety, indent=2) + "\n", encoding="utf-8")
    (out_dir / "velxio_board.json").write_text(json.dumps(velxio, indent=2) + "\n", encoding="utf-8")
    (out_dir / "wokwi_diagram.json").write_text(json.dumps(wokwi, indent=2) + "\n", encoding="utf-8")
    (out_dir / "wokwi.toml").write_text(
        '[wokwi]\nversion = 1\nfirmware = "firmware.bin"\nelf = "firmware.elf"\n',
        encoding="utf-8",
    )
    fw_candidate = args.kicad_dir.parent / "firmware" / "main.cpp"
    if not fw_candidate.is_file():
        fw_candidate = args.kicad_dir.parent / "firmware" / "src" / "main.cpp"
    vlx = build_velxio_vlx(
        board, safety, wokwi, velxio,
        firmware_path=fw_candidate if fw_candidate.is_file() else None,
    )
    (out_dir / f"{board['project']}.vlx").write_text(dump_velxio_vlx(vlx), encoding="utf-8")
    (out_dir / "report.html").write_text(
        build_html_report(board, safety, velxio=velxio, wokwi=wokwi),
        encoding="utf-8",
    )

    s = safety["summary"]
    active_i2c = [d for d in safety["i2c_devices"] if not d.get("dnp")]
    print(f"=== FabZero v{__version__} — {board['project']} ===")
    print(f"Board     : {board['dimensions_mm']['width']} x {board['dimensions_mm']['height']} mm, {board['layer_count']}-layer")
    print(
        f"Parsed    : {board['component_count']} components ({board.get('dnp_count', 0)} DNP), "
        f"{board['net_count']} nets, {board['routing_stats']['segments_total']} segs, {board['routing_stats']['vias']} vias"
    )
    print(
        f"I2C Found : {len(active_i2c)} -> "
        + (", ".join(f"{d['address']}({d['ref']})" for d in active_i2c) or "none")
    )
    print(f"Safety    : {s['pass']} PASS | {s['warn']} WARN | {s['fail']} FAIL")
    for ch in safety["checks"]:
        print(f"  [{ch['status']:4s}] {ch['rule']}: {ch['title']}")
    print(f"Wrote outputs to {out_dir}")
    return 1 if s["fail"] else 0


def _cmd_validate_catalog(args: argparse.Namespace) -> int:
    ok, errors = validate_catalog(args.catalog)
    if ok:
        cat = load_catalog(args.catalog)
        print(f"Catalog OK: {len(cat.get('parts', {}))} parts validated ({args.catalog})")
        return 0
    print(f"Catalog INVALID ({len(errors)} error(s)):")
    for err in errors:
        print(f"  - {err}")
    return 1


def _cmd_dual_brain(args: argparse.Namespace) -> int:
    res = run_dual_brain_demo()
    print(f"=== FabZero v{__version__} Dual-Brain Orchestrator Demo (921,600 baud) ===")
    for entry in res["uart_log"]:
        print(f"  {entry['t']} [{entry['dir']:6s}] {entry['msg']}")
    print(
        f"Summary   : state={res['pi_state']} | tx={res['tx_frames']} | rx={res['rx_frames']} | "
        f"unsafe_cuts={res['unsafe_cuts']}"
    )
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    return serve_forever(host=args.host, port=args.port, catalog_path=args.catalog)


def _cmd_sim(args: argparse.Namespace) -> int:
    scenarios = run_default_scenarios()
    print(f"=== FabZero v{__version__} Behavioral Power & BMS Scenarios ===")
    print(f"{'Scenario':24s} {'BMS':9s} {'V_BUS':7s} {'+5V_PI':7s} {'+3V3':6s} {'I_TOT':6s} {'DRV':5s}  Alerts")
    for sc in scenarios:
        r = sc["result"]
        alerts = "; ".join(r["rail_alerts"]) or ("charging" if r["charging"] else "OK")
        print(
            f"{sc['scenario']:24s} {r['bms_state']:9s} {r['v_bus']:6.2f}V {r['v_5v_pi']:6.2f}V "
            f"{r['v_3v3']:5.2f}V {r['i_total_a']:5.2f}A {'FAULT' if r['drv_fault'] else 'OK':5s}  {alerts}"
        )
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(scenarios, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote power scenarios JSON to {args.out}")
    return 0


def _cmd_list_chips(args: argparse.Namespace) -> int:
    chips_dir: Path = args.chips_dir
    if not chips_dir.is_dir():
        print(f"Chips directory not found: {chips_dir}")
        return 1
    found = 0
    for d in sorted(p for p in chips_dir.iterdir() if p.is_dir() and p.name not in ("common", "tests")):
        c_file = d / f"{d.name}.chip.c"
        j_file = d / f"{d.name}.chip.json"
        w_file = d / f"{d.name}.chip.wasm"
        if not c_file.exists() and not j_file.exists():
            continue
        found += 1
        src = "C99" if c_file.exists() else "-"
        man = "JSON" if j_file.exists() else "-"
        wasm = f"WASM ({w_file.stat().st_size} B)" if w_file.exists() else "no-wasm"
        print(f"{d.name:14s}  {src:4s}  {man:5s}  {wasm}")
    print(f"Total: {found} virtual chip(s)")
    return 0


def _cmd_list_parts(args: argparse.Namespace) -> int:
    cat = load_catalog(args.catalog).get("parts", {})
    rows = []
    for key, entry in sorted(cat.items()):
        if args.category and entry.get("category") != args.category:
            continue
        rows.append((key, entry.get("category", ""), entry.get("sim_backend", ""), entry.get("i2c_base_addr", "-")))
    for key, category, backend, addr in rows:
        print(f"{key:26s} {category:15s} {backend:18s} {addr}")
    print(f"Total: {len(rows)} part(s)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        prog="fabzero",
        description="Universal KiCad-to-Simulator bridge & pre-fabrication safety linter.",
    )
    ap.add_argument("--version", action="version", version=f"fabzero {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    insp = sub.add_parser("inspect", help="Parse a KiCad project, run safety lint, and export Velxio/Wokwi bundles.")
    insp.add_argument("kicad_dir", type=Path, help="Path to directory containing .kicad_pcb and .kicad_sch files")
    insp.add_argument("--out", type=Path, default=Path("out/fabzero_report"), help="Output directory")
    insp.add_argument("--catalog", type=Path, default=default_catalog_path(), help="Path to FabZero part catalog JSON")
    insp.add_argument("--config", type=Path, default=None, help="Optional JSON lint config (e.g. allowed_single_pin_nets)")

    vcat = sub.add_parser("validate-catalog", help="Validate parts.json against the FabZero catalog schema.")
    vcat.add_argument("--catalog", type=Path, default=default_catalog_path(), help="Path to FabZero part catalog JSON")

    lparts = sub.add_parser("list-parts", help="List supported parts in the FabZero catalog.")
    lparts.add_argument("--catalog", type=Path, default=default_catalog_path(), help="Path to FabZero part catalog JSON")
    lparts.add_argument("--category", type=str, default="", help="Filter by category")

    lchips = sub.add_parser("chips", help="List Wave-1 virtual chips and their C99/WASM build status.")
    lchips.add_argument(
        "--chips-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "chips",
        help="Path to FabZero chips directory",
    )

    sim = sub.add_parser("sim", help="Run behavioral power & BMS fault-injection scenarios.")
    sim.add_argument("--out", type=Path, default=None, help="Optional JSON output path")

    db = sub.add_parser("dual-brain", help="Run ESP32-S3 <-> Raspberry Pi UART & safe-shutdown demo.")
    db.add_argument("--out", type=Path, default=None, help="Optional JSON output path")

    srv = sub.add_parser("serve", help="Start the local drag-and-drop FabZero Studio web server.")
    srv.add_argument("--host", type=str, default="127.0.0.1", help="Bind host (default 127.0.0.1)")
    srv.add_argument("--port", type=int, default=8765, help="Bind port (default 8765)")
    srv.add_argument("--catalog", type=Path, default=default_catalog_path(), help="Path to FabZero part catalog JSON")

    args = ap.parse_args()
    if args.cmd == "inspect":
        return _cmd_inspect(args)
    if args.cmd == "validate-catalog":
        return _cmd_validate_catalog(args)
    if args.cmd == "list-parts":
        return _cmd_list_parts(args)
    if args.cmd == "chips":
        return _cmd_list_chips(args)
    if args.cmd == "sim":
        return _cmd_sim(args)
    if args.cmd == "dual-brain":
        return _cmd_dual_brain(args)
    if args.cmd == "serve":
        return _cmd_serve(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
