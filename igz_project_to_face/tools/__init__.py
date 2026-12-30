# SPDX-License-Identifier: GPL-3.0-or-later
"""Project to Face — pacote de ferramentas."""

import importlib.util
import os
import traceback

ALL = {}
LOAD_ERRORS = {}

_TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
_PTF_PATH = os.path.join(_TOOLS_DIR, "project_to_face.py")

try:
    spec = importlib.util.spec_from_file_location("_igz_ptf_tool_mod", _PTF_PATH)
    if not spec or not spec.loader:
        raise ImportError(f"Arquivo não encontrado: {_PTF_PATH}")
    project_to_face = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(project_to_face)
    ALL["project_to_face"] = project_to_face
except Exception as exc:
    LOAD_ERRORS["project_to_face"] = f"{type(exc).__name__}: {exc}"
    print(f"[igz_project_to_face] falha ao carregar project_to_face.py: {exc}")
    traceback.print_exc()