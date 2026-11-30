from __future__ import annotations

import shlex
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from repo_doctor.fixer import apply_fixes
from repo_doctor.models import RepoDoctorConfig
from repo_doctor.scanner import scan_repository


def run_generated_ci(root: Path) -> list[subprocess.CompletedProcess[str]]:
    workflow = yaml.safe_load((root / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
    commands = [step["run"] for step in workflow["jobs"]["validate"]["steps"] if "run" in step]
    results = []
    for command in commands:
        argv = shlex.split(command)
        assert argv[0] == "python"
        result = subprocess.run(
            [sys.executable, *argv[1:]], cwd=root, capture_output=True, text=True, check=False
        )
        results.append(result)
        if result.returncode:
            break
    return results


@pytest.mark.integration
def test_empty_to_standardized_repository(tmp_path: Path) -> None:
    config = RepoDoctorConfig.model_validate({"templates": {"license_holder": "Test Student"}})
    initial = scan_repository(tmp_path, config)
    assert initial.has_errors
    actions = apply_fixes(tmp_path, initial, config, apply=True)
    assert len(actions) == 5
    final = scan_repository(tmp_path, config)
    assert final.violations == []
    results = run_generated_ci(tmp_path)
    assert len(results) == 2
    assert all(result.returncode == 0 for result in results)


@pytest.mark.integration
def test_generated_ci_checks_existing_python_without_changing_source(tmp_path: Path) -> None:
    module = tmp_path / "existing_package" / "__init__.py"
    module.parent.mkdir()
    original = b"def answer():\n    return 42\n"
    module.write_bytes(original)
    config = RepoDoctorConfig()
    apply_fixes(tmp_path, scan_repository(tmp_path, config), config, apply=True)

    results = run_generated_ci(tmp_path)

    assert len(results) == 2
    assert all(result.returncode == 0 for result in results)
    assert module.read_bytes() == original


@pytest.mark.integration
def test_generated_ci_rejects_python_syntax_error(tmp_path: Path) -> None:
    module = tmp_path / "broken.py"
    original = b"def broken(:\n"
    module.write_bytes(original)
    config = RepoDoctorConfig()
    apply_fixes(tmp_path, scan_repository(tmp_path, config), config, apply=True)

    results = run_generated_ci(tmp_path)

    assert len(results) == 2
    assert results[0].returncode == 0
    assert results[1].returncode != 0
    assert "SyntaxError" in results[1].stdout
    assert module.read_bytes() == original


@pytest.mark.integration
def test_generated_ci_rejects_invalid_project_toml(tmp_path: Path) -> None:
    config = RepoDoctorConfig()
    apply_fixes(tmp_path, scan_repository(tmp_path, config), config, apply=True)
    (tmp_path / "pyproject.toml").write_text("[project\n", encoding="utf-8")

    results = run_generated_ci(tmp_path)

    assert len(results) == 1
    assert results[0].returncode != 0
    assert "TOMLDecodeError" in results[0].stderr
