# SPDX-License-Identifier: GPL-3.0-or-later
"""Project to Face — the projection pass, headless.

The visible/hidden split is IngeTrazo's own ``core.hlr`` pass, so it is
checked against an answer a drafter would give: a bar seen from below
through a plate has its middle hidden, and the silhouette of an L-shaped
body comes back as the L — not as the hull around it.

The command is driven the way the panel drives it: a target group, a back
group and a progress callback.  It is run once more with ``core.hlr``
switched off, which must still finish — that is the NumPy fallback, the
path a build without ``core.hlr`` would take.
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

#: Where the IngeTrazo sources are: ``core.hlr`` and ``core.group`` are the
#: app's own, so the test needs them on ``sys.path``.  Point ``INGETRAZO_SRC``
#: at a checkout (or unpacked build); without it the test is skipped.
_APP_SRC = os.environ.get("INGETRAZO_SRC") or os.path.join(_ROOT, "ingetrazo-main")
if os.path.isdir(_APP_SRC) and _APP_SRC not in sys.path:
    sys.path.insert(0, _APP_SRC)

pytest.importorskip("core.hlr", reason="needs the IngeTrazo sources")

from core.group import Group          # noqa: E402
from core.mesh import Mesh            # noqa: E402
from core.scene import Scene          # noqa: E402

V = QVector3D
app = QApplication.instance() or QApplication([])


def _load_projection():
    path = os.path.join(_PLUGIN_DIR, "core", "projection.py")
    spec = importlib.util.spec_from_file_location("_igz_ptf_test_projection", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


projection = _load_projection()


def _box(mesh, x0, y0, z0, x1, y1, z1):
    """A closed axis-aligned box: 6 faces, 12 edges."""
    corners = [V(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    for loop in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4),
                 (1, 3, 7, 5), (3, 2, 6, 7), (2, 0, 4, 6)):
        mesh.add_face([corners[i] for i in loop])


def _floor_face(z=0.0):
    """A slab whose top face is the target: a 10 × 10 plane at ``z``."""
    mesh = Mesh()
    _box(mesh, -5.0, -5.0, z - 1.0, 5.0, 5.0, z)
    return mesh.faces[1]


def _run(instances, target_face, *, style="hidden", direction="axis_z",
         flatten=False, contour=True, separate=True, edges=None):
    scene = Scene()
    for inst in instances:
        scene.groups.append(inst)
    main = Group(mesh=Mesh(), name="Projected - Views")
    back = Group(mesh=Mesh(), name="Projected - Hidden")
    steps = []
    created = projection.project_instances_to_face(
        source_instances=list(instances),
        target_face=target_face,
        scene=scene,
        projection_style=style,
        projection_direction=direction,
        flatten_xy=flatten,
        create_contour_face=contour,
        target_container=main,
        layer_name="Projected - Views",
        separate_back_edges=separate,
        back_container=back,
        back_layer_name="Projected - Hidden",
        progress_cb=lambda cur, tot: steps.append((cur, tot)),
        edges_by_instance=edges,
    )
    return created, main, back, steps


def _plate_and_bar():
    """A 2 × 2 plate at z 2, and a 4-long bar above it at z 3."""
    mesh = Mesh()
    _box(mesh, -1.0, -1.0, 2.0, 1.0, 1.0, 2.1)
    _box(mesh, -2.0, -0.1, 3.0, 2.0, 0.1, 3.1)
    return Group(mesh=mesh, name="plate and bar")



def test_hidden_lines_are_split_by_the_occluder():
    """Seen from below, the plate hides the middle of the bar: those spans
    come back as hidden edges, on the hidden layer, and nothing else does."""
    source = _plate_and_bar()
    created, main, back, _steps = _run([source], _floor_face())

    assert created > 0
    assert back.mesh.edges, "the bar's middle must be hidden by the plate"
    assert all(edge.layer == "Projected - Hidden" for edge in back.mesh.edges)
    layers = {edge.layer for edge in main.mesh.edges}
    assert layers <= {"Projected - Views", "Projected - Contour"}
    assert "Projected - Views" in layers
    # Every hidden piece is a middle span of the bar: x from -1 to 1, y ±0.1.
    for edge in back.mesh.edges:
        assert abs(abs(edge.a.x()) - 1.0) < 1e-4
        assert abs(abs(edge.b.x()) - 1.0) < 1e-4
        assert abs(edge.a.y() - edge.b.y()) < 1e-6
        assert abs(edge.a.y()) < 0.2


def test_edges_land_on_the_target_plane():
    _created, main, back, _steps = _run([_plate_and_bar()], _floor_face())
    for edge in list(main.mesh.edges) + list(back.mesh.edges):
        assert abs(edge.a.z()) < 1e-6
        assert abs(edge.b.z()) < 1e-6


def test_contour_faces_cover_the_silhouette_only():
    """An L-shaped body projects as an L: its contour faces tile the L
    (1.75 m²), not the 2.875 m² of the hull around it."""
    mesh = Mesh()
    _box(mesh, 0.0, 0.0, 1.0, 2.0, 0.5, 1.5)
    _box(mesh, 0.0, 0.5, 1.0, 0.5, 2.0, 1.5)
    source = Group(mesh=mesh, name="L")

    _created, main, _back, _steps = _run([source], _floor_face())

    faces = [f for f in main.mesh.faces
             if f.attrs.get("layer") == "Projected - Contour"]
    assert faces, "the silhouette must close into a face"
    total = sum(f.area() for f in faces)
    assert abs(total - 1.75) < 1e-6


def test_progress_is_monotonic_and_reaches_the_total():
    source = _plate_and_bar()
    _created, _main, _back, steps = _run([source], _floor_face())

    assert steps, "the pass reported nothing"
    total = steps[-1][1]
    assert total == len(source.mesh.edges)
    assert steps[-1][0] == total
    assert all(b[0] >= a[0] for a, b in zip(steps, steps[1:]))


def test_flatten_lays_a_vertical_face_on_xy():
    """A wall's face is not horizontal: flattening must still put every
    projected line on z = 0, through the quaternion computed once."""
    mesh = Mesh()
    _box(mesh, 1.0, -0.5, 0.0, 1.5, 0.5, 1.0)
    source = Group(mesh=mesh, name="beside the wall")
    wall = Mesh()
    _box(wall, -5.0, -5.0, -5.0, 0.0, 5.0, 5.0)
    face = max(wall.faces,
               key=lambda f: f.normal().x() if f.normal().x() > 0.9 else -1.0)

    _created, main, _back, steps = _run([source], face, direction="axis_x",
                                       flatten=True)

    assert main.mesh.edges
    for edge in main.mesh.edges:
        assert abs(edge.a.z()) < 1e-6
        assert abs(edge.b.z()) < 1e-6
    assert steps[-1][0] == steps[-1][1]


def test_contour_keeps_the_hole_of_a_washer():
    """A ring seen face on has a void in the middle: the contour face comes
    back with that hole, which a convex hull over the outline never had."""
    mesh = Mesh()
    mesh.add_face([V(0.0, 0.0, 1.0), V(2.0, 0.0, 1.0),
                   V(2.0, 2.0, 1.0), V(0.0, 2.0, 1.0)],
                  [[V(0.75, 0.75, 1.0), V(0.75, 1.25, 1.0),
                    V(1.25, 1.25, 1.0), V(1.25, 0.75, 1.0)]])
    source = Group(mesh=mesh, name="washer")

    _created, main, _back, _steps = _run([source], _floor_face())

    faces = [f for f in main.mesh.faces
             if f.attrs.get("layer") == "Projected - Contour"]
    assert len(faces) == 1
    assert len(faces[0].hole_loops) == 1
    assert abs(faces[0].net_area() - 3.75) < 1e-6


def test_wireframe_needs_no_hidden_line_pass():
    created, _main, back, steps = _run([_plate_and_bar()], _floor_face(),
                                       style="wireframe")

    assert created > 0
    assert not back.mesh.edges
    assert steps[-1][0] == steps[-1][1]


def test_without_core_hlr_the_pass_still_finishes(monkeypatch):
    monkeypatch.setattr(projection, "_HLR", None)      # no core.hlr at all

    created, main, back, steps = _run([_plate_and_bar()], _floor_face())

    assert created > 0
    assert main.mesh.edges
    assert back.mesh.edges
    assert steps[-1][0] == steps[-1][1]


def test_the_edges_read_by_the_caller_are_the_ones_projected():
    """``edges_by_instance`` is what the tool read for its count; the pass
    must use it instead of folding every group a second time."""
    source = _plate_and_bar()
    world_edges = projection._load_world_helpers()[0]
    edges = [(source, list(world_edges(source)))]

    created, main, _back, steps = _run([source], _floor_face(), edges=edges)

    assert steps[-1][1] == len(edges[0][1])
    assert created > 0
    assert main.mesh.edges
