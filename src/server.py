from __future__ import annotations

import json
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

from .backup_runner import run_backup, sha256_file

STUDIO_HTML = """<!doctype html>
<html lang="pt-BR" data-theme="dark">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Atomic SQLite Backup Orchestrator — Hot WAL Snapshot Console</title>
  <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Plus+Jakarta+Sans:wght@400;600;700;800&display=swap" rel="stylesheet" />
  <style>
    :root, [data-theme="dark"] {
      --bg: #050a0f; --surface: #0b1219; --surface-2: #111b24; --surface-hover: #172430;
      --text: #f0f7fc; --muted: #9ab3c8; --accent: #d4f1ff; --accent-ink: #050a0f;
      --accent-soft: rgba(212, 241, 255, 0.11); --accent-border: rgba(212, 241, 255, 0.34);
      --border: rgba(212, 241, 255, 0.14);
      --ok-bg: rgba(52, 211, 153, 0.15); --ok-text: #6ee7b7;
    }
    [data-theme="light"] {
      --bg: #f0f7fc; --surface: #ffffff; --surface-2: #e3eef6; --surface-hover: #d5e5f1;
      --text: #050a0f; --muted: #395064; --accent: #050a0f; --accent-ink: #f0f7fc;
      --accent-soft: rgba(5, 10, 15, 0.08); --accent-border: rgba(5, 10, 15, 0.3);
      --border: rgba(5, 10, 15, 0.14);
      --ok-bg: #ecfdf5; --ok-text: #047857;
    }
    * { box-sizing: border-box; }
    body { margin: 0; font-family: "Plus Jakarta Sans", system-ui, sans-serif; background: var(--bg); color: var(--text); min-height: 100vh; }
    .shell-header {
      padding: 18px max(24px, calc((100% - 1180px) / 2)); border-bottom: 1px solid var(--border);
      background: var(--surface); display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 1rem;
    }
    .brand { display: flex; align-items: center; gap: 0.85rem; }
    .logo { width: 38px; height: 38px; border-radius: 10px; background: var(--accent); color: var(--accent-ink); display: grid; place-items: center; font-weight: 900; font-size: 0.84rem; }
    .brand-title { font-weight: 800; font-size: 1.08rem; }
    .brand-sub { font-size: 0.78rem; color: var(--muted); }
    .btn {
      display: inline-flex; align-items: center; justify-content: center; gap: 0.4rem;
      padding: 0.54rem 0.96rem; border-radius: 9px; border: 1px solid var(--border);
      background: var(--surface-2); color: var(--text); font: inherit; font-size: 0.82rem; font-weight: 700; cursor: pointer; text-decoration: none;
    }
    .btn:hover { background: var(--surface-hover); border-color: var(--accent-border); }
    .btn-primary { background: var(--accent); color: var(--accent-ink); border-color: var(--accent); }
    .shell-body { width: min(1180px, calc(100% - 48px)); margin: 0 auto; padding: 26px 0 44px; }
    .kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 0.9rem; margin-bottom: 22px; }
    .kpi { background: var(--surface-2); border: 1px solid var(--border); border-left: 4px solid var(--accent); border-radius: 12px; padding: 0.95rem 1.1rem; }
    .kpi-label { font-size: 0.72rem; color: var(--muted); font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; }
    .kpi-val { font-size: 1.65rem; font-weight: 800; color: var(--accent); margin-top: 0.2rem; }
    .card { background: var(--surface-2); border: 1px solid var(--border); border-radius: 14px; padding: 1.25rem; }
    .toolbar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 1rem; margin-bottom: 1rem; }
    table { width: 100%; border-collapse: collapse; font-size: 0.84rem; }
    th, td { text-align: left; padding: 0.8rem 0.65rem; border-bottom: 1px solid var(--border); }
    th { font-size: 0.71rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.06em; }
    .mono { font-family: "JetBrains Mono", monospace; font-size: 0.76rem; color: var(--muted); }
    .badge { display: inline-block; font-family: "JetBrains Mono", monospace; font-size: 0.7rem; font-weight: 700; padding: 0.22rem 0.6rem; border-radius: 999px; background: var(--ok-bg); color: var(--ok-text); }
    select { padding: 0.5rem 0.75rem; border-radius: 8px; border: 1px solid var(--border); background: var(--bg); color: var(--text); font: inherit; font-weight: 700; }
    .toast { position: fixed; right: 24px; bottom: 24px; padding: 0.72rem 1.1rem; border-radius: 10px; background: var(--accent); color: var(--accent-ink); font-weight: 700; font-size: 0.83rem; opacity: 0; pointer-events: none; transition: opacity 0.2s; }
    .toast.show { opacity: 1; }
    @media (max-width: 900px) { .kpi-grid { grid-template-columns: repeat(2, 1fr); } }
  </style>
</head>
<body>
  <header class="shell-header">
    <div class="brand">
      <span class="logo">WAL</span>
      <div>
        <div class="brand-title">Atomic SQLite Backup Orchestrator</div>
        <div class="brand-sub">Hot Snapshot via sqlite3.backup() · Pacotes .tar.gz · Manifesto SHA-256 · Retenção</div>
      </div>
    </div>
    <div style="display:flex;gap:0.55rem;align-items:center">
      <button id="runBtn" type="button" class="btn btn-primary">⚡ Gerar Snapshot Atômico Agora</button>
      <button id="themeToggle" type="button" class="btn" style="border-radius:999px">
        <span id="themeIcon">☀</span> <span id="themeLabel">Modo Claro</span>
      </button>
    </div>
  </header>

  <main class="shell-body">
    <section class="kpi-grid">
      <div class="kpi"><div class="kpi-label">Snapshots Retidos</div><div class="kpi-val" id="kActive">--</div></div>
      <div class="kpi"><div class="kpi-label">Política keep_last</div><div class="kpi-val" id="kKeep">--</div></div>
      <div class="kpi"><div class="kpi-label">Arquivos Expurgados</div><div class="kpi-val" id="kPruned">--</div></div>
      <div class="kpi"><div class="kpi-label">Integridade SHA-256</div><div class="kpi-val" id="kIntact">--</div></div>
    </section>

    <section class="card">
      <div class="toolbar">
        <div>
          <h2 style="margin:0;font-size:1.05rem">Cofre de Snapshots Consistentes (.tar.gz + .sha256)</h2>
          <p style="margin:3px 0 0;font-size:0.82rem;color:var(--muted)">Cada execução copia bancos SQLite em modo WAL sem bloqueio de escrita e aplica rotação automática.</p>
        </div>
        <div style="display:flex;align-items:center;gap:0.55rem">
          <label class="mono">Manter últimos:</label>
          <select id="keepSelect"><option value="3">3 backups</option><option value="5" selected>5 backups</option><option value="7">7 backups</option></select>
        </div>
      </div>
      <div style="overflow-x:auto">
        <table>
          <thead><tr><th>Arquivo .tar.gz</th><th>Tamanho</th><th>Checksum SHA-256 Registrado</th><th>Verificação</th></tr></thead>
          <tbody id="archBody"></tbody>
        </table>
      </div>
    </section>
  </main>

  <div id="toast" class="toast"></div>

  <script>
    const root = document.documentElement;
    function applyTheme(t) {
      root.setAttribute("data-theme", t);
      localStorage.setItem("bkp-theme", t);
      document.getElementById("themeIcon").textContent = t === "light" ? "☾" : "☀";
      document.getElementById("themeLabel").textContent = t === "light" ? "Modo Escuro" : "Modo Claro";
    }
    applyTheme(localStorage.getItem("bkp-theme") || "dark");
    document.getElementById("themeToggle").addEventListener("click", () => {
      applyTheme(root.getAttribute("data-theme") === "dark" ? "light" : "dark");
    });

    function toast(m) {
      const el = document.getElementById("toast");
      el.textContent = m; el.classList.add("show");
      setTimeout(() => el.classList.remove("show"), 2500);
    }

    async function loadState() {
      const s = await (await fetch("/api/backups")).json();
      document.getElementById("kActive").textContent = s.archives.length;
      document.getElementById("kKeep").textContent = document.getElementById("keepSelect").value;
      document.getElementById("kPruned").textContent = s.total_pruned;
      document.getElementById("kIntact").textContent = s.archives.every(a => a.intact) ? "100% OK" : "ALERTA";

      const tbody = document.getElementById("archBody");
      tbody.innerHTML = "";
      s.archives.forEach(a => {
        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td><strong>${a.name}</strong><br/><span class="mono">${a.mtime}</span></td>
          <td class="mono">${a.size_kb} KB</td>
          <td class="mono">${a.sha256.slice(0, 28)}...</td>
          <td><span class="badge">${a.intact ? "✓ SHA-256 ÍNTEGRO" : "✕ CORROMPIDO"}</span></td>
        `;
        tbody.appendChild(tr);
      });
    }

    document.getElementById("runBtn").addEventListener("click", async () => {
      const keep = Number(document.getElementById("keepSelect").value);
      const r = await (await fetch("/api/backups/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ keep_last: keep }),
      })).json();
      toast(`Snapshot criado! Expurgados pela retenção: ${r.pruned_count}`);
      loadState();
    });

    document.getElementById("keepSelect").addEventListener("change", loadState);
    loadState();
  </script>
</body>
</html>
"""


