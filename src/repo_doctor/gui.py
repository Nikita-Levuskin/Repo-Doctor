"""Optional desktop interface with a shared, display-independent audit controller."""

from __future__ import annotations

from typing import Any

from repo_doctor import __version__
from repo_doctor.gui_controller import AuditWorker, execute
from repo_doctor.models import Violation


def create_window() -> Any:
    """Create the desktop window; Tk is imported only when GUI is launched."""
    # Keep Tk optional for CLI users and display-independent controller tests.
    # Importing this module must not create a window or require a display server.
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    # This thread owns every widget and Tk variable for the window's lifetime.
    # Background operations return controller data instead of updating widgets.
    try:
        window = tk.Tk()
    except tk.TclError as exc:
        raise RuntimeError(f"Не удалось открыть окно: {exc}") from exc
    window.title(f"Repo Doctor {__version__}")
    # Reserve space for both the finding list and its explanation at minimum size.
    # Wide paths and long output are handled by scrolling rather than smaller fonts.
    window.geometry("1200x840")
    window.minsize(960, 720)
    background, ink, muted = "#F3F5F9", "#18243B", "#58677D"
    window.configure(background=background)
    style = ttk.Style(window)
    if "clam" in style.theme_names():
        style.theme_use("clam")
    style.configure(".", font=("Arial", 11), foreground=ink, background=background)
    for name in ("Card.TFrame", "Card.TLabel"):
        style.configure(name, background="white")
    style.configure("Title.TLabel", font=("Arial", 25, "bold"))
    style.configure("Muted.TLabel", foreground=muted)
    style.configure("CardMuted.TLabel", foreground=muted, background="white")
    style.configure("Section.TLabel", font=("Arial", 12, "bold"), background="white")
    style.configure("Card.TCheckbutton", background="white")
    style.configure("Count.TLabel", font=("Arial", 16, "bold"))
    style.configure("TButton", padding=(14, 9), background="white")
    style.map("TButton", background=[("active", "#E6ECF9")])
    style.configure("Accent.TButton", foreground="white", background="#2856C7")
    style.map(
        "Accent.TButton",
        background=[("disabled", "#D8DFED"), ("active", "#2046A5")],
        foreground=[("disabled", "#68768B"), ("!disabled", "white")],
    )
    style.configure("TEntry", padding=8, fieldbackground="white")
    style.configure("TCombobox", padding=7, fieldbackground="white")
    style.configure("Treeview", background="white", fieldbackground="white", rowheight=34)
    style.configure("Treeview.Heading", font=("Arial", 10, "bold"), padding=(8, 10))
    style.map("Treeview", background=[("selected", "#DDE8FF")], foreground=[("selected", ink)])
    style.configure("TNotebook", tabmargins=(0, 0, 0, 4))
    style.configure("TNotebook.Tab", padding=(18, 10))

    # Let the report area absorb resizing while project inputs and actions stay put.
    # Otherwise expanding the window would add space around controls, not findings.
    shell = ttk.Frame(window, padding=24)
    shell.pack(fill="both", expand=True)
    shell.columnconfigure(0, weight=1)
    shell.rowconfigure(4, weight=1)
    header = ttk.Frame(shell)
    header.grid(row=0, column=0, sticky="ew", pady=(0, 18))
    header.columnconfigure(0, weight=1)
    ttk.Label(header, text="Repo Doctor", style="Title.TLabel").grid(sticky="w")
    ttk.Label(
        header,
        text="Порядок в репозитории — понятный план перед каждым изменением",
        style="Muted.TLabel",
    ).grid(row=1, column=0, sticky="w", pady=(5, 0))
    ttk.Label(header, text=f"Версия {__version__} · локальная проверка", style="Muted.TLabel").grid(
        row=0, column=1, sticky="e"
    )
    path, config = tk.StringVar(), tk.StringVar()
    status = tk.StringVar(value="Выберите папку проекта, чтобы начать проверку")
    summary = tk.StringVar(value="Проверка ещё не запускалась")
    totals = tk.StringVar(value="0 проблем")
    search, severity = tk.StringVar(), tk.StringVar(value="Все уровни")
    overwrite = tk.BooleanVar(value=False)
    # Store the complete report separately from the current filtered projection.
    # A plan is authorized only for its path, config field and overwrite choice.
    # None means that no completed plan may enable the write action.
    worker = AuditWorker()
    findings: list[Violation] = []
    visible: dict[str, Violation] = {}
    planned_for: tuple[str, str, bool] | None = None

    # Cancelled chooser dialogs retain the previous field value and its context.
    # Editing either field later invalidates the plan through its variable trace.
    project = ttk.Frame(shell, padding=18, style="Card.TFrame")
    project.grid(row=1, column=0, sticky="ew")
    project.columnconfigure(1, weight=1)
    ttk.Label(project, text="Папка проекта", style="Section.TLabel").grid(row=0, column=0)
    path_entry = ttk.Entry(project, textvariable=path)
    path_entry.grid(row=0, column=1, sticky="ew", padx=12)
    browse = ttk.Button(
        project,
        text="Выбрать папку…",
        command=lambda: path.set(filedialog.askdirectory(parent=window) or path.get()),
    )
    browse.grid(row=0, column=2)
    ttk.Label(project, text="Конфигурация", style="Card.TLabel").grid(row=1, column=0)
    # An empty config field deliberately delegates discovery to the controller.
    # The chooser's extension filter is a convenience, not configuration validation.
    config_entry = ttk.Entry(project, textvariable=config)
    config_entry.grid(row=1, column=1, sticky="ew", padx=12, pady=(10, 0))
    config_browse = ttk.Button(
        project,
        text="Выбрать файл…",
        command=lambda: config.set(
            filedialog.askopenfilename(
                parent=window,
                filetypes=[("YAML / JSON", "*.yaml *.yml *.json"), ("Все файлы", "*")],
            )
            or config.get()
        ),
    )
    config_browse.grid(row=1, column=2, pady=(10, 0))
    ttk.Label(
        project,
        text="Необязательно: пустое поле включает поиск настроек в корне проекта.",
        style="CardMuted.TLabel",
    ).grid(row=2, column=1, columnspan=2, sticky="w", pady=(6, 0))

    toolbar = ttk.Frame(shell)
    toolbar.grid(row=2, column=0, sticky="ew", pady=16)
    toolbar.columnconfigure(3, weight=1)
    scan_button = ttk.Button(toolbar, text="Проверить проект", style="Accent.TButton")
    plan_button = ttk.Button(toolbar, text="Посмотреть план")
    # Scanning alone does not authorize writes, even when findings are fixable.
    # The apply action starts disabled and is enabled only after a completed plan.
    apply_button = ttk.Button(toolbar, text="Применить исправления", state="disabled")
    for column, button in enumerate((scan_button, plan_button, apply_button)):
        button.grid(row=0, column=column, padx=(0, 10), sticky="w")
    # The worker does not publish a total or per-file progress information.
    # Indeterminate motion indicates activity without suggesting a measured percent.
    progress = ttk.Progressbar(toolbar, mode="indeterminate", length=100)
    progress.grid(row=0, column=3, sticky="e")
    overview = ttk.Frame(shell)
    overview.grid(row=3, column=0, sticky="ew", pady=(0, 12))
    ttk.Label(overview, textvariable=totals, style="Count.TLabel").pack(side="left")
    ttk.Label(overview, textvariable=summary, style="Muted.TLabel").pack(side="left", padx=18)
    # Findings and supported file changes have different scopes: many findings
    # need manual work, so the plan is presented separately from the full report.
    notebook: Any = ttk.Notebook(shell)
    notebook.grid(row=4, column=0, sticky="nsew")
    results = ttk.Frame(notebook, padding=14, style="Card.TFrame")
    plan_tab = ttk.Frame(notebook, padding=18, style="Card.TFrame")
    notebook.add(results, text="Результаты проверки")
    notebook.add(plan_tab, text="План исправлений")
    results.columnconfigure(0, weight=1)
    results.rowconfigure(1, weight=1)
    filters = ttk.Frame(results, style="Card.TFrame")
    filters.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
    filters.columnconfigure(1, weight=1)
    ttk.Label(filters, text="Найти", style="Card.TLabel").grid(row=0, column=0, padx=(0, 8))
    search_entry = ttk.Entry(filters, textvariable=search)
    search_entry.grid(row=0, column=1, sticky="ew")
    # Keep localized filter choices closed so each choice has a known core value.
    # Filtering affects this view only; it never suppresses findings in the report.
    severity_select = ttk.Combobox(
        filters,
        textvariable=severity,
        state="readonly",
        width=20,
        values=("Все уровни", "Ошибки", "Предупреждения", "Информация"),
    )
    severity_select.grid(row=0, column=2, padx=(12, 0))
    # Keep rule IDs and paths visible alongside the readable problem description.
    # Horizontal scrolling preserves access to text that cannot fit in a narrow view.
    columns = ("severity", "rule", "path", "message")
    tree = ttk.Treeview(results, columns=columns, show="headings", selectmode="browse")
    for field, title, width in zip(
        columns,
        ("Уровень", "Проверка", "Файл", "Что нужно исправить"),
        (125, 170, 160, 450),
        strict=True,
    ):
        tree.heading(field, text=title)
        tree.column(field, width=width, minwidth=90)
    for level, color in (("error", "#A12D37"), ("warning", "#865600"), ("info", "#2856C7")):
        tree.tag_configure(level, foreground=color)
    tree.grid(row=1, column=0, sticky="nsew")
    scrollbar = ttk.Scrollbar(results, orient="vertical", command=tree.yview)
    scrollbar.grid(row=1, column=1, sticky="ns")
    horizontal = ttk.Scrollbar(results, orient="horizontal", command=tree.xview)
    horizontal.grid(row=2, column=0, sticky="ew")
    tree.configure(yscrollcommand=scrollbar.set, xscrollcommand=horizontal.set)
    ttk.Label(results, text="Подробности выбранной проблемы", style="Section.TLabel").grid(
        row=3, column=0, sticky="w", pady=(12, 6)
    )

    def text_area(parent: Any, height: int) -> Any:
        # Output remains selectable for copying but cannot become an editable plan.
        # Programmatic replacement temporarily enables it through replace_text only.
        return tk.Text(
            parent,
            height=height,
            wrap="word",
            state="disabled",
            font=("Arial", 11),
            background="#F7F9FC",
            foreground=ink,
            relief="flat",
            padx=12,
            pady=10,
            highlightthickness=1,
            highlightbackground="#E0E5EF",
        )

    details = text_area(results, 4)
    details.grid(row=4, column=0, columnspan=2, sticky="ew")
    plan_tab.columnconfigure(0, weight=1)
    plan_tab.rowconfigure(2, weight=1)
    ttk.Label(
        plan_tab, text="2  Проверьте изменения перед применением", style="Section.TLabel"
    ).grid(row=0, column=0, sticky="w")
    ttk.Label(
        plan_tab,
        text="Здесь только поддерживаемые исправления. Остальные проблемы нужно решить вручную.",
        style="CardMuted.TLabel",
    ).grid(row=1, column=0, sticky="w", pady=(6, 12))
    # The number of planned actions is not bounded by the visible panel height.
    # Give this output its own scrollbar and wrap explanations instead of clipping.
    plan = text_area(plan_tab, 8)
    plan.grid(row=2, column=0, sticky="nsew")
    plan_scroll = ttk.Scrollbar(plan_tab, orient="vertical", command=plan.yview)
    plan_scroll.grid(row=2, column=1, sticky="ns")
    plan.configure(yscrollcommand=plan_scroll.set)
    # Overwrite changes the meaning of a plan, not just its presentation.
    # It is part of the authorization tuple and triggers the same invalidation as paths.
    checkbox = ttk.Checkbutton(
        plan_tab,
        text="Разрешить замену существующих файлов шаблонами",
        variable=overwrite,
        style="Card.TCheckbutton",
    )
    checkbox.grid(row=3, column=0, sticky="w", pady=(12, 4))
    ttk.Label(
        plan_tab,
        text="По умолчанию существующие файлы сохраняются. "
        "Изменили параметр — посмотрите план заново.",
        style="CardMuted.TLabel",
    ).grid(row=4, column=0, sticky="w")
    ttk.Label(shell, textvariable=status, style="Muted.TLabel", wraplength=1080).grid(
        row=5, column=0, sticky="w", pady=(12, 0)
    )
    # Freeze request inputs during work so its result retains the selected context.
    # Search and result selection remain available because they do not change a scan.
    controls: list[Any] = [
        path_entry,
        config_entry,
        browse,
        config_browse,
        checkbox,
        scan_button,
        plan_button,
    ]
    labels = {"error": "Ошибка", "warning": "Предупреждение", "info": "Информация"}
    # Translate known rules without changing core messages or the saved report.
    # Unknown rules retain their supplied message and suggestion as useful fallbacks.
    descriptions = {
        "required-readme": "Нет README с описанием проекта",
        "required-license": "Не указан файл лицензии",
        "required-gitignore": "Нет файла исключений .gitignore",
        "required-manifest": "Нет манифеста проекта и зависимостей",
        "required-ci": "Не найдена конфигурация GitHub Actions или GitLab CI",
        "forbidden-env": "Файл окружения может содержать секреты",
        "suspicious-secret": "Обнаружен текст, похожий на секрет",
    }
    suggestions = {
        "required-readme": "Создайте README.md и опишите запуск проекта.",
        "required-license": "Выберите лицензию и укажите правообладателя в LICENSE.",
        "required-gitignore": "Создайте .gitignore и проверьте исключения.",
        "required-manifest": "Создайте и адаптируйте pyproject.toml под свой проект.",
        "required-ci": "Добавьте и адаптируйте .github/workflows/ci.yml.",
        "forbidden-env": "Уберите секреты из контроля версий и добавьте файл в .gitignore.",
        "suspicious-secret": "Проверьте находку. Действующий секрет отзовите и замените.",
    }

    def description(item: Violation) -> str:
        return (
            descriptions.get(item.rule_id, item.message)
            .replace(
                "README link leaves repository root:", "Ссылка README выходит за пределы проекта:"
            )
            .replace("README link target does not exist:", "Цель ссылки README не найдена:")
        )

    def replace_text(widget: Any, value: str) -> None:
        # Bracket updates with the disabled state to keep displayed output read-only.
        # Replacing the whole value also removes remnants of the previous selection.
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", value)
        widget.configure(state="disabled")

    replace_text(details, "Выберите проблему в таблице, чтобы увидеть рекомендацию.")
    replace_text(plan, "Нажмите «Посмотреть план». Просмотр не изменяет файлы проекта.")

    def parameters() -> tuple[str, str, bool]:
        # This identity covers field values, not a snapshot of repository contents.
        # The controller scans again before applying changes to account for file edits.
        return path.get(), config.get(), overwrite.get()

    def invalidate_plan(*_: Any) -> None:
        nonlocal planned_for
        # A visible old plan must not authorize changes for newly entered parameters.
        # Reset both its identity and the action state when a traced input changes.
        planned_for = None
        apply_button.configure(state="disabled")
        replace_text(plan, "Параметры изменились. Нажмите «Посмотреть план» заново.")

    for variable in (path, config, overwrite):
        variable.trace_add("write", invalidate_plan)

    def show_details(_event: Any = None) -> None:
        # A filter rebuild may remove the selected row before this callback runs.
        # Resolve through the current view and clear details when selection is absent.
        selected = tree.selection()
        item = visible.get(selected[0]) if selected else None
        if item is None:
            replace_text(details, "Выберите проблему в таблице, чтобы увидеть рекомендацию.")
            return
        suggestion = suggestions.get(item.rule_id, item.suggestion or "Проверьте файл вручную.")
        replace_text(
            details,
            f"{labels[item.severity.value]} · {item.rule_id} · {item.path}\n"
            f"{description(item)}\n"
            f"Рекомендация: {suggestion}\n"
            f"Автоисправление: {'доступно в плане' if item.auto_fixable else 'не предусмотрено'}",
        )

    def refresh_results(*_: Any) -> None:
        # Rebuild only the projection; preserve the complete report and its totals.
        # Row IDs refer to indices in that report, not positions after filtering.
        tree.delete(*tree.get_children())
        visible.clear()
        query = search.get().strip().casefold()
        selected_level = {"Ошибки": "error", "Предупреждения": "warning", "Информация": "info"}.get(
            severity.get()
        )
        for index, item in enumerate(findings):
            # Search both core and localized text so either vocabulary can find a row.
            # Case folding handles case differences without changing displayed strings.
            haystack = (
                f"{item.rule_id} {item.path} {item.message} {item.suggestion or ''} "
                f"{description(item)} {suggestions.get(item.rule_id, '')}"
            ).casefold()
            if (selected_level and item.severity.value != selected_level) or query not in haystack:
                continue
            key = str(index)
            visible[key] = item
            tree.insert(
                "",
                "end",
                iid=key,
                values=(labels[item.severity.value], item.rule_id, item.path, description(item)),
                tags=(item.severity.value,),
            )
        totals.set(f"Показано {len(visible)} из {len(findings)}")
        show_details()

    search.trace_add("write", refresh_results)
    severity.trace_add("write", refresh_results)
    tree.bind("<<TreeviewSelect>>", show_details)

    def set_busy(busy: bool) -> None:
        # Returning to idle restores inputs but does not itself authorize applying.
        # A failed operation or ordinary scan leaves planned_for unset and apply disabled.
        for control in controls:
            control.configure(state="disabled" if busy else "normal")
        apply_button.configure(
            state="normal" if not busy and planned_for is not None else "disabled"
        )
        if busy:
            progress.start(12)
        else:
            progress.stop()

    def close() -> None:
        # There is no worker cancellation protocol, especially once writes have begun.
        # Keep the window alive until its polling callback can consume the result.
        if worker.busy:
            messagebox.showinfo(
                "Repo Doctor", "Дождитесь завершения операции перед закрытием окна.", parent=window
            )
            return
        window.destroy()

    window.protocol("WM_DELETE_WINDOW", close)

    def start(mode: str) -> None:
        nonlocal planned_for
        # Read Tk variables here and pass plain values across the worker boundary.
        # The operation closure must never read or mutate a Tk object on that thread.
        selected_path, selected_config, replace = parameters()
        if not selected_path.strip():
            status.set("Сначала выберите папку проекта")
            path_entry.focus_set()
            return
        if mode == "apply":
            # A prior plan and an explicit confirmation are separate write safeguards.
            # Compare all request fields again; the enabled button alone is not authority.
            if planned_for != parameters():
                status.set("Посмотрите актуальный план перед применением")
                return
            if not messagebox.askyesno(
                "Применить исправления?",
                f"Репозиторий: {selected_path}\n"
                f"Замена существующих файлов: {'ДА' if replace else 'нет'}\n\n"
                "Будут записаны локальные файлы из плана. Продолжить?",
                parent=window,
            ):
                return
        # Consume the previous authorization before starting any new operation.
        # An error must not leave an older successful plan available for reuse.
        planned_for = None
        status.set("Выполняется…")
        set_busy(True)
        worker.start(lambda: execute(selected_path, selected_config, mode, overwrite=replace))

        def finish() -> None:
            nonlocal planned_for
            # Poll the controller's queue without joining the worker on the Tk thread.
            # An empty queue means no result yet, not a successful empty report.
            # All widget updates below therefore still execute in the event loop.
            result = worker.poll()
            if result is None:
                window.after(100, finish)
                return
            if result.error:
                # A write failure can leave partial filesystem changes; no rollback is promised.
                # Drop plan authority and ask for a new scan rather than retrying implicitly.
                status.set(
                    "Операция не завершена. Проверьте путь и настройки, затем повторите проверку."
                )
                replace_text(
                    plan, "Актуального плана нет. При сбое записи проверьте проект заново."
                )
                messagebox.showerror("Не удалось выполнить операцию", result.error, parent=window)
            elif result.session is not None:
                findings[:] = result.session.report.violations
                counts = {
                    value: sum(v.severity.value == value for v in findings) for value in labels
                }
                summary.set(
                    f"Ошибки: {counts['error']}   ·   Предупреждения: {counts['warning']}"
                    f"   ·   Информация: {counts['info']}"
                )
                refresh_results()
                names = {
                    "planned": "Будет создан",
                    "created": "Создан",
                    "replaced": "Заменён",
                    "skipped": "Пропущен",
                }
                reasons = {
                    "would create missing file": "Будет создан недостающий файл.",
                    "would replace existing file": "Содержимое будет заменено шаблоном.",
                    "file already exists": "Существующий файл сохранён.",
                    "target is a symlink": "Символическая ссылка пропущена.",
                    "existing file replaced": "Существующий файл заменён шаблоном.",
                    "missing file generated": "Недостающий файл создан из шаблона.",
                }

                def action_title(action_status: str, reason: str) -> str:
                    # Planned replacements share a status with planned creations in the core.
                    # Use the reason to keep the destructive option explicit in the UI.
                    if action_status == "planned" and reason == "would replace existing file":
                        return "Будет заменён"
                    return names.get(action_status, action_status)

                action_text = "\n\n".join(
                    f"{index}. {action_title(item.status, item.reason)}: {item.path}\n"
                    f"{reasons.get(item.reason, item.reason)}"
                    for index, item in enumerate(result.actions, 1)
                )
                # A scan reports problems but has not produced a reviewed change plan.
                # Only plan/apply results populate the action tab with returned file actions.
                if mode == "scan":
                    replace_text(
                        plan,
                        "Проверка завершена. Нажмите «Посмотреть план», "
                        "чтобы увидеть доступные изменения.",
                    )
                    notebook.select(results)
                else:
                    replace_text(plan, action_text or "Автоматические исправления не требуются.")
                    notebook.select(plan_tab)
                # Only a nonempty completed dry run creates a fresh authorization.
                # Applying consumes it; another write requires reviewing another plan.
                if mode == "plan" and result.actions:
                    planned_for = parameters()
                status.set(
                    f"{result.session.root.name}: нарушений {len(findings)}; "
                    f"действий {len(result.actions)}. "
                    + (
                        "Файлы не изменялись."
                        if mode != "apply"
                        else "Повторная проверка завершена."
                    )
                )
            set_busy(False)

        # Schedule polling instead of blocking so repainting, copying and filters still work.
        # The controller serializes operations; callbacks consume one completed result.
        window.after(100, finish)

    scan_button.configure(command=lambda: start("scan"))
    plan_button.configure(command=lambda: start("plan"))
    apply_button.configure(command=lambda: start("apply"))
    window.bind("<Control-Return>", lambda _event: None if worker.busy else start("scan"))
    return window


def main() -> None:
    """Launch GUI with a useful error when this Python has no Tk or display server."""
    try:
        window = create_window()
    except (ImportError, RuntimeError) as exc:
        raise SystemExit(f"GUI недоступен: {exc}. Установите Python с поддержкой Tk.") from exc
    window.mainloop()


if __name__ == "__main__":  # pragma: no cover
    main()
