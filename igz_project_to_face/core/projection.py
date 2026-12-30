# SPDX-License-Identifier: GPL-3.0-or-later
"""Project to Face — projection directions, hidden lines, contour face, XY flattening.

The visible and hidden lines are IngeTrazo's own:

* ``core.hlr.hlr_drawing`` gives the exact visible spans of every edge of
  the selection — and, when asked, the hidden ones (``hidden=True``) as
  ``KIND_HIDDEN`` rows — for a parallel camera that looks along the
  projection direction.  Its occlusion pass is the sheet composer's: the
  native kernel (``core._native.HlrOccluders``) answers all the edges at
  once, or the NumPy pass does, and nothing is sampled.
* ``core.hlr.collect_geometry`` reads the triangles, hard edges and soft
  edges of the selected groups (folded through their placements).
* ``core.arrangement.planar_rebuild`` — the arrangement behind Make Faces
  — closes the projected silhouette into the contour face, holes and all,
  instead of a convex hull laid over a concave outline.

The old walk of every edge against every triangle in pure Python (7 557
edges × 7 174 occluder triangles, tens of millions of ``QVector3D``
operations — the run that looked frozen at ~18 %) is gone.  It survives,
vectorised in NumPy, only as a fallback for a build without ``core.hlr``.
"""

import importlib.util
import math
import os
from typing import Any

from PySide6.QtGui import QQuaternion, QVector3D

_CORE_DIR = os.path.dirname(os.path.abspath(__file__))

#: Segments handed to ``Mesh.bulk_weld`` + ``Mesh.add_edges_welded`` per call.
_BULK_EDGES = 8192

#: Points × triangles held in one NumPy block of the fallback (×3 float64,
#: a few arrays at a time: ~20 MB).
_OCCLUSION_BLOCK = 200_000

_UNSET = object()

#: ``core.hlr``'s entry points, resolved once: ``(hlr_drawing,
#: collect_geometry, KIND_HIDDEN, KIND_PROFILE)``, or ``None`` when this
#: build has no such module.
_HLR = _UNSET


def _load_world_helpers():
    world_path = os.path.join(_CORE_DIR, "world.py")
    spec = importlib.util.spec_from_file_location("_igz_ptf_proj_world", world_path)
    if spec and spec.loader:
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.world_edges, mod.world_faces
    raise ImportError(f"Could not load {world_path}")


def _vec(val: Any) -> QVector3D:
    if callable(val):
        val = val()
    if isinstance(val, QVector3D):
        return QVector3D(val.x(), val.y(), val.z())
    if hasattr(val, "position"):
        return _vec(val.position)
    if hasattr(val, "x") and hasattr(val, "y") and hasattr(val, "z"):
        x = val.x() if callable(val.x) else val.x
        y = val.y() if callable(val.y) else val.y
        z = val.z() if callable(val.z) else val.z
        return QVector3D(float(x), float(y), float(z))
    if isinstance(val, (tuple, list)) and len(val) >= 3:
        return QVector3D(float(val[0]), float(val[1]), float(val[2]))
    raise TypeError(f"Unsupported vector value: {val!r}")


def _face_vertices_pos(face: Any) -> list[QVector3D]:
    verts = getattr(face, "vertices", None)
    if callable(verts):
        verts = verts()
    out: list[QVector3D] = []
    for v in list(verts or []):
        try:
            out.append(_vec(v))
        except Exception:
            continue
    return out


def _face_normal(face: Any) -> QVector3D:
    n = getattr(face, "normal", None)
    if callable(n):
        n = n()
    vec = _vec(n) if n is not None else QVector3D(0.0, 0.0, 1.0)
    if vec.length() < 1e-12:
        return QVector3D(0.0, 0.0, 1.0)
    vec.normalize()
    return vec


def _face_origin(face: Any) -> QVector3D:
    for attr in ("centroid", "origin", "center"):
        val = getattr(face, attr, None)
        if val is not None:
            if callable(val):
                val = val()
            return _vec(val.position if hasattr(val, "position") else val)
    verts = _face_vertices_pos(face)
    if verts:
        sx = sum(p.x() for p in verts) / len(verts)
        sy = sum(p.y() for p in verts) / len(verts)
        sz = sum(p.z() for p in verts) / len(verts)
        return QVector3D(sx, sy, sz)
    return QVector3D(0.0, 0.0, 0.0)


