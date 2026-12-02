# -*- coding: utf-8 -*-
"""Make `python -m cad_dedup...` work in the active virtualenv.

Writes a .pth file pointing at ./src into the venv's site-packages. This avoids
`pip install -e .`, which is unreliable inside the DSH Windows sandbox because
pip's build isolation creates temp dirs with restrictive ACLs.

Usage (venv must be active / use the venv interpreter):
    .venv/Scripts/python.exe scripts/dev_env.py
"""
from __future__ import annotations

import sys
import sysconfig
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    src = (root / "src").resolve()
    if not src.is_dir():
        print(f"src directory not found: {src}")
        return 1
    if sys.prefix == sys.base_prefix:
        print("WARNING: this does not look like a virtualenv; a .pth file will be written "
              "to the active interpreter's site-packages.")
    site_dir = Path(sysconfig.get_paths()["purelib"])
    site_dir.mkdir(parents=True, exist_ok=True)
    pth = site_dir / "cad_dedup_src.pth"
    pth.write_text(str(src) + "\n", encoding="utf-8")
    print(f"wrote {pth}")
    print("now try: python -m cad_dedup.cli inspect data/synthetic")
    return 0


if __name__ == "__main__":
    sys.exit(main())
