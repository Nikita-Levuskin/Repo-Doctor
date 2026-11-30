"""Repository scanner orchestration."""

from __future__ import annotations

from pathlib import Path

from repo_doctor.models import AuditReport, RepoDoctorConfig
from repo_doctor.rules import BUILTIN_RULES


class ScanError(ValueError):
    """The requested repository cannot be scanned."""


def resolve_root(path: Path) -> Path:
    """Resolve and validate a repository root."""

    # Establish one existing absolute root for all relative paths and link checks.
    # Expanding '~' belongs at this boundary, before any rule traverses the tree.
    try:
        root = path.expanduser().resolve(strict=True)
    except OSError as exc:
        raise ScanError(f"Path is not accessible: {path}: {exc}") from exc
    if not root.is_dir():
        raise ScanError(f"Repository path is not a directory: {root}")
    return root


def scan_repository(path: Path, config: RepoDoctorConfig) -> AuditReport:
    """Run all enabled rules in deterministic order."""

    root = resolve_root(path)
    # Reject misspelled IDs before running a partial audit with unintended defaults.
    # Even disabled entries must name registered rules; disabling is not an escape hatch.
    unknown = sorted(set(config.rules) - set(BUILTIN_RULES))
    if unknown:
        raise ScanError(f"Unknown rules: {', '.join(unknown)}")
    findings = []
    # Configuration selects registered functions; it cannot import arbitrary rule code.
    # An omitted setting enables the built-in rule with its default policy.
    for rule_id, rule in BUILTIN_RULES.items():
        setting = config.rules.get(rule_id)
        if setting is not None and not setting.enabled:
            continue
        findings.extend(rule(root, config))
    # Normalize presentation after all rules so traversal order cannot reorder the report.
    # Severity values are compared lexically, not by their declaration order in the enum.
    findings.sort(key=lambda item: (item.severity.value, item.rule_id, item.path, item.message))
    return AuditReport(root=str(root), violations=findings)
