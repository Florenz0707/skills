#!/usr/bin/env python3
"""Create a new skill skeleton from templates/skill/SKILL.md."""

from __future__ import annotations

import re
import sys
from pathlib import Path

KEBAB_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python3 scripts/new-skill.py <kebab-case-name>", file=sys.stderr)
        return 1

    name = sys.argv[1].strip()
    if not KEBAB_RE.match(name):
        print(
            f"Error: invalid skill name '{name}'. Use kebab-case (e.g. my-new-skill).",
            file=sys.stderr,
        )
        return 1

    repo_root = Path(__file__).resolve().parent.parent
    template_path = repo_root / "templates" / "skill" / "SKILL.md"
    target_dir = repo_root / "skills" / name
    target_file = target_dir / "SKILL.md"

    if target_dir.exists():
        print(f"Error: skill already exists at {target_dir}", file=sys.stderr)
        return 1

    if not template_path.is_file():
        print(f"Error: template not found at {template_path}", file=sys.stderr)
        return 1

    content = template_path.read_text(encoding="utf-8").replace("{{NAME}}", name)
    target_dir.mkdir(parents=True, exist_ok=False)
    target_file.write_text(content, encoding="utf-8")

    print(f"Created: {target_file.relative_to(repo_root)}")
    print("Next steps:")
    print(f"  1. Edit {target_file.relative_to(repo_root)}")
    print("  2. Run `make docs` to refresh README.md")
    print("  3. Run `make check` and `make sync`")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
