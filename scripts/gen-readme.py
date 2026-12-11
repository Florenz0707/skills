#!/usr/bin/env python3
"""Generate or verify the Skills index table in README.md."""

from __future__ import annotations

import sys
from pathlib import Path

from validate import parse_frontmatter

START_MARKER = "<!-- SKILLS_TABLE_START -->"
END_MARKER = "<!-- SKILLS_TABLE_END -->"


def build_table(repo_root: Path) -> str:
    skills_dir = repo_root / "skills"
    rows: list[tuple[str, str, str]] = []

    if skills_dir.is_dir():
        for skill_dir in sorted(skills_dir.iterdir()):
            if not skill_dir.is_dir() or skill_dir.name.startswith("."):
                continue
            skill_md = skill_dir / "SKILL.md"
            if not skill_md.is_file():
                continue
            parsed = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
            if not parsed:
                continue
            meta, _ = parsed
            name = meta.get("name", skill_dir.name)
            desc = meta.get("description", "").replace("|", "\\|").replace("\n", " ").strip()
            rel_link = f"skills/{skill_dir.name}/SKILL.md"
            rows.append((name, rel_link, desc))

    if not rows:
        return "_暂无自研 skill，运行 `make new NAME=my-skill` 创建第一个。_"

    lines = [
        "| Skill | 说明 |",
        "| :--- | :--- |",
    ]
    for name, rel_link, desc in rows:
        lines.append(f"| [`{name}`]({rel_link}) | {desc} |")
    return "\n".join(lines)


def main() -> int:
    check_only = "--check" in sys.argv[1:]
    repo_root = Path(__file__).resolve().parent.parent
    readme_path = repo_root / "README.md"

    if not readme_path.is_file():
        print("Error: README.md not found.", file=sys.stderr)
        return 1

    content = readme_path.read_text(encoding="utf-8")
    if START_MARKER not in content or END_MARKER not in content:
        print(
            f"Error: README.md must contain {START_MARKER} and {END_MARKER}.",
            file=sys.stderr,
        )
        return 1

    before, rest = content.split(START_MARKER, 1)
    _, after = rest.split(END_MARKER, 1)
    table = build_table(repo_root)
    updated = f"{before}{START_MARKER}\n{table}\n{END_MARKER}{after}"

    if check_only:
        if updated != content:
            print(
                "Error: README.md skills table is out of date. Run `make docs`.",
                file=sys.stderr,
            )
            return 1
        print("OK: README.md skills table is up to date.")
        return 0

    if updated != content:
        readme_path.write_text(updated, encoding="utf-8")
        print("Updated README.md skills table.")
    else:
        print("README.md skills table is already up to date.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
