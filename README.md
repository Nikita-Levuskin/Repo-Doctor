# Repo Doctor

[![CI](https://github.com/Nikita-Levuskin/Repo-Doctor/actions/workflows/ci.yml/badge.svg)](https://github.com/Nikita-Levuskin/Repo-Doctor/actions/workflows/ci.yml)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Repo Doctor — утилита с CLI и настольным интерфейсом для аудита репозиториев и создания
недостающих служебных файлов. По умолчанию программа только читает файлы.

Версия 1.1.0 также предоставляет настольный интерфейс:

```bash
repo-doctor-gui
# либо python -m repo_doctor.gui
```

В окне доступны выбор каталога и конфигурации, таблица нарушений, план и применение
исправлений с подтверждением. Длительные операции выполняются в фоне; закрытие окна
блокируется до завершения операции. Для GUI необходим Python с Tkinter/Tk. CLI работает
без графических компонентов. GUI использует то же ядро и не выполняет внешние PR/MR.

## Возможности

- проверка README, лицензии, `.gitignore`, манифеста проекта и CI-конфигурации;
- обнаружение случайно добавленных `.env`, типовых строк секретов и битых локальных ссылок README;
- текстовый и JSON-отчёты с кодом правила, уровнем, путём и способом исправления;
- генерация отсутствующих файлов из Jinja2-шаблонов только с явным `--apply`;
- автоматическая загрузка `.repo-doctor.yml` и поддержка YAML/JSON;
- исключения по glob-путям и учёт корневого `.gitignore`;
- единый интерфейс и адаптеры GitHub Pull Request / GitLab Merge Request;
- изолированные HTTP-тесты и отдельные сквозные проверки на настоящих файлах.

Генератор создаёт пять служебных файлов. Созданный workflow проверяет корректность
`pyproject.toml` и синтаксис Python-файлов. Команды сборки и тестирования конкретного
проекта добавляются отдельно.

## Требования

- Python 3.12 или новее;
- Windows, Linux или macOS.

## Установка

Конкретный опубликованный релиз из GitHub:

```bash
pipx install git+https://github.com/Nikita-Levuskin/Repo-Doctor.git@v1.1.0
```

Тот же релиз можно установить готовым универсальным wheel:

```bash
pipx install https://github.com/Nikita-Levuskin/Repo-Doctor/releases/download/v1.1.0/repo_doctor-1.1.0-py3-none-any.whl
```

Из локального checkout:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install .
repo-doctor --version
```

Для разработки:

```bash
python -m pip install -e '.[dev]'
```

## Быстрый старт

```bash
repo-doctor scan .
repo-doctor scan . --format json
repo-doctor check .
repo-doctor fix . --dry-run
repo-doctor fix . --apply
repo-doctor config validate config.example.yaml
```

`check` возвращает код `1`, если найдены нарушения уровня `error`. Ошибки пути или
конфигурации дают код `2`, ошибки провайдера — код `3`.

## Безопасность исправлений

`fix` требует ровно один флаг: `--dry-run` либо `--apply`. Существующие файлы не
перезаписываются без `--overwrite`. Целевой путь проверяется относительно корня, а запись
через символическую ссылку запрещается. Повторный запуск после исправления не создаёт
дубликатов.

`--overwrite` намеренно заменяет все управляемые шаблонами файлы, поэтому сначала следует
посмотреть план через `--dry-run --overwrite`.

```bash
repo-doctor fix ./demo/broken-repository --dry-run
repo-doctor fix ./demo/broken-repository --apply
```

## Конфигурация

Формат показан в [`config.example.yaml`](config.example.yaml). Без `--config` утилита ищет
в корне репозитория ровно один файл `.repo-doctor.yaml`, `.repo-doctor.yml` или
`.repo-doctor.json`. Явный `--config` имеет приоритет. Параметр `scan.exclude` поддерживает
имена и glob-пути, а `scan.respect_gitignore` управляет учётом корневого `.gitignore` при
поиске секретов. Файлы `.env` всё равно проверяются отдельным правилом.

Поддерживаются правила:

- `required-readme`;
- `required-license`;
- `required-gitignore`;
- `required-manifest`;
- `required-ci`;
- `forbidden-env`;
- `suspicious-secret`;
- `readme-local-links`.

Неизвестный идентификатор считается ошибкой конфигурации. Для каждого правила можно
задать `enabled` и переопределить `severity` (`info`, `warning`, `error`).

## GitHub и GitLab

Dry-run не требует токена и не делает сетевой запрос:

```bash
repo-doctor pr . --provider github --owner USER --repository REPO \
  --source-branch repo-doctor-fixes --dry-run
```

Реальный запрос требует явного `--apply` и токена только из переменной окружения:

```bash
export GITHUB_TOKEN='...'
repo-doctor pr . --provider github --owner USER --repository REPO \
  --source-branch repo-doctor-fixes --apply
```

Для GitLab используется `GITLAB_TOKEN`. Команда не создаёт ветку, не выполняет commit или
push: исходная ветка должна уже существовать на сервере. Токен не включается в вывод и
текст ошибок.

## Проверка проекта

```bash
ruff check .
mypy src
pytest --cov=repo_doctor --cov-branch --cov-report=term-missing --cov-fail-under=80
python -m build
python -m twine check dist/*
```

CI выполняет проверки на Linux, macOS и Windows, а также отдельно проверяет Python 3.12
— 3.14. Workflow релиза собирает wheel/sdist, публикует их в GitHub Release и добавляет
`SHA256SUMS` вместе с attestations происхождения сборки.
Инструкция сопровождающего —
[`docs/releasing.md`](docs/releasing.md).

Сам проект проходит собственный аудит:

```bash
repo-doctor check .
# Repo Doctor: no violations found
```

Требования и устройство приложения описаны в [`docs/requirements.md`](docs/requirements.md),
команды пользователя — в [`руководстве`](docs/program/user-guide.md).
Результаты проверок версии 1.1.0 собраны в [`протоколе`](docs/verification-2026.md).

## Ограничения

- поиск секретов эвристический: возможны ложные срабатывания и пропуски;
- проверяются Markdown-ссылки вида `[...]()` и `![...]()`, но не все конструкции HTML;
- генератор создаёт минимальные универсальные шаблоны и не определяет лицензию проекта;
- API-адаптеры создают только PR/MR из уже опубликованной ветки.

## Лицензия

MIT, см. [`LICENSE`](LICENSE).

Правила участия и сообщения об уязвимостях: [`CONTRIBUTING.md`](CONTRIBUTING.md) и
[`SECURITY.md`](SECURITY.md).
