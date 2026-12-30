# SPDX-License-Identifier: GPL-3.0-or-later
"""Project to Face — limites de segurança para operações geométricas."""

import importlib.util
import os

MAX_EDGES = 500_000
WARN_EDGES = 100_000

#: Mensagem única de recusa: é o texto que o usuário lê no diálogo, então
#: passa pelo ``tr`` do plugin (o mesmo de ``core/__init__.py``).
TOO_MANY_EDGES = (
    "About {count:,} edges exceed the safe limit of {limit:,}. "
    "Select fewer or simpler objects."
)

_CORE_INIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "__init__.py")


def _load_tr():
    try:
        spec = importlib.util.spec_from_file_location(
            "_igz_ptf_limits_core_init", _CORE_INIT
        )
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if callable(getattr(mod, "tr", None)):
                return mod.tr
    except Exception:
        pass
    return lambda text, **kwargs: text.format(**kwargs) if kwargs else text


tr = _load_tr()


def check_edge_count(n_edges: int, warn: bool = True):
    if n_edges > MAX_EDGES:
        raise ValueError(tr(TOO_MANY_EDGES, count=n_edges, limit=MAX_EDGES))
    if warn and n_edges > WARN_EDGES:
        return "large"
    return None