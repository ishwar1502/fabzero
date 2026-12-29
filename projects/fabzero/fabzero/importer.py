"""Universal KiCad 7/8 project importer -> canonical FabZero board.json."""

from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .sexp_parser import find_all, find_one, get_prop, parse_sexp


def _rot_pt(px: float, py: float, deg: float) -> Tuple[float, float]:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    return px * c + py * s, -px * s + py * c


def _find_main_pcb(kicad_dir: Path) -> Path:
    pcbs = sorted(p for p in kicad_dir.glob("*.kicad_pcb") if ".unrouted." not in p.name)
    if not pcbs:
        raise FileNotFoundError(f"No .kicad_pcb file found in {kicad_dir}")
    return pcbs[0]


def _extract_schematic_metadata(kicad_dir: Path) -> Dict[str, dict]:
    """Read LCSC/DNP/sheet metadata from all .kicad_sch files."""
    meta: Dict[str, dict] = {}
    for sch in sorted(kicad_dir.glob("*.kicad_sch")):
        tree = parse_sexp(sch.read_text(encoding="utf-8"))
        for inst in find_all(tree, "symbol"):
            lib_id = find_one(inst, "lib_id")
            if not lib_id:
                continue
            ref = get_prop(inst, "Reference", "")
            if not ref:
                continue
            dnp_node = find_one(inst, "dnp")
            meta[ref] = {
                "sheet": sch.stem,
                "lcsc": get_prop(inst, "LCSC", ""),
                "dnp": dnp_node is not None and str(dnp_node[1]) == "yes",
                "lib_id": str(lib_id[1]),
            }
    return meta