def project_point_to_plane(
    point: QVector3D,
    origin: QVector3D,
    normal: QVector3D,
    direction: str = "face_normal",
    observer: QVector3D | None = None,
) -> QVector3D:
    """Project `point` onto plane (`origin`, `normal`) using orthogonal, axis, or observer ray."""
    n = QVector3D(normal)
    if n.length() < 1e-12:
        n = QVector3D(0.0, 0.0, 1.0)
    else:
        n.normalize()

    mode = (direction or "face_normal").lower()
    if mode == "axis_x":
        ray_dir = QVector3D(1.0, 0.0, 0.0)
        ray_orig = point
    elif mode == "axis_y":
        ray_dir = QVector3D(0.0, 1.0, 0.0)
        ray_orig = point
    elif mode == "axis_z":
        ray_dir = QVector3D(0.0, 0.0, 1.0)
        ray_orig = point
    elif mode == "observer_point":
        obs = observer if observer is not None else origin + n * 10.0
        ray_dir = point - obs
        if ray_dir.length() < 1e-12:
            ray_dir = -n
        ray_orig = obs
    else:
        dist = QVector3D.dotProduct(point - origin, n)
        return point - n * dist

    denom = QVector3D.dotProduct(ray_dir, n)
    if abs(denom) < 1e-9:
        dist = QVector3D.dotProduct(point - origin, n)
        return point - n * dist

    t = QVector3D.dotProduct(origin - ray_orig, n) / denom
    return ray_orig + ray_dir * t


def _compute_instances_center(all_inst_edges: list[tuple[Any, list[Any]]]) -> QVector3D:
    sx = sy = sz = 0.0
    count = 0
    for _inst, inst_edges in all_inst_edges:
        for edge in inst_edges:
            pts = _extract_edge_endpoints(edge)
            if pts is None:
                continue
            for p in pts:
                sx += p.x()
                sy += p.y()
                sz += p.z()
                count += 1
    if count == 0:
        return QVector3D(0.0, 0.0, 0.0)
    return QVector3D(sx / count, sy / count, sz / count)


def _resolve_proj_dir(
    direction: str,
    normal: QVector3D,
    origin: QVector3D,
    all_inst_edges: list[tuple[Any, list[Any]]],
    observer: QVector3D | None,
) -> QVector3D:
    """The direction of sight the projection stands for.

    It is the way the rays travel: from the observer — behind the target
    face — towards the selection.  A point is hidden when something of the
    selection stands between it and the observer, and that is exactly the
    question ``core.hlr`` answers for a parallel camera whose forward is
    this vector."""
    mode = (direction or "face_normal").lower()
    if mode == "axis_x":
        d = QVector3D(1.0, 0.0, 0.0)
    elif mode == "axis_y":
        d = QVector3D(0.0, 1.0, 0.0)
    elif mode == "axis_z":
        d = QVector3D(0.0, 0.0, 1.0)
    elif mode == "observer_point":
        center = _compute_instances_center(all_inst_edges)
        obs = observer if observer is not None else origin + normal * 10.0
        d = center - obs
        if d.length() < 1e-12:
            d = -normal
    else:
        center = _compute_instances_center(all_inst_edges)
        to_box = center - origin
        if to_box.length() > 1e-9 and QVector3D.dotProduct(normal, to_box) < 0.0:
            d = QVector3D(-normal.x(), -normal.y(), -normal.z())
        else:
            d = QVector3D(normal.x(), normal.y(), normal.z())

    if d.length() > 1e-12:
        d.normalize()
    return d


def _selection_radius(all_inst_edges: list[tuple[Any, list[Any]]], origin: QVector3D) -> float:
    """How far the selection reaches from the target face: sizes the camera."""
    r2 = 0.0
    for _inst, inst_edges in all_inst_edges:
        for edge in inst_edges:
            pts = _extract_edge_endpoints(edge)
            if pts is None:
                continue
            for p in pts:
                d = (p - origin).lengthSquared()
                if d > r2:
                    r2 = d
    return math.sqrt(r2) if r2 > 0.0 else 1.0


def _extract_edge_endpoints(edge: Any) -> tuple[QVector3D, QVector3D] | None:
    v0 = getattr(edge, "v0", None)
    v1 = getattr(edge, "v1", None)
    if v0 is None or v1 is None:
        v0 = getattr(edge, "a", None)
        v1 = getattr(edge, "b", None)
    if v0 is None or v1 is None:
        verts = getattr(edge, "vertices", None)
        if callable(verts):
            verts = verts()
        verts = list(verts or [])
        if len(verts) < 2:
            return None
        v0, v1 = verts[0], verts[1]
    try:
        return _vec(v0), _vec(v1)
    except Exception:
        return None


# ── IngeTrazo's hidden-line pass ────────────────────────────────────────────

def _native_hlr():
    """``core.hlr``'s entry points, resolved once, or ``None`` without it."""
    global _HLR
    if _HLR is _UNSET:
        try:
            from core.hlr import (KIND_HIDDEN, KIND_PROFILE, collect_geometry,
                                  hlr_drawing)
        except Exception:
            _HLR = None
        else:
            _HLR = (hlr_drawing, collect_geometry, int(KIND_HIDDEN),
                    int(KIND_PROFILE))
    return _HLR


class _SelectionScene:
    """A scene stand-in holding only the selected groups.

    ``core.hlr`` reads a scene through ``loose_mesh``, ``groups``,
    ``entity_visible``, ``entity_hidden`` and ``layer`` — the same five
    things the composer's sheets go through.  Handing it this slice keeps
    the occluders exactly what the projection is about: the selection.
    The target face's own object (nor anything else in the document) must
    never hide the projected lines, and ``active_section`` is absent on
    purpose, so no section plane cuts the pass."""

    def __init__(self, groups) -> None:
        from core.mesh import Mesh
        self.mesh = Mesh()
        self.groups = list(groups)

    @property
    def loose_mesh(self):
        return self.mesh

    def entity_visible(self, _entity) -> bool:
        return True

    def entity_hidden(self, entity) -> bool:
        return bool(getattr(entity, "hidden", False))

    def layer(self, _name):
        return None


