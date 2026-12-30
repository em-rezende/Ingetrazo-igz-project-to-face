#!/usr/bin/env python3
# =========================================================================
# Copyright (C) 2026 Ezequiel M. Rezende
# License: GPL-3.0-or-later (same as IngeTrazo)
# =========================================================================
# Build the distributable ZIP of "Project to Face" for the IngeTrazo
# extension catalog (https://github.com/ingelibre/ingetrazo-extensions).
#
# The catalog installs ONE file per entry: a .py file, or a .zip holding a
# single folder with an __init__.py (see TEMPLATE.toml in that repository).
# This extension needs the zip form: it is a package (entry point + core/ +
# tools/ + icons/ + i18n/), which a single .py file cannot carry.
#
# The source folder is ``igz_project_to_face/`` at the repository root, laid
# out exactly as it must be installed: the archive is a verbatim copy of it
# plus the documentation files.  IngeTrazo unpacks the folder into
# <plugins>/, so the installed path becomes
# <plugins>/igz_project_to_face/.
#
# The archive is built deterministically on purpose: fixed timestamps, sorted
# entries and a fixed create-system, so its SHA-256 changes ONLY when the
# content changes.  That is what lets the catalog fingerprint (``sha256`` in
# extensions/<id>.toml) be verified and reproduced.
#
# Usage:
#     python packaging/build_extension.py
#
# Output:
#     dist/igz_project_to_face-<version>.zip
#     dist/igz_project_to_face-<version>.zip.sha256
#
# The printed SHA-256 is what goes into ``extensions/igz_project_to_face.toml``;
# upload the very same ZIP as a GitHub Release asset of the tag named in the
# entry's ``download`` URL.
# =========================================================================
from __future__ import annotations

import hashlib
import os
import re
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DIST = os.path.join(ROOT, "dist")

#: Single top-level folder inside the zip (required by the catalog); it is
#: also the package's name at the repository root.
PACKAGE = "igz_project_to_face"
PACKAGE_SRC = os.path.join(ROOT, PACKAGE)
INIT_SRC = os.path.join(PACKAGE_SRC, "__init__.py")

#: Documentation bundled inside the package (pulled from the repository root
#: so it is not duplicated in the package folder).
EXTRA_FILES = ["LICENSE", "README.md", "README_pt-BR.md"]

#: Fixed timestamp so the archive is byte-for-byte reproducible.
FIXED_DATE = (2026, 1, 1, 0, 0, 0)

#: Never shipped: caches and anything a checkout may leave behind.
SKIP_DIRS = {"__pycache__", ".mypy_cache", ".pytest_cache", ".ruff_cache"}
SKIP_SUFFIXES = (".pyc", ".pyo")


def read_version() -> str:
    """Read the version from the package entry point, so it never drifts."""
    with open(INIT_SRC, encoding="utf-8") as fh:
        text = fh.read()
    match = re.search(r'^__version__\s*=\s*["\']([^"\']+)["\']', text, re.M)
    return match.group(1) if match else "0.0.0"


def _read(path: str) -> bytes:
    with open(path, "rb") as fh:
        return fh.read()


def collect_entries() -> list[tuple[str, bytes]]:
    """Return ``(arcname, data)`` for every file, sorted by name."""
    entries: list[tuple[str, bytes]] = []

    for base, dirs, files in os.walk(PACKAGE_SRC):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            if name.lower().endswith(SKIP_SUFFIXES):
                continue
            path = os.path.join(base, name)
            relative = os.path.relpath(path, PACKAGE_SRC).replace(os.sep, "/")
            entries.append((f"{PACKAGE}/{relative}", _read(path)))

    for name in EXTRA_FILES:
        path = os.path.join(ROOT, name)
        if os.path.isfile(path):
            entries.append((f"{PACKAGE}/{name}", _read(path)))

    entries.sort(key=lambda item: item[0])
    return entries


def build(version: str | None = None) -> str:
    version = version or read_version()
    os.makedirs(DIST, exist_ok=True)
    zip_name = f"{PACKAGE}-{version}.zip"
    out_zip = os.path.join(DIST, zip_name)

    with zipfile.ZipFile(out_zip, "w") as zf:
        for arcname, data in collect_entries():
            info = zipfile.ZipInfo(arcname, date_time=FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3          # 3 = Unix: stable across OSes
            info.external_attr = 0o644 << 16
            zf.writestr(info, data)

    digest = hashlib.sha256(_read(out_zip)).hexdigest()

    with open(out_zip + ".sha256", "w", encoding="ascii") as fh:
        fh.write(f"{digest}  {zip_name}\n")

    return digest


def main() -> None:
    version = read_version()
    digest = build(version)
    zip_name = f"{PACKAGE}-{version}.zip"
    print(f"{PACKAGE} {version}")
    print(f"  dist/{zip_name}")
    print(f'  sha256 = "{digest}"')
    print("")
    print("  Paste that sha256 into extensions/igz_project_to_face.toml and")
    print(f"  upload dist/{zip_name} to the GitHub Release of the tag in")
    print("  `download`.")


if __name__ == "__main__":
    main()
