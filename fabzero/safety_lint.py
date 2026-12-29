"""Pre-fabrication electrical safety linter for FabZero boards (rule-driven, zero magic board hacks)."""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from .catalog import load_catalog

_HIGH_RAIL_RE = re.compile(
    r"^(?:\+?3V3(?:_[A-Z0-9]+)?|\+?3\.3V(?:_[A-Z0-9]+)?|\+?5V(?:_[A-Z0-9]+)?|V_LOGIC_5V|VDD(?:_[A-Z0-9]+)?|VSYS|VCC(?:_[A-Z0-9]+)?)$",
    re.IGNORECASE,
)
_FIVE_V_RAIL_RE = re.compile(r"(?:^\+?5V(?:_[A-Z0-9]+)?$|^V_LOGIC_5V$|^VBUS$|^VMOT$|^VBAT$|^V_BAT$)", re.IGNORECASE)
_LOW_RAIL_NAMES = {"GND", "VSS", "PGND", "AGND", "DGND", "EARTH", "0V"}


def _is_low(net_name: str) -> bool:
    return net_name.upper() in _LOW_RAIL_NAMES


def _is_high(net_name: str) -> bool:
    if _is_low(net_name):
        return False
    return bool(_HIGH_RAIL_RE.search(net_name))


def _is_over_3v3_rail(net_name: str) -> bool:
    u = net_name.upper()
    if _is_low(u) or "ADC" in u or "SNS" in u or "SENSE" in u or "DIV" in u or "LED" in u or "EN" in u:
        return False
    return bool(_FIVE_V_RAIL_RE.match(u))


def _build_resistor_adjacency(comps: List[dict]) -> Dict[str, List[Tuple[str, str]]]:
    """Map net -> list of (other_net, resistor_ref) for 2-pin populated resistors."""
    adj: Dict[str, List[Tuple[str, str]]] = defaultdict(list)
    for c in comps:
        if c.get("dnp") or not c["ref"].startswith("R"):
            continue
        pins = [n for n in c["pins"].values() if n and n != "NC"]
        if len(pins) == 2 and pins[0] != pins[1]:
            adj[pins[0]].append((pins[1], c["ref"]))
            adj[pins[1]].append((pins[0], c["ref"]))
    return adj


def _resolve_strap_level(
    net: str,
    res_adj: Dict[str, List[Tuple[str, str]]],
) -> Tuple[str, str]:
    """Resolve strap pin logic level via direct rail or 1-hop pull-up/pull-down resistor."""
    if not net or net == "NC":
        return "nc", "NC"
    if _is_high(net):
        return "high", net
    if _is_low(net):
        return "low", net
    # Check 1-hop pull-up / pull-down resistor straps
    for other, rref in res_adj.get(net, []):
        if _is_high(other):
            return "high", f"{net} via {rref}->{other}"
        if _is_low(other):
            return "low", f"{net} via {rref}->{other}"
    return "float", net


def _resolve_i2c_addr(
    entry: dict,
    pins: Dict[str, str],
    res_adj: Dict[str, List[Tuple[str, str]]],
) -> Tuple[Optional[int], List[dict]]:
    if "i2c_base_addr" not in entry:
        return None, []
    addr = int(entry["i2c_base_addr"], 16)
    straps: List[dict] = []
    for pin_num, bit_val in entry.get("i2c_addr_bits", {}).items():
        net = pins.get(str(pin_num), "NC")
        level, source = _resolve_strap_level(net, res_adj)
        if level == "high":
            addr |= int(bit_val)
        straps.append({"pin": str(pin_num), "bit": int(bit_val), "level": level, "source": source})
    return addr, straps


def _has_divider_to_gnd(net: str, res_adj: Dict[str, List[Tuple[str, str]]]) -> bool:
    return any(_is_low(other) for other, _ in res_adj.get(net, []))


