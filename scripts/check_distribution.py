"""Verify extracted ZIPs or install each skill in an empty project using the skills CLI."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from validate_skills import ROOT, check


def verify(src, installed):
    errors = check(installed)
    for path in src.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            copy = installed / path.relative_to(src)
            if not copy.is_file() or path.read_bytes() != copy.read_bytes():
                errors.append(f"missing or changed: {copy}")
    if errors:
        raise ValueError(errors)
    subprocess.run([sys.executable, "-I", installed / "scripts/detect_stack.py", installed],
                   cwd=installed, stdout=subprocess.DEVNULL, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", help="skills npm version instead of ZIP archives")
    args = parser.parse_args()
    skills = sorted(p.parent for p in (ROOT / "skills").glob("*/SKILL.md"))
    if not skills:
        raise ValueError("no skills found")
    if args.cli:
        command = ["npx", "-y", f"skills@{args.cli}", "add", str(ROOT)]
        os.environ.update(DISABLE_TELEMETRY="1", DO_NOT_TRACK="1")
        inventory = subprocess.run([*command, "--list"], capture_output=True, text=True, check=True)
        for skill in skills:
            if skill.name not in inventory.stdout + inventory.stderr:
                raise ValueError(f"undiscoverable skill: {skill.name}")
    for skill in skills:
        with tempfile.TemporaryDirectory() as tmp:
            if args.cli:
                subprocess.run([*command, "--skill", skill.name, "-a", "claude-code", "-y", "--copy"],
                               cwd=tmp, check=True)
                parent = Path(tmp) / ".claude/skills"
                if {p.name for p in parent.iterdir()} != {skill.name}:
                    raise ValueError(f"unexpected installation alongside {skill.name}")
            else:
                parent = Path(tmp)
                with zipfile.ZipFile(ROOT / "dist" / f"{skill.name}.zip") as archive:
                    names = archive.namelist()
                    expected = {p.relative_to(skill.parent).as_posix() for p in skill.rglob("*")
                                if p.is_file() and "__pycache__" not in p.parts}
                    if set(names) != expected or len(names) != len(expected) or archive.testzip():
                        raise ValueError(f"invalid archive for {skill.name}")
                    archive.extractall(parent)
            verify(skill, parent / skill.name)
            print(f"verified {skill.name}")


if __name__ == "__main__":
    main()
