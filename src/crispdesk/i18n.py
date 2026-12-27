"""Bilingual (English / Simplified Chinese) language auto-detection helper."""

from __future__ import annotations

import os


def resolve_lang(override: str | None = None, env: dict[str, str] | None = None) -> str:
    if override in {"en", "zh"}:
        return override
    environ = os.environ if env is None else env
    for key in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        val = (environ.get(key) or "").lower()
        if val.startswith("zh"):
            return "zh"
    return "en"


def pick(lang: str, en: str, zh: str) -> str:
    return zh if lang == "zh" else en
