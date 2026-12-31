"""Command-line interface for crispdesk."""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from pathlib import Path

from crispdesk import __version__
from crispdesk.backup import list_snapshots, restore_snapshot
from crispdesk.calc import calculate_hidpi, render_calc_report
from crispdesk.doctor import render_doctor_html, render_doctor_markdown, render_doctor_report, run_diagnostics
from crispdesk.fixer import apply_fixes, plan_fixes, render_fix_plan
from crispdesk.i18n import pick, resolve_lang
from crispdesk.preview import write_preview_html
from crispdesk.probe import DisplayProbe
from crispdesk.webui import create_server as create_webui_server


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="crispdesk",
        description=(
            "Zero-dependency Linux HiDPI fractional scaling & CJK font rendering doctor, "
            "one-command fixer, visual sharpness check card, and SHA-256 rollback CLI."
        ),
    )
    parser.add_argument("--version", action="version", version=f"crispdesk {__version__}")
    parser.add_argument("--lang", choices=("en", "zh"), default=None, help="Output language (auto-detected by default)")
    sub = parser.add_subparsers(dest="command")

    def _add_lang(p: argparse.ArgumentParser) -> None:
        p.add_argument("--lang", choices=("en", "zh"), default=argparse.SUPPRESS, help="Output language (en|zh)")

    # 1. doctor
    p_doc = sub.add_parser("doctor", help="Read-only 26-rule HiDPI scaling & CJK font rendering health check.")
    _add_lang(p_doc)
    p_doc.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    p_doc.add_argument("--markdown", "--md", action="store_true", help="Emit GitHub-Flavored Markdown table (great for issues/forums)")
    p_doc.add_argument("--html", metavar="PATH", help="Write self-contained strict-CSP offline HTML diagnostic report")

    # 2. fix
    p_fix = sub.add_parser("fix", help="Fix blurry fractional scaling, Electron/VS Code Wayland flags, and CJK Fontconfig.")
    _add_lang(p_fix)
    p_fix.add_argument(
        "--profile",
        choices=("auto", "hidpi", "1080p"),
        default="auto",
        help="Target display rendering profile: auto (default), hidpi (grayscale AA), or 1080p (rgb subpixel AA)",
    )
    p_fix.add_argument("--dry-run", action="store_true", help="Preview exact diffs and commands without modifying files")
    p_fix.add_argument("--no-fonts", action="store_true", help="Skip Fontconfig and Flatpak font sync")
    p_fix.add_argument("--no-apps", action="store_true", help="Skip VS Code argv.json and .desktop Wayland overrides")
    p_fix.add_argument("--no-scaling", action="store_true", help="Skip GNOME Mutter & environment.d scaling rules")
    p_fix.add_argument("--json", action="store_true", help="Emit machine-readable JSON result")

    # 3. preview
    p_prev = sub.add_parser("preview", help="Generate an offline HTML Visual Sharpness & CJK Glyph Check Card.")
    _add_lang(p_prev)
    p_prev.add_argument("--out", default="crispdesk-preview.html", help="Output HTML path (default: crispdesk-preview.html)")
    p_prev.add_argument("--open", dest="open_browser", action="store_true", help="Open generated check card in default browser")

    # 4. restore
    p_rest = sub.add_parser("restore", help="List or atomically restore SHA-256 verified backup snapshots.")
    _add_lang(p_rest)
    p_rest.add_argument("snapshot_id", nargs="?", default="latest", help="Snapshot ID or 'latest' (default: latest)")
    p_rest.add_argument("--list", action="store_true", help="List available backup snapshots")
    p_rest.add_argument("--json", action="store_true", help="Emit machine-readable JSON")

    # 5. calc
    p_calc = sub.add_parser("calc", help="Calculate physical PPI & optimal Linux integer/fractional HiDPI scaling.")
    _add_lang(p_calc)
    p_calc.add_argument("resolution", help="Physical monitor resolution, e.g. 3840x2160 or 2880x1800")
    p_calc.add_argument("inches", type=float, help="Monitor diagonal size in inches, e.g. 27 or 14")
    p_calc.add_argument("--de", choices=("gnome", "kde", "hyprland", "sway", "x11"), default="gnome", help="Target desktop environment")
    p_calc.add_argument("--json", action="store_true", help="Emit machine-readable JSON")

    # 6. ui
    p_ui = sub.add_parser("ui", help="Launch zero-dependency local Web UI (diagnostics, visual test card, PPI calculator, fix diff preview).")
    _add_lang(p_ui)
    p_ui.add_argument("--host", default="127.0.0.1", help="Loopback bind address (default: 127.0.0.1)")
    p_ui.add_argument("--port", type=int, default=0, help="Port to listen on (0 = auto ephemeral port)")
    p_ui.add_argument("--no-open", action="store_true", help="Do not automatically open the browser")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    lang = resolve_lang(args.lang)

    if not args.command:
        parser.print_help()
        return 0

    try:
        if args.command == "doctor":
            snap = DisplayProbe().collect()
            findings = run_diagnostics(snap)
            if args.html:
                out_html = Path(args.html).expanduser()
                out_html.parent.mkdir(parents=True, exist_ok=True)
                out_html.write_text(render_doctor_html(snap, findings, lang=lang), encoding="utf-8")
            if args.json:
                print(
                    json.dumps(
                        {
                            "version": __version__,
                            "system": snap.to_dict(),
                            "findings": [f.to_dict(lang=lang) for f in findings],
                        },
                        indent=2,
                        ensure_ascii=False,
                    )
                )
            elif args.markdown:
                print(render_doctor_markdown(snap, findings, lang=lang))
            else:
                print(render_doctor_report(snap, findings, lang=lang))
                if args.html:
                    print(pick(lang, f"\nOffline HTML report written to: {Path(args.html).resolve()}", f"\n离线 HTML 报告已保存至：{Path(args.html).resolve()}"))
            return 0

        if args.command == "fix":
            snap = DisplayProbe().collect()
            file_actions, cmd_actions = plan_fixes(
                snap,
                profile=args.profile,
                include_fonts=not args.no_fonts,
                include_apps=not args.no_apps,
                include_scaling=not args.no_scaling,
            )
            if args.dry_run:
                if args.json:
                    print(
                        json.dumps(
                            {
                                "dry_run": True,
                                "files": [str(fa.target_path) for fa in file_actions],
                                "commands": [list(ca.command) for ca in cmd_actions],
                            },
                            indent=2,
                            ensure_ascii=False,
                        )
                    )
                else:
                    print(render_fix_plan(file_actions, cmd_actions, lang=lang, show_diff=True))
                return 0

            res = apply_fixes(file_actions, cmd_actions, home_dir=snap.home_dir)
            if args.json:
                print(json.dumps(res, indent=2, ensure_ascii=False))
            else:
                if not res["applied"]:
                    print(pick(lang, "Already optimal — zero changes needed.", "当前配置已是最佳状态，无需改动。"))
                else:
                    print(
                        pick(
                            lang,
                            f"Applied {res['files_written']} file update(s) & {res['commands_run']} command(s). Backup snapshot: {res['snapshot_id']}",
                            f"已完成 {res['files_written']} 项文件写入与 {res['commands_run']} 条系统命令。备份快照：{res['snapshot_id']}",
                        )
                    )
                    warnings_list = res.get("warnings")
                    if isinstance(warnings_list, list):
                        for w in warnings_list:
                            print(f"  WARN: {w}")
                    print(
                        pick(
                            lang,
                            "Log out and log back in (or restart browsers/VS Code) to see crisp scaling & CJK glyphs. Undo anytime: `crispdesk restore latest`.",
                            "注销并重新登录（或重启浏览器 / VS Code）即可生效；如需无损撤销请运行：`crispdesk restore latest`。",
                        )
                    )
            return 0

        if args.command == "preview":
            snap = DisplayProbe().collect()
            out_path = write_preview_html(snap, Path(args.out))
            print(
                pick(
                    lang,
                    f"Offline visual sharpness check card written to: {out_path.resolve()}",
                    f"离线清晰度与中文字形验真卡已生成：{out_path.resolve()}",
                )
            )
            if args.open_browser:
                webbrowser.open(out_path.resolve().as_uri())
            return 0

        if args.command == "calc":
            calc_res = calculate_hidpi(args.resolution, args.inches, de=args.de)
            if args.json:
                print(json.dumps(calc_res.to_dict(), indent=2, ensure_ascii=False))
            else:
                print(render_calc_report(calc_res, lang=lang))
            return 0

        if args.command == "ui":
            srv = create_webui_server(host=args.host, port=args.port, lang=lang)
            actual_port = srv.server_address[1]
            url = f"http://{args.host}:{actual_port}"
            print(
                pick(
                    lang,
                    f"crispdesk v{__version__} local Web UI running at {url} (Ctrl+C to stop)",
                    f"crispdesk v{__version__} 本地 Web UI 已启动：{url}（按 Ctrl+C 停止）",
                )
            )
            if not args.no_open:
                webbrowser.open(url)
            try:
                srv.serve_forever()
            except KeyboardInterrupt:
                print(pick(lang, "\nStopped crispdesk Web UI.", "\n已停止 crispdesk Web UI。"))
            finally:
                srv.server_close()
            return 0

        if args.command == "restore":
            if args.list:
                snaps = list_snapshots()
                if args.json:
                    print(json.dumps(snaps, indent=2, ensure_ascii=False))
                elif not snaps:
                    print(pick(lang, "No crispdesk backup snapshots found.", "暂无 crispdesk 备份快照。"))
                else:
                    for s in snaps:
                        print(
                            f"  {s['snapshot_id']}  |  {s['created_at']}  |  "
                            f"{s['file_count']} file(s), {s['gsettings_count']} gsettings"
                        )
                return 0
            res = restore_snapshot(args.snapshot_id)
            if args.json:
                print(json.dumps(res, indent=2, ensure_ascii=False))
            else:
                print(
                    pick(
                        lang,
                        f"Restored snapshot {res['snapshot_id']}: {res['restored_files']} restored, {res['removed_files']} removed, {res['restored_gsettings']} gsettings reverted (SHA-256 verified).",
                        f"已无损回滚快照 {res['snapshot_id']}：还原 {res['restored_files']} 个文件、移除 {res['removed_files']} 个新增文件、恢复 {res['restored_gsettings']} 项 gsettings（SHA-256 校验通过）。",
                    )
                )
            return 0

    except (FileNotFoundError, ValueError, PermissionError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0
