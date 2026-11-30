"""Display-independent audit workflow shared by the desktop interface."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from queue import Empty, Queue
from threading import Thread

from repo_doctor.config import load_config
from repo_doctor.fixer import apply_fixes
from repo_doctor.models import AuditReport, FixAction, RepoDoctorConfig
from repo_doctor.scanner import resolve_root, scan_repository


@dataclass(frozen=True)
class AuditSession:
    """Resolved repository and configuration for one desktop operation."""

    # frozen prevents rebinding this snapshot; nested Pydantic objects are not deeply immutable.
    root: Path
    config: RepoDoctorConfig
    report: AuditReport

    def plan(self, *, overwrite: bool = False) -> list[FixAction]:
        """Describe local changes without writing any file."""
        # A plan is a preview of this session, not a durable authorization or filesystem lock.
        return apply_fixes(self.root, self.report, self.config, apply=False, overwrite=overwrite)

    def apply(self, *, overwrite: bool = False) -> tuple[AuditReport, list[FixAction]]:
        """Rescan before writing and return the post-change report."""
        # Recompute findings because files may have changed since the displayed preview.
        # The window separately invalidates its apply permission when input parameters change.
        current = scan_repository(self.root, self.config)
        actions = apply_fixes(self.root, current, self.config, apply=True, overwrite=overwrite)
        # Return observed post-write findings, rather than assuming every issue was fixable.
        return scan_repository(self.root, self.config), actions


def audit(path: str, config_path: str = "") -> AuditSession:
    """Load explicit or automatically discovered config and perform a read-only scan."""
    # An empty GUI field must not accidentally mean the process working directory.
    if not path.strip():
        raise ValueError("Выберите каталог репозитория")
    root = resolve_root(Path(path).expanduser())
    # None enables root-local discovery; an explicit path uses the same loader as the CLI.
    explicit = Path(config_path).expanduser() if config_path.strip() else None
    config = load_config(explicit, root=root)
    return AuditSession(root, config, scan_repository(root, config))


@dataclass(frozen=True)
class OperationResult:
    """Worker message; tkinter widgets are never accessed from a worker thread."""

    # Pass data across the thread boundary, never Tk widgets or callbacks that touch them.
    session: AuditSession | None = None
    # A tuple fixes the sequence for delivery; the contained models are still normal objects.
    actions: tuple[FixAction, ...] = ()
    error: str | None = None


class AuditWorker:
    """Run one local operation at a time and deliver its result through a queue."""

    def __init__(self) -> None:
        # Queue provides synchronized delivery while the Tk thread polls without blocking.
        self._messages: Queue[OperationResult] = Queue()
        self.busy = False

    def start(self, operation: Callable[[], OperationResult]) -> None:
        # start and poll belong to the UI thread; busy is not a general-purpose thread lock.
        if self.busy:
            raise RuntimeError("Дождитесь завершения текущей операции")
        # Reserve the operation before starting its thread so a second UI action is rejected.
        self.busy = True

        def run() -> None:
            try:
                self._messages.put(operation())
            except Exception as exc:
                # Deliver a failure as a message so the UI can restore controls and show it.
                # The operation may have partially written files; no rollback is implied.
                self._messages.put(OperationResult(error=f"{type(exc).__name__}: {exc}"))

        # The GUI submits local core work here; widget updates stay in the polling thread.
        Thread(target=run, daemon=True, name="repo-doctor-audit").start()

    def poll(self) -> OperationResult | None:
        try:
            result = self._messages.get_nowait()
        except Empty:
            # No message means keep waiting; it is not a successful empty audit result.
            return None
        # Keep busy until the UI consumes the result, preventing an unprocessed result race.
        self.busy = False
        return result


def execute(path: str, config_path: str, mode: str, *, overwrite: bool = False) -> OperationResult:
    """Execute the GUI's scan, dry-run or explicitly confirmed apply operation."""
    # A bad mode must fail before any repository I/O or write-capable branch is reached.
    if mode not in {"scan", "plan", "apply"}:
        raise ValueError(f"Unknown operation: {mode}")
    # Each operation reloads configuration; the window owns plan validity and confirmation.
    session = audit(path, config_path)
    if mode == "scan":
        return OperationResult(session=session)
    if mode == "plan":
        return OperationResult(session=session, actions=tuple(session.plan(overwrite=overwrite)))
    report, actions = session.apply(overwrite=overwrite)
    return OperationResult(
        session=AuditSession(session.root, session.config, report), actions=tuple(actions)
    )
