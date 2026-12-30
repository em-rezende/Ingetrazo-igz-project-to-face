# SPDX-License-Identifier: GPL-3.0-or-later
"""Project to Face — helpers puros (i18n, ícones com tema dinâmico)."""

from __future__ import annotations

import json
import os

from PySide6.QtCore import QByteArray, QRect, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QIconEngine,
    QPainter,
    QPalette,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

_HERE = os.path.dirname(os.path.abspath(__file__))
_PLUGIN_ROOT = os.path.dirname(_HERE)
_ICONS_DIR = os.path.join(_PLUGIN_ROOT, "icons")
_I18N_DIR = os.path.join(_PLUGIN_ROOT, "i18n")

_SOURCE_LANG = "en"
_catalog: dict = {}
_catalog_cache: dict = {}
_active_lang = None

_svg_cache: dict[str, str] = {}


# --------------------------------------------------------------------------- i18n

def _plugin_lang() -> str:
    try:
        from core.i18n import current_language
        return current_language() or _SOURCE_LANG
    except Exception:
        return _SOURCE_LANG


#: Catalogues this plugin ships.  The app reports codes such as ``pt-BR`` or
#: ``zh-CN``; another tag of the same language (``pt-PT``, ``zh-TW``, a
#: regional variant like ``fr-CA``) reads the closest catalogue here instead
#: of staying in English.
_LANG_ALIASES = {
    "pt": "pt-BR",
    "pt-pt": "pt-BR",
    "pt_br": "pt-BR",
    "zh": "zh-CN",
    "zh-cn": "zh-CN",
    "zh-hans": "zh-CN",
    "zh-tw": "zh-CN",
    "zh-hk": "zh-CN",
    "zh-mo": "zh-CN",
    "zh-hant": "zh-CN",
}


def _catalog_path(lang: str) -> str | None:
    """The catalogue file that serves ``lang``, or ``None``.

    The exact code wins, then the alias table, then the same base language
    (``fr-CA`` reads ``fr.json``), then a case-insensitive match — Windows
    and macOS file systems do not tell ``pt-br`` from ``pt-BR``.
    """
    raw = str(lang or "").strip().replace("_", "-")
    if not raw:
        return None
    key = raw.lower()
    candidates = [raw]
    alias = _LANG_ALIASES.get(key)
    if alias:
        candidates.append(alias)
    base = key.split("-")[0]
    if base != key:
        candidates.append(base)
    for name in candidates:
        path = os.path.join(_I18N_DIR, name + ".json")
        if os.path.isfile(path):
            return path
    try:
        stems = {
            entry[:-5].lower(): entry[:-5]
            for entry in os.listdir(_I18N_DIR)
            if entry.endswith(".json")
        }
    except OSError:
        return None
    for name in candidates:
        stem = stems.get(name.lower())
        if stem:
            return os.path.join(_I18N_DIR, stem + ".json")
    return None


def _load_catalog(lang: str) -> dict:
    if lang in _catalog_cache:
        return _catalog_cache[lang]
    catalog: dict = {}
    path = _catalog_path(lang)
    if path is not None:
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            catalog = {
                str(k): str(v)
                for k, v in data.items()
                if not str(k).startswith("_")
            }
        except Exception:
            catalog = {}
    _catalog_cache[lang] = catalog
    return catalog


def tr(text: str, **kwargs) -> str:
    global _catalog, _active_lang
    lang = _plugin_lang()
    if lang != _active_lang:
        _active_lang = lang
        _catalog = {} if lang == _SOURCE_LANG else _load_catalog(lang)
    out = _catalog.get(text)
    if out is None:
        try:
            from core.i18n import tr as app_tr
            out = app_tr(text)
        except Exception:
            out = text
    if kwargs:
        try:
            out = out.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            out = text.format(**kwargs)
    return out


# --------------------------------------------------------------------------- theme colours

