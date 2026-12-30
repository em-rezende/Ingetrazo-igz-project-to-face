# SPDX-License-Identifier: GPL-3.0-or-later
"""Project to Face — main tool in IngeTrazo (side-panel driven)."""

import importlib.util
import math
import os
from PySide6.QtGui import QVector3D
from PySide6.QtWidgets import QMessageBox

try:
    from core.history import InsertGroupCommand
except Exception:
    InsertGroupCommand = None

try:
    from core.history import SnapshotImport
except Exception:
    SnapshotImport = None

try:
    from core.layers import Layer
except Exception:
    Layer = None

try:
    from core.group import Group as _CoreGroup, Mesh as _CoreMesh
except Exception:
    _CoreGroup = None
    _CoreMesh = None

try:
    from tools.base import Tool as _BaseTool
except Exception:
    _BaseTool = object

_TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
_PLUGIN_DIR = os.path.dirname(_TOOLS_DIR)
_CORE_DIR = os.path.join(_PLUGIN_DIR, "core")


def _load_module_from(path: str, alias: str):
    spec = importlib.util.spec_from_file_location(alias, path)
    if not spec or not spec.loader:
        raise ImportError(f"Could not load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_core_module(mod_name: str):
    return _load_module_from(
        os.path.join(_CORE_DIR, f"{mod_name}.py"), f"_igz_ptf_{mod_name}"
    )


_core_pkg = _load_core_module("__init__")
_limits_mod = _load_core_module("limits")
_projection_mod = _load_core_module("projection")
_world_mod = _load_core_module("world")

tr = _core_pkg.tr
check_edge_count = _limits_mod.check_edge_count
project_instances_to_face = _projection_mod.project_instances_to_face
is_instance = _world_mod.is_instance
world_edges = _world_mod.world_edges
world_faces = _world_mod.world_faces

_LAST_CFG: dict = {
    "projection_style": "hidden",
    "projection_direction": "face_normal",
    "observer_x": 0.0,
    "observer_y": 0.0,
    "observer_z": 10.0,
    "create_group": True,
    "group_name": "Projected - Views",
    "flatten_xy": False,
    "create_contour_face": True,
    "contour_layer_name": "Projected - Contour",
    "layer_name": "Projected - Views",
    "linetype": "continuous",
    "color_hex": "#1E88E5",
    "separate_back_edges": True,
    "back_layer_name": "Projected - Hidden",
    "back_linetype": "dashed",
    "create_back_group": True,
    "back_group_name": "Projected - Hidden",
    "back_color_hex": "#607D8B",
}


def _get_scene(app):
    scene = getattr(app, "scene", None)
    if scene is not None:
        return scene
    vp = getattr(app, "viewport", None)
    if vp is not None and getattr(vp, "scene", None) is not None:
        return vp.scene
    win = getattr(app, "window", None)
    return getattr(win, "scene", None)


def _get_history(app):
    vp = getattr(app, "viewport", None)
    for obj in (vp, app, getattr(app, "window", None), _get_scene(app)):
        h = getattr(obj, "history", None)
        if h is not None and hasattr(h, "execute"):
            return h
    return None


def _find_target_face(selection):
    for item in selection:
        if type(item).__name__ == "Face":
            return item
    return None


def _to_qvec(val) -> QVector3D | None:
    if val is None:
        return None
    if callable(val):
        try:
            val = val()
        except Exception:
            return None
    if isinstance(val, QVector3D):
        return QVector3D(val.x(), val.y(), val.z())
    if hasattr(val, "position"):
        return _to_qvec(val.position)
    if hasattr(val, "x") and hasattr(val, "y") and hasattr(val, "z"):
        try:
            x = val.x() if callable(val.x) else val.x
            y = val.y() if callable(val.y) else val.y
            z = val.z() if callable(val.z) else val.z
            return QVector3D(float(x), float(y), float(z))
        except Exception:
            return None
    if isinstance(val, (tuple, list)) and len(val) >= 3:
        try:
            return QVector3D(float(val[0]), float(val[1]), float(val[2]))
        except Exception:
            return None
    return None


def _point_to_segment_dist_sq(p: QVector3D, a: QVector3D, b: QVector3D) -> float:
    ab = b - a
    len_sq = ab.lengthSquared()
    if len_sq <= 1e-14:
        return (p - a).lengthSquared()
    t = max(0.0, min(1.0, QVector3D.dotProduct(p - a, ab) / len_sq))
    proj = a + ab * t
    return (p - proj).lengthSquared()


def _point_in_or_near_face(pt: QVector3D, face, tol: float = 0.25) -> float | None:
    """Return distance score if `pt` is near `face` (works for faces inside groups too)."""
    verts_raw = getattr(face, "vertices", None)
    if callable(verts_raw):
        try:
            verts_raw = verts_raw()
        except Exception:
            verts_raw = []
    pts = [q for q in (_to_qvec(v) for v in (verts_raw or [])) if q is not None]
    if len(pts) < 3:
        return None

    centroid = QVector3D(
        sum(p.x() for p in pts) / len(pts),
        sum(p.y() for p in pts) / len(pts),
        sum(p.z() for p in pts) / len(pts),
    )

    n_raw = getattr(face, "normal", None)
    if callable(n_raw):
        try:
            n_raw = n_raw()
        except Exception:
            n_raw = None
    normal = _to_qvec(n_raw)
    if normal is None or normal.length() < 1e-9:
        e1 = pts[1] - pts[0]
        e2 = pts[2] - pts[0]
        normal = QVector3D.crossProduct(e1, e2)
    if normal.length() < 1e-9:
        return None
    normal.normalize()

    plane_dist = abs(QVector3D.dotProduct(pt - centroid, normal))
    if plane_dist > tol:
        return None

    min_edge_sq = min(
        _point_to_segment_dist_sq(pt, pts[i], pts[(i + 1) % len(pts)])
        for i in range(len(pts))
    )
    radius_sq = max((p - centroid).lengthSquared() for p in pts) + tol * tol
    if (pt - centroid).lengthSquared() > radius_sq * 2.25:
        return None

    return plane_dist + math.sqrt(min_edge_sq) * 0.1


def _find_face_at_click(scene, ctx) -> object | None:
    """Find clicked face from context, selection, or any scene group/instance face."""
    for attr in ("face", "picked_face", "hit_face"):
        cand = getattr(ctx, attr, None)
        if cand is not None and type(cand).__name__ == "Face":
            return cand

    sel = list(getattr(scene, "selection", None) or [])
    sel_face = _find_target_face(sel)
    if sel_face is not None:
        return sel_face

    click_pt = None
    for attr in ("world", "point", "hit_point", "pos_world"):
        click_pt = _to_qvec(getattr(ctx, attr, None))
        if click_pt is not None:
            break
    if click_pt is None:
        return None

    best_face = None
    best_score = float("inf")

    candidates_containers = []
    for attr in ("groups", "placements", "instances"):
        items = getattr(scene, attr, None)
        if isinstance(items, (list, tuple)):
            candidates_containers.extend(items)

    for inst in candidates_containers:
        if not is_instance(inst):
            continue
        for f in world_faces(inst):
            score = _point_in_or_near_face(click_pt, f)
            if score is not None and score < best_score:
                best_score = score
                best_face = f

    scene_faces = getattr(scene, "faces", None)
    if isinstance(scene_faces, (list, tuple)):
        for f in scene_faces:
            score = _point_in_or_near_face(click_pt, f)
            if score is not None and score < best_score:
                best_score = score
                best_face = f

    return best_face


def _ensure_layer(scene, layer_name: str, linetype: str = "continuous"):
    if not layer_name:
        return None
    layers = getattr(scene, "layers", None)
    if not isinstance(layers, list):
        return None

    target = next((lyr for lyr in layers if getattr(lyr, "name", None) == layer_name), None)
    if target is None and Layer is not None:
        try:
            target = Layer(name=layer_name)
        except TypeError:
            try:
                target = Layer(layer_name)
            except Exception:
                target = None
        except Exception:
            target = None
        if target is not None:
            if not getattr(target, "name", None):
                try:
                    target.name = layer_name
                except Exception:
                    pass
            layers.append(target)

    if target is not None and linetype and hasattr(target, "linetype"):
        try:
            target.linetype = linetype
        except Exception:
            pass
    return target


def _build_group_with_mesh(group_name: str, layer_name: str = ""):
    """Create a `(group, mesh)` pair ready to be inserted via `InsertGroupCommand`."""
    if _CoreGroup is None or _CoreMesh is None:
        raise RuntimeError("core.group.Group or core.group.Mesh is unavailable.")

    mesh = _CoreMesh()
    group = _CoreGroup(mesh=mesh, name=group_name)

    if layer_name:
        for attr in ("layer", "layer_name"):
            if hasattr(group, attr):
                try:
                    setattr(group, attr, layer_name)
                    break
                except Exception:
                    pass

    return group, mesh


def _notify_scene(app, scene) -> None:
    for ver_attr in ("geometry_version", "content_version", "version"):
        if hasattr(scene, ver_attr):
            try:
                setattr(scene, ver_attr, getattr(scene, ver_attr) + 1)
            except Exception:
                pass

    viewport = getattr(app, "viewport", None)
    notify = getattr(viewport, "notify_scene_changed", None)
    if callable(notify):
        try:
            notify()
        except Exception:
            pass
    update_vp = getattr(viewport, "update", None)
    if callable(update_vp):
        try:
            update_vp()
        except Exception:
            pass


def _panel_log(panel, msg: str, **kwargs) -> None:
    """Write one line to the panel's log, translating it first.

    ``msg`` stays the English source text all the way here and ``kwargs``
    fill its placeholders *after* the lookup, so the same catalogue key
    serves every language.  A text that is already translated (``tr``
    called by the caller) simply finds no key and is written as it is.
    """
    if panel is not None and callable(getattr(panel, "log_message", None)):
        try:
            panel.log_message(tr(msg, **kwargs))
        except Exception:
            pass


def _panel_progress(panel, val: int, maximum: int = 100) -> None:
    if panel is not None and callable(getattr(panel, "set_progress", None)):
        try:
            panel.set_progress(val, maximum)
        except Exception:
            pass


def _call_project_instances(**kwargs) -> int:
    try:
        return project_instances_to_face(**kwargs)
    except TypeError:
        filtered = {
            k: v
            for k, v in kwargs.items()
            if k not in ("progress_cb", "log_cb", "viewport",
                         "edges_by_instance", "geometry")
        }
        return project_instances_to_face(**filtered)


def _resolve_cfg(panel=None, opts: dict | None = None) -> dict:
    cfg = dict(_LAST_CFG)
    if panel is not None and callable(getattr(panel, "values", None)):
        try:
            cfg.update(panel.values())
        except Exception:
            pass
    if isinstance(opts, dict):
        cfg.update(opts)
    _LAST_CFG.update(cfg)
    return cfg


#: One projection at a time: the panel pumps the event loop while it works
#: (``QApplication.processEvents`` in every log line and progress step), and
#: a second click landing there used to start a projection inside the first —
#: two passes writing into the same groups, with the bar jumping backwards.
_RUNNING = [False]


def _execute_with_face(
    app,
    scene,
    source_instances: list,
    target_face,
    opts: dict | None = None,
    panel=None,
) -> None:
    if _RUNNING[0]:
        _panel_log(panel, "A projection is already running.")
        return
    _RUNNING[0] = True
    button = getattr(panel, "btn_project", None)
    try:
        if button is not None:
            button.setEnabled(False)
        _execute_projection(app, scene, source_instances, target_face, opts, panel)
    finally:
        if button is not None:
            try:
                button.setEnabled(True)
            except Exception:
                pass
        _RUNNING[0] = False


def _execute_projection(
    app,
    scene,
    source_instances: list,
    target_face,
    opts: dict | None = None,
    panel=None,
) -> None:
    parent = getattr(app, "window", None)
    # Read the selection's edges ONCE: the count, the warning and the
    # projection all use these. Every ``world_edges`` call rebuilds the
    # group's world mesh (folding its placements), and the projection used
    # to ask for it three times per group.
    edges_by_instance = [(inst, list(world_edges(inst))) for inst in source_instances]
    total_edges = sum(len(edges) for _inst, edges in edges_by_instance)
    try:
        warn_state = check_edge_count(total_edges, warn=True)
    except ValueError as exc:
        _panel_log(panel, str(exc))
        QMessageBox.warning(parent, tr("Project to Face"), str(exc))
        return

    if warn_state == "large":
        ans = QMessageBox.question(
            parent,
            tr("Project to Face"),
            tr(
                "The selection contains {count:,} edges. Do you want to continue?",
                count=total_edges,
            ),
        )
        if ans != QMessageBox.StandardButton.Yes:
            _panel_log(panel, "Projection canceled.")
            return

    cfg = _resolve_cfg(panel=panel, opts=opts)

    observer = QVector3D(
        float(cfg.get("observer_x", 0.0)),
        float(cfg.get("observer_y", 0.0)),
        float(cfg.get("observer_z", 10.0)),
    )
    viewport = getattr(app, "viewport", None) or getattr(scene, "viewport", None)
    history = getattr(viewport, "history", None) or _get_history(app)

    created = [0]
    pending_groups: list = []

    def build() -> None:
        """Layers, groups and the projection itself — the whole edit.

        Kept apart from where the groups land so the same work runs inside
        one undo step (``SnapshotImport``), inside the command that inserts a
        group, or with no undo stack at all.
        """
        layer_name = cfg.get("layer_name") or tr("Projected - Views")
        back_layer_name = cfg.get("back_layer_name") or tr("Projected - Hidden")
        contour_layer_name = cfg.get("contour_layer_name") or tr("Projected - Contour")

        _ensure_layer(scene, layer_name, cfg.get("linetype", "continuous"))
        if cfg.get("separate_back_edges", True):
            _ensure_layer(scene, back_layer_name, cfg.get("back_linetype", "dashed"))
        if cfg.get("create_contour_face", True) and contour_layer_name:
            _ensure_layer(scene, contour_layer_name, "continuous")

        main_group = None
        if cfg.get("create_group", True):
            main_group, _ = _build_group_with_mesh(
                cfg.get("group_name") or tr("Projected - Views"), layer_name
            )
            pending_groups.append(main_group)

        back_group = None
        if cfg.get("separate_back_edges", True) and cfg.get("create_back_group", True):
            back_group, _ = _build_group_with_mesh(
                cfg.get("back_group_name") or tr("Projected - Hidden"), back_layer_name
            )
            pending_groups.append(back_group)

        total_ed = max(1, total_edges)
        _panel_log(
            panel,
            "Starting projection ({count} edge(s))...",
            count=total_ed,
        )
        _panel_progress(panel, 0, total_ed)

        created[0] = _call_project_instances(
            source_instances=source_instances,
            target_face=target_face,
            scene=scene,
            projection_style=cfg.get("projection_style", "hidden"),
            projection_direction=cfg.get("projection_direction", "face_normal"),
            observer=observer,
            flatten_xy=bool(cfg.get("flatten_xy", False)),
            create_contour_face=bool(cfg.get("create_contour_face", True)),
            contour_layer_name=contour_layer_name,
            target_container=main_group,
            layer_name=layer_name,
            separate_back_edges=bool(cfg.get("separate_back_edges", True)),
            back_container=back_group,
            back_layer_name=back_layer_name,
            progress_cb=lambda cur, tot, p=panel: _panel_progress(p, cur, tot),
            log_cb=lambda m, p=panel, **kw: _panel_log(p, m, **kw),
            viewport=viewport,
            edges_by_instance=edges_by_instance,
        )

    def attach_groups() -> None:
        """Put the fresh groups in the scene — inside an open container, the
        place ``InsertGroupCommand`` puts them."""
        container = getattr(scene, "edit_group", None)
        container = getattr(container, "children", None)
        if not isinstance(container, list):
            container = getattr(scene, "groups", None)
        if isinstance(container, list):
            for grp in pending_groups:
                container.append(grp)

    def mutate(_doc=None):
        build()
        attach_groups()

    has_history = history is not None and callable(getattr(history, "execute", None))
    applied = True
    if has_history and SnapshotImport is not None:
        # The documented way for a panel plugin: one undo step for the whole
        # projection, its groups and the layers it brought (SnapshotImport
        # tracks those lists), and a failure inside rolls all of it back.
        applied = history.execute(SnapshotImport(mutate))
    elif has_history and InsertGroupCommand is not None:
        build()
        for grp in pending_groups:
            applied = bool(history.execute(InsertGroupCommand(grp))) and applied
    else:
        # No undo stack (a scripted run, a test): the groups must still
        # reach the scene.
        mutate(scene)

    _notify_scene(app, scene)
    _panel_progress(panel, 100, 100)
    if applied is False:
        _panel_log(panel, "The projection could not be applied.")
        return
    _panel_log(
        panel,
        "Projection completed: {count} edge(s) created.",
        count=created[0],
    )


class _PickTargetFaceTool(_BaseTool):
    """Interactive tool that lets the user pick a target face (including group faces)."""

    name = "Pick target face"
    uses_snap = False

    def __init__(
        self, app, scene, source_instances: list, opts: dict | None = None, panel=None
    ):
        super().__init__()
        self._app = app
        self._scene = scene
        self._source_instances = source_instances
        self._opts = opts
        self._panel = panel
        self._done = False

    def on_activate(self, viewport) -> None:
        try:
            viewport.flash_status(
                tr("Click a target face in the viewport (Esc cancels)."), 4000
            )
        except Exception:
            pass

    def on_deactivate(self, viewport) -> None:
        """Leaving the tool by any route: nothing is kept from the pick.

        ``tools.base.Tool`` declares this abstract, so the class cannot even
        be built without it.
        """
        self._done = True

    def on_click(self, ctx) -> None:
        if self._done:
            return
        picked_face = _find_face_at_click(self._scene, ctx)
        if picked_face is None:
            return

        self._done = True
        vp = getattr(ctx, "viewport", None) or getattr(self._app, "viewport", None)
        if vp is not None and hasattr(vp, "set_active_tool"):
            try:
                vp.set_active_tool(None)
            except Exception:
                pass
        _execute_with_face(
            self._app,
            self._scene,
            self._source_instances,
            picked_face,
            self._opts,
            panel=self._panel,
        )

    def on_cancel(self, viewport) -> None:
        self._done = True
        _panel_progress(self._panel, 0, 100)
        _panel_log(self._panel, "Projection canceled.")


def run(app, opts: dict | None = None, panel=None) -> None:
    """Execute projection using the side panel configuration (same as panel Project button)."""
    parent = getattr(app, "window", None)
    scene = _get_scene(app)
    if scene is None:
        _panel_log(panel, "No active scene found.")
        QMessageBox.warning(parent, tr("Project to Face"), tr("No active scene found."))
        return

    selection = list(getattr(scene, "selection", None) or [])
    if not selection:
        _panel_log(
            panel,
            "Nothing is selected. Please select at least one Group or Component (and optionally a target Face).",
        )
        QMessageBox.warning(
            parent,
            tr("Project to Face"),
            tr(
                "Nothing is selected. Please select at least one Group or Component (and optionally a target Face)."
            ),
        )
        return

    source_instances = [item for item in selection if is_instance(item)]
    if not source_instances:
        _panel_log(panel, "Select at least one Group or Component to project.")
        QMessageBox.warning(
            parent,
            tr("Project to Face"),
            tr("Select at least one Group or Component to project."),
        )
        return

    target_face = _find_target_face(selection)
    if target_face is not None:
        _execute_with_face(
            app, scene, source_instances, target_face, opts=opts, panel=panel
        )
        return

    _panel_log(panel, "Waiting for target face click in viewport...")
    QMessageBox.warning(
        parent,
        tr("Project to Face"),
        tr(
            "Group/Component selected without a target face. Click a target face in the scene to project."
        ),
    )

    viewport = getattr(app, "viewport", None)
    if viewport is not None and hasattr(viewport, "set_active_tool"):
        viewport.set_active_tool(
            _PickTargetFaceTool(app, scene, source_instances, opts=opts, panel=panel)
        )
    else:
        _panel_log(
            panel, "No target face was found. Please select or click a target face."
        )
        QMessageBox.warning(
            parent,
            tr("Project to Face"),
            tr("No target face was found. Please select or click a target face."),
        )


def run_with_params(app, params: dict, panel=None) -> None:
    """Execute projection using parameters directly from the side panel."""
    run(app, opts=params, panel=panel)