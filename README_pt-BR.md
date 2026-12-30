# Project to Face (Projetar na Face) — para IngeTrazo

- **Autor:** Ezequiel M. Rezende
- **Data:** 2026-12-10
- **Versão:** 1.0.0
- **Licença:** [GPL-3.0-or-later](https://www.gnu.org/licenses/gpl-3.0.html) (mesma do IngeTrazo — veja [LICENSE](LICENSE))
- **Testado em:** IngeTrazo 0.6.6

![Project to Face - for IngeTrazo](screenshots/igz_project_to_face.png)

---

## Sobre o Plugin

O **Project to Face** (*Projetar na Face*) é uma extensão para o **IngeTrazo** que permite projetar a geometria de **Grupos** e **Componentes** selecionados sobre o plano de uma **Face** de destino. É ideal para gerar vistas técnicas, plantas de cobertura/implantação, pegadas (*footprints*) de objetos sobre terrenos ou superfícies inclinadas, cortes projetados e desenhos 2D rebatidos no plano XY.

### Origem e Créditos

Este plugin foi inspirado no conceito da extensão **Eneroth Project to Face** para SketchUp, que projeta vistas aramadas de grupos e componentes sobre uma face alvo (útil, por exemplo, para inspecionar a projeção/pegada de um objeto sobre outro).

> **Eneroth Project to Face**  
> **Autora:** Christina Eneroth (Eneroth3)  
> **Código-fonte:** [GitHub — Eneroth3/project-to-face](https://github.com/Eneroth3/project-to-face)

---

## Principais Recursos

- **Dois modos de fluxo de trabalho:**
  1. **Seleção prévia:** selecione simultaneamente um ou mais Grupos/Componentes e a Face de destino antes de acionar o comando.
  2. **Seleção interativa na cena (estilo SketchUp):** selecione apenas os Grupos/Componentes, acione o comando e clique diretamente em qualquer Face na cena (inclusive faces internas pertencentes a outros grupos ou componentes).
- **Diálogo modal e Painel Lateral acoplável:**
  - Utilize o diálogo rápido pelo menu/barra de ferramentas ou mantenha o **Painel Lateral** aberto para ajustar parâmetros continuamente com persistência automática das últimas configurações.
- **Estilos de projeção:**
  - **Aramado (*Wireframe*):** projeta todas as arestas do objeto como linhas visíveis.
  - **Oculto atrás da face (*Hidden from face*):** analisa a oclusão volumétrica em relação à face/direção de projeção, separando automaticamente arestas visíveis de arestas ocultas (*Back Edges*), enquanto **protege as arestas de perfil/silhueta** para que nunca sejam tracejadas indevidamente.
- **Múltiplas direções de projeção:**
  - **Normal da face alvo (*Target face normal*):** projeção ortogonal perpendicular ao plano da face escolhida.
  - **Eixos globais (*Global X, Y, Z axis*):** projeção paralela ao longo de um eixo global específico até o plano da face.
  - **Ponto de observação (*Observer point*):** projeção cônica/perspectiva a partir de coordenadas `(X, Y, Z)` definidas pelo usuário.
- **Contorno Projetado (*Projected Contour Face*):**
  - Gera automaticamente a face do contorno externo (*profile*) para **cada grupo ou componente projetado de forma independente**, evitando que múltiplos objetos selecionados sejam unidos indevidamente em uma única região.
- **Rebatimento no plano XY (*Flatten onto XY plane*):**
  - Opção para rebater a geometria projetada diretamente para o plano $Z = 0$, facilitando a exportação ou detalhamento técnico 2D.
- **Organização automática em Grupos e Camadas (Layers):**
  - Criação dedicada de grupos e camadas com estilos de linha nativos (`continuous`, `dashed`, `dashdot`, `center`, etc.) e cores personalizadas para:
    - Linhas projetadas principais (*Projected - Views*)
    - Arestas ocultas (*Projected - Hidden*)
    - Face de contorno (*Projected - Contour*)
- **Integração nativa com Desfazer/Refazer (*Undo/Redo*):**
  - Toda a projeção — grupos, arestas e as camadas que ela cria — roda dentro do `SnapshotImport` do IngeTrazo como **um único** passo de desfazer (`InsertGroupCommand` atende versões anteriores).
- **Internacionalização (i18n):**
  - Interface nativa em inglês estadunidense com catálogos para `pt-BR`, `es`, `it`, `fr`, `de` e `zh-CN`, além de suporte automático aos temas claro e escuro por meio de ícones SVG dedicados.

---

## Instalação

1. Instale o ZIP por **Extensões ▸ Gerenciar extensões…** (quando listado no
   [catálogo da comunidade](https://github.com/ingelibre/ingetrazo-extensions)),
   ou descompacte o ZIP das
   [Releases](https://github.com/em-rezende/Ingetrazo-igz-project-to-face/releases)
   na pasta de plugins do usuário — **Extensões ▸ Abrir pasta de plugins** já a
   abre para você:
   - **Windows:** `%APPDATA%\ingetrazo\plugins\igz_project_to_face\`
   - **Linux:** `~/.local/share/ingetrazo/plugins/igz_project_to_face/` (ou
     `$XDG_DATA_HOME/ingetrazo/plugins/igz_project_to_face/`)
2. Reinicie o **IngeTrazo** (as extensões registram ferramentas e painéis na inicialização).
3. O plugin ficará disponível:
   - Na barra de ferramentas **Project to Face** (botão principal e botão **Painel**);
   - No submenu **Extensões ▸ Project to Face**;
   - Como aba acoplável na bandeja lateral.

---

## Guia de Uso

### Método 1 — Usando a Barra de Ferramentas ou Menu (Diálogo)

1. **Selecione os objetos:**
   - Selecione um ou mais **Grupos** ou **Componentes** que deseja projetar.
   - *(Opcional)* Segure `Shift`/`Ctrl` e selecione também a **Face** de destino.
2. **Acione o comando:**
   - Clique no ícone **Projetar na Face** (*Project to Face*) na barra de ferramentas ou em **Extensões ▸ Project to Face**.
   - Caso nenhuma face esteja selecionada, o plugin exibirá um aviso e ativará a ferramenta interativa: **clique sobre qualquer face na cena** para defini-la como plano de projeção.
3. **Configure as opções no diálogo e clique em OK:**
   - **Estilo de projeção:** escolha entre *Aramado* ou *Oculto atrás da face*.
   - **Direção da projeção:** selecione *Normal da face alvo*, *Eixo global X/Y/Z* ou *Ponto de observação* (informando as coordenadas `X, Y, Z`).
   - **Agrupamento e Rebatimento:** marque se deseja criar um grupo para as linhas projetadas, rebater o resultado no plano XY ou gerar a face de contorno externo.
   - **Camadas e Aparência:** defina os nomes das camadas, estilos de linha e cores para as linhas principais, contorno e arestas ocultas.

### Método 2 — Usando o Painel Lateral

1. Clique no botão **Painel** (*Panel*) na barra de ferramentas do plugin (ou abra a aba **Project to Face** na bandeja lateral).
2. Ajuste os parâmetros desejados no painel lateral (suas escolhas ficam salvas automaticamente).
3. Selecione os Grupos/Componentes (e opcionalmente a Face) na viewport e clique em **Projetar** (*Project*).
4. Para restaurar as configurações originais de fábrica a qualquer momento, clique em **Redefinir** (*Reset*).

---

## Estrutura do Plugin

```text
igz_project_to_face/            # o pacote do plugin — é isso que é instalado
├── __init__.py                 # setup(app): barra de ferramentas, submenu, painel lateral, __version__
├── core/
│   ├── __init__.py             # Carregador de traduções (i18n) e de ícones SVG adaptativos ao tema
│   ├── limits.py               # Verificações de segurança e alertas para malhas com muitas arestas
│   ├── panel.py                # Interface do painel lateral acoplável (QWidget)
│   ├── projection.py           # Matemática de projeção, linhas ocultas, contorno e rebatimento XY
│   └── world.py                # Extração de arestas e faces no espaço global (mundo)
├── i18n/
│   ├── en.json                 # Idioma de origem (inglês) — mapa identidade
│   ├── pt-BR.json              # Português do Brasil
│   ├── es.json                 # Espanhol
│   ├── it.json                 # Italiano
│   ├── fr.json                 # Francês
│   ├── de.json                 # Alemão
│   └── zh-CN.json              # Chinês simplificado
├── icons/
│   ├── prj2face.svg            # Botão da barra de ferramentas
│   ├── prj2face_panel.svg      # Alternar o painel
│   └── prj2face_tab.svg        # Aba da bandeja lateral
└── tools/
    ├── dialog.py               # Diálogo modal de configuração
    └── project_to_face.py      # Orquestração da ferramenta, seleção interativa de face e comandos

# arquivos do repositório (não fazem parte do pacote instalado)
packaging/build_extension.py    # ZIP determinístico + SHA-256 para o catálogo
packaging/build_extension.ps1   # Atalho no Windows para o script acima
packaging/release_notes/        # Texto de cada Release do GitHub
ingetrazo-extensions-submission/# Ficha do catálogo e captura para o pull request
screenshots/                    # Imagens da documentação
tests/                          # suíte pytest (i18n, projeção, execução da ferramenta, setup)
```

---

## Requisitos

- **IngeTrazo** com suporte a extensões Python (`PySide6`) — testado na 0.6.6.
- Módulos internos do IngeTrazo: `core.group`, `core.history` (`SnapshotImport`,
  `InsertGroupCommand`), `core.layers` e `tools.base`. Tudo o que é opcional é
  importado de forma defensiva: o plugin continua carregando — e avisa no log do
  painel — em uma versão que não tenha um deles.

## Desenvolvimento

Rode a suíte de testes com pytest. Os testes de projeção e de execução da
ferramenta precisam do código-fonte do IngeTrazo (`core.hlr`, `core.group`,
`core.history`): aponte `INGETRAZO_SRC` para um checkout ou uma instalação
descompactada — sem ele, esses testes são ignorados.

```powershell
pip install pytest
set INGETRAZO_SRC=C:\caminho\para\ingetrazo
python -m pytest tests -q
```

```bash
INGETRAZO_SRC=/caminho/para/ingetrazo python -m pytest tests -q
```

O IngeTrazo importa o plugin pelo caminho do arquivo, com um nome de módulo
privado — nunca conte com `plugins.igz_project_to_face` sendo importável. Todo
texto que o usuário lê passa por `tr()`, sendo o inglês a chave de cada catálogo;
`tests/test_i18n.py` falha quando falta uma chave em uma tradução, quando um
marcador (`{count}`) muda ou quando um catálogo guarda um texto que o código não
usa mais.

## Empacotamento

```bash
python packaging/build_extension.py
```

Gera `dist/igz_project_to_face-<versão>.zip` (uma pasta de topo, entradas
ordenadas e datas fixas — o mesmo conteúdo sempre produz o mesmo SHA-256) e
imprime a impressão digital que vai na ficha do catálogo. Veja
[PUBLISHING.md](PUBLISHING.md) para o passo a passo da Release e do pull request.

