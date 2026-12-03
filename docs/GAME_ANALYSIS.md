# Análise do jogo (GAME_ANALYSIS)

## Jogo obtido

- **Link fornecido pelo usuário** (buzzheavier.com): baixado com
  `curl -L` — HTTP 200, `application/x-7z-compressed`,
  240.626.027 bytes, `content-disposition` → **`Madagascar_Win_Files_EN.7z`**.
- Extraído com 7-Zip (pacote Debian extraído sem root) para `./game/`:
  **552 MB, 99 arquivos**.
- Nenhum arquivo do jogo é versionado no repositório (`.gitignore`).

## Identificação

| Campo | Valor |
|---|---|
| Jogo | **Madagascar** (PC, 2007) — Activision Value / Toys for Bob |
| Executável principal | `Game Files/Game/Game.exe` |
| Arquitetura | **x86 (PE32)** |
| Launcher | `Game Files/Launcher.exe` (x86, sem D3D8) |
| Engine | própria da Toys for Bob com **Bink Video** (`binkw32.dll`) e assets em **streams RenderWare** (`.rws`) |
| API gráfica | **Direct3D 8** — importa `d3d8.dll` **e** resolve `Direct3DCreate8` dinamicamente (`GetProcAddress` detectado no binário) |
| Áudio | DirectSound (arquivos `.rws` de música/voz, `dsstdfx.bin`) |

## Imports relevantes do `Game.exe`

- `d3d8.dll` → uso direto da API D3D8 (confirmado por `d8conv analyze`)
- `Direct3DCreate8` presente no binário (criação dinâmica)
- `binkw32.dll` → cutscenes Bink
- Kernel/User/GDI/OLE etc. padrão

**Implicação para instalação**: como o jogo usa `Direct3DCreate8` (possivelmente
via `LoadLibrary("d3d8.dll")`), o `d3d8.dll` substituto deve ficar na **pasta
local do executável** (`Game/`) — que é exatamente onde o `d8conv install` o
coloca. No Wine, aplicar `WINEDLLOVERRIDES='d3d8,d3d9,dxgi=n,b'`.

## Shaders detectados

Varredura com heurística SM1 (vs_1_0/1_1, ps_1_0..1_4) — `d8conv analyze`:

| Origem | Offset | Tipo | Versão | Resultado da conversão |
|---|---|---|---|---|
| `Game/Game.exe` | 2139904 | pixel | 1.0 | ✅ SPIR-V válido |
| `Game/Game.exe` | 2140000 | pixel | 1.0 | ✅ SPIR-V válido |
| `Game/Game.exe` | 2140080 | pixel | 1.0 | ✅ SPIR-V válido |
| `Game/Game.exe` | 2140144 | pixel | 1.0 | ✅ SPIR-V válido |
| `Game/Game.exe` | 2140280 | pixel | 1.0 | ✅ SPIR-V válido |
| `Game/Game.exe` | 2140456 | pixel | 1.0 | ✅ SPIR-V válido |
| `Game/Levels/mutiny.stream` | 5305500 | pixel | 1.1 | ❌ falso positivo (dados comprimidos) |
| `Game/Levels/shuffle.stream` | 3634584 | "vertex 1.4" | — | ❌ falso positivo (vs_1_4 não existe) |
| `Launcher.exe` | 712960 / 713080 | pixel | 1.0 | ❌ falsos positivos |

**6 shaders reais do Game.exe convertidos e validados** (`spirv-val`). A
sequência de 6 `ps_1.0` em offsets próximos (2140000..2140456) tem o padrão de
uma tabela de shaders do jogo. O jogo é predominantemente **função fixa**
(típico de 2007); os ps_1.0 são usados em efeitos pontuais.

## Texturas e assets

- 31 imagens/texturas catalogadas: PNGs de UI (`Game/Data/Images`,
  `Game/Data/Fonts`) — o resto dos assets vive nos `.rws`/`.stream`
  (streams RenderWare comprimidos, fora do escopo do scanner).
- 31 módulos de áudio `.rws` (música/voz por nível).
- Formatos esperados em runtime (DXVK): A8R8G8B8/X8R8G8B8, DXT1/3/5,
  paletizados P8 nos assets antigos — todos suportados pela camada
  (ver `docs/D3D8_COVERAGE.md#formatos`).

## Modos de vídeo / apresentação

- Jogo de 2007 em tela cheia 4:3/16:9 com fallback para janela (opções do
  launcher); `Direct3DCreate8` + device HAL em 32bpp. A DXVK emula todos os
  modos via DXGI. O app de teste validou o caminho `Present` + swapchain
  Vulkan (`D3DSWAPEFFECT_COPY`, janela).
- Resolução nativa do jogo: 640×480/800×600 típicos; sem limitação conhecida
  na camada.

## Rodando o jogo

```bash
# 1. fluxo completo de conversão (gera vkdata/ com os 6 SPIR-V validados)
d8conv all "Game Files" -o vkdata

# 2. rodar (Linux/Wine — precisa de wine com suporte a 32-bit, ex.: wow64)
WINEDLLOVERRIDES='d3d8,d3d9,dxgi=n,b' wine "Game Files/Game/Game.exe"
```

> **Estado deste sandbox**: o Wine wow64 pré-compilado disponível não consegue
> criar processos 32-bit neste ambiente de sandbox (deadlock no bootstrap de
> prefixo — ver `docs/LIMITATIONS.md`). A instalação da camada foi executada
> e validada estaticamente; a execução do jogo em si deve ser feita em uma
> máquina com Wine 32-bit completo (Windows não precisa de nada disso — basta
> a `d3d8.dll` local) ou em Wine distro com multiarch i386.