def _geometry_arrays(tris, hard, soft):
    """``collect_geometry``'s lists as the world-space arrays ``hlr_drawing``
    takes as ``geometry`` — so the per-face walk happens once, under our
    progress reporting, and not a second time inside the pass."""
    import numpy as np
    nan3 = (float("nan"),) * 3
    T = np.asarray(tris, dtype=np.float64).reshape(-1, 3, 3)
    H = np.asarray(hard, dtype=np.float64).reshape(-1, 2, 3)
    S = np.asarray([[p0, p1] for p0, p1, _na, _nb in soft],
                   dtype=np.float64).reshape(-1, 2, 3)
    N = np.asarray([[na, nan3 if nb is None else nb]
                    for _p0, _p1, na, nb in soft],
                   dtype=np.float64).reshape(-1, 2, 3)
    return T, H, S, N


def _collect_world_geometry(instances, report=None):
    """The selection's triangles and edges, world space, as ``hlr_drawing``
    wants them; ``None`` when this build has no ``core.hlr``.

    Read one selected group at a time — the very walk
    ``collect_geometry`` does internally — so ``report`` (0…1) advances
    once per group instead of the whole read being one silent step."""
    native = _native_hlr()
    if native is None:
        return None
    collect_geometry = native[1]
    tris: list = []
    hard: list = []
    soft: list = []
    total = max(1, len(instances))
    for index, inst in enumerate(instances, start=1):
        try:
            group_tris, group_hard, group_soft = collect_geometry(
                _SelectionScene([inst])
            )
        except Exception:
            group_tris = group_hard = group_soft = ()
        tris.extend(group_tris)
        hard.extend(group_hard)
        soft.extend(group_soft)
        if callable(report):
            report(index / total)
    return _geometry_arrays(tris, hard, soft)


def _camera_for_view(origin: QVector3D, proj_dir: QVector3D, radius: float):
    """A parallel camera for ``core.hlr`` looking along ``proj_dir``.

    ``OrbitCamera`` puts the eye at ``target + distance·(cp·cy, cp·sy, sp)``,
    so the spherical angles are read off ``-forward`` — set directly rather
    than through ``look_from``, which keeps 1° off the poles: the exact Top
    and Bottom projections must stay exact."""
    from core.camera import MAX_DISTANCE, OrbitCamera

    d = QVector3D(proj_dir)
    if d.length() < 1e-12:
        d = QVector3D(0.0, 0.0, 1.0)
    d.normalize()

    cam = OrbitCamera()
    cam.perspective = False
    cam.target = QVector3D(origin)
    cam.distance = float(min(max(max(radius, 1.0) * 4.0, 0.1), MAX_DISTANCE))
    pitch = math.asin(max(-1.0, min(1.0, -d.z())))
    cam.pitch = pitch
    if abs(math.cos(pitch)) > 1e-9:
        cam.yaw = math.atan2(-d.y(), -d.x())
    return cam


def _hlr_linework(instances, geometry, origin: QVector3D, proj_dir: QVector3D,
                  radius: float, *, profiles: bool = True,
                  hidden: bool = True):
    """``[(p0, p1, is_hidden, is_profile)]`` in world space — the selection's
    edges cut into their visible and hidden spans by ``core.hlr`` — or
    ``None``.

    ``profiles=True`` also classifies the silhouettes (``KIND_PROFILE``):
    those are the outline of the projected drawing, which is what the
    contour face is closed from."""
    native = _native_hlr()
    if native is None:
        return None
    hlr_drawing, _collect, kind_hidden, kind_profile = native
    scene = _SelectionScene(instances)
    camera = _camera_for_view(origin, proj_dir, radius)
    try:
        drawing = hlr_drawing(scene, camera, geometry=geometry,
                              profiles=profiles, fills=False, caps=False,
                              hidden=hidden)
    except Exception:
        return None
    world = getattr(drawing, "world", None)
    kinds = getattr(drawing, "kinds", None)
    if world is None or kinds is None or len(world) != len(kinds):
        return None
    points = world.tolist()
    marks = kinds.tolist()
    rows: list[tuple[QVector3D, QVector3D, bool, bool]] = []
    for i in range(len(points)):
        a, b = points[i]
        kind = int(marks[i])
        rows.append((QVector3D(a[0], a[1], a[2]),
                     QVector3D(b[0], b[1], b[2]),
                     kind == kind_hidden,
                     kind == kind_profile))
    return rows


# ── Fallback: the same question in NumPy, without core.hlr ──────────────────

