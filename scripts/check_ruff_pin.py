#!/usr/bin/env python3
"""Fail if ruff's pinned version disagrees across the repo.

Single source of truth: the .ruff-version file at the repo root.
Every other place that names a ruff version must match it exactly, and must
use == rather than a floating >= constraint.

Run locally with: python scripts/check_ruff_pin.py
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
VERSION_FILE = ROOT / ".ruff-version"


def main() -> int:
    if not VERSION_FILE.exists():
        print("error: .ruff-version not found at repo root", file=sys.stderr)
        return 1
    want = VERSION_FILE.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", want):
        print(f"error: .ruff-version holds {want!r}, expected e.g. 0.16.5", file=sys.stderr)
        return 1

    problems: list[str] = []
    seen = 0

    def rel(path: pathlib.Path) -> str:
        return path.relative_to(ROOT).as_posix()

    # requirements-style files
    for name in ("requirements-dev.txt", "requirements.txt", "requirements-test.txt"):
        path = ROOT / name
        if not path.exists():
            continue
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            match = re.match(r"\s*ruff\s*([<>=!~]+)\s*([0-9][\w.]*)", line)
            if not match:
                continue
            seen += 1
            if match.group(1) != "==" or match.group(2) != want:
                problems.append(f"{rel(path)}:{lineno}: {line.strip()!r} should be ruff=={want}")

    # pyproject dependency groups
    pyproject = ROOT / "pyproject.toml"
    if pyproject.exists():
        for lineno, line in enumerate(pyproject.read_text(encoding="utf-8").splitlines(), 1):
            for match in re.finditer(r"[\"']ruff\s*([<>=!~]+)\s*([0-9][\w.]*)[\"']", line):
                seen += 1
                if match.group(1) != "==" or match.group(2) != want:
                    problems.append(
                        f"{rel(pyproject)}:{lineno}: {match.group(0)} should be \"ruff=={want}\""
                    )

    # pre-commit hook revision
    precommit = ROOT / ".pre-commit-config.yaml"
    if precommit.exists():
        text = precommit.read_text(encoding="utf-8")
        for match in re.finditer(r"ruff-pre-commit\s*\r?\n\s*rev:\s*v?([0-9][\w.]*)", text):
            seen += 1
            if match.group(1) != want:
                problems.append(
                    f"{rel(precommit)}: ruff-pre-commit rev v{match.group(1)} should be v{want}"
                )

    # inline installs inside GitHub Actions workflows
    workflows = ROOT / ".github" / "workflows"
    if workflows.is_dir():
        for path in sorted(workflows.glob("*.y*ml")):
            for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                for match in re.finditer(r"\bruff\s*([<>=!~]+)\s*([0-9][\w.]*)", line):
                    seen += 1
                    if match.group(1) != "==" or match.group(2) != want:
                        problems.append(
                            f"{rel(path)}:{lineno}: {match.group(0)} should be ruff=={want}"
                        )

    if problems:
        print(f"ruff pin drift -- .ruff-version says {want}:")
        for problem in problems:
            print(f"  {problem}")
        print()
        print("Update every location above, or change .ruff-version if the bump is intended.")
        return 1

    print(f"ruff pin consistent at {want} ({seen} location(s) checked)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())