#!/usr/bin/env python3
"""
Build a 100% offline, zero-CDN, interactive 3D hardware viewer for
RoboESP-S3 v5.0 Pi-Hybrid (100x100mm, 6-Layer ENIG):
  docs/roboesp_s3_v5_3d.html
AND generate a high-resolution static isometric 3D studio render:
  renders/v5_3d_hero_iso.jpg (plus v5_3d_back_iso.jpg)
directly from the real routed kicad/RoboESP-S3.kicad_pcb geometry & textures!
"""

from __future__ import annotations

import base64
import io
import json
import math
import sys
from pathlib import Path
from typing import List, Tuple

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
KICAD = ROOT / "kicad"
BLENDER = ROOT / "blender"
DOCS = ROOT / "docs"
RENDERS = ROOT / "renders"

sys.path.insert(0, str(ROOT / "scripts"))
import export_kicad_svgs as ex  # type: ignore

# 3D coordinates: board centered at (0,0,0), X in [-50,50], Y in [-50,50], Z in [-0.8,+0.8] (1.6mm FR4)
# KiCad (100..200, 70..170) -> X = kx - 150, Y = 120 - ky (so +Y is TOP/ESP32 antenna)
T = 1.6  # PCB thickness mm


def collect_parts() -> List[dict]:
    tree = ex.parse_sexp((KICAD / "RoboESP-S3.kicad_pcb").read_text(encoding="utf-8"))
    parts: List[dict] = []

    def add(ref, x, y, w, d, h, col, top_col=None, layer="F.Cu", shape="box", label="", z_off=0.0):
        parts.append({
            "ref": ref,
            "x": round(x - 150.0, 2),
            "y": round(120.0 - y, 2),
            "w": w, "d": d, "h": h,
            "col": col, "top": top_col or col,
            "layer": layer, "shape": shape, "label": label, "z": z_off,
        })

    for fp in ex.find_all(tree, "footprint"):
        ref = ex.get_prop(fp, "Reference", "")
        at = ex.find_one(fp, "at")
        ln = ex.find_one(fp, "layer")
        if not ref or not at:
            continue
        x, y = float(at[1]), float(at[2])
        rot = float(at[3]) if len(at) >= 4 else 0.0
        lay = str(ln[1]) if ln else "F.Cu"
        r90 = abs((rot % 180) - 90) < 10

        def sz(w, d):
            return (d, w) if r90 else (w, d)

        if ref == "U1":
            add("U1_BASE", x, y + 1.0, 18.0, 25.0, 0.85, "#1a1e24", "#1f242c", lay)
            add("U1_SHLD", x, y + 3.0, 16.2, 17.6, 2.8, "#c2c9d1", "#dce2e8", lay, label="ESP32-S3\nN16R8", z_off=0.85)
        elif ref == "J1":
            add(ref, x - 0.5, y, 8.9, 7.6, 3.2, "#b5bdc6", "#d8dee5", lay, label="USB-C")
        elif ref == "J3":
            add(ref, x, y, 10.2, 6.2, 7.0, "#edeae0", "#f7f5ee", lay, label="2S BAT")
        elif ref == "SW3":
            add(ref, x, y, 6.8, 3.6, 2.2, "#2a2f36", "#58606a", lay)
            add(ref + "_K", x - 1.2, y, 1.8, 1.8, 1.6, "#111317", "#3a4048", lay, z_off=2.2)
        elif ref in ("J4", "J5", "J6", "J7"):
            add(ref, x, y, 7.6, 8.2, 9.8, "#1f8448", "#2aa35a", lay, label=f"M{int(ref[1])-3}")
            for dy in (-2.2, 2.2):
                add(f"{ref}_SC{dy}", x + 0.3, y + dy, 3.0, 3.0, 0.5, "#cfd6de", "#eef2f6", lay, shape="cyl", z_off=9.8)
        elif ref in ("C31", "C35", "C43", "C53", "C71"):
            add(ref + "_B", x, y, 6.6, 6.6, 0.8, "#1d2026", "#2a2f38", lay)
            add(ref, x, y, 6.3, 6.3, 4.6, "#cbd3dc", "#e8edf3", lay, shape="cyl", label="220uF", z_off=0.8)
        elif ref in ("L1", "L2", "L4"):
            add(ref, x, y, 6.3, 6.3, 3.2, "#4a4f57", "#616873", lay, label={"L1": "2R2", "L2": "100", "L4": "4R7"}[ref])
        elif ref == "L3":
            add(ref, x, y, 4.1, 4.1, 2.0, "#4a4f57", "#616873", lay, label="2R2")
        elif ref in ("U10", "U22"):
            w, d = sz(4.4, 9.7)
            add(ref, x, y, w, d, 1.1, "#1e2228", "#2a3038", lay, label="9685")
        elif ref == "U11":
            add(ref, x, y, 4.4, 7.8, 1.1, "#1e2228", "#2a3038", lay, label="9555")
        elif ref in ("U6", "U7"):
            add(ref, x, y, 4.6, 5.2, 1.2, "#1e2228", "#2a3038", lay, label="DRV")
        elif ref == "U23":
            add(ref, x, y, 4.4, 5.2, 1.7, "#1e2228", "#2a3038", lay, label="5A")
        elif ref in ("U2", "U8"):
            add(ref, x, y, 4.1, 4.1, 0.9, "#1e2228", "#2a3038", lay)
        elif ref == "Q6":
            add(ref, x, y, 4.6, 5.2, 1.6, "#1e2228", "#2a3038", lay)
        elif ref in ("D1", "D2", "D6"):
            w, d = sz(4.4, 2.7)
            add(ref, x, y, w, d, 2.1, "#20242a", "#2e333c", lay)
        elif ref in ("SW1", "SW2"):
            add(ref, x, y, 4.2, 3.2, 1.4, "#c8ced6", "#e4e8ee", lay)
            add(ref + "_B", x, y, 2.0, 1.6, 0.9, "#22262c", "#393f48", lay, shape="cyl", z_off=1.4)
        elif ref == "J8":
            add(ref, x, y, 6.0, 4.0, 3.0, "#ece9df", "#f7f5ee", lay)
        elif ref in ("J14", "J15"):
            add(ref, x, y, 4.4, 8.2, 5.6, "#edeae0", "#f7f5ee", lay)
        elif ref == "J25":
            # Real 2x20 female Pi GPIO dock header
            add(ref, x, y, 51.0, 5.1, 8.5, "#1d2128", "#2a303a", lay, label="PI 40-PIN DOCK")
        elif ref in ("J18", "J19", "J17", "J2", "J9"):
            lens = {"J18": (25.4, 5.1), "J19": (20.3, 5.1), "J17": (17.8, 5.1), "J2": (10.2, 2.6), "J9": (10.2, 2.6)}
            w, d = lens[ref]
            add(ref, x, y, w, d, 2.6, "#1f242c", "#2d333e", lay)
            # tiny gold header pins
            cols = {"J18": 10, "J19": 8, "J17": 7, "J2": 4, "J9": 4}[ref]
            rows = 2 if ref in ("J18", "J19", "J17") else 1
            for ci in range(cols):
                px = x + (-(cols - 1) / 2 + ci) * 2.54
                for ri in range(rows):
                    py = y + (0 if rows == 1 else (-1.27 + ri * 2.54))
                    add(f"{ref}_P{ci}{ri}", px, py, 0.65, 0.65, 5.6, "#d4aa3c", "#f5d36b", lay, z_off=2.6)
        elif ref in ("J10", "J11", "J12", "J13"):
            add(ref, x, y, 2.5, 7.6, 2.6, "#1f242c", "#2d333e", lay)
            for ri in (-2.54, 0, 2.54):
                add(f"{ref}_P{ri}", x, y + ri, 0.65, 0.65, 5.6, "#d4aa3c", "#f5d36b", lay, z_off=2.6)
        # ---- BACK SIDE (B.Cu) ----
        elif ref == "J20":
            add("J20_SD", x, y, 14.8, 14.4, 2.0, "#b8c0ca", "#d5dce4", "B.Cu", label="microSD")
        elif ref == "J21":
            # 1.3" OLED Glass Display Module hovering neatly in center bay!
            add("OLED_PCB", 140.0, 100.3, 35.0, 30.5, 1.4, "#0d2542", "#14355d", "B.Cu", z_off=2.6)
            add("OLED_GLASS", 140.0, 100.5, 31.8, 19.6, 1.2, "#07111e", "#0b2238", "B.Cu", label="OLED", z_off=4.0)
        elif ref == "SW4":
            add(ref, x, y, 6.5, 6.5, 2.5, "#b8c0ca", "#d8dfe6", "B.Cu")
            add(ref + "_CAP", x, y, 2.8, 2.8, 2.6, "#c8cfd8", "#eef2f6", "B.Cu", shape="cyl", z_off=2.5)
        elif ref == "U17":
            add(ref, x, y, 4.8, 3.8, 1.1, "#c4cbd2", "#dfe5ec", "B.Cu")
        elif ref == "U14":
            add(ref, x, y, 2.6, 2.6, 0.95, "#c4cbd2", "#dfe5ec", "B.Cu")
        elif ref == "U15":
            add(ref, x, y, 2.6, 4.5, 1.0, "#2c1d38", "#422c52", "B.Cu")
        elif ref in ("U16", "U18", "U19", "U13"):
            w, d = (4.2, 5.2) if ref in ("U18", "U19") else (3.3, 3.3)
            add(ref, x, y, w, d, 1.2, "#1e2228", "#2d333d", "B.Cu")
        elif ref == "U21":
            add(ref, x, y, 3.2, 4.8, 2.2, "#14161a", "#262a32", "B.Cu")
        elif ref in ("J22", "J24", "SPK1"):
            lens = {"J22": (2.6, 7.6), "J24": (12.8, 2.6), "SPK1": (2.6, 5.2)}
            w, d = lens[ref]
            add(ref, x, y, w, d, 2.2, "#1f242c", "#2d333e", "B.Cu")
        elif ref.startswith("LD"):
            idx = int(ref[2:])
            bcols = ["#38bdf8", "#34d399", "#34d399", "#facc15", "#fb923c", "#f472b6", "#a855f7", "#38bdf8"]
            c = bcols[(idx - 1) % 8]
            add(ref, x, y, 2.1, 2.0, 0.95, "#dde2e8", c, "B.Cu")
        elif ref.startswith(("Q7", "Q8", "Q9", "Q10", "Q11", "Q1", "Q2", "Q3", "Q4")):
            add(ref, x, y, 2.8, 2.2, 1.0, "#1d2127", "#2a3038", lay)
        elif ref == "R50":
            add(ref, x, y, 3.4, 1.8, 0.65, "#232830", "#3a404a", "B.Cu")
        elif ref == "Y1":
            add(ref, x, y, 1.6, 3.3, 0.85, "#c6cdd6", "#e4e9ee", "B.Cu")
        elif ref.startswith("C") and ref not in ("C31", "C35", "C43", "C53", "C71"):
            add(ref, x, y, 1.8, 1.0, 0.75, "#9c7244", "#b58858", lay)
        elif ref.startswith("R"):
            add(ref, x, y, 1.6, 0.9, 0.5, "#1b1f25", "#2d333c", lay)
    return parts


