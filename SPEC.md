# Windows 11 Notepad (Bloco de Notas) — Clean-Room Specification

Measured directly from `Microsoft.WindowsNotepad_11.2609.11.0_x64__8wekyb3d8bbwe` (pt-BR) on Windows 11 (1440×900 @ 100% / 96 DPI).

## 1. Window Chrome & Layout Geometry
- **Default window size**: ~1068 × 611 px (minimum usable width ~420 px, minimum height ~300 px).
- **Window corner radius**: 8 px, 1 px outer border (`#383838` / `#555555` dark, `#c8c8c8` light).
- **Vertical structure**:
  1. **Title bar / Tab strip**: height **41 px** (y=0..40 relative to window).
     - Top margin above active tab: **10 px** (tab sits at y=10..40, height **31 px**, first tab at x=48). Maximized: no margin, the whole strip is **32 px**.
     - App icon (16×16 vector notepad icon): centered at `(x=20, y=20)` (left padding 16 px).
     - Active tab: width up to **238 px** (shrinks smoothly as tabs fill space, min ~90 px), top corners **8 px** radius, seamless bottom join into the command bar (`0 px` gap, same surface color!).
     - Inactive tabs: transparent background (subtle hover pill on mouseover), separated from adjacent inactive tabs by a `1 px` vertical divider (`16 px` tall centered).
     - Tab content: title (`Sem título` when empty, live first-line preview when untitled & non-empty, or filename when saved), right-aligned close button (`×`, 32×24 hover area, rounded 4px hover). When modified, `×` is replaced by a `4 px` circular dot (`•`), which turns back into `×` on hover over the tab/dot.
     - `+` (`Adicionar Nova Guia`) button: 32×24 px rounded button right after the last tab.
     - Right-aligned window caption buttons (`Minimizar`, `Maximizar`/`Restaurar`, `Fechar`): **46 × 29 px** each (top-aligned y=0..28). Close hover background is `#c42b1c` with white icon; Min/Max hover is subtle translucent highlight.
  2. **Command / Menu Bar**: height **32 px** (y=41..72), seamless with active tab, **1 px** bottom separator line.
     - Left menu items: `Arquivo`, `Editar`, `Exibir` (`Segoe UI Variable` 14 px, rounded 4 px hover/open pill).
     - Center formatting toolbar (shown when `Formatando` setting is enabled and NOT in raw `Sintaxe Markdown` mode):
       - `Cabeçalhos` (`H1 ⌄`) dropdown: `Título` (H1), `Subtítulo` (H2), `Título` (H3), `Subtítulo` (H4), `Seção` (H5), `Subseção` (H6), `Corpo` (with blue left pill on active level).
       - `Listas` (`≡ ⌄`) dropdown: `Lista com marcadores`, `Lista numerada`, `Aumentar recuo`, `Diminuir recuo`.
       - Toggle buttons (32×32 px, 4 px radius): `Negrito (Ctrl+B)`, `Itálico (Ctrl+I)`, `Tachado (Ctrl+Shift+X)`, `Link (Ctrl+K)`, `Tabela` (5×5 interactive grid + `Inserir tabela...` + `Editar tabela >`), `Limpar formatação (Ctrl+Espaço)`.
       - Responsive overflow: collapses trailing buttons into `•••` (`Mais opções`) when window narrows.
     - Right utility buttons: `Ferramentas de escrita` (pen/sparkle dropdown), `Novidades` (megaphone), `Avatar` (user icon), `Configurações` (gear).
  3. **Text Editor Area**:
     - Left/top/right padding: ~16 px top/left.
     - Default font: `Consolas` 11 pt (`14.67 px`), Regular, editable via Settings (`Família`, `Estilo`, `Tamanho` with live preview `"O som das ondas do oceano acalma minha alma."`).
     - Custom Win11 overlay scrollbar: idle **2 px** pill thumb on right edge (no track, no arrows); expands smoothly (~170 ms) on hover to **12 px** track with top/bottom triangle stepper arrows and **6 px** rounded thumb.
     - Selection highlight: `#0078d4` with white text (dark), `#97c6ea` with black text (light). It covers 8 px past the end of each fully selected line, not the rest of the row.
     - Markdown headings, regular weight, over 14.67 px text: H1 36, H2 32, H3 29, H4 24.67, H5 23.33, H6 18.67 px. Bullet text starts 27 px after the bullet.
     - Line height: the font's line gap is added above each line (Consolas 11 pt: 18 px).
  4. **Status Bar**: height **32 px** (bottom of window), **1 px** top separator line.
     - Items separated by `1 px` vertical dividers (`16 px` tall):
       - `Ln X, Col Y`
       - `N caractere` (0 or 1) / `N caracteres` (plural) / `S de N caracteres` (when text is selected!)
       - Format indicator (`Texto sem formatação`, `AA Formatado`, or `M↓ Sintaxe Markdown` — clickable to toggle between Formatted/Syntax in Markdown mode!)
       - Zoom level (`100%`, range 10%–500%, clickable or Ctrl+Scroll / Ctrl+Plus / Ctrl+Minus / Ctrl+0)
       - Line ending (`Windows (CRLF)`, `Unix (LF)`, `Macintosh (CR)` — clickable menu for quick conversion + selectable in Save As!)
       - Encoding (`UTF-8`, `UTF-8 com BOM`, `UTF-16 LE`, `UTF-16 BE`, `ANSI` — clickable/selectable in Save As!)

