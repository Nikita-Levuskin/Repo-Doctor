# Выпуск Repo Doctor

## Подготовка версии

1. Обновите `version` в `pyproject.toml` и `__version__` в
   `src/repo_doctor/__init__.py`.
2. Добавьте изменения в `CHANGELOG.md`.
3. Выполните локальные проверки из `CONTRIBUTING.md`.
4. Объедините изменения в `main` и дождитесь зелёного workflow `CI`.

## Публикация

Создайте и отправьте аннотированный тег, совпадающий с версией пакета:

```bash
git tag -a v1.1.0 -m "Release 1.1.0"
git push origin v1.1.0
```

Workflow `Release` проверит совпадение тега с версиями в `pyproject.toml` и
`repo_doctor.__version__`, соберёт wheel и sdist, проверит метаданные, сформирует
`SHA256SUMS`, создаст attestations происхождения и опубликует GitHub Release. Версию можно
установить напрямую из GitHub:

```bash
pipx install git+https://github.com/Nikita-Levuskin/Repo-Doctor.git@v1.1.0
```

После скачивания артефактов целостность проверяется командой `sha256sum -c SHA256SUMS`,
а происхождение сборки — командой:

```bash
gh attestation verify repo_doctor-1.1.0-py3-none-any.whl \
  --repo Nikita-Levuskin/Repo-Doctor
```

Повторно использовать уже опубликованный номер версии не следует.

Пакеты публикуются в GitHub Releases. Загрузка в PyPI этим workflow не выполняется.
После выпуска проверьте состояние workflow `Release`, наличие wheel, sdist и
`SHA256SUMS`, затем установите опубликованный wheel в чистое окружение.
