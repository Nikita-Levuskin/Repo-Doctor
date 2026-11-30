"""Check that a release tag matches the package version."""

from __future__ import annotations

import ast
import sys
import tomllib
from pathlib import Path


def project_version(pyproject: Path) -> str:
    """Return the PEP 621 project version from ``pyproject.toml``."""
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    return str(data["project"]["version"])


def package_version(package_init: Path) -> str:
    """Return the literal package ``__version__`` without importing the project."""

    tree = ast.parse(package_init.read_text(encoding="utf-8"), filename=str(package_init))
    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if (
            isinstance(target, ast.Name)
            and target.id == "__version__"
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        ):
            return node.value.value
    raise ValueError(f"Literal __version__ was not found in {package_init}")


def validate_versions(tag: str, pyproject: Path, package_init: Path) -> str | None:
    """Return a human-readable mismatch, or ``None`` when all versions agree."""

    metadata_version = project_version(pyproject)
    runtime_version = package_version(package_init)
    if runtime_version != metadata_version:
        return (
            f"Package version {runtime_version!r} does not match "
            f"pyproject.toml version {metadata_version!r}."
        )
    expected_tag = f"v{metadata_version}"
    if tag != expected_tag:
        return f"Release tag {tag!r} does not match package version {expected_tag!r}."
    return None


def main(tag: str) -> int:
    """Validate ``v<version>`` and return a process exit code."""
    error = validate_versions(
        tag,
        Path("pyproject.toml"),
        Path("src/repo_doctor/__init__.py"),
    )
    if error is not None:
        print(error, file=sys.stderr)
        return 1
    print(f"Release tag {tag!r} matches package metadata and runtime version.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: check_release_version.py TAG", file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(main(sys.argv[1]))
