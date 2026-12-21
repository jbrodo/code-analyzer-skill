#!/usr/bin/env python3
"""Copy the shared references and scripts into every skill.

Each skill must be self-contained (skills are installed one folder at a time),
so the files under shared/ are copied into each skill (SKILL_FILES: only into
the skills listed). Edit shared/, then run:

    python3 scripts/sync_shared.py          # write copies
    python3 scripts/sync_shared.py --check  # exit 1 if any copy is stale (CI)
"""
from __future__ import annotations

import argparse
import filecmp
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED = ROOT / "shared"
SKILLS = ROOT / "skills"

# source (relative to shared/) -> destination (relative to each skill)
MAPPING = {
    "languages": "references/languages",
    "severity-rubric.md": "references/severity-rubric.md",
    "report-format.md": "references/report-format.md",
    "scripts/detect_stack.py": "scripts/detect_stack.py",
}

# source (relative to shared/) -> skills that also ship it, at the same path
SKILL_FILES = {
    "scripts/dependency_graph.py": ["smell-and-security-check", "architectural-debt-index"],
}


def planned_copies() -> list[tuple[Path, Path]]:
    pairs = []
    for skill in sorted(p for p in SKILLS.iterdir() if (p / "SKILL.md").is_file()):
        for src_rel, dst_rel in MAPPING.items():
            src = SHARED / src_rel
            dst = skill / dst_rel
            if src.is_dir():
                for f in sorted(src.rglob("*")):
                    if f.is_file():
                        pairs.append((f, dst / f.relative_to(src)))
            else:
                pairs.append((src, dst))
    for src_rel, skills in SKILL_FILES.items():
        for name in skills:
            pairs.append((SHARED / src_rel, SKILLS / name / src_rel))
    return pairs


def stale_extra_files() -> list[Path]:
    """Files in a synced languages/ folder that no longer exist in shared/."""
    extra = []
    for skill in SKILLS.iterdir():
        dst = skill / "references" / "languages"
        if dst.is_dir():
            for f in dst.rglob("*"):
                if f.is_file() and not (SHARED / "languages" / f.relative_to(dst)).exists():
                    extra.append(f)
    return extra


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    stale = [(s, d) for s, d in planned_copies() if not d.exists() or not filecmp.cmp(s, d, shallow=False)]
    extra = stale_extra_files()
    if args.check:
        for _, d in stale:
            print(f"stale: {d.relative_to(ROOT)}")
        for f in extra:
            print(f"extra: {f.relative_to(ROOT)}")
        if stale or extra:
            print("run: python3 scripts/sync_shared.py", file=sys.stderr)
            return 1
        print("shared files in sync")
        return 0
    for s, d in stale:
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(s, d)
        print(f"copied {s.relative_to(ROOT)} -> {d.relative_to(ROOT)}")
    for f in extra:
        f.unlink()
        print(f"removed {f.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
