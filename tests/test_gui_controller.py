from __future__ import annotations

from pathlib import Path
from threading import Event

import pytest

from repo_doctor.config import ConfigError
from repo_doctor.gui_controller import AuditWorker, OperationResult, audit, execute
from repo_doctor.scanner import ScanError


def test_autoconfig_and_dry_run_never_write(tmp_path: Path) -> None:
    (tmp_path / ".repo-doctor.yml").write_text(
        "rules:\n  required-license:\n    enabled: false\n", encoding="utf-8"
    )
    before = {p.relative_to(tmp_path): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    scanned = execute(str(tmp_path), "", "scan")
    assert scanned.session is not None
    assert "required-license" not in {v.rule_id for v in scanned.session.report.violations}
    planned = execute(str(tmp_path), "", "plan")
    assert len(planned.actions) == 4
    assert all(action.status == "planned" for action in planned.actions)
    assert before == {
        p.relative_to(tmp_path): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()
    }


def test_apply_rescans_and_preserves_files_created_after_scan(tmp_path: Path) -> None:
    session = audit(str(tmp_path))
    (tmp_path / "README.md").write_text("# User content\n", encoding="utf-8")
    report, actions = session.apply()
    assert not report.violations
    assert len(actions) == 4
    assert (tmp_path / "README.md").read_text(encoding="utf-8") == "# User content\n"
    repeated = execute(str(tmp_path), "", "apply")
    assert repeated.actions == ()
    assert repeated.session is not None and not repeated.session.report.violations


def test_explicit_config_and_overwrite_are_intentional(tmp_path: Path) -> None:
    config = tmp_path / "settings.json"
    config.write_text('{"templates": {"project_name": "Desktop demo"}}', encoding="utf-8")
    execute(str(tmp_path), str(config), "apply")
    (tmp_path / "README.md").write_text("User README\n", encoding="utf-8")
    planned = execute(str(tmp_path), str(config), "plan", overwrite=True)
    assert len(planned.actions) == 5
    assert (tmp_path / "README.md").read_text(encoding="utf-8") == "User README\n"
    result = execute(str(tmp_path), str(config), "apply", overwrite=True)
    assert all(action.status == "replaced" for action in result.actions)
    assert "Desktop demo" in (tmp_path / "README.md").read_text(encoding="utf-8")


def test_errors_are_reported_without_writes(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Выберите"):
        audit(" ")
    with pytest.raises(ScanError):
        audit(str(tmp_path / "missing"))
    with pytest.raises(ValueError, match="Unknown operation"):
        execute(str(tmp_path), "", "network")
    config = tmp_path / ".repo-doctor.yml"
    config.write_text("not: [valid", encoding="utf-8")
    with pytest.raises(ConfigError):
        audit(str(tmp_path))
    config.write_text("rules:\n  unknown:\n    enabled: true\n", encoding="utf-8")
    with pytest.raises(ScanError, match="Unknown rules"):
        audit(str(tmp_path))
    assert sorted(p.name for p in tmp_path.iterdir()) == [".repo-doctor.yml"]


def test_worker_delivers_success_and_error_and_rejects_overlap() -> None:
    worker = AuditWorker()
    started, release = Event(), Event()

    def blocked() -> OperationResult:
        started.set()
        assert release.wait(5)
        return OperationResult()

    assert worker.poll() is None
    worker.start(blocked)
    assert started.wait(5)
    assert worker.busy
    assert worker.poll() is None
    with pytest.raises(RuntimeError, match="Дождитесь"):
        worker.start(blocked)
    release.set()
    result = worker._messages.get(timeout=5)
    worker._messages.put(result)
    assert worker.poll() == OperationResult()
    assert not worker.busy

    def broken() -> OperationResult:
        raise OSError("read denied")

    worker.start(broken)
    result = worker._messages.get(timeout=5)
    worker._messages.put(result)
    assert worker.poll() == OperationResult(error="OSError: read denied")
    assert not worker.busy
