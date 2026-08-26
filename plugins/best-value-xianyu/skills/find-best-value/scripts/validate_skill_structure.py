#!/usr/bin/env python3
"""Dependency-free repository checks that complement Codex quick_validate.py."""

from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).parents[1]
SKILL = ROOT / "SKILL.md"
OPENAI_YAML = ROOT / "agents" / "openai.yaml"


def frontmatter(text: str) -> str:
    if not text.startswith("---\n"):
        raise ValueError("SKILL.md must start with YAML frontmatter")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise ValueError("SKILL.md frontmatter is not closed")
    return text[4:end]


def yaml_scalar(block: str, key: str) -> str:
    match = re.search(rf"(?m)^\s*{re.escape(key)}:\s*(.+?)\s*$", block)
    if not match:
        raise ValueError(f"missing YAML scalar: {key}")
    return match.group(1).strip().strip('"').strip("'")


def validate() -> None:
    text = SKILL.read_text(encoding="utf-8")
    metadata = frontmatter(text)
    name = yaml_scalar(metadata, "name")
    description = yaml_scalar(metadata, "description")
    if name != ROOT.name:
        raise ValueError("skill name must match its folder")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        raise ValueError("skill name must be lowercase hyphen-case")
    if len(name) > 64:
        raise ValueError("skill name exceeds 64 characters")
    if not description:
        raise ValueError("skill description must not be empty")
    if "[TODO" in text or "PLACEHOLDER" in text:
        raise ValueError("unfinished scaffold marker found")

    links = re.findall(r"\]\((references/[^)]+)\)", text)
    missing = [link for link in links if not (ROOT / link).is_file()]
    if missing:
        raise ValueError(f"missing references: {', '.join(missing)}")

    interface = OPENAI_YAML.read_text(encoding="utf-8")
    short = yaml_scalar(interface, "short_description")
    prompt = yaml_scalar(interface, "default_prompt")
    if not 25 <= len(short) <= 64:
        raise ValueError("short_description must contain 25-64 characters")
    if f"${name}" not in prompt:
        raise ValueError("default_prompt must explicitly mention the skill")


def main() -> int:
    validate()
    print("Repository skill structure is valid.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
