"""Headless widget-boundary checks; native appearance is inspected separately."""

from __future__ import annotations

import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from repo_doctor import gui


class Variable:
    def __init__(self, value: Any = "") -> None:
        self.value = value
        self.callbacks: list[Any] = []

    def get(self) -> Any:
        return self.value

    def set(self, value: Any) -> None:
        self.value = value
        for callback in self.callbacks:
            callback()

    def trace_add(self, mode: str, callback: Any) -> None:
        self.callbacks.append(callback)


class Widget:
    widgets: list[Widget] = []

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.options = kwargs
        self.rows: list[Any] = []
        self.text = ""
        self.pending: list[Any] = []
        self.protocols: dict[str, Any] = {}
        self.destroyed = False
        self.bindings: dict[str, Any] = {}
        self.selected: tuple[str, ...] = ()
        self.widgets.append(self)

    def __getattr__(self, name: str) -> Any:
        return lambda *args, **kwargs: None

    def configure(self, *args: Any, **kwargs: Any) -> None:
        self.options.update(kwargs)

    def theme_names(self) -> tuple[str, ...]:
        return ("clam",)

    def bind(self, event: str, callback: Any) -> None:
        self.bindings[event] = callback

    def selection(self) -> tuple[str, ...]:
        return self.selected

    def after(self, delay: int, callback: Any) -> None:
        self.pending.append(callback)

    def protocol(self, name: str, callback: Any) -> None:
        self.protocols[name] = callback

    def destroy(self) -> None:
        self.destroyed = True

    def get_children(self) -> list[Any]:
        return list(self.rows)

    def delete(self, *args: Any) -> None:
        self.rows.clear()
        self.text = ""

    def insert(self, *args: Any, **kwargs: Any) -> None:
        if "values" in kwargs:
            self.rows.append((kwargs["iid"], kwargs["values"]))
        else:
            self.text = args[-1]


@pytest.fixture
def desktop(monkeypatch: pytest.MonkeyPatch) -> tuple[Any, list[Any]]:
    Widget.widgets = []
    messages: list[Any] = []
    dialogs = SimpleNamespace(
        askyesno=lambda *a, **k: False,
        showerror=lambda *a, **k: messages.append(a),
        showinfo=lambda *a, **k: messages.append(a),
    )
    tk = SimpleNamespace(
        Tk=Widget,
        TclError=RuntimeError,
        StringVar=Variable,
        BooleanVar=Variable,
        Text=Widget,
        ttk=SimpleNamespace(
            **{
                name: type(name, (Widget,), {})
                for name in (
                    "Frame",
                    "Label",
                    "Entry",
                    "Button",
                    "Checkbutton",
                    "Treeview",
                    "Scrollbar",
                    "Style",
                    "Notebook",
                    "Combobox",
                    "Progressbar",
                )
            }
        ),
        filedialog=SimpleNamespace(askdirectory=lambda **k: "", askopenfilename=lambda **k: ""),
        messagebox=dialogs,
    )
    monkeypatch.setitem(sys.modules, "tkinter", tk)
    return tk, messages


def settle(window: Widget, status: Variable) -> None:
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        window.pending.pop(0)()
        if status.get() != "Выполняется…":
            return
        time.sleep(0.005)
    pytest.fail("GUI worker did not complete")


def test_desktop_scan_plan_confirmation_and_errors(desktop: Any, tmp_path: Path) -> None:
    tk, messages = desktop
    window = gui.create_window()
    widgets = Widget.widgets
    entries = [w for w in widgets if type(w).__name__ == "Entry"]
    path = entries[0].options["textvariable"]
    status = next(
        w.options["textvariable"]
        for w in widgets
        if w.options.get("textvariable")
        and w.options["textvariable"].get() == "Выберите папку проекта, чтобы начать проверку"
    )
    buttons = {
        w.options["text"]: w for w in widgets if "command" in w.options and "text" in w.options
    }
    path.set(str(tmp_path))
    assert buttons["Применить исправления"].options["state"] == "disabled"
    buttons["Проверить проект"].options["command"]()
    assert buttons["Проверить проект"].options["state"] == "disabled"
    window.protocols["WM_DELETE_WINDOW"]()
    assert not window.destroyed
    assert messages and "Дождитесь" in messages[-1][1]
    settle(window, status)
    assert "нарушений 5" in status.get()
    assert buttons["Проверить проект"].options["state"] == "normal"
    buttons["Посмотреть план"].options["command"]()
    settle(window, status)
    assert "действий 5" in status.get()
    assert buttons["Применить исправления"].options["state"] == "normal"
    buttons["Применить исправления"].options["command"]()
    assert not list(tmp_path.iterdir())
    tk.messagebox.askyesno = lambda *a, **k: True
    buttons["Применить исправления"].options["command"]()
    settle(window, status)
    assert "нарушений 0" in status.get()
    assert (tmp_path / "README.md").is_file()
    path.set(str(tmp_path / "missing"))
    buttons["Проверить проект"].options["command"]()
    settle(window, status)
    assert messages and "ScanError" in messages[-1][1]
    window.protocols["WM_DELETE_WINDOW"]()
    assert window.destroyed


