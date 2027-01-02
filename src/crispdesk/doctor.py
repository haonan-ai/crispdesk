"""Structured 23-rule Linux HiDPI scaling & CJK font rendering diagnostic engine + HTML/Markdown renderers."""

from __future__ import annotations

import html

from crispdesk import __version__
from crispdesk.i18n import pick
from crispdesk.models import DisplaySnapshot, Finding

GOOD_CJK_SC_FAMILIES = (
    "Noto Sans CJK SC",
    "Source Han Sans CN",
    "Source Han Sans SC",
    "HarmonyOS Sans SC",
    "Alibaba PuHuiTi",
    "Sarasa Gothic SC",
    "Sarasa UI SC",
    "LXGW WenKai",
    "PingFang SC",
    "WenQuanYi Micro Hei",
)

BAD_JP_OR_LEGACY_TOKENS = (
    "cjk jp",
    "cjk kr",
    "cjk hk",
    "cjk tc",
    "ar pl",
    "uming",
    "ukai",
    "droid sans fallback",
    "dejavu",
)


def _font_install_cmd(pkg_manager: str, *, is_immutable_ostree: bool = False) -> str:
    if pkg_manager == "pacman":
        return "sudo pacman -S --needed noto-fonts noto-fonts-cjk noto-fonts-emoji"
    if pkg_manager == "zypper":
        return "sudo zypper install google-noto-sans-cjk-fonts google-noto-serif-cjk-fonts"
    if pkg_manager == "dnf":
        if is_immutable_ostree:
            return "rpm-ostree install google-noto-sans-cjk-fonts google-noto-serif-cjk-fonts"
        return "sudo dnf install google-noto-sans-cjk-fonts google-noto-serif-cjk-fonts"
    return "sudo apt install fonts-noto-cjk fonts-noto-color-emoji"


