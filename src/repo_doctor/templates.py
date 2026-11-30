"""Built-in templates used by safe fixes."""

from __future__ import annotations

# Keys are repository-relative destinations as well as identifiers used by the
# fixer. Preview lists these targets; apply renders their content from this map.
# Templates provide starting points; generated files still need project review.
TEMPLATES: dict[str, str] = {
    # A missing README has no project-specific installation instructions to copy.
    # Keep those sections explicit so generated placeholders invite completion.
    # The project name is supplied by the config or derived from the root name.
    "README.md": """# {{ project_name }}

Краткое описание проекта.

## Установка

Опишите установку проекта.

## Использование

Опишите основной сценарий работы.

## Базовая проверка

Созданный CI проверяет синтаксис pyproject.toml и Python-файлов.
Настройте команды установки, сборки и тестов под структуру своего проекта.
""",
    # Generation does not infer who owns a repository or select a different
    # licence automatically. The holder comes from the configured template data;
    # its default deliberately signals that ownership needs clarification.
    "LICENSE": """MIT License

Copyright (c) 2026 {{ license_holder }}

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
""",
    # Ignore real environment files while retaining the conventional sample.
    # The negation must follow the broad .env patterns to take effect in Git.
    # This is a Python-oriented baseline rather than a detected dependency list.
    ".gitignore": """__pycache__/
*.py[cod]
.venv/
.env
.env.*
!.env.example
.pytest_cache/
.mypy_cache/
.ruff_cache/
dist/
build/
""",
    # Package metadata does not identify the application's files or dependencies.
    # Keep its syntax check independent from project-specific build configuration.
    # The slug is normalized by the fixer before it reaches this template.
    "pyproject.toml": """[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

# Configure package selection and dependencies before building a distribution.
[project]
name = "{{ project_slug }}"
version = "0.1.0"
requires-python = ">=3.12"
""",
    # Missing packaging files do not prove that an installable Python package exists.
    # Validate syntax without inventing application code or a project test command.
    # Existing workflows are preserved unless overwrite is explicitly requested.
    ".github/workflows/ci.yml": """name: CI
on: [push, pull_request]
jobs:
  validate:
    name: Metadata and Python syntax
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
      - uses: actions/setup-python@v6
        with:
          python-version: "3.12"
      - name: Validate project TOML
        run: >-
          python -c "import pathlib, tomllib;
          tomllib.loads(pathlib.Path('pyproject.toml').read_text(encoding='utf-8'))"
      - name: Check Python syntax
        run: python -m compileall -q .
""",
}
