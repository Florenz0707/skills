#!/usr/bin/env python3
"""Validate all skills under skills/ with zero third-party dependencies."""

from __future__ import annotations

import re
import sys
from pathlib import Path

KEBAB_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")

LOCAL_PATH_PATTERNS = [
    (re.compile(r"/Users/[A-Za-z0-9._-]+/"), "hardcoded macOS home path (/Users/...)"),
    (re.compile(r"/home/[A-Za-z0-9._-]+/"), "hardcoded Linux home path (/home/...)"),
    (re.compile(r"[A-Za-z]:\\Users\\"), "hardcoded Windows home path (C:\\Users\\...)"),
]

SECRET_PATTERNS = [
    (re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b"), "GitHub token"),
    (re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"), "API secret key (sk-...)"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS access key"),
    (
        re.compile(r"https://open\.feishu\.cn/open-apis/bot/v2/hook/[0-9a-f-]{20,}"),
        "Feishu webhook secret URL",
    ),
]

TEXT_EXTENSIONS = {
    ".md", ".txt", ".sh", ".bash", ".zsh", ".py", ".js", ".ts",
    ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg",
}


def parse_frontmatter(text: str) -> tuple[dict[str, str], str] | None:
    """Parse minimal YAML frontmatter (single-line and block scalars)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None

    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return None

    fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :])
    data: dict[str, str] = {}

    i = 0
    while i < len(fm_lines):
        raw = fm_lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if ":" not in raw or raw.startswith((" ", "\t")):
            i += 1
            continue

        key, val = raw.split(":", 1)
        key = key.strip()
        val = val.strip()

        if val in ("|", ">", "|-", ">-"):
            block: list[str] = []
            i += 1
            while i < len(fm_lines):
                nxt = fm_lines[i]
                if nxt.startswith((" ", "\t")) or not nxt.strip():
                    block.append(nxt.strip())
                    i += 1
                else:
                    break
            joiner = "\n" if val.startswith("|") else " "
            data[key] = joiner.join(part for part in block if part).strip()
            continue

        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            val = val[1:-1]
        data[key] = val.strip()
        i += 1

    return data, body


def scan_file_contents(file_path: Path, rel_label: str, errors: list[str]) -> None:
    try:
        content = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return

    for lineno, line in enumerate(content.splitlines(), start=1):
        if "validate: ignore" in line:
            continue
        for regex, desc in LOCAL_PATH_PATTERNS:
            if regex.search(line):
                errors.append(f"{rel_label}:{lineno}: {desc}")
        for regex, desc in SECRET_PATTERNS:
            if regex.search(line):
                errors.append(f"{rel_label}:{lineno}: potential {desc}")


def check_markdown_links(md_path: Path, skill_dir: Path, repo_root: Path, errors: list[str]) -> None:
    content = md_path.read_text(encoding="utf-8")
    rel_md = md_path.relative_to(repo_root)
    in_code_block = False

    for lineno, line in enumerate(content.splitlines(), start=1):
        if line.strip().startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            continue

        for match in MD_LINK_RE.finditer(line):
            target = match.group(1).strip()
            if not target or target.startswith(("#", "http://", "https://", "mailto:", "file://")):
                continue
            target_path = target.split("#", 1)[0].split("?", 1)[0].strip()
            if not target_path:
                continue
            resolved = (md_path.parent / target_path).resolve()
            if not resolved.exists():
                errors.append(f"{rel_md}:{lineno}: broken relative link '{target}'")
            elif skill_dir.resolve() not in resolved.parents and resolved != skill_dir.resolve():
                errors.append(
                    f"{rel_md}:{lineno}: relative link escapes skill directory '{target}'"
                )


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    skills_dir = repo_root / "skills"

    if not skills_dir.is_dir():
        print("Error: skills/ directory not found.", file=sys.stderr)
        return 1

    skill_dirs = sorted(
        p for p in skills_dir.iterdir() if p.is_dir() and not p.name.startswith(".")
    )

    if not skill_dirs:
        print("OK: 0 skills found in skills/ (empty skeleton).")
        return 0

    errors: list[str] = []
    seen_names: dict[str, Path] = {}

    for skill_dir in skill_dirs:
        rel_dir = skill_dir.relative_to(repo_root)
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            errors.append(f"{rel_dir}: missing required SKILL.md")
            continue

        text = skill_md.read_text(encoding="utf-8")
        parsed = parse_frontmatter(text)
        if parsed is None:
            errors.append(f"{rel_dir}/SKILL.md: missing or unclosed YAML frontmatter (---)")
            continue

        meta, _ = parsed
        name = meta.get("name", "")
        desc = meta.get("description", "")

        if not name:
            errors.append(f"{rel_dir}/SKILL.md: frontmatter missing 'name'")
        else:
            if not KEBAB_RE.match(name):
                errors.append(
                    f"{rel_dir}/SKILL.md: 'name' ({name}) must be kebab-case"
                )
            if name != skill_dir.name:
                errors.append(
                    f"{rel_dir}/SKILL.md: 'name' ({name}) does not match directory ({skill_dir.name})"
                )
            if name in seen_names:
                errors.append(
                    f"{rel_dir}/SKILL.md: duplicate skill name '{name}' (already in {seen_names[name]})"
                )
            else:
                seen_names[name] = rel_dir

        if not desc:
            errors.append(f"{rel_dir}/SKILL.md: frontmatter missing 'description'")

        check_markdown_links(skill_md, skill_dir, repo_root, errors)

        for file_path in sorted(skill_dir.rglob("*")):
            if not file_path.is_file():
                continue
            if file_path.suffix.lower() in TEXT_EXTENSIONS or file_path.name == "Makefile":
                scan_file_contents(file_path, str(file_path.relative_to(repo_root)), errors)

    if errors:
        print(f"Validation failed with {len(errors)} error(s):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"OK: validated {len(skill_dirs)} skill(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
