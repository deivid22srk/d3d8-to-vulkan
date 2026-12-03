# PROGRESS.md — Log de desenvolvimento

Projeto: **d3d8-to-vulkan** — ferramenta de conversão D3D8 → Vulkan de ponta a ponta.
Registro honesto do que foi feito, decisões tomadas e problemas encontrados.

---

## 2026-12-03 — Ambiente e toolchain (Marco 1)

### Reconhecimento do ambiente
- Debian 13 (trixie), x86_64, 2 núcleos, 4,1 GB RAM, ~8 GB disco livre.
- **Sem acesso root** (sudo exige senha indisponível) → todas as dependências instaladas em espaço de usuário.
- Detectado venv Python (`/home/z/.venv`).

### Download e extração do jogo (Passo 1)
- Link buzzheavier fornecido pelo usuário funcionou com `curl -L` (HTTP 200, `application/x-7z-compressed`, 240.626.027 bytes).
- Arquivo: **`Madagascar_Win_Files_EN.7z`** (jogo Madagascar PC, Activision/Toys for Bob, 2007).
- Extraído com 7zip (pacote Debian extraído via `dpkg -x` em `/tmp/pkgtools`) para `./game/` — 552 MB, 99 arquivos.
- O jogo e sua análise estão registrados em `docs/GAME_ANALYSIS.md`.

### Toolchain instalada (sem root)
| Ferramenta | Fonte | Versão |
|---|---|---|
| meson / ninja / pefile / pytest | pip (venv) | 1.12.1 / 1.13.2 |
| llvm-mingw (host) | release GitHub mstorsjo | 20261202 (ucrt, ubuntu-22.04) |
| llvm-mingw (para d8vk) | release GitHub mstorsjo | 20240726 (ucrt, ubuntu-20.04) |
| glslang + SPIR-V tools | pacotes Debian `glslang-tools`, `spirv-tools` extraídos com `dpkg -x` | glslang 15.2.0, spirv-tools 2025.1 |
| Vulkan validation layers | pacote Debian `vulkan-validationlayers` extraído | 1.4.309 |
| lavapipe (Vulkan por software) | pacote Debian `mesa-vulkan-drivers` extraído + `libdrm2` | Mesa 25.0.7 |
| Wine | build pré-compilado Kron4ek | 11.23 amd64 **wow64** |
| Vulkan-Headers / SPIRV-Headers | clones KhronosGroup | 1.4.x |

### Clones (verificação de estado — Passo 0)
- **DXVK master**: `doitsujin/dxvk` commit `736e80be` (02/12/2026), versão **3.2.0**, licença zlib/libpng.
  - D3D8 é módulo oficial upstream (`src/d3d8`). Compilador de shaders SM1–3 migrou para o submódulo **`doitsujin/dxbc-spirv`** (contém `sm3/` — parser DXSO/SM1-3 e geração de SPIR-V).
  - Submódulos clonados manualmente (clone `--depth 1` não traz submódulos): `dxbc-spirv`, `libdisplay-info` (fork doitsujin, branch dxvk), `SPIRV-Headers`, `mingw-directx-headers`, `Vulkan-Headers` (vendido em `include/vulkan`).
- **d8vk**: `AlpyneDreams/d8vk`, último commit `559a32c0` (09/07/2024), versão **v2.3.1**, licença zlib/libpng. Repositório **arquivado** — D3D8 foi incorporado ao DXVK upstream na 2.4.
  - Submódulos vendidos manualmente; `libdisplay-info` clonado no commit exato fixado pelo d8vk (`275e6459`, branch `windows` do JoshuaAshton/libdisplay-info).

### Compilação — DXVK 3.2.0 (sem alterações)
- `meson setup --cross-file build-win64.txt` + `ninja`: **SUCESSO** (241 alvos) — `d3d8.dll`, `d3d9.dll`, `dxgi.dll` x64 gerados.
- x86 (build-win32.txt): **SUCESSO** (329 alvos).
- Problema resolvido: submódulo `submodules/spirv_headers` do dxbc-spirv não vem no clone shallow → clonado manualmente.

### Compilação — d8vk 2.3.1 (sem alterações de código)
- Problema 1: libdisplay-info original exigia `hwdata` (`/usr/share/hwdata/pnp.ids`, sem root não existe). Resolvido clonando o **commit exato fixado pelo d8vk** (branch `windows`, que dispensa hwdata).
- Problema 2: llvm-mingw 2026 (libc++ nova) falha em `src/util/config/config.cpp:1469` — `std::transform` sem `<algorithm>` (include transitivo removido em libc++ recente). **Decisão**: em vez de alterar código do d8vk, baixado llvm-mingw **20240726** (toolchain contemporânea ao d8vk 2.3.1, julho/2024) → **compila sem nenhum patch**.
- x64: **SUCESSO** (302 alvos); x86: **SUCESSO** (302 alvos).

### Artefatos
- `artifacts/dxvk-3.2.0/{x86,x64}/` e `artifacts/d8vk-2.3.1/{x86,x64}/` com `d3d8.dll`, `d3d9.dll`, `dxgi.dll`.
- Binários publicados apenas como Release assets do GitHub (não no código-fonte).

---

## 2026-12-03 — App de teste D3D8 e execução sobre Vulkan (Marco 2)

- App de teste próprio (`tests/testapp/`): C++ Win32 + D3D8, compila com llvm-mingw para x86 e x64.
  - Enumera adaptadores, cria device, renderiza triângulo com função fixa (FVF XYZRHW+DIFFUSE), faz readback do backbuffer e grava BMP; modo shader (vs_1_1/ps_1_4) e modo textura também.
- Execução sob Wine 11.23 wow64 + d3d8.dll do DXVK/d8vk + lavapipe + validation layers: **resultado registrado em docs/COMPATIBILITY.md**.

---

## 2026-12-03 — CLI offline e vkdata (Marcos 6/7)

- CLI em Python (`cli/`) + conversor nativo C++ `d8spv` ligado à mesma biblioteca do DXVK (`dxbc-spirv`) para gerar SPIR-V idêntico ao do runtime.
- Subcomandos: `analyze`, `install`, `shaders`, `capture`, `warmup`, `validate`, `all`.
- Detalhes e limitações: `docs/VULKAN_DATA.md`, `docs/LIMITATIONS.md`, `docs/USAGE.md`.
