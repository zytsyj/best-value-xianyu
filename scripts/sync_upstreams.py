#!/usr/bin/env python3
"""Verify or refresh the integration bundle from explicitly pinned local clones."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins" / "best-value-xianyu"
LOCK_PATH = ROOT / "UPSTREAMS.json"


def mappings(find_root: Path, xianyu_root: Path):
    xianyu_plugin = xianyu_root / "plugins" / "xianyu-price-source"
    return [
        (find_root / "SKILL.md", PLUGIN / "skills" / "find-best-value" / "SKILL.md"),
        (find_root / "agents", PLUGIN / "skills" / "find-best-value" / "agents"),
        (find_root / "evals", PLUGIN / "skills" / "find-best-value" / "evals"),
        (
            find_root / "references",
            PLUGIN / "skills" / "find-best-value" / "references",
        ),
        (find_root / "scripts", PLUGIN / "skills" / "find-best-value" / "scripts"),
        (xianyu_plugin / "server.py", PLUGIN / "server.py"),
        (xianyu_plugin / "xianyu_adapter.py", PLUGIN / "xianyu_adapter.py"),
        (xianyu_plugin / "scripts" / "launch_mcp", PLUGIN / "scripts" / "launch_mcp"),
        (
            xianyu_plugin / "skills" / "xianyu-price-source" / "SKILL.md",
            PLUGIN / "skills" / "xianyu-price-source" / "SKILL.md",
        ),
    ]


def git_output(root: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(root), *arguments],
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def validate_clone(root: Path, expected_commit: str, name: str) -> None:
    if not (root / ".git").exists():
        raise ValueError(f"{name} path is not a Git checkout: {root}")
    head = git_output(root, "rev-parse", "HEAD")
    if head != expected_commit:
        raise ValueError(f"{name} HEAD is {head}, expected pinned {expected_commit}")
    dirty = git_output(root, "status", "--porcelain")
    if dirty:
        raise ValueError(f"{name} checkout has local changes; sync from a clean clone")


def files_under(path: Path) -> Iterable[Path]:
    if path.is_symlink():
        raise ValueError(f"symlink is not allowed in bundled input: {path}")
    if path.is_file():
        yield path
        return
    for candidate in sorted(path.rglob("*")):
        if candidate.is_symlink():
            raise ValueError(f"symlink is not allowed in bundled input: {candidate}")
        if candidate.is_file() and "__pycache__" not in candidate.parts:
            yield candidate


def digest(path: Path) -> str:
    if not path.exists():
        return "missing"
    base = path.parent if path.is_file() else path
    hasher = hashlib.sha256()
    for candidate in files_under(path):
        relative = candidate.relative_to(base).as_posix()
        hasher.update(relative.encode("utf-8"))
        hasher.update(b"\0")
        hasher.update(candidate.read_bytes())
        hasher.update(b"\0")
    return hasher.hexdigest()


def assert_target(target: Path) -> None:
    plugin_root = PLUGIN.resolve()
    resolved = target.resolve()
    try:
        resolved.relative_to(plugin_root)
    except ValueError as exc:
        raise ValueError(f"refusing to write outside plugin root: {target}") from exc


def replace_path(source: Path, target: Path) -> None:
    assert_target(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.is_dir():
        temporary = Path(tempfile.mkdtemp(prefix=f".{target.name}.sync-", dir=target.parent))
        staged = temporary / target.name
        backup = temporary / "previous"
        try:
            shutil.copytree(source, staged)
            if target.exists():
                os.replace(target, backup)
            os.replace(staged, target)
        except Exception:
            if backup.exists() and not target.exists():
                os.replace(backup, target)
            raise
        finally:
            shutil.rmtree(temporary, ignore_errors=True)
    else:
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{target.name}.sync-", dir=target.parent
        )
        os.close(descriptor)
        temporary = Path(temporary_name)
        try:
            shutil.copy2(source, temporary)
            os.replace(temporary, target)
        finally:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--find-best-value-dir", type=Path, required=True)
    parser.add_argument("--xianyu-price-source-dir", type=Path, required=True)
    parser.add_argument(
        "--write",
        action="store_true",
        help="replace only the explicitly mapped bundled paths; default is check-only",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    find_root = args.find_best_value_dir.expanduser().resolve()
    xianyu_root = args.xianyu_price_source_dir.expanduser().resolve()
    validate_clone(find_root, lock["find-best-value"]["commit"], "find-best-value")
    validate_clone(
        xianyu_root,
        lock["xianyu-price-source"]["commit"],
        "xianyu-price-source",
    )

    pairs = mappings(find_root, xianyu_root)
    if args.write:
        for source, target in pairs:
            if not source.exists():
                raise ValueError(f"pinned source path is missing: {source}")
            replace_path(source, target)

    mismatches = []
    for source, target in pairs:
        if digest(source) != digest(target):
            mismatches.append(str(target.relative_to(ROOT)))
    if mismatches:
        raise ValueError("bundled paths differ from pinned upstreams: " + ", ".join(mismatches))
    print("Bundled upstream paths match their pinned clean commits.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
