"""Built-in repository audit rules."""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Iterator, Sequence
from fnmatch import fnmatchcase
from pathlib import Path

from repo_doctor.models import RepoDoctorConfig, Severity, Violation, relative_display

Rule = Callable[[Path, RepoDoctorConfig], list[Violation]]
MANIFESTS = ("pyproject.toml", "package.json", "go.mod", "Cargo.toml", "pom.xml")
CI_PATHS = (Path(".github/workflows"), Path(".gitlab-ci.yml"))
# These heuristics recognize selected text shapes, not every credential format.
# A clean match result says nothing about Git history or encrypted content.
SECRET_PATTERNS = (
    re.compile(r"(?i)(api[_-]?key|secret|token|password)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{12,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
)
# Inline links are a practical subset of Markdown, not a complete document parser.
# Keep this boundary explicit when adding syntax such as reference-style links.
LINK_PATTERN = re.compile(r"!?(?:\[[^\]]*\])\(([^)]+)\)")


def _path_matches(relative: Path, pattern: str, *, is_dir: bool) -> bool:
    """Match practical root-level gitignore and configured exclude patterns."""

    normalized = pattern.replace("\\", "/").strip()
    directory_only = normalized.endswith("/")
    normalized = normalized.removesuffix("/").removeprefix("/")
    if not normalized:
        return False

    # Unqualified patterns apply to any component; slash patterns use a root-relative path.
    # For a trailing slash, only directory components may satisfy the pattern.
    # This simplified matcher does not reproduce the complete Git ignore grammar.
    parts = relative.parts
    if "/" not in normalized:
        relevant_parts = parts if is_dir else parts[:-1]
        if directory_only:
            return any(fnmatchcase(part, normalized) for part in relevant_parts)
        return any(fnmatchcase(part, normalized) for part in parts)

    relative_text = relative.as_posix()
    if not directory_only:
        return fnmatchcase(relative_text, normalized)
    directory_parts = parts if is_dir else parts[:-1]
    return any(
        fnmatchcase("/".join(directory_parts[:index]), normalized)
        for index in range(1, len(directory_parts) + 1)
    )


def _read_gitignore(root: Path) -> tuple[str, ...]:
    # Only the root ignore file is loaded; nested files have no separate scope here.
    # Preserve entry order because later matching rules can reverse earlier ones.
    path = root / ".gitignore"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        # Ignore-file failures leave the audit usable with configured exclusions.
        # This fallback is an empty pattern set, not proof that the file is valid.
        return ()
    patterns: list[str] = []
    for line in lines:
        pattern = line.strip()
        if not pattern or pattern.startswith("#"):
            continue
        if pattern.startswith((r"\#", r"\!")):
            pattern = pattern[1:]
        patterns.append(pattern)
    return tuple(patterns)


def _is_gitignored(relative: Path, patterns: Sequence[str], *, is_dir: bool) -> bool:
    ignored = False
    # Reassign for every matching entry: the last match wins, including negation.
    # Returning after the first match would prevent later inclusion rules from working.
    for raw_pattern in patterns:
        negated = raw_pattern.startswith("!")
        pattern = raw_pattern[1:] if negated else raw_pattern
        if _path_matches(relative, pattern, is_dir=is_dir):
            ignored = not negated
    return ignored


def _iter_files(
    root: Path,
    config: RepoDoctorConfig,
    *,
    respect_gitignore: bool,
) -> Iterator[Path]:
    # A rule can bypass gitignore, while configured exclusions still always apply.
    # The scan setting can additionally disable ignore-file handling for all callers.
    gitignore = _read_gitignore(root) if respect_gitignore and config.scan.respect_gitignore else ()
    has_negations = any(pattern.startswith("!") for pattern in gitignore)

    def excluded(relative: Path, *, is_dir: bool) -> bool:
        configured = any(
            _path_matches(relative, pattern, is_dir=is_dir) for pattern in config.scan.exclude
        )
        return configured or _is_gitignored(relative, gitignore, is_dir=is_dir)

    # Do not descend through directory links; content rules separately reject file links.
    # Paths sent to both matchers stay relative to this root, never to the process cwd.
    for current, dirs, files in os.walk(root, followlinks=False):
        current_path = Path(current)
        kept_dirs = []
        for name in sorted(dirs):
            relative = (current_path / name).relative_to(root)
            # An inclusion rule may need a descendant of an ignored directory.
            # With negations present, defer that decision to each visited path.
            if excluded(relative, is_dir=True) and not has_negations:
                continue
            # Explicit exclusions remain hard traversal boundaries even with negation.
            # A gitignore inclusion must not reopen a directory excluded by config.
            if any(
                _path_matches(relative, pattern, is_dir=True) for pattern in config.scan.exclude
            ):
                continue
            kept_dirs.append(name)
        # os.walk reads this list in place; rebinding it would not prune traversal.
        # Sorting both levels also stabilizes rule output before the final report sort.
        dirs[:] = kept_dirs
        for name in sorted(files):
            path = current_path / name
            if not excluded(path.relative_to(root), is_dir=False):
                yield path


def _finding(
    rule_id: str,
    default_severity: Severity,
    config: RepoDoctorConfig,
    message: str,
    path: str,
    suggestion: str | None = None,
    auto_fixable: bool = False,
) -> Violation:
    # A per-rule level overrides the default without changing what the rule detects.
    # Missing settings and an unspecified level retain the rule's default severity.
    setting = config.rules.get(rule_id)
    severity = setting.severity if setting and setting.severity else default_severity
    return Violation(
        rule_id=rule_id,
        severity=severity,
        message=message,
        path=path,
        suggestion=suggestion,
        auto_fixable=auto_fixable,
    )


def _required_file(
    root: Path,
    config: RepoDoctorConfig,
    rule_id: str,
    names: tuple[str, ...],
    label: str,
) -> list[Violation]:
    # These structural rules check presence, not licence terms or manifest validity.
    # The first accepted name is also the suggested target when every alternative is absent.
    if any((root / name).is_file() for name in names):
        return []
    return [
        _finding(
            rule_id,
            Severity.ERROR,
            config,
            f"Missing {label}",
            ".",
            f"Create {names[0]}",
            True,
        )
    ]


def required_readme(root: Path, config: RepoDoctorConfig) -> list[Violation]:
    return _required_file(root, config, "required-readme", ("README.md", "README.rst"), "README")


def required_license(root: Path, config: RepoDoctorConfig) -> list[Violation]:
    return _required_file(root, config, "required-license", ("LICENSE", "LICENSE.md"), "license")


def required_gitignore(root: Path, config: RepoDoctorConfig) -> list[Violation]:
    return _required_file(root, config, "required-gitignore", (".gitignore",), ".gitignore")


def required_manifest(root: Path, config: RepoDoctorConfig) -> list[Violation]:
    return _required_file(root, config, "required-manifest", MANIFESTS, "project manifest")


def required_ci(root: Path, config: RepoDoctorConfig) -> list[Violation]:
    # Recognizing a workflow path does not execute it or validate its contents.
    # Keep the missing-CI level a warning unless configuration explicitly changes it.
    found = (root / CI_PATHS[1]).is_file()
    workflows = root / CI_PATHS[0]
    found = found or (workflows.is_dir() and any(workflows.glob("*.y*ml")))
    if found:
        return []
    return [
        _finding(
            "required-ci",
            Severity.WARNING,
            config,
            "Missing GitHub Actions or GitLab CI configuration",
            ".",
            "Create .github/workflows/ci.yml",
            True,
        )
    ]


def forbidden_env(root: Path, config: RepoDoctorConfig) -> list[Violation]:
    findings: list[Violation] = []
    # Ignoring an environment file in Git does not remove its disclosure risk.
    # Inspect names without opening contents; the conventional example is allowed.
    for path in _iter_files(root, config, respect_gitignore=False):
        name = path.name
        if name == ".env" or name.startswith(".env.") and name != ".env.example":
            findings.append(
                _finding(
                    "forbidden-env",
                    Severity.ERROR,
                    config,
                    "Environment file may contain secrets",
                    relative_display(path, root),
                    "Remove it from version control and add it to .gitignore",
                )
            )
    return findings


def suspicious_secret(root: Path, config: RepoDoctorConfig) -> list[Violation]:
    findings: list[Violation] = []
    for path in _iter_files(root, config, respect_gitignore=True):
        # Reject links and oversized files before reading bytes; the limit is per file.
        # A concurrent replacement is still possible: these checks do not lock the path.
        try:
            if path.is_symlink() or path.stat().st_size > config.scan.max_file_size:
                continue
            data = path.read_bytes()
            # NUL and invalid UTF-8 exclude unsuitable input from these text heuristics.
            # Skipped or unreadable content must not be treated as verified secret-free.
            if b"\x00" in data:
                continue
            text = data.decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        # Emit one generic finding per file, never the matched value or its context.
        # Paths remain visible, so the resulting report may still need access control.
        if any(pattern.search(text) for pattern in SECRET_PATTERNS):
            findings.append(
                _finding(
                    "suspicious-secret",
                    Severity.ERROR,
                    config,
                    "File contains text resembling a credential",
                    relative_display(path, root),
                    "Remove the secret, rotate it and use an environment variable",
                )
            )
    return findings


def readme_local_links(root: Path, config: RepoDoctorConfig) -> list[Violation]:
    # This content check reads README.md only and refuses a linked README.
    # The separate presence rule may accept README.rst without running this parser.
    readme = root / "README.md"
    if not readme.is_file() or readme.is_symlink():
        return []
    try:
        if readme.stat().st_size > config.scan.max_file_size:
            return []
        text = readme.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    findings: list[Violation] = []
    for raw_target in LINK_PATTERN.findall(text):
        target = raw_target.strip().split("#", 1)[0].split(" ", 1)[0]
        if not target or "://" in target or target.startswith(("mailto:", "#")):
            continue
        # Check the resolved destination so '..' and links cannot pass by spelling alone.
        # Containment is evaluated before existence; neither check reads target contents.
        candidate = (root / target).resolve(strict=False)
        try:
            candidate.relative_to(root)
        except ValueError:
            findings.append(
                _finding(
                    "readme-local-links",
                    Severity.WARNING,
                    config,
                    f"README link leaves repository root: {raw_target}",
                    "README.md",
                    "Use a path inside the repository",
                )
            )
            continue
        if not candidate.exists():
            findings.append(
                _finding(
                    "readme-local-links",
                    Severity.WARNING,
                    config,
                    f"README link target does not exist: {raw_target}",
                    "README.md",
                    "Correct or remove the broken link",
                )
            )
    return findings


# These stable identifiers are shared with configuration, reports and fix selection.
# Registering a rule here exposes a known function, not a user-supplied module name.
BUILTIN_RULES: dict[str, Rule] = {
    "required-readme": required_readme,
    "required-license": required_license,
    "required-gitignore": required_gitignore,
    "required-manifest": required_manifest,
    "required-ci": required_ci,
    "forbidden-env": forbidden_env,
    "suspicious-secret": suspicious_secret,
    "readme-local-links": readme_local_links,
}