def _collect_occluder_triangles(source_instances, world_faces_fn):
    """The selection's faces as a ``(T, 3, 3)`` world-space array."""
    import numpy as np
    rows: list[tuple[float, ...]] = []
    for inst in source_instances:
        for f in world_faces_fn(inst):
            pts = _face_vertices_pos(f)
            if len(pts) < 3:
                continue
            p0 = pts[0]
            for i in range(1, len(pts) - 1):
                a, b, c = p0, pts[i], pts[i + 1]
                rows.append((a.x(), a.y(), a.z(), b.x(), b.y(), b.z(),
                             c.x(), c.y(), c.z()))
    return np.asarray(rows, dtype=np.float64).reshape(-1, 3, 3)


def _points_occluded_numpy(points, triangles, ray_dir):
    """``(N,)`` bool: is anything of ``triangles`` between ``points`` and the
    observer, i.e. hit by the ray leaving each point along ``ray_dir``?

    One Möller–Trumbore block for every point against every triangle — the
    arithmetic of the old ``_is_edge_hidden`` with no Python loop over
    triangles. It stays only for a build without ``core.hlr``: the plugin's
    own pass is the exact one."""
    import numpy as np
    n = len(points)
    out = np.zeros(n, dtype=bool)
    if not n or not len(triangles):
        return out
    d = np.asarray(ray_dir, dtype=np.float64)
    length = float(np.linalg.norm(d))
    if length < 1e-12:
        return out
    d = d / length
    v0 = np.ascontiguousarray(triangles[:, 0])
    e1 = triangles[:, 1] - v0
    e2 = triangles[:, 2] - v0
    h = np.cross(np.broadcast_to(d, e2.shape), e2)
    a = np.einsum("ij,ij->i", e1, h)
    ok = np.abs(a) > 1e-12
    if not ok.any():
        return out
    inv = np.where(ok, 1.0 / np.where(ok, a, 1.0), 0.0)
    step = max(1, _OCCLUSION_BLOCK // max(len(triangles), 1))
    for k in range(0, n, step):
        block = np.asarray(points[k:k + step], dtype=np.float64).reshape(-1, 3)
        if not len(block):
            break
        s = block[:, None, :] - v0[None, :, :]
        q = np.cross(s, e1[None, :, :])
        u = np.einsum("rtj,tj->rt", s, h) * inv
        v = (q @ d) * inv
        t = np.einsum("rtj,tj->rt", q, e2) * inv
        hit = (ok & (u >= 0.0) & (u <= 1.0) & (v >= 0.0)
               & (u + v <= 1.0) & (t > 1e-7))
        out[k:k + len(block)] = hit.any(axis=1)
    return out


def _classify_by_rays(all_inst_edges, proj_dir, world_faces_fn, source_instances,
                      report=None):
    """``[(p0, p1, is_hidden, is_profile)]`` per source edge, the rays asked
    in NumPy.

    Three samples per edge — the middle one only on a big mesh, where the
    sampling is what keeps the cost down — and an edge is hidden when the
    middle sample (or two of the three) sees the observer blocked.  This
    path knows no silhouettes (``core.hlr`` does): the contour then falls
    back to the hull of what is visible."""
    import numpy as np
    triangles = _collect_occluder_triangles(source_instances, world_faces_fn)
    ray = QVector3D(-proj_dir.x(), -proj_dir.y(), -proj_dir.z())
    single = len(triangles) > 4000
    points: list[QVector3D] = []
    spans: list[tuple[int, int, QVector3D, QVector3D] | None] = []
    for _inst, inst_edges in all_inst_edges:
        for edge in inst_edges:
            pts = _extract_edge_endpoints(edge)
            if pts is None:
                spans.append(None)
                continue
            p0, p1 = pts
            start = len(points)
            if single:
                points.append(p0 + (p1 - p0) * 0.5)
            else:
                points.extend((p0 + (p1 - p0) * 0.25, p0 + (p1 - p0) * 0.5,
                               p0 + (p1 - p0) * 0.75))
            spans.append((start, len(points) - start, p0, p1))
    if not points:
        return []
    arr = np.asarray([(p.x(), p.y(), p.z()) for p in points],
                     dtype=np.float64).reshape(-1, 3)
    flags = _points_occluded_numpy(arr, triangles, (ray.x(), ray.y(), ray.z()))
    rows: list[tuple[QVector3D, QVector3D, bool, bool]] = []
    for span in spans:
        if span is None:
            continue
        start, count, p0, p1 = span
        if count <= 1:
            is_hidden = bool(flags[start])
        else:
            is_hidden = int(flags[start:start + count].sum()) >= 2
        rows.append((p0, p1, is_hidden, False))
    if callable(report):
        report(1.0)
    return rows


# ── The target mesh ────────────────────────────────────────────────────────

def _flatten_rotation(normal: QVector3D):
    """The turn that lays the face's plane on XY, computed once per run
    instead of once per edge (``QQuaternion.rotationTo`` in a loop over
    thousands of edges was pure overhead). ``None`` when it is already Z."""
    z_axis = QVector3D(0.0, 0.0, 1.0)
    if QVector3D.dotProduct(normal, z_axis) > 1.0 - 1e-9:
        return None
    return QQuaternion.rotationTo(normal, z_axis)


def _flatten_to_xy_pair(
    q0: QVector3D,
    q1: QVector3D,
    origin: QVector3D,
    normal: QVector3D,
    enabled: bool,
    rotation=_UNSET,
) -> tuple[QVector3D, QVector3D]:
    if not enabled:
        return q0, q1
    if rotation is _UNSET:
        rotation = _flatten_rotation(normal)

    def flat(q: QVector3D) -> QVector3D:
        d = q - origin
        if rotation is not None:
            d = rotation.rotatedVector(d)
        return QVector3D(d.x() + origin.x(), d.y() + origin.y(), 0.0)

    return flat(q0), flat(q1)


def _apply_edge_layer(edge: Any, layer_name: str) -> None:
    if edge is None or not layer_name:
        return
    for attr in ("layer", "layer_name"):
        if hasattr(edge, attr):
            try:
                setattr(edge, attr, layer_name)
                break
            except Exception:
                pass


def _apply_face_layer(face: Any, layer_name: str) -> None:
    """Tag a contour face with its layer: ``Face`` keeps it in ``attrs``
    (``core.layers.layer_of`` reads it there), other faces on a ``layer``."""
    if face is None or not layer_name:
        return
    attrs = getattr(face, "attrs", None)
    if isinstance(attrs, dict):
        attrs["layer"] = layer_name
        return
    for attr in ("layer", "layer_name"):
        if hasattr(face, attr):
            try:
                setattr(face, attr, layer_name)
                return
            except Exception:
                pass


def _add_edge_to_target(target: Any, scene: Any, a: QVector3D, b: QVector3D) -> Any:
    """Add an edge to `target` group's mesh, `target` itself, or `scene`."""
    if target is not None:
        mesh = getattr(target, "mesh", None)
        if mesh is not None and callable(getattr(mesh, "add_edge", None)):
            return mesh.add_edge(a, b)
        if callable(getattr(target, "add_edge", None)):
            return target.add_edge(a, b)

    scene_add_edge = getattr(scene, "add_edge", None)
    if callable(scene_add_edge):
        return scene_add_edge(a, b)

    raise RuntimeError("Target/scene does not support add_edge().")


def _write_segments(target: Any, scene: Any, segments, layer_name: str,
                    on_batch=None) -> int:
    """Write ``[(a, b)]`` into ``target``'s mesh — or the scene — and return
    how many were written.

    The group's mesh takes them through ``Mesh.bulk_weld`` +
    ``Mesh.add_edges_welded``, the vectorised path the engine uses to fold a
    component: one weld for the whole batch, endpoints shared with the edges
    already there, duplicates collapsed, the layer set on each edge.  A
    per-edge ``mesh.add_edge`` loop over thousands of segments was another
    of the stalls."""
    if not segments:
        return 0
    mesh = getattr(target, "mesh", None) if target is not None else None
    if (mesh is None
            or not callable(getattr(mesh, "bulk_weld", None))
            or not callable(getattr(mesh, "add_edges_welded", None))):
        made = 0
        for a, b in segments:
            edge = _add_edge_to_target(target, scene, a, b)
            _apply_edge_layer(edge, layer_name)
            made += 1
        if callable(on_batch):
            on_batch(made)
        return made

    import numpy as np
    flag = (False, None, layer_name or None)
    made = 0
    for start in range(0, len(segments), _BULK_EDGES):
        chunk = segments[start:start + _BULK_EDGES]
        pts = np.empty((2 * len(chunk), 3), dtype=np.float64)
        for i, (a, b) in enumerate(chunk):
            pts[2 * i] = (a.x(), a.y(), a.z())
            pts[2 * i + 1] = (b.x(), b.y(), b.z())
        vobjs, inverse = mesh.bulk_weld(pts)
        mesh.add_edges_welded(vobjs, inverse[0::2], inverse[1::2],
                              [flag] * len(chunk))
        made += len(chunk)
        if callable(on_batch):
            on_batch(made)
    return made


# ── The contour face ───────────────────────────────────────────────────────

def _convex_hull_3d(pts: list[QVector3D]) -> list[QVector3D]:
    """Planar convex hull in a 2D basis on the projection plane, as 3D loop."""
    if len(pts) < 3:
        return []

    p0 = pts[0]
    u = QVector3D()
    for p in pts[1:]:
        cand = p - p0
        if cand.length() > 1e-7:
            u = cand.normalized()
            break
    if u.length() < 1e-7:
        return []

    v = QVector3D()
    for p in pts[1:]:
        cand = p - p0
        cross = QVector3D.crossProduct(u, cand)
        if cross.length() > 1e-7:
            n_plane = cross.normalized()
            v = QVector3D.crossProduct(n_plane, u).normalized()
            break
    if v.length() < 1e-7:
        return []

    coords2d: list[tuple[float, float, QVector3D]] = []
    for p in pts:
        d = p - p0
        coords2d.append((QVector3D.dotProduct(d, u), QVector3D.dotProduct(d, v), p))

    unique_pts: list[tuple[float, float, QVector3D]] = []
    for x, y, p in coords2d:
        if all((x - ux) ** 2 + (y - uy) ** 2 > 1e-10 for ux, uy, _ in unique_pts):
            unique_pts.append((x, y, p))

    if len(unique_pts) < 3:
        return []

    def _cross2d(o, a, b) -> float:
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    pts_sorted = sorted(unique_pts, key=lambda item: (item[0], item[1]))
    lower = []
    for item in pts_sorted:
        while len(lower) >= 2 and _cross2d(lower[-2], lower[-1], item) <= 1e-9:
            lower.pop()
        lower.append(item)

    upper = []
    for item in reversed(pts_sorted):
        while len(upper) >= 2 and _cross2d(upper[-2], upper[-1], item) <= 1e-9:
            upper.pop()
        upper.append(item)

    hull = lower[:-1] + upper[:-1]
    if len(hull) < 3:
        return []
    return [item[2] for item in hull]


#: Most contour faces one run lays down: a projection of a few hundred
#: separate bodies would otherwise put a face on every one of them.
_MAX_CONTOUR_FACES = 200


def _loop_area(loop, normal: QVector3D) -> float:
    """The (unsigned) area of a planar 3D loop."""
    n = QVector3D(normal)
    if n.length() <= 1e-12:
        n = QVector3D(0.0, 0.0, 1.0)
    else:
        n.normalize()
    sx = sy = sz = 0.0
    count = len(loop)
    for i in range(count):
        c = QVector3D.crossProduct(loop[i], loop[(i + 1) % count])
        sx += c.x()
        sy += c.y()
        sz += c.z()
    return abs(sx * n.x() + sy * n.y() + sz * n.z()) * 0.5


def _point_in_poly2d(pt, poly) -> bool:
    """Even-odd ray test on a 2D loop (a point on the boundary counts as
    outside: the loops here nest, they do not touch)."""
    x, y = pt
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y):
            if x < xi + (y - yi) * (xj - xi) / (yj - yi):
                inside = not inside
        j = i
    return inside


def _outermost_regions(regions, origin: QVector3D, normal: QVector3D):
    """The regions no other region encloses.

    A silhouette inside another one — the four arms of a frame apart, a
    body in front of a larger one — traces a region of its own, and a face
    over it would put two faces on the same plane: the outermost ring
    already covers it, and the arrangement has already nested as a hole
    whatever void the inner ring encloses.

    Past a couple of hundred regions the pair-wise test costs more than it
    is worth — and the contour is capped anyway — so they are left as they
    are."""
    if len(regions) <= 1 or len(regions) > 256:
        return list(regions)
    try:
        from core.arrangement import plane_basis
        u, v = plane_basis(normal)
    except Exception:
        return list(regions)

    def to2d(loop):
        out = []
        for p in loop:
            d = p - origin
            out.append((QVector3D.dotProduct(d, u), QVector3D.dotProduct(d, v)))
        return out

    polys = [to2d(outer) for outer, _holes in regions]
    boxes = [(min(x for x, _y in poly), min(y for _x, y in poly),
              max(x for x, _y in poly), max(y for _x, y in poly))
             for poly in polys]
    keep = []
    for i, poly in enumerate(polys):
        contained = False
        for j, other in enumerate(polys):
            if i == j or len(other) < 3:
                continue
            bi, bj = boxes[i], boxes[j]
            if not (bj[0] <= bi[0] and bj[1] <= bi[1]
                    and bj[2] >= bi[2] and bj[3] >= bi[3]):
                continue
            if all(_point_in_poly2d(pt, other) for pt in poly):
                contained = (i > j) if bi == bj else True
                break
        if not contained:
            keep.append(regions[i])
    return keep or list(regions)


def _silhouette_loops(segments, origin: QVector3D, normal: QVector3D):
    """``[(outer, [holes])]`` of the linework, from the arrangement Make
    Faces uses (``core.arrangement.planar_rebuild``).

    It splits the segments where they cross, prunes what dangles and traces
    the closed faces, so a concave outline stays concave and the voids
    inside it come back as holes — which a convex hull cannot do."""
    if len(segments) < 3:
        return []
    try:
        from core.arrangement import planar_rebuild
        _edges, regions = planar_rebuild(list(segments), origin, normal)
    except Exception:
        return []
    found = []
    for outer, holes in (regions or ()):
        if len(outer) >= 3:
            found.append((list(outer),
                          [list(h) for h in (holes or ()) if len(h) >= 3]))
    return _outermost_regions(found, origin, normal)


def _tag_face_boundary(mesh: Any, face: Any, layer_name: str) -> None:
    """The contour face's own outline takes the contour layer.

    ``Mesh.add_face`` links the boundary edges itself, and a line that is
    new — no projected edge runs along it — would otherwise land on the
    default layer."""
    if mesh is None or not layer_name:
        return
    loops = [getattr(face, "loop", None)]
    loops.extend(list(getattr(face, "hole_loops", None) or []))
    for loop in loops:
        corners = list(loop or [])
        for i in range(len(corners)):
            try:
                edge = mesh.find_edge(corners[i], corners[(i + 1) % len(corners)])
            except Exception:
                continue
            if edge is None or getattr(edge, "layer", None):
                continue
            try:
                edge.layer = layer_name
            except Exception:
                pass


