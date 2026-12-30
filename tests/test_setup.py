# SPDX-License-Identifier: GPL-3.0-or-later
"""Project to Face — ``setup(app)``, the way IngeTrazo calls it.

The extension loader imports the package by file path under a private name
(``core.extensions._import_by_path``) and calls its module-level
``setup(app)`` with an ``ExtensionApp``.  This does the same with a stand-in
for that handle and a real ``QMainWindow``, and checks what the plugin
registers: the side panel (with its icon), the toolbar and the submenu in
Extensions.

A build of API 2 from before ``add_panel(…, icon=…)`` must still load — the
plugin asks for the parameter instead of calling blindly.
"""
import importlib.util
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QMainWindow, QMenu, QToolBar

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
_PACKAGE_DIR = os.path.join(_ROOT, "igz_project_to_face")

app_qt = QApplication.instance() or QApplication([])


def _load_plugin():
    """Import the package the way the IngeTrazo loader does."""
    init = os.path.join(_PACKAGE_DIR, "__init__.py")
    spec = importlib.util.spec_from_file_location(
        "ingetrazo_plugin_igz_project_to_face",
        init,
        submodule_search_locations=[_PACKAGE_DIR],
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _FakeApp:
    """What ``ExtensionApp`` offers that this plugin uses."""

    api_version = 2
    key = "igz_project_to_face"

    def __init__(self, window):
        self.window = window
        self.viewport = None
        self.scene = None
        self.panels = []
        self.menus = []

    def add_panel(self, title, widget, name=None, *, panel=None, stretch=0,
                  start_hidden=False, icon=None):
        self.panels.append({"title": title, "widget": widget, "name": name,
                            "stretch": stretch, "icon": icon})
        return None            # a dock, in the real window

    def add_menu(self, title):
        menu = QMenu(title, self.window)
        self.menus.append(menu)
        return menu


class _LegacyApp(_FakeApp):
    """API 2 from before ``add_panel`` learned ``icon=``."""

    def add_panel(self, title, widget, name=None, *, panel=None, stretch=0,
                  start_hidden=False):
        self.panels.append({"title": title, "widget": widget, "name": name,
                            "stretch": stretch, "icon": None})
        return None


def test_setup_registers_panel_toolbar_and_menu():
    window = QMainWindow()
    app = _FakeApp(window)
    plugin = _load_plugin()

    plugin.setup(app)

    assert plugin.__version__
    assert len(app.panels) == 1
    entry = app.panels[0]
    assert entry["name"] == "igz_project_to_face"
    assert entry["title"] == "Project to Face"
    assert entry["widget"] is not None

    toolbar = window.findChild(QToolBar, "igz_project_to_face_toolbar")
    assert toolbar is not None, "the toolbar must carry its stable objectName"
    assert len(toolbar.actions()) == 2

    assert app.menus, "a submenu of its own in Extensions (app.add_menu)"
    assert [a.text() for a in app.menus[0].actions()] == ["Project to Face", "Panel"]


def test_setup_still_loads_without_the_icon_argument():
    """API 2 before ``add_panel(…, icon=…)``: the panel is made anyway."""
    window = QMainWindow()
    app = _LegacyApp(window)

    _load_plugin().setup(app)

    assert app.panels, "the panel must still be registered"
    assert app.panels[0]["icon"] is None



def test_setup_without_a_window_does_nothing():
    class _NoWindow:
        window = None

    _load_plugin().setup(_NoWindow())    # must not raise