def load_kicad_project(kicad_dir: Path, catalog_path: Optional[Path] = None) -> dict:
    """Parse a KiCad project folder into a canonical FabZero board graph."""
    pcb_path = _find_main_pcb(kicad_dir)
    tree = parse_sexp(pcb_path.read_text(encoding="utf-8"))
    sch_meta = _extract_schematic_metadata(kicad_dir)

    catalog = {}
    if catalog_path and catalog_path.exists():
        catalog = json.loads(catalog_path.read_text(encoding="utf-8")).get("parts", {})

    # Layers
    layers_node = find_one(tree, "layers")
    copper_layers = []
    if layers_node:
        for item in layers_node[1:]:
            if isinstance(item, list) and len(item) >= 3 and str(item[1]).endswith(".Cu"):
                copper_layers.append(str(item[1]))

    # Board outline from Edge.Cuts gr_rect (fallback to bbox of footprints)
    bounds = None
    for gr in find_all(tree, "gr_rect"):
        lay = find_one(gr, "layer")
        if lay and str(lay[1]) == "Edge.Cuts":
            st, en = find_one(gr, "start"), find_one(gr, "end")
            if st and en:
                bounds = [float(st[1]), float(st[2]), float(en[1]), float(en[2])]
                break

    # Keepout zones
    keepouts = []
    for z in find_all(tree, "zone"):
        if find_one(z, "keepout"):
            nm_node = find_one(z, "name")
            poly = find_one(z, "polygon")
            pts_node = find_one(poly, "pts") if poly else None
            if pts_node:
                xys = [(float(p[1]), float(p[2])) for p in find_all(pts_node, "xy")]
                if xys:
                    xs, ys = [p[0] for p in xys], [p[1] for p in xys]
                    keepouts.append({
                        "name": str(nm_node[1]) if nm_node else "KEEPOUT",
                        "bbox": [min(xs), min(ys), max(xs), max(ys)],
                    })

    # Nets
    net_id_to_name: Dict[int, str] = {}
    for n in find_all(tree, "net"):
        if len(n) >= 3 and int(n[1]) > 0:
            net_id_to_name[int(n[1])] = str(n[2])

    # Components & pin->net connectivity
    components: List[dict] = []
    net_pins: Dict[str, List[str]] = defaultdict(list)

    for fp in find_all(tree, "footprint"):
        fp_name = str(fp[1]) if len(fp) >= 2 else ""
        ref = get_prop(fp, "Reference", "")
        val = get_prop(fp, "Value", "")
        at = find_one(fp, "at")
        ln = find_one(fp, "layer")
        if not ref or not at:
            continue
        fx, fy = float(at[1]), float(at[2])
        frot = float(at[3]) if len(at) >= 4 else 0.0
        flay = str(ln[1]) if ln else "F.Cu"

        pins: Dict[str, str] = {}
        pad_coords: List[dict] = []
        for p in find_all(fp, "pad"):
            pnum = str(p[1]) if len(p) >= 2 else ""
            ptype = str(p[2]) if len(p) >= 3 else ""
            pat = find_one(p, "at")
            pnet = find_one(p, "net")
            nm = str(pnet[2]) if pnet and len(pnet) >= 3 else ""
            if pnum:
                pins[pnum] = nm if nm else "NC"
                if nm:
                    net_pins[nm].append(f"{ref}.{pnum}")
            if pat:
                rx, ry = _rot_pt(float(pat[1]), float(pat[2]), frot)
                pad_coords.append({
                    "pin": pnum,
                    "type": ptype,
                    "net": nm,
                    "x": round(fx + rx, 3),
                    "y": round(fy + ry, 3),
                })

        smeta = sch_meta.get(ref, {})
        cat_key, cat_entry = _match_catalog(val, smeta.get("lcsc", ""), fp_name, catalog)
        components.append({
            "ref": ref,
            "value": val,
            "footprint": fp_name,
            "layer": flay,
            "x": round(fx, 3),
            "y": round(fy, 3),
            "rot": round(frot, 1),
            "sheet": smeta.get("sheet", ""),
            "lcsc": smeta.get("lcsc", ""),
            "dnp": smeta.get("dnp", False),
            "pins": pins,
            "pads": pad_coords,
            "catalog_id": cat_key,
            "sim_backend": cat_entry.get("sim_backend", "passive" if ref.startswith(("R", "C", "L", "D", "TP", "JP", "H", "Y")) else "unmapped"),
            "category": cat_entry.get("category", "passive"),
        })

    # Track/via stats
    segs_by_layer: Dict[str, int] = defaultdict(int)
    for s in find_all(tree, "segment"):
        lay = find_one(s, "layer")
        if lay:
            segs_by_layer[str(lay[1])] += 1
    via_count = len(find_all(tree, "via"))

    if bounds is None and components:
        xs = [c["x"] for c in components]
        ys = [c["y"] for c in components]
        bounds = [min(xs) - 2, min(ys) - 2, max(xs) + 2, max(ys) + 2]
    bx0, by0, bx1, by1 = bounds or [0, 0, 100, 100]

    # Project name from .kicad_pro or pcb stem
    proj_name = pcb_path.stem
    return {
        "schema": "fabzero/board@0.1",
        "project": proj_name,
        "source_pcb": str(pcb_path.name),
        "dimensions_mm": {"width": round(bx1 - bx0, 2), "height": round(by1 - by0, 2), "bounds": bounds},
        "copper_layers": copper_layers,
        "layer_count": len(copper_layers),
        "keepouts": keepouts,
        "routing_stats": {"segments_total": sum(segs_by_layer.values()), "segments_by_layer": dict(segs_by_layer), "vias": via_count},
        "component_count": len(components),
        "net_count": len(net_pins),
        "components": components,
        "nets": {k: sorted(v) for k, v in sorted(net_pins.items())},
    }


def _match_catalog(value: str, lcsc: str, footprint: str, catalog: dict) -> Tuple[Optional[str], dict]:
    val_u = value.upper()
    lcsc_u = lcsc.upper()
    for key, entry in catalog.items():
        if lcsc_u and lcsc_u in [x.upper() for x in entry.get("lcsc", [])]:
            return key, entry
        for pat in entry.get("match_values", []):
            if pat.upper() in val_u:
                return key, entry
    return None, {}
