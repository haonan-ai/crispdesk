"""Zero-dependency, strict-CSP local Web UI for crispdesk (`crispdesk ui`)."""

from __future__ import annotations

import html
import json
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from crispdesk import __version__
from crispdesk.backup import list_snapshots
from crispdesk.calc import calculate_hidpi
from crispdesk.doctor import run_diagnostics
from crispdesk.fixer import plan_fixes, render_fix_plan
from crispdesk.probe import DisplayProbe

CSP_META = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'none'"
)
CSP_HEADER = CSP_META + "; frame-ancestors 'none'"


def _safe_json(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return (
        raw.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def render_webui_html(*, lang: str = "en") -> str:
    boot = _safe_json({"version": __version__, "lang": lang})
    title = html.escape(f"crispdesk v{__version__} — Linux HiDPI & CJK Font Workbench")
    return f"""<!DOCTYPE html>
<html lang="{'zh-CN' if lang == 'zh' else 'en'}">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta http-equiv="Content-Security-Policy" content="{CSP_META}" />
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%230f172a'/%3E%3Ctext x='6' y='23' font-size='18' font-family='sans-serif' fill='%2338bdf8'%3E锐%3C/text%3E%3C/svg%3E" />
<title>{title}</title>
<style>
:root {{ --bg:#0b1120; --panel:#111a2e; --panel2:#19253d; --bd:#263450; --fg:#e2e8f0; --muted:#94a3b8; --acc:#38bdf8; --ok:#22c55e; --warn:#f59e0b; --err:#ef4444; }}
body.light {{ --bg:#f8fafc; --panel:#ffffff; --panel2:#f1f5f9; --bd:#cbd5e1; --fg:#0f172a; --muted:#475569; --acc:#0284c7; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; font-family:system-ui,-apple-system,"Noto Sans CJK SC","Source Han Sans SC",sans-serif; background:var(--bg); color:var(--fg); font-size:14px; line-height:1.55; }}
header {{ display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:10px; padding:12px 18px; background:var(--panel); border-bottom:1px solid var(--bd); }}
.brand {{ font-weight:800; font-size:16px; display:flex; align-items:center; gap:8px; }}
.pill {{ font-size:11px; padding:2px 8px; border-radius:999px; background:var(--panel2); color:var(--acc); border:1px solid var(--bd); }}
.tabs {{ display:flex; gap:6px; flex-wrap:wrap; }}
button, input, select {{ background:var(--panel2); color:var(--fg); border:1px solid var(--bd); border-radius:7px; padding:6px 10px; font-size:13px; }}
button {{ cursor:pointer; }}
button.active {{ border-color:var(--acc); color:var(--acc); font-weight:700; }}
.wrap {{ max-width:1040px; margin:0 auto; padding:18px; }}
.card {{ background:var(--panel); border:1px solid var(--bd); border-radius:10px; padding:14px 16px; margin-bottom:12px; }}
.meta-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(210px,1fr)); gap:8px 14px; font-size:13px; }}
.finding {{ border-left:4px solid var(--acc); }}
.finding.ERROR {{ border-left-color:var(--err); }}
.finding.WARN {{ border-left-color:var(--warn); }}
.finding.OK {{ border-left-color:var(--ok); }}
.badge {{ display:inline-block; font-size:11px; font-weight:700; padding:1px 7px; border-radius:999px; color:#fff; background:var(--acc); margin-right:6px; }}
.badge.ERROR {{ background:var(--err); }} .badge.WARN {{ background:var(--warn); }} .badge.OK {{ background:var(--ok); }}
.grid-hairline {{ height:48px; border-radius:6px; border:1px solid var(--bd); background-image:repeating-linear-gradient(90deg, var(--fg) 0, var(--fg) 1px, transparent 1px, transparent 2px); }}
.grid-check {{ height:48px; border-radius:6px; border:1px solid var(--bd); background-size:4px 4px; background-image:conic-gradient(var(--fg) 90deg, transparent 90deg 180deg, var(--fg) 180deg 270deg, transparent 270deg); }}
.cjk-big {{ font-size:34px; letter-spacing:8px; margin:8px 0; }}
table {{ width:100%; border-collapse:collapse; font-size:13px; }}
th, td {{ border:1px solid var(--bd); padding:7px 9px; text-align:left; font-family:ui-monospace,monospace; }}
th {{ background:var(--panel2); }}
tr.rec td {{ background:rgba(34,197,94,0.14); font-weight:700; }}
pre {{ background:#060a14; color:#cbd5e1; padding:12px; border-radius:8px; overflow:auto; max-height:480px; font-size:12px; border:1px solid var(--bd); }}
.row {{ display:flex; flex-wrap:wrap; gap:10px; align-items:center; margin-bottom:12px; }}
</style>
</head>
<body>
<header>
  <div class="brand"><span>crispdesk</span><span class="pill" id="verPill">v{html.escape(__version__)}</span></div>
  <div class="tabs">
    <button class="tab-btn active" data-tab="doctor">Doctor</button>
    <button class="tab-btn" data-tab="visual">Visual Test</button>
    <button class="tab-btn" data-tab="calc">PPI Calc</button>
    <button class="tab-btn" data-tab="fix">Fix Preview &amp; Backups</button>
  </div>
  <div style="display:flex;gap:6px">
    <select id="langSel"><option value="en">EN</option><option value="zh">中文</option></select>
    <button id="themeBtn">Theme</button>
  </div>
</header>
<div class="wrap" id="app">Loading...</div>
<script id="crispdesk-boot" type="application/json">{boot}</script>
<script>
(() => {{
  "use strict";
  const BOOT = JSON.parse(document.getElementById("crispdesk-boot").textContent);
  const state = {{ tab: "doctor", lang: BOOT.lang || "en", doctor: null, calc: null, plan: null, backups: null, res: "3840x2160", inches: "27", de: "gnome" }};
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}})[c]);
  $("langSel").value = state.lang;

  async function api(url) {{
    const r = await fetch(url);
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.json();
  }}

  async function loadTab() {{
    if (state.tab === "doctor") {{
      state.doctor = await api(`/api/doctor?lang=${{encodeURIComponent(state.lang)}}`);
    }} else if (state.tab === "calc") {{
      const q = new URLSearchParams({{ res: state.res, inches: state.inches, de: state.de }});
      state.calc = await api(`/api/calc?${{q}}`);
    }} else if (state.tab === "fix") {{
      const [p, b] = await Promise.all([api(`/api/plan?lang=${{encodeURIComponent(state.lang)}}`), api("/api/backups")]);
      state.plan = p; state.backups = b;
    }}
    render();
  }}

  function renderDoctor() {{
    const d = state.doctor;
    if (!d) return `<div class="card">Loading diagnostics...</div>`;
    const s = d.system || {{}};
    const mons = (s.monitors || []).map((m) => `${{m.connector}} ${{m.width}}x${{m.height}}@${{m.scale}}x`).join(", ") || "(headless / not detected)";
    const zh = (s.font_matches || {{}})["sans-serif:lang=zh-cn"]?.family || "unknown";
    const mono = (s.font_matches || {{}})["monospace"]?.family || "unknown";
    const emoji = (s.font_matches || {{}})["emoji"]?.family || "unknown";
    const cards = (d.findings || []).map((f) => `
      <div class="card finding ${{esc(f.severity)}}">
        <div><span class="badge ${{esc(f.severity)}}">${{esc(f.severity)}}</span><code>${{esc(f.code)}}</code> <strong>${{esc(f.title)}}</strong></div>
        <p style="margin:6px 0;color:var(--muted)">${{esc(f.detail)}}</p>
        ${{f.suggestion ? `<div><strong>Fix:</strong> ${{esc(f.suggestion)}}</div>` : ""}}
      </div>`).join("");
    return `
      <div class="card meta-grid">
        <div><strong>OS:</strong> ${{esc(s.os_name)}} (${{esc(s.pkg_manager)}})</div>
        <div><strong>Desktop:</strong> ${{esc(s.desktop)}} (${{esc(s.session_type)}})</div>
        <div><strong>Monitors:</strong> ${{esc(mons)}}</div>
        <div><strong>CJK:</strong> ${{esc(zh)}} · <strong>Mono:</strong> ${{esc(mono)}} · <strong>Emoji:</strong> ${{esc(emoji)}}</div>
      </div>
      ${{cards}}`;
  }}

  function renderVisual() {{
    return `
      <div class="card">
        <h3 style="margin-top:0">1px Hairline &amp; Fractional Scaling Stress Test</h3>
        <p style="color:var(--muted)">If vertical stripes shimmer or show uneven gray bands, your browser or XWayland layer is using blurry fractional scaling (devicePixelRatio = <code>${{window.devicePixelRatio}}</code>).</p>
        <div class="grid-hairline" title="1px vertical lines"></div>
        <div style="height:10px"></div>
        <div class="grid-check" title="2px checkerboard"></div>
      </div>
      <div class="card">
        <h3 style="margin-top:0">CJK Simplified Chinese vs Japanese Glyph Hijack Check</h3>
        <p style="color:var(--muted)">Inspect the strokes of these classic JP-vs-SC variant characters (<code>直 骨 海 草 复 门 关 器 令 误</code>). Under Simplified Chinese (SC), <code>直</code> has a full bottom horizontal bar and <code>骨</code> opens right.</p>
        <div class="cjk-big" lang="zh-CN">直 骨 海 草 复 门 关 器 令 误</div>
        <div style="font-size:13px;font-family:ui-monospace,monospace">Monospace 13px: 0O1lI | 中文等宽对齐测试 | -&gt; != === &lt;= &gt;=</div>
        <div style="font-size:20px;margin-top:8px">Emoji check: 🚀 🐧 🔧 ✅ ⚠️ ❌ ⚡ 🎨</div>
      </div>`;
  }}

  function renderCalc() {{
    const c = state.calc;
    const rows = (c?.options || []).map((o) => `
      <tr class="${{o.recommended ? "rec" : ""}}">
        <td>${{Math.round(o.scale * 100)}}%</td>
        <td>${{o.logical_width}}x${{o.logical_height}}</td>
        <td>${{o.effective_ppi}}</td>
        <td>${{o.is_fractional ? "fractional" : "integer"}}</td>
        <td>${{o.recommended ? "★ RECOMMENDED" : ""}}</td>
      </tr>`).join("");
    const tips = ((state.lang === "zh" ? c?.tips_zh : c?.tips_en) || []).map((t) => `<li>${{esc(t)}}</li>`).join("");
    return `
      <div class="card">
        <div class="row">
          <label>Resolution <input id="resIn" value="${{esc(state.res)}}" style="width:120px" /></label>
          <label>Inches <input id="inIn" value="${{esc(state.inches)}}" style="width:70px" /></label>
          <label>DE <select id="deIn">${{["gnome","kde","hyprland","sway","x11"].map((d) => `<option value="${{d}}" ${{d===state.de?"selected":""}}>${{d}}</option>`).join("")}}</select></label>
          <button id="calcGoBtn">Calculate</button>
          <button class="preset-btn" data-res="3840x2160" data-in="27">27" 4K</button>
          <button class="preset-btn" data-res="2880x1800" data-in="14">14" 2.8K</button>
          <button class="preset-btn" data-res="2560x1440" data-in="27">27" 2K</button>
        </div>
        ${{c && !c.error ? `<p><strong>Physical PPI:</strong> <code>${{c.physical_ppi}}</code> · <strong>Recommended:</strong> <code>${{Math.round(c.recommended_scale*100)}}%</code></p>
        <table><thead><tr><th>Scale</th><th>Logical Res</th><th>Eff. PPI</th><th>Type</th><th>Note</th></tr></thead><tbody>${{rows}}</tbody></table>
        <ul>${{tips}}</ul>` : `<p style="color:var(--err)">${{esc(c?.error || "")}}</p>`}}
      </div>`;
  }}

  function renderFix() {{
    const p = state.plan || {{}};
    const b = state.backups?.snapshots || [];
    const snapRows = b.map((s) => `<tr><td><code>${{esc(s.snapshot_id)}}</code></td><td>${{esc(s.created_at)}}</td><td>${{s.file_count}}</td><td>${{s.gsettings_count}}</td></tr>`).join("");
    return `
      <div class="card">
        <h3 style="margin-top:0">Read-Only Dry-Run Fix Preview</h3>
        <p style="color:var(--muted)">Previewing exact diffs planned by <code>crispdesk fix --dry-run</code> (zero files modified from this view).</p>
        <pre>${{esc(p.preview || "No changes needed.")}}</pre>
      </div>
      <div class="card">
        <h3 style="margin-top:0">SHA-256 Backup Snapshots (${{b.length}})</h3>
        <table><thead><tr><th>Snapshot ID</th><th>Created</th><th>Files</th><th>gsettings</th></tr></thead>
        <tbody>${{snapRows || '<tr><td colspan="4" style="color:var(--muted)">No snapshots yet.</td></tr>'}}</tbody></table>
      </div>`;
  }}

  function render() {{
    const root = $("app");
    if (state.tab === "doctor") root.innerHTML = renderDoctor();
    else if (state.tab === "visual") root.innerHTML = renderVisual();
    else if (state.tab === "calc") {{
      root.innerHTML = renderCalc();
      const go = $("calcGoBtn");
      if (go) go.addEventListener("click", () => {{ state.res = $("resIn").value; state.inches = $("inIn").value; state.de = $("deIn").value; loadTab(); }});
      root.querySelectorAll(".preset-btn").forEach((btn) => btn.addEventListener("click", () => {{
        state.res = btn.dataset.res; state.inches = btn.dataset.in; loadTab();
      }}));
    }} else if (state.tab === "fix") root.innerHTML = renderFix();
  }}

  document.querySelectorAll(".tab-btn").forEach((b) => b.addEventListener("click", () => {{
    document.querySelectorAll(".tab-btn").forEach((x) => x.classList.remove("active"));
    b.classList.add("active");
    state.tab = b.dataset.tab;
    loadTab();
  }}));
  $("langSel").addEventListener("change", (e) => {{ state.lang = e.target.value; loadTab(); }});
  $("themeBtn").addEventListener("click", () => document.body.classList.toggle("light"));
  loadTab();
}})();
</script>
</body>
</html>
"""


def create_server(
    *,
    host: str = "127.0.0.1",
    port: int = 0,
    lang: str = "en",
    probe_factory: Any = DisplayProbe,
) -> ThreadingHTTPServer:
    """Create a loopback-only strict-CSP HTTP server for `crispdesk ui`."""

    class CrispDeskHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send(self, body: bytes, *, content_type: str, status: int = HTTPStatus.OK) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", CSP_HEADER)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, obj: Any, *, status: int = HTTPStatus.OK) -> None:
            self._send(json.dumps(obj, ensure_ascii=False).encode("utf-8"), content_type="application/json; charset=utf-8", status=status)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)
            req_lang = qs.get("lang", [lang])[0]
            if req_lang not in {"en", "zh"}:
                req_lang = lang

            if path in {"/", "/index.html"}:
                self._send(render_webui_html(lang=req_lang).encode("utf-8"), content_type="text/html; charset=utf-8")
                return
            if path == "/favicon.ico":
                self._send(b"", content_type="image/x-icon", status=HTTPStatus.NO_CONTENT)
                return
            if path == "/api/doctor":
                snap = probe_factory().collect()
                findings = run_diagnostics(snap)
                self._send_json(
                    {
                        "version": __version__,
                        "system": snap.to_dict(),
                        "findings": [f.to_dict(lang=req_lang) for f in findings],
                    }
                )
                return
            if path == "/api/calc":
                res_s = qs.get("res", ["3840x2160"])[0]
                in_s = qs.get("inches", ["27"])[0]
                de_s = qs.get("de", ["gnome"])[0]
                try:
                    calc_res = calculate_hidpi(res_s, float(in_s), de=de_s)
                    self._send_json(calc_res.to_dict())
                except ValueError as exc:
                    self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            if path == "/api/plan":
                profile = qs.get("profile", ["auto"])[0]
                if profile not in {"auto", "hidpi", "1080p"}:
                    profile = "auto"
                snap = probe_factory().collect()
                f_actions, c_actions = plan_fixes(snap, profile=profile)
                self._send_json(
                    {
                        "file_count": len(f_actions),
                        "cmd_count": len(c_actions),
                        "preview": render_fix_plan(f_actions, c_actions, lang=req_lang, show_diff=True),
                    }
                )
                return
            if path == "/api/backups":
                self._send_json({"snapshots": list_snapshots()})
                return
            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)

    srv = ThreadingHTTPServer((host, port), CrispDeskHandler)
    srv.daemon_threads = True
    return srv
