#!/usr/bin/env python3
"""
Generate high-resolution (3000x3000 px, 30 px/mm) matte-black ENIG 6-layer PCB textures,
6-layer copper preview, AND a dark-slate studio presentation graphic showing BOTH:
  - Naked RoboESP-S3 v5.0 Pi-Hybrid (100x100mm)
  - With Raspberry Pi Zero 2 W docked on the 40-pin bay (65x30mm exact fit!)
All component positions are read dynamically from kicad/RoboESP-S3.kicad_pcb.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Dict, Tuple

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
KICAD = ROOT / "kicad"
BLENDER = ROOT / "blender"
DOCS = ROOT / "docs"
RENDERS = ROOT / "renders"

sys.path.insert(0, str(ROOT / "scripts"))
import export_kicad_svgs as ex  # type: ignore

BX0, BY0, BW, BH = 100.0, 70.0, 100.0, 100.0
PX_PER_MM = 24.0
W = int(BW * PX_PER_MM)  # 2400
H = int(BH * PX_PER_MM)  # 2400


def mm(x: float, y: float) -> Tuple[float, float]:
    return (x - BX0) * PX_PER_MM, (y - BY0) * PX_PER_MM


def load_font(size: int):
    for p in (
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\consolab.ttf",
    ):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def draw_rot_rect(draw: ImageDraw.ImageDraw, cx: float, cy: float, w: float, h: float, deg: float, fill, outline=None) -> None:
    rad = math.radians(deg)
    ca, sa = math.cos(rad), math.sin(rad)
    corners = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    pts = [(cx + px * ca + py * sa, cy - px * sa + py * ca) for px, py in corners]
    draw.polygon(pts, fill=fill, outline=outline)


def render_all() -> None:
    for d in (BLENDER, DOCS, RENDERS):
        d.mkdir(parents=True, exist_ok=True)

    tree = ex.parse_sexp((KICAD / "RoboESP-S3.kicad_pcb").read_text(encoding="utf-8"))
    segs = ex.find_all(tree, "segment")
    vias = ex.find_all(tree, "via")
    fps = ex.find_all(tree, "footprint")
    gtexts = ex.find_all(tree, "gr_text")

    fp_pos: Dict[str, Tuple[float, float, float, str]] = {}
    for fp in fps:
        ref = ex.get_prop(fp, "Reference", "")
        at = ex.find_one(fp, "at")
        ln = ex.find_one(fp, "layer")
        if ref and at:
            fp_pos[ref] = (
                float(at[1]), float(at[2]),
                float(at[3]) if len(at) >= 4 else 0.0,
                str(ln[1]) if ln else "F.Cu",
            )

    f_xs = load_font(12)
    f_sm = load_font(15)
    f_md = load_font(19)
    f_lg = load_font(28)

    pour_pts = [
        mm(100.5, 70.5), mm(138.8, 70.5), mm(138.8, 74.2),
        mm(157.2, 74.2), mm(157.2, 70.5), mm(199.5, 70.5),
        mm(199.5, 169.5), mm(100.5, 169.5),
    ]
    kx0, ky0 = mm(139.0, 70.0)
    kx1, ky1 = mm(157.0, 74.0)

    # ---- 1. 6-Layer Copper Map ----
    eng = Image.new("RGBA", (W, H), (14, 22, 18, 255))
    ed = ImageDraw.Draw(eng, "RGBA")
    ed.polygon(pour_pts, fill=(18, 42, 32, 255), outline=(45, 130, 88, 180))
    ed.rectangle([kx0, ky0, kx1, ky1], fill=(80, 20, 20, 150), outline=(239, 68, 68, 235), width=3)
    ed.text(((kx0 + kx1) / 2, (ky0 + ky1) / 2), "ANTENNA KEEPOUT\n(ALL 6 LAYERS)", fill=(255, 175, 175, 245), font=f_sm, anchor="mm", align="center")

    # Pi bay hint
    px0, py0 = mm(117.5, 140.0)
    px1, py1 = mm(182.5, 170.0)
    ed.rectangle([px0, py0, px1, py1], outline=(52, 211, 153, 180), width=4)
    ed.text(((px0 + px1) / 2, mm(150.0, 157.0)[1]), "PI ZERO 2 W BAY (65×30 mm EXACT FIT)", fill=(110, 231, 183, 210), font=f_md, anchor="mm")

    for target_layer, col in (
        ("B.Cu", (56, 139, 253, 210)),
        ("In3.Cu", (168, 85, 247, 195)),
        ("In2.Cu", (245, 158, 11, 195)),
        ("F.Cu", (239, 68, 68, 228)),
    ):
        for s in segs:
            if ex.find_one(s, "layer")[1] != target_layer:
                continue
            st, en = ex.find_one(s, "start"), ex.find_one(s, "end")
            wd = float(ex.find_one(s, "width")[1]) * PX_PER_MM
            p1, p2 = mm(float(st[1]), float(st[2])), mm(float(en[1]), float(en[2]))
            r = max(2, int(round(wd)))
            ed.line([p1, p2], fill=col, width=r)
            ed.ellipse([p1[0] - r / 2, p1[1] - r / 2, p1[0] + r / 2, p1[1] + r / 2], fill=col)
            ed.ellipse([p2[0] - r / 2, p2[1] - r / 2, p2[0] + r / 2, p2[1] + r / 2], fill=col)

    for v in vias:
        at = ex.find_one(v, "at")
        sz = float(ex.find_one(v, "size")[1]) * PX_PER_MM
        dr = float(ex.find_one(v, "drill")[1]) * PX_PER_MM
        cx, cy = mm(float(at[1]), float(at[2]))
        ed.ellipse([cx - sz / 2, cy - sz / 2, cx + sz / 2, cy + sz / 2], fill=(225, 195, 105, 255))
        ed.ellipse([cx - dr / 2, cy - dr / 2, cx + dr / 2, cy + dr / 2], fill=(14, 22, 18, 255))

    for fp in fps:
        at = ex.find_one(fp, "at")
        fx, fy = float(at[1]), float(at[2])
        frot = float(at[3]) if len(at) >= 4 else 0.0
        flay = str(ex.find_one(fp, "layer")[1])
        for p in ex.find_all(fp, "pad"):
            ptype = p[2]
            pat, psz = ex.find_one(p, "at"), ex.find_one(p, "size")
            rad = math.radians(frot)
            px = fx + float(pat[1]) * math.cos(rad) + float(pat[2]) * math.sin(rad)
            py = fy - float(pat[1]) * math.sin(rad) + float(pat[2]) * math.cos(rad)
            pw, ph = float(psz[1]) * PX_PER_MM, float(psz[2]) * PX_PER_MM
            cx, cy = mm(px, py)
            if ptype == "np_thru_hole":
                ed.ellipse([cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2], fill=(14, 22, 18, 255), outline=(220, 220, 220, 255), width=3)
            elif ptype == "thru_hole":
                ed.ellipse([cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2], fill=(215, 175, 70, 255))
                dr = ex.find_one(p, "drill")
                if dr and dr[1] != "oval":
                    d = float(dr[1]) * PX_PER_MM
                    ed.ellipse([cx - d / 2, cy - d / 2, cx + d / 2, cy + d / 2], fill=(14, 22, 18, 255))
            else:
                draw_rot_rect(ed, cx, cy, pw, ph, frot, fill=(96, 165, 250, 200) if flay == "B.Cu" else (218, 178, 72, 235))

    ed.rectangle([2, 2, W - 3, H - 3], outline=(250, 204, 21, 255), width=5)
    ed.rectangle([W - 760, H - 54, W - 16, H - 14], fill=(10, 14, 18, 230), outline=(80, 90, 100, 200), width=2)
    ed.text((W - 388, H - 34), "v5.0 PI-HYBRID (100×100mm)  RED=F  AMBER=In2  VIOLET=In3  BLUE=B  (In1/In4=GND)", fill=(235, 240, 246, 255), font=f_xs, anchor="mm")
    eng.convert("RGB").save(DOCS / "pcb_routed_preview.png", quality=95)

    # ---- 2. Matte-Black ENIG Top Texture (Naked v5.0 Pi-Hybrid) ----
    top = Image.new("RGBA", (W, H), (22, 25, 29, 255))
    td = ImageDraw.Draw(top, "RGBA")
    td.polygon(pour_pts, fill=(28, 33, 37, 255))
    for s in segs:
        if ex.find_one(s, "layer")[1] != "F.Cu":
            continue
        st, en = ex.find_one(s, "start"), ex.find_one(s, "end")
        wd = float(ex.find_one(s, "width")[1]) * PX_PER_MM
        p1, p2 = mm(float(st[1]), float(st[2])), mm(float(en[1]), float(en[2]))
        r = max(2, int(round(wd)))
        td.line([p1, p2], fill=(48, 56, 58, 255), width=r + 2)
        td.line([p1, p2], fill=(38, 46, 48, 255), width=r)

    for v in vias:
        at = ex.find_one(v, "at")
        sz = float(ex.find_one(v, "size")[1]) * PX_PER_MM
        dr = float(ex.find_one(v, "drill")[1]) * PX_PER_MM
        cx, cy = mm(float(at[1]), float(at[2]))
        td.ellipse([cx - sz / 2, cy - sz / 2, cx + sz / 2, cy + sz / 2], fill=(195, 162, 82, 255))
        td.ellipse([cx - dr / 2, cy - dr / 2, cx + dr / 2, cy + dr / 2], fill=(16, 18, 21, 255))

    for fp in fps:
        at = ex.find_one(fp, "at")
        fx, fy = float(at[1]), float(at[2])
        frot = float(at[3]) if len(at) >= 4 else 0.0
        flay = str(ex.find_one(fp, "layer")[1])
        for p in ex.find_all(fp, "pad"):
            ptype = p[2]
            if flay == "B.Cu" and ptype not in ("thru_hole", "np_thru_hole"):
                continue
            pat, psz = ex.find_one(p, "at"), ex.find_one(p, "size")
            rad = math.radians(frot)
            px = fx + float(pat[1]) * math.cos(rad) + float(pat[2]) * math.sin(rad)
            py = fy - float(pat[1]) * math.sin(rad) + float(pat[2]) * math.cos(rad)
            pw, ph = float(psz[1]) * PX_PER_MM, float(psz[2]) * PX_PER_MM
            cx, cy = mm(px, py)
            if ptype == "np_thru_hole":
                td.ellipse([cx - pw * 0.85, cy - ph * 0.85, cx + pw * 0.85, cy + ph * 0.85], fill=(210, 174, 78, 255))
                td.ellipse([cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2], fill=(10, 12, 14, 255))
            elif ptype == "thru_hole":
                td.ellipse([cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2], fill=(216, 178, 82, 255))
                dr = ex.find_one(p, "drill")
                if dr and dr[1] != "oval":
                    d = float(dr[1]) * PX_PER_MM
                    td.ellipse([cx - d / 2, cy - d / 2, cx + d / 2, cy + d / 2], fill=(10, 12, 14, 255))
            else:
                draw_rot_rect(td, cx, cy, pw, ph, frot, fill=(216, 178, 82, 255))

    def box_ref(dc, ref: str, w_mm: float, h_mm: float, fill, outline, label: str = "", lcol=(240, 240, 240, 255), font=f_sm, flip_x: bool = False):
        if ref not in fp_pos:
            return
        x, y, rot, _ = fp_pos[ref]
        cx, cy = mm(x, y)
        if flip_x:
            cx = W - cx
        if abs((rot % 180) - 90) < 10 and ref not in ("J1",):
            w_mm, h_mm = h_mm, w_mm
        hw, hh = w_mm * PX_PER_MM / 2, h_mm * PX_PER_MM / 2
        dc.rectangle([cx - hw, cy - hh, cx + hw, cy + hh], fill=fill, outline=outline, width=3)
        if label:
            dc.text((cx, cy), label, fill=lcol, font=font, anchor="mm", align="center")

    # Pi bay silkscreen outline
    td.rectangle([px0, py0, px1, py1], fill=(18, 24, 26, 255), outline=(52, 211, 153, 210), width=4)
    # 2x20 female Pi header (J25)
    box_ref(td, "J25", 5.2, 51.0, (24, 28, 32, 255), (216, 178, 82, 255), "RASPBERRY PI 40-PIN GPIO DOCK (2×20)  ·  5V/5A + UART + SHUTDOWN + ALIVE", (245, 248, 252, 255), font=f_sm)
    # Draw individual pin holes inside J25 so it looks hyper-real
    jx0, jy0 = mm(150.0, 143.5)
    for col_i in range(20):
        px = jx0 + (-9.5 + col_i) * 2.54 * PX_PER_MM
        for row_i in (-1.27, 1.27):
            py = jy0 + row_i * PX_PER_MM
            td.ellipse([px - 10, py - 10, px + 10, py + 10], fill=(216, 178, 82, 255))
            td.ellipse([px - 6, py - 6, px + 6, py + 6], fill=(8, 10, 12, 255))
    td.text(((px0 + px1) / 2, mm(150.0, 156.5)[1]), "PI ZERO 2 W BAY (65 × 30 mm)\nOR PI 4 / PI 5 VIA STANDOFFS", fill=(110, 231, 183, 240), font=f_lg, anchor="mm", align="center")
    td.text(((px0 + px1) / 2, mm(150.0, 165.0)[1]), "ROBOESP-S3 v5.0 PI-HYBRID  ·  100 × 100 mm  ·  6-LAYER ENIG", fill=(235, 240, 246, 245), font=f_sm, anchor="mm")

    # Pi 5V/5A Buck (left side of bay)
    box_ref(td, "U23", 4.6, 5.4, (28, 30, 34, 255), (216, 178, 82, 255), "TPS\n54531\n5A", (250, 204, 21, 255), font=f_xs)
    box_ref(td, "L4", 6.4, 6.4, (74, 78, 84, 255), (45, 48, 52, 255), "4R7\n7A", (235, 238, 240, 255), font=f_sm)
    box_ref(td, "D6", 2.8, 4.6, (26, 28, 32, 255), (140, 146, 154, 255), "SS54", font=f_xs)
    td.text(mm(109.5, 140.5), "PI 5V/5A BUCK", fill=(250, 204, 21, 240), font=f_sm, anchor="mm")

    # ESP32-S3-WROOM-1-N16R8
    ux, uy, _, _ = fp_pos["U1"]
    ucx, ucy = mm(ux, uy + 2.5)
    td.rectangle([ucx - 216, ucy - 240, ucx + 216, ucy + 240], fill=(24, 28, 32, 255), outline=(170, 175, 180, 255), width=4)
    td.rectangle([ucx - 187, ucy - 180, ucx + 187, ucy + 180], fill=(190, 196, 202, 255), outline=(120, 125, 130, 255), width=3)
    td.text((ucx, ucy), "ESP32-S3\nWROOM-1\nN16R8", fill=(40, 44, 52, 255), font=f_lg, anchor="mm", align="center")
    ax, ay = mm(ux, 72.1)
    td.rectangle([ax - 192, ay - 48, ax + 192, ay + 44], fill=(20, 22, 26, 255), outline=(70, 75, 80, 255), width=2)
    for k in range(5):
        ox = ax - 152 + k * 68
        td.line([(ox, ay + 28), (ox, ay - 29), (ox + 34, ay - 29), (ox + 34, ay + 28)], fill=(214, 176, 80, 255), width=8)

    # All core front components
    box_ref(td, "J1", 8.2, 9.2, (190, 196, 202, 255), (110, 116, 122, 255), "USB-C", (40, 44, 50, 255))
    box_ref(td, "J3", 10.0, 5.8, (238, 236, 228, 255), (180, 178, 170, 255), "2S BAT", (40, 44, 50, 255))
    box_ref(td, "SW3", 6.8, 3.6, (165, 170, 176, 255), (80, 84, 88, 255), "ON/OFF", (20, 22, 24, 255), font=f_xs)
    box_ref(td, "U2", 4.4, 4.4, (28, 30, 34, 255), (115, 120, 125, 255), "IP2326", font=f_xs)
    box_ref(td, "Q6", 4.8, 5.4, (28, 30, 34, 255), (115, 120, 125, 255), "AO4407", font=f_xs)
    box_ref(td, "U8", 4.2, 4.2, (28, 30, 34, 255), (115, 120, 125, 255), "MPU", font=f_xs)
    box_ref(td, "U10", 4.4, 9.7, (28, 30, 34, 255), (125, 130, 136, 255), "9685\n0x40", font=f_xs)
    box_ref(td, "U11", 4.4, 7.8, (28, 30, 34, 255), (125, 130, 136, 255), "9555", font=f_xs)
    box_ref(td, "U22", 4.4, 9.7, (28, 30, 34, 255), (216, 178, 82, 255), "9685\n0x42", (250, 204, 21, 255), font=f_xs)
    box_ref(td, "U6", 5.0, 5.6, (28, 30, 34, 255), (120, 125, 130, 255), "DRV1", font=f_xs)
    box_ref(td, "U7", 5.0, 5.6, (28, 30, 34, 255), (120, 125, 130, 255), "DRV2", font=f_xs)
    box_ref(td, "L1", 6.2, 6.2, (74, 78, 84, 255), (45, 48, 52, 255), "2R2", (235, 238, 240, 255), font=f_sm)
    box_ref(td, "L2", 6.2, 6.2, (74, 78, 84, 255), (45, 48, 52, 255), "100", (235, 238, 240, 255), font=f_sm)
    box_ref(td, "L3", 4.0, 4.0, (74, 78, 84, 255), (45, 48, 52, 255), "2R2", font=f_xs)
    for ref, lbl in (("J4", "M1"), ("J5", "M2"), ("J6", "M3"), ("J7", "M4")):
        box_ref(td, ref, 7.6, 8.2, (28, 122, 68, 255), (18, 84, 46, 255), lbl, (240, 255, 240, 255), font=f_md)
    for ref in ("C31", "C35", "C43", "C53", "C71"):
        if ref not in fp_pos:
            continue
        cx, cy = mm(fp_pos[ref][0], fp_pos[ref][1])
        sq, r = 3.3 * PX_PER_MM, 3.15 * PX_PER_MM
        td.rectangle([cx - sq, cy - sq, cx + sq, cy + sq], fill=(30, 32, 36, 255), outline=(145, 150, 158, 255), width=2)
        td.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(208, 214, 222, 255), outline=(120, 128, 138, 255), width=4)
        td.arc([cx - r + 6, cy - r + 6, cx + r - 6, cy + r - 6], 130, 230, fill=(36, 62, 122, 255), width=12)
        td.text((cx + 6, cy), "220µF\nSMD", fill=(32, 36, 44, 255), font=f_xs, anchor="mm", align="center")
    box_ref(td, "SW1", 4.4, 3.6, (210, 212, 216, 255), (120, 124, 128, 255), "RST", (35, 38, 42, 255), font=f_xs)
    box_ref(td, "SW2", 4.4, 3.6, (210, 212, 216, 255), (120, 124, 128, 255), "BOOT", (35, 38, 42, 255), font=f_xs)
    box_ref(td, "D1", 4.4, 2.6, (26, 28, 32, 255), (120, 124, 128, 255), "SS34", font=f_xs)
    box_ref(td, "D2", 4.4, 2.6, (26, 28, 32, 255), (120, 124, 128, 255), "SS34", font=f_xs)
    box_ref(td, "J8", 6.0, 4.0, (240, 238, 230, 255), (170, 168, 160, 255), "QWIIC", (40, 44, 48, 255), font=f_xs)
    box_ref(td, "J2", 2.6, 10.2, (34, 36, 40, 255), (120, 120, 120, 255), "UART0", font=f_xs)
    for ref in ("J10", "J11", "J12", "J13"):
        box_ref(td, ref, 2.5, 7.6, (34, 36, 40, 255), (110, 110, 110, 255))
    box_ref(td, "J17", 5.2, 17.8, (34, 36, 40, 255), (120, 120, 120, 255), "PWM 4-15", font=f_xs)
    box_ref(td, "J18", 5.2, 25.4, (34, 36, 40, 255), (120, 120, 120, 255), "PCA9555 2x10", font=f_xs)
    box_ref(td, "J19", 5.2, 20.3, (34, 36, 40, 255), (120, 120, 120, 255), "DEVKIT 2x8", font=f_xs)
    box_ref(td, "J9", 2.6, 10.2, (34, 36, 40, 255), (110, 110, 110, 255), "SR04", font=f_xs)
    box_ref(td, "J14", 4.4, 8.2, (240, 238, 230, 255), (170, 168, 160, 255), "EL", (40, 44, 48, 255), font=f_xs)
    box_ref(td, "J15", 4.4, 8.2, (240, 238, 230, 255), (170, 168, 160, 255), "ER", (40, 44, 48, 255), font=f_xs)
    top.convert("RGB").save(BLENDER / "top_albedo.png", quality=95)

    # ---- 3. Side-by-Side Hero Visual: NAKED vs PI ZERO 2 W DOCKED ----
    docked = top.copy()
    dd = ImageDraw.Draw(docked, "RGBA")
    # Draw crisp realistic Raspberry Pi Zero 2 W snapped directly over the 65x30mm bay!
    dd.rounded_rectangle([px0, py0, px1, py1], radius=72, fill=(22, 120, 62, 248), outline=(110, 231, 183, 255), width=6)
    # 4 M2.5 mounting rings matching H5..H8
    for hx, hy in ((121.0, 143.5), (179.0, 143.5), (121.0, 166.5), (179.0, 166.5)):
        cx, cy = mm(hx, hy)
        dd.ellipse([cx - 56, cy - 56, cx + 56, cy + 56], fill=(220, 182, 78, 255))
        dd.ellipse([cx - 32, cy - 32, cx + 32, cy + 32], fill=(20, 30, 24, 255))
    # 40-pin solder rows along top edge of Pi Zero 2 W
    for col_i in range(20):
        px = jx0 + (-9.5 + col_i) * 2.54 * PX_PER_MM
        for row_i in (-1.27, 1.27):
            py = jy0 + row_i * PX_PER_MM
            dd.ellipse([px - 18, py - 18, px + 18, py + 18], fill=(216, 178, 82, 255))
            dd.ellipse([px - 10, py - 10, px + 10, py + 10], fill=(182, 188, 196, 255))
    # RP3A0 SiP processor package (center!)
    rcx, rcy = mm(149.0, 157.5)
    dd.rectangle([rcx - 140, rcy - 140, rcx + 140, rcy + 140], fill=(26, 28, 32, 255), outline=(110, 118, 126, 255), width=4)
    dd.text((rcx, rcy), "RP3A0\nQuad A53\n512MB", fill=(210, 218, 226, 255), font=f_sm, anchor="mm", align="center")
    # Silver Wi-Fi shield
    scx, scy = mm(133.0, 157.5)
    dd.rectangle([scx - 110, scy - 110, scx + 110, scy + 110], fill=(190, 196, 204, 255), outline=(120, 128, 136, 255), width=3)
    dd.text((scx, scy), "Wi-Fi\nBT 4.2", fill=(40, 44, 52, 255), font=f_sm, anchor="mm", align="center")
    # microSD slot on left, CSI camera ribbon on right, mini-HDMI & USB bottom edge
    mcx, mcy = mm(121.5, 156.5)
    dd.rectangle([mcx - 95, mcy - 125, mcx + 95, mcy + 125], fill=(182, 188, 196, 255), outline=(110, 116, 122, 255), width=3)
    dd.text((mcx, mcy), "Pi\nSD", fill=(36, 40, 46, 255), font=f_xs, anchor="mm", align="center")
    ccx, ccy = mm(178.5, 155.0)
    dd.rectangle([ccx - 36, ccy - 140, ccx + 36, ccy + 140], fill=(238, 236, 226, 255), outline=(140, 138, 130, 255), width=3)
    dd.text((ccx - 110, ccy), "CSI\nCAM", fill=(235, 255, 240, 255), font=f_sm, anchor="mm", align="center")
    for lx, lbl in ((131.5, "HDMI"), (154.0, "USB"), (166.5, "PWR")):
        bx, by = mm(lx, 168.4)
        dd.rectangle([bx - 88, by - 44, bx + 88, by + 44], fill=(192, 198, 204, 255), outline=(110, 116, 122, 255), width=3)
        dd.text((bx, by), lbl, fill=(36, 40, 46, 255), font=f_xs, anchor="mm")
    dd.text((mm(162.5, 152.0)[0], mm(162.5, 152.0)[1]), "Raspberry Pi\nZero 2 W", fill=(240, 255, 242, 255), font=f_sm, anchor="mm", align="center")

    # Save individual hero PNGs/JPGs
    top.convert("RGB").save(RENDERS / "front_v5_naked.jpg", quality=95)
    docked.convert("RGB").save(RENDERS / "front_v5_pi_docked.jpg", quality=95)

    # Compose polished dark-slate side-by-side poster!
    poster = Image.new("RGB", (2640, 1460), (9, 13, 21))
    pd = ImageDraw.Draw(poster)
    pd.text((1320, 56), "ROBOESP-S3 v5.0 PI-HYBRID (100 × 100 mm · 6-LAYER ENIG)", fill=(240, 245, 252), font=load_font(42), anchor="mm")
    pd.text((1320, 102), "ESP32-S3-N16R8 Real-Time Muscle  +  Raspberry Pi Zero 2 W / Pi 4 / Pi 5 Linux Brain  ·  Dedicated 5 V / 5 A Buck", fill=(103, 232, 249), font=load_font(22), anchor="mm")
    s = 1180
    im_a = top.convert("RGB").resize((s, s), Image.Resampling.LANCZOS)
    im_b = docked.convert("RGB").resize((s, s), Image.Resampling.LANCZOS)
    pd.rounded_rectangle([84, 156, 84 + s + 16, 156 + s + 16], radius=18, fill=(22, 30, 44), outline=(56, 189, 248), width=3)
    pd.rounded_rectangle([1360, 156, 1360 + s + 16, 156 + s + 16], radius=18, fill=(22, 30, 44), outline=(52, 211, 153), width=3)
    poster.paste(im_a, (92, 164))
    poster.paste(im_b, (1368, 164))
    pd.text((92 + s // 2, 1396), "1. BARE CARRIER BOARD (40-pin Pi Dock + 5V/5A TPS54531 Buck)", fill=(220, 230, 242), font=load_font(24), anchor="mm")
    pd.text((1368 + s // 2, 1396), "2. WITH RASPBERRY PI ZERO 2 W DOCKED (Exact 65×30 mm Fit!)", fill=(110, 231, 183), font=load_font(24), anchor="mm")
    poster.save(RENDERS / "v5_pi_hybrid_comparison.jpg", quality=94)

    # ---- 4. Clean Bottom Texture (OLED + microSD + Sensors + 8-LED Bar + Clean Pi Bay Back) ----
    bot = Image.new("RGBA", (W, H), (16, 19, 23, 255))
    bd = ImageDraw.Draw(bot, "RGBA")
    bd.polygon(pour_pts, fill=(19, 22, 26, 255))
    for v in vias:
        at = ex.find_one(v, "at")
        sz = float(ex.find_one(v, "size")[1]) * PX_PER_MM
        cx, cy = mm(float(at[1]), float(at[2]))
        bd.ellipse([cx - sz / 2, cy - sz / 2, cx + sz / 2, cy + sz / 2], fill=(22, 26, 30, 255))
    for fp in fps:
        at = ex.find_one(fp, "at")
        fx, fy = float(at[1]), float(at[2])
        frot = float(at[3]) if len(at) >= 4 else 0.0
        flay = str(ex.find_one(fp, "layer")[1])
        for p in ex.find_all(fp, "pad"):
            ptype = p[2]
            if ptype not in ("thru_hole", "np_thru_hole") and flay != "B.Cu":
                continue
            pat, psz = ex.find_one(p, "at"), ex.find_one(p, "size")
            rad = math.radians(frot)
            px = fx + float(pat[1]) * math.cos(rad) + float(pat[2]) * math.sin(rad)
            py = fy - float(pat[1]) * math.sin(rad) + float(pat[2]) * math.cos(rad)
            pw, ph = float(psz[1]) * PX_PER_MM, float(psz[2]) * PX_PER_MM
            cx, cy = mm(px, py)
            if ptype == "np_thru_hole":
                bd.ellipse([cx - pw * 0.85, cy - ph * 0.85, cx + pw * 0.85, cy + ph * 0.85], fill=(210, 174, 78, 255))
                bd.ellipse([cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2], fill=(10, 12, 14, 255))
            elif ptype == "thru_hole":
                bd.ellipse([cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2], fill=(216, 178, 82, 255))
                dr = ex.find_one(p, "drill")
                if dr and dr[1] != "oval":
                    d = float(dr[1]) * PX_PER_MM
                    bd.ellipse([cx - d / 2, cy - d / 2, cx + d / 2, cy + d / 2], fill=(10, 12, 14, 255))
            else:
                draw_rot_rect(bd, cx, cy, pw, ph, frot, fill=(216, 178, 82, 255))

    bot_flip = bot.transpose(Image.FLIP_LEFT_RIGHT)
    bfd = ImageDraw.Draw(bot_flip, "RGBA")
    f0, f1 = mm(122.5, 85.0), mm(157.5, 115.5)
    ox0, oy0, ox1, oy1 = W - f1[0], f0[1], W - f0[0], f1[1]
    bfd.rectangle([ox0, oy0, ox1, oy1], fill=(12, 16, 22, 255), outline=(225, 232, 240, 220), width=4)
    bfd.rectangle([ox0 + 38, oy0 + 108, ox1 - 38, oy1 - 100], fill=(6, 12, 22, 255), outline=(56, 189, 248, 210), width=3)
    bfd.rectangle([ox0 + 43, oy0 + 113, ox1 - 43, oy0 + 178], fill=(14, 116, 144, 220))
    bfd.text(((ox0 + ox1) / 2, oy0 + 145), "ROBOESP-S3 v5.0 PI-HYBRID", fill=(235, 252, 255, 255), font=load_font(24), anchor="mm")
    for i, ln_txt in enumerate([
        "PI ZERO 2W: ALIVE  5.08V",
        "INA226: 7.92V  1.24A  9.8W",
        "4WD+I2S+CAN+IR+US: ALL ON",
        "ToF:42cm BME:24.6C SD:LOG",
        "9×I2C OK  ·  UART 921.6k",
    ]):
        bfd.text((ox0 + 62, oy0 + 216 + i * 60), ln_txt, fill=(103, 232, 249, 255), font=load_font(24), anchor="lm")
    if "J20" in fp_pos:
        sx, sy = mm(fp_pos["J20"][0], fp_pos["J20"][1])
        sx = W - sx
        bfd.rectangle([sx - 178, sy - 173, sx + 178, sy + 173], fill=(182, 188, 196, 255), outline=(112, 118, 126, 255), width=5)
        bfd.text((sx, sy), "microSD\nTF-01A", fill=(44, 48, 56, 255), font=f_md, anchor="mm", align="center")
    bar_cols = [(56, 189, 248), (52, 211, 153), (52, 211, 153), (250, 204, 21), (251, 146, 60), (244, 114, 182), (168, 85, 247), (56, 189, 248)]
    for idx in range(1, 9):
        ref = f"LD{idx}"
        if ref in fp_pos:
            rc, gc, bc = bar_cols[idx - 1]
            cx, cy = mm(fp_pos[ref][0], fp_pos[ref][1])
            cx = W - cx
            bfd.rectangle([cx - 26, cy - 23, cx + 26, cy + 23], fill=(min(255, rc + 60), min(255, gc + 60), min(255, bc + 60), 255))
            bfd.ellipse([cx - 14, cy - 14, cx + 14, cy + 14], fill=(rc, gc, bc, 255))
    bfd.text((W * 0.50, mm(150.0, 157.0)[1]), "CLEAN MATTE-BLACK BACK UNDER RASPBERRY PI DOCK  ·  633+ TENTED VIAS", fill=(180, 192, 206, 235), font=f_md, anchor="mm")
    bot_flip.convert("RGB").save(BLENDER / "bottom_lit_albedo.png", quality=95)
    bot_flip.convert("RGB").save(BLENDER / "bottom_albedo.png", quality=95)
    print("Saved v5.0 Pi-Hybrid (100x100mm) CAD textures, naked/docked hero renders & poster!")


if __name__ == "__main__":
    render_all()
