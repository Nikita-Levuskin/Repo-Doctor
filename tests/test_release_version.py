from __future__ import annotations

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "check_release_version.py"
SPEC = importlib.util.spec_from_file_location("check_release_version", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
release_version = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release_version)


def _version_files(tmp_path: Path, metadata: str, runtime: str) -> tuple[Path, Path]:
    pyproject = tmp_path / "pyproject.toml"
    package_init = tmp_path / "__init__.py"
    pyproject.write_text(f'[project]\nname = "demo"\nversion = "{metadata}"\n')
    package_init.write_text(f'__version__ = "{runtime}"\n')
    return pyproject, package_init


def test_release_versions_agree(tmp_path: Path) -> None:
    pyproject, package_init = _version_files(tmp_path, "1.2.3", "1.2.3")
    assert release_version.project_version(pyproject) == "1.2.3"
    assert release_version.package_version(package_init) == "1.2.3"
    assert release_version.validate_versions("v1.2.3", pyproject, package_init) is None


def test_release_version_detects_metadata_and_tag_mismatches(tmp_path: Path) -> None:
    pyproject, package_init = _version_files(tmp_path, "1.2.3", "1.2.2")
    assert "does not match" in str(
        release_version.validate_versions("v1.2.3", pyproject, package_init)
    )

    package_init.write_text('__version__ = "1.2.3"\n')
    assert "Release tag" in str(
        release_version.validate_versions("v1.2.2", pyproject, package_init)
    )
