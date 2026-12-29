from pathlib import Path

RP = Path(r"C:\Users\Admin\.gemini\antigravity\scratch\roboesp-s3-v4\scripts\route_pcb.py")
src = RP.read_text(encoding="utf-8")

# 1. Update net widths and priorities for v4.0 nets
src = src.replace(
    'if net_name in ("B_POS", "B_NEG", "VMOT", "BMS_COM_D"):',
    'if net_name in ("B_POS", "B_NEG", "VMOT", "VMOT_RAW", "BMS_COM_D"):'
)
src = src.replace(
    'if net_name in ("MAT_D0", "CHG_BST", "U6_AISEN", "U6_BISEN", "U7_AISEN", "U7_BISEN", "DRV_nFAULT", "DRV_nSLEEP", "M1A", "M1B", "M2A", "M2B", "M3A", "M3B", "M4A", "M4B"):',
    'if net_name in ("LORA_RF", "RTC_OSCI", "RTC_OSCO", "RGB_DO", "CHG_BST", "U6_AISEN", "U6_BISEN", "U7_AISEN", "U7_BISEN", "DRV_nFAULT", "DRV_nSLEEP", "M1A", "M1B", "M2A", "M2B", "M3A", "M3B", "M4A", "M4B"):'
)

# 2. Replace 96-LED matrix Step A with clean LD1..LD8 slim status bar + thermal vias
start_a = src.index('    # ------------------------------------------------------------------\n    # Step A: Deterministic B.Cu 12x8 WS2812B-2020-V6 Matrix Routing (96 LEDs)')
end_a = src.index('    # ------------------------------------------------------------------\n    # Step B: Dynamic Route Store')