def load_font(size: int):
    for p in (
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\consolab.ttf",
    ):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def b64_jpg(img_path: Path, max_sz: int = 1280, quality: int = 86) -> str:
    im = Image.open(img_path).convert("RGB")
    im.thumbnail((max_sz, max_sz), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=quality)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def render_static_iso(parts: List[dict], out_path: Path, yaw_deg: float, pitch_deg: float, title: str, show_pi: bool = True, back_side: bool = False) -> None:
    """Render a crisp 2000x1380 ray-shaded 3D isometric product shot using Python/Pillow."""
    W, H = 2000, 1380
    img = Image.new("RGB", (W, H), (11, 15, 24))
    draw = ImageDraw.Draw(img, "RGBA")

    # Subtle radial studio backdrop glow
    for r in range(950, 100, -45):
        a = int((1 - r / 950) * 28)
        draw.ellipse([W // 2 - r, H // 2 - r * 0.72, W // 2 + r, H // 2 + r * 0.72], fill=(38, 56, 86, a))

    yaw = math.radians(yaw_deg)
    pit = math.radians(pitch_deg)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pit), math.sin(pit)
    cam_d = 290.0
    fov = 1650.0

    def proj(x: float, y: float, z: float) -> Tuple[float, float, float]:
        # Rotate around Z (yaw), then X (pitch)
        rx = x * cy - y * sy
        ry = x * sy + y * cy
        rz = z
        py = ry * cp - rz * sp
        pz = ry * sp + rz * cp
        depth = cam_d - pz
        s = fov / max(40.0, depth)
        return W * 0.5 + rx * s, H * 0.53 - py * s, pz

    def hex_rgb(h: str) -> Tuple[int, int, int]:
        h = h.lstrip("#")
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)

    def shade(rgb, factor: float, alpha: int = 255):
        return (max(0, min(255, int(rgb[0] * factor))), max(0, min(255, int(rgb[1] * factor))), max(0, min(255, int(rgb[2] * factor))), alpha)

    # Collect drawable 3D quads (depth, pts_2d, rgba, stroke_rgba)
    quads: List[Tuple[float, List[Tuple[float, float]], Tuple[int, int, int, int], Tuple[int, int, int, int]]] = []

    # Camera setup: +Z points to camera when cos(pitch) >= 0 (front); -Z when cos(pitch) < 0 (back)
    front_facing = math.cos(pit) >= 0.0
    fov = 2250.0
    cam_d = 285.0

    def draw_box_list(target_list, x, y, z0, w, d, h, base_hex, top_hex=None):
        hx, hy = w * 0.5, d * 0.5
        z1 = z0 + h
        v = [
            proj(x - hx, y - hy, z0), proj(x + hx, y - hy, z0),
            proj(x + hx, y + hy, z0), proj(x - hx, y + hy, z0),
            proj(x - hx, y - hy, z1), proj(x + hx, y - hy, z1),
            proj(x + hx, y + hy, z1), proj(x - hx, y + hy, z1),
        ]
        bc = hex_rgb(base_hex)
        tc = hex_rgb(top_hex or base_hex)
        # Put the bright/emissive face toward whichever side faces the camera!
        faces = [
            ((4, 5, 6, 7), tc if front_facing else bc, 1.08 if front_facing else 0.55),
            ((0, 3, 2, 1), bc if front_facing else tc, 0.55 if front_facing else 1.12),
            ((0, 1, 5, 4), bc, 0.90),
            ((1, 2, 6, 5), bc, 0.74),
            ((2, 3, 7, 6), bc, 0.98),
            ((3, 0, 4, 7), bc, 0.66),
        ]
        for idxs, rgb, lf in faces:
            pts = [(v[i][0], v[i][1]) for i in idxs]
            avg_z = sum(v[i][2] for i in idxs) / 4.0
            target_list.append((avg_z, pts, shade(rgb, lf), shade(rgb, lf * 0.65, 185)))

    def flush(qlist):
        qlist.sort(key=lambda q: q[0])
        for _, pts, fill, outline in qlist:
            draw.polygon(pts, fill=fill, outline=outline)

    # Soft studio shadow beneath board
    sh_z = -11.0 if front_facing else 11.0
    sh = [proj(-53, -53, sh_z), proj(53, -53, sh_z), proj(53, 53, sh_z), proj(-53, 53, sh_z)]
    draw.polygon([(p[0], p[1]) for p in sh], fill=(4, 6, 10, 165))

    # Strict 3-pass painter's order (ZERO Z-fighting or bleed-through!)
    slab_q, near_q, pi_q = [], [], []
    draw_box_list(slab_q, 0, 0, -T * 0.5, 100.0, 100.0, T, "#15191f", "#1d232b")
    draw_box_list(slab_q, 0, 0, -0.10, 100.25, 100.25, 0.20, "#b89535", "#dfba4f")
    flush(slab_q)

    # Map real CAD texture on the visible face (6x6 affine perspective warp)
    tex_path = BLENDER / ("top_albedo.png" if front_facing else "bottom_lit_albedo.png")
    if tex_path.exists():
        tex_im = Image.open(tex_path).convert("RGB").resize((900, 900), Image.Resampling.LANCZOS)
        tw, th = tex_im.size
        z_tex = (T * 0.5 + 0.04) if front_facing else (-T * 0.5 - 0.04)
        c3 = (
            [(-50, 50, z_tex), (50, 50, z_tex), (50, -50, z_tex), (-50, -50, z_tex)]
            if front_facing else
            [(50, 50, z_tex), (-50, 50, z_tex), (-50, -50, z_tex), (50, -50, z_tex)]
        )
        p0, p1, p2, p3 = [proj(*c) for c in c3]
        def bilerp(u, v):
            return (
                p0[0]*(1-u)*(1-v)+p1[0]*u*(1-v)+p2[0]*u*v+p3[0]*(1-u)*v,
                p0[1]*(1-u)*(1-v)+p1[1]*u*(1-v)+p2[1]*u*v+p3[1]*(1-u)*v,
            )
        # Draw textured face cleanly via Pillow MESH transform (fast & razor-sharp!)
        GRID = 12
        mesh = []
        for gi in range(GRID):
            for gj in range(GRID):
                u0, u1 = gi / GRID, (gi + 1) / GRID
                v0, v1 = gj / GRID, (gj + 1) / GRID
                sbox = (int(u0 * tw), int(v0 * th), int(u1 * tw), int(v1 * th))
                q00 = bilerp(u0, v0); q01 = bilerp(u0, v1); q11 = bilerp(u1, v1); q10 = bilerp(u1, v0)
                mesh.append((sbox, (q00[0], q00[1], q01[0], q01[1], q11[0], q11[1], q10[0], q10[1])))
        warped = tex_im.transform((W, H), Image.Transform.MESH, mesh, resample=Image.Resampling.BILINEAR)
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).polygon([(p0[0], p0[1]), (p1[0], p1[1]), (p2[0], p2[1]), (p3[0], p3[1])], fill=255)
        img.paste(warped, (0, 0), mask)
        draw = ImageDraw.Draw(img, "RGBA")

    # Near-side components ONLY (never bleed through PCB!)
    want_lay = "F.Cu" if front_facing else "B.Cu"
    for p in parts:
        if p["layer"] != want_lay:
            continue
        z0 = (T * 0.5 + p["z"]) if front_facing else (-T * 0.5 - p["z"] - p["h"])
        # Sort by component center depth so back components draw first
        cz_center = proj(p["x"], p["y"], z0 + p["h"] * 0.5)[2]
        local_q = []
        draw_box_list(local_q, p["x"], p["y"], z0, p["w"], p["d"], p["h"], p["col"], p["top"])
        local_q.sort(key=lambda q: q[0])
        near_q.append((cz_center, local_q))
    near_q.sort(key=lambda item: item[0])
    for _, local_q in near_q:
        for _, pts, fill, outline in local_q:
            draw.polygon(pts, fill=fill, outline=outline)

    # Docked Raspberry Pi Zero 2 W on standoffs (when front-facing)
    if show_pi and front_facing:
        pz = T * 0.5 + 8.5
        for hx, hy in ((-29.0, -23.5), (29.0, -23.5), (-29.0, -46.5), (29.0, -46.5)):
            draw_box_list(pi_q, hx, hy, T * 0.5, 3.0, 3.0, 8.5, "#c49c36", "#e5c158")
        flush(pi_q)
        pi_top = []
        draw_box_list(pi_top, 0.0, -35.0, pz, 65.0, 30.0, 1.4, "#187a3d", "#21984e")
        draw_box_list(pi_top, -1.0, -37.5, pz + 1.4, 12.0, 12.0, 1.2, "#1c2026", "#2a3038")
        draw_box_list(pi_top, -17.0, -37.5, pz + 1.4, 9.0, 9.0, 1.6, "#c2cad2", "#dde4ec")
        draw_box_list(pi_top, -28.5, -36.5, pz + 1.4, 8.0, 10.5, 1.6, "#b5bdc6", "#d2dae2")
        draw_box_list(pi_top, 28.5, -35.0, pz + 1.4, 3.0, 11.5, 1.5, "#ece8dc", "#faf7f0")
        for px in (-18.5, 4.0, 16.5):
            draw_box_list(pi_top, px, -48.5, pz + 1.4, 7.2, 3.8, 2.2, "#c2cad2", "#e0e6ec")
        # 40 gold solder pads along top edge of Pi Zero 2 W
        for ci in range(20):
            gx = -24.13 + ci * 2.54
            for gy in (-22.23, -24.77):
                draw_box_list(pi_top, gx, gy, pz + 1.4, 1.3, 1.3, 0.35, "#d4aa3c", "#f5d36b")
        flush(pi_top)

    # Title banner
    f_t = load_font(34)
    f_s = load_font(20)
    draw.text((W // 2, 52), title, fill=(242, 246, 252, 255), font=f_t, anchor="mm")
    draw.text((W // 2, 92), "100 × 100 mm · 6-Layer Matte-Black ENIG · ESP32-S3-N16R8 + Raspberry Pi Zero 2 W / Pi 4 / Pi 5 Dock · 5V/5A Buck", fill=(103, 232, 249, 245), font=f_s, anchor="mm")
    draw.text((W // 2, H - 38), "Exact 3D geometry parsed from kicad/RoboESP-S3.kicad_pcb  ·  Open docs/roboesp_s3_v5_3d.html to orbit 360° interactively!", fill=(155, 172, 194, 235), font=load_font(18), anchor="mm")
    img.save(out_path, quality=94)


def main() -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    RENDERS.mkdir(parents=True, exist_ok=True)
    parts = collect_parts()
    top_tex = b64_jpg(BLENDER / "top_albedo.png", max_sz=1024, quality=84)
    bot_tex = b64_jpg(BLENDER / "bottom_lit_albedo.png", max_sz=1024, quality=84)

    render_static_iso(parts, RENDERS / "v5_3d_hero_iso.jpg", yaw_deg=-22, pitch_deg=38, title="ROBOESP-S3 v5.0 PI-HYBRID — 3D HERO VIEW (PI ZERO 2 W DOCKED)", show_pi=True)
    render_static_iso(parts, RENDERS / "v5_3d_back_iso.jpg", yaw_deg=158, pitch_deg=142, title="ROBOESP-S3 v5.0 PI-HYBRID — 3D BACK VIEW (OLED + 8-LED BAR + microSD)", show_pi=False, back_side=True)

    html = HTML_3D.replace("__PARTS_JSON__", json.dumps(parts, separators=(",", ":")))
    html = html.replace("__TOP_TEX__", top_tex).replace("__BOT_TEX__", bot_tex)
    out = DOCS / "roboesp_s3_v5_3d.html"
    out.write_text(html, encoding="utf-8")
    print(f"Built {out} ({len(html):,} bytes, {len(parts)} 3D parts) + v5_3d_hero_iso.jpg + v5_3d_back_iso.jpg!")


HTML_3D = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width,initial-scale=1.0" />
<title>RoboESP-S3 v5.0 Pi-Hybrid — Interactive 3D Hardware Model</title>
<style>
  *{box-sizing:border-box}
  html,body{margin:0;height:100%;overflow:hidden;background:#080c14;color:#e6edf7;font-family:Inter,system-ui,-apple-system,sans-serif}
  #cv{display:block;width:100vw;height:100vh;cursor:grab}
  #cv:active{cursor:grabbing}
  .hud-top{position:fixed;top:14px;left:14px;right:14px;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;pointer-events:none;z-index:10}
  .card{pointer-events:auto;background:rgba(12,18,30,.86);backdrop-filter:blur(12px);border:1px solid #263652;border-radius:12px;padding:9px 14px;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
  .title h1{margin:0;font-size:14px;letter-spacing:-.01em}
  .title p{margin:2px 0 0;font-size:11px;color:#8fa3be;font-family:ui-monospace,monospace}
  .btn{padding:6px 10px;font-size:11.5px;font-weight:600;border-radius:8px;border:1px solid #334a70;background:#152036;color:#e2eaf6;cursor:pointer}
  .btn:hover{border-color:#22d3ee;color:#fff}
  .btn.on{background:rgba(34,211,238,.18);border-color:#22d3ee;color:#22d3ee}
  .hud-bot{position:fixed;bottom:14px;left:14px;right:14px;display:flex;justify-content:space-between;align-items:center;gap:10px;pointer-events:none;z-index:10;flex-wrap:wrap}
  .mono{font-family:ui-monospace,monospace;font-size:11px;color:#9fb2cc}
  input[type=range]{width:110px;accent-color:#22d3ee}
</style>
</head>
<body>
<canvas id="cv"></canvas>

<div class="hud-top">
  <div class="card title">
    <div>
      <h1>RoboESP-S3 v5.0 Pi-Hybrid — Real-Time 3D Model</h1>
      <p>100 × 100 mm · 6-Layer ENIG · ESP32-S3-N16R8 + Raspberry Pi Zero 2 W Dock</p>
    </div>
  </div>
  <div class="card">
    <button class="btn on" id="v-hero">3/4 Hero</button>
    <button class="btn" id="v-top">Front Top</button>
    <button class="btn" id="v-back">Back OLED</button>
    <button class="btn" id="v-side">Side Profile</button>
    <button class="btn on" id="t-pi">Pi Zero 2 W: ON</button>
    <button class="btn" id="t-spin">Auto-Spin</button>
    <label class="mono" style="display:flex;align-items:center;gap:6px;">Explode <input type="range" id="explode" min="0" max="24" value="0" /></label>
  </div>
</div>

<div class="hud-bot">
  <div class="card mono">Drag to orbit 360° · Scroll to zoom · Exact coordinates parsed from kicad/RoboESP-S3.kicad_pcb</div>
  <div class="card mono" id="cam-info">Yaw -26° · Pitch 38° · Zoom 1.0×</div>
</div>

<script>
const PARTS = __PARTS_JSON__;
const topImg = new Image(); topImg.src = "__TOP_TEX__";
const botImg = new Image(); botImg.src = "__BOT_TEX__";

const cv = document.getElementById('cv'), ctx = cv.getContext('2d');
let yaw = -0.46, pitch = 0.68, zoom = 1.0, showPi = true, autoSpin = false, explode = 0;
const T = 1.6;

function resize(){
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  cv.width = innerWidth * dpr; cv.height = innerHeight * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
}
window.addEventListener('resize', resize); resize();

function hexRgb(h){ const n = parseInt(h.slice(1),16); return [(n>>16)&255,(n>>8)&255,n&255]; }
function shade(c, f, a=1){ return `rgba(${Math.min(255,c[0]*f)|0},${Math.min(255,c[1]*f)|0},${Math.min(255,c[2]*f)|0},${a})`; }

function proj(x,y,z){
  const cy=Math.cos(yaw), sy=Math.sin(yaw), cp=Math.cos(pitch), sp=Math.sin(pitch);
  const rx = x*cy - y*sy;
  const ry = x*sy + y*cy;
  const py = ry*cp - z*sp;
  const pz = ry*sp + z*cp;
  const d = 265 - pz;
  const f = Math.min(innerWidth, innerHeight) * 1.48 * zoom;
  const s = f / Math.max(40, d);
  return [innerWidth/2 + rx*s, innerHeight/2 - py*s, pz];
}

function drawQuadTex(img, corners3d){
  if (!img.complete) return;
  const [p0,p1,p2,p3] = corners3d.map(p=>proj(p[0],p[1],p[2]));
  // Subdivide 6x6 affine grid for crisp perspective mapping
  const N = 6, iw = img.width, ih = img.height;
  function bl(a,b,c,d,u,v){
    return [
      a[0]*(1-u)*(1-v)+b[0]*u*(1-v)+c[0]*u*v+d[0]*(1-u)*v,
      a[1]*(1-u)*(1-v)+b[1]*u*(1-v)+c[1]*u*v+d[1]*(1-u)*v,
    ];
  }
  function tri(u0,v0,u1,v1,u2,v2, x0,y0,x1,y1,x2,y2){
    ctx.save();
    ctx.beginPath(); ctx.moveTo(x0,y0); ctx.lineTo(x1,y1); ctx.lineTo(x2,y2); ctx.closePath(); ctx.clip();
    const denom = u0*(v1-v2)+u1*(v2-v0)+u2*(v0-v1);
    if (Math.abs(denom)<1e-6){ ctx.restore(); return; }
    const a=(x0*(v1-v2)+x1*(v2-v0)+x2*(v0-v1))/denom;
    const b=(y0*(v1-v2)+y1*(v2-v0)+y2*(v0-v1))/denom;
    const c=(x0*(u2-u1)+x1*(u0-u2)+x2*(u1-u0))/denom;
    const d=(y0*(u2-u1)+y1*(u0-u2)+y2*(u1-u0))/denom;
    const e=(x0*(u1*v2-u2*v1)+x1*(u2*v0-u0*v2)+x2*(u0*v1-u1*v0))/denom;
    const f=(y0*(u1*v2-u2*v1)+y1*(u2*v0-u0*v2)+y2*(u0*v1-u1*v0))/denom;
    ctx.transform(a,b,c,d,e,f);
    ctx.drawImage(img,0,0,iw,ih);
    ctx.restore();
  }
  for (let i=0;i<N;i++) for (let j=0;j<N;j++){
    const u0=i/N, u1=(i+1)/N, v0=j/N, v1=(j+1)/N;
    const q00=bl(p0,p1,p2,p3,u0,v0), q10=bl(p0,p1,p2,p3,u1,v0);
    const q11=bl(p0,p1,p2,p3,u1,v1), q01=bl(p0,p1,p2,p3,u0,v1);
    tri(u0*iw,v0*ih, u1*iw,v0*ih, u1*iw,v1*ih, q00[0],q00[1], q10[0],q10[1], q11[0],q11[1]);
    tri(u0*iw,v0*ih, u1*iw,v1*ih, u0*iw,v1*ih, q00[0],q00[1], q11[0],q11[1], q01[0],q01[1]);
  }
}

function render(){
  if (autoSpin) yaw += 0.006;
  ctx.fillStyle = '#080c14'; ctx.fillRect(0,0,innerWidth,innerHeight);
  const g = ctx.createRadialGradient(innerWidth/2,innerHeight/2,40,innerWidth/2,innerHeight/2,Math.max(innerWidth,innerHeight)*0.6);
  g.addColorStop(0,'#172338'); g.addColorStop(1,'#080c14');
  ctx.fillStyle = g; ctx.fillRect(0,0,innerWidth,innerHeight);

  const quads = [];
  function box(x,y,z0,w,d,h,colHex,topHex,label=""){
    const hx=w/2, hy=d/2, z1=z0+h;
    const v=[
      proj(x-hx,y-hy,z0),proj(x+hx,y-hy,z0),proj(x+hx,y+hy,z0),proj(x-hx,y+hy,z0),
      proj(x-hx,y-hy,z1),proj(x+hx,y-hy,z1),proj(x+hx,y+hy,z1),proj(x-hx,y+hy,z1),
    ];
    const bc=hexRgb(colHex), tc=hexRgb(topHex||colHex);
        const faces = [
          [[4,5,6,7], frontFacing ? tc : bc, frontFacing ? 1.08 : 0.55, frontFacing],
          [[0,3,2,1], frontFacing ? bc : tc, frontFacing ? 0.55 : 1.12, !frontFacing],
          [[0,1,5,4], bc, 0.88, false], [[1,2,6,5], bc, 0.72, false],
          [[2,3,7,6], bc, 0.95, false], [[3,0,4,7], bc, 0.65, false],
        ];
    for (const [id,rgb,lf,isTop] of faces){
      const pts=id.map(k=>v[k]);
      const az=(pts[0][2]+pts[1][2]+pts[2][2]+pts[3][2])/4;
      quads.push({z:az,pts,fill:shade(rgb,lf),stroke:shade(rgb,lf*0.65,0.6),label:isTop?label:""});
    }
  }

  // Determine whether front or back of PCB faces camera
  const frontFacing = Math.cos(pitch) >= 0;

  // PCB slab sides + gold rim
  box(0,0,-T/2,100,100,T,'#15191f','#1c2128');
  // Draw slab first
  quads.sort((a,b)=>a.z-b.z);
  for (const q of quads){
    ctx.beginPath(); ctx.moveTo(q.pts[0][0],q.pts[0][1]);
    for(let i=1;i<4;i++) ctx.lineTo(q.pts[i][0],q.pts[i][1]);
    ctx.closePath(); ctx.fillStyle=q.fill; ctx.fill(); ctx.strokeStyle=q.stroke; ctx.lineWidth=0.7; ctx.stroke();
  }
  quads.length=0;

  // Draw crisp PCB albedo texture on the visible face!
  if (frontFacing){
    drawQuadTex(topImg, [[-50,50,T/2+0.05],[50,50,T/2+0.05],[50,-50,T/2+0.05],[-50,-50,T/2+0.05]]);
  } else {
    drawQuadTex(botImg, [[50,50,-T/2-0.05],[-50,50,-T/2-0.05],[-50,-50,-T/2-0.05],[50,-50,-T/2-0.05]]);
  }

  // Draw ONLY visible-side 3D components (never bleed through PCB slab!)
  const wantLay = frontFacing ? 'F.Cu' : 'B.Cu';
  for (const p of PARTS){
    if (p.layer !== wantLay) continue;
    const z0 = frontFacing ? (T/2 + p.z) : (-T/2 - p.z - p.h);
    box(p.x,p.y,z0,p.w,p.d,p.h,p.col,p.top,p.label||"");
  }

  // Optional 3D Raspberry Pi Zero 2 W docked on J25 (exact 65x30mm!)
  if (showPi && frontFacing){
    const pz = T/2 + 8.5 + explode;
    for (const [hx,hy] of [[-29,-23.5],[29,-23.5],[-29,-46.5],[29,-46.5]]){
      box(hx,hy,T/2,3.0,3.0,8.5,'#c49c36','#e5c158');
    }
    box(0,-35,pz,65,30,1.4,'#1a7a3e','#22964d');
    box(-1,-37.5,pz+1.4,12,12,1.2,'#1b1f25','#2b313a','RP3A0');
    box(-17,-37.5,pz+1.4,9,9,1.6,'#c2cad2','#e0e6ec','Wi-Fi');
    box(-28.5,-36.5,pz+1.4,8,10.5,1.6,'#b5bdc6','#d4dce4','SD');
    box(28.5,-35,pz+1.4,3,11.5,1.5,'#ece8dc','#faf7f0');
    for (const px of [-18.5,4,16.5]) box(px,-48.5,pz+1.4,7.2,3.8,2.2,'#c2cad2','#e2e8ee');
  }

  quads.sort((a,b)=>a.z-b.z);
  for (const q of quads){
    ctx.beginPath(); ctx.moveTo(q.pts[0][0],q.pts[0][1]);
    for(let i=1;i<4;i++) ctx.lineTo(q.pts[i][0],q.pts[i][1]);
    ctx.closePath(); ctx.fillStyle=q.fill; ctx.fill();
    ctx.strokeStyle=q.stroke; ctx.lineWidth=0.6; ctx.stroke();
    if (q.label && zoom > 0.7){
      const cx=(q.pts[0][0]+q.pts[1][0]+q.pts[2][0]+q.pts[3][0])/4;
      const cy=(q.pts[0][1]+q.pts[1][1]+q.pts[2][1]+q.pts[3][1])/4;
      ctx.fillStyle='#ffffffcc'; ctx.font=`700 ${Math.max(7,Math.round(8.5*zoom))}px ui-monospace,monospace`;
      ctx.textAlign='center'; ctx.textBaseline='middle';
      ctx.fillText(q.label.split('\n')[0], cx, cy);
    }
  }
  document.getElementById('cam-info').textContent = `Yaw ${(yaw*57.3).toFixed(0)}° · Pitch ${(pitch*57.3).toFixed(0)}° · Zoom ${zoom.toFixed(1)}×`;
  requestAnimationFrame(render);
}
render();

let drag=false,lx=0,ly=0;
cv.addEventListener('pointerdown',e=>{drag=true;lx=e.clientX;ly=e.clientY;cv.setPointerCapture(e.pointerId);});
cv.addEventListener('pointermove',e=>{if(!drag)return;yaw+=(e.clientX-lx)*0.008;pitch=Math.max(-3.14,Math.min(3.14,pitch+(e.clientY-ly)*0.008));lx=e.clientX;ly=e.clientY;});
cv.addEventListener('pointerup',()=>drag=false);
cv.addEventListener('wheel',e=>{e.preventDefault();zoom=Math.max(0.45,Math.min(3.2,zoom*(e.deltaY<0?1.12:1/1.12)));},{passive:false});

const setView=(y,p,z)=>{yaw=y;pitch=p;zoom=z;autoSpin=false;document.getElementById('t-spin').classList.remove('on');};
document.getElementById('v-hero').onclick=()=>setView(-0.46,0.68,1.0);
document.getElementById('v-top').onclick=()=>setView(0,0.01,1.02);
document.getElementById('v-back').onclick=()=>setView(Math.PI,Math.PI-0.01,1.02);
document.getElementById('v-side').onclick=()=>setView(0,1.42,1.15);
document.getElementById('t-pi').onclick=e=>{showPi=!showPi;e.target.classList.toggle('on',showPi);e.target.textContent='Pi Zero 2 W: '+(showPi?'ON':'OFF');};
document.getElementById('t-spin').onclick=e=>{autoSpin=!autoSpin;e.target.classList.toggle('on',autoSpin);};
document.getElementById('explode').oninput=e=>{explode=+e.target.value;};
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
