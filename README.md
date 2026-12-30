# Project to Face — for IngeTrazo

* **Author:** Ezequiel M. Rezende
* **Date:** 2026-12-10
* **Version:** 1.0.0
* **License:** [GPL-3.0-or-later](https://www.gnu.org/licenses/gpl-3.0.html) (same as IngeTrazo — see [LICENSE](LICENSE))
* **Tested on:** IngeTrazo 0.6.6

![Project to Face - for IngeTrazo](screenshots/igz_project_to_face.png)

## About the Plugin

**Project to Face** is an extension for **IngeTrazo** that projects the geometry of selected **Groups** and **Components** onto the plane of a target **Face**. It is ideal for generating technical views, roof/site plans, object footprints over terrain or sloped surfaces, projected sections, and 2D drawings flattened onto the XY plane.

### Origin and Credits

This plugin was inspired by the concept of the SketchUp extension **Eneroth Project to Face**, which projects wireframe views of groups and components onto a target face (useful, for example, to inspect the footprint of one object over another).

> **Eneroth Project to Face**  
> **Author:** Christina Eneroth (Eneroth3)  
> **Source code:** [GitHub — Eneroth3/project-to-face](https://github.com/Eneroth3/project-to-face)

## Key Features

* **Two Workflow Modes:**
  1. **Pre-selection:** Select one or more Groups/Components and the target Face simultaneously before triggering the command.
  2. **Interactive Scene Selection (SketchUp-style):** Select only the Groups/Components, trigger the command, and click directly on any Face in the scene (including internal faces belonging to other groups or components).

* **Modal Dialog and Dockable Side Panel:**
  * Use the quick dialog via the menu/toolbar or keep the **Side Panel** open to continuously adjust settings with automatic persistence of your last configuration.

* **Projection Styles:**
  * **Wireframe:** Projects all object edges as visible lines.
  * **Hidden from face:** Analyzes volumetric occlusion relative to the target face/projection direction, automatically separating visible edges from hidden edges (*Back Edges*), while **protecting profile/silhouette edges** so they are never improperly dashed.

* **Multiple Projection Directions:**
  * **Target face normal:** Orthogonal projection perpendicular to the chosen face plane.
  * **Global axes (X, Y, Z):** Parallel projection along a specific global axis onto the face plane.
  * **Observer point:** Conical/perspective projection from user-defined `(X, Y, Z)` coordinates.

* **Projected Contour Face:**
  * Automatically generates the outer profile face for **each projected group or component independently**, preventing multiple selected objects from being improperly merged into a single region.

* **Flatten onto XY Plane:**
  * Option to flatten the projected geometry directly onto the $Z = 0$ plane, simplifying 2D detailing or export.

* **Automatic Group and Layer Organization:**
  * Creates dedicated groups and layers with native line styles (`continuous`, `dashed`, `dashdot`, `center`, etc.) and custom colors for:
    * Main projected lines (*Projected - Views*)
    * Hidden edges (*Projected - Hidden*)
    * Contour face (*Projected - Contour*)

* **Native Undo/Redo Integration:**
  * The whole projection — groups, edges and the layers it brings — runs inside IngeTrazo's `SnapshotImport` as **one** undo step (`InsertGroupCommand` covers builds that predate it).

* **Internationalization (i18n):**
  * Native US English interface with catalogs for `pt-BR`, `es`, `it`, `fr`, `de` and `zh-CN`, plus automatic light/dark theme support via dedicated SVG icons.

## Installation

1. Install the ZIP with **Extensions ▸ Manage extensions…** (once listed in the
   [community catalog](https://github.com/ingelibre/ingetrazo-extensions)), or
   unpack the ZIP from
   [Releases](https://github.com/em-rezende/Ingetrazo-igz-project-to-face/releases)
   into IngeTrazo's per-user plugins folder — **Extensions ▸ Open plugins folder**
   opens it for you:
   * **Windows:** `%APPDATA%\ingetrazo\plugins\igz_project_to_face\`
   * **Linux:** `~/.local/share/ingetrazo/plugins/igz_project_to_face/` (or
     `$XDG_DATA_HOME/ingetrazo/plugins/igz_project_to_face/`)
2. Restart **IngeTrazo** (extensions register their tools and panels at startup).
3. The plugin will be available:
   * On the **Project to Face** toolbar (main button and **Panel** button);
   * Under the **Extensions ▸ Project to Face** submenu;
   * As a dockable tab in the side tray.

## User Guide

### Method 1 — Using the Toolbar or Menu (Dialog)

1. **Select the objects:**
   * Select one or more **Groups** or **Components** you want to project.
   * *(Optional)* Hold `Shift`/`Ctrl` and select the target **Face** as well.
2. **Run the command:**
   * Click the **Project to Face** icon on the toolbar or select **Extensions ▸ Project to Face**.
   * If no face is pre-selected, the plugin will show a warning and activate the interactive picking tool: **click any face in the scene** to set it as the projection plane.
3. **Configure options in the dialog and click OK:**
   * **Projection style:** Choose between *Wireframe* and *Hidden from face*.
   * **Projection direction:** Select *Target face normal*, *Global X/Y/Z axis*, or *Observer point* (entering `X, Y, Z` coordinates).
   * **Grouping and Flattening:** Choose whether to create a group for projected lines, flatten the result onto the XY plane, or generate the outer contour face.
   * **Layers and Appearance:** Set layer names, line styles, and colors for main lines, contour face, and hidden edges.

### Method 2 — Using the Side Panel

1. Click the **Panel** button on the plugin toolbar (or open the **Project to Face** tab in the side tray).
2. Adjust your desired settings in the side panel (your choices are saved automatically).
3. Select the Groups/Components (and optionally a target Face) in the viewport and click **Project**.
4. To restore factory defaults at any time, click **Reset**.

## Plugin Structure

```text
igz_project_to_face/            # the plugin package — this is what gets installed
├── __init__.py                 # setup(app): toolbar, Extensions submenu, side panel, __version__
├── core/
│   ├── __init__.py             # Translation loader (i18n) and theme-aware SVG icon loader
│   ├── limits.py               # Safety checks and warnings for high-edge-count meshes
│   ├── panel.py                # Dockable side panel UI (QWidget)
│   ├── projection.py           # Projection math, hidden lines, contour face, XY flattening
│   └── world.py                # World-space edge and face extraction
├── i18n/
│   ├── en.json                 # Source language (English) — identity map
│   ├── pt-BR.json              # Brazilian Portuguese
│   ├── es.json                 # Spanish
│   ├── it.json                 # Italian
│   ├── fr.json                 # French
│   ├── de.json                 # German
│   └── zh-CN.json              # Simplified Chinese
├── icons/
│   ├── prj2face.svg            # Toolbar button
│   ├── prj2face_panel.svg      # Panel toggle
│   └── prj2face_tab.svg        # Side-tray tab
└── tools/
    ├── dialog.py               # Modal configuration dialog
    └── project_to_face.py      # Tool orchestration, interactive face picking, commands

# repository files (not part of the installed package)
packaging/build_extension.py    # Deterministic ZIP + SHA-256 for the catalog
packaging/build_extension.ps1   # Windows wrapper around it
packaging/release_notes/        # Text of each GitHub Release
ingetrazo-extensions-submission/# Catalog entry and screenshot for the PR
screenshots/                    # Documentation images
tests/                          # pytest suite (i18n, projection, tool run, setup)
```

## Requirements

* **IngeTrazo** with Python extension support (`PySide6`) — tested on 0.6.6.
* Internal IngeTrazo modules: `core.group`, `core.history` (`SnapshotImport`,
  `InsertGroupCommand`), `core.layers` and `tools.base`.  Everything optional
  is imported defensively: the plugin still loads — and says so in the panel
  log — on a build that lacks one of them.

## Development

Run the test suite with pytest.  The projection and tool tests need the
IngeTrazo sources (`core.hlr`, `core.group`, `core.history`); point
`INGETRAZO_SRC` at a checkout or an unpacked build and they are skipped when
it is missing:

```bash
pip install pytest
INGETRAZO_SRC=/path/to/ingetrazo python -m pytest tests -q
```

```powershell
set INGETRAZO_SRC=C:\path\to\ingetrazo
python -m pytest tests -q
```

IngeTrazo imports a plugin by file path under a private module name — never
rely on it being importable as `plugins.igz_project_to_face`.  Every string the
user reads goes through `tr()`, the English text being the key of every
catalog; `tests/test_i18n.py` fails when a key is missing from a translation,
when a placeholder changed, or when a catalog carries a string the code no
longer uses.

## Packaging

```bash
python packaging/build_extension.py
```

It writes `dist/igz_project_to_face-<version>.zip` (one top-level folder,
sorted entries, fixed timestamps, so the same content always gives the same
SHA-256) and prints the fingerprint that goes into the catalog entry.  See
[PUBLISHING.md](PUBLISHING.md) for the release and catalog steps.