new_a = '''    # ------------------------------------------------------------------
    # Step A: Deterministic B.Cu 8-LED WS2812B-2020-V6 RGB Status Bar + EPAD Thermal Vias
    # ------------------------------------------------------------------
    routed_pairs = 0
    prerouted_nets: Set[str] = set()
    bcu_pl = 3
    in3_pl = 2
    vlog_id = nm_to_id["V_LOGIC_5V"]

    ld_pos: Dict[int, Tuple[float, float]] = {}
    for p in pads:
        if p.ref.startswith("LD") and p.pin == "3":
            idx = int(p.ref[2:])
            ld_pos[idx] = (p.x + 0.9, p.y - 0.55)

    for i in range(1, 8):
        nm = f"RGB_D{i}"
        nid = nm_to_id[nm]
        cx1, cy1 = ld_pos[i]
        cx2, cy2 = ld_pos[i + 1]
        do_x, do_y = cx1 + 0.9, cy1 - 0.55
        di_x, di_y = cx2 - 0.9, cy2 + 0.55
        mx = (cx1 + cx2) / 2.0
        add_locked_seg(bcu_pl, do_x, do_y, mx, do_y, 0.18, nid, nm)
        add_locked_seg(bcu_pl, mx, do_y, mx, di_y, 0.18, nid, nm)
        add_locked_seg(bcu_pl, mx, di_y, di_x, di_y, 0.18, nid, nm)
        routed_pairs += 1
        prerouted_nets.add(nm)

    for pl, x1, y1, x2, y2, w_mm, nid, nm in locked_segments:
        if pl == bcu_pl:
            mark_static_via_seg(x1, y1, x2, y2, w_mm * 0.5 + 0.30)

    def bcu_via_safe(vx: float, vy: float, dia: float, nid: int) -> bool:
        if not (BX0 + 0.8 < vx < BX1 - 0.8 and BY0 + 0.8 < vy < BY1 - 0.8):
            return False
        if 138.0 < vx < 158.0 and 66.0 < vy < 74.5:
            return False
        gx, gy = mm_to_g(vx, vy)
        if (gx, gy) in locked_via_coords:
            return False
        for lx, ly, ldia, *_ in locked_vias:
            if math.hypot(vx - lx, vy - ly) < (dia + ldia) * 0.5 + 0.10:
                return False
        min_gap = dia * 0.5 + 0.08
        for p in pads:
            if p.npth or (p.net_id > 0 and p.net_id != nid):
                if abs(vx - p.x) > p.w * 0.5 + min_gap + 0.2 or abs(vy - p.y) > p.h * 0.5 + min_gap + 0.2:
                    continue
                if pt_to_rect_dist(vx, vy, p.x - p.w * 0.5, p.y - p.h * 0.5, p.x + p.w * 0.5, p.y + p.h * 0.5) < min_gap:
                    return False
        for pl, x1, y1, x2, y2, w_mm, snid, _ in locked_segments:
            if pl == bcu_pl and snid != nid:
                if pt_to_seg_dist(vx, vy, x1, y1, x2, y2) < w_mm * 0.5 + dia * 0.5 + 0.08:
                    return False
        return True

    def place_safe_bcu_via(ax: float, ay: float, nom_x: float, nom_y: float, dia: float, drill: float, nid: int, nm: str, w_stub: float = 0.22) -> Tuple[float, float]:
        cands = [(nom_x, nom_y)]
        for rad_step in (0.3, 0.55, 0.85, 1.15, 1.45, 1.75, 2.05):
            for ang_deg in range(0, 360, 20):
                rad = math.radians(ang_deg)
                cands.append((round(nom_x + rad_step * math.cos(rad), 2), round(nom_y + rad_step * math.sin(rad), 2)))
        bcu_locked = [s for s in locked_segments if s[0] == bcu_pl]
        for vx, vy in cands:
            if not bcu_via_safe(vx, vy, dia, nid):
                continue
            stub = (bcu_pl, ax, ay, vx, vy, w_stub, nid, nm)
            if any(seg_cross(stub, bs) for bs in bcu_locked):
                continue
            add_locked_seg(bcu_pl, ax, ay, vx, vy, w_stub, nid, nm)
            add_locked_via(vx, vy, dia, drill, nid, nm, block_planes=(0, 1, 2, 3))
            mark_static_via_seg(ax, ay, vx, vy, w_stub * 0.5 + 0.28)
            return vx, vy
        add_locked_seg(bcu_pl, ax, ay, nom_x, nom_y, w_stub, nid, nm)
        add_locked_via(nom_x, nom_y, 0.38, 0.20, nid, nm, block_planes=(0, 1, 2, 3))
        return nom_x, nom_y

    # Tie LD1..LD8 GND pads to In1/In4 GND planes & V_LOGIC_5V pads to a clean hidden In3.Cu rail
    mat_v5_vias = 0
    gnd_vias_added = 0
    bar_v5_pts: List[Tuple[float, float]] = []
    for idx in range(1, 9):
        cx, cy = ld_pos[idx]
        place_safe_bcu_via(cx - 0.9, cy - 0.55, cx - 0.9, cy - 1.30, 0.42, 0.20, gnd_id, "GND", w_stub=0.20)
        gnd_vias_added += 1
        vx, vy = place_safe_bcu_via(cx + 0.9, cy + 0.55, cx + 0.9, cy + 1.30, 0.42, 0.20, vlog_id, "V_LOGIC_5V", w_stub=0.22)
        bar_v5_pts.append((vx, vy))
        mat_v5_vias += 1
    bar_y = ld_pos[1][1] + 1.30
    add_locked_seg(in3_pl, bar_v5_pts[0][0], bar_y, bar_v5_pts[-1][0], bar_y, 0.35, vlog_id, "V_LOGIC_5V", stamp_rad=1)
    for px, py in bar_v5_pts:
        if abs(py - bar_y) > 0.02:
            add_locked_seg(in3_pl, px, py, px, bar_y, 0.22, vlog_id, "V_LOGIC_5V", stamp_rad=1)
    bar_gx, bar_gy = mm_to_g(bar_v5_pts[0][0], bar_y)
    mark_rect(trace_grid, in3_pl, bar_v5_pts[0][0] - 0.25, bar_y - 0.25, bar_v5_pts[0][0] + 0.25, bar_y + 0.25, vlog_id)
    mark_rect(trace_owner, in3_pl, bar_v5_pts[0][0] - 0.25, bar_y - 0.25, bar_v5_pts[0][0] + 0.25, bar_y + 0.25, -1)

    # Also stitch B.Cu SMD GND pads straight down to In1/In4 GND planes
    for p in pads:
        if p.net_id == gnd_id and not p.tht and p.layer == "B.Cu" and not p.ref.startswith("LD") and p.w < 2.0:
            for dmx, dmy in ((1.0, 0), (-1.0, 0), (0, 1.0), (0, -1.0)):
                vx, vy = p.x + dmx, p.y + dmy
                if bcu_via_safe(vx, vy, 0.42, gnd_id):
                    add_locked_seg(bcu_pl, p.x, p.y, vx, vy, 0.20, gnd_id, "GND")
                    add_locked_via(vx, vy, 0.42, 0.20, gnd_id, "GND", block_planes=(0, 1, 2, 3))
                    gnd_vias_added += 1
                    break

    # Reserve thermal GND vias under EPADs (U1, U2, U6, U7, U16)
    for ref, offs in [
        ("U1", [(-1.5 + dx, 1.8 + dy) for dx in (-1.0, 0.0, 1.0) for dy in (-1.0, 0.0, 1.0)]),
        ("U2", [(dx, dy) for dx in (-0.75, 0.0, 0.75) for dy in (-0.75, 0.0, 0.75)]),
        ("U6", [(dx, dy) for dx in (-0.7, 0.0, 0.7) for dy in (-1.2, 0.0, 1.2)]),
        ("U7", [(dx, dy) for dx in (-0.7, 0.0, 0.7) for dy in (-1.2, 0.0, 1.2)]),
        ("U16", [(0.0, 0.0)]),
    ]:
        ep = next((p for p in pads if p.ref == ref and p.net_id == gnd_id and p.w >= 1.15), None)
        if not ep:
            continue
        bx = ep.x - (-1.5 if ref == "U1" else 0.0)
        by = ep.y - (1.8 if ref == "U1" else 0.0)
        for ox, oy in offs:
            vx, vy = bx + ox, by + oy
            gx, gy = mm_to_g(vx, vy)
            if (gx, gy) in locked_via_coords:
                continue
            bad_pad = False
            for p in pads:
                if p.ref == ref:
                    continue
                if p.layer in ("B.Cu", "F.Cu", "*.Cu") and (p.npth or (p.net_id > 0 and p.net_id != gnd_id)):
                    if pt_to_rect_dist(vx, vy, p.x - p.w * 0.5, p.y - p.h * 0.5, p.x + p.w * 0.5, p.y + p.h * 0.5) < 0.31:
                        bad_pad = True
                        break
            if bad_pad:
                continue
            add_locked_via(vx, vy, 0.45, 0.20, gnd_id, "GND", block_planes=(0, 1, 2, 3))
            gnd_vias_added += 1

    def in_matrix_zone(gx: int, gy: int) -> bool:
        x, y = g_to_mm(gx, gy)
        # Mildly keep the OLED bay center clear of unrelated front overflow traces
        return 123.5 <= x <= 156.5 and 86.0 <= y <= 114.5

'''
src = src[:start_a] + new_a + src[end_a:]