def run_diagnostics(snapshot: DisplaySnapshot) -> list[Finding]:
    """Evaluate all 22 HiDPI scaling and CJK font rendering rules."""
    findings: list[Finding] = []
    is_wayland = snapshot.session_type == "wayland"

    # CD001: GNOME Wayland missing xwayland-native-scaling / scale-monitor-framebuffer
    if snapshot.desktop == "gnome" and is_wayland:
        feats = set(snapshot.gnome_experimental_features)
        missing = [f for f in ("scale-monitor-framebuffer", "xwayland-native-scaling") if f not in feats]
        if missing:
            sev = "ERROR" if (snapshot.has_fractional_scaling or snapshot.is_hidpi_setup) else "WARN"
            findings.append(
                Finding(
                    code="CD001",
                    severity=sev,
                    title_en=f"GNOME Mutter missing crisp scaling feature(s): {', '.join(missing)}",
                    title_zh=f"GNOME 缺少高分屏原生清晰缩放开关：{', '.join(missing)}",
                    detail_en=(
                        "Without `xwayland-native-scaling`, GNOME fractional scaling (125%/150%/175%) renders "
                        "XWayland apps at 1x and stretches them blurry like 720p."
                    ),
                    detail_zh=(
                        "未启用 `xwayland-native-scaling` 时，GNOME 开启 125%/150%/175% 分数缩放会把 "
                        "XWayland 应用按低分辨率渲染再强行拉伸，导致界面明显发糊。"
                    ),
                    suggestion_en="Run `crispdesk fix` to enable `scale-monitor-framebuffer` and `xwayland-native-scaling`.",
                    suggestion_zh="运行 `crispdesk fix` 一键启用 `scale-monitor-framebuffer` 与 `xwayland-native-scaling`。",
                    auto_fixable=True,
                    category="scaling",
                )
            )

    # CD002: Missing ELECTRON_OZONE_PLATFORM_HINT=auto in environment.d
    if is_wayland and snapshot.env_d_vars.get("ELECTRON_OZONE_PLATFORM_HINT") not in {"auto", "wayland"}:
        findings.append(
            Finding(
                code="CD002",
                severity="WARN",
                title_en="`ELECTRON_OZONE_PLATFORM_HINT=auto` not persisted in `~/.config/environment.d/`",
                title_zh="未在 `~/.config/environment.d/` 持久化 `ELECTRON_OZONE_PLATFORM_HINT=auto`",
                detail_en=(
                    "Electron apps (VS Code, Cursor, Obsidian, Discord, Slack, Feishu, QQ) default to blurry "
                    "XWayland unless Ozone native Wayland hint is exported."
                ),
                detail_zh=(
                    "VS Code、Cursor、Obsidian、Discord、飞书、QQ 等 Electron 应用默认走 XWayland 渲染，"
                    "高分屏下发糊；配置该环境变量后可自动启用原生 Wayland 清晰渲染。"
                ),
                suggestion_en="Run `crispdesk fix` to write `~/.config/environment.d/65-crispdesk.conf`.",
                suggestion_zh="运行 `crispdesk fix` 自动写入 `~/.config/environment.d/65-crispdesk.conf`。",
                auto_fixable=True,
                category="scaling",
            )
        )

    # CD003: Installed Electron/Chromium apps & VS Code missing native Wayland flags
    # Skip Chromium >= 140 browsers that already default to native Wayland (unless forcing X11).
    blurry_apps = [
        a
        for a in snapshot.installed_apps
        if a.category in {"electron", "chromium"}
        and not a.has_wayland_flag
        and not a.native_wayland_default
    ]
    vscode_needs_argv = snapshot.vscode_argv_path is not None and not snapshot.vscode_has_wayland
    if is_wayland and (blurry_apps or vscode_needs_argv):
        names = [a.display_name for a in blurry_apps]
        if vscode_needs_argv and "VS Code (argv.json)" not in names:
            names.append("VS Code (~/.vscode/argv.json)")
        findings.append(
            Finding(
                code="CD003",
                severity="WARN",
                title_en=f"{len(names)} Electron/Chromium app(s) lack native Wayland scaling flags",
                title_zh=f"检测到 {len(names)} 个 Electron/Chromium 应用缺少原生 Wayland 清晰缩放参数",
                detail_en=f"Affected: {', '.join(names)}. These apps frequently render blurry on fractional HiDPI displays.",
                detail_zh=f"受影响应用：{', '.join(names)}。在高分屏或分数缩放下极易出现文字与界面发虚。",
                suggestion_en="Run `crispdesk fix` to add safe user-local overrides (`~/.local/share/applications/` & `argv.json`).",
                suggestion_zh="运行 `crispdesk fix` 自动写入用户态无损覆盖（不修改系统 `/usr/share/applications`）。",
                auto_fixable=True,
                category="apps",
            )
        )

    # CD004: Missing Qt HiDPI environment variables (WPS Office, WeChat, Telegram, Qt apps)
    has_qt_apps = any(a.category == "qt" for a in snapshot.installed_apps)
    qt_ok = snapshot.env_d_vars.get("QT_ENABLE_HIGHDPI_SCALING") == "1"
    if (snapshot.is_hidpi_setup or has_qt_apps) and not qt_ok:
        findings.append(
            Finding(
                code="CD004",
                severity="INFO",
                title_en="Qt HiDPI fractional scaling variables not set (`QT_ENABLE_HIGHDPI_SCALING=1`)",
                title_zh="未配置 Qt 高分屏缩放变量（影响 WPS / 微信 / Telegram 等 Qt 应用）",
                detail_en="Without `QT_ENABLE_HIGHDPI_SCALING=1` and `PassThrough` rounding, Qt5/Qt6 apps can appear tiny or blurry on 125%/150% screens.",
                detail_zh="未开启 `QT_ENABLE_HIGHDPI_SCALING=1` 与 `PassThrough` 策略时，WPS、微信、Telegram 等 Qt 软件在 125%/150% 缩放下常偏小或模糊。",
                suggestion_en="Run `crispdesk fix` to configure Qt HiDPI variables cleanly in `environment.d`.",
                suggestion_zh="运行 `crispdesk fix` 自动写入 Qt 高分屏环境变量。",
                auto_fixable=True,
                category="scaling",
            )
        )

    # CD005: JetBrains IDE Wayland hint
    jb_apps = [a for a in snapshot.installed_apps if a.category == "jetbrains"]
    if is_wayland and jb_apps:
        findings.append(
            Finding(
                code="CD005",
                severity="INFO",
                title_en="JetBrains IDE detected on Wayland (verify native `WLToolkit` for sharp fonts)",
                title_zh="检测到 JetBrains IDE（建议启用原生 `WLToolkit` 消除 XWayland 发糊）",
                detail_en="JetBrains IDEs run via XWayland by default unless `-Dawt.toolkit.name=WLToolkit` is added in Custom VM Options.",
                detail_zh="JetBrains IDE 默认走 XWayland，在 150% 缩放下代码发糊；在 Help -> Edit Custom VM Options 中加入 `-Dawt.toolkit.name=WLToolkit` 即可切原生 Wayland。",
                suggestion_en="Add `-Dawt.toolkit.name=WLToolkit` in IDE Custom VM Options (requires JBR 21+).",
                suggestion_zh="在 IDE 菜单 Help -> Edit Custom VM Options 中添加 `-Dawt.toolkit.name=WLToolkit` 后重启。",
                auto_fixable=False,
                category="apps",
            )
        )

    # CD006: Japanese / Korean / legacy CJK glyph hijack (REAL bug on English-locale Ubuntu/Arch/Fedora!)
    en_cjk = snapshot.en_locale_cjk_fallback
    zh_match = snapshot.font_matches.get("sans-serif:lang=zh-cn")
    en_cjk_bad = bool(en_cjk) and any(tok in en_cjk.lower() for tok in BAD_JP_OR_LEGACY_TOKENS)
    zh_bad = zh_match is not None and any(tok in zh_match.family.lower() for tok in BAD_JP_OR_LEGACY_TOKENS)
    if en_cjk_bad or zh_bad:
        culprit = zh_match.family if (zh_bad and zh_match) else en_cjk
        findings.append(
            Finding(
                code="CD006",
                severity="ERROR",
                title_en=f"Chinese glyph fallback hijacked by `{culprit}` (causes mismatched JP/legacy glyphs)",
                title_zh=f"检测到中文字体回退被 `{culprit}` 劫持（导致「直/骨/复/关/门」显示为怪异日文字形）",
                detail_en=(
                    f"Fontconfig resolves CJK fallback to `{culprit}` instead of Simplified Chinese (`SC`). "
                    "Apps without explicit `lang=zh-cn` tags render broken/Japanese Han variants."
                ),
                detail_zh=(
                    f"Fontconfig 在默认/英文 Locale 下将中文优先回退到了 `{culprit}` 而非简体中文（SC）字形，"
                    "导致终端、浏览器和桌面界面里的常用汉字变形、粗细不一。"
                ),
                suggestion_en="Run `crispdesk fix` to install `~/.config/fontconfig/conf.d/64-crispdesk-cjk.conf` and rebuild `fc-cache`.",
                suggestion_zh="运行 `crispdesk fix` 生成简体中文优先的 Fontconfig 规则并自动刷新字体缓存。",
                auto_fixable=True,
                category="fontconfig",
            )
        )

    # CD007: Missing modern high-quality CJK font family
    has_good_cjk = any(fam in snapshot.installed_font_families for fam in GOOD_CJK_SC_FAMILIES)
    if snapshot.installed_font_families and not has_good_cjk:
        cmd = _font_install_cmd(snapshot.pkg_manager, is_immutable_ostree=snapshot.is_immutable_ostree)
        findings.append(
            Finding(
                code="CD007",
                severity="ERROR",
                title_en="No modern Simplified Chinese CJK font installed (e.g. Noto Sans CJK SC / HarmonyOS Sans)",
                title_zh="未检测到现代高质量简体中文字体（如 Noto Sans CJK SC / 思源黑体 / 鸿蒙黑体）",
                detail_en="Without modern outline CJK fonts, Linux falls back to coarse bitmap or dated serif fonts.",
                detail_zh="缺少现代矢量中文字体会导致系统与网页中文显示为锯齿点阵或难看的老旧宋体。",
                suggestion_en=f"Install Noto CJK fonts: `{cmd}`",
                suggestion_zh=f"安装高质量开源 CJK 字体：`{cmd}`",
                auto_fixable=False,
                category="fontconfig",
            )
        )

    # CD008: Missing crispdesk / user CJK fontconfig priority + Windows font aliases
    has_user_cjk_conf = any("crispdesk" in f or "cjk" in f.lower() for f in snapshot.user_fontconfig_files) or (
        "Microsoft YaHei" in snapshot.user_fontconfig_text and "embeddedbitmap" in snapshot.user_fontconfig_text
    )
    if not has_user_cjk_conf:
        findings.append(
            Finding(
                code="CD008",
                severity="WARN",
                title_en="No user Fontconfig CJK priority & Windows font alias rules configured",
                title_zh="尚未配置用户态 Fontconfig 中文渲染优化与 Windows 常见字体（微软雅黑/宋体/苹方）平替规则",
                detail_en=(
                    "Without explicit user fontconfig rules, embedded bitmaps stay enabled and web/Office docs "
                    "requesting Microsoft YaHei, SimSun, or PingFang SC fall back inconsistently."
                ),
                detail_zh=(
                    "缺少用户态 Fontconfig 规则时，部分字体的内嵌点阵会导致 12–16px 中文发虚锯齿，"
                    "且网页/WPS 文档里的微软雅黑、宋体、苹方容易回退错乱。"
                ),
                suggestion_en="Run `crispdesk fix` to write `~/.config/fontconfig/conf.d/64-crispdesk-cjk.conf`.",
                suggestion_zh="运行 `crispdesk fix` 生成安全可回滚的 Fontconfig 配置并刷新缓存。",
                auto_fixable=True,
                category="fontconfig",
            )
        )

    # CD009: Heavy hinting (`full`) or embeddedbitmap=true degrades CJK clarity
    if snapshot.gnome_font_hinting == "full":
        findings.append(
            Finding(
                code="CD009",
                severity="WARN",
                title_en="GNOME font hinting is set to `full` (distorts CJK strokes)",
                title_zh="GNOME 字体微调（Hinting）当前为 `full`，易导致中文笔画粘连变形",
                detail_en="FreeType `full` hinting snaps CJK stems aggressively; `slight` preserves clean stroke weight.",
                detail_zh="FreeType `full` 微调对复杂汉字笔画破坏严重，切换为 `slight` 可显著改善字形均匀度。",
                suggestion_en="Run `crispdesk fix` to switch hinting to `slight`.",
                suggestion_zh="运行 `crispdesk fix` 将字体微调切换为 `slight`。",
                auto_fixable=True,
                category="fontconfig",
            )
        )

    # CD010: Subpixel antialiasing mismatch (1080p 1x LCD vs HiDPI)
    if snapshot.desktop == "gnome" and snapshot.gnome_font_antialiasing:
        if not snapshot.is_hidpi_setup and snapshot.gnome_font_antialiasing == "grayscale":
            findings.append(
                Finding(
                    code="CD010",
                    severity="INFO",
                    title_en="Standard 1x display using `grayscale` antialiasing (subpixel `rgba` looks sharper on 1080p LCD)",
                    title_zh="标准 1x 屏幕当前使用 `grayscale` 灰度抗锯齿（1080p 屏切 `rgba` 次像素渲染更锐利）",
                    detail_en="On non-HiDPI 1080p LCD screens, `rgba` subpixel antialiasing triples horizontal resolution and reduces fuzziness.",
                    detail_zh="在 1080p 等非高分屏上，启用 `rgba` 次像素渲染可大幅减少文字发虚；若是 2K/4K 高分屏或 OLED 则保持 `grayscale` 更佳。",
                    suggestion_en="Run `crispdesk fix --profile 1080p` (or `--profile hidpi` if you use a 2K/4K/OLED display).",
                    suggestion_zh="1080p 屏可运行 `crispdesk fix --profile 1080p`；2K/4K/OLED 屏请用 `--profile hidpi`。",
                    auto_fixable=True,
                    category="fontconfig",
                )
            )
        elif snapshot.is_hidpi_setup and snapshot.gnome_font_antialiasing == "rgba":
            findings.append(
                Finding(
                    code="CD010",
                    severity="INFO",
                    title_en="HiDPI display using `rgba` subpixel antialiasing (can cause color fringing under fractional scaling)",
                    title_zh="高分屏当前开启了 `rgba` 次像素抗锯齿（分数缩放或 OLED 下易产生彩边）",
                    detail_en="HiDPI and OLED displays look cleaner with `grayscale` antialiasing and `slight` hinting.",
                    detail_zh="2K/4K 高分屏与 OLED 屏幕使用 `grayscale` 灰度抗锯齿可消除文字边缘彩边发虚。",
                    suggestion_en="Run `crispdesk fix --profile hidpi` to switch to `grayscale`.",
                    suggestion_zh="运行 `crispdesk fix --profile hidpi` 切换为纯净灰度抗锯齿。",
                    auto_fixable=True,
                    category="fontconfig",
                )
            )

    # CD011: Dated monospace fallback (`DejaVu Sans Mono`)
    mono = snapshot.font_matches.get("monospace")
    if mono and "dejavu" in mono.family.lower():
        findings.append(
            Finding(
                code="CD011",
                severity="INFO",
                title_en=f"Default `monospace` resolves to dated `{mono.family}`",
                title_zh=f"系统默认等宽字体 `monospace` 仍为老旧的 `{mono.family}`",
                detail_en="Modern code fonts (JetBrains Mono / Ubuntu Sans Mono / Noto Sans Mono + CJK fallback) read far cleaner in terminals & IDEs.",
                detail_zh="`DejaVu Sans Mono` 字符偏宽且中文混排对齐差；搭配现代等宽字体 + `Noto Sans Mono CJK SC` 兜底阅读体验提升明显。",
                suggestion_en="Run `crispdesk fix` to prioritize modern installed monospace + CJK mono fallback in Fontconfig.",
                suggestion_zh="运行 `crispdesk fix` 自动优先使用本机已装现代等宽字体并补齐中文等宽兜底。",
                auto_fixable=True,
                category="fontconfig",
            )
        )

    # CD012: Flatpak apps ignoring ~/.config/fontconfig
    if snapshot.flatpak_installed and not snapshot.flatpak_has_fontconfig_ro:
        findings.append(
            Finding(
                code="CD012",
                severity="WARN",
                title_en="Flatpak sandbox does not expose `~/.config/fontconfig` (Flatpak apps ignore your font fixes)",
                title_zh="Flatpak 沙盒未挂载 `~/.config/fontconfig`，导致 Flatpak 应用无视你的字体优化",
                detail_en="Without `xdg-config/fontconfig:ro`, Flatpak apps keep rendering broken JP/legacy CJK glyphs.",
                detail_zh="未授权只读挂载时，Flatpak 版微信、Obsidian、Chrome 等应用会完全忽略用户字体配置。",
                suggestion_en="Run `crispdesk fix` (executes `flatpak override --user --filesystem=xdg-config/fontconfig:ro`).",
                suggestion_zh="运行 `crispdesk fix` 一键授权 Flatpak 只读读取用户 Fontconfig。",
                auto_fixable=True,
                category="flatpak",
            )
        )

    # CD013: Hyprland HiDPI without `xwayland { force_zero_scaling = true }`
    if snapshot.desktop == "hyprland" and snapshot.is_hidpi_setup:
        has_fzs = "force_zero_scaling" in snapshot.hyprland_conf_text and "true" in snapshot.hyprland_conf_text.lower()
        if not has_fzs:
            findings.append(
                Finding(
                    code="CD013",
                    severity="INFO",
                    title_en="Hyprland HiDPI config missing `xwayland { force_zero_scaling = true }`",
                    title_zh="Hyprland 高分屏配置未开启 `xwayland { force_zero_scaling = true }`",
                    detail_en=(
                        "Without `force_zero_scaling = true`, legacy XWayland windows on scaled Hyprland monitors are stretched blurry. "
                        "Pair it with toolkit scaling (e.g. `env = GDK_SCALE,2`) for crisp non-Wayland apps."
                    ),
                    detail_zh=(
                        "未启用 `force_zero_scaling = true` 时，Hyprland 高分屏上的旧版 XWayland 窗口会被拉伸发糊；"
                        "建议配合原生 Wayland Electron/Chromium 参数及 `env = GDK_SCALE,2` 使用。"
                    ),
                    suggestion_en="Add `xwayland { force_zero_scaling = true }` to `~/.config/hypr/hyprland.conf` and reload Hyprland.",
                    suggestion_zh="在 `~/.config/hypr/hyprland.conf` 中添加 `xwayland { force_zero_scaling = true }` 后重载配置。",
                    auto_fixable=False,
                    category="scaling",
                )
            )

    # CD014: KDE Plasma 6 Wayland fractional scaling XWayland guidance
    if snapshot.desktop == "kde" and snapshot.session_type == "wayland" and snapshot.has_fractional_scaling:
        kwin_low = snapshot.kwinrc_text.lower()
        if "[xwayland]" in kwin_low and "scale=" in kwin_low and "scale=1\n" not in kwin_low:
            findings.append(
                Finding(
                    code="CD014",
                    severity="INFO",
                    title_en="KDE Plasma Wayland is system-scaling XWayland apps (may blur legacy X11 windows)",
                    title_zh="KDE Plasma Wayland 当前由系统拉伸缩放 XWayland 应用（旧版 X11 软件易发糊）",
                    detail_en=(
                        "Detected `[Xwayland] Scale=` > 1 in `~/.config/kwinrc`. Do NOT manually edit `Scale=1` (KWin overwrites it on relogin); "
                        "instead switch legacy X11 scaling in System Settings -> Display & Monitor and run Electron/Chromium natively on Wayland."
                    ),
                    detail_zh=(
                        "检测到 `~/.config/kwinrc` 中 `[Xwayland] Scale=` 大于 1。请勿手工硬改 `Scale=1`（注销后 KWin 会自动覆写），"
                        "建议在 系统设置 -> 显示和监控 中将「旧版应用程序 (X11)」设为「由应用程序自行缩放」，并配合 `crispdesk fix` 将 Electron/浏览器切至原生 Wayland。"
                    ),
                    suggestion_en="System Settings -> Display & Monitor -> Legacy applications (X11): `Apply scaling themselves`, plus `crispdesk fix`.",
                    suggestion_zh="打开 系统设置 -> 显示和监控 -> 旧版应用程序 (X11) 选「由应用程序自行缩放」，并运行 `crispdesk fix`。",
                    auto_fixable=False,
                    category="scaling",
                )
            )

    # CD015: Sway HiDPI / XWayland fractional scaling awareness
    if snapshot.desktop == "sway" and snapshot.is_hidpi_setup:
        if "scale" not in snapshot.sway_conf_text.lower():
            findings.append(
                Finding(
                    code="CD015",
                    severity="INFO",
                    title_en="Sway HiDPI display detected without explicit `output * scale` in `~/.config/sway/config`",
                    title_zh="检测到 Sway 高分屏，但 `~/.config/sway/config` 中未显式配置 `output * scale`",
                    detail_en=(
                        "Under Sway fractional scaling, XWayland apps are upscaled and look blurry. "
                        "Keep Electron/Chromium/Qt apps native Wayland via `crispdesk fix` and configure per-output `scale` in `~/.config/sway/config`."
                    ),
                    detail_zh=(
                        "Sway 分数缩放下 XWayland 窗口会被拉伸发糊；建议在 `~/.config/sway/config` 显式设置 `output <name> scale 1.5` 并用 `crispdesk fix` 将常用应用切到原生 Wayland。"
                    ),
                    suggestion_en="Configure `output <name> scale <factor>` in `~/.config/sway/config` and run `crispdesk fix`.",
                    suggestion_zh="在 `~/.config/sway/config` 配置 `output <name> scale <倍率>` 并运行 `crispdesk fix`。",
                    auto_fixable=False,
                    category="scaling",
                )
            )

    # CD016: GNOME Rounded Window Corners extension blur trap
    if snapshot.desktop == "gnome" and snapshot.gnome_enabled_extensions:
        blur_exts = [e for e in snapshot.gnome_enabled_extensions if "rounded-window-corners" in e.lower()]
        if blur_exts:
            findings.append(
                Finding(
                    code="CD016",
                    severity="INFO",
                    title_en=f"GNOME extension `{blur_exts[0]}` can soften/blur window content unless configured sharply",
                    title_zh=f"已启用 GNOME 圆角扩展 `{blur_exts[0]}`（未开启锐利选项时可能导致窗口发糊）",
                    detail_en=(
                        "Rounded Window Corners applies a compositor shader/clip pass that can make window text "
                        "noticeably softer on GNOME unless `Keep Windows Sharp` / borderless sharp rendering is enabled."
                    ),
                    detail_zh=(
                        "Rounded Window Corners 扩展的圆角着色器在部分 GNOME 版本下会让窗口文字变糊；"
                        "若你觉得窗口整体发虚，请打开扩展设置确认开启「Keep Windows Sharp」或暂时关闭对比测试。"
                    ),
                    suggestion_en="Open Extension Manager -> Rounded Window Corners preferences and enable `Keep Windows Sharp` (or test disabling it).",
                    suggestion_zh="在 Extension Manager -> Rounded Window Corners 设置中开启 `Keep Windows Sharp`（或临时禁用排查是否致糊）。",
                    auto_fixable=False,
                    category="scaling",
                )
            )

    # CD017: GNOME double scaling (fractional display scaling + Tweaks text-scaling-factor > 1.05)
    if snapshot.desktop == "gnome" and snapshot.has_fractional_scaling and snapshot.gnome_text_scaling_factor > 1.05:
        findings.append(
            Finding(
                code="CD017",
                severity="WARN",
                title_en=(
                    f"Double scaling active: fractional monitor scale + GNOME `text-scaling-factor={snapshot.gnome_text_scaling_factor:g}`"
                ),
                title_zh=(
                    f"检测到双重缩放叠加：屏幕已开分数缩放且 GNOME `text-scaling-factor={snapshot.gnome_text_scaling_factor:g}`"
                ),
                detail_en=(
                    "Stacking GNOME Tweaks font scaling on top of fractional display scaling causes inconsistent UI sizes "
                    "between GTK, Qt, and Electron/XWayland apps."
                ),
                detail_zh=(
                    "同时开启显示器分数缩放与 GNOME Tweaks 字体缩放会导致 GTK、Qt 与 Electron/XWayland 应用字号比例严重不统一。"
                ),
                suggestion_en="Pick one method: reset text scaling (`gsettings set org.gnome.desktop.interface text-scaling-factor 1.0`) when using fractional display scaling.",
                suggestion_zh="建议二选一：若已用显示器分数缩放，可将字体缩放复位为 1.0（`gsettings set org.gnome.desktop.interface text-scaling-factor 1.0`）。",
                auto_fixable=False,
                category="scaling",
            )
        )

    # CD018: X11 or unscaled-XWayland HiDPI display with missing/mismatched Xft.dpi
    max_scale = max((m.scale for m in snapshot.monitors if m.scale > 1.01), default=1.0)
    kwin_low_x = snapshot.kwinrc_text.lower()
    unscaled_xwayland = is_wayland and (
        (snapshot.desktop == "gnome" and "xwayland-native-scaling" in snapshot.gnome_experimental_features)
        or (
            snapshot.desktop == "hyprland"
            and "force_zero_scaling" in snapshot.hyprland_conf_text.lower()
            and "true" in snapshot.hyprland_conf_text.lower()
        )
        or (
            snapshot.desktop == "kde"
            and (
                ("allowlegacyx11appscaling=false" in kwin_low_x)
                or ("[xwayland]" in kwin_low_x and "scale=1" in kwin_low_x and "scale=1." not in kwin_low_x)
            )
        )
    )
    if (
        snapshot.session_type == "x11"
        and snapshot.is_hidpi_setup
        and snapshot.xft_dpi is not None
        and snapshot.xft_dpi <= 96.5
    ):
        target_dpi = int(round(96 * max_scale)) if max_scale > 1.05 else 144
        findings.append(
            Finding(
                code="CD018",
                severity="INFO",
                title_en=f"X11 HiDPI display has `Xft.dpi: {snapshot.xft_dpi:g}` (legacy X11/Tk/Java apps may look tiny)",
                title_zh=f"X11 高分屏下 `Xft.dpi` 仍为 `{snapshot.xft_dpi:g}`（旧版 X11 / Tk / Java 界面可能极小）",
                detail_en=(
                    "X11 applications that read Xresources (`Xft.dpi`) ignore GTK/Qt scaling and render at 96 DPI "
                    "on 2K/4K screens."
                ),
                detail_zh=(
                    "读取 Xresources（`Xft.dpi`）的旧版 X11、Emacs、Tk 与 Java 应用不会跟随桌面缩放，在 2K/4K 屏上字号会明显偏小。"
                ),
                suggestion_en=f"Set `Xft.dpi: {target_dpi}` (96 × scale, e.g. 125%→120, 150%→144, 200%→192) in `~/.Xresources` and run `xrdb -merge ~/.Xresources`.",
                suggestion_zh=f"在 `~/.Xresources` 中写入 `Xft.dpi: {target_dpi}`（按 96×缩放倍率：125%→120、150%→144、200%→192），并执行 `xrdb -merge ~/.Xresources`。",
                auto_fixable=False,
                category="scaling",
            )
        )
    elif unscaled_xwayland and max_scale > 1.05:
        target_dpi = int(round(96 * max_scale))
        pct = int(round(max_scale * 100))
        if snapshot.xft_dpi is None or abs(snapshot.xft_dpi - target_dpi) > 8:
            cur_str = "unset (96)" if snapshot.xft_dpi is None else f"{snapshot.xft_dpi:g}"
            findings.append(
                Finding(
                    code="CD018",
                    severity="INFO",
                    title_en=f"Unscaled XWayland at {pct}% with `Xft.dpi: {cur_str}` (expected ~{target_dpi} in `~/.Xresources`)",
                    title_zh=f"Wayland 已关闭 XWayland 拉伸缩放（{pct}%），但 `~/.Xresources` 的 `Xft.dpi` 为 `{cur_str}`（推荐 `{target_dpi}`）",
                    detail_en=(
                        "Disabling compositor forced XWayland scaling eliminates blur, but legacy X11/XWayland apps "
                        "(Tk, Emacs, Wine, X11 viewers) rely on `Xft.dpi` (`96 × scale`) to size fonts crisply instead of looking tiny."
                    ),
                    detail_zh=(
                        "关闭合成器强制拉伸缩放后 XWayland 画面不再发糊，但旧版 X11/XWayland 应用需要读取 `~/.Xresources` 中的 `Xft.dpi`（96×倍率，如 125%→120、150%→144）才能同时兼顾清晰与正常字号。"
                    ),
                    suggestion_en=f"Add `Xft.dpi: {target_dpi}` to `~/.Xresources` and run `xrdb -merge ~/.Xresources` (or autostart it on login).",
                    suggestion_zh=f"在 `~/.Xresources` 中加入 `Xft.dpi: {target_dpi}` 并执行 `xrdb -merge ~/.Xresources`（可加进开机自启）。",
                    auto_fixable=False,
                    category="scaling",
                )
            )

    # CD019: Flatpak Electron/Chromium apps ignore host environment.d without Flatpak Ozone override
    if is_wayland and snapshot.flatpak_installed and not snapshot.flatpak_has_ozone_hint:
        findings.append(
            Finding(
                code="CD019",
                severity="INFO",
                title_en="Flatpak sandbox lacks `ELECTRON_OZONE_PLATFORM_HINT=auto` override (Flatpak Electron apps stay blurry)",
                title_zh="Flatpak 沙盒未配置 `ELECTRON_OZONE_PLATFORM_HINT=auto`（Flatpak 版 Electron 应用会退回发糊）",
                detail_en=(
                    "Flatpak apps do not inherit `~/.config/environment.d/`; Flatpak Obsidian, Discord, Slack, and VS Code "
                    "fall back to blurry XWayland unless the user Flatpak override exports `ELECTRON_OZONE_PLATFORM_HINT=auto`."
                ),
                detail_zh=(
                    "Flatpak 沙盒不会继承 `~/.config/environment.d/`，导致 Flatpak 版 Obsidian、Discord、Slack、VS Code "
                    "在分数缩放下继续走 XWayland 发糊。"
                ),
                suggestion_en="Run `crispdesk fix` (executes `flatpak override --user --env=ELECTRON_OZONE_PLATFORM_HINT=auto`).",
                suggestion_zh="运行 `crispdesk fix` 一键写入 Flatpak 用户态 Ozone 原生 Wayland 变量。",
                auto_fixable=True,
                category="flatpak",
            )
        )

    # CD020: Steam client HiDPI scaling trap (`STEAM_FORCE_DESKTOPUI_SCALING`)
    if (
        snapshot.is_hidpi_setup
        and snapshot.steam_installed
        and not snapshot.env_vars.get("STEAM_FORCE_DESKTOPUI_SCALING")
    ):
        max_scale = max((m.scale for m in snapshot.monitors), default=1.5)
        rec_scale = f"{max_scale:g}" if max_scale > 1.05 else "1.5"
        findings.append(
            Finding(
                code="CD020",
                severity="INFO",
                title_en="Steam detected on HiDPI display without `STEAM_FORCE_DESKTOPUI_SCALING` (UI may look tiny)",
                title_zh="高分屏下检测到 Steam 且未设置 `STEAM_FORCE_DESKTOPUI_SCALING`（界面字体可能极小）",
                detail_en=(
                    "Steam's Linux client often ignores fractional/HiDPI scaling on 2K/4K monitors unless "
                    "`STEAM_FORCE_DESKTOPUI_SCALING` is set explicitly."
                ),
                detail_zh=(
                    "Steam Linux 客户端在 2K/4K 屏上经常无视桌面缩放倍率导致界面极小，显式设置 "
                    "`STEAM_FORCE_DESKTOPUI_SCALING` 后可立刻恢复清晰比例。"
                ),
                suggestion_en=f"Set `STEAM_FORCE_DESKTOPUI_SCALING={rec_scale}` in `~/.config/environment.d/65-crispdesk.conf` or Steam's `.desktop` `Exec=` line.",
                suggestion_zh=f"在 `~/.config/environment.d/` 或 Steam 启动命令中添加 `STEAM_FORCE_DESKTOPUI_SCALING={rec_scale}` 后重启 Steam。",
                auto_fixable=False,
                category="apps",
            )
        )

    # CD021: Legacy X11-forcing env vars poisoning Wayland fractional scaling (GDK_BACKEND=x11 / MOZ_ENABLE_WAYLAND=0)
    if is_wayland:
        poisoned: list[str] = []
        if snapshot.env_vars.get("GDK_BACKEND", "").strip().lower() == "x11":
            poisoned.append("GDK_BACKEND=x11")
        if snapshot.env_vars.get("MOZ_ENABLE_WAYLAND", "").strip() == "0":
            poisoned.append("MOZ_ENABLE_WAYLAND=0")
        if poisoned:
            joined = ", ".join(poisoned)
            findings.append(
                Finding(
                    code="CD021",
                    severity="WARN",
                    title_en=f"Wayland session poisoned by legacy X11 override(s): {joined}",
                    title_zh=f"Wayland 会话中被旧环境变量强行退回 XWayland：{joined}",
                    detail_en=(
                        "Setting `GDK_BACKEND=x11` or `MOZ_ENABLE_WAYLAND=0` globally forces GTK3/GTK4 apps and Firefox "
                        "onto XWayland, causing blurry fractional scaling even after compositor scaling is fixed."
                    ),
                    detail_zh=(
                        "全局设置 `GDK_BACKEND=x11` 或 `MOZ_ENABLE_WAYLAND=0` 会把 GTK 应用和 Firefox 强行锁死在 XWayland 下，"
                        "导致即使系统开了分数缩放优化也依然发糊。"
                    ),
                    suggestion_en=f"Remove `{joined}` from `~/.config/environment.d/`, `~/.profile`, or `/etc/environment` and re-login.",
                    suggestion_zh=f"从 `~/.config/environment.d/`、`~/.profile` 或 `/etc/environment` 移除 `{joined}` 后注销重登。",
                    auto_fixable=False,
                    category="scaling",
                )
            )

    # CD022: Hardcoded --force-device-scale-factor= in flags.conf or .desktop on Wayland fractional scaling
    if is_wayland and snapshot.has_fractional_scaling:
        forced_sources: list[str] = []
        for fname, txt in snapshot.flags_conf_files.items():
            if "--force-device-scale-factor=" in txt:
                forced_sources.append(f"~/.config/{fname}")
        for app in snapshot.installed_apps:
            if any("--force-device-scale-factor=" in ln for ln in app.exec_lines):
                forced_sources.append(app.desktop_filename)
        if forced_sources:
            joined = ", ".join(forced_sources[:5])
            findings.append(
                Finding(
                    code="CD022",
                    severity="WARN",
                    title_en=f"Hardcoded `--force-device-scale-factor` conflicts with Wayland fractional scaling ({joined})",
                    title_zh=f"检测到硬编码 `--force-device-scale-factor` 与 Wayland 分数缩放叠加冲突（{joined}）",
                    detail_en=(
                        "Old X11 tutorials recommend `--force-device-scale-factor=1.5`, but on native Wayland with compositor "
                        "fractional scaling enabled it multiplies both scales (e.g. 1.5x * 1.5x = 2.25x oversized/blurry UI)."
                    ),
                    detail_zh=(
                        "老教程推荐的 `--force-device-scale-factor` 在原生 Wayland 分数缩放下会与桌面缩放倍率相乘（如 1.5×1.5=2.25 倍），导致浏览器/IDE 界面巨大或发糊。"
                    ),
                    suggestion_en=f"Remove `--force-device-scale-factor=...` from {joined} and let native Wayland scaling handle DPI.",
                    suggestion_zh=f"请从 {joined} 中移除 `--force-device-scale-factor=...`，交给原生 Wayland 自动缩放即可。",
                    auto_fixable=False,
                    category="apps",
                )
            )

    # CD023: Fractional scaling without QT_SCALE_FACTOR_ROUNDING_POLICY=PassThrough (Qt5/Qt6 rounding blur/tiny UI)
    if snapshot.has_fractional_scaling:
        qt_policy = snapshot.env_vars.get("QT_SCALE_FACTOR_ROUNDING_POLICY", "").strip().lower()
        if qt_policy in {"", "round"}:
            findings.append(
                Finding(
                    code="CD023",
                    severity="INFO",
                    title_en="Fractional scaling active without `QT_SCALE_FACTOR_ROUNDING_POLICY=PassThrough`",
                    title_zh="开启分数缩放但未配置 `QT_SCALE_FACTOR_ROUNDING_POLICY=PassThrough`（Qt 应用易变小或发糊）",
                    detail_en=(
                        "Qt5/Qt6 apps (Telegram, WPS, VirtualBox, Krita, VLC, Anki) round fractional scale factors like 1.25x down to 1x "
                        "(tiny UI) or 1.5x up to 2x (oversized/blurry) unless `QT_SCALE_FACTOR_ROUNDING_POLICY=PassThrough` is exported."
                    ),
                    detail_zh=(
                        "在 125%/150%/175% 分数缩放下，Qt5/Qt6 应用默认会将缩放倍率四舍五入为整数（1.25× 退回 1× 变极小，1.5× 进位 2× 变巨大/发糊）。"
                    ),
                    suggestion_en="Run `crispdesk fix` (writes `QT_SCALE_FACTOR_ROUNDING_POLICY=PassThrough` into `~/.config/environment.d/`).",
                    suggestion_zh="运行 `crispdesk fix` 自动写入 `QT_SCALE_FACTOR_ROUNDING_POLICY=PassThrough` 到 `~/.config/environment.d/`。",
                    auto_fixable=True,
                    category="scaling",
                )
            )

    # CD024: Malformed XML in user fontconfig (`~/.config/fontconfig/fonts.conf` or `conf.d/*.conf`)
    if snapshot.user_fontconfig_errors:
        desc = "; ".join(f"{fp.rsplit('/', 1)[-1]}: {err}" for fp, err in snapshot.user_fontconfig_errors[:3])
        findings.append(
            Finding(
                code="CD024",
                severity="ERROR",
                title_en=f"Malformed XML in user Fontconfig file(s) ({desc})",
                title_zh=f"用户 Fontconfig 配置文件存在 XML 语法错误（{desc}）",
                detail_en=(
                    "When `~/.config/fontconfig/fonts.conf` or `conf.d/*.conf` contains an unclosed tag or invalid XML, "
                    "`fontconfig` silently discards the entire file and reverts to system JP/bitmap fallbacks."
                ),
                detail_zh=(
                    "一旦 `~/.config/fontconfig/fonts.conf` 或 `conf.d/*.conf` 出现未闭合标签或 XML 语法错误，"
                    "`fontconfig` 会静默丢弃整份规则，导致字体渲染与中文字形修复全部失效。"
                ),
                suggestion_en="Fix the reported XML syntax error (or regenerate clean rules via `crispdesk fix`) and re-run `fc-cache -f`.",
                suggestion_zh="请修复报错行的 XML 语法（或运行 `crispdesk fix` 生成规范配置），再执行 `fc-cache -f`。",
                auto_fixable=False,
                category="fonts",
            )
        )

    # CD025: Conflicting Qt HiDPI scaling env vars (`QT_SCALE_FACTOR` + `QT_AUTO_SCREEN_SCALE_FACTOR=1` or `QT_ENABLE_HIGHDPI_SCALING=0`)
    qt_scale = snapshot.env_vars.get("QT_SCALE_FACTOR", "").strip()
    qt_auto = snapshot.env_vars.get("QT_AUTO_SCREEN_SCALE_FACTOR", "").strip()
    qt_enable = snapshot.env_vars.get("QT_ENABLE_HIGHDPI_SCALING", "").strip()
    if (qt_scale and qt_auto == "1") or (snapshot.is_hidpi_setup and qt_enable == "0"):
        reason_en = (
            f"`QT_SCALE_FACTOR={qt_scale}` stacked with `QT_AUTO_SCREEN_SCALE_FACTOR=1` multiplies Qt UI scale twice"
            if (qt_scale and qt_auto == "1")
            else "`QT_ENABLE_HIGHDPI_SCALING=0` disables HiDPI scaling for Qt apps on a HiDPI display"
        )
        reason_zh = (
            f"同时设置 `QT_SCALE_FACTOR={qt_scale}` 与 `QT_AUTO_SCREEN_SCALE_FACTOR=1` 会导致 Qt 界面二次放大"
            if (qt_scale and qt_auto == "1")
            else "`QT_ENABLE_HIGHDPI_SCALING=0` 在高分屏上强制禁用了 Qt 高分屏缩放，导致 Qt 应用界面极小"
        )
        findings.append(
            Finding(
                code="CD025",
                severity="WARN",
                title_en=f"Conflicting Qt HiDPI environment variables ({reason_en})",
                title_zh=f"Qt 高分屏缩放环境变量冲突（{reason_zh}）",
                detail_en="Legacy Qt5 scaling overrides conflict with modern Wayland/Qt6 native fractional scaling.",
                detail_zh="过时的 Qt5 手动缩放环境变量会与现代 Wayland / Qt6 原生分数缩放打架。",
                suggestion_en="Remove legacy `QT_SCALE_FACTOR` / `QT_AUTO_SCREEN_SCALE_FACTOR` / `QT_ENABLE_HIGHDPI_SCALING=0` and keep `QT_SCALE_FACTOR_ROUNDING_POLICY=PassThrough`.",
                suggestion_zh="建议移除过时的 `QT_SCALE_FACTOR` / `QT_AUTO_SCREEN_SCALE_FACTOR` / `QT_ENABLE_HIGHDPI_SCALING=0`，仅保留 `QT_SCALE_FACTOR_ROUNDING_POLICY=PassThrough`。",
                auto_fixable=False,
                category="scaling",
            )
        )

    # CD026: JetBrains IDEs / Android Studio on Wayland HiDPI without -Dawt.toolkit.name=WLToolkit
    if is_wayland and snapshot.is_hidpi_setup and snapshot.jetbrains_detected and not snapshot.jetbrains_has_wltoolkit:
        findings.append(
            Finding(
                code="CD026",
                severity="WARN",
                title_en="JetBrains IDE / Android Studio detected on Wayland HiDPI without `-Dawt.toolkit.name=WLToolkit`",
                title_zh="检测到 JetBrains IDE / Android Studio 在 Wayland 高分屏下未开启原生 `-Dawt.toolkit.name=WLToolkit`",
                detail_en=(
                    "JetBrains IDEs default to XWayland, causing blurry fonts and blurry editor UI under fractional scaling. "
                    "JBR 21+ supports native Wayland rendering via `-Dawt.toolkit.name=WLToolkit`."
                ),
                detail_zh=(
                    "JetBrains 全家桶与 Android Studio 默认走 XWayland，在分数缩放下编辑器字体发糊；"
                    "JBR 21+ 原生支持 Wayland 后端，添加 `-Dawt.toolkit.name=WLToolkit` 后字体瞬间锐利。"
                ),
                suggestion_en="In your IDE open Help -> Edit Custom VM Options, add `-Dawt.toolkit.name=WLToolkit`, and restart.",
                suggestion_zh="在 IDE 内打开 Help -> Edit Custom VM Options，追加一行 `-Dawt.toolkit.name=WLToolkit` 并重启。",
                auto_fixable=False,
                category="apps",
            )
        )

    # CD027: GNOME Wayland + Fcitx5 + Electron/Chromium Wayland Ozone IME trade-off awareness
    im_vals = " ".join(
        snapshot.env_vars.get(k, "").lower()
        for k in ("XMODIFIERS", "GTK_IM_MODULE", "QT_IM_MODULE")
    )
    uses_fcitx = "fcitx" in im_vals
    has_ozone_wl = (
        snapshot.env_vars.get("ELECTRON_OZONE_PLATFORM_HINT", "").strip().lower() in {"auto", "wayland"}
        or any(
            "--ozone-platform=wayland" in txt or "--ozone-platform-hint=auto" in txt
            for txt in snapshot.flags_conf_files.values()
        )
    )
    if snapshot.desktop == "gnome" and is_wayland and uses_fcitx and has_ozone_wl:
        findings.append(
            Finding(
                code="CD027",
                severity="INFO",
                title_en="GNOME Wayland + Fcitx5 with native Wayland Electron/Chromium flags (candidate box trade-off)",
                title_zh="检测到 GNOME Wayland + Fcitx5 同时启用了 Electron/Chromium 原生 Wayland 标志（候选框定位权衡）",
                detail_en=(
                    "Native Wayland Ozone fixes HiDPI blur in Electron/Chromium apps, but GNOME Mutter does not expose "
                    "`zwp_input_method_v2` to Fcitx5 — so CJK candidate popups may misalign or fail in Chrome/VS Code."
                ),
                detail_zh=(
                    "原生 Wayland Ozone 能彻底消除 Electron/Chromium 高分屏发糊，但 GNOME Mutter 暂未对 Fcitx5 开放 "
                    "`zwp_input_method_v2`，会导致 Chrome / VS Code 中文候选框跑偏或无法跟随光标。"
                ),
                suggestion_en=(
                    "For both sharp HiDPI and native CJK IME on GNOME Wayland, either switch to `ibus-rime` (via `imedoc`), "
                    "or keep Electron on XWayland with GNOME `xwayland-native-scaling` enabled."
                ),
                suggestion_zh=(
                    "在 GNOME Wayland 下若想同时兼顾高分屏锐利与中文候选框跟随，建议改用 `ibus-rime`（可用 `imedoc` 一键配置），"
                    "或让 Electron 走 XWayland 并开启 GNOME 的 `xwayland-native-scaling`。"
                ),
                auto_fixable=False,
                category="apps",
            )
        )

    # CD028: Non-GNOME GTK3/GTK4 settings.ini using hintfull or disabled antialiasing
    if snapshot.desktop != "gnome" and snapshot.gtk_ini_hinting_issues:
        joined = "; ".join(snapshot.gtk_ini_hinting_issues)
        findings.append(
            Finding(
                code="CD028",
                severity="WARN",
                title_en=f"GTK3/GTK4 `settings.ini` degrades CJK font rendering ({joined})",
                title_zh=f"GTK3/GTK4 `settings.ini` 字体提示/抗锯齿配置劣化中文字体清晰度（{joined}）",
                detail_en=(
                    "Aggressive `gtk-xft-hintstyle=hintfull` distorts CJK stroke weights (especially on HiDPI), "
                    "and `gtk-xft-antialias=0` makes all GTK3/GTK4 text jagged."
                ),
                detail_zh=(
                    "`gtk-xft-hintstyle=hintfull` 会强行对齐像素网格导致中文字形笔画粗细不均，而 `gtk-xft-antialias=0` 会令 GTK 应用文字锯齿严重。"
                ),
                suggestion_en="Set `gtk-xft-antialias=1` and `gtk-xft-hintstyle=hintslight` in `~/.config/gtk-3.0/settings.ini` and `~/.config/gtk-4.0/settings.ini`.",
                suggestion_zh="建议在 `~/.config/gtk-3.0/settings.ini` 与 `~/.config/gtk-4.0/settings.ini` 中改为 `gtk-xft-antialias=1` 与 `gtk-xft-hintstyle=hintslight`。",
                auto_fixable=False,
                category="fonts",
            )
        )

    # CD029: Missing color emoji font (emoji resolves to monochrome text/symbol font -> tofu boxes)
    emoji_match = snapshot.font_matches.get("emoji")
    if emoji_match is not None and emoji_match.family:
        fam_low = emoji_match.family.lower()
        color_emoji_tokens = ("emoji", "twemoji", "joypixels", "blobmoji", "openmoji", "emojione")
        if not any(tok in fam_low for tok in color_emoji_tokens):
            install_cmd = {
                "apt": "sudo apt install fonts-noto-color-emoji",
                "pacman": "sudo pacman -S noto-fonts-emoji",
                "dnf": "sudo dnf install google-noto-emoji-color-fonts",
                "zypper": "sudo zypper install noto-coloremoji-fonts",
            }.get(snapshot.pkg_manager, "sudo apt install fonts-noto-color-emoji")
            findings.append(
                Finding(
                    code="CD029",
                    severity="INFO",
                    title_en=f"Color emoji fallback resolves to non-emoji font `{emoji_match.family}`",
                    title_zh=f"彩色 Emoji 字体回退到了普通字体 `{emoji_match.family}`（易出现黑白符号或方框）",
                    detail_en=(
                        f"`fc-match emoji` resolved to `{emoji_match.family}` instead of a dedicated color emoji font "
                        "(e.g. Noto Color Emoji / Twemoji). Terminal UIs, browsers, and editors may render monochrome outlines or tofu boxes."
                    ),
                    detail_zh=(
                        f"`fc-match emoji` 当前匹配到了 `{emoji_match.family}` 而非彩色 Emoji 字体（如 Noto Color Emoji）。"
                        "终端、VS Code 和浏览器里的图标与表情常会退化成黑白线框或乱码方框。"
                    ),
                    suggestion_en=f"Install a color emoji font and refresh font cache: `{install_cmd} && fc-cache -f`.",
                    suggestion_zh=f"安装彩色 Emoji 字体并刷新缓存：`{install_cmd} && fc-cache -f`。",
                    auto_fixable=False,
                    category="fonts",
                )
            )

    # CD030: Deprecated --enable-features=UseOzonePlatform in *-flags.conf OR ELECTRON_OZONE_PLATFORM_HINT=x11 on non-GNOME Wayland
    deprecated_flag_files = sorted(
        fname
        for fname, txt in snapshot.flags_conf_files.items()
        if any(
            not ln.strip().startswith("#") and "UseOzonePlatform" in ln
            for ln in txt.splitlines()
        )
    )
    forced_x11_hint = (
        snapshot.session_type == "wayland"
        and snapshot.desktop in {"kde", "hyprland", "sway"}
        and snapshot.env_vars.get("ELECTRON_OZONE_PLATFORM_HINT", "").strip().lower() == "x11"
    )
    if deprecated_flag_files or forced_x11_hint:
        reasons_en: list[str] = []
        reasons_zh: list[str] = []
        if deprecated_flag_files:
            joined = ", ".join(deprecated_flag_files)
            reasons_en.append(f"deprecated `--enable-features=UseOzonePlatform` found in {joined}")
            reasons_zh.append(f"{joined} 中存在已废弃的 `--enable-features=UseOzonePlatform`")
        if forced_x11_hint:
            reasons_en.append(f"`ELECTRON_OZONE_PLATFORM_HINT=x11` is forcing Electron apps onto blurry XWayland under {snapshot.desktop} Wayland")
            reasons_zh.append(f"`ELECTRON_OZONE_PLATFORM_HINT=x11` 正在 {snapshot.desktop} Wayland 下强迫 Electron 应用走发糊的 XWayland")
        findings.append(
            Finding(
                code="CD030",
                severity="WARN",
                title_en="Legacy or X11-forcing Electron/Chromium Ozone configuration detected",
                title_zh="检测到已废弃或强行退回 X11 的 Electron/Chromium Ozone 配置",
                detail_en="; ".join(reasons_en) + ".",
                detail_zh="；".join(reasons_zh) + "。",
                suggestion_en="Replace `--enable-features=UseOzonePlatform` with `--ozone-platform-hint=auto` (and set `ELECTRON_OZONE_PLATFORM_HINT=auto` on KDE/Hyprland/Sway Wayland).",
                suggestion_zh="请将 `--enable-features=UseOzonePlatform` 替换为 `--ozone-platform-hint=auto`（KDE/Hyprland/Sway Wayland 下改为 `ELECTRON_OZONE_PLATFORM_HINT=auto`）。",
                auto_fixable=False,
                category="scaling",
            )
        )

    # CD031: Explicit --ozone-platform=x11 / --ozone-platform-hint=x11 forcing Chromium/Electron apps onto blurry XWayland
    x11_forced_apps = [a.display_name for a in snapshot.installed_apps if a.forces_x11]
    x11_flag_files = sorted(
        fname
        for fname, txt in snapshot.flags_conf_files.items()
        if any(
            not ln.strip().startswith("#")
            and ("--ozone-platform=x11" in ln or "--ozone-platform-hint=x11" in ln)
            for ln in txt.splitlines()
        )
    )
    if is_wayland and (x11_forced_apps or x11_flag_files):
        parts_en: list[str] = []
        parts_zh: list[str] = []
        if x11_forced_apps:
            parts_en.append(f"app override forcing X11: {', '.join(x11_forced_apps)}")
            parts_zh.append(f"应用配置强行指定 X11：{', '.join(x11_forced_apps)}")
        if x11_flag_files:
            parts_en.append(f"flag file(s) with `--ozone-platform*=x11`: {', '.join(x11_flag_files)}")
            parts_zh.append(f"配置文件含 `--ozone-platform*=x11`：{', '.join(x11_flag_files)}")
        findings.append(
            Finding(
                code="CD031",
                severity="WARN",
                title_en="Explicit X11 Ozone flag overrides native Wayland scaling",
                title_zh="检测到显式 `--ozone-platform*=x11` 参数正强行禁用原生 Wayland 清晰缩放",
                detail_en="; ".join(parts_en) + ". Even modern Chromium 140+ / Electron apps become blurry when forced onto XWayland.",
                detail_zh="；".join(parts_zh) + "。即使新版 Chromium 140+ / Electron 已默认支持 Wayland，显式残留的 X11 参数仍会将其打回发糊的 XWayland。",
                suggestion_en="Remove `--ozone-platform=x11` / `--ozone-platform-hint=x11` from `*-flags.conf` or `.desktop` overrides so Wayland `auto` takes effect.",
                suggestion_zh="请移除 `*-flags.conf` 或 `.desktop` 中残留的 `--ozone-platform=x11` / `--ozone-platform-hint=x11`，恢复原生 Wayland 自动选择。",
                auto_fixable=False,
                category="apps",
            )
        )

    # CD033: Wayland HiDPI + Steam/XWayland tiny cursor trap (CD032 reserved for open good-first-issue #1)
    max_scale = max((m.scale for m in snapshot.monitors), default=1.0)
    if is_wayland and max_scale >= 1.25 and snapshot.steam_installed:
        target_cursor = int(round(24 * max_scale))
        if snapshot.xcursor_size is None or snapshot.xcursor_size <= 24:
            cur_txt = "unset (24px default)" if snapshot.xcursor_size is None else f"{snapshot.xcursor_size}px"
            findings.append(
                Finding(
                    code="CD033",
                    severity="INFO",
                    title_en=f"HiDPI Wayland + Steam detected with tiny XWayland cursor size ({cur_txt})",
                    title_zh=f"高分屏 Wayland + Steam 下未配置 XWayland 光标尺寸（当前 {cur_txt}），游戏内指针可能极小",
                    detail_en=(
                        f"At {int(round(max_scale * 100))}% scaling, Proton/XWayland games often ignore Wayland cursor scaling "
                        "and render a tiny 24px pointer unless `XCURSOR_SIZE` or `~/.Xresources` `Xcursor.size` is set."
                    ),
                    detail_zh=(
                        f"在 {int(round(max_scale * 100))}% 缩放下，走 XWayland 的 Steam/Proton 游戏常无法继承 Wayland 光标缩放，"
                        "若未配置 `XCURSOR_SIZE` 或 `~/.Xresources` 的 `Xcursor.size`，游戏内鼠标指针会缩成极小的 24px。"
                    ),
                    suggestion_en=(
                        f"Set `Xcursor.size: {target_cursor}` in `~/.Xresources` (`xrdb -merge ~/.Xresources`) "
                        f"or launch games with `XCURSOR_SIZE={target_cursor} %command%` (or `gamescope`)."
                    ),
                    suggestion_zh=(
                        f"在 `~/.Xresources` 中添加 `Xcursor.size: {target_cursor}` 并执行 `xrdb -merge ~/.Xresources`，"
                        f"或在 Steam 启动项设置 `XCURSOR_SIZE={target_cursor} %command%`（或配合 `gamescope`）。"
                    ),
                    auto_fixable=False,
                    category="scaling",
                )
            )

    if not findings:
        findings.append(
            Finding(
                code="CD000",
                severity="OK",
                title_en="Display scaling, Wayland apps, and CJK font rendering look healthy!",
                title_zh="高分屏缩放、Wayland 应用与中文字体渲染均状态健康！",
                detail_en="Zero HiDPI blur traps or CJK glyph hijack issues detected.",
                detail_zh="未检测到分数缩放发糊陷阱或中文字形劫持问题。",
            )
        )
    return findings


