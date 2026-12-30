# SPDX-License-Identifier: GPL-3.0-or-later
"""Project to Face plugin entry point for IngeTrazo."""

from __future__ import annotations

import importlib.util
import inspect
import os
from PySide6.QtCore import QEvent, QObject, QSettings, QSize, QTimer
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QToolBar

#: Read by IngeTrazo's extension manager (``core.extensions.plugin_version``)
#: to tell which version is installed and whether the catalog has a newer
#: one — keep it in step with the catalog entry and the Release tag.
__version__ = "1.0.0"

_HERE = os.path.dirname(os.path.abspath(__file__))
_CORE_DIR = os.path.join(_HERE, "core")
_TOOLS_DIR = os.path.join(_HERE, "tools")


def _load_mod(path: str, alias: str):
    spec = importlib.util.spec_from_file_location(alias, path)
    if not spec or not spec.loader:
        raise ImportError(f"Could not load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_core_init = _load_mod(os.path.join(_CORE_DIR, "__init__.py"), "_igz_ptf_init_core")
tr = _core_init.tr
load_icon = getattr(_core_init, "load_icon", None)


def _resolve_toolbar_icon_px() -> int | None:
    try:
        from views.icons import toolbar_icon_px
        px = toolbar_icon_px()
        if isinstance(px, (int, float)) and int(px) > 0:
            return int(px)
    except Exception:
        pass
    try:
        val = QSettings().value("ui/toolbar_icon_px", None)
        if val is not None:
            px = int(val)
            if px > 0:
                return px
    except Exception:
        pass
    return None


def _sync_toolbar_icon_size(toolbar: QToolBar | None) -> None:
    if toolbar is None:
        return
    px = _resolve_toolbar_icon_px()
    if px is not None:
        size = QSize(px, px)
        if toolbar.iconSize() != size:
            toolbar.setIconSize(size)


class _ThemeWatch(QObject):
    def __init__(self, actions, refresh):
        super().__init__()
        self._actions = actions
        self._refresh = refresh

    def eventFilter(self, obj, event):  # noqa: N802
        if event.type() in (
            QEvent.PaletteChange,
            QEvent.ApplicationPaletteChange,
            QEvent.StyleChange,
        ):
            try:
                self._refresh(self._actions)
            except Exception:
                pass
        return False


def _icon_for(name: str, window) -> QIcon:
    if callable(load_icon):
        icon = load_icon(name, window)
        if icon is not None and not icon.isNull():
            return icon
    return QIcon()


def _refresh_icons(window, actions, toolbar: QToolBar | None = None):
    _sync_toolbar_icon_size(toolbar)
    for action, icon_name in actions:
        try:
            action.setIcon(_icon_for(icon_name, window))
        except Exception:
            pass


def _apply_tab_icon(app, window, dock, panel, icon) -> None:
    if dock is None or icon is None or icon.isNull():
        return
    if hasattr(dock, "setWindowIcon"):
        dock.setWindowIcon(icon)
    if panel is not None and hasattr(panel, "setWindowIcon"):
        panel.setWindowIcon(icon)

    # Caso o IngeTrazo exponha algum método específico para ícone de aba/dock
    for method_name in ("set_panel_icon", "set_dock_icon"):
        fn = getattr(app, method_name, None)
        if callable(fn):
            try:
                fn(dock, icon)
                return
            except TypeError:
                try:
                    fn("igz_project_to_face", icon)
                    return
                except Exception:
                    pass
            except Exception:
                pass


def _parameters_of(fn) -> set:
    """Parameter names of ``fn``; empty when its signature cannot be read."""
    try:
        return set(inspect.signature(fn).parameters)
    except (TypeError, ValueError):
        return set()


def setup(app) -> None:
    window = getattr(app, "window", None)
    if window is None:
        return

    mod_t = _load_mod(
        os.path.join(_TOOLS_DIR, "project_to_face.py"), "_igz_ptf_init_tool"
    )
    mod_p = _load_mod(os.path.join(_CORE_DIR, "panel.py"), "_igz_ptf_init_panel")

    panel = mod_p.make_panel(app, window)
    dock = None

    add_panel = getattr(app, "add_panel", None)
    if callable(add_panel):
        icon_tab = _icon_for("prj2face_tab", window)
        # ``icon=`` is the documented way for the tab to carry the plugin's
        # own icon (it follows the theme).  A build of API 2 from before it
        # has no such argument, so ask the signature first: a failed call
        # would have made a second dock.
        accepts_icon = "icon" in _parameters_of(add_panel)
        dock = add_panel(
            tr("Project to Face"),
            panel,
            name="igz_project_to_face",
            stretch=1,
            **({"icon": icon_tab} if accepts_icon else {}),
        )
        _apply_tab_icon(app, window, dock, panel, icon_tab)

    panel.project_requested.connect(
        lambda params, p=panel: mod_t.run_with_params(app, params, panel=p)
    )

    toolbar = window.addToolBar(tr("Project to Face"))
    toolbar.setObjectName("igz_project_to_face_toolbar")
    _sync_toolbar_icon_size(toolbar)

    # A submenu of its own in Extensions: ``app.add_menu`` is the documented
    # call (it places it above the menu's own entries and tells the window
    # whose it is).  The menu-bar scan stays as a fallback for a build that
    # does not offer it.
    submenu = None
    add_menu = getattr(app, "add_menu", None)
    if callable(add_menu):
        try:
            submenu = add_menu(tr("Project to Face"))
        except Exception:
            submenu = None
    if submenu is None:
        menu_bar = window.menuBar() if hasattr(window, "menuBar") else None
        if menu_bar is not None:
            for act in menu_bar.actions():
                if act.text() == tr("Extensions"):
                    parent_menu = act.menu()
                    if parent_menu is not None:
                        submenu = parent_menu.addMenu(tr("Project to Face"))
                    break

    actions_for_theme = []

    action_project = QAction(
        _icon_for("prj2face", window),
        tr("Project to Face"),
        window,
    )
    action_project.setToolTip(
        tr("Project selected groups or components onto a target face.")
    )
    action_project.setStatusTip(
        tr("Project selected groups or components onto a target face.")
    )
    action_project.triggered.connect(
        lambda _checked=False, p=panel: mod_t.run(app, panel=p)
    )
    toolbar.addAction(action_project)
    if submenu is not None:
        submenu.addAction(action_project)
    actions_for_theme.append((action_project, "prj2face"))

    _panel_dock = dock

    def _toggle_or_show_panel(_checked=False):
        if _panel_dock is None:
            return
        try:
            if _panel_dock.isVisible():
                _panel_dock.hide()
            else:
                _panel_dock.setVisible(True)
                _panel_dock.raise_()
                if _panel_dock.widget() is not None:
                    _panel_dock.widget().setFocus()
        except Exception:
            pass

    action_panel = QAction(
        _icon_for("prj2face_panel", window),
        tr("Panel"),
        window,
    )
    action_panel.setToolTip(tr("Show or hide the side panel."))
    action_panel.setStatusTip(tr("Show or hide the side panel."))
    action_panel.triggered.connect(_toggle_or_show_panel)
    toolbar.addAction(action_panel)
    if submenu is not None:
        submenu.addAction(action_panel)
    actions_for_theme.append((action_panel, "prj2face_panel"))

    _sync_toolbar_icon_size(toolbar)
    QTimer.singleShot(0, lambda t=toolbar: _sync_toolbar_icon_size(t))

    try:
        watch = _ThemeWatch(
            actions_for_theme,
            lambda acts: _refresh_icons(window, acts, toolbar=toolbar),
        )
        window.installEventFilter(watch)
        toolbar._igz_ptf_watch = watch
    except Exception:
        pass
