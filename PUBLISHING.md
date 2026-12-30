# Publicar no catálogo de Extensões do IngeTrazo

> **Status: v1.0.0 publicada.** A Release
> [`v1.0.0`](https://github.com/em-rezende/Ingetrazo-igz-project-to-face/releases/tag/v1.0.0)
> está no GitHub com o asset `igz_project_to_face-1.0.0.zip` (sha256
> `405a03e79dd6493da12c5f784844b0791b3a51ec689a4983045128780a141a41`, igual ao
> da ficha) e o pull request
> [#714](https://github.com/ingelibre/ingetrazo-extensions/pull/714) foi aberto
> no repositório do catálogo — a verificação automática passou. A extensão
> aparece como «Comunidade» até um mantenedor ler o código do blob baixado.
> Este guia descreve os passos que foram seguidos e, na prática, como publicar
> cada atualização.

Este documento (PT) e a seção em inglês mais abaixo descrevem como publicar
esta extensão no catálogo <https://github.com/ingelibre/ingetrazo-extensions>
(mostrado em <https://ingetrazo.com/extensiones>).

---

## O que já está pronto

| Item | Onde | Observação |
|---|---|---|
| Código | `igz_project_to_face/` | Pacote modular: `__init__.py` (`setup(app)` + `__version__`), `core/`, `tools/`, `icons/`, `i18n/`. |
| Empacotador | `packaging/build_extension.py` (+ `build_extension.ps1`) | Gera um `.zip` determinístico com **uma** pasta de topo `igz_project_to_face/`. |
| Artefato | `dist/igz_project_to_face-1.0.0.zip` + `.sha256` | Gerado pelo script; ele imprime o `sha256`. |
| Notas da Release | `packaging/release_notes/v1.0.0.md` | Texto publicado na Release `v1.0.0`. |
| Ficha do catálogo | `ingetrazo-extensions-submission/extensions/igz_project_to_face.toml` | Copiar para `extensions/igz_project_to_face.toml` no repositório do catálogo. |
| Captura de tela | `ingetrazo-extensions-submission/screenshots/igz_project_to_face.png` | 1200×750, 270 KB — o mesmo nome do campo `screenshot`. |

O `.zip` contém exatamente uma pasta de topo:

```text
igz_project_to_face/
├── __init__.py          # setup(app) + __version__
├── core/                # código modular (*.py)
├── i18n/                # en, pt-BR, es, it, fr, de, zh-CN
├── icons/               # prj2face*.svg (tema claro/escuro)
├── tools/               # diálogo e orquestração da ferramenta
├── LICENSE
├── README.md
└── README_pt-BR.md
```

O catálogo instala **um arquivo por extensão**: um `.py`, ou um `.zip` com
**uma** pasta contendo um `__init__.py` (ver `TEMPLATE.toml` no repositório do
catálogo). Por isso esta extensão — que traz um pacote (`core/`, `tools/`),
ícones e traduções — usa o formato `.zip`.

> **Nota sobre o `sha256`:** o arquivo é construído **só** pelo
> `build_extension.py` (o `.ps1` apenas o chama). Datas fixas, entradas
> ordenadas e `create_system` fixo fazem o mesmo conteúdo gerar sempre os
> mesmos bytes — por isso o `sha256` publicado pode ser reconferido por
> qualquer pessoa, em qualquer sistema.

---

## Passos para publicar

Pré-requisitos atendidos: repositório público, licença livre
(GPL-3.0-or-later) e o pacote define `setup(app)` e `__version__`.

1. **Confirme as alterações locais e faça o commit.**
   ```powershell
   git add -A
   git commit -m "chore: prepare 1.0.0 for the IngeTrazo extension catalog"
   ```

2. **(Só se o código mudar) reconstrua o artefato:**
   ```powershell
   python packaging\build_extension.py
   ```
   Anote o `sha256` impresso e atualize-o em
   `ingetrazo-extensions-submission/extensions/igz_project_to_face.toml`.

3. **Envie o código para o GitHub e crie a etiqueta `v1.0.0`.**
   ```powershell
   git push origin main
   git tag v1.0.0
   git push origin v1.0.0
   ```

4. **Crie a Release `v1.0.0`** em
   <https://github.com/em-rezende/Ingetrazo-igz-project-to-face/releases/new>,
   use `packaging/release_notes/v1.0.0.md` como texto e **anexe
   `dist/igz_project_to_face-1.0.0.zip` como asset** (nome exatamente igual ao
   do `download` na ficha).

5. **Abra o pull request no repositório do catálogo** (sem Git, pelo
   navegador):
   - *Add file ▸ Create new file* → `extensions/igz_project_to_face.toml`, cole
     o conteúdo de
     `ingetrazo-extensions-submission/extensions/igz_project_to_face.toml`.
   - *Add file ▸ Upload files* → envie a captura para `screenshots/`, com o
     nome `igz_project_to_face.png` (o mesmo do campo `screenshot`).
   - **Propose changes ▸ Create pull request**.

6. **Responda o checklist** do template do PR:
   - [x] Um arquivo `extensions/igz_project_to_face.toml`, copiado de `TEMPLATE.toml`.
   - [x] `download` aponta para uma **tag** (`v1.0.0`), não para uma branch.
   - [x] A licença em `license` é a do código (GPL-3.0-or-later).
   - [x] `reviewed.toml` **não** foi tocado (só mantenedores).
   - A extensão é puramente local: não acessa a rede nem executa processos externos.

---

## Detalhes que você pode querer ajustar ao publicar

- **Versão do IngeTrazo** (`ingetrazo = "0.6.6"`): use a versão com que você
  realmente testou.
- **Tags** (`tags = [...]`): só são válidas `architecture`, `bim`,
  `structures`, `terrain`, `drawing`, `analysis`, `import-export`,
  `rendering`, `fabrication`, `productivity`, `education`, `gaming`,
  `physics`, `other`.
- **Nova versão:** outra pull request mudando `version`, `download` e
  `sha256`. Enviada pela mesma conta de `author_url`, que só altera a própria
  ficha, ela é publicada automaticamente — como «Comunidade» até um mantenedor
  ler o código novo.

---

# Publishing to the IngeTrazo extension catalog (EN)

> **Status: v1.0.0 published.** The
> [`v1.0.0`](https://github.com/em-rezende/Ingetrazo-igz-project-to-face/releases/tag/v1.0.0)
> Release is on GitHub with the `igz_project_to_face-1.0.0.zip` asset (sha256
> `405a03e79dd6493da12c5f784844b0791b3a51ec689a4983045128780a141a41`, the one in
> the entry) and pull request
> [#714](https://github.com/ingelibre/ingetrazo-extensions/pull/714) is open in
> the catalog repository — the automatic check passed. The extension shows as
> «Community» until a maintainer reads the downloaded file. This guide covers
> the steps that were taken and, in practice, how to publish each update.

Everything needed is in place (code, a deterministic ZIP builder, the package
entry with `setup(app)` and `__version__`, the catalog entry and a
screenshot). These are the steps to publish:

1. Commit locally (`git add -A; git commit -m "chore: prepare 1.0.0 ..."`).
2. (Only if the code changed) rebuild with `packaging/build_extension.py` and
   copy the printed `sha256` into the entry.
3. `git push origin main`, then `git tag v1.0.0` and `git push origin v1.0.0`.
4. Create the **v1.0.0** GitHub Release, use
   `packaging/release_notes/v1.0.0.md` as its text and attach
   `dist/igz_project_to_face-1.0.0.zip` as an asset named exactly
   `igz_project_to_face-1.0.0.zip`.
5. In <https://github.com/ingelibre/ingetrazo-extensions>, copy
   `ingetrazo-extensions-submission/extensions/igz_project_to_face.toml` to
   `extensions/igz_project_to_face.toml` and
   `ingetrazo-extensions-submission/screenshots/igz_project_to_face.png` to
   `screenshots/igz_project_to_face.png` (browser: *Add file ▸ Create new file*
   / *Upload files*), then **Create pull request**.
6. Fill in the PR template checklist:
   - [x] One `extensions/igz_project_to_face.toml`, copied from `TEMPLATE.toml`.
   - [x] `download` points at a **tag** (`v1.0.0`), not at a branch.
   - [x] `license` is the licence of the code (GPL-3.0-or-later).
   - [x] `reviewed.toml` was **not** touched (maintainers only).
   - The extension is purely local: no network, no external processes.

The **sha256** in the entry must match the Release asset byte-for-byte. The
ZIP is built by one script only (`build_extension.py`; the `.ps1` just runs
it), so the fingerprint can be reproduced. The extension makes no network calls
and runs no external processes.