def render_doctor_report(snapshot: DisplaySnapshot, findings: list[Finding], *, lang: str = "en") -> str:
    lines: list[str] = [
        "=" * 68,
        pick(lang, "  crispdesk — Linux HiDPI & CJK Font Rendering Health Report", "  crispdesk — Linux 高分屏缩放与中文字体渲染体检报告"),
        "=" * 68,
        "",
        pick(lang, "[Display & Font Summary]", "[系统显示与字体概览]"),
        f"  OS         : {snapshot.os_name} ({snapshot.pkg_manager})",
        f"  Desktop    : {snapshot.desktop} ({snapshot.session_type})",
        f"  Locale     : {snapshot.locale or 'unset'}",
    ]
    if snapshot.monitors:
        mon_desc = ", ".join(
            f"{m.connector} {m.width}x{m.height}@{m.scale:g}x" for m in snapshot.monitors
        )
        lines.append(f"  Monitors   : {mon_desc}")
    else:
        lines.append("  Monitors   : (not detected / headless)")
    if snapshot.desktop == "gnome":
        feats = ", ".join(snapshot.gnome_experimental_features) or "none"
        lines.append(
            f"  GNOME      : hinting={snapshot.gnome_font_hinting or '?'} | aa={snapshot.gnome_font_antialiasing or '?'} | mutter=[{feats}]"
        )
    zh_m = snapshot.font_matches.get("sans-serif:lang=zh-cn")
    en_cjk = snapshot.en_locale_cjk_fallback or "(none)"
    mono_m = snapshot.font_matches.get("monospace")
    lines.append(f"  CJK (zh-cn): {zh_m.family if zh_m else 'unknown'} | EN-locale CJK fallback: {en_cjk}")
    lines.append(f"  Monospace  : {mono_m.family if mono_m else 'unknown'}")
    lines.append(f"  Apps found : {len(snapshot.installed_apps)} tracked desktop app(s)")
    lines.append("")
    lines.append(pick(lang, f"[Diagnostic Findings ({len(findings)})]", f"[诊断结果（共 {len(findings)} 项）]"))
    for f in findings:
        tag = f"[{f.severity:<5}] {f.code}"
        title = f.title_zh if lang == "zh" else f.title_en
        detail = f.detail_zh if lang == "zh" else f.detail_en
        sug = f.suggestion_zh if lang == "zh" else f.suggestion_en
        auto = pick(lang, " (auto-fixable)", "（可一键修复）") if f.auto_fixable else ""
        lines.append(f"  {tag}: {title}{auto}")
        lines.append(f"          {detail}")
        if sug:
            lines.append(f"          -> {sug}")
    if any(f.auto_fixable for f in findings):
        lines.append("")
        lines.append(
            pick(
                lang,
                "Next step: Preview exact diffs with `crispdesk fix --dry-run`, or apply safely with `crispdesk fix`.",
                "下一步：运行 `crispdesk fix --dry-run` 预览完整改动，确认后运行 `crispdesk fix` 一键无损修复（支持 `crispdesk restore latest` 回滚）。",
            )
        )
    return "\n".join(lines)


