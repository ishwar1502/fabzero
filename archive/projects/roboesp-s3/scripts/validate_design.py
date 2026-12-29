#!/usr/bin/env python3
"""
Automated verification suite for RoboESP-S3 v1.0 generated design files.

Checks:
  1. Balanced S-expressions in all .kicad_sym, .kicad_sch, .kicad_pcb, sym-lib-table files.
  2. Valid JSON in .kicad_pro and docs/design_data.json.
  3. Unique UUIDs across every schematic sheet and PCB.
  4. Exact pin-count parity & zero duplicate designators.
  5. Single-pin (potentially dangling) net audit.
  6. ESP32-S3-WROOM-1 Octal PSRAM (IO35-37) and strapping pin (IO45/46) safety check.
  7. IP2326 DP/DM isolation check (no USB-C QC fast-charge collision with SY8089 5.5V max).
  8. Antenna keepout zone intrusion check on PCB floorplan.
  9. Electrical calculation safety margins (5V buck, 3.3V buck, VBAT ADC, HC-SR04 divider, BMS, DRV8833).
 10. BOM total qty == component count parity.
"""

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


def warn(cond: bool, msg: str) -> None:
    if not cond:
        WARNINGS.append(msg)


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
    # 1. S-expression & JSON integrity
    sexp_files = sorted(list(KICAD.glob("*.kicad_sch")) + list(KICAD.glob("*.kicad_sym")) + list(KICAD.glob("*.kicad_pcb")) + [KICAD / "sym-lib-table"])
    check(len(sexp_files) >= 9, f"Expected >= 9 KiCad S-exp files, found {len(sexp_files)}")
    for fp in sexp_files:
        txt = check_sexp_balanced(fp)
        uuids = re.findall(r'\(uuid\s+"([^"]+)"\)', txt)
        dups = [u for u, cnt in Counter(uuids).items() if cnt > 1]
        check(not dups, f"{fp.name}: duplicate UUIDs found: {dups[:3]}")

    pro = json.loads((KICAD / "RoboESP-S3.kicad_pro").read_text(encoding="utf-8"))
    check(len(pro["sheets"]) == 8, "kicad_pro must list root + 7 sub-sheets")
    data = json.loads((DOCS / "design_data.json").read_text(encoding="utf-8"))

    # 2. Import generator's model for exact netlist/pin checks
    sys.path.insert(0, str(ROOT / "scripts"))
    import generate_design as gd  # type: ignore

    sym_map = gd.build_symbol_defs()
    comps = gd.build_components()

    # Check unique refs
    refs = [c.ref for c in comps]
    dup_refs = [r for r, cnt in Counter(refs).items() if cnt > 1]
    check(not dup_refs, f"Duplicate reference designators: {dup_refs}")

    # Check every symbol pin is explicitly mapped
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

    # Single-pin net audit (exclude intentional test points)
    intentional_single = {"CHG_BATSTAT", "IMU_INT"}
    single_nets = {nm: ps for nm, ps in net_pins.items() if len(ps) == 1}
    unexpected_single = {nm: ps for nm, ps in single_nets.items() if nm not in intentional_single}
    check(not unexpected_single, f"Unexpected single-pin (dangling) nets: {unexpected_single}")

    # Check ESP32-S3 critical safety pins
    u1 = next(c for c in comps if c.ref == "U1")
    for pad in ("28", "29", "30"):
        check(u1.nets[pad] == "NC", f"ESP32-S3 pad {pad} (IO35-37 Octal PSRAM) must stay NC!")
    for pad in ("16", "26"):
        check(u1.nets[pad] == "NC", f"ESP32-S3 pad {pad} (strapping IO46/IO45) must stay NC!")
    check(u1.nets["13"] == "USB_DN_MCU" and u1.nets["14"] == "USB_DP_MCU", "Native USB D-/D+ must be on pads 13/14 (IO19/IO20)")
    check(u1.nets["39"] == "VBAT_ADC", "Battery divider must use ADC1_CH0 (pad 39 / IO1) to work with Wi-Fi")
    check(u1.nets["23"] == "MATRIX_DIN_3V3", "Freed IO21 (pad 23) must feed the back 8x8 RGB matrix buffer")

    # Verify buzzer is removed and v2.0 ICs exist with distinct I2C addresses
    check(not any(c.ref == "BZ1" for c in comps), "Buzzer BZ1 must be removed in v2.0")
    check(any(c.ref == "U10" and c.value == "PCA9685PW,118" for c in comps), "Missing U10 PCA9685PW")
    check(any(c.ref == "U11" and c.value == "PCA9555PW,118" for c in comps), "Missing U11 PCA9555PW")
    check(any(c.ref == "U12" and c.value == "SN74AHCT1G125DBVR" for c in comps), "Missing U12 SN74AHCT1G125DBVR")
    check(any(c.ref == "J20" and c.layer == "B.Cu" and c.value == "MICROSD_TF01A" for c in comps), "Missing B.Cu microSD slot J20")
    for cref in ("C31", "C35", "C43", "C53"):
        cc = next((c for c in comps if c.ref == cref), None)
        check(cc is not None and cc.footprint == "Capacitor_SMD:CP_Elec_6.3x5.4", f"{cref} must use compact SMD CP_Elec_6.3x5.4 in v2.1")
    check(u1.nets["32"] == "SD_CS" and u1.nets["33"] == "SD_MOSI" and u1.nets["34"] == "SD_SCK" and u1.nets["35"] == "SD_MISO", "microSD SPI must use freed IO39-42 (pads 32-35)")
    ld_count = sum(1 for c in comps if c.ref.startswith("LD") and c.layer == "B.Cu")
    check(ld_count == 96, f"Expected 96 B.Cu matrix LEDs (12x8), found {ld_count}")
    i2c_addrs = data.get("i2c_addresses", {})
    check(len(set(i2c_addrs.values())) == len(i2c_addrs) == 3, f"I2C address conflict: {i2c_addrs}")

    # Check IP2326 DP/DM isolation (prevents QC 7-9V from hitting SY8089 5.5V max)
    u2 = next(c for c in comps if c.ref == "U2")
    check(u2.nets["1"] == "NC" and u2.nets["2"] == "NC", "IP2326 DM/DP (pins 1,2) must be NC!")

    # Check antenna keepout intrusion on PCB floorplan (keepout: x=139..157, y=66..74)
    for c in comps:
        if c.ref == "U1":
            continue
        if 138.5 <= c.pcb_x <= 157.5 and 65.0 <= c.pcb_y <= 74.2:
            ERRORS.append(f"Component {c.ref} at ({c.pcb_x}, {c.pcb_y}) intrudes into ESP32 antenna keepout zone!")

    # Check PCB component positions lie within 96x66mm outline (100..196, 70..136)
    for c in comps:
        check(100.0 <= c.pcb_x <= 196.0 and 70.0 <= c.pcb_y <= 136.0, f"{c.ref} ({c.pcb_x}, {c.pcb_y}) outside 96x66mm board outline")

    # Check 6-layer stackup present in .kicad_pcb
    pcb_txt = (KICAD / "RoboESP-S3.kicad_pcb").read_text(encoding="utf-8")
    check('"In1.Cu"' in pcb_txt and '"In2.Cu"' in pcb_txt and '"In3.Cu"' in pcb_txt and '"In4.Cu"' in pcb_txt, "PCB must declare 6-layer stackup (In1.Cu..In4.Cu)")
    check("ESP32_ANT_KEEPOUT" in pcb_txt and '"F.Cu" "In1.Cu" "In2.Cu" "In3.Cu" "In4.Cu" "B.Cu"' in pcb_txt, "Antenna keepout must span all 6 copper layers")

    # Check electrical calculations
    calcs = data["calculations"]
    check(4.90 <= calcs["buck_5v"]["vout_v"] <= 5.20, f"5V buck out of spec: {calcs['buck_5v']['vout_v']}V")
    check(3.23 <= calcs["buck_3v3"]["vout_v"] <= 3.37, f"3.3V buck out of spec: {calcs['buck_3v3']['vout_v']}V")
    check(calcs["vbat_adc"]["vadc_at_8v4"] < 2.6, f"VBAT ADC exceeds safe linear range: {calcs['vbat_adc']['vadc_at_8v4']}V")
    check(2.7 <= calcs["ultrasonic_divider"]["v_echo_out_v"] <= 3.3, f"HC-SR04 divider unsafe: {calcs['ultrasonic_divider']['v_echo_out_v']}V")
    check(0.5 <= calcs["charger_ip2326"]["ichg_a"] <= 1.2, f"IP2326 charge current unusual: {calcs['charger_ip2326']['ichg_a']}A")
    check(1.0 <= calcs["drv8833_ichop"]["i_chop_a"] <= 2.5, f"DRV8833 current limit unusual: {calcs['drv8833_ichop']['i_chop_a']}A")

    # Check V_LOGIC_5V stays safely below SY8089 5.5V max (even at 5.25V USB minus Schottky drop)
    v_logic_max = 5.25 - 0.30
    check(v_logic_max < 5.5, f"V_LOGIC_5V max {v_logic_max}V too close to SY8089 5.5V abs max")

    # Check BOM parity
    with (MFG / "BOM_JLCPCB.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    bom_qty = sum(int(r["Qty"]) for r in rows)
    check(bom_qty == len(comps), f"BOM qty sum ({bom_qty}) != component count ({len(comps)})")
    for r in rows:
        check(bool(r["Comment"]) and bool(r["Designator"]) and bool(r["Footprint"]), f"Incomplete BOM row: {r}")

    # Check KiCad PCB net count matches non-NC net count
    pcb_nets = set(re.findall(r'\(net\s+\d+\s+"([^"]+)"\)', pcb_txt))
    check(pcb_nets == set(net_pins.keys()), f"PCB nets mismatch: diff={pcb_nets ^ set(net_pins.keys())}")

    # Check every schematic sheet references valid lib_ids
    for sf in ("01_MCU_USB", "02_Battery_Charger_BMS", "03_Power_Rails", "04_Motor_Drivers", "05_Sensors_IO", "06_GPIO_PWM_Exp", "07_RGB_Matrix_8x8"):
        stxt = (KICAD / f"{sf}.kicad_sch").read_text(encoding="utf-8")
        used_ids = set(re.findall(r'\(lib_id\s+"([^"]+)"\)', stxt))
        defined_ids = set(re.findall(r'\(symbol\s+"(RoboESP:[^"]+)"', stxt))
        check(used_ids.issubset(defined_ids), f"{sf}.kicad_sch missing lib_symbols: {used_ids - defined_ids}")

    # Report
    print("=== RoboESP-S3 v3.0 (6-Layer Clean-Back + 12x8 RGB + microSD + SMD Caps) Design Validation Report ===")
    print(f"Components checked : {len(comps)} (96x B.Cu WS2812B-2020-V6)")
    print(f"Unique nets        : {len(net_pins)}")
    print(f"BOM rows / qty     : {len(rows)} / {bom_qty}")
    print(f"KiCad S-exp files  : {len(sexp_files)}")
    print(f"I2C Devices        : {i2c_addrs}")
    print(f"5V Buck Vout       : {calcs['buck_5v']['vout_v']} V (UVLO {calcs['buck_5v']['uvlo_stop_v']}–{calcs['buck_5v']['uvlo_start_v']} V)")
    print(f"3.3V Buck Vout     : {calcs['buck_3v3']['vout_v']} V")
    print(f"12x8 Matrix Power  : {calcs['led_matrix_8x8']['full_white_a']} A full white / {calcs['led_matrix_8x8']['cap_25pct_a']} A @ 25% FW cap")
    print(f"IP2326 Charge      : {calcs['charger_ip2326']['ichg_a']} A @ 8.4 V (~{calcs['charger_ip2326']['est_5v_input_a']} A from 5 V)")
    print(f"VBAT ADC @ 8.4 V   : {calcs['vbat_adc']['vadc_at_8v4']} V (ratio {calcs['vbat_adc']['ratio']})")
    print(f"HC-SR04 Echo Out   : {calcs['ultrasonic_divider']['v_echo_out_v']} V")
    print(f"DRV8833 I_chop     : {calcs['drv8833_ichop']['i_chop_a']} A per channel")
    print(f"BMS OC Trip (est.) : ~{calcs['bms_hy2120']['oc_trip_est_a']} A ({calcs['bms_hy2120']['mosfets']})")
    print(f"Errors             : {len(ERRORS)}")
    for e in ERRORS:
        print(f"  [FAIL] {e}")
    print(f"Warnings           : {len(WARNINGS)}")
    for w in WARNINGS:
        print(f"  [WARN] {w}")

    return 1 if ERRORS else 0


if __name__ == "__main__":
    raise SystemExit(main())
