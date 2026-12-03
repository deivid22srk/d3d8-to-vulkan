# CHANGELOG

## [0.1.0] — 2026-12-03

Primeira versão. Conversão D3D8 → Vulkan de ponta a ponta.

### Adicionado
- **Camada runtime**: DXVK 3.2.0 e d8vk 2.3.1 compilados **sem alterações**
  para x86 e x64 (`artifacts/`, distribuídos como Release assets).
- **CLI `d8conv`** (Python) com subcomandos `analyze`, `install`, `shaders`,
  `capture`, `warmup`, `validate` e `all`.
- **Conversor nativo `d8spv`** (C++/meson) usando a biblioteca `dxbc-spirv`
  do próprio DXVK: SM1 (vs_1_0/1_1, ps_1_0..1_4) → SPIR-V com legalização
  completa e lowering dos built-ins legacy (receita do `dxbc_compiler`).
- **Tradução offline D3D8→D3D9 de vertex shaders** (port de
  `TranslateVertexShader8`): parse de declarações `D3DVSD_*`, emissão de
  `dcl`/`DEF`, fixup de swizzle para RSQ/RCP/EXP/LOG/EXPP/LOGP.
- **Geração de `vkdata/`**: SPIR-V validado (`spirv-val`) + manifest,
  descriptor/pipeline layouts, pipelines (4 combos), samplers, tabela
  D3DFMT→VkFormat, cache DXVK do warmup e `report.md`.
- **App de teste D3D8** (`tests/testapp`) com readback de backbuffer;
  evidência visual de renderização sobre Vulkan.
- **Fixture sintética** de mini-jogo D3D8 (PE x86 com import de d3d8.dll,
  shaders dedicados e embutidos, DDS DXT1) para testes.
- 13 testes pytest (unitários + e2e).
- Documentação completa (9 docs + PROGRESS.md).

### Validado
- Triângulo D3D8 função fixa renderizado via Vulkan sob Wine 11.23 wow64 +
  DXVK 3.2.0/d8vk 2.3.1 + lavapipe + validation layers (0 erros VUID).
- 6 shaders reais do jogo Madagascar (2007) convertidos e validados offline.

### Limitações (ver docs/LIMITATIONS.md)
- Execução do jogo x86 no sandbox bloqueada por limitação do Wine wow64
  pré-compilado disponível (bootstrap de prefixo); camada validada com app de
  teste nas mesmas condições.
- Pipelines offline derivados de defaults; aquecimento real via `.dxvk-cache`.
