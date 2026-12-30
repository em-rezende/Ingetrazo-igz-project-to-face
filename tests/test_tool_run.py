# SPDX-License-Identifier: GPL-3.0-or-later
"""Project to Face — the tool run end to end, headless.

The panel's **Project** button ends up in ``run(app)``: it reads the
selection, resolves the target face, writes the projection and hands the
whole edit to IngeTrazo's history as ONE step.  This drives exactly that
path with the app's own ``Scene`` and ``History`` and checks what the user
is left with: the projected groups and layers in the scene, the lines in
the log, and — after Undo — none of it.

Needs the IngeTrazo sources (see ``test_projection.py``: point
``INGETRAZO_SRC`` at a checkout); without them the test is skipped.
"""
import importlib.util
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtGui import QVector3D
from PySide6.QtWidgets import QApplication

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
_PLUGIN_DIR = os.path.join(_ROOT, "igz_project_to_face")

_APP_SRC = os.environ.get("INGETRAZO_SRC") or os.path.join(_ROOT, "ingetrazo-main")
if os.path.isdir(_APP_SRC) and _APP_SRC not in sys.path:
    sys.path.insert(0, _APP_SRC)

pytest.importorskip("core.history", reason="needs the IngeTrazo sources")

from core.group import Group          # noqa: E402
from core.history import History      # noqa: E402
from core.mesh import Mesh            # noqa: E402
from core.scene import Scene          # noqa: E402

V = QVector3D
app_qt = QApplication.instance() or QApplication([])


def _load_tool():
    path = os.path.join(_PLUGIN_DIR, "tools", "project_to_face.py")
    spec = importlib.util.spec_from_file_location("_igz_ptf_test_tool", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tool = _load_tool()


def _box(mesh, x0, y0, z0, x1, y1, z1):
    corners = [V(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    for loop in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4),
                 (1, 3, 7, 5), (3, 2, 6, 7), (2, 0, 4, 6)):
        mesh.add_face([corners[i] for i in loop])


class _Panel:
    """The bits of the side panel the tool talks to."""

    def __init__(self):
        self.lines = []
        self.progress = []

    def log_message(self, message):
        self.lines.append(message)

    def set_progress(self, value, maximum=100):
        self.progress.append((value, maximum))


class _Viewport:
    def __init__(self, scene):
        self.scene = scene
        self.history = History(scene)
        self.notified = 0

    def notify_scene_changed(self):
        self.notified += 1

    def update(self):
        pass


class _App:
    def __init__(self, scene):
        self.scene = scene
        self.viewport = _Viewport(scene)
        self.window = None


def _scene_with_selection():
    """A plate below a bar, plus the plate's top face as the target."""
    scene = Scene()
    mesh = Mesh()
    _box(mesh, -1.0, -1.0, 2.0, 1.0, 1.0, 2.1)
    _box(mesh, -2.0, -0.1, 3.0, 2.0, 0.1, 3.1)
    source = Group(mesh=mesh, name="plate and bar")
    scene.groups.append(source)

    floor = Mesh()
    _box(floor, -5.0, -5.0, -1.0, 5.0, 5.0, 0.0)
    scene.selection = {source, floor.faces[1]}
    return scene, source


def test_the_projection_is_one_undo_step_with_its_layers():
    scene, _source = _scene_with_selection()
    app = _App(scene)
    panel = _Panel()
    groups_before = len(scene.groups)

    tool.run(app, opts={"projection_direction": "axis_z"}, panel=panel)

    names = [g.name for g in scene.groups[groups_before:]]
    assert "Projected - Views" in names, f"groups: {names}"
    assert "Projected - Hidden" in names, f"groups: {names}"
    layers = {ly.name for ly in scene.layers}
    assert {"Projected - Views", "Projected - Hidden",
            "Projected - Contour"} <= layers, f"layers: {layers}"

    history = app.viewport.history
    assert len(history.undo_stack) == 1, "the whole run is ONE step"
    assert any("Projection completed" in line for line in panel.lines)

    # Undo takes the groups AND the layers away, in one go.
    history.undo()
    assert len(scene.groups) == groups_before
    assert not (layers_after := {ly.name for ly in scene.layers} & {
        "Projected - Views", "Projected - Hidden", "Projected - Contour"}), (
        f"layers left behind: {layers_after}")

    # Redo puts it all back.
    history.redo()
    assert len(scene.groups) == groups_before + 2


def test_the_log_lines_are_translated(monkeypatch):
    scene, _source = _scene_with_selection()
    app = _App(scene)
    panel = _Panel()
    core = tool._core_pkg
    core._active_lang = None
    monkeypatch.setattr(core, "_plugin_lang", lambda: "es")

    tool.run(app, opts={"projection_direction": "axis_z"}, panel=panel)

    assert any("Proyección completada" in line for line in panel.lines), panel.lines
    assert any("Iniciando la proyección" in line for line in panel.lines), panel.lines


def test_the_target_pick_tool_can_be_built():
    """``tools.base.Tool`` declares ``on_deactivate`` abstract: the pick tool
    must answer it or it cannot even be built when the user has no face."""
    scene, source = _scene_with_selection()
    picker = tool._PickTargetFaceTool(_App(scene), scene, [source])
    assert picker.name
    picker.on_deactivate(app_qt)
