"""Human-readable and JSON report formatting."""

from __future__ import annotations

import json

from repo_doctor.models import AuditReport


def format_text(report: AuditReport) -> str:
    """Render a compact terminal report."""

    if not report.violations:
        return f"Repo Doctor: no violations found in {report.root}"
    # Preserve scanner order so terminal output and JSON describe the same
    # findings. This formatter labels severity without sorting or regrouping them.
    lines = [f"Repo Doctor: {len(report.violations)} violation(s) in {report.root}"]
    for item in report.violations:
        fix = " [auto-fix]" if item.auto_fixable else ""
        lines.append(
            f"{item.severity.value.upper():7} {item.rule_id} {item.path}: {item.message}{fix}"
        )
        if item.suggestion:
            # Suggestions are explanatory text; printing one never invokes the
            # fixer or changes the exit status chosen by the command layer.
            lines.append(f"         Fix: {item.suggestion}")
    return "\n".join(lines)


def format_json(report: AuditReport) -> str:
    """Render stable UTF-8 JSON."""

    # JSON mode converts domain values through the model's serialization rules.
    # Retain Unicode for readable paths and messages in saved UTF-8 reports.
    return json.dumps(report.model_dump(mode="json"), ensure_ascii=False, indent=2)
