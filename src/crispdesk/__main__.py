"""Module entry point for `python3 -m crispdesk`."""

from __future__ import annotations

import sys

from crispdesk.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
