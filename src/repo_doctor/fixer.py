"""Safe, idempotent generation of missing repository files."""

from __future__ import annotations

import re
from pathlib import Path

from jinja2 import Environment, StrictUndefined

from repo_doctor.models import AuditReport, FixAction, RepoDoctorConfig
from repo_doctor.scanner import resolve_root
from repo_doctor.templates import TEMPLATES

# A finding selects a known target; its reported path never grants an arbitrary write.
RULE_TARGETS = {
    "required-readme": "README.md",
    "required-license": "LICENSE",
    "required-gitignore": ".gitignore",
    "required-manifest": "pyproject.toml",
    "required-ci": ".github/workflows/ci.yml",
}


def _safe_target(root: Path, relative: str) -> Path:
    target = root / relative
    # Missing targets are expected, so containment must work without requiring existence.
    resolved_target = target.resolve(strict=False)
    try:
        # Resolve existing links before checking containment, including links in parents.
        resolved_target.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"Generated path leaves repository root: {relative}") from exc
    current = root
    for part in Path(relative).parts[:-1]:
        current = current / part
        # Even a link pointing inside the root is unsuitable as a generated parent directory.
        if current.is_symlink():
            raise ValueError(f"Refusing to write through symlink: {current}")
    return target


def apply_fixes(
    path: Path,
    report: AuditReport,
    config: RepoDoctorConfig,
    *,
    apply: bool,
    overwrite: bool = False,
) -> list[FixAction]:
    """Plan or apply automatic fixes reported by the scanner."""

    # Revalidate the supplied root instead of trusting the root string inside a report.
    root = resolve_root(path)
    # Missing template variables must fail rather than silently produce incomplete files.
    # These are text files, so HTML escaping would corrupt the generated content.
    env = Environment(undefined=StrictUndefined, autoescape=False, keep_trailing_newline=True)
    project_name = config.templates.project_name or root.name
    project_slug = re.sub(r"[^a-z0-9]+", "-", project_name.lower()).strip("-") or "project"
    context = {
        "project_name": project_name,
        "project_slug": project_slug,
        "license_holder": config.templates.license_holder,
        "python_package": config.templates.python_package,
    }
    # Both the fixable flag and the allowlist are needed; other findings remain manual work.
    rule_ids = [
        violation.rule_id
        for violation in report.violations
        if violation.auto_fixable and violation.rule_id in RULE_TARGETS
    ]
    if overwrite:
        # Replacement can refresh an existing target even when its presence passed audit.
        # Only enabled rules enter this additional replacement set.
        rule_ids.extend(
            rule_id
            for rule_id in RULE_TARGETS
            if config.rules.get(rule_id) is None or config.rules[rule_id].enabled
        )

    actions: list[FixAction] = []
    seen: set[str] = set()
    for rule_id in rule_ids:
        relative = RULE_TARGETS[rule_id]
        # Multiple findings must not cause repeated writes to the same generated file.
        if relative in seen:
            continue
        seen.add(relative)
        target = _safe_target(root, relative)
        exists = target.exists()
        # The default preserves project-specific content instead of replacing it with a stub.
        if exists and not overwrite:
            actions.append(FixAction(path=relative, status="skipped", reason="file already exists"))
            continue
        # is_symlink also catches dangling links, which exists alone would classify as absent.
        if target.is_symlink():
            actions.append(FixAction(path=relative, status="skipped", reason="target is a symlink"))
            continue
        if not apply:
            # A preview describes permission and target decisions without creating directories.
            # It does not reserve paths; filesystem state may change before a later apply.
            reason = "would replace existing file" if exists else "would create missing file"
            actions.append(FixAction(path=relative, status="planned", reason=reason))
            continue
        # Validation above is not an atomic filesystem lock; concurrent writers remain unsafe.
        target.parent.mkdir(parents=True, exist_ok=True)
        rendered = env.from_string(TEMPLATES[relative]).render(**context)
        # Fix a portable encoding and newline convention regardless of the host platform.
        target.write_text(rendered, encoding="utf-8", newline="\n")
        status = "replaced" if exists else "created"
        reason = "existing file replaced" if exists else "missing file generated"
        # Record success only after the write returns; earlier actions are not transactional.
        actions.append(FixAction(path=relative, status=status, reason=reason))
    return actions
