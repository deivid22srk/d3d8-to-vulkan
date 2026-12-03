# d3d8-to-vulkan

**Ferramenta de conversão completa Direct3D 8 → Vulkan, de ponta a ponta.**
Baseada no [d8vk](https://github.com/AlpyneDreams/d8vk) (d3d8 para DXVK) e no
[DXVK](https://github.com/doitsujin/dxvk) upstream, que incorporou o D3D8 na
versão 2.4.

> ### English summary
> This project provides an end-to-end Direct3D 8 → Vulkan conversion tool:
> a runtime translation layer (`d3d8.dll` built from DXVK 3.2.0 / d8vk 2.3.1,
> compiled unmodified) plus an offline CLI (`d8conv`) that analyzes a game,
> installs the layer, extracts and converts D3D8 shaders (SM1 bytecode) to
> **validated SPIR-V** using the *same* `dxbc-spirv` library the runtime uses,
> and generates a full `vkdata/` bundle (descriptor/pipeline layouts, pipeline
> state, samplers, D3DFMT→VkFormat maps, DXVK pipeline cache and a report).
> Validated end-to-end on Debian 13 with Wine 11.23 (wow64) + Mesa lavapipe
> (software Vulkan 1.4) + Khronos validation layers. See `docs/` (Portuguese)
> and `PROGRESS.md` for the honest state of things.

## O que este projeto entrega

| Componente | Descrição | Status |
|---|---|---|
| **Camada runtime** | `d3d8.dll`/`d3d9.dll`/`dxgi.dll` do DXVK 3.2.0 e d8vk 2.3.1 compilados **sem alterações** para x86 e x64 | compilado e validado em runtime |
| **`d8spv`** | Conversor nativo SM1 → SPIR-V usando a mesma biblioteca do runtime (`dxbc-spirv`/sm3) | funcionando, SPIR-V validado por `spirv-val` |
| **`d8conv` (CLI)** | `analyze`, `install`, `shaders`, `capture`, `warmup`, `validate`, `all` | funcionando |
| **`vkdata/`** | SPIR-V + manifest, descriptor/pipeline layouts, pipelines, samplers, formats, cache DXVK, report | funcionando |
| **Evidência** | Triângulo D3D8 (função fixa) renderizado via Vulkan sob Wine+lavapipe com 0 erros de validation | `docs/evidence/` |

## Uso rápido

```bash
# 1. analisar o jogo
d8conv analyze /caminho/do/jogo

# 2. instalar a camada (copia d3d8.dll/d3d9.dll/dxgi.dll + dxvk.conf)
d8conv install /caminho/do/jogo

# 3. extrair e converter shaders para SPIR-V validado
d8conv shaders /caminho/do/jogo -o vkdata

# 4. rodar com logging DXVK e coletar cache de pipelines
d8conv capture /caminho/do/jogo/Game.exe --workdir /caminho/do/jogo

# 5. aquecer caches de pipeline
d8conv warmup /caminho/do/jogo/Game.exe --workdir /caminho/do/jogo

# 6. validar com VK_LAYER_KHRONOS_validation
d8conv validate /caminho/do/jogo/Game.exe --workdir /caminho/do/jogo

# ou tudo de uma vez:
d8conv all /caminho/do/jogo -o vkdata
```

Instalação da CLI: `pip install ./cli` (fornece o comando `d8conv`).
O binário nativo `d8spv` é compilado com `meson setup build && ninja -C build`
dentro de `native/` (ver `docs/BUILD.md`).

## Requisitos

- Python 3.9+ com `pefile` (CLI)
- Compilar: `meson`, `ninja`, `mingw-w64` (GCC ou llvm-mingw), `glslang`
- Runtime: GPU com Vulkan 1.3+ ou Mesa lavapipe; Wine 9+ (wow64) no Linux
- O jogo é baixado/analisado localmente; **nenhum arquivo do jogo é
  distribuído** neste repositório

## Evidência de execução

![triângulo D3D8 via Vulkan](docs/evidence/triangle_ffp_dxvk_lavapipe.bmp)

App de teste D3D8 (`tests/testapp/`) rodando sob **Wine 11.23 wow64** +
**d3d8.dll do DXVK 3.2.0** + **Mesa lavapipe (Vulkan 1.4.305, LLVM 19.1.7)** +
`VK_LAYER_KHRONOS_validation`: triângulo RGB com função fixa renderizado,
readback do backbuffer gravado em BMP, **0 erros de validation**.
Mesmo resultado com a `d3d8.dll` do d8vk 2.3.1
(`docs/evidence/triangle_ffp_d8vk_lavapipe.bmp`).

## Documentação

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — como funciona (camada, CLI, fluxo de dados)
- [docs/USAGE.md](docs/USAGE.md) — todos os comandos com exemplos
- [docs/BUILD.md](docs/BUILD.md) — como compilar (Linux e Windows, 32/64 bits)
- [docs/D3D8_COVERAGE.md](docs/D3D8_COVERAGE.md) — cobertura da API D3D8
- [docs/VULKAN_DATA.md](docs/VULKAN_DATA.md) — formato dos arquivos gerados em `vkdata/`
- [docs/GAME_ANALYSIS.md](docs/GAME_ANALYSIS.md) — análise do jogo de teste (Madagascar, 2007)
- [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md) — o que foi testado e resultados
- [docs/LIMITATIONS.md](docs/LIMITATIONS.md) — limitações conhecidas (leia!)
- [PROGRESS.md](PROGRESS.md) — log de desenvolvimento honesto
- [CHANGELOG.md](CHANGELOG.md), [LICENSE](LICENSE), [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)

## Licença

zlib/libpng — igual ao DXVK e d8vk. Veja [LICENSE](LICENSE) e
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) para os créditos completos.
