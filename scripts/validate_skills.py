#!/usr/bin/env python3
"""Validate every skills/*/SKILL.md.

Checks: YAML front matter with `name` and `description`; name matches the
folder, is kebab-case, <= 64 chars and avoids reserved words; description is
non-empty, <= 1024 chars and has no angle brackets; body is not too long; and
every `references/...` or `scripts/...` path mentioned in the skill exists.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
PATH_RE = re.compile(r"`((?:references|scripts)/[^`\s]+?)`")
MAX_BODY_LINES = 500


def parse_front_matter(text: str) -> tuple[dict[str, str], str] | None:
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---\n", 4)
    if end == -1:
        return None
    fields = {}
    for line in text[4:end].splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip().strip('"').strip("'")
    return fields, text[end + 5:]


def check(skill_dir: Path) -> list[str]:
    errors = []
    md = skill_dir / "SKILL.md"
    parsed = parse_front_matter(md.read_text(encoding="utf-8"))
    if parsed is None:
        return [f"{md}: missing or malformed front matter"]
    fields, body = parsed
    name, desc = fields.get("name", ""), fields.get("description", "")
    if name != skill_dir.name:
        errors.append(f"{md}: name '{name}' does not match folder '{skill_dir.name}'")
    if not NAME_RE.match(name) or len(name) > 64:
        errors.append(f"{md}: name must be kebab-case and <= 64 chars")
    if any(w in name for w in ("claude", "anthropic")):
        errors.append(f"{md}: name must not contain reserved words")
    if not desc:
        errors.append(f"{md}: description is empty")
    if len(desc) > 1024:
        errors.append(f"{md}: description is {len(desc)} chars (max 1024)")
    if "<" in desc or ">" in desc:
        errors.append(f"{md}: description must not contain angle brackets")
    if body.count("\n") > MAX_BODY_LINES:
        errors.append(f"{md}: body longer than {MAX_BODY_LINES} lines; move detail to references/")
    for ref in PATH_RE.findall(body):
        ref = ref.rstrip(".,;:)")
        if "<" in ref or "*" in ref:
            continue
        if not (skill_dir / ref).exists():
            errors.append(f"{md}: referenced path '{ref}' does not exist")
    return errors


def main() -> int:
    skills = sorted(p for p in (ROOT / "skills").iterdir() if p.is_dir())
    errors = [e for s in skills for e in check(s)]
    for e in errors:
        print(e)
    print(f"{len(skills)} skills checked, {len(errors)} problems")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