def render_doctor_markdown(snapshot: DisplaySnapshot, findings: list[Finding], *, lang: str = "en") -> str:
    """Render a clean GitHub Issue / forum-ready Markdown diagnostic summary."""
    mon_desc = (
        ", ".join(f"`{m.connector} {m.width}x{m.height}@{m.scale:g}x`" for m in snapshot.monitors)
        if snapshot.monitors
        else "*(not detected)*"
    )
    zh_m = snapshot.font_matches.get("sans-serif:lang=zh-cn")
    mono_m = snapshot.font_matches.get("monospace")
    lines = [
        pick(lang, "## crispdesk Display & CJK Font Health Report", "## crispdesk 高分屏与中文字体体检报告"),
        "",
        f"- **OS**: `{snapshot.os_name}` (`{snapshot.pkg_manager}`)",
        f"- **Desktop / Session**: `{snapshot.desktop}` (`{snapshot.session_type}`)",
        f"- **Monitors**: {mon_desc}",
        f"- **CJK (`zh-cn` / EN fallback)**: `{zh_m.family if zh_m else 'unknown'}` / `{snapshot.en_locale_cjk_fallback or 'none'}`",
        f"- **Monospace**: `{mono_m.family if mono_m else 'unknown'}`",
        "",
        "| Code | Severity | Finding | Auto-Fix |",
        "| :--- | :---: | :--- | :---: |",
    ]
    for f in findings:
        title = (f.title_zh if lang == "zh" else f.title_en).replace("|", "\\|")
        auto = "yes" if f.auto_fixable else "manual"
        lines.append(f"| `{f.code}` | `{f.severity}` | {title} | {auto} |")
    return "\n".join(lines)


