# SPDX-License-Identifier: GPL-3.0-or-later
"""Project to Face — acesso a geometria em coordenadas de mundo."""

from typing import Any


def is_instance(entity: Any) -> bool:
    return type(entity).__name__ in ("Group", "ComponentInstance")


def world_faces(group: Any) -> list:
    try:
        from core.group import world_mesh
        return list(world_mesh(group).faces)
    except Exception:
        mesh = getattr(group, "mesh", None)
        if mesh is None:
            return []
        try:
            f = getattr(mesh, "faces", [])
            return list(f() if callable(f) else f)
        except Exception:
            return []


def world_edges(group: Any) -> list:
    try:
        from core.group import world_mesh
        return list(world_mesh(group).edges)
    except Exception:
        mesh = getattr(group, "mesh", None)
        if mesh is None:
            return []
        try:
            e = getattr(mesh, "edges", [])
            return list(e() if callable(e) else e)
        except Exception:
            return []