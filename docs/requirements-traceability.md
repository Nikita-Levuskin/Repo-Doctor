# Соответствие требованиям Repo Doctor 1.1.0

| Требование | Реализация | Проверка |
|---|---|---|
| Аудит структуры репозитория | `rules.py`, `scanner.py` | пустой, полный и частичный каталог в `tests/test_scanner.py` |
| Текстовый и JSON-отчёты | `reporting.py`, `cli.py` | `tests/test_reporting.py`, `tests/test_cli.py` |
| YAML/JSON и автоматический поиск настроек | `config.py`, `models.py` | корректные, повреждённые и неоднозначные настройки в `tests/test_config.py` |
| План без записи, явное применение | `fixer.py`, `cli.py` | dry-run, apply и повторное применение в `tests/test_fixer.py` |
| Сохранение существующих файлов | `fixer.py` | сохранение README и отдельное разрешение `overwrite` |
| Защита границ каталога | `fixer.py`, `rules.py` | символические ссылки и недопустимые пути |
| Созданный CI работает без готового пакета | `templates.py` | исполнение команд workflow на пустом каталоге и Python-проекте в `tests/integration/test_workflow.py` |
| Синтаксическая ошибка обнаруживается созданным CI | `templates.py` | отрицательный интеграционный сценарий с ошибочным `.py` |
| GitHub/GitLab и ошибки HTTP | `providers.py` | изолированные контрактные тесты в `tests/test_providers.py` |
| Реальное создание GitHub PR | `cli.py`, `providers.py` | [временный PR №6](https://github.com/Nikita-Levuskin/Repo-Doctor/pull/6), закрыт без слияния |
| Настольный интерфейс с подтверждением записи | `gui.py`, `gui_controller.py` | тесты контроллера, проверки границы виджетов и отдельный прогон настоящего Tk-окна |
| Согласованность версии | `pyproject.toml`, `__init__.py` | `scripts/check_release_version.py`, `tests/test_release_version.py` |
| Установка собранного пакета | wheel и console entry points | чистое окружение и задания `package-smoke` в CI |

Результаты текущей приёмки приведены в [`verification-2026.md`](verification-2026.md).
Изолированные HTTP-тесты и реальный вызов API учитываются отдельно. Наличие платформы
в матрице CI не подтверждает ручную проверку её графического интерфейса.
