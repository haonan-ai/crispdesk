"""Physical PPI and optimal Linux HiDPI scaling calculator (`crispdesk calc`)."""

from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass
from typing import Any

_RES_RE = re.compile(r"^\s*(\d{3,5})\s*[xX×]\s*(\d{3,5})\s*$")
CANDIDATE_SCALES: tuple[float, ...] = (1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5)
TARGET_LOGICAL_PPI = 110.0


@dataclass(frozen=True)
class ScaleOption:
    scale: float
    logical_width: int
    logical_height: int
    effective_ppi: float
    is_fractional: bool
    recommended: bool = False


@dataclass(frozen=True)
class CalcResult:
    width: int
    height: int
    inches: float
    physical_ppi: float
    recommended_scale: float
    is_fractional: bool
    integer_alternative_text_scale: float | None
    options: tuple[ScaleOption, ...]
    de: str
    tips_en: tuple[str, ...]
    tips_zh: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "width": self.width,
            "height": self.height,
            "inches": self.inches,
            "physical_ppi": round(self.physical_ppi, 1),
            "recommended_scale": self.recommended_scale,
            "is_fractional": self.is_fractional,
            "integer_alternative_text_scale": self.integer_alternative_text_scale,
            "de": self.de,
            "options": [asdict(o) for o in self.options],
            "tips_en": list(self.tips_en),
            "tips_zh": list(self.tips_zh),
        }


def parse_resolution(spec: str) -> tuple[int, int]:
    m = _RES_RE.match(spec or "")
    if not m:
        raise ValueError(f"Invalid resolution '{spec}'. Expected WIDTHxHEIGHT (e.g. 3840x2160 or 2880x1800).")
    w, h = int(m.group(1)), int(m.group(2))
    if w < 640 or h < 480 or w > 16384 or h > 16384:
        raise ValueError(f"Resolution {w}x{h} is out of sensible display bounds.")
    return w, h


def calculate_hidpi(resolution: str, inches: float, *, de: str = "gnome") -> CalcResult:
    w, h = parse_resolution(resolution)
    if inches <= 4.0 or inches > 120.0:
        raise ValueError(f"Diagonal size {inches}\" is out of sensible monitor bounds (4–120 inches).")
    ppi = math.hypot(w, h) / inches

    # Pick scale closest to ~110 effective logical PPI, with slight preference for crisp integer scales (1.0 / 2.0)
    best_scale = 1.0
    best_score = float("inf")
    for sc in CANDIDATE_SCALES:
        eff = ppi / sc
        is_frac = abs(sc - round(sc)) > 0.01
        penalty = 15.0 if is_frac else 0.0
        score = abs(eff - TARGET_LOGICAL_PPI) + penalty
        if score < best_score:
            best_score = score
            best_scale = sc

    is_frac_best = abs(best_scale - round(best_scale)) > 0.01
    options = tuple(
        ScaleOption(
            scale=sc,
            logical_width=round(w / sc),
            logical_height=round(h / sc),
            effective_ppi=round(ppi / sc, 1),
            is_fractional=abs(sc - round(sc)) > 0.01,
            recommended=(sc == best_scale),
        )
        for sc in CANDIDATE_SCALES
    )

    int_text_alt: float | None = None
    if is_frac_best and best_scale < 2.0:
        int_text_alt = round(best_scale, 2)

    de_norm = de.strip().lower()
    pct = int(round(best_scale * 100))
    tips_en: list[str] = []
    tips_zh: list[str] = []

    if not is_frac_best:
        tips_en.append(f"Integer {pct}% scaling yields ~{ppi / best_scale:.1f} logical PPI with ZERO fractional XWayland blur.")
        tips_zh.append(f"整数 {pct}% 缩放即可达到 ~{ppi / best_scale:.1f} 等效 PPI，完全避免 XWayland 分数缩放发糊。")
    else:
        tips_en.append(
            f"Recommended {pct}% fractional scaling ({round(w / best_scale)}x{round(h / best_scale)} logical, ~{ppi / best_scale:.1f} PPI)."
        )
        tips_zh.append(
            f"推荐 {pct}% 分数缩放（等效逻辑分辨率 {round(w / best_scale)}×{round(h / best_scale)}，约 {ppi / best_scale:.1f} PPI）。"
        )
        xft_dpi = int(round(96 * best_scale))
        if de_norm == "gnome":
            tips_en.append(
                "GNOME Wayland: enable `scale-monitor-framebuffer` + `xwayland-native-scaling` (via `crispdesk fix`), "
                f"OR stay on 100% integer scale + `gsettings set org.gnome.desktop.interface text-scaling-factor {best_scale}`."
            )
            tips_zh.append(
                "GNOME Wayland：运行 `crispdesk fix` 开启 `scale-monitor-framebuffer` + `xwayland-native-scaling`；"
                f"若想彻底零 XWayland 发糊，也可保持 100% 缩放 + `gsettings set org.gnome.desktop.interface text-scaling-factor {best_scale}`。"
            )
            tips_en.append(f"Unscaled XWayland apps: set `Xft.dpi: {xft_dpi}` in `~/.Xresources` (`xrdb -merge ~/.Xresources`).")
            tips_zh.append(f"未拉伸 XWayland 应用：在 `~/.Xresources` 指定 `Xft.dpi: {xft_dpi}` 并运行 `xrdb -merge ~/.Xresources`。")
        elif de_norm == "kde":
            tips_en.append("KDE Plasma 6 Wayland: set Display Scale to " + f"{pct}% and select 'Apply scaling themselves' for Legacy X11 apps (with `Xft.dpi: {xft_dpi}` in `~/.Xresources`).")
            tips_zh.append(f"KDE Plasma 6 Wayland：在显示设置中选 {pct}%，将传统 X11 应用缩放设为「由应用自行缩放」，并在 `~/.Xresources` 配 `Xft.dpi: {xft_dpi}`。")
        elif de_norm == "hyprland":
            tips_en.append(f"Hyprland: `monitor=, {w}x{h}@auto, auto, {best_scale}` + `xwayland {{ force_zero_scaling = true }}` + `Xft.dpi: {xft_dpi}` in `~/.Xresources`.")
            tips_zh.append(f"Hyprland：在 `hyprland.conf` 配 `monitor=, {w}x{h}@auto, auto, {best_scale}` 与 `xwayland {{ force_zero_scaling = true }}`，并在 `~/.Xresources` 配 `Xft.dpi: {xft_dpi}`。")
        elif de_norm == "x11":
            tips_en.append(f"X11: set `Xft.dpi: {xft_dpi}` in `~/.Xresources` (and `xrdb -merge ~/.Xresources`).")
            tips_zh.append(f"X11：在 `~/.Xresources` 中设置 `Xft.dpi: {xft_dpi}` 并运行 `xrdb -merge ~/.Xresources`。")

    if ppi >= 140.0:
        tips_en.append("High-PPI panel (>= 140 PPI): prefer grayscale font antialiasing + slight/none hinting (`crispdesk fix --profile hidpi`).")
        tips_zh.append("高密屏（>= 140 PPI）：建议使用灰度抗锯齿 + slight/none 微调（`crispdesk fix --profile hidpi`），避免 RGB 彩边。")
    else:
        tips_en.append("Standard-PPI panel (< 140 PPI): RGB subpixel antialiasing + slight hinting keeps text crisp (`crispdesk fix --profile 1080p`).")
        tips_zh.append("标准密度屏（< 140 PPI）：建议 RGB 次像素抗锯齿 + slight 微调（`crispdesk fix --profile 1080p`）。")

    return CalcResult(
        width=w,
        height=h,
        inches=inches,
        physical_ppi=ppi,
        recommended_scale=best_scale,
        is_fractional=is_frac_best,
        integer_alternative_text_scale=int_text_alt,
        options=options,
        de=de_norm,
        tips_en=tuple(tips_en),
        tips_zh=tuple(tips_zh),
    )


def render_calc_report(res: CalcResult, *, lang: str = "en") -> str:
    is_zh = lang == "zh"
    lines = [
        "=" * 68,
        f"  crispdesk calc — {res.width}x{res.height} @ {res.inches:.1f}\" ({res.physical_ppi:.1f} PPI)",
        "=" * 68,
        "",
        ("缩放倍率对比表：" if is_zh else "Scaling Options Comparison:"),
        f"  {'Scale':<8} {'Logical Res':<14} {'Eff. PPI':<10} {'Type':<12} {'Note'}",
        "  " + "-" * 58,
    ]
    for opt in res.options:
        pct = f"{int(round(opt.scale * 100))}%"
        lres = f"{opt.logical_width}x{opt.logical_height}"
        kind = ("分数" if opt.is_fractional else "整数") if is_zh else ("fractional" if opt.is_fractional else "integer")
        mark = ("★ 推荐" if is_zh else "* RECOMMENDED") if opt.recommended else ""
        lines.append(f"  {pct:<8} {lres:<14} {opt.effective_ppi:<10.1f} {kind:<12} {mark}")
    lines.append("")
    lines.append("建议配置：" if is_zh else "Recommendations:")
    for tip in (res.tips_zh if is_zh else res.tips_en):
        lines.append(f"  - {tip}")
    return "\n".join(lines)
