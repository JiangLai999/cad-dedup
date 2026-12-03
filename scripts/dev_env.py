# -*- coding: utf-8 -*-
"""Make `python -m app...` / `import cad_dedup` work in the active virtualenv.

Writes .pth files pointing at ./backend (which contains both the FastAPI `app`
package and the `cad_dedup` algorithm package). This avoids `pip install -e .`,
which is unreliable inside the DSH Windows sandbox because pip's build isolation
creates temp dirs with restrictive ACLs.

Usage (venv must be active / use the venv interpreter):
    .venv/Scripts/python.exe scripts/dev_env.py
"""
from __future__ import annotations

import sys
import sysconfig
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    backend = (root / "backend").resolve()
    if not backend.is_dir():
        print(f"backend directory not found: {backend}")
        return 1
    if sys.prefix == sys.base_prefix:
        print("WARNING: this does not look like a virtualenv; a .pth file will be written "
              "to the active interpreter's site-packages.")
    site_dir = Path(sysconfig.get_paths()["purelib"])
    site_dir.mkdir(parents=True, exist_ok=True)
    pth = site_dir / "cad_dedup_backend.pth"
    pth.write_text(str(backend) + "\n", encoding="utf-8")
    old = site_dir / "cad_dedup_src.pth"
    if old.exists():
        old.unlink()
    print(f"wrote {pth}")
    print("now try: python -m pytest tests -q   (from backend/)")
    print("        or: uvicorn app.main:app --reload --port 8000  (from backend/)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