def run_studio(port: int = 8025, host: str = "127.0.0.1") -> None:
    ws = Path("demo_workspace")
    bkp_dir = Path("backups")
    ws.mkdir(exist_ok=True)
    db = ws / "crm_production_demo.db"
    conn = sqlite3.connect(db)
    try:
        with conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("CREATE TABLE IF NOT EXISTS deals (id INTEGER PRIMARY KEY, title TEXT)")
            conn.execute("INSERT INTO deals (title) VALUES ('Contrato Enterprise Demo')")
    finally:
        conn.close()

    cfg = ws / "pipeline_settings.json"
    cfg.write_text('{"wal_mode": true, "encryption": "sha256-manifest"}\n', encoding="utf-8")

    state = {"total_pruned": 0, "seq": 1}
    if not list(bkp_dir.glob("backup_server_*.tar.gz")):
        for tag in ("20261124_030000", "20261125_030000", "20261126_030000"):
            run_backup([db], [cfg], backup_dir=bkp_dir, keep_last=5, timestamp_tag=tag)
            time.sleep(0.02)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:
            pass

        def _json(self, obj: Any) -> None:
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            if self.path == "/api/backups":
                files = sorted(bkp_dir.glob("backup_server_*.tar.gz"), key=lambda p: p.stat().st_mtime, reverse=True)
                archives = []
                for f in files:
                    sha_path = f.with_suffix(f.suffix + ".sha256")
                    rec = sha_path.read_text(encoding="utf-8").split()[0] if sha_path.exists() else ""
                    comp = sha256_file(f)
                    archives.append(
                        {
                            "name": f.name,
                            "size_kb": round(f.stat().st_size / 1024, 2),
                            "mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(f.stat().st_mtime)),
                            "sha256": rec or comp,
                            "intact": bool(rec and rec == comp),
                        }
                    )
                self._json({"archives": archives, "total_pruned": state["total_pruned"]})
                return
            raw = STUDIO_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self) -> None:
            if self.path == "/api/backups/run":
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
                keep_last = int(body.get("keep_last", 5))
                tag = f"{time.strftime('%Y%m%d_%H%M%S')}_{state['seq']:02d}"
                state["seq"] += 1
                art = run_backup([db], [cfg], backup_dir=bkp_dir, keep_last=keep_last, timestamp_tag=tag)
                state["total_pruned"] += art.pruned_count
                self._json({"archive": art.archive_path.name, "sha256": art.sha256, "pruned_count": art.pruned_count})
                return
            self.send_error(404)

    httpd = HTTPServer((host, port), Handler)
    print(f"Atomic Backup Orchestrator Console em http://{host}:{port}")
    httpd.serve_forever()