def _detect_power_rails(board: dict) -> List[dict]:
    """Summarize detected power/ground rails from net names and pin counts."""
    rails = []
    for net, pins in board["nets"].items():
        u = net.upper()
        if _is_low(u) or any(tok in u for tok in ("+3V3", "3V3", "+5V", "V_LOGIC_5V", "VBUS", "VMOT", "VBAT", "VSYS", "VDD")):
            if "ADC" in u or "BTN" in u or "STAT" in u:
                continue
            kind = "ground" if _is_low(u) else "power"
            rails.append({"net": net, "kind": kind, "pin_count": len(pins)})
    rails.sort(key=lambda r: (r["kind"] != "power", -r["pin_count"], r["net"]))
    return rails


def run_safety_lint(
    board: dict,
    catalog_path: Optional[Path] = None,
    config: Optional[dict] = None,
) -> dict:
    """Run automated declarative electrical & simulation-readiness checks on a FabZero board.json."""
    cfg = config or {}
    catalog = load_catalog(catalog_path).get("parts", {})
    allowed_single: Set[str] = set(cfg.get("allowed_single_pin_nets", []))
    ignore_keepout_refs: Set[str] = set(cfg.get("ignore_keepout_refs", []))

    checks: List[dict] = []
    i2c_devices: List[dict] = []
    addr_map: Dict[int, List[str]] = defaultdict(list)

    def add_check(rule: str, status: str, title: str, detail: str) -> None:
        checks.append({"rule": rule, "status": status, "title": title, "detail": detail})

    comps = board["components"]
    res_adj = _build_resistor_adjacency(comps)

    # 1. Duplicate reference designator check
    dup_refs = board.get("duplicate_refs", [])
    if dup_refs:
        add_check("DUPLICATE_REFDES", "FAIL", f"{len(dup_refs)} Duplicate Reference Designator(s)", ", ".join(dup_refs))
    else:
        add_check("DUPLICATE_REFDES", "PASS", "All Reference Designators Unique", f"Verified {len(comps)} placed footprints with zero duplicates.")

    # 2. Dynamic I2C address resolution (direct + 1-hop resistor straps) & collision detection
    for c in comps:
        cid = c.get("catalog_id")
        if not cid or cid not in catalog:
            continue
        entry = catalog[cid]
        addr, straps = _resolve_i2c_addr(entry, c["pins"], res_adj)
        if addr is not None:
            addr_hex = f"0x{addr:02X}"
            is_dnp = bool(c.get("dnp", False))
            i2c_devices.append({
                "ref": c["ref"],
                "part": cid,
                "value": c["value"],
                "address": addr_hex,
                "dnp": is_dnp,
                "straps": straps,
                "sim_backend": entry.get("sim_backend", ""),
            })
            if not is_dnp:
                addr_map[addr].append(f"{c['ref']} ({cid})")

    collisions = {f"0x{a:02X}": rs for a, rs in addr_map.items() if len(rs) > 1}
    active_i2c = [d for d in i2c_devices if not d["dnp"]]
    if collisions:
        add_check("I2C_COLLISION", "FAIL", "I2C Address Collision Detected", str(collisions))
    else:
        dnp_note = f" ({len(i2c_devices) - len(active_i2c)} DNP skipped)" if len(i2c_devices) != len(active_i2c) else ""
        add_check(
            "I2C_COLLISION",
            "PASS",
            f"{len(active_i2c)} Unique I2C Addresses Resolved{dnp_note}",
            ", ".join(f"{d['address']}={d['ref']}" for d in sorted(active_i2c, key=lambda x: x["address"])) or "No I2C devices found",
        )

    # 3. Declarative MCU reserved & strapping pin checks (e.g., ESP32_S3_PINS, ESP32_C3_PINS)
    mcu_rules_seen: Set[str] = set()
    for c in comps:
        if c.get("dnp"):
            continue
        cid = c.get("catalog_id")
        entry = catalog.get(cid, {}) if cid else {}
        srules = entry.get("safety_rules", {})
        reserved = srules.get("reserved_pins", {})
        strapping = srules.get("strapping_pins", {})
        if not reserved and not strapping:
            continue
        rule_id = srules.get("rule_id", "MCU_PIN_SAFETY")
        mcu_rules_seen.add(rule_id)
        fails, warns = [], []
        for pad, label in reserved.items():
            net = c["pins"].get(str(pad), "NC")
            if net != "NC":
                fails.append(f"{c['ref']}.{pad} ({label}) connected to {net}")
        for pad, label in strapping.items():
            net = c["pins"].get(str(pad), "NC")
            if net != "NC":
                warns.append(f"{c['ref']}.{pad} ({label}) connected to {net}")
        if fails:
            add_check(rule_id, "FAIL", f"{cid} Reserved Pin Conflict", "; ".join(fails + warns))
        elif warns:
            add_check(rule_id, "WARN", f"{cid} Strapping Pin In Use", "; ".join(warns))
        else:
            r_list = ", ".join(reserved.values()) or "none"
            s_list = ", ".join(strapping.values()) or "none"
            add_check(rule_id, "PASS", f"{cid} Reserved & Strapping Pins Safe", f"Reserved ({r_list}) and strapping ({s_list}) are strictly NC.")

    # 4. Declarative SBC / Dock power & bus isolation checks (e.g., RPI_POWER_ISO)
    for c in comps:
        if c.get("dnp"):
            continue
        cid = c.get("catalog_id")
        entry = catalog.get(cid, {}) if cid else {}
        srules = entry.get("safety_rules", {})
        iso_pwr = srules.get("isolated_power_pins", {})
        iso_bus = srules.get("isolated_bus_pins", {})
        if not iso_pwr and not iso_bus:
            continue
        rule_id = srules.get("rule_id", "SBC_POWER_ISO")
        fails, warns = [], []
        for pad, label in iso_pwr.items():
            net = c["pins"].get(str(pad), "NC")
            if net != "NC":
                fails.append(f"{c['ref']}.{pad} ({label}) tied to {net} — risk of back-feeding!")
        for pad, label in iso_bus.items():
            net = c["pins"].get(str(pad), "NC")
            if net != "NC":
                warns.append(f"{c['ref']}.{pad} ({label}) tied to {net} — verify no dual-master conflict")
        if fails:
            add_check(rule_id, "FAIL", f"{cid} 3.3V Back-Feed Risk", "; ".join(fails + warns))
        elif warns:
            add_check(rule_id, "WARN", f"{cid} Bus Shared With Host", "; ".join(warns))
        else:
            add_check(
                rule_id,
                "PASS",
                f"{cid} Isolated Pins Safe",
                f"Power pins ({', '.join(iso_pwr.keys())}) and bus pins ({', '.join(iso_bus.keys())}) left NC.",
            )

    # 5. Declarative charger/regulator voltage-lock pins (e.g., IP2326_5V_LOCK)
    for c in comps:
        if c.get("dnp"):
            continue
        cid = c.get("catalog_id")
        entry = catalog.get(cid, {}) if cid else {}
        srules = entry.get("safety_rules", {})
        lock_pins = srules.get("voltage_lock_pins", {})
        if not lock_pins:
            continue
        rule_id = srules.get("rule_id", "CHARGER_5V_LOCK")
        used = [f"{lbl}={c['pins'].get(str(p), 'NC')}" for p, lbl in lock_pins.items() if c["pins"].get(str(p), "NC") != "NC"]
        if not used:
            add_check(
                rule_id,
                "PASS",
                srules.get("lock_title", f"{cid} Voltage Lock Safe"),
                srules.get("lock_pass_detail", f"Lock pins ({', '.join(lock_pins.values())}) left NC."),
            )
        else:
            add_check(
                rule_id,
                "WARN",
                srules.get("lock_warn_title", f"{cid} Voltage Lock Pin Connected"),
                f"{', '.join(used)} — {srules.get('lock_warn_detail', 'verify downstream voltage rating')}",
            )

    # 6. Voltage-domain mismatch check (direct >3.6V rail tied to a 3.3V MCU IO pin)
    v_issues = []
    for c in comps:
        if c.get("dnp"):
            continue
        cid = c.get("catalog_id")
        entry = catalog.get(cid, {}) if cid else {}
        max_io_v = entry.get("max_io_v")
        if not max_io_v or max_io_v > 3.6:
            continue
        pwr_pins = set(str(p) for p in entry.get("safety_rules", {}).get("power_pins", []))
        for pin_num, net in c["pins"].items():
            if pin_num in pwr_pins or not net or net == "NC":
                continue
            if _is_over_3v3_rail(net):
                if not _has_divider_to_gnd(net, res_adj):
                    v_issues.append(f"{c['ref']}.{pin_num} (max {max_io_v}V) wired directly to {net}")
    if v_issues:
        add_check("VOLTAGE_DOMAIN", "FAIL", "Direct Over-Voltage On MCU IO Pin", "; ".join(v_issues[:8]))
    else:
        add_check("VOLTAGE_DOMAIN", "PASS", "MCU IO Voltage Domains Safe", "Zero direct >3.6V power rails tied to 3.3V MCU signal pins.")

    # 7. Keepout zone intrusion check (skips catalog keepout owners, mounting holes, and configured overrides)
    ko_hits = []
    for ko in board.get("keepouts", []):
        x0, y0, x1, y1 = ko["bbox"]
        for c in comps:
            if c["ref"] in ignore_keepout_refs or c.get("category") == "mounting" or c["ref"].startswith("H"):
                continue
            cid = c.get("catalog_id")
            entry = catalog.get(cid, {}) if cid else {}
            if entry.get("keepout_owner"):
                continue
            if x0 - 0.5 <= c["x"] <= x1 + 0.5 and y0 - 0.5 <= c["y"] <= y1 + 0.5:
                ko_hits.append(f"{c['ref']} inside {ko['name']}")
    if ko_hits:
        add_check("KEEPOUT", "FAIL", "Component Inside Keepout Zone", "; ".join(ko_hits))
    else:
        add_check(
            "KEEPOUT",
            "PASS",
            "All Keepout Zones Clear",
            f"Verified {len(board.get('keepouts', []))} keepout zone(s) clear of foreign components.",
        )

    # 8. Single-pin / dangling net audit
    dangling = {nm: ps for nm, ps in board["nets"].items() if len(ps) == 1 and nm not in allowed_single}
    if dangling:
        add_check("DANGLING_NETS", "WARN", f"{len(dangling)} Single-Pin Net(s) Found", str(dict(list(dangling.items())[:8])))
    else:
        add_check("DANGLING_NETS", "PASS", "Zero Unexpected Dangling Nets", f"All {board['net_count']} nets verified connected (test points excluded).")

    # 9. Simulator coverage report
    smart_comps = [c for c in comps if c.get("catalog_id")]
    velxio_native = [c["ref"] for c in smart_comps if c.get("sim_backend") in ("velxio_mcu", "velxio_builtin", "velxio_linux")]
    wasm_planned = [c["ref"] for c in smart_comps if c.get("sim_backend") == "wasm_chip"]
    behavioral = [c["ref"] for c in smart_comps if c.get("sim_backend") == "power_behavioral"]
    unmapped_ics = [c["ref"] for c in comps if c["ref"].startswith("U") and not c.get("catalog_id") and not c.get("dnp")]
    dnp_smart = [c["ref"] for c in smart_comps if c.get("dnp")]

    add_check(
        "SIM_COVERAGE",
        "PASS" if not unmapped_ics else "WARN",
        f"Virtual Twin Coverage: {len(smart_comps)} Smart Parts Mapped",
        f"{len(velxio_native)} Velxio native · {len(wasm_planned)} WASM chip models · {len(behavioral)} behavioral power · {len(unmapped_ics)} unmapped U-refs"
        + (f" ({len(dnp_smart)} DNP)" if dnp_smart else ""),
    )

    fail_cnt = sum(1 for ch in checks if ch["status"] == "FAIL")
    warn_cnt = sum(1 for ch in checks if ch["status"] == "WARN")
    return {
        "schema": "fabzero/safety@0.2",
        "project": board["project"],
        "summary": {"pass": len(checks) - fail_cnt - warn_cnt, "warn": warn_cnt, "fail": fail_cnt},
        "i2c_devices": sorted(i2c_devices, key=lambda d: (d["address"], d["ref"])),
        "power_rails": _detect_power_rails(board),
        "coverage": {
            "mapped_smart_parts": len(smart_comps),
            "velxio_native": velxio_native,
            "wasm_chips": wasm_planned,
            "power_behavioral": behavioral,
            "unmapped_ics": unmapped_ics,
            "dnp_smart": dnp_smart,
        },
        "checks": checks,
    }