def _add_contour_face(
    target: Any, scene: Any, outer, holes, contour_layer: str
) -> bool:
    """Create one planar face (with its holes) on `target`'s mesh or the scene."""
    if len(outer) < 3:
        return False
    face = None
    mesh = None
    if target is not None:
        mesh = getattr(target, "mesh", None)
        if mesh is not None and callable(getattr(mesh, "add_face", None)):
            face = mesh.add_face(outer, holes or None)
        elif callable(getattr(target, "add_face", None)):
            face = target.add_face(outer)
    if face is None:
        mesh = getattr(scene, "mesh", None)
        if mesh is not None and callable(getattr(mesh, "add_face", None)):
            face = mesh.add_face(outer, holes or None)
        elif callable(getattr(scene, "add_face", None)):
            face = scene.add_face(outer)
    if face is None:
        return False
    _apply_face_layer(face, contour_layer)
    _tag_face_boundary(mesh, face, contour_layer)
    return True


def _add_projected_contour(target: Any, scene: Any, segments, origin: QVector3D,
                           normal: QVector3D, contour_layer: str,
                           use_regions: bool = True) -> int:
    """Close the projected silhouette into faces; returns how many were made.

    ``use_regions`` sends the linework to the arrangement (the exact,
    concave, hole-aware answer); without it — or when nothing closes — a
    convex hull is laid over what is visible, which is what the previous
    version always did.  At most :data:`_MAX_CONTOUR_FACES` of the largest
    silhouettes become faces, so a projection of hundreds of separate
    bodies does not fill the document with them."""
    loops = _silhouette_loops(segments, origin, normal) if use_regions else []
    if not loops:
        points: list[QVector3D] = []
        for a, b in segments:
            points.append(a)
            points.append(b)
        hull = _convex_hull_3d(points)
        loops = [(hull, [])] if hull else []
    if len(loops) > _MAX_CONTOUR_FACES:
        loops.sort(key=lambda item: -_loop_area(item[0], normal))
        loops = loops[:_MAX_CONTOUR_FACES]
    made = 0
    for outer, holes in loops:
        try:
            if _add_contour_face(target, scene, outer, holes, contour_layer):
                made += 1
        except Exception:
            continue
    return made


# ── The command -----------------------------------------------------------------

def _log(log_cb, message: str, **kwargs) -> None:
    """Hand one line to ``log_cb``; ``kwargs`` fill ``message``'s placeholders.

    The text stays the English source key all the way to the panel, which is
    what runs ``tr``: an f-string built here would freeze the language in
    whichever language the code was written in.  A callback that takes only
    the text gets it already filled in, so older callers keep working.
    """
    if not callable(log_cb):
        return
    try:
        log_cb(message, **kwargs)
        return
    except TypeError:
        if not kwargs:
            return
    except Exception:
        return
    try:
        log_cb(message.format(**kwargs))
    except Exception:
        pass