## 2. Color Palettes (Exact Measured Hex)
### Dark Theme
- Titlebar / Tab strip / Status bar (Mica base): `#1c1c1c` (tinted `#202020` when active, `#181818` inactive)
- Active Tab & Command Bar surface: `#282828`
- Editor background: `#272727`
- Editor text: `#ffffff` / `#f3f3f3`
- Secondary / muted text: `#cccccc`, disabled `#717171`
- Separator lines: `#333333` / `#1d1d1d`
- Menu / Flyout / Card surface: `#2c2c2c`, border `#3d3d3d`
- Text input background: `#212121`, focus bottom accent line: `#4cc2ff`
- Accent button fill: `#4cc2ff` (text `#000000`), hover `#47b5ee`
- Secondary button fill: `#373737`, border `#454545`
- ContentDialog top: `#2b2b2b`, footer: `#202020`, smoke backdrop: `rgba(0,0,0,0.45)`

### Light Theme
- Titlebar / Tab strip / Status bar (Mica base): `#f3f3f3`
- Active Tab & Command Bar surface: `#f9f9f9`
- Editor background: `#f9f9f9` (or `#ffffff`)
- Editor text: `#1a1a1a`
- Secondary text: `#5d5d5d`, disabled `#a0a0a0`
- Separator lines: `#e5e5e5`
- Menu / Flyout / Card surface: `#fbfcfc`, border `#dddddd`
- Text input background: `#ffffff`, focus bottom accent line: `#0067c0`
- Accent button fill: `#0067c0` (text `#ffffff`), hover `#1975c5`
- Secondary button fill: `#fbfbfb`, border `#e0e0e0`
- ContentDialog top: `#ffffff`, footer: `#f3f3f3`, smoke backdrop: `rgba(0,0,0,0.32)`

## 3. Menus, Dialogs & Views
- **Arquivo**: `Nova guia (Ctrl+N)`, `Nova janela (Ctrl+Shift+N)`, `Nova guia Markdown`, `Abrir (Ctrl+O)`, `Recentes >`, `Salvar (Ctrl+S)`, `Salvar como (Ctrl+Shift+S)`, `Salvar tudo (Ctrl+Alt+S)`, `---`, `Configurar página`, `Imprimir (Ctrl+P)`, `---`, `Fechar guia (Ctrl+W)`, `Fechar janela (Ctrl+Shift+W)`, `Sair`.
- **Editar**: `Desfazer (Ctrl+Z)`, `---`, `Recortar (Ctrl+X)`, `Copiar (Ctrl+C)`, `Colar (Ctrl+V)`, `Excluir (Del)`, `---`, `Limpar formatação`, `---`, `Pesquisar (Ctrl+E)`, `Localizar (Ctrl+F)`, `Localizar próximo (F3)`, `Localizar anterior (Shift+F3)`, `Substituir (Ctrl+H)`, `Vá para (Ctrl+G)`, `---`, `Selecionar tudo (Ctrl+A)`, `Data/Hora (F5)`, `---`, `Fonte`.
- **Exibir**: `Ampliar >` (`Aplicar zoom Ctrl++`, `Reduzir Ctrl+-`, `Restaurar o zoom padrão Ctrl+0`), `Barra de status` (check), `Quebra automática de linha` (check), `Markdown >` (`AA Formatado`, `M↓ Sintaxe`).
- **Context Menu (Editor)**: Top icon row (`Recortar`, `Copiar`, `Colar`, `Selecionar tudo`, `Excluir`), `Desfazer`, `Inserir tabela`, `Pesquisar`, `Ortografia`, etc.
- **Context Menu (Tab)**: `Nova guia (Ctrl+N)`, `Fechar guia (Ctrl+W)`, `Fechar outras guias`, `Fechar guias à direita`.
- **Find & Replace Bar**: Centered floating card (`width ~ 694 px`, top offset `12 px`), chevron toggle (`^`/`v`) for Replace row, Find entry + Search icon, Next (`↓`), Prev (`↑`), Options gear (`Diferenciar maiúsculas de minúsculas`, `Continuar automaticamente`), Close (`×`). Replace row adds Replace entry + `Substituir` + `Substituir tudo`. Live match highlighting and match navigation!
- **Dialogs** (all styled as WinUI ContentDialog with smoke overlay, except Configurar página):
  - `Deseja salvar as alterações em <nome>?` (`Salvar`, `Não salvar`, `Cancelar`)
  - `Ir para linha` (`Número de linha` entry with clear `×`, `Vá para`, `Cancelar`)
  - `Link` (`Exibir texto`, `Endereço`, `Inserção`, `Cancelar`)
  - `Inserir tabela` (`Número de colunas`, `Número de linhas`, `Inserção`, `Cancelar`)
  - `Configurar página` (`Papel: Tamanho/Origem`, `Orientação: Retrato/Paisagem`, `Margens`, `Cabeçalho`, `Rodapé`, live `Visualização` preview)
- **In-window Settings Page (`Configurações`)**:
  - Header changes to `← Bloco de notas` (tabs/menubar hidden while in Settings).
  - Left column: `Aparência` (`Tema do aplicativo`: Claro / Escuro / Usar a configuração do sistema), `Formatação de Texto` (`Fonte`: Família, Estilo, Tamanho, live preview; `Quebra automática de linha` toggle; `Formatando` toggle), `Abrindo o Bloco de notas` (`Abrir arquivos`: nova guia / nova janela; `Quando o Bloco de Notas é iniciado`: continuar sessão anterior / abrir nova janela; `Arquivos Recentes` toggle).
  - Right column: `Sobre este aplicativo` (version, license/credits summary, `Ajuda`).

## 4. Measured Animation Timings (from ~22–25 fps VM recordings)
- **Find bar open**: **167 ms** ease-out (`cubic-bezier(0, 0, 0, 1)`), scale `0.90 → 1.00` + opacity `0.0 → 1.0`.
- **Find ↔ Replace expand**: **120 ms** ease-out height + row fade-in + chevron rotation.
- **Menu flyout reveal**: **150 ms** ease-out vertical clip/slide reveal from top + opacity fade.
- **Settings page drill-in / back**: **200 ms** (`60 ms` content fade-out + `140 ms` slide-up `16 px → 0` + fade-in).
- **Tab close**: **110 ms** ease-out tab width collapse `w → 0` while remaining tabs slide smoothly.
- **Scrollbar hover**: **170 ms** ease-out width & track opacity transition (`2 px → 12 px` with stepper arrows).
- **ContentDialog open/close**: **150 ms** ease-out scale `1.04 → 1.00` + smoke dim fade.
- **Toggle switch & hover transitions**: **120 ms** ease-out thumb slide & background blend.
