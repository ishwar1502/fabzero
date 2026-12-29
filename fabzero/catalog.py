"""Catalog loader and schema validator (pure Python stdlib)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Tuple

VALID_BACKENDS = {
    "velxio_mcu",
    "velxio_linux",
    "velxio_builtin",
    "wasm_chip",
    "power_behavioral",
    "passive",
}
_SCHEMA_RE = re.compile(r"^fabzero/catalog@\d+\.\d+$")
_HEX_ADDR_RE = re.compile(r"^0x[0-9A-Fa-f]{2}$")
_LCSC_RE = re.compile(r"^C\d+$")


def default_catalog_path() -> Path:
    return Path(__file__).resolve().parent.parent / "catalog" / "parts.json"


def load_catalog(catalog_path: Path | None = None) -> dict:
    path = catalog_path or default_catalog_path()
    if not path.exists():
        return {"schema": "fabzero/catalog@0.2", "parts": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def validate_catalog(catalog_path: Path | None = None) -> Tuple[bool, List[str]]:
    """Validate a FabZero parts.json catalog against FabZero catalog rules."""
    path = catalog_path or default_catalog_path()
    errors: List[str] = []
    if not path.exists():
        return False, [f"Catalog file not found: {path}"]

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return False, [f"Invalid JSON: {exc}"]

    if not isinstance(data, dict):
        return False, ["Catalog root must be a JSON object."]

    schema = data.get("schema", "")
    if not isinstance(schema, str) or not _SCHEMA_RE.match(schema):
        errors.append(f"Invalid or missing 'schema' field: {schema!r} (expected 'fabzero/catalog@X.Y').")

    parts = data.get("parts")
    if not isinstance(parts, dict) or not parts:
        errors.append("'parts' must be a non-empty JSON object.")
        return False, errors

    seen_lcsc: Dict[str, str] = {}
    for key, entry in parts.items():
        if not isinstance(entry, dict):
            errors.append(f"[{key}] entry must be an object.")
            continue
        for req in ("match_values", "category", "sim_backend", "voltage_v"):
            if req not in entry:
                errors.append(f"[{key}] missing required field '{req}'.")

        mvals = entry.get("match_values")
        if not isinstance(mvals, list) or not mvals or not all(isinstance(v, str) and v.strip() for v in mvals):
            errors.append(f"[{key}] 'match_values' must be a non-empty list of non-empty strings.")

        backend = entry.get("sim_backend")
        if backend not in VALID_BACKENDS:
            errors.append(f"[{key}] invalid sim_backend {backend!r} (allowed: {sorted(VALID_BACKENDS)}).")

        v = entry.get("voltage_v")
        if not isinstance(v, (int, float)) or isinstance(v, bool) or v <= 0:
            errors.append(f"[{key}] 'voltage_v' must be a positive number.")

        if "max_io_v" in entry:
            mv = entry["max_io_v"]
            if not isinstance(mv, (int, float)) or isinstance(mv, bool) or mv <= 0:
                errors.append(f"[{key}] 'max_io_v' must be a positive number.")

        lcscs = entry.get("lcsc", [])
        if not isinstance(lcscs, list):
            errors.append(f"[{key}] 'lcsc' must be a list.")
        else:
            for code in lcscs:
                if not isinstance(code, str) or not _LCSC_RE.match(code):
                    errors.append(f"[{key}] invalid LCSC code {code!r} (expected 'C<digits>').")
                elif code in seen_lcsc and seen_lcsc[code] != key:
                    errors.append(f"[{key}] duplicate LCSC code {code} already claimed by '{seen_lcsc[code]}'.")
                else:
                    seen_lcsc[code] = key

        if "i2c_base_addr" in entry:
            addr = entry["i2c_base_addr"]
            if not isinstance(addr, str) or not _HEX_ADDR_RE.match(addr):
                errors.append(f"[{key}] invalid 'i2c_base_addr' {addr!r} (expected '0xNN').")
            else:
                val = int(addr, 16)
                if not (0x08 <= val <= 0x77):
                    errors.append(f"[{key}] 'i2c_base_addr' {addr} is outside 7-bit user range 0x08..0x77.")

        if "i2c_addr_bits" in entry:
            bits = entry["i2c_addr_bits"]
            if not isinstance(bits, dict):
                errors.append(f"[{key}] 'i2c_addr_bits' must be an object mapping pin -> bit mask.")
            else:
                for pin, mask in bits.items():
                    if not isinstance(mask, int) or isinstance(mask, bool) or not (1 <= mask <= 127):
                        errors.append(f"[{key}] invalid bit mask {mask!r} for address pin {pin!r}.")

    return len(errors) == 0, errors