# 3. Allow B.Cu routing naturally when either end is B.Cu (and gently discourage front overflow in OLED bay)
src = src.replace(
    'if in_matrix_zone(nx, ny):\n                                step_c += 60.0',
    'if in_matrix_zone(nx, ny):\n                                step_c += 8.0'
)
src = src.replace(
    'step_c += 2.5',
    'step_c += 0.8'
)
src = src.replace(
    'v_pen = via_cost + v_extra + (20.0 if nl == 3 else 0.0)',
    'v_pen = via_cost + v_extra + (6.0 if nl == 3 else 0.0)'
)

# 4. Remove old MAT_D0 / C53 MATRIX_SPINE special-case MST jobs
old_jobs_skip = '''    for p in pads:
        if p.net_id > 0 and p.net_id != gnd_id and p.net_name not in prerouted_nets:
            if p.net_id == v5_id and (p.ref.startswith("LD") or (p.ref.startswith("C") and p.ref[1:].isdigit() and 44 <= int(p.ref[1:]) <= 51)):
                continue
            net_pads[p.net_id].append(p)'''
new_jobs_skip = '''    for p in pads:
        if p.net_id > 0 and p.net_id != gnd_id and p.net_name not in prerouted_nets:
            if p.net_id == vlog_id and p.ref.startswith("LD"):
                continue
            net_pads[p.net_id].append(p)'''
assert old_jobs_skip in src, "old_jobs_skip missing"
src = src.replace(old_jobs_skip, new_jobs_skip, 1)

