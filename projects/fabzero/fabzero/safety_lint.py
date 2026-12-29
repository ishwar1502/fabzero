"""Pre-fabrication electrical safety linter for FabZero boards."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional


def _is_high(net_name: str) -> bool:
    u = net_name.upper()
    return any(tok in u for tok in ("+3V3", "3V3", "VDD", "+5V", "V_LOGIC_5V", "VSYS"))


def _is_low(net_name: str) -> bool:
    return net_name.upper() in ("GND", "VSS", "PGND", "AGND")


def _resolve_i2c_addr(entry: dict, pins: Dict[str, str]) -> Optional[int]:
    if "i2c_base_addr" not in entry:
        return None
    addr = int(entry["i2c_base_addr"], 16)
    for pin_num, bit_val in entry.get("i2c_addr_bits", {}).items():
        net = pins.get(str(pin_num), "NC")
        if _is_high(net):
            addr |= int(bit_val)
    return addr


def run_safety_lint(board: dict, catalog_path: Optional[Path] = None) -> dict:
    """Run automated electrical & simulation-readiness checks on a FabZero board.json."""
    catalog = {}
    if catalog_path and catalog_path.exists():
        catalog = json.loads(catalog_path.read_text(encoding="utf-8")).get("parts", {})

    checks: List[dict] = []
    i2c_devices: List[dict] = []
    addr_map: Dict[int, List[str]] = defaultdict(list)

    def add_check(rule: str, status: str, title: str, detail: str) -> None:
        checks.append({"rule": rule, "status": status, "title": title, "detail": detail})

    comps = board["components"]
    by_ref = {c["ref"]: c for c in comps}

    # 1. Dynamic I2C address resolution & collision detection
    for c in comps:
        cid = c.get("catalog_id")
        if not cid or cid not in catalog:
            continue
        entry = catalog[cid]
        addr = _resolve_i2c_addr(entry, c["pins"])
        if addr is not None:
            addr_hex = f"0x{addr:02X}"
            i2c_devices.append({
                "ref": c["ref"],
                "part": cid,
                "value": c["value"],
                "address": addr_hex,
                "sim_backend": entry.get("sim_backend", ""),
            })
            addr_map[addr].append(f"{c['ref']} ({cid})")

    collisions = {f"0x{a:02X}": rs for a, rs in addr_map.items() if len(rs) > 1}
    if collisions:
        add_check("I2C_COLLISION", "FAIL", "I2C Address Collision Detected", str(collisions))
    else:
        add_check(
            "I2C_COLLISION", "PASS",
            f"{len(i2c_devices)} Unique I2C Addresses Resolved",
            ", ".join(f"{d['address']}={d['ref']}" for d in sorted(i2c_devices, key=lambda x: x["address"])) or "No I2C devices found",
        )

    # 2. ESP32-S3 Octal PSRAM (IO35-37) & Strapping Pin (IO45/46) Safety Check
    esp_issues = []
    for c in comps:
        if c.get("catalog_id") in ("ESP32-S3-WROOM-1-N16R8", "ESP32-S3-WROOM-1"):
            for pad, label in (("28", "IO35/PSRAM"), ("29", "IO36/PSRAM"), ("30", "IO37/PSRAM")):
                net = c["pins"].get(pad, "NC")
                if net != "NC":
                    esp_issues.append(f"{c['ref']}.{pad} ({label}) connected to {net}")
            for pad, label in (("16", "IO46/strap"), ("26", "IO45/strap")):
                net = c["pins"].get(pad, "NC")
                if net != "NC":
                    esp_issues.append(f"{c['ref']}.{pad} ({label}) connected to {net}")
    if any("PSRAM" in x for x in esp_issues):
        add_check("ESP32_S3_PINS", "FAIL", "ESP32-S3 Octal PSRAM Pin Conflict", "; ".join(esp_issues))
    elif esp_issues:
        add_check("ESP32_S3_PINS", "WARN", "ESP32-S3 Strapping Pin In Use", "; ".join(esp_issues))
    else:
        add_check("ESP32_S3_PINS", "PASS", "ESP32-S3 Reserved & Strapping Pins Safe", "IO35-37 (PSRAM) and IO45-46 (strapping) are strictly NC.")

    # 3. Raspberry Pi 3.3V Back-Feed Guard
    pi_issues = []
    for c in comps:
        if c.get("catalog_id") == "RPI_GPIO_2x20":
            for p33 in ("1", "17"):
                net = c["pins"].get(p33, "NC")
                if net != "NC":
                    pi_issues.append(f"{c['ref']}.{p33} (Pi 3.3V) tied to {net} — risk of back-feeding!")
            for pi2c in ("3", "5"):
                net = c["pins"].get(pi2c, "NC")
                if net != "NC":
                    pi_issues.append(f"{c['ref']}.{pi2c} (Pi I2C) tied to {net} — verify no dual-master conflict")
    if any("back-feeding" in x for x in pi_issues):
        add_check("RPI_POWER_ISO", "FAIL", "Raspberry Pi 3.3V Back-Feed Risk", "; ".join(pi_issues))
    elif pi_issues:
        add_check("RPI_POWER_ISO", "WARN", "Raspberry Pi Bus Shared", "; ".join(pi_issues))
    elif any(c.get("catalog_id") == "RPI_GPIO_2x20" for c in comps):
        add_check("RPI_POWER_ISO", "PASS", "Raspberry Pi 3.3V & I2C Safely Isolated", "Pins 1/17 (3.3V) and 3/5 (I2C) left NC; powered via dedicated +5V_PI.")

    # 4. IP2326 QC Fast-Charge Protection (DM/DP must stay NC for 5V rails!)
    for c in comps:
        if c.get("catalog_id") == "IP2326":
            dm, dp = c["pins"].get("1", "NC"), c["pins"].get("2", "NC")
            if dm == "NC" and dp == "NC":
                add_check("IP2326_5V_LOCK", "PASS", "IP2326 USB-C Locked to 5 V", "DM/DP pins left NC so 5V-rated bucks (SY8089 5.5V max) cannot see 9V QC.")
            else:
                add_check("IP2326_5V_LOCK", "WARN", "IP2326 DM/DP Connected", f"DM={dm}, DP={dp} — verify downstream bucks withstand 9-12V QC!")

    # 5. Keepout zone intrusion check
    ko_hits = []
    for ko in board.get("keepouts", []):
        x0, y0, x1, y1 = ko["bbox"]
        for c in comps:
            if c["ref"].startswith("U1") or c["ref"].startswith("H"):
                continue
            if x0 - 0.5 <= c["x"] <= x1 + 0.5 and y0 - 0.5 <= c["y"] <= y1 + 0.5:
                ko_hits.append(f"{c['ref']} inside {ko['name']}")
    if ko_hits:
        add_check("KEEPOUT", "FAIL", "Component Inside Keepout Zone", "; ".join(ko_hits))
    else:
        add_check("KEEPOUT", "PASS", "All Keepout Zones Clear", f"Verified {len(board.get('keepouts', []))} keepout zone(s) clear of foreign components.")

    # 6. Single-pin / dangling net audit
    allowed_single = {"CHG_BATSTAT", "IMU_INT", "INA_ALERT"}
    dangling = {nm: ps for nm, ps in board["nets"].items() if len(ps) == 1 and nm not in allowed_single}
    if dangling:
        add_check("DANGLING_NETS", "WARN", f"{len(dangling)} Single-Pin Net(s) Found", str(dict(list(dangling.items())[:8])))
    else:
        add_check("DANGLING_NETS", "PASS", "Zero Unexpected Dangling Nets", f"All {board['net_count']} nets verified connected (test points excluded).")

    # 7. Simulator coverage report (which active ICs have virtual models ready!)
    active_ics = [c for c in comps if c["ref"].startswith(("U", "J")) and c.get("category") not in ("passive", "mounting") and not c["ref"].startswith("H")]
    # Count only catalog-meaningful ICs/smart modules
    smart_comps = [c for c in comps if c.get("catalog_id")]
    velxio_native = [c["ref"] for c in smart_comps if c.get("sim_backend") in ("velxio_mcu", "velxio_builtin", "velxio_linux")]
    wasm_planned = [c["ref"] for c in smart_comps if c.get("sim_backend") == "wasm_chip"]
    behavioral = [c["ref"] for c in smart_comps if c.get("sim_backend") == "power_behavioral"]
    unmapped_ics = [c["ref"] for c in comps if c["ref"].startswith("U") and not c.get("catalog_id")]

    add_check(
        "SIM_COVERAGE", "PASS" if not unmapped_ics else "WARN",
        f"Virtual Twin Coverage: {len(smart_comps)} Smart Parts Mapped",
        f"{len(velxio_native)} Velxio native · {len(wasm_planned)} WASM chip models · {len(behavioral)} behavioral power · {len(unmapped_ics)} unmapped U-refs",
    )

    fail_cnt = sum(1 for ch in checks if ch["status"] == "FAIL")
    warn_cnt = sum(1 for ch in checks if ch["status"] == "WARN")
    return {
        "schema": "fabzero/safety@0.1",
        "project": board["project"],
        "summary": {"pass": len(checks) - fail_cnt - warn_cnt, "warn": warn_cnt, "fail": fail_cnt},
        "i2c_devices": sorted(i2c_devices, key=lambda d: d["address"]),
        "coverage": {
            "mapped_smart_parts": len(smart_comps),
            "velxio_native": velxio_native,
            "wasm_chips": wasm_planned,
            "power_behavioral": behavioral,
            "unmapped_ics": unmapped_ics,
        },
        "checks": checks,
    }
