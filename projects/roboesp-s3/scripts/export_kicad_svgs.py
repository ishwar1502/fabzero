#!/usr/bin/env python3
"""
Parse real KiCad 8 .kicad_sch and .kicad_pcb files from kicad/ and export
exact vector SVG renders to docs/svg/ and docs/viewer_data.json.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
KICAD = ROOT / "kicad"
SVG_DIR = ROOT / "docs" / "svg"


# ---- Minimal S-Expression Parser ----
def parse_sexp(text: str) -> Any:
    tokens = re.findall(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+', text)
    pos = 0

    def read_expr() -> Any:
        nonlocal pos
        tok = tokens[pos]
        pos += 1
        if tok == "(":
            lst = []
            while pos < len(tokens) and tokens[pos] != ")":
                lst.append(read_expr())
            pos += 1  # consume ')'
            return lst
        if tok.startswith('"') and tok.endswith('"'):
            return tok[1:-1].replace('\\"', '"').replace("\\\\", "\\")
        return tok

    return read_expr()


def find_all(node: list, key: str) -> List[list]:
    return [item for item in node if isinstance(item, list) and item and item[0] == key]


def find_one(node: list, key: str) -> list | None:
    for item in node:
        if isinstance(item, list) and item and item[0] == key:
            return item
    return None


def get_prop(node: list, name: str, default: str = "") -> str:
    for item in find_all(node, "property"):
        if len(item) >= 3 and item[1] == name:
            return str(item[2])
    return default


def render_sch_svg(sch_path: Path) -> Tuple[str, List[str], List[str]]:
    tree = parse_sexp(sch_path.read_text(encoding="utf-8"))
    paper_node = find_one(tree, "paper")
    paper_label = str(paper_node[1]) if paper_node else "A3"
    paper_w, paper_h = (594.0, 420.0) if paper_label == "A2" else (420.0, 297.0)

    # Build lib_symbols geometry dictionary
    lib_node = find_one(tree, "lib_symbols")
    sym_defs: dict[str, dict] = {}
    if lib_node:
        for sym in find_all(lib_node, "symbol"):
            lib_id = sym[1]
            rects = []
            pins = []
            for sub in find_all(sym, "symbol"):
                for r in find_all(sub, "rectangle"):
                    st = find_one(r, "start")
                    en = find_one(r, "end")
                    if st and en:
                        rects.append((float(st[1]), float(st[2]), float(en[1]), float(en[2])))
                for p in find_all(sub, "pin"):
                    at = find_one(p, "at")
                    ln = find_one(p, "length")
                    nm = find_one(p, "name")
                    num = find_one(p, "number")
                    if at and nm and num:
                        pins.append({
                            "x": float(at[1]), "y": float(at[2]), "ang": float(at[3]),
                            "len": float(ln[1]) if ln else 2.54,
                            "name": str(nm[1]), "num": str(num[1]),
                        })
            sym_defs[lib_id] = {"rects": rects, "pins": pins}

    out: List[str] = []
    nets_found = set()
    refs_found = set()

    # Background + border (KiCad A3 sheet frame)
    out.append(f'<rect x="0" y="0" width="{paper_w}" height="{paper_h}" class="kc-paper"/>')
    out.append(f'<rect x="10" y="10" width="{paper_w-20}" height="{paper_h-20}" fill="none" class="kc-border" stroke-width="0.45"/>')

    # Title block bottom-right
    tb = find_one(tree, "title_block")
    if tb:
        t_node = find_one(tb, "title")
        d_node = find_one(tb, "date")
        r_node = find_one(tb, "rev")
        title_txt = str(t_node[1]) if t_node else sch_path.stem
        date_txt = str(d_node[1]) if d_node else ""
        rev_txt = str(r_node[1]) if r_node else ""
        tx0, ty0 = paper_w - 125.0, paper_h - 42.0
        out.append('<g class="kc-titleblock">')
        out.append(f'<rect x="{tx0}" y="{ty0}" width="115" height="32" fill="none" class="kc-border" stroke-width="0.4"/>')
        out.append(f'<line x1="{tx0}" y1="{ty0+13}" x2="{tx0+115}" y2="{ty0+13}" class="kc-border" stroke-width="0.25"/>')
        out.append(f'<text x="{tx0+3}" y="{ty0+8}" class="kc-title" font-size="3.1" font-weight="600">{html.escape(title_txt[:48])}</text>')
        out.append(f'<text x="{tx0+3}" y="{ty0+20}" class="kc-muted" font-size="2.3">Rev: {html.escape(rev_txt)}   Date: {html.escape(date_txt)}   Sheet: {html.escape(paper_label)}</text>')
        out.append(f'<text x="{tx0+3}" y="{ty0+27}" class="kc-muted" font-size="2.0">Parsed directly from {html.escape(sch_path.name)}</text>')
        out.append('</g>')

    # Hierarchical sheet blocks (root schematic)
    for sh in find_all(tree, "sheet"):
        at = find_one(sh, "at")
        sz = find_one(sh, "size")
        if not at or not sz:
            continue
        sx, sy = float(at[1]), float(at[2])
        sw, shh = float(sz[1]), float(sz[2])
        sname = get_prop(sh, "Sheetname", "Sheet")
        sfile = get_prop(sh, "Sheetfile", "")
        stem = sfile.replace(".kicad_sch", "")
        out.append(f'<g class="kc-sheet-block" data-sheet="{html.escape(stem)}" style="cursor:pointer">')
        out.append(f'<rect x="{sx}" y="{sy}" width="{sw}" height="{shh}" rx="1" class="kc-sheet-fill" stroke-width="0.5"/>')
        out.append(f'<text x="{sx}" y="{sy-2.2}" class="kc-sym-ref" font-size="3.2" font-weight="600">{html.escape(sname)}</text>')
        out.append(f'<text x="{sx+sw/2}" y="{sy+shh/2-1.5}" text-anchor="middle" class="kc-sym-val" font-size="2.9">Click to Open Sheet</text>')
        out.append(f'<text x="{sx+sw/2}" y="{sy+shh/2+4.5}" text-anchor="middle" class="kc-muted" font-size="2.4">{html.escape(sfile)}</text>')
        out.append('</g>')

    # Wires
    for w in find_all(tree, "wire"):
        pts = find_one(w, "pts")
        if not pts:
            continue
        xys = find_all(pts, "xy")
        if len(xys) >= 2:
            x1, y1 = float(xys[0][1]), float(xys[0][2])
            x2, y2 = float(xys[1][1]), float(xys[1][2])
            out.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" class="kc-wire" stroke-width="0.3"/>')

    # Symbols
    for inst in find_all(tree, "symbol"):
        lib_id_node = find_one(inst, "lib_id")
        at = find_one(inst, "at")
        if not lib_id_node or not at:
            continue
        lib_id = lib_id_node[1]
        sd = sym_defs.get(lib_id)
        if not sd:
            continue
        sx, sy = float(at[1]), float(at[2])
        ref = get_prop(inst, "Reference", "?")
        val = get_prop(inst, "Value", "")
        dnp_node = find_one(inst, "dnp")
        is_dnp = dnp_node is not None and dnp_node[1] == "yes"
        refs_found.add(ref)

        out.append(f'<g class="kc-sym" data-ref="{html.escape(ref)}">')
        for x1, y1, x2, y2 in sd["rects"]:
            rx = sx + min(x1, x2)
            ry = sy - max(y1, y2)
            rw = abs(x2 - x1)
            rh = abs(y2 - y1)
            dash = ' stroke-dasharray="1.0 0.7"' if is_dnp else ""
            out.append(f'<rect x="{rx:.2f}" y="{ry:.2f}" width="{rw:.2f}" height="{rh:.2f}" class="kc-sym-body" stroke-width="0.35"{dash}/>')

        for p in sd["pins"]:
            px = sx + p["x"]
            py = sy - p["y"]
            ang = p["ang"]
            plen = p["len"]
            # Direction from pin tip into body: 0=right(+x), 180=left(-x)
            if abs(ang - 0) < 1:
                bx, by = px + plen, py
                tx, ty, anch = bx + 0.8, py + 0.5, "start"
                nx, ny = px + plen * 0.45, py - 0.65
            else:
                bx, by = px - plen, py
                tx, ty, anch = bx - 0.8, py + 0.5, "end"
                nx, ny = px - plen * 0.45, py - 0.65
            out.append(f'<line x1="{px:.2f}" y1="{py:.2f}" x2="{bx:.2f}" y2="{by:.2f}" class="kc-pin" stroke-width="0.28"/>')
            out.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="0.35" class="kc-pin-dot"/>')
            if len(sd["pins"]) > 2:
                out.append(f'<text x="{tx:.2f}" y="{ty:.2f}" text-anchor="{anch}" class="kc-pin-name" font-size="1.45">{html.escape(p["name"])}</text>')
            out.append(f'<text x="{nx:.2f}" y="{ny:.2f}" text-anchor="middle" class="kc-pin-num" font-size="1.15">{html.escape(p["num"])}</text>')

        # Reference & Value labels
        top_y = min((sy - max(r[1], r[3]) for r in sd["rects"]), default=sy - 4)
        bot_y = max((sy - min(r[1], r[3]) for r in sd["rects"]), default=sy + 4)
        out.append(f'<text x="{sx:.2f}" y="{top_y - 1.2:.2f}" text-anchor="middle" class="kc-sym-ref" font-size="2.0" font-weight="600">{html.escape(ref)}</text>')
        out.append(f'<text x="{sx:.2f}" y="{bot_y + 2.5:.2f}" text-anchor="middle" class="kc-sym-val" font-size="1.7">{html.escape(val)}{" [DNP]" if is_dnp else ""}</text>')
        out.append('</g>')

    # Global labels (flag boxes, clickable to highlight net!)
    for gl in find_all(tree, "global_label"):
        net = str(gl[1])
        at = find_one(gl, "at")
        if not at:
            continue
        gx, gy, rot = float(at[1]), float(at[2]), float(at[3])
        nets_found.add(net)
        tw = max(4.2, len(net) * 1.12 + 2.2)
        th = 2.4
        if abs(rot - 180) < 1:
            # extends LEFT from gx
            pts = f'{gx:.2f},{gy:.2f} {gx-1.0:.2f},{gy-th/2:.2f} {gx-tw:.2f},{gy-th/2:.2f} {gx-tw:.2f},{gy+th/2:.2f} {gx-1.0:.2f},{gy+th/2:.2f}'
            lx, anch = gx - 1.35, "end"
        else:
            # extends RIGHT from gx
            pts = f'{gx:.2f},{gy:.2f} {gx+1.0:.2f},{gy-th/2:.2f} {gx+tw:.2f},{gy-th/2:.2f} {gx+tw:.2f},{gy+th/2:.2f} {gx+1.0:.2f},{gy+th/2:.2f}'
            lx, anch = gx + 1.35, "start"
        out.append(f'<g class="kc-label" data-net="{html.escape(net)}" style="cursor:pointer">')
        out.append(f'<polygon points="{pts}" class="kc-label-bg" stroke-width="0.25"/>')
        out.append(f'<text x="{lx:.2f}" y="{gy+0.55:.2f}" text-anchor="{anch}" class="kc-label-txt" font-size="1.45">{html.escape(net)}</text>')
        out.append('</g>')

    # No-connect markers
    for nc in find_all(tree, "no_connect"):
        at = find_one(nc, "at")
        if not at:
            continue
        nx, ny = float(at[1]), float(at[2])
        s = 0.8
        out.append(f'<g class="kc-nc"><line x1="{nx-s:.2f}" y1="{ny-s:.2f}" x2="{nx+s:.2f}" y2="{ny+s:.2f}" stroke-width="0.28"/><line x1="{nx-s:.2f}" y1="{ny+s:.2f}" x2="{nx+s:.2f}" y2="{ny-s:.2f}" stroke-width="0.28"/></g>')

    # Text annotations
    for tx in find_all(tree, "text"):
        txt = str(tx[1])
        at = find_one(tx, "at")
        if not at:
            continue
        x, y = float(at[1]), float(at[2])
        eff = find_one(tx, "effects")
        fs = 2.0
        bold = ""
        if eff:
            fn = find_one(eff, "font")
            if fn:
                sz = find_one(fn, "size")
                if sz:
                    fs = max(1.6, float(sz[1]) * 1.15)
                if "bold" in fn:
                    bold = ' font-weight="700"'
        out.append(f'<text x="{x:.2f}" y="{y:.2f}" class="kc-note" font-size="{fs:.2f}"{bold}>{html.escape(txt)}</text>')

    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {paper_w} {paper_h}" width="100%" height="100%">' + "".join(out) + "</svg>"
    return svg, sorted(nets_found), sorted(refs_found)


def render_pcb_svg(pcb_path: Path) -> Tuple[str, List[str], List[str]]:
    tree = parse_sexp(pcb_path.read_text(encoding="utf-8"))
    # Board sits at (100,70) .. (196,136) -> crop to (94, 62) .. (202, 142)
    vx, vy, vw, vh = 94.0, 62.0, 108.0, 80.0
    out: List[str] = [f'<rect x="{vx}" y="{vy}" width="{vw}" height="{vh}" class="kc-pcb-bg"/>']
    nets_found = set()
    refs_found = set()

    # Build net id -> name lookup for segment net highlighting
    net_map = {}
    for n in find_all(tree, "net"):
        if len(n) >= 3:
            net_map[str(n[1])] = str(n[2])

    # GND copper pour zones vs antenna keepout zone
    for z in find_all(tree, "zone"):
        poly = find_one(z, "polygon")
        if not poly:
            continue
        pts_node = find_one(poly, "pts")
        if not pts_node:
            continue
        pts_str = " ".join(f'{float(xy[1]):.2f},{float(xy[2]):.2f}' for xy in find_all(pts_node, "xy"))
        znet = find_one(z, "net_name")
        if znet and str(znet[1]) == "GND":
            out.append(f'<polygon points="{pts_str}" fill="rgba(34,197,94,0.06)" stroke="rgba(34,197,94,0.28)" stroke-width="0.18"/>')
        elif find_one(z, "keepout"):
            out.append(f'<polygon points="{pts_str}" class="kc-keepout" stroke-width="0.3" stroke-dasharray="1.0 0.7"/>')
            out.append('<text x="148" y="65.2" text-anchor="middle" class="kc-keepout-txt" font-size="1.55">ANTENNA KEEPOUT (ALL 6 LAYERS)</text>')

    # Board outline
    for gr in find_all(tree, "gr_rect"):
        st = find_one(gr, "start")
        en = find_one(gr, "end")
        if st and en:
            x1, y1, x2, y2 = float(st[1]), float(st[2]), float(en[1]), float(en[2])
            out.append(f'<rect x="{x1}" y="{y1}" width="{x2-x1}" height="{y2-y1}" class="kc-edge" fill="none" stroke-width="0.35"/>')

    # Routed copper tracks: B.Cu (blue), In3.Cu (violet), In2.Cu (amber), F.Cu (red)
    for target_lay, col in (("B.Cu", "#3b82f6"), ("In3.Cu", "#a855f7"), ("In2.Cu", "#f59e0b"), ("F.Cu", "#ef4444")):
        for seg in find_all(tree, "segment"):
            lay = find_one(seg, "layer")
            if not lay or str(lay[1]) != target_lay:
                continue
            st = find_one(seg, "start")
            en = find_one(seg, "end")
            wd = find_one(seg, "width")
            nt = find_one(seg, "net")
            if not (st and en and wd):
                continue
            nm = net_map.get(str(nt[1]), "") if nt else ""
            d_attr = f' data-net="{html.escape(nm)}"' if nm else ""
            out.append(
                f'<line x1="{float(st[1]):.2f}" y1="{float(st[2]):.2f}" x2="{float(en[1]):.2f}" y2="{float(en[2]):.2f}"'
                f' stroke="{col}" stroke-opacity="0.84" stroke-width="{float(wd[1]):.2f}" stroke-linecap="round" data-layer="{target_lay}"{d_attr}/>'
            )

    # Vias
    for v in find_all(tree, "via"):
        at = find_one(v, "at")
        sz = find_one(v, "size")
        dr = find_one(v, "drill")
        nt = find_one(v, "net")
        if not (at and sz and dr):
            continue
        nm = net_map.get(str(nt[1]), "") if nt else ""
        d_attr = f' data-net="{html.escape(nm)}"' if nm else ""
        cx, cy = float(at[1]), float(at[2])
        out.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{float(sz[1])/2:.2f}" fill="#d4a72c"{d_attr}/>')
        out.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{float(dr[1])/2:.2f}" fill="#0c1813"/>')

    # Footprints & pads (F.Cu and B.Cu)
    for fp in find_all(tree, "footprint"):
        at = find_one(fp, "at")
        if not at:
            continue
        fx, fy = float(at[1]), float(at[2])
        rot = float(at[3]) if len(at) >= 4 else 0.0
        flay = str(find_one(fp, "layer")[1]) if find_one(fp, "layer") else "F.Cu"
        ref = get_prop(fp, "Reference", "")
        if ref:
            refs_found.add(ref)
        out.append(f'<g class="kc-fp" data-ref="{html.escape(ref)}" data-layer="{flay}" transform="translate({fx:.2f},{fy:.2f}) rotate({rot:.1f})">')
        for pad in find_all(fp, "pad"):
            ptype = pad[2]
            pshape = pad[3]
            pat = find_one(pad, "at")
            psz = find_one(pad, "size")
            pnet = find_one(pad, "net")
            if not pat or not psz:
                continue
            px, py = float(pat[1]), float(pat[2])
            pw, ph = float(psz[1]), float(psz[2])
            net_name = str(pnet[2]) if pnet and len(pnet) >= 3 else ""
            if net_name:
                nets_found.add(net_name)
            if ptype == "np_thru_hole":
                cls = "kc-pad-npth"
            elif ptype == "thru_hole":
                cls = "kc-pad-tht"
            else:
                cls = "kc-pad-bcu" if flay == "B.Cu" else "kc-pad-smd"
            data_attr = f' data-net="{html.escape(net_name)}"' if net_name else ""
            if pshape == "circle":
                out.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="{pw/2:.2f}" class="{cls}"{data_attr}/>')
            else:
                out.append(f'<rect x="{px-pw/2:.2f}" y="{py-ph/2:.2f}" width="{pw:.2f}" height="{ph:.2f}" rx="0.1" class="{cls}"{data_attr}/>')
            dr = find_one(pad, "drill")
            if dr and len(dr) >= 2 and dr[1] != "oval":
                out.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="{float(dr[1])/2:.2f}" class="kc-drill"/>')
        if ref and not ref.startswith("LD"):
            out.append(f'<text x="0" y="-1.1" text-anchor="middle" class="kc-silk" font-size="1.0">{html.escape(ref)}</text>')
        out.append('</g>')

    # Silkscreen texts (F.SilkS only in top-down SVG view)
    for gt in find_all(tree, "gr_text"):
        lay = str(find_one(gt, "layer")[1]) if find_one(gt, "layer") else "F.SilkS"
        if lay != "F.SilkS":
            continue
        txt = str(gt[1])
        at = find_one(gt, "at")
        if at:
            out.append(f'<text x="{float(at[1]):.2f}" y="{float(at[2]):.2f}" text-anchor="middle" class="kc-silk-lg" font-size="1.15">{html.escape(txt)}</text>')

    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vx} {vy} {vw} {vh}" width="100%" height="100%">' + "".join(out) + "</svg>"
    return svg, sorted(nets_found), sorted(refs_found)


def main() -> None:
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    sheets = [
        ("root", "Root Sheet", KICAD / "RoboESP-S3.kicad_sch"),
        ("01_MCU_USB", "01 MCU & USB", KICAD / "01_MCU_USB.kicad_sch"),
        ("02_Battery_Charger_BMS", "02 Charger & BMS", KICAD / "02_Battery_Charger_BMS.kicad_sch"),
        ("03_Power_Rails", "03 Power Rails", KICAD / "03_Power_Rails.kicad_sch"),
        ("04_Motor_Drivers", "04 Motor Drivers", KICAD / "04_Motor_Drivers.kicad_sch"),
        ("05_Sensors_IO", "05 Sensors & IO", KICAD / "05_Sensors_IO.kicad_sch"),
        ("06_GPIO_PWM_Exp", "06 PWM & GPIO Exp", KICAD / "06_GPIO_PWM_Exp.kicad_sch"),
        ("07_RGB_Matrix_8x8", "07 Back 8x8 Matrix", KICAD / "07_RGB_Matrix_8x8.kicad_sch"),
    ]
    bundle = []
    for key, label, path in sheets:
        svg, nets, refs = render_sch_svg(path)
        (SVG_DIR / f"{key}.svg").write_text(svg, encoding="utf-8")
        bundle.append({"id": key, "label": label, "kind": "sch", "file": path.name, "nets": nets, "refs": refs, "svg": svg})
        print(f"Exported {key}.svg ({len(svg)//1024} KB, {len(refs)} syms, {len(nets)} nets)")

    pcb_svg, pcb_nets, pcb_refs = render_pcb_svg(KICAD / "RoboESP-S3.kicad_pcb")
    (SVG_DIR / "pcb.svg").write_text(pcb_svg, encoding="utf-8")
    bundle.append({"id": "pcb", "label": "4-Layer PCB", "kind": "pcb", "file": "RoboESP-S3.kicad_pcb", "nets": pcb_nets, "refs": pcb_refs, "svg": pcb_svg})
    print(f"Exported pcb.svg ({len(pcb_svg)//1024} KB, {len(pcb_refs)} fps, {len(pcb_nets)} nets)")

    (ROOT / "docs" / "viewer_data.json").write_text(json.dumps(bundle), encoding="utf-8")


if __name__ == "__main__":
    main()