def test_filters_details_and_plan_invalidation(desktop: Any, tmp_path: Path) -> None:
    gui.create_window()
    window = Widget.widgets[0]
    entries = [w for w in Widget.widgets if type(w).__name__ == "Entry"]
    path, config, search = [w.options["textvariable"] for w in entries[:3]]
    status = next(
        w.options["textvariable"]
        for w in Widget.widgets
        if w.options.get("textvariable")
        and w.options["textvariable"].get().startswith("Выберите папку")
    )
    buttons = {
        w.options["text"]: w
        for w in Widget.widgets
        if "command" in w.options and "text" in w.options
    }
    tree = next(w for w in Widget.widgets if "columns" in w.options)
    level = next(w.options["textvariable"] for w in Widget.widgets if "values" in w.options)
    path.set(str(tmp_path))
    buttons["Посмотреть план"].options["command"]()
    settle(window, status)
    assert len(tree.rows) == 5
    assert buttons["Применить исправления"].options["state"] == "normal"
    search.set("readme")
    assert len(tree.rows) == 1
    tree.selected = (tree.rows[0][0],)
    tree.bindings["<<TreeviewSelect>>"]()
    assert any(
        "Рекомендация:" in widget.text and "required-readme" in widget.text
        for widget in Widget.widgets
    )
    search.set("ЛИЦЕНЗ")
    assert len(tree.rows) == 1
    assert tree.rows[0][1][1] == "required-license"
    search.set("правообладателя")
    assert len(tree.rows) == 1
    assert tree.rows[0][1][1] == "required-license"
    level.set("Информация")
    assert not tree.rows
    search.set("")
    level.set("Все уровни")
    assert len(tree.rows) == 5
    config.set("changed.yml")
    assert buttons["Применить исправления"].options["state"] == "disabled"
    buttons["Применить исправления"].options["command"]()
    assert "актуальный план" in status.get()
    assert not list(tmp_path.iterdir())
    config.set("")
    buttons["Посмотреть план"].options["command"]()
    settle(window, status)
    readme = tmp_path / "README.md"
    readme.write_text("User content\n", encoding="utf-8")
    overwrite = next(
        w.options["variable"] for w in Widget.widgets if type(w).__name__ == "Checkbutton"
    )
    overwrite.set(True)
    assert buttons["Применить исправления"].options["state"] == "disabled"
    buttons["Применить исправления"].options["command"]()
    assert "актуальный план" in status.get()
    assert readme.read_text(encoding="utf-8") == "User content\n"
    buttons["Посмотреть план"].options["command"]()
    settle(window, status)
    assert buttons["Применить исправления"].options["state"] == "normal"
    assert any("Будет заменён: README.md" in widget.text for widget in Widget.widgets)
    assert not any("Будет создан: README.md" in widget.text for widget in Widget.widgets)
    assert readme.read_text(encoding="utf-8") == "User content\n"
    overwrite.set(False)
    assert buttons["Применить исправления"].options["state"] == "disabled"
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / ".env").write_text("", encoding="utf-8")
    buttons["Проверить проект"].options["command"]()
    settle(window, status)
    search.set("nested/.env")
    assert len(tree.rows) == 1
    assert tree.rows[0][1][2] == "nested/.env"


def test_empty_project_does_not_start_worker(desktop: Any) -> None:
    window = gui.create_window()
    button = next(w for w in Widget.widgets if w.options.get("text") == "Проверить проект")
    button.options["command"]()
    assert window.pending == []
    assert any(
        w.options.get("textvariable")
        and w.options["textvariable"].get() == "Сначала выберите папку проекта"
        for w in Widget.widgets
    )


def test_main_reports_missing_tk(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing() -> None:
        raise ImportError("tkinter")

    monkeypatch.setattr(gui, "create_window", missing)
    with pytest.raises(SystemExit, match="поддержкой Tk"):
        gui.main()


def test_main_enters_loop(desktop: Any) -> None:
    gui.main()
