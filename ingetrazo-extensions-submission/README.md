# IngeTrazo extension catalog — submission

Everything the pull request to
<https://github.com/ingelibre/ingetrazo-extensions> carries:

| File | Goes to (catalog repo) | Notes |
|---|---|---|
| `extensions/igz_project_to_face.toml` | `extensions/igz_project_to_face.toml` | Entry copied from `TEMPLATE.toml`; `download` points to the `v1.0.0` tag and `sha256` is the fingerprint of that exact ZIP. |
| `screenshots/igz_project_to_face.png` | `screenshots/igz_project_to_face.png` | 1200×750, under 600 KB, the same name as the entry's `screenshot`. |

`reviewed.toml` is **not** touched: only IngeTrazo maintainers add to it, after
reading the code. Until then the extension is listed as «Community».

The downloadable file is the Release asset
`igz_project_to_face-1.0.0.zip` on
<https://github.com/em-rezende/Ingetrazo-igz-project-to-face/releases/tag/v1.0.0>.
Attach it **without renaming**: the catalog checks the `sha256` against the
bytes it downloads.
