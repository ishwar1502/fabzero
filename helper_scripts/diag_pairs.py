import json
import sys
from pathlib import Path

root = Path(r"C:\Users\Admin\.gemini\antigravity\scratch\roboesp-s3")
sys.path.insert(0, str(root / "scripts"))
import export_kicad_svgs as ex
import route_pcb as rp

stats = json.loads((root / "docs" / "routed_stats.json").read_text())
tree = ex.parse_sexp((root / "kicad" / "RoboESP-S3.kicad_pcb").read_text(encoding="utf-8"))
pads, nid2nm, nm2nid = rp.extract_pads(tree)
pmap = {(p.ref, p.pin): p for p in pads}

print("=== Failed pairs with coordinates & Manhattan distance ===")
for nm, a, b in stats["failed_list"]:
    pa = pmap[tuple(a.split("."))]
    pb = pmap[tuple(b.split("."))]
    dist = abs(pa.x - pb.x) + abs(pa.y - pb.y)
    print(f"  {nm:15s} {a:7s}({pa.x:6.2f},{pa.y:6.2f}) -> {b:7s}({pb.x:6.2f},{pb.y:6.2f})  d={dist:5.1f}mm")

# Check U2, U6, U7, U8, U10, U11, J1 escape via availability directly in front of each IC
print("\n=== Available In2.Cu access around J1, U10, U11, U1 bottom edge ===")
segs = ex.find_all(tree, "segment")
vias = ex.find_all(tree, "via")
for pl_name in ("F.Cu", "In2.Cu", "B.Cu"):
    sc = sum(1 for s in segs if str(ex.find_one(s, "layer")[1]) == pl_name)
    print(f"  {pl_name}: {sc} segments")
print(f"  Total vias: {len(vias)}")
print(f"  J1 pads (sorted by y):")
for p in sorted([p for p in pads if p.ref == "J1"], key=lambda z: z.y):
    print(f"    {p.pin:3s}: ({p.x:6.2f},{p.y:6.2f}) {p.w:.2f}x{p.h:.2f} {p.net_name}")
print(f"  U8 pads near pin 20:")
for p in sorted([p for p in pads if p.ref == "U8"], key=lambda z: (round(z.y,1), round(z.x,1))):
    if p.pin in ("19","20","21","22","23","24"):
        print(f"    {p.pin:3s}: ({p.x:6.2f},{p.y:6.2f}) {p.w:.2f}x{p.h:.2f} {p.net_name}")
print(f"  U5 pads:")
for p in sorted([p for p in pads if p.ref == "U5"], key=lambda z: z.pin):
    print(f"    {p.pin:3s}: ({p.x:6.2f},{p.y:6.2f}) {p.w:.2f}x{p.h:.2f} {p.net_name}")
print(f"  U10 x range:", min(p.x for p in pads if p.ref=="U10"), max(p.x for p in pads if p.ref=="U10"))
print(f"  U11 x range:", min(p.x for p in pads if p.ref=="U11"), max(p.x for p in pads if p.ref=="U11"))
print(f"  Matrix LD x,y range:", min(p.x for p in pads if p.ref.startswith("LD")), max(p.x for p in pads if p.ref.startswith("LD")),
      min(p.y for p in pads if p.ref.startswith("LD")), max(p.y for p in pads if p.ref.startswith("LD")))
