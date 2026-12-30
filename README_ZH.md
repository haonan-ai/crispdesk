# crispdesk

[English](README.md) | **简体中文**

[![PyPI](https://img.shields.io/pypi/v/crispdesk.svg)](https://pypi.org/project/crispdesk/)
[![CI](https://github.com/haonan-ai/crispdesk/actions/workflows/ci.yml/badge.svg)](https://github.com/haonan-ai/crispdesk/actions/workflows/ci.yml)
[![Release](https://github.com/haonan-ai/crispdesk/actions/workflows/release.yml/badge.svg)](https://github.com/haonan-ai/crispdesk/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776ab.svg)](pyproject.toml)
[![零依赖](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](pyproject.toml)

**零依赖的 Linux 高分屏分数缩放模糊 & 中文字体渲染/日文字形劫持体检医生、一键无损修复、离线清晰度验真卡与 SHA-256 回滚工具。**

原生支持 **Ubuntu / Debian（`apt`）、Arch / CachyOS（`pacman`）、Fedora / Atomic（`dnf` / `rpm-ostree`）、openSUSE（`zypper`）**，覆盖 GNOME、KDE Plasma 6、Hyprland 与 Sway。

![crispdesk Ubuntu 24.04 实机前后对比终端演示](https://raw.githubusercontent.com/haonan-ai/crispdesk/main/assets/demo.svg)

---

## 为什么做 `crispdesk`？

装完 Linux 桌面最劝退的两件事，一是打不出中文（参见姊妹工具 [`imedoc`](https://github.com/haonan-ai/imedoc)），二是 **2K/4K 高分屏糊成马赛克 + 中文字体发虚、异体字错乱**：

1. **GNOME 125% / 150% / 175% 分数缩放发糊**：默认未开 `xwayland-native-scaling`，加上 VS Code、Cursor、Chrome、Edge、Obsidian、Discord、Slack、飞书、QQ 等 Electron/Chromium 应用默认跑在 XWayland，画面像 720p 强行拉伸。
2. **中文字形被 `Noto Sans CJK JP` 劫持**：即使在全新的 Ubuntu 24.04 上，英文 Locale 或未显式标 `lang="zh-CN"` 的界面也会优先回退到日文 `Noto Sans CJK JP`，导致「直、骨、复、关、门」等常用字显示成怪异日文字形。
3. **点阵锯齿、错配抗锯齿与 Flatpak 孤岛**：网上教程动辄让你手工改 `gsettings`、`environment.d`、`argv.json`、`fonts.conf` XML 和 `flatpak override`，抄错一个标签整台电脑字体发虚还难还原。

`crispdesk` 把这 **28 类高频坑（`CD001`–`CD028`，覆盖 28 款常见桌面应用）**做成一个纯 Python 3 标准库 CLI：**1 秒只读体检（`doctor` / `--html`）→ 物理 DPI 与最佳缩放比例测算（`calc`）→ Diff 预览（`fix --dry-run`）→ 用户态一键修复（`fix`）→ 浏览器离线字形与 DPR 验真卡（`preview`）→ SHA-256 原子回滚（`restore latest`）**。

---

## 30 秒上手（≤ 3 条命令）

```bash
# 1. 纯只读 28 项体检（不修改任何文件；加 --html report.html 导出离线报告）
uvx crispdesk doctor

# 2. 预览将要修改的精确 Diff 与命令，确认后一键无损修复
uvx crispdesk fix --dry-run
uvx crispdesk fix

# 3. 生成并在浏览器打开离线清晰度 +「直/骨/复/关/门」异体字验真卡（也可用 `uvx crispdesk calc 3840x2160 27` 算推荐缩放比）
uvx crispdesk preview --open

# 随时字节级无损还原所有配置与 gsettings
uvx crispdesk restore latest
```

也可以直接下载单文件可执行包 `crispdesk.pyz`、一行 `install.sh`、`.deb` 包或直接从 GitHub 运行：

```bash
# 单文件零安装运行（无需 uv/pip，仅需 Python 3.10+）
curl -fsSLO https://github.com/haonan-ai/crispdesk/releases/latest/download/crispdesk.pyz
python3 crispdesk.pyz doctor

# 一行用户态安装至 ~/.local/bin/crispdesk（天然绕过 Ubuntu 24.04 PEP 668）
curl -fsSL https://raw.githubusercontent.com/haonan-ai/crispdesk/main/install.sh | bash

# 或直接通过 uvx 从 GitHub 运行最新版
uvx --from git+https://github.com/haonan-ai/crispdesk crispdesk doctor
```

---

## 安全边界（绝不乱改系统文件）

- **绝不触碰 `/usr/share/applications/` 或 `/etc/fonts/`**：全部写入严格限定在用户主目录（`~/.config/fontconfig/conf.d/64-crispdesk-cjk.conf`、`~/.config/environment.d/65-crispdesk.conf`、`~/.vscode/argv.json`、`~/.local/share/applications/`）。
- **绝不夹带闭源 Windows/macOS 商业字体**：仅将网页/文档常用的 `Microsoft YaHei`、`PingFang SC`、`SimSun` 映射为本机已安装的开源高清字体（如 `Noto Sans CJK SC`、`HarmonyOS Sans SC` 等）。
- 每次 `crispdesk fix` 前均自动生成带 SHA-256 校验与 `gsettings` 原值记录的快照，随时 `crispdesk restore latest` 无损撤销。

## Linux 桌面装机第一天姊妹工具（三件套）

- **[`imedoc`](https://github.com/haonan-ai/imedoc)** — 零依赖 Linux 中文输入法体检（27 条规则）、自由组合 Fcitx5/IBus + Rime 安装与本地 Web UI（`imedoc ui`）、34 款应用兼容修复与 SHA-256 回滚；
- **[`dualbootdoc`](https://github.com/haonan-ai/dualbootdoc)** — 零依赖 Windows + Linux 双系统与笔记本休眠只读体检工具（25 条只读规则：8 小时时间差、NTFS 快速启动锁盘、BitLocker、GRUB/`systemd-boot`/UEFI `BootOrder`、蓝牙重配对、`s2idle`/合盖/NVIDIA 休眠）+ 安全 Windows `.reg` 生成器。

## 开源协议

MIT License — 详见 [LICENSE](LICENSE)。
