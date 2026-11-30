# Архивный протокол Repo Doctor 1.0.1

Этот файл сохраняет результаты сентября 2026 года. Проверки текущей версии 1.1.0
описаны в [`verification-2026.md`](verification-2026.md).

## Выполненные команды

```text
python3.12 -m venv work/venv
work/venv/bin/python -m pip install -e '.[dev]'
work/venv/bin/ruff check .
work/venv/bin/mypy src
work/venv/bin/pytest --cov=repo_doctor --cov-report=term-missing --cov-fail-under=80
work/venv/bin/python -m build
work/venv/bin/python -m twine check dist/*
python3.12 -m venv /tmp/repo-doctor-wheelcheck-v101
/tmp/repo-doctor-wheelcheck-v101/bin/python -m pip install repo_doctor-1.0.1-py3-none-any.whl
/tmp/repo-doctor-wheelcheck-v101/bin/repo-doctor --version
/tmp/repo-doctor-wheelcheck-v101/bin/python -m repo_doctor --version
repo-doctor scan work/demo-run
repo-doctor fix work/demo-run --dry-run
repo-doctor fix work/demo-run --apply
repo-doctor check .
python scripts/check_release_version.py v1.0.1
repo-doctor scan work/demo-run
repo-doctor fix work/demo-run --apply
```

## Фактические результаты

- Ruff: PASS, без замечаний.
- mypy: PASS, 11 исходных модулей.
- pytest: PASS, 49/49.
- branch coverage: PASS, 91,04% при пороге 80%.
- package build: PASS, sdist и универсальный wheel `py3-none-any`.
- metadata check: PASS для sdist и wheel.
- clean install: PASS, оба entry point вывели `1.0.1`.
- self-audit: PASS, `repo-doctor check .` не обнаружил нарушений.
- release version check: PASS для тега `v1.0.1`, метаданных и `__version__`.
- GitHub Actions версии 1.0.0: PASS,
  [run 33748024790](https://github.com/Nikita-Levuskin/Repo-Doctor/actions/runs/33748024790);
  тесты и установка wheel подтверждены на Linux, macOS и Windows.
- demo: PASS, 5 исходных нарушений; dry-run без записи; 5 созданных файлов; чистый scan;
  повторный apply — `[]`.

## Не выполнено

- Реальный PR/MR не создавался.
- GitHub/GitLab проверены mock-тестами, но не тестовым аккаунтом.
- CI и release workflow версии 1.0.1 не запускались: изменения ещё не опубликованы.
- Окончательное соответствие методичке невозможно проверить без методички.

## Три прохода контроля

Технический: команды и примеры сверены с CLI, несуществующие функции не описаны.

Редакторский: термины Repo Doctor, правило, нарушение, dry-run, PR/MR употребляются
единообразно; цель, задачи и результаты согласованы.

Формальный: предварительная структура и применимость ГОСТ проверены; окончательные поля,
объём и титульные реквизиты требуют методички. DOCX и PDF постранично проверены после
финального рендеринга: 25 страниц A4, наложений и обрезки не обнаружено; аудит доступности
DOCX не выявил замечаний. PPTX проверен на всех 10 слайдах после экспорта через
artifact-tool и инструментом контроля переполнений: PASS, переполнений не обнаружено.

Итоговый статус: PASS WITH LIMITATIONS.