def project_instances_to_face(
    source_instances: list[Any],
    target_face: Any,
    scene: Any,
    projection_style: str = "hidden",
    projection_direction: str = "face_normal",
    observer: QVector3D | None = None,
    flatten_xy: bool = False,
    create_contour_face: bool = True,
    contour_layer_name: str = "Projected - Contour",
    target_container: Any = None,
    layer_name: str = "Projected - Views",
    separate_back_edges: bool = True,
    back_container: Any = None,
    back_layer_name: str = "Projected - Hidden",
    progress_cb=None,
    log_cb=None,
    viewport: Any = None,
    edges_by_instance=None,
    geometry=None,
) -> int:
    """Project the selection's edges onto the target face's plane.

    ``projection_style``: ``"wireframe"`` writes everything; ``"hidden"``
    asks ``core.hlr`` for the visible spans (and the hidden ones, which go
    to ``back_container``/``back_layer_name``).  ``edges_by_instance`` — the
    ``(instance, edges)`` pairs the caller already read — spares a second
    ``world_mesh`` pass per group.  ``geometry`` — world-space arrays as
    ``Viewport.hlr_geometry()`` returns them — spares reading the selection
    at all, when the caller has them for exactly this geometry.

    ``viewport`` is accepted for callers of the previous version and is no
    longer consulted: its ``_occluded_many*`` answers for the whole scene's
    pick index (the snap's question), while the occluders here are the
    selection alone — the target face's own object must never hide the
    projected lines.  ``core.hlr`` is the pass that asks exactly that.
    """
    world_edges, world_faces = _load_world_helpers()

    default_target = target_container if target_container is not None else scene

    origin = _face_origin(target_face)
    normal = _face_normal(target_face)

    # 1 ── the selection's linework, in world space ─────────────────────────
    if edges_by_instance is not None:
        all_inst_edges = [(inst, list(edges)) for inst, edges in edges_by_instance]
    else:
        all_inst_edges = []
        total_insts = max(1, len(source_instances))
        for idx, inst in enumerate(source_instances, start=1):
            all_inst_edges.append((inst, list(world_edges(inst))))
            _log(log_cb, "Processing group {idx}/{total}...",
                 idx=idx, total=total_insts)
    if not any(edges for _inst, edges in all_inst_edges):
        return 0

    total_edges = max(1, sum(len(edges) for _inst, edges in all_inst_edges))

    def report(fraction: float) -> None:
        if not callable(progress_cb):
            return
        value = int(max(0.0, min(1.0, float(fraction))) * total_edges)
        try:
            progress_cb(min(value, total_edges), total_edges)
        except Exception:
            pass

    proj_dir = _resolve_proj_dir(
        projection_direction, normal, origin, all_inst_edges, observer
    )
    radius = _selection_radius(all_inst_edges, origin)
    report(0.04)

    # 2 ── visible and hidden spans, by IngeTrazo's hidden-line pass ────────
    need_visibility = (
        (projection_style or "hidden").lower() == "hidden"
        and (separate_back_edges or create_contour_face)
    )
    rows = None
    if need_visibility:
        if geometry is None:
            _log(log_cb, "Reading the selection's geometry...")
            geometry = _collect_world_geometry(
                source_instances,
                report=lambda done: report(0.05 + 0.45 * float(done)),
            )
        if geometry is not None:
            _log(log_cb, "Running the hidden-line pass...")
            rows = _hlr_linework(
                source_instances, geometry, origin, proj_dir, radius,
                profiles=bool(create_contour_face),
                hidden=bool(separate_back_edges),
            )
        if rows is None:
            _log(log_cb, "Hidden-line pass unavailable: testing the rays in NumPy...")
            rows = _classify_by_rays(
                all_inst_edges, proj_dir, world_faces, source_instances,
                report=lambda done: report(0.05 + 0.45 * float(done)),
            )
    if rows is None:
        rows = []
        for _inst, inst_edges in all_inst_edges:
            for edge in inst_edges:
                pts = _extract_edge_endpoints(edge)
                if pts is not None:
                    rows.append((pts[0], pts[1], False, False))
    report(0.55)

    # 3 ── onto the face's plane, and flat on XY when asked ─────────────────
    rotation = _flatten_rotation(normal) if flatten_xy else None
    if flatten_xy:
        contour_origin, contour_normal = QVector3D(0.0, 0.0, 0.0), QVector3D(0.0, 0.0, 1.0)
    else:
        contour_origin, contour_normal = origin, normal

    visible_segments: list[tuple[QVector3D, QVector3D]] = []
    hidden_segments: list[tuple[QVector3D, QVector3D]] = []
    silhouette: list[tuple[QVector3D, QVector3D]] = []
    has_profiles = any(row[3] for row in rows)
    silhouette_all_visible = create_contour_face and not has_profiles
    total_rows = max(1, len(rows))
    for index, (p0, p1, is_hidden, is_profile) in enumerate(rows, start=1):
        q0 = project_point_to_plane(p0, origin, normal, projection_direction, observer)
        q1 = project_point_to_plane(p1, origin, normal, projection_direction, observer)
        if (q1 - q0).length() <= 1e-7:
            continue
        fa, fb = _flatten_to_xy_pair(q0, q1, origin, normal, flatten_xy, rotation)
        if (fb - fa).length() <= 1e-7:
            continue
        if create_contour_face and not is_hidden and (is_profile or silhouette_all_visible):
            silhouette.append((fa, fb))
        if is_hidden and separate_back_edges:
            hidden_segments.append((fa, fb))
        else:
            visible_segments.append((fa, fb))
        if index % 512 == 0:
            report(0.55 + 0.05 * index / total_rows)
    report(0.60)

    # 4 ── into the target mesh (bulk) and the contour face ─────────────────
    _log(log_cb, "Writing {count} visible edge(s)...",
         count=len(visible_segments))
    created = _write_segments(
        default_target, scene, visible_segments, layer_name,
        on_batch=lambda made: report(
            0.60 + 0.30 * made / max(1, len(visible_segments))
        ),
    )
    if hidden_segments:
        _log(log_cb, "Writing {count} hidden edge(s)...",
             count=len(hidden_segments))
        created += _write_segments(
            back_container if back_container is not None else default_target,
            scene, hidden_segments, back_layer_name,
            on_batch=lambda made: report(
                0.90 + 0.08 * made / max(1, len(hidden_segments))
            ),
        )
    if create_contour_face and silhouette:
        _log(log_cb, "Closing the contour face...")
        made = 0
        try:
            made = _add_projected_contour(
                default_target, scene, silhouette, contour_origin,
                contour_normal, contour_layer_name,
                use_regions=has_profiles,
            )
        except Exception:
            made = 0
        if made:
            _log(log_cb, "{count} contour face(s) created.", count=made)
    report(1.0)
    return created