def _theme_ink(window=None) -> QColor:
    """Cor das linhas: respeita 'Icon line colour' e o tema Light/Dark."""
    try:
        from views.theme import icon_ink
        c = icon_ink()
        if isinstance(c, QColor) and c.isValid():
            return c
    except Exception:
        pass
    try:
        if window is not None and hasattr(window, "palette"):
            c = window.palette().color(QPalette.ColorRole.WindowText)
            if isinstance(c, QColor) and c.isValid():
                return c
    except Exception:
        pass
    app = QApplication.instance()
    if app is not None:
        try:
            return app.palette().color(QPalette.ColorRole.WindowText)
        except Exception:
            pass
    return QColor(40, 44, 52)


def _theme_accent() -> QColor:
    """Cor de destaque: respeita 'Accent colour'."""
    try:
        from views.theme import accent_color
        c = accent_color()
        if isinstance(c, QColor) and c.isValid():
            return c
    except Exception:
        pass
    return QColor(232, 116, 42)


# --------------------------------------------------------------------------- SVG theme engine

def _read_svg(path: str) -> str:
    if path in _svg_cache:
        return _svg_cache[path]
    try:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
    except Exception:
        text = ""
    _svg_cache[path] = text
    return text


def _renderer_for(
    path: str, window=None, color_override: QColor | None = None
) -> QSvgRenderer:
    text = _read_svg(path)
    if not text:
        return QSvgRenderer()
    ink = (
        color_override.name()
        if color_override is not None
        else _theme_ink(window).name()
    )
    accent = _theme_accent().name()
    data = (
        text
        .replace("currentColor", ink)
        .replace("__ACCENT__", accent)
        .replace("var(--accent)", accent)
        .replace("var(--icon-accent)", accent)
    ).encode("utf-8")
    return QSvgRenderer(QByteArray(data))


class _SvgThemeEngine(QIconEngine):
    """Desenha o SVG em qualquer tamanho com ink/accent atuais.

    A espessura do traço fica no viewBox do SVG e escala proporcionalmente
    ao tamanho pedido — mesma convenção dos ícones nativos do IngeTrazo.
    """

    def __init__(
        self, svg_path: str, window=None, color_override: QColor | None = None
    ) -> None:
        super().__init__()
        self._path = svg_path
        self._window = window
        self._color_override = color_override

    def clone(self):
        return _SvgThemeEngine(self._path, self._window, self._color_override)

    def actualSize(self, size, mode, state):
        return size

    def key(self):
        if self._color_override is not None:
            return f"igz_project_to_face:{self._path}:override:{self._color_override.name()}"
        return (
            f"igz_project_to_face:{self._path}:"
            f"{_theme_ink(self._window).name()}:{_theme_accent().name()}"
        )

    def paint(self, painter, rect, mode, state):
        r = _renderer_for(
            self._path, window=self._window, color_override=self._color_override
        )
        if not r.isValid():
            return
        painter.save()
        if mode == QIcon.Disabled:
            painter.setOpacity(painter.opacity() * 0.35)
        painter.setRenderHint(QPainter.Antialiasing, True)
        r.render(painter, rect)
        painter.restore()

    def pixmap(self, size, mode, state):
        w = max(1, int(size.width()))
        h = max(1, int(size.height()))
        pm = QPixmap(w, h)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        self.paint(p, QRect(0, 0, w, h), mode, state)
        p.end()
        return pm


def load_icon(
    base_name: str, window=None, color_override: QColor | None = None
) -> QIcon:
    """Carrega um SVG que segue ink, Icon line colour e Accent do tema."""
    if not base_name or not os.path.isdir(_ICONS_DIR):
        return QIcon()
    if base_name.endswith(".svg"):
        base_name = base_name[:-4]
    path = os.path.join(_ICONS_DIR, base_name + ".svg")
    if not os.path.isfile(path):
        return QIcon()
    renderer = _renderer_for(path, window=window, color_override=color_override)
    if not renderer.isValid():
        return QIcon()
    return QIcon(
        _SvgThemeEngine(path, window=window, color_override=color_override)
    )
