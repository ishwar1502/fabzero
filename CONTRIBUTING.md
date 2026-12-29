# Contributing to FabZero

Thanks for helping build an open-source **KiCad → Simulator** workflow (`AGPL-3.0-only`)!

## Local Setup (Zero Extra Dependencies)

FabZero core runs on pure **Python 3.10+** standard library — no KiCad install required.

```bash
git clone https://github.com/ishwar1502/fabzero.git
cd fabzero
python -m fabzero validate-catalog
python -m unittest discover -s tests -v
python -m fabzero inspect examples/roboesp_s3_v5/kicad --out out/v5_demo
```

Optionally install the CLI in editable mode:

```bash
pip install -e .
fabzero --version
```

## Adding a Part to `catalog/parts.json`

1. Add a unique key matching the part name in `catalog/parts.json`.
2. Include the required fields (`match_values`, `category`, `sim_backend`, `voltage_v`) matching `catalog/schema.json`.
3. For I2C parts, specify `i2c_base_addr` (`"0xNN"`) and `i2c_addr_bits` mapping footprint pin number → bit value (e.g., `{"1": 1, "2": 2}`). FabZero resolves both direct rails and 1-hop pull-up/pull-down resistor straps automatically.
4. For safety rules (reserved pins, strapping pins, isolated dock pins, voltage-lock pins), declare them under `safety_rules` rather than hardcoding part names in Python.
5. Validate before opening a PR:

```bash
python -m fabzero validate-catalog
python -m unittest discover -s tests -v
```

## Adding a Virtual Chip (`chips/`)

- Place C99 sources and manifest under `chips/<part_name>/`:
  - `<part_name>.chip.c` — portable register-level state machine targeting `velxio-chips` / Wokwi WASM ABI.
  - `<part_name>.chip.json` — pin list, metadata, and UI controls.
- Keep everything licensed `AGPL-3.0-only` for compatibility with upstream [Velxio](https://github.com/davidmonterocrespo24/velxio).

## Pull Request Checklist

- [ ] `python -m fabzero validate-catalog` passes with zero errors.
- [ ] `python -m unittest discover -s tests -v` passes.
- [ ] No hardcoded board-specific hacks added to `fabzero/` core modules.
- [ ] Generated `report.html` stays 100% offline (zero external CDN URLs).
