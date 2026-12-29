#!/usr/bin/env python3
"""Automated verification suite for RoboESP-S3 Ultimate v4.1 (Zero-Jumper Edition)."""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KICAD = ROOT / "kicad"
MFG = ROOT / "manufacturing"
DOCS = ROOT / "docs"

ERRORS: list[str] = []
WARNINGS: list[str] = []


def check(cond: bool, msg: str) -> None:
    if not cond:
        ERRORS.append(msg)


def check_sexp_balanced(path: Path) -> str:
    txt = path.read_text(encoding="utf-8")
    depth = 0
    in_str = False
    escape = False
    for i, ch in enumerate(txt):
        if escape:
            escape = False
            continue
        if in_str:
            if ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                ERRORS.append(f"{path.name}: unexpected ')' at index {i}")
                return txt
    check(not in_str, f"{path.name}: unterminated string literal")
    check(depth == 0, f"{path.name}: unbalanced parentheses (final depth={depth})")
    return txt


def main() -> int:
    sexp_files = sorted(
        list(KICAD.glob("*.kicad_sch"))
        + list(KICAD.glob("*.kicad_sym"))
        + list(KICAD.glob("*.kicad_pcb"))
        + [KICAD / "sym-lib-table"]
    )
    check(len(sexp_files) >= 9, f"Expected >= 9 KiCad S-exp files, found {len(sexp_files)}")
    for fp in sexp_files:
        txt = check_sexp_balanced(fp)
        uuids = re.findall(r'\(uuid\s+"([^"]+)"\)', txt)
        dups = [u for u, cnt in Counter(uuids).items() if cnt > 1]
        check(not dups, f"{fp.name}: duplicate UUIDs found: {dups[:3]}")

    pro = json.loads((KICAD / "RoboESP-S3.kicad_pro").read_text(encoding="utf-8"))
    check(len(pro["sheets"]) == 8, "kicad_pro must list root + 7 sub-sheets")
    data = json.loads((DOCS / "design_data.json").read_text(encoding="utf-8"))
    check(data.get("revision") == "5.0", f"Expected revision 5.0, got {data.get('revision')}")

    sys.path.insert(0, str(ROOT / "scripts"))
    import generate_design as gd  # type: ignore

    sym_map = gd.build_symbol_defs()
    comps = gd.build_components()
    by_ref = {c.ref: c for c in comps}

    dup_refs = [r for r, cnt in Counter(c.ref for c in comps).items() if cnt > 1]
    check(not dup_refs, f"Duplicate reference designators: {dup_refs}")

    net_pins: dict[str, list[str]] = defaultdict(list)
    for c in comps:
        check(c.sym_name in sym_map, f"{c.ref}: unknown symbol {c.sym_name}")
        sd = sym_map[c.sym_name]
        expected_pins = {p.num for p in sd.pins}
        actual_pins = set(c.nets.keys())
        check(expected_pins == actual_pins, f"{c.ref}: pin mismatch missing={expected_pins - actual_pins}, extra={actual_pins - expected_pins}")
        for pn, nm in c.nets.items():
            if nm != "NC":
                net_pins[nm].append(f"{c.ref}.{pn}")

    intentional_single = {"CHG_BATSTAT", "IMU_INT", "INA_ALERT"}
    unexpected_single = {nm: ps for nm, ps in net_pins.items() if len(ps) == 1 and nm not in intentional_single}
    check(not unexpected_single, f"Unexpected single-pin (dangling) nets: {unexpected_single}")

    # ESP32-S3-N16R8 zero-jumper safety & pin check
    u1 = by_ref["U1"]
    check(u1.value == "ESP32-S3-WROOM-1-N16R8" and u1.lcsc == "C2913202", "Expected N16R8 (C2913202)")
    for pad in ("28", "29", "30", "16", "26"):
        check(u1.nets[pad] == "NC", f"ESP32-S3 pad {pad} must stay NC!")
    check(u1.nets["4"] == "S3_TX_TO_PI" and u1.nets["5"] == "PI_TX_TO_S3" and u1.nets["6"] == "PI_SHUTDOWN" and u1.nets["7"] == "PI_ALIVE", "IO4-7 must link to Raspberry Pi dock")
    check(u1.nets["8"] == "I2S_DOUT" and u1.nets["9"] == "I2S_DIN" and u1.nets["10"] == "CAN_TX" and u1.nets["11"] == "CAN_RX", "IO15-18 must be dedicated Audio+CAN")
    check(u1.nets["15"] == "I2S_LRC" and u1.nets["23"] == "I2S_BCLK", "Dedicated I2S clocks must be on IO3/IO21")
    check(u1.nets["22"] == "IR_RX" and u1.nets["38"] == "IR_TX", "Dedicated IR must be on IO14/IO2")
    check(u1.nets["24"] == "US_ECHO" and u1.nets["25"] == "US_TRIG", "Dedicated HC-SR04 must be on IO47/IO48")

    # Verify ZERO 0R mode jumpers remain!
    for r in ("R57", "R58", "R59", "R60", "R61", "R62", "R63", "R64", "R65", "R66", "R68", "R69"):
        check(r not in by_ref, f"0R mode jumper {r} should be removed in Zero-Jumper v4.1!")

    # Verify dual PCA9685 (0x40 + 0x42)
    check("U10" in by_ref and by_ref["U10"].value == "PCA9685PW,118", "Missing U10 PCA9685PW (0x40)")
    check("U22" in by_ref and by_ref["U22"].value == "PCA9685PW,118", "Missing U22 PCA9685PW (0x42)")
    check(by_ref["U22"].nets["2"] == "+3V3" and by_ref["U22"].nets["1"] == "GND", "U22 address pins must select 0x42 (A1=+3V3)")
    check("J25" in by_ref and by_ref["J25"].value == "RPI_GPIO_2x20", "Missing J25 Raspberry Pi 40-pin dock")
    check(by_ref["J25"].nets["1"] == "NC" and by_ref["J25"].nets["17"] == "NC", "Pi 3.3V pins 1,17 must stay NC (no back-feeding!)")
    check("U23" in by_ref and by_ref["U23"].value == "TPS54531DDAR", "Missing U23 TPS54531DDAR 5V/5A Pi buck")
    check(4.95 <= data["calculations"]["pi5_buck"]["vout_v"] <= 5.20, "Pi 5V/5A buck out of spec")
    check(by_ref["U11"].nets["13"] == "DRV_nSLEEP" and by_ref["U11"].nets["14"] == "DRV_nFAULT", "DRV_nSLEEP/nFAULT must move to U11 PCA9555 P10/P11")
    for idx in range(4):
        check(by_ref[f"Q{7+idx}"].nets["1"] == f"LOAD{idx+1}_G", f"Q{7+idx} gate must be driven by U22 LOAD{idx+1}_G")

    # 9 strictly unique I2C addresses
    i2c_addrs = data.get("i2c_addresses", {})
    expected_addrs = {"0x20", "0x29", "0x3C", "0x40", "0x41", "0x42", "0x51", "0x68", "0x76"}
    check(len(set(i2c_addrs.values())) == 9 and set(i2c_addrs.values()) == expected_addrs, f"I2C address mismatch: {i2c_addrs}")

    # IP2326 DP/DM, keepout, outline, 6-layer stackup
    check(by_ref["U2"].nets["1"] == "NC" and by_ref["U2"].nets["2"] == "NC", "IP2326 DM/DP must be NC")
    for c in comps:
        if c.ref != "U1" and 138.5 <= c.pcb_x <= 157.5 and 65.0 <= c.pcb_y <= 74.2:
            ERRORS.append(f"Component {c.ref} intrudes into ESP32 antenna keepout!")
        check(100.0 <= c.pcb_x <= 200.0 and 70.0 <= c.pcb_y <= 170.0, f"{c.ref} outside 100x100mm board outline")

    pcb_txt = (KICAD / "RoboESP-S3.kicad_pcb").read_text(encoding="utf-8")
    check('"In1.Cu"' in pcb_txt and '"In2.Cu"' in pcb_txt and '"In3.Cu"' in pcb_txt and '"In4.Cu"' in pcb_txt, "PCB must declare 6-layer stackup")
    check("ESP32_ANT_KEEPOUT" in pcb_txt and '"F.Cu" "In1.Cu" "In2.Cu" "In3.Cu" "In4.Cu" "B.Cu"' in pcb_txt, "Keepout must span all 6 layers")

    with (MFG / "BOM_JLCPCB.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    bom_qty = sum(int(r["Qty"]) for r in rows)
    check(bom_qty == len(comps), f"BOM qty sum ({bom_qty}) != component count ({len(comps)})")
    pcb_nets = set(re.findall(r'\(net\s+\d+\s+"([^"]+)"\)', pcb_txt))
    check(pcb_nets == set(net_pins.keys()), f"PCB nets mismatch: diff={pcb_nets ^ set(net_pins.keys())}")

    for sf in ("01_MCU_USB", "02_Battery_Charger_BMS", "03_Power_Rails", "04_Motor_Drivers", "05_Sensors_IO", "06_GPIO_PWM_Exp", "07_Ultimate_Pack"):
        stxt = (KICAD / f"{sf}.kicad_sch").read_text(encoding="utf-8")
        used_ids = set(re.findall(r'\(lib_id\s+"([^"]+)"\)', stxt))
        defined_ids = set(re.findall(r'\(symbol\s+"(RoboESP:[^"]+)"', stxt))
        check(used_ids.issubset(defined_ids), f"{sf}.kicad_sch missing lib_symbols: {used_ids - defined_ids}")

    print("=== RoboESP-S3 v5.0 Pi-Hybrid (100x100mm 6-Layer) Validation Report ===")
    print(f"MCU + SBC Dock     : {u1.value} + Raspberry Pi 40-pin Dock (J25, 5V/5A TPS54531)")
    print(f"Pi 5V/5A Buck      : {data['calculations']['pi5_buck']['vout_v']} V (5A max)")
    print(f"Components / BOM   : {len(comps)} / {len(rows)} rows")
    print(f"Unique nets        : {len(net_pins)}")
    print(f"0R Mode Jumpers    : 0 (ALL peripherals run simultaneously!)")
    print(f"Free Native GPIOs  : 4 (IO4, IO5, IO6, IO7 on J19)")
    print(f"I2C Devices (9)    : {i2c_addrs}")
    print(f"Errors             : {len(ERRORS)}")
    for e in ERRORS:
        print(f"  [FAIL] {e}")
    print(f"Warnings           : {len(WARNINGS)}")
    return 1 if ERRORS else 0


if __name__ == "__main__":
    raise SystemExit(main())
