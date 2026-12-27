"""Self-contained, zero-CDN offline HTML Visual Sharpness & CJK Glyph Check Card."""

from __future__ import annotations

import html
from pathlib import Path

from crispdesk import __version__
from crispdesk.models import DisplaySnapshot


def render_preview_html(snapshot: DisplaySnapshot) -> str:
    """Render an offline visual check card to inspect HiDPI DPR, CJK JP-vs-SC glyphs, and hinting."""
    os_name = html.escape(snapshot.os_name)
    desktop = html.escape(f"{snapshot.desktop} ({snapshot.session_type})")
    zh_fam = html.escape(
        snapshot.font_matches["sans-serif:lang=zh-cn"].family
        if "sans-serif:lang=zh-cn" in snapshot.font_matches
        else "unknown"
    )
    en_cjk = html.escape(snapshot.en_locale_cjk_fallback or "none")
    mono_fam = html.escape(
        snapshot.font_matches["monospace"].family if "monospace" in snapshot.font_matches else "unknown"
    )
    csp = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline';"

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="{csp}">
  <title>crispdesk — Visual Sharpness & CJK Glyph Check Card</title>
  <style>
    :root {{
      --bg: #0f172a; --card: #1e293b; --text: #f8fafc; --muted: #94a3b8;
      --border: #334155; --accent: #38bdf8; --ok: #22c55e; --warn: #f59e0b;
    }}
    [data-theme="light"] {{
      --bg: #f8fafc; --card: #ffffff; --text: #0f172a; --muted: #475569;
      --border: #cbd5e1; --accent: #0284c7; --ok: #16a34a; --warn: #d97706;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; padding: 24px; background: var(--bg); color: var(--text);
      font-family: sans-serif; line-height: 1.6;
    }}
    .wrap {{ max-width: 1080px; margin: 0 auto; }}
    header {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 18px; border-bottom: 1px solid var(--border); padding-bottom: 12px; }}
    h1 {{ margin: 0; font-size: 1.35rem; }}
    button {{ background: var(--card); color: var(--text); border: 1px solid var(--border); padding: 6px 12px; border-radius: 6px; cursor: pointer; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin-bottom: 18px; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; margin-bottom: 16px; }}
    .lbl {{ font-size: 0.78rem; color: var(--muted); text-transform: uppercase; }}
    .val {{ font-size: 1.25rem; font-weight: 700; margin-top: 4px; }}
    .glyph-row {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; padding: 8px 0; border-bottom: 1px dashed var(--border); gap: 12px; }}
    .glyph-big {{ font-size: 30px; letter-spacing: 0.14em; }}
    .tag {{ font-size: 0.78rem; color: var(--muted); min-width: 230px; }}
    .ladder p {{ margin: 6px 0; }}
    .mono {{ font-family: monospace; background: rgba(148,163,184,0.12); padding: 10px 12px; border-radius: 6px; overflow-x: auto; }}
    .sharp-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin-top: 8px; }}
    .pat-box {{ border: 1px solid var(--border); border-radius: 6px; padding: 10px; }}
    .pat-h {{ height: 34px; background: repeating-linear-gradient(0deg, var(--text) 0 1px, transparent 1px 2px); }}
    .pat-v {{ height: 34px; background: repeating-linear-gradient(90deg, var(--text) 0 1px, transparent 1px 2px); }}
    .pat-c {{ height: 34px; background-image: linear-gradient(45deg, var(--text) 25%, transparent 25%), linear-gradient(-45deg, var(--text) 25%, transparent 25%), linear-gradient(45deg, transparent 75%, var(--text) 75%), linear-gradient(-45deg, transparent 75%, var(--text) 75%); background-size: 4px 4px; background-position: 0 0, 0 2px, 2px -2px, -2px 0; }}
  </style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>crispdesk v{__version__} — 清晰度与中文字形实景验真卡</h1>
      <div style="color:var(--muted);font-size:0.86rem;">{os_name} · {desktop} · 100% 离线本地渲染（0 联网）</div>
    </div>
    <button id="themeBtn" type="button">切换亮/暗色背景</button>
  </header>

  <div class="grid">
    <div class="card"><div class="lbl">Browser devicePixelRatio</div><div class="val" id="dpr">…</div><div class="lbl" id="dprHint"></div></div>
    <div class="card"><div class="lbl">Viewport / Screen</div><div class="val" id="res">…</div><div class="lbl" id="phys"></div></div>
    <div class="card"><div class="lbl">CJK (zh-cn) / EN Fallback</div><div class="val" style="font-size:1rem;">{zh_fam}</div><div class="lbl">EN-locale CJK: {en_cjk}</div></div>
    <div class="card"><div class="lbl">Default Monospace</div><div class="val" style="font-size:1rem;">{mono_fam}</div><div class="lbl">fc-match monospace</div></div>
  </div>

  <div class="card">
    <h2 style="margin-top:0;font-size:1.08rem;">1. 中日异体字劫持自检（观察「直 / 骨 / 复 / 关 / 门 / 户 / 刃 / 误」）</h2>
    <p style="color:var(--muted);font-size:0.88rem;margin-top:0;">
      若未配好简体优先 Fontconfig，下面第一行（无 <code>lang="zh-CN"</code> 标注）常会把「直」下方横折画成日文竖折、「骨」上方开口朝右、「门」与简体不同。修复并重启浏览器后，前两行应完全一致且笔画均匀。
    </p>
    <div class="glyph-row">
      <span class="tag">无 lang 属性 <code>sans-serif</code>（高危）</span>
      <span class="glyph-big" lang="en" style="font-family:sans-serif;">直 骨 复 关 门 户 刃 误 读 房</span>
    </div>
    <div class="glyph-row">
      <span class="tag">显式 <code>lang="zh-CN"</code> <code>sans-serif</code></span>
      <span class="glyph-big" lang="zh-CN" style="font-family:sans-serif;">直 骨 复 关 门 户 刃 误 读 房</span>
    </div>
    <div class="glyph-row">
      <span class="tag">网页/文档常用 <code>Microsoft YaHei</code></span>
      <span class="glyph-big" style="font-family:'Microsoft YaHei', sans-serif;">直 骨 复 关 门 户 刃 误 微软雅黑测试</span>
    </div>
    <div class="glyph-row">
      <span class="tag">macOS 常用 <code>PingFang SC</code></span>
      <span class="glyph-big" style="font-family:'PingFang SC', sans-serif;">直 骨 复 关 门 户 刃 误 苹方字体测试</span>
    </div>
    <div class="glyph-row" style="border-bottom:none;">
      <span class="tag">文档衬线 <code>SimSun / serif</code></span>
      <span class="glyph-big" style="font-family:'SimSun', serif;">直 骨 复 关 门 户 刃 误 宋体渲染测试</span>
    </div>
  </div>

  <div class="card ladder">
    <h2 style="margin-top:0;font-size:1.08rem;">2. 小字号锐利度与点阵锯齿检测（11px – 18px）</h2>
    <p style="font-size:11px;">[11px] 清晰度测试：快速棕色狐狸跳过懒狗 The quick brown fox jumps over the lazy dog 0123456789</p>
    <p style="font-size:12px;">[12px] 清晰度测试：如果开启了 embeddedbitmap，12px–14px 中文会出现锯齿像素点阵 0123456789</p>
    <p style="font-size:14px;">[14px] 清晰度测试：分数缩放（125%/150%/175%）若误走 XWayland 会像 720p 视频一样发糊</p>
    <p style="font-size:16px;">[16px] 清晰度测试：原生 Wayland + hintslight 下中英文混排笔画均匀、边缘无彩边</p>
    <p style="font-size:18px;font-weight:600;">[18px Bold] 清晰度测试：标题字重平滑清晰 — Crisp Linux Desktop Typography</p>
  </div>

  <div class="card">
    <h2 style="margin-top:0;font-size:1.08rem;">3. 代码等宽字体与中英混排对齐（<code>monospace</code>）</h2>
    <pre class="mono">def crisp_check(scale: float = 1.5) -&gt; str:
    # 中英文混排注释对齐：0O1lI != &gt;= == -&gt; 简体中文显示测试
    return f"scale={{scale:.2f}}x | devicePixelRatio OK"</pre>
  </div>

  <div class="card">
    <h2 style="margin-top:0;font-size:1.08rem;">4. 1px 像素锐利度与分数缩放拉伸检测（肉眼一眼辨真假原生缩放）</h2>
    <p style="color:var(--muted);font-size:0.86rem;margin-top:0;">
      若浏览器正处于 XWayland 拉伸缩放状态，下面三组 1px 细线与棋盘格会出现明显粗细不均、摩尔纹发灰或边缘虚影；原生 Wayland / 整数 HiDPI 下应条理分明。
    </p>
    <div class="sharp-grid">
      <div class="pat-box"><div class="lbl" style="margin-bottom:6px;">1px 水平细线</div><div class="pat-h"></div></div>
      <div class="pat-box"><div class="lbl" style="margin-bottom:6px;">1px 垂直细线</div><div class="pat-v"></div></div>
      <div class="pat-box"><div class="lbl" style="margin-bottom:6px;">2px 棋盘格</div><div class="pat-c"></div></div>
    </div>
  </div>
</div>
<script>
  const dpr = window.devicePixelRatio || 1;
  document.getElementById('dpr').textContent = dpr.toFixed(2) + 'x';
  const isFrac = Math.abs(dpr - Math.round(dpr)) > 0.01;
  document.getElementById('dprHint').textContent = isFrac
    ? '检测到分数缩放（请确保浏览器走原生 Wayland）'
    : (dpr > 1 ? '整数倍高分屏缩放（HiDPI）' : '标准 1x 屏幕（1080p 可考虑 rgba 抗锯齿）');
  document.getElementById('res').textContent = window.innerWidth + ' × ' + window.innerHeight;
  document.getElementById('phys').textContent = '物理等效: ' + Math.round(window.innerWidth * dpr) + ' × ' + Math.round(window.innerHeight * dpr);
  document.getElementById('themeBtn').addEventListener('click', () => {{
    const cur = document.documentElement.getAttribute('data-theme');
    document.documentElement.setAttribute('data-theme', cur === 'light' ? '' : 'light');
  }});
</script>
</body>
</html>
"""


def write_preview_html(snapshot: DisplaySnapshot, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(render_preview_html(snapshot), encoding="utf-8")
    return output_path
