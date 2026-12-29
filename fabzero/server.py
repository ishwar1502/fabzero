"""Local zero-dependency web studio server (`fabzero serve`) for drag-and-drop KiCad inspection."""

from __future__ import annotations

import json
import shutil
import tempfile
import threading
import uuid
from collections import OrderedDict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, Optional, Tuple

from . import __version__
from .catalog import default_catalog_path, load_catalog
from .dual_brain import DualBrainState
from .exporter import build_html_report, build_velxio_board, build_wokwi_diagram
from .importer import load_kicad_project
from .power_sim import run_default_scenarios
from .safety_lint import run_safety_lint
from .velxio_export import build_velxio_vlx, dump_velxio_vlx
from .workbench_ui import build_workbench_html

_LANDING_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>FabZero v__VER__ — Local Studio Server</title>
<style>
  :root{--bg:#060a11;--card:#0f1729;--card2:#141f35;--b:#1f2e47;--b2:#2c4162;--txt:#e8eff9;--mut:#8b9fbb;--cy:#22d3ee;--ok:#34d399;--wa:#fbbf24;--er:#fb7185;--mono:ui-monospace,Menlo,Consolas,monospace;--sans:Inter,system-ui,sans-serif}
  *{box-sizing:border-box}body{margin:0;background:radial-gradient(900px 500px at 15% -10%,rgba(34,211,238,.12),transparent 60%),var(--bg);color:var(--txt);font-family:var(--sans);font-size:13.5px;min-height:100vh}
  .wrap{max-width:1120px;margin:0 auto;padding:24px 20px 44px}
  header{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px;border-bottom:1px solid var(--b);padding-bottom:14px;margin-bottom:20px}
  .brand{display:flex;align-items:center;gap:12px}.logo{width:38px;height:38px;flex-shrink:0;border-radius:10px;background:linear-gradient(135deg,#0891b2,#10b981);display:grid;place-items:center;font-weight:800;font-family:var(--mono);color:#041016}
  h1{margin:0;font-size:21px;letter-spacing:-.02em}.sub{color:var(--mut);font-size:12px;font-family:var(--mono)}
  .grid{display:grid;grid-template-columns:1.1fr 1fr;gap:16px}
  @media(max-width:860px){.grid{grid-template-columns:1fr}}
  .card{background:var(--card);border:1px solid var(--b);border-radius:14px;padding:18px}
  .card h2{margin:0 0 8px;font-size:15px}
  .drop{border:2px dashed var(--b2);border-radius:12px;padding:26px 16px;text-align:center;background:#070d18;cursor:pointer;transition:.15s;margin:12px 0}
  .drop:hover,.drop.over{border-color:var(--cy);background:rgba(34,211,238,.06)}
  .btn{background:var(--card2);border:1px solid var(--b2);color:var(--txt);padding:7px 12px;border-radius:8px;font-family:var(--mono);font-size:12px;cursor:pointer;transition:.15s;text-decoration:none;display:inline-flex;align-items:center;gap:6px}
  .btn:hover{border-color:var(--cy);color:var(--cy)}.btn.pri{background:linear-gradient(135deg,#0891b2,#10b981);color:#041016;border:none;font-weight:700}
  .btn.pri:hover{filter:brightness(1.08);color:#041016}
  .row{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:8px 0}
  .mono{font-family:var(--mono)}.muted{color:var(--mut)}.ok{color:var(--ok)}.wa{color:var(--wa)}.er{color:var(--er)}.cy{color:var(--cy)}
  .pill{font-family:var(--mono);font-size:11px;padding:2px 8px;border-radius:999px;font-weight:700;background:rgba(52,211,153,.14);color:var(--ok);border:1px solid rgba(52,211,153,.35)}
  .pill.off{background:rgba(139,159,187,.12);color:var(--mut);border-color:var(--b2)}
  .pill.warn{background:rgba(251,191,36,.14);color:var(--wa);border-color:rgba(251,191,36,.35)}
  .pill.fail{background:rgba(251,113,133,.14);color:var(--er);border-color:rgba(251,113,133,.35)}
  .term{background:#04080f;border:1px solid var(--b);border-radius:10px;padding:10px;font-family:var(--mono);font-size:11px;height:185px;overflow:auto;line-height:1.45;margin-top:10px}
  #upResult{margin-top:10px;padding:10px;border-radius:10px;background:#070d18;border:1px solid var(--b);display:none;font-family:var(--mono);font-size:12px}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="brand">
      <div class="logo">FZ</div>
      <div>
        <h1>FabZero Local Studio Server</h1>
        <div class="sub">v__VER__ · AGPL-3.0 · 100% Offline · Universal KiCad -&gt; WASM HIL &amp; Dual-Brain</div>
      </div>
    </div>
    <div class="row" style="margin:0">
      <span class="pill" id="healthPill">Checking...</span>
      <a class="btn pri" href="/workbench">⚡ Open Workbench (Wire &amp; Flash)</a>
      <a class="btn" href="/api/demo/report">2D/3D Inspector</a>
    </div>
  </header>

  <div class="grid">
    <section class="card">
      <h2>Drop Any KiCad Project</h2>
      <div class="muted">Upload a <code>.kicad_pcb</code> (plus optional <code>.kicad_sch</code> files) to parse, lint, and open the interactive 2D + 3D PCB Twin with live embedded WASM chips.</div>
      <div class="drop" id="dropZone">
        <div style="font-size:14px;font-weight:600;margin-bottom:4px">Drag &amp; drop KiCad files here, or click to browse</div>
        <div class="muted mono" style="font-size:11px">Accepts .kicad_pcb, .kicad_sch, .kicad_pro</div>
        <input type="file" id="fileInput" multiple accept=".kicad_pcb,.kicad_sch,.kicad_pro" style="display:none">
      </div>
      <div id="upResult"></div>
    </section>

    <section class="card">
      <h2>Dual-Brain Console (ESP32-S3 &harr; Raspberry Pi)</h2>
      <div class="muted mono" style="font-size:11px">UART1 @ 921,600 baud · IO6 &rarr; GPIO26 (PI_SHUTDOWN) · IO7 &larr; GPIO19 (PI_ALIVE)</div>
      <div class="row" style="margin-top:10px">
        <span class="pill off" id="piState">OFF</span>
        <span class="pill off" id="piAlive">PI_ALIVE: LOW</span>
        <span class="pill off" id="piShut">PI_SHUTDOWN: LOW</span>
        <span class="mono muted" id="piV5" style="font-size:11.5px">+5V_PI: 0.00V</span>
      </div>
      <div class="row">
        <button class="btn pri" id="dbBoot">Boot Pi</button>
        <button class="btn" id="dbPing">Send Ping</button>
        <button class="btn" id="dbShut">Safe Shutdown</button>
        <button class="btn" id="dbCut">Cut +5V_PI</button>
        <button class="btn" id="dbReset">Reset</button>
      </div>
      <div class="term" id="dbLog"></div>
    </section>
  </div>
</div>

<script>
(() => {
  const esc = s => String(s ?? "").replace(/[&<>"']/g, m => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[m]);

  fetch("/api/health").then(r => r.json()).then(d => {
    document.getElementById("healthPill").textContent = `${d.catalog_parts} parts · ${d.chips_wasm} WASM ready`;
  }).catch(() => {
    const p = document.getElementById("healthPill"); p.textContent = "API Error"; p.className = "pill fail";
  });

  // File upload / drag-and-drop
  const dz = document.getElementById("dropZone");
  const fi = document.getElementById("fileInput");
  const res = document.getElementById("upResult");
  dz.onclick = () => fi.click();
  dz.ondragover = e => { e.preventDefault(); dz.classList.add("over"); };
  dz.ondragleave = () => dz.classList.remove("over");
  dz.ondrop = e => { e.preventDefault(); dz.classList.remove("over"); handleFiles(e.dataTransfer.files); };
  fi.onchange = () => handleFiles(fi.files);

  async function handleFiles(fileList) {
    if (!fileList || !fileList.length) return;
    res.style.display = "block";
    res.innerHTML = `<span class="cy">Parsing ${fileList.length} file(s)...</span>`;
    const files = [];
    for (const f of fileList) files.push({ name: f.name, content: await f.text() });
    const r = await fetch("/api/inspect", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ files })
    });
    const d = await r.json();
    if (!r.ok) {
      res.innerHTML = `<span class="er">ERROR: ${esc(d.error || "Inspection failed")}</span>`;
      return;
    }
    const s = d.summary;
    const cls = s.fail > 0 ? "er" : (s.warn > 0 ? "wa" : "ok");
    res.innerHTML = `<div style="margin-bottom:6px"><strong class="${cls}">${esc(d.project)}</strong> · ${s.pass} PASS | ${s.warn} WARN | ${s.fail} FAIL</div>` +
      `<div class="muted" style="font-size:11px;margin-bottom:8px">${d.component_count} components · ${d.net_count} nets · ${d.i2c_count} I2C devices</div>` +
      `<a class="btn pri" href="${esc(d.report_url)}">Open Full Studio Report</a>`;
  }

  // Dual-Brain Console
  function renderDB(st) {
    const pSt = document.getElementById("piState");
    pSt.textContent = st.pi_state;
    pSt.className = "pill " + (st.pi_state === "RUNNING" ? "" : (st.pi_state === "OFF" || st.pi_state === "HALTED" ? "off" : "warn"));
    const pAl = document.getElementById("piAlive");
    pAl.textContent = "PI_ALIVE: " + (st.pi_alive_pin ? "HIGH" : "LOW");
    pAl.className = "pill " + (st.pi_alive_pin ? "" : "off");
    const pSh = document.getElementById("piShut");
    pSh.textContent = "PI_SHUTDOWN: " + (st.pi_shutdown_pin ? "HIGH" : "LOW");
    pSh.className = "pill " + (st.pi_shutdown_pin ? "warn" : "off");
    document.getElementById("piV5").textContent = `+5V_PI: ${Number(st.pi_v5).toFixed(2)}V` + (st.unsafe_cuts ? ` · UNSAFE CUTS: ${st.unsafe_cuts}` : "");
    const logEl = document.getElementById("dbLog");
    logEl.innerHTML = (st.uart_log || []).map(x => {
      const col = x.dir === "WARN" ? "er" : (x.dir === "PI->S3" ? "ok" : (x.dir === "S3->PI" ? "cy" : "muted"));
      return `<div><span class="muted">${esc(x.t)}</span> <strong class="${col}">[${esc(x.dir)}]</strong> ${esc(x.msg)}</div>`;
    }).join("") || `<div class="muted">Pi powered off. Click "Boot Pi" to start dual-brain link.</div>`;
    logEl.scrollTop = logEl.scrollHeight;
  }

  async function dbAction(action, payload={}) {
    const r = await fetch("/api/dual-brain", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action, payload })
    });
    const d = await r.json();
    renderDB(d.state);
  }
  document.getElementById("dbBoot").onclick = () => dbAction("boot");
  document.getElementById("dbPing").onclick = () => dbAction("send", { cmd: "ping" });
  document.getElementById("dbShut").onclick = () => dbAction("shutdown");
  document.getElementById("dbCut").onclick = () => dbAction("power_off");
  document.getElementById("dbReset").onclick = () => dbAction("reset");
  dbAction("status");
})();
</script>
</body>
</html>
"""


class StudioState:
    def __init__(self, catalog_path: Optional[Path] = None, demo_kicad_dir: Optional[Path] = None) -> None:
        self.catalog_path = catalog_path or default_catalog_path()
        self.demo_kicad_dir = demo_kicad_dir or (Path(__file__).resolve().parent.parent / "examples" / "roboesp_s3_v5" / "kicad")
        self.lock = threading.Lock()
        self.reports: "OrderedDict[str, str]" = OrderedDict()
        self.demo_html_cache: Optional[str] = None
        self.dual_brain = DualBrainState()
        self.dual_brain.pi_power_ok = False
        self.dual_brain.pi_v5 = 0.0

    def store_report(self, html_doc: str) -> str:
        rid = uuid.uuid4().hex[:12]
        with self.lock:
            self.reports[rid] = html_doc
            while len(self.reports) > 10:
                self.reports.popitem(last=False)
        return rid

    def get_report(self, rid: str) -> Optional[str]:
        with self.lock:
            return self.reports.get(rid)

    def get_demo_report(self) -> str:
        with self.lock:
            if self.demo_html_cache is not None:
                return self.demo_html_cache
        board = load_kicad_project(self.demo_kicad_dir, catalog_path=self.catalog_path)
        safety = run_safety_lint(board, catalog_path=self.catalog_path)
        velxio = build_velxio_board(board, safety, catalog_path=self.catalog_path)
        wokwi = build_wokwi_diagram(board, catalog_path=self.catalog_path)
        html_doc = build_html_report(board, safety, velxio=velxio, wokwi=wokwi)
        with self.lock:
            self.demo_html_cache = html_doc
        return html_doc


def _chip_inventory() -> list:
    chips_dir = Path(__file__).resolve().parent.parent / "chips"
    items = []
    if chips_dir.is_dir():
        for d in sorted(p for p in chips_dir.iterdir() if p.is_dir() and p.name not in ("common", "tests")):
            c = (d / f"{d.name}.chip.c").is_file()
            j = (d / f"{d.name}.chip.json").is_file()
            w = d / f"{d.name}.chip.wasm"
            if c or j:
                items.append({
                    "name": d.name,
                    "src": c,
                    "manifest": j,
                    "wasm": w.is_file(),
                    "wasm_bytes": w.stat().st_size if w.is_file() else 0,
                })
    return items


def _make_handler(state: StudioState):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:
            return  # keep console clean

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, code: int, obj: object) -> None:
            self._send(code, json.dumps(obj).encode("utf-8"), "application/json; charset=utf-8")

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path == "/" or path == "/index.html":
                self._send(HTTPStatus.OK, _LANDING_HTML.replace("__VER__", __version__).encode("utf-8"), "text/html; charset=utf-8")
                return
            if path.startswith("/static/"):
                static_dir = (Path(__file__).resolve().parent / "static").resolve()
                fname = path[len("/static/"):]
                if "/" in fname or "\\" in fname or ".." in fname or not fname:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "forbidden"})
                    return
                target = (static_dir / fname).resolve()
                if target.parent != static_dir or not target.is_file():
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
                    return
                ctype = {
                    ".js": "application/javascript; charset=utf-8",
                    ".png": "image/png",
                    ".svg": "image/svg+xml",
                    ".css": "text/css; charset=utf-8",
                    ".wasm": "application/wasm",
                }.get(target.suffix.lower(), "application/octet-stream")
                self._send(HTTPStatus.OK, target.read_bytes(), ctype)
                return
            if path == "/api/health":
                chips = _chip_inventory()
                cat = load_catalog(state.catalog_path).get("parts", {})
                self._send_json(HTTPStatus.OK, {
                    "status": "ok",
                    "version": __version__,
                    "catalog_parts": len(cat),
                    "chips_total": len(chips),
                    "chips_wasm": sum(1 for c in chips if c["wasm"]),
                })
                return
            if path == "/api/chips":
                self._send_json(HTTPStatus.OK, {"chips": _chip_inventory()})
                return
            if path == "/api/toolchains":
                self._send_json(HTTPStatus.OK, {
                    "arduino-cli": shutil.which("arduino-cli") is not None,
                    "platformio": shutil.which("pio") is not None,
                    "qemu-xtensa": shutil.which("qemu-system-xtensa") is not None,
                    "docker": shutil.which("docker") is not None,
                })
                return
            if path == "/workbench" or path == "/workbench/":
                html_doc = build_workbench_html(__version__)
                self._send(HTTPStatus.OK, html_doc.encode("utf-8"), "text/html; charset=utf-8")
                return
            if path == "/api/sim":
                self._send_json(HTTPStatus.OK, {"scenarios": run_default_scenarios()})
                return
            if path == "/api/demo/report":
                html_doc = state.get_demo_report()
                self._send(HTTPStatus.OK, html_doc.encode("utf-8"), "text/html; charset=utf-8")
                return
            if path == "/api/demo/vlx":
                board = load_kicad_project(state.demo_kicad_dir, catalog_path=state.catalog_path)
                safety = run_safety_lint(board, catalog_path=state.catalog_path)
                velxio = build_velxio_board(board, safety, catalog_path=state.catalog_path)
                wokwi = build_wokwi_diagram(board, catalog_path=state.catalog_path)
                fw = state.demo_kicad_dir.parent / "firmware" / "main.cpp"
                vlx = build_velxio_vlx(board, safety, wokwi, velxio, firmware_path=fw if fw.is_file() else None)
                body = dump_velxio_vlx(vlx).encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Disposition", f'attachment; filename="{board["project"]}.vlx"')
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if path.startswith("/api/reports/"):
                rid = path[len("/api/reports/"):]
                doc = state.get_report(rid)
                if doc is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "report_not_found"})
                    return
                self._send(HTTPStatus.OK, doc.encode("utf-8"), "text/html; charset=utf-8")
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length > 20 * 1024 * 1024:
                    self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "payload_too_large"})
                    return
                raw = self.rfile.read(length) if length > 0 else b"{}"
                body = json.loads(raw.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_json"})
                return

            if path == "/api/inspect":
                files = body.get("files") or []
                if not isinstance(files, list) or not files:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "No files uploaded"})
                    return
                try:
                    with tempfile.TemporaryDirectory() as tmp:
                        tdir = Path(tmp)
                        for f in files:
                            fname = Path(str(f.get("name", ""))).name
                            if not fname.endswith((".kicad_pcb", ".kicad_sch", ".kicad_pro")):
                                continue
                            (tdir / fname).write_text(str(f.get("content", "")), encoding="utf-8")
                        board = load_kicad_project(tdir, catalog_path=state.catalog_path)
                        safety = run_safety_lint(board, catalog_path=state.catalog_path)
                        velxio = build_velxio_board(board, safety, catalog_path=state.catalog_path)
                        wokwi = build_wokwi_diagram(board, catalog_path=state.catalog_path)
                        html_doc = build_html_report(board, safety, velxio=velxio, wokwi=wokwi)
                        rid = state.store_report(html_doc)
                    self._send_json(HTTPStatus.OK, {
                        "id": rid,
                        "project": board["project"],
                        "component_count": board["component_count"],
                        "net_count": board["net_count"],
                        "i2c_count": len(safety["i2c_devices"]),
                        "summary": safety["summary"],
                        "report_url": f"/api/reports/{rid}",
                    })
                except Exception as exc:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            if path == "/api/dual-brain":
                act = str(body.get("action", "status"))
                payload = body.get("payload") if isinstance(body.get("payload"), dict) else {}
                with state.lock:
                    db = state.dual_brain
                    if act == "boot":
                        db.power_on(5.078)
                        for _ in range(3):
                            db.tick(1.0)
                    elif act == "send":
                        db.send_json(payload)
                    elif act == "shutdown":
                        db.request_shutdown()
                        for _ in range(3):
                            db.tick(1.0)
                    elif act == "power_off":
                        db.power_off(0.0)
                    elif act == "reset":
                        state.dual_brain = DualBrainState()
                        state.dual_brain.pi_power_ok = False
                        state.dual_brain.pi_v5 = 0.0
                        db = state.dual_brain
                    snap = db.to_dict()
                self._send_json(HTTPStatus.OK, {"state": snap})
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

    return Handler


def create_server(
    host: str = "127.0.0.1",
    port: int = 8765,
    catalog_path: Optional[Path] = None,
    demo_kicad_dir: Optional[Path] = None,
) -> Tuple[ThreadingHTTPServer, StudioState]:
    state = StudioState(catalog_path=catalog_path, demo_kicad_dir=demo_kicad_dir)
    srv = ThreadingHTTPServer((host, port), _make_handler(state))
    return srv, state


def serve_forever(host: str = "127.0.0.1", port: int = 8765, catalog_path: Optional[Path] = None) -> int:
    srv, _ = create_server(host=host, port=port, catalog_path=catalog_path)
    print(f"FabZero v{__version__} Studio listening at http://{host}:{port}  (AGPL-3.0, Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down FabZero Studio...")
    finally:
        srv.server_close()
    return 0
