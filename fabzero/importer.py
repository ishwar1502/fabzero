"""Universal KiCad 7/8 project importer -> canonical FabZero board.json."""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .catalog import load_catalog
from .sexp_parser import find_all, find_one, get_prop, parse_sexp


def _rot_pt(px: float, py: float, deg: float) -> Tuple[float, float]:
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    return px * c + py * s, -px * s + py * c


def _find_main_pcb(kicad_dir: Path) -> Path:
    if kicad_dir.is_file() and kicad_dir.suffix == ".kicad_pcb":
        return kicad_dir
    pcbs = sorted(p for p in kicad_dir.glob("*.kicad_pcb") if ".unrouted." not in p.name)
    if not pcbs:
        raise FileNotFoundError(f"No .kicad_pcb file found in {kicad_dir}")
    pros = list(kicad_dir.glob("*.kicad_pro"))
    if pros:
        pro_stem = pros[0].stem
        for p in pcbs:
            if p.stem == pro_stem:
                return p
    return pcbs[0]


def _extract_schematic_metadata(kicad_dir: Path) -> Dict[str, dict]:
    """Read LCSC/MPN/DNP/sheet metadata from all .kicad_sch files."""
    meta: Dict[str, dict] = {}
    if not kicad_dir.is_dir():
        return meta
    for sch in sorted(kicad_dir.glob("*.kicad_sch")):
        try:
            tree = parse_sexp(sch.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for inst in find_all(tree, "symbol"):
            lib_id = find_one(inst, "lib_id")
            if not lib_id:
                continue
            ref = get_prop(inst, "Reference", "")
            # KiCad 7/8 multi-instance fallback
            if not ref:
                instances = find_one(inst, "instances")
                if instances:
                    for proj in find_all(instances, "project"):
                        for pnode in find_all(proj, "path"):
                            rnode = find_one(pnode, "reference")
                            if rnode and len(rnode) >= 2:
                                ref = str(rnode[1])
                                break
            if not ref:
                continue
            dnp_node = find_one(inst, "dnp")
            is_dnp = dnp_node is not None and len(dnp_node) >= 2 and str(dnp_node[1]) == "yes"
            prev = meta.get(ref)
            entry = {
                "sheet": sch.stem,
                "lcsc": get_prop(inst, "LCSC", "") or (prev["lcsc"] if prev else ""),
                "mpn": get_prop(inst, "MPN", "") or get_prop(inst, "Manufacturer_Part_Number", "") or (prev.get("mpn", "") if prev else ""),
                "dnp": is_dnp or (prev["dnp"] if prev else False),
                "lib_id": str(lib_id[1]),
            }
            meta[ref] = entry
    return meta


def _parse_edge_cuts(tree: list) -> Tuple[Optional[List[float]], List[dict]]:
    """Parse board outline from Edge.Cuts gr_rect, gr_line, gr_arc, and gr_poly."""
    outline: List[dict] = []
    xs: List[float] = []
    ys: List[float] = []

    def add_pt(x: float, y: float) -> None:
        xs.append(x)
        ys.append(y)

    for gr in find_all(tree, "gr_rect"):
        lay = find_one(gr, "layer")
        if lay and str(lay[1]) == "Edge.Cuts":
            st, en = find_one(gr, "start"), find_one(gr, "end")
            if st and en:
                x0, y0 = float(st[1]), float(st[2])
                x1, y1 = float(en[1]), float(en[2])
                bx0, bx1 = min(x0, x1), max(x0, x1)
                by0, by1 = min(y0, y1), max(y0, y1)
                outline.append({"type": "rect", "x0": bx0, "y0": by0, "x1": bx1, "y1": by1})
                add_pt(bx0, by0)
                add_pt(bx1, by1)

    for gl in find_all(tree, "gr_line"):
        lay = find_one(gl, "layer")
        if lay and str(lay[1]) == "Edge.Cuts":
            st, en = find_one(gl, "start"), find_one(gl, "end")
            if st and en:
                x0, y0 = float(st[1]), float(st[2])
                x1, y1 = float(en[1]), float(en[2])
                outline.append({"type": "line", "x0": round(x0, 3), "y0": round(y0, 3), "x1": round(x1, 3), "y1": round(y1, 3)})
                add_pt(x0, y0)
                add_pt(x1, y1)

    for ga in find_all(tree, "gr_arc"):
        lay = find_one(ga, "layer")
        if lay and str(lay[1]) == "Edge.Cuts":
            st, md, en = find_one(ga, "start"), find_one(ga, "mid"), find_one(ga, "end")
            if st and md and en:
                x0, y0 = float(st[1]), float(st[2])
                xm, ym = float(md[1]), float(md[2])
                x1, y1 = float(en[1]), float(en[2])
                outline.append({
                    "type": "arc",
                    "x0": round(x0, 3), "y0": round(y0, 3),
                    "xm": round(xm, 3), "ym": round(ym, 3),
                    "x1": round(x1, 3), "y1": round(y1, 3),
                })
                add_pt(x0, y0)
                add_pt(xm, ym)
                add_pt(x1, y1)

    for gp in find_all(tree, "gr_poly"):
        lay = find_one(gp, "layer")
        if lay and str(lay[1]) == "Edge.Cuts":
            pts_node = find_one(gp, "pts")
            if pts_node:
                pts = [[round(float(p[1]), 3), round(float(p[2]), 3)] for p in find_all(pts_node, "xy")]
                if len(pts) >= 3:
                    outline.append({"type": "poly", "pts": pts})
                    for px, py in pts:
                        add_pt(px, py)

    bounds = [round(min(xs), 3), round(min(ys), 3), round(max(xs), 3), round(max(ys), 3)] if xs else None
    return bounds, outline


def _infer_project_name(kicad_dir: Path, pcb_path: Path) -> str:
    if kicad_dir.is_dir():
        pros = sorted(kicad_dir.glob("*.kicad_pro"))
        if pros:
            return pros[0].stem
    return pcb_path.stem


def load_kicad_project(kicad_dir: Path, catalog_path: Optional[Path] = None) -> dict:
    """Parse a KiCad project folder into a canonical FabZero board graph."""
    pcb_path = _find_main_pcb(kicad_dir)
    base_dir = kicad_dir if kicad_dir.is_dir() else pcb_path.parent
    tree = parse_sexp(pcb_path.read_text(encoding="utf-8"))
    sch_meta = _extract_schematic_metadata(base_dir)
    catalog = load_catalog(catalog_path).get("parts", {})

    # Copper layers
    layers_node = find_one(tree, "layers")
    copper_layers: List[str] = []
    if layers_node:
        for item in layers_node[1:]:
            if isinstance(item, list) and len(item) >= 3 and str(item[1]).endswith(".Cu"):
                copper_layers.append(str(item[1]))

    # Board outline (gr_rect, gr_line, gr_arc, gr_poly)
    bounds, outline_shapes = _parse_edge_cuts(tree)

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
                        "bbox": [round(min(xs), 3), round(min(ys), 3), round(max(xs), 3), round(max(ys), 3)],
                    })

    # Nets
    net_id_to_name: Dict[int, str] = {}
    for n in find_all(tree, "net"):
        if len(n) >= 3 and int(n[1]) > 0:
            net_id_to_name[int(n[1])] = str(n[2])

    # Components & pin->net connectivity + full pad geometry
    components: List[dict] = []
    net_pins: Dict[str, List[str]] = defaultdict(list)
    ref_counts: Counter = Counter()

    for fp in find_all(tree, "footprint"):
        fp_name = str(fp[1]) if len(fp) >= 2 else ""
        ref = get_prop(fp, "Reference", "")
        val = get_prop(fp, "Value", "")
        at = find_one(fp, "at")
        ln = find_one(fp, "layer")
        if not ref or not at:
            continue
        ref_counts[ref] += 1
        fx, fy = float(at[1]), float(at[2])
        frot = float(at[3]) if len(at) >= 4 else 0.0
        flay = str(ln[1]) if ln else "F.Cu"

        attr_node = find_one(fp, "attr")
        fp_dnp = attr_node is not None and any(str(tok) == "dnp" for tok in attr_node[1:])

        pins: Dict[str, str] = {}
        pad_coords: List[dict] = []
        for p in find_all(fp, "pad"):
            pnum = str(p[1]) if len(p) >= 2 else ""
            ptype = str(p[2]) if len(p) >= 3 else ""
            pshape = str(p[3]) if len(p) >= 4 else "rect"
            pat = find_one(p, "at")
            psize = find_one(p, "size")
            pdrill = find_one(p, "drill")
            players = find_one(p, "layers")
            pnet = find_one(p, "net")
            nm = str(pnet[2]) if pnet and len(pnet) >= 3 else ""
            if pnum:
                pins[pnum] = nm if nm else "NC"
                if nm:
                    net_pins[nm].append(f"{ref}.{pnum}")
            if pat:
                rx, ry = _rot_pt(float(pat[1]), float(pat[2]), frot)
                pw = round(float(psize[1]), 3) if psize and len(psize) >= 2 else 0.8
                ph = round(float(psize[2]), 3) if psize and len(psize) >= 3 else pw
                drill_mm = 0.0
                if pdrill and len(pdrill) >= 2:
                    try:
                        drill_mm = round(float(pdrill[1]), 3)
                    except ValueError:
                        # Handle oval drill `(drill oval w h)`
                        if len(pdrill) >= 3:
                            try:
                                drill_mm = round(float(pdrill[2]), 3)
                            except ValueError:
                                drill_mm = 0.0
                pad_entry: dict = {
                    "pin": pnum,
                    "type": ptype,
                    "shape": pshape,
                    "net": nm,
                    "x": round(fx + rx, 3),
                    "y": round(fy + ry, 3),
                    "w": pw,
                    "h": ph,
                }
                if drill_mm > 0:
                    pad_entry["drill"] = drill_mm
                if players and len(players) >= 2:
                    pad_entry["layers"] = [str(x) for x in players[1:]]
                pad_coords.append(pad_entry)

        smeta = sch_meta.get(ref, {})
        is_dnp = bool(fp_dnp or smeta.get("dnp", False) or "DNP" in val.upper())
        cat_key, cat_entry = _match_catalog(val, smeta.get("lcsc", ""), fp_name, catalog)
        default_backend = (
            "passive" if ref.startswith(("R", "C", "L", "D", "TP", "JP", "H", "Y", "FB", "SW", "F")) else "unmapped"
        )
        default_cat = "mounting" if ref.startswith("H") else "passive"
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
            "mpn": smeta.get("mpn", ""),
            "dnp": is_dnp,
            "pins": pins,
            "pads": pad_coords,
            "catalog_id": cat_key,
            "sim_backend": cat_entry.get("sim_backend", default_backend),
            "category": cat_entry.get("category", default_cat),
        })

    # Copper tracks (compact tuples for interactive viewer) & vias
    segs_by_layer: Dict[str, int] = defaultdict(int)
    tracks: List[list] = []
    for s in find_all(tree, "segment"):
        st, en, wd, lay, net_n = (
            find_one(s, "start"),
            find_one(s, "end"),
            find_one(s, "width"),
            find_one(s, "layer"),
            find_one(s, "net"),
        )
        if lay:
            lname = str(lay[1])
            segs_by_layer[lname] += 1
            if st and en:
                net_id = int(net_n[1]) if net_n and len(net_n) >= 2 else 0
                net_name = net_id_to_name.get(net_id, "")
                width = round(float(wd[1]), 3) if wd and len(wd) >= 2 else 0.2
                tracks.append([
                    round(float(st[1]), 3), round(float(st[2]), 3),
                    round(float(en[1]), 3), round(float(en[2]), 3),
                    width, lname, net_name,
                ])

    vias: List[list] = []
    for v in find_all(tree, "via"):
        vat = find_one(v, "at")
        vsz = find_one(v, "size")
        vdr = find_one(v, "drill")
        vnet = find_one(v, "net")
        if vat:
            net_id = int(vnet[1]) if vnet and len(vnet) >= 2 else 0
            vias.append([
                round(float(vat[1]), 3),
                round(float(vat[2]), 3),
                round(float(vsz[1]), 3) if vsz and len(vsz) >= 2 else 0.45,
                round(float(vdr[1]), 3) if vdr and len(vdr) >= 2 else 0.2,
                net_id_to_name.get(net_id, ""),
            ])

    if bounds is None and components:
        xs = [c["x"] for c in components]
        ys = [c["y"] for c in components]
        bounds = [round(min(xs) - 2, 3), round(min(ys) - 2, 3), round(max(xs) + 2, 3), round(max(ys) + 2, 3)]
    bx0, by0, bx1, by1 = bounds or [0.0, 0.0, 100.0, 100.0]

    duplicate_refs = sorted(r for r, cnt in ref_counts.items() if cnt > 1)

    return {
        "schema": "fabzero/board@0.2",
        "project": _infer_project_name(base_dir, pcb_path),
        "source_pcb": pcb_path.name,
        "dimensions_mm": {"width": round(bx1 - bx0, 2), "height": round(by1 - by0, 2), "bounds": bounds},
        "outline": outline_shapes,
        "copper_layers": copper_layers,
        "layer_count": len(copper_layers),
        "keepouts": keepouts,
        "duplicate_refs": duplicate_refs,
        "routing_stats": {
            "segments_total": sum(segs_by_layer.values()),
            "segments_by_layer": dict(segs_by_layer),
            "vias": len(vias),
        },
        "component_count": len(components),
        "dnp_count": sum(1 for c in components if c["dnp"]),
        "net_count": len(net_pins),
        "components": components,
        "nets": {k: sorted(v) for k, v in sorted(net_pins.items())},
        "tracks": tracks,
        "vias": vias,
    }


def _match_catalog(value: str, lcsc: str, footprint: str, catalog: dict) -> Tuple[Optional[str], dict]:
    val_u = value.upper()
    lcsc_u = lcsc.upper()
    # Exact LCSC match wins first
    if lcsc_u:
        for key, entry in catalog.items():
            if lcsc_u in [x.upper() for x in entry.get("lcsc", [])]:
                return key, entry
    # Longest value pattern match avoids short substring false positives
    best_key: Optional[str] = None
    best_entry: dict = {}
    best_len = 0
    for key, entry in catalog.items():
        for pat in entry.get("match_values", []):
            pat_u = pat.upper()
            if pat_u in val_u and len(pat_u) > best_len:
                best_key, best_entry, best_len = key, entry, len(pat_u)
    return best_key, best_entry
