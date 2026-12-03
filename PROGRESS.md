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

## 2026-12-03 — App de teste D3D8 e execução sobre Vulkan (Marco 2/3)

- App de teste próprio (`tests/testapp/`): C++ Win32 + D3D8, compila com
  llvm-mingw para x86 e x64 (sem linkar d3d8: LoadLibraryA/GetProcAddress).
  - Enumera adaptadores, cria device, renderiza triângulo com função fixa
    (FVF XYZRHW+DIFFUSE, culling off), faz readback do backbuffer
    (`CopyRects` + `LockRect`) e grava frame.bmp.
- **Executado com sucesso sob**: Wine 11.23 wow64 (64-bit) +
  d3d8.dll/d3d9.dll/dxgi.dll do **DXVK 3.2.0 x64** + **lavapipe**
  (Mesa 25.0.7, Vulkan 1.4.305, LLVM 19.1.7) via `VK_DRIVER_FILES`.
  - Logs: IDirect3D8/Device8 criados, swapchain Vulkan
    (`VK_FORMAT_B8G8R8A8_UNORM`), Present OK, pixel central correto.
  - Evidência visual: `docs/evidence/triangle_ffp_dxvk_lavapipe.bmp`.
- **Mesmo app validado com d8vk 2.3.1** (`docs/evidence/triangle_ffp_d8vk_lavapipe.bmp`).
- Aprendizados: o DXVK reporta "AMD Radeon RX 6700 XT" fake no
  `GetAdapterIdentifier` quando o device real é software ("D3D9: Hiding
  actual GPU"); o DXVK 3.x usa o submódulo `dxbc-spirv` (sm3) como
  compilador de shaders em runtime.
- **Wine 32-bit no sandbox**: o build wow64 pré-compilado não consegue criar
  processos 32-bit aqui (wineboot --init bloqueia no `rundll32` do wine.inf;
  processos ficam em pipe_read sob seccomp). Reproduzido com dois builds
  (base + staging). Execução do jogo x86 impossível NESTE ambiente;
  documentado em docs/LIMITATIONS.md.

---

## 2026-12-03 — CLI offline, d8spv e vkdata (Marcos 6/7)

- **d8spv** (C++17/meson, host): liga à biblioteca `dxbc-spirv` (a MESMA do
  runtime): `sm3::Converter` → `legalizeIr` → `LowerIoPass`
  (`lowerLegacyBuiltInToCbv` para os 9 built-ins legacy — receita do tool
  oficial `tools/dxbc_compiler.cpp`) → `SpirvBuilder` → `.spv`.
- Bugs corrigidos na tradução D3D8→D3D9 em Python: swizzle nos bits 16-23
  (não 24-31); campo alto do tipo de registrador é `(type >> 3)` nos bits
  11-12; `D3DSIO_DEF = 81`, `D3DSIO_TEX = 66`, `D3DSIO_DCL = 31` (numeração
  D3D9); o `SpirvBuilder` exige o lowering dos built-ins legacy antes.
- **Validação**: vs_1_1 e ps_1_4 sintéticos passam no `spirv-val`; **6 shaders
  ps_1.0 reais do Game.exe (Madagascar) convertidos e validados**.
- CLI `d8conv`: 7 subcomandos; geração completa de `vkdata/` (shaders+manifest,
  descriptor/pipeline layouts, 4 pipelines, samplers, formats, cache DXVK,
  validation.log, report.md).
- 13 testes pytest passando (incl. e2e do `all` na fixture sintética com PE
  x86 real compilado pelo llvm-mingw).
- Validation layers comprovadamente ativos: chamada propositalmente inválida
  dispara `VUID-VkInstanceCreateInfo-sType-sType`; renderização do testapp
  sob layers: **0 erros**.
- `d8conv all` executado no jogo real (Madagascar): camada instalada na pasta
  do jogo, `vkdata/` gerado, 6 SPIR-V válidos, falsos positivos registrados
  honestamente no relatório.

---

## 2026-12-03 — Publicação

- Repositório: **https://github.com/deivid22srk/d3d8-to-vulkan** (branch `main`,
  tópicos: vulkan, direct3d8, d3d8, dxvk, d8vk, translation-layer).
- Release **v0.1.0** publicada com os 4 pacotes de DLLs compiladas
  (dxvk-3.2.0 x86/x64, d8vk-2.3.1 x86/x64) como assets.
- Auditoria de segurança: nenhum token/credencial no histórico; nenhum arquivo
  do jogo versionado (somente a fixture sintética de teste); remote limpo.
