"""`python -m corpus_architect` — the console surface (P1)."""

from __future__ import annotations

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
