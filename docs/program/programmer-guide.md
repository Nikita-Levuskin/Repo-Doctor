# Руководство программиста

## Подготовка среды

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
```

## Разработка

Новые правила добавляются функцией сигнатуры `(Path, RepoDoctorConfig) -> list[Violation]`
и регистрируются в `BUILTIN_RULES`. Автоисправимое правило должно иметь безопасную цель в
`RULE_TARGETS` и шаблон в `TEMPLATES`. Нельзя передавать секреты через аргументы или модели.

Провайдер реализует `ChangeRequestProvider.create`. HTTP-ошибки следует переводить в
`ProviderError` без тела ответа, так как оно может содержать конфиденциальные данные.

## Проверки

```bash
ruff check .
mypy src
pytest --cov=repo_doctor --cov-branch --cov-report=term-missing --cov-fail-under=80
python -m build
```

Перед выпуском проверьте wheel в отдельном окружении и выполните
`python scripts/check_release_version.py v1.1.0`. Порядок публикации описан в
[`../releasing.md`](../releasing.md).

Сетевые приёмочные сценарии выполняются отдельно от pytest. Создание PR/MR требует
разрешённого репозитория, опубликованной исходной ветки и проверки состояния после
вызова. Временное изменение следует закрыть и удалить после проверки.