old_mat_d0 = '''        if nm == "MAT_D0":
            r39_p = next(p for p in plist if p.ref == "R39")
            tx, ty = mm_to_g(d0_vx, d0_vy)
            jobs.append((r39_p, r39_p, nid, nm, 0.15, "R39.2", "LD1.3", None, (in3_pl, tx, ty), True))
            continue'''
assert old_mat_d0 in src, "old_mat_d0 missing"
src = src.replace(old_mat_d0, '', 1)

old_c53_job = '''    # Add C53.1 -> In3.Cu +5V_BUCK matrix spine job (early so nothing blocks it!)
    c53_p = next((p for p in pads if p.ref == "C53" and p.net_id == v5_id), None)
    if c53_p:
        jobs.append((c53_p, c53_p, v5_id, "+5V_BUCK", 0.45, "C53.1", "MATRIX_SPINE", None, (in3_pl, sp_gx, sp_gy), True))'''
assert old_c53_job in src, "old_c53_job missing"
src = src.replace(old_c53_job, '''    # Connect C44.1 -> hidden In3.Cu V_LOGIC_5V bar feeding LD1..LD8
    c44_p = next((p for p in pads if p.ref == "C44" and p.net_id == vlog_id), None)
    if c44_p:
        jobs.append((c44_p, c44_p, vlog_id, "V_LOGIC_5V", 0.35, "C44.1", "RGB_BAR_5V", None, (in3_pl, bar_gx, bar_gy), True))''', 1)

# Tie V_LOGIC_5V C44.1 to LD1.4 bar! (actually A* will connect C44.1 directly to D3/U5/etc. via V_LOGIC_5V — let's connect bar_v5_pts[0] to C44.1 cleanly by adding C44.1 via net_pads — wait, C44.1 is already in net_pads[vlog_id] so A* connects the entire V_LOGIC_5V net including C44.1 to U5/D1/D2/D3/U16/R52! Wait: make sure bar_v5_pts[0] IS reachable by marking bar_v5_pts[0] on grid? It already is via add_locked_via which marks trace_grid[pl] = vlog_id!)
# Let's explicitly tie C44.1 -> bar_v5_pts[0] by replacing jobs print message and adding one MST link!
src = src.replace(
    'print(f"Routing {len(jobs)} MST pairs (+95 locked 12x8 matrix pairs)...", flush=True)',
    'print(f"Routing {len(jobs)} MST pairs (+7 locked 8-LED status bar hops)...", flush=True)'
)

# 5. Update stats metadata for v4.0
old_stats_block = '''    bcu_foreign = sum(1 for s in segments if s[0] == 3 and not (s[7].startswith(("MAT_D", "SD_")) or s[7] in ("GND", "+5V_BUCK", "+3V3")))
    stats = {
        "revision": "3.0",
        "layers": 6,
        "stackup": [
            "F.Cu (Front Components & Routing)",
            "In1.Cu (Solid GND Plane #1)",
            "In2.Cu (Hidden Signal Plane #1)",
            "In3.Cu (Hidden Power & Overflow #2)",
            "In4.Cu (Solid GND Plane #2)",
            "B.Cu (Clean 12x8 RGB Matrix + microSD)",
        ],'''
new_stats_block = '''    bcu_oled_bay = sum(1 for s in segments if s[0] == 3 and max(s[1], s[3]) > 124.0 and min(s[1], s[3]) < 156.0 and max(s[2], s[4]) > 89.0 and min(s[2], s[4]) < 114.0)
    stats = {
        "revision": "4.0",
        "layers": 6,
        "stackup": [
            "F.Cu (MCU, Power, Motors, Mode Jumpers)",
            "In1.Cu (Solid GND Plane #1)",
            "In2.Cu (Hidden Signal Plane #1)",
            "In3.Cu (Hidden Power & Overflow #2)",
            "In4.Cu (Solid GND Plane #2)",
            "B.Cu (OLED, Sensors, Audio, CAN, IR, LoRa DNP, microSD, 8-LED Bar)",
        ],
        "bcu_oled_bay_segments": bcu_oled_bay,'''
assert old_stats_block in src, "old_stats_block missing"
src = src.replace(old_stats_block, new_stats_block, 1)
src = src.replace('        "foreign_bcu_segments": bcu_foreign,\n', '')

RP.write_text(src, encoding="utf-8")
print("Patched route_pcb.py for Ultimate v4.0!")
