# SPDX-License-Identifier: GPL-3.0-or-later
"""Project to Face — the translation catalogues, checked against the code.

No IngeTrazo needed: the plugin is read with ``ast`` (the English strings are
the keys, so the code itself says which keys must exist) and the catalogues
are plain JSON.  What it guards:

* every catalogue carries the same keys — a language that lacks one falls
  silently back to English;
* every string the plugin sends through ``tr`` (directly, or as a log line
  the panel translates) is in every catalogue;
* the ``{placeholders}`` of a key survive in its translation, so a
  ``tr(key, count=…)`` call cannot blow up in one language only.
"""
import ast
import importlib.util
import json
import os
import re

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_PLUGIN_DIR = os.path.dirname(_HERE)
_PACKAGE_DIR = os.path.join(_PLUGIN_DIR, "igz_project_to_face")
_I18N_DIR = os.path.join(_PACKAGE_DIR, "i18n")

#: Catalogues the plugin ships, by the code IngeTrazo reports for them.
CATALOGUES = ("pt-BR", "es", "it", "fr", "de", "zh-CN")

#: Calls whose message is an English string the user reads, and which
#: argument carries it: ``tr("…")`` and ``log_cb("…")`` take it first,
#: ``_log(log_cb, "…")`` and ``_panel_log(panel, "…")`` right after the
#: callback or the panel.
_TRANSLATED_CALLS = {
    "tr": 0,
    "log_cb": 0,
    "_log": 1,
    "_panel_log": 1,
}

#: Module-level lists of ``(English label, value)`` shown in the combo boxes.
_LABEL_LISTS = ("LINETYPE_CHOICES", "DIRECTION_CHOICES")

_FIELD = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)(?:[:!][^{}]*)?\}")


def _catalog(lang: str) -> dict:
    with open(os.path.join(_I18N_DIR, lang + ".json"), encoding="utf-8") as handle:
        data = json.load(handle)
    return {k: v for k, v in data.items() if not k.startswith("_")}


def _plugin_sources() -> list:
    found = []
    for root, _dirs, files in os.walk(_PACKAGE_DIR):
        if "__pycache__" in root:
            continue
        for name in sorted(files):
            if name.endswith(".py"):
                found.append(os.path.join(root, name))
    return found


def _module_strings(tree) -> dict:
    """Module-level ``NAME = "text"`` assignments of one file."""
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
            if isinstance(node.value.value, str):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        out[target.id] = node.value.value
    return out


def _used_keys() -> set:
    """Every English string the plugin hands to ``tr`` (or to the log)."""
    keys: set = set()
    for path in _plugin_sources():
        with open(path, encoding="utf-8") as handle:
            tree = ast.parse(handle.read(), filename=path)
        strings = _module_strings(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                name = func.id if isinstance(func, ast.Name) else None
                index = _TRANSLATED_CALLS.get(name)
                if index is not None and len(node.args) > index:
                    argument = node.args[index]
                    if (isinstance(argument, ast.Constant)
                            and isinstance(argument.value, str)):
                        keys.add(argument.value)
                    elif isinstance(argument, ast.Name) and argument.id in strings:
                        keys.add(strings[argument.id])
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                value = node.value
                if not isinstance(value, ast.List):
                    continue
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                names = [t.id for t in targets if isinstance(t, ast.Name)]
                if not any(n in _LABEL_LISTS for n in names):
                    continue
                for item in value.elts:
                    if (isinstance(item, ast.Tuple) and item.elts
                            and isinstance(item.elts[0], ast.Constant)
                            and isinstance(item.elts[0].value, str)):
                        keys.add(item.elts[0].value)
    return keys


def _fields(text: str) -> set:
    return set(_FIELD.findall(text))


def test_every_shipped_catalogue_exists():
    for lang in CATALOGUES:
        path = os.path.join(_I18N_DIR, lang + ".json")
        assert os.path.isfile(path), f"missing catalogue {lang}.json"


@pytest.mark.parametrize("lang", CATALOGUES)
def test_the_catalogue_covers_every_string_the_plugin_asks_for(lang):
    catalog = _catalog(lang)
    missing = sorted(k for k in _used_keys() if k not in catalog)
    assert not missing, f"{lang}.json misses: {missing}"


@pytest.mark.parametrize("lang", CATALOGUES)
def test_no_catalogue_carries_a_string_the_plugin_no_longer_uses(lang):
    catalog = _catalog(lang)
    unused = sorted(k for k in catalog if k not in _used_keys())
    assert not unused, f"{lang}.json has unused keys: {unused}"


def test_all_catalogues_have_the_same_keys():
    reference = set(_catalog(CATALOGUES[0]))
    for lang in CATALOGUES[1:]:
        other = set(_catalog(lang))
        assert other == reference, (
            f"{lang}.json differs: only here {sorted(other - reference)}, "
            f"missing {sorted(reference - other)}"
        )


@pytest.mark.parametrize("lang", CATALOGUES)
def test_placeholders_survive_the_translation(lang):
    catalog = _catalog(lang)
    broken = [key for key, value in catalog.items()
              if _fields(key) != _fields(value)]
    assert not broken, f"{lang}.json changed the placeholders of: {broken}"


@pytest.mark.parametrize("lang", CATALOGUES)
def test_translations_are_filled_in(lang):
    catalog = _catalog(lang)
    empty = sorted(key for key, value in catalog.items() if not str(value).strip())
    assert not empty, f"{lang}.json has empty translations: {empty}"


def test_no_translation_is_left_in_english_by_accident():
    """A catalogue that repeats the English source was not translated.

    A few words are spelled alike in both languages; they are listed here.
    """
    allowed = {
        "es": {"Panel"},
        "it": {"Wireframe"},
        "fr": {"Extensions"},
        "de": {"Phantom"},
    }
    for lang in CATALOGUES:
        catalog = _catalog(lang)
        allowed_here = allowed.get(lang, set())
        same = sorted(key for key, value in catalog.items()
                      if key == value and key not in allowed_here)
        assert not same, f"{lang}.json repeats the English source: {same}"


# --------------------------------------------------------------------- loader

def _load_core():
    path = os.path.join(_PACKAGE_DIR, "core", "__init__.py")
    spec = importlib.util.spec_from_file_location("_igz_ptf_test_core", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("lang,expected", [
    ("pt-BR", "pt-BR.json"),
    ("pt-PT", "pt-BR.json"),
    ("pt", "pt-BR.json"),
    ("zh-CN", "zh-CN.json"),
    ("zh-TW", "zh-CN.json"),
    ("zh", "zh-CN.json"),
    ("fr-CA", "fr.json"),
    ("de-AT", "de.json"),
    ("es", "es.json"),
    ("it_IT", "it.json"),
])
def test_the_language_a_build_reports_finds_its_catalogue(lang, expected):
    core = _load_core()
    path = core._catalog_path(lang)
    assert path is not None, f"no catalogue for {lang}"
    assert os.path.basename(path) == expected


def test_an_unknown_language_has_no_catalogue_and_stays_english():
    core = _load_core()
    core._active_lang = None
    assert core._catalog_path("xx-YY") is None
    assert core.tr("Project to Face") == "Project to Face"


def test_the_catalogues_load_and_translate(monkeypatch):
    core = _load_core()
    core._active_lang = None
    monkeypatch.setattr(core, "_plugin_lang", lambda: "es")
    assert core.tr("Project to Face") == "Proyectar en cara"
    monkeypatch.setattr(core, "_plugin_lang", lambda: "zh-CN")
    assert core.tr("Project to Face") == "投影到面"