def render_doctor_html(snapshot: DisplaySnapshot, findings: list[Finding], *, lang: str = "en") -> str:
    """Render a self-contained, zero-CDN, strict-CSP offline HTML5 diagnostic report."""
    e = html.escape
    page_title = pick(lang, "crispdesk — HiDPI & CJK Font Health Report", "crispdesk — 高分屏与中文字体体检报告")
    mon_desc = (
        ", ".join(f"{m.connector} {m.width}x{m.height}@{m.scale:g}x" for m in snapshot.monitors)
        if snapshot.monitors
        else "(not detected)"
    )
    zh_m = snapshot.font_matches.get("sans-serif:lang=zh-cn")
    cards: list[str] = []
    for f in findings:
        sev = f.severity.upper()
        cls = {"ERROR": "err", "WARN": "warn", "INFO": "info", "OK": "ok"}.get(sev, "info")
        title = f.title_zh if lang == "zh" else f.title_en
        detail = f.detail_zh if lang == "zh" else f.detail_en
        sug = f.suggestion_zh if lang == "zh" else f.suggestion_en
        sug_html = f'<p class="sug"><strong>Fix:</strong> {e(sug)}</p>' if sug else ""
        cards.append(
            f'<article class="card {cls}">'
            f'<div class="head"><span class="badge {cls}">{e(sev)}</span>'
            f'<code>{e(f.code)}</code><strong>{e(title)}</strong></div>'
            f'<p class="detail">{e(detail)}</p>{sug_html}</article>'
        )
    return f"""<!DOCTYPE html>
<html lang="{'zh-CN' if lang == 'zh' else 'en'}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; connect-src 'none';">
<title>{e(page_title)}</title>
<style>
  :root {{ --bg:#f8fafc; --fg:#0f172a; --muted:#475569; --card:#fff; --bd:#e2e8f0; --err:#dc2626; --warn:#d97706; --info:#2563eb; --ok:#16a34a; }}
  @media (prefers-color-scheme: dark) {{ :root {{ --bg:#0b1120; --fg:#e2e8f0; --muted:#94a3b8; --card:#111a2e; --bd:#1e293b; --err:#f87171; --warn:#fbbf24; --info:#60a5fa; --ok:#4ade80; }} }}
  body {{ margin:0; font-family:system-ui,-apple-system,"Noto Sans CJK SC",sans-serif; background:var(--bg); color:var(--fg); line-height:1.6; }}
  .wrap {{ max-width:920px; margin:0 auto; padding:28px 18px 48px; }}
  h1 {{ margin:0 0 8px; font-size:1.5rem; }}
  .meta {{ background:var(--card); border:1px solid var(--bd); border-radius:10px; padding:12px 16px; margin-bottom:18px; font-size:.9rem; color:var(--muted); }}
  .card {{ background:var(--card); border:1px solid var(--bd); border-left:4px solid var(--info); border-radius:10px; padding:14px 16px; margin-bottom:12px; }}
  .card.err {{ border-left-color:var(--err); }} .card.warn {{ border-left-color:var(--warn); }} .card.ok {{ border-left-color:var(--ok); }}
  .head {{ display:flex; flex-wrap:wrap; align-items:center; gap:8px; margin-bottom:6px; }}
  .badge {{ font-size:.75rem; font-weight:700; padding:2px 8px; border-radius:999px; color:#fff; background:var(--info); }}
  .badge.err {{ background:var(--err); }} .badge.warn {{ background:var(--warn); }} .badge.ok {{ background:var(--ok); }}
  .detail {{ margin:4px 0 6px; color:var(--muted); font-size:.92rem; }}
  .sug {{ margin:0; font-size:.9rem; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>{e(page_title)}</h1>
  <div class="meta">
    <div><strong>OS:</strong> {e(snapshot.os_name)} ({e(snapshot.pkg_manager)}) · <strong>Desktop:</strong> {e(snapshot.desktop)} ({e(snapshot.session_type)})</div>
    <div><strong>Monitors:</strong> {e(mon_desc)} · <strong>CJK (zh-cn):</strong> {e(zh_m.family if zh_m else 'unknown')} · <strong>crispdesk</strong> v{e(__version__)}</div>
  </div>
  {"".join(cards)}
</div>
</body>
</html>
"""
