#!/usr/bin/env python3
"""Zip each skill folder into dist/<skill>.zip for upload (e.g. claude.ai Settings > Capabilities > Skills)."""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    for skill in sorted(p for p in (ROOT / "skills").iterdir() if (p / "SKILL.md").is_file()):
        target = dist / f"{skill.name}.zip"
        with zipfile.ZipFile(target, "w") as zf:
            for f in sorted(skill.rglob("*")):
                if f.is_file() and "__pycache__" not in f.parts:
                    entry = zipfile.ZipInfo(f.relative_to(skill.parent).as_posix())
                    entry.create_system = 3
                    entry.external_attr = (0o100755 if f.suffix == ".py" else 0o100644) << 16
                    zf.writestr(entry, f.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
        print(f"wrote {target.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
