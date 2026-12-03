# Dados Vulkan gerados (`vkdata/`)

O subcomando `all` (ou os subcomandos individuais) gera a árvore `vkdata/`:

```
vkdata/
├── shaders/
│   ├── <nome>.spv            SPIR-V binário (validado com spirv-val)
│   └── manifest.json         origem, tipo, versão, hashes, assinatura, status
├── raw/
│   └── <nome>.dxbc           bytecode SM1 extraído (entrada do d8spv)
├── descriptor_layouts.json   VkDescriptorSetLayout-like por shader
├── pipeline_layouts.json     VkPipelineLayout-like por shader
├── pipelines/
│   └── <nome>.json           estado gráfico completo (VkGraphicsPipelineCreateInfo-like)
├── samplers.json             samplers D3D8 padrão → VkSampler
├── formats.json              mapa D3DFMT → VkFormat (com notas de conversão)
├── analysis.json             análise completa do jogo
├── pipeline_cache.dxvk-cache cache interno da DXVK (quando o jogo roda)
├── validation.log            saída com VK_LAYER_KHRONOS_validation
├── dxvk.log                  log DXVK da captura
└── report.md                 relatório consolidado
```

## shaders/manifest.json

```json
{
  "version": 1,
  "generator": "d8conv/d8spv (dxbc-spirv sm3)",
  "shaders": [
    {
      "name": "Game_Game.exe_2139904_pixel_10",
      "source": {"file": "Game/Game.exe", "offset": 2139904, "token": "0xFFFF0100"},
      "type": "pixel",
      "version": "1.0",
      "tokens": 44,
      "sha256": "…",
      "file": "vkdata/shaders/Game_Game.exe_2139904_pixel_10.spv",
      "bytes": 3388,
      "validation": "valido",
      "status": "convertido"
    }
  ]
}
```

- `source.file` + `source.offset`: origem exata do bytecode no jogo.
- `sha256`: hash do SPIR-V gerado (integridade).
- `validation`: resultado do `spirv-val` (`valido`/`invalido`/`nao_validado`).
- Vertex shaders D3D8 sem `dcl` recebem a tradução com declaração genérica;
  a assinatura de entrada resultante fica no `descriptor_layouts.json`
  correspondente.

## descriptor_layouts.json

Um layout por shader encontrado. Para SM1, o modelo de recursos do
DXVK/dxbc-spirv mapeia:

- **CBV** — registradores de constantes `cN` (após o lowering dos built-ins
  legacy, o `d8spv` adiciona até 9 blocos legacy: ConstFloat/Int/Bool,
  AlphaTest, Fog, ClipPlanes, PointArgs, SamplerState, TextureStage — mesma
  receita do tool oficial `dxbc_compiler`).
- **SRV** — texturas `tN` (sm3: `tex`/`texld` usam o registrador de textura).
- **Samplers** — implícitos por textura (modelo D3D9).

```json
{
  "dsl_fragment_game_game.exe_2139904_pixel_10": {
    "source_shader": "Game_Game.exe_2139904_pixel_10",
    "stage": "VK_SHADER_STAGE_FRAGMENT_BIT",
    "bindings": [{"binding": 0, "descriptor_type": "VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER"}],
    "hash": "…"
  }
}
```

## pipeline_layouts.json

`set_layouts` (referência ao descriptor layout) + `push_constant_ranges`
(vazio para SM1) — um pipeline layout por descriptor layout.

## pipelines/*.json

Estado gráfico completo derivado dos render states D3D8 (defaults + combos
observados):

| Campo | Conteúdo |
|---|---|
| `vertex_input` | bindings + attributes (stride/offset/formato) derivados da declaração D3D8 |
| `topology`, `fill_mode`, `cull_mode`, `front_face` | rasterização (D3DRS_FILLMODE/CULLMODE) |
| `blend_enable`, fatores e op | D3DRS_ALPHABLENDENABLE/SRCBLEND/DESTBLEND/BLENDOP |
| `depth_test/write/compare`, `stencil_test` | D3DRS_ZENABLE/ZWRITEENABLE/ZFUNC/STENCILENABLE |
| `color_format`, `depth_format` | backbuffer/depth (D3DFMT→VkFormat) |
| `sample_count`, `dynamic_states` | MSAA e estados dinâmicos (viewport/scissor/blend constants etc.) |
| `hash` | SHA-1 do estado |

Pipelines gerados por padrão: `ffp_default`, `ffp_alpha_blend`,
`ffp_depth`, `ffp_depth_alpha` (extensível; no runtime o DXVK cria pipelines
reais conforme o estado observado frame a frame).

## samplers.json

8 samplers (um por estágio de textura D3D8) com os defaults do D3D8
(`D3DSAMP_ADDRESSU/V/W = WRAP`, `MIN/MAGFILTER = LINEAR`,
`MIPMAPMODE = LINEAR`, `MIPLODBIAS = 0`, border color preto).

## formats.json

Tabela `D3DFMT_*` → `VkFormat` com `bytes_per_block`, dimensões de bloco
(BC1/BC2/BC3: 4×4) e **nota de conversão** para os formatos sem equivalente
nativo (P8 → `R8_UINT` + paleta em shader; YUY2/UYVY → conversão por software;
R8G8B8 → X8R8G8B8 em locks; etc.).

## pipeline_cache.dxvk-cache

O `VkPipelineCache` real só pode ser criado/serializado por um device Vulkan.
O pré-aquecimento **offline** captura o cache de pipelines interno da DXVK
(formato `.dxvk-cache` versionado pela DXVK), que é o mecanismo usado em
produção (Proton) para pré-compilar pipelines: reproduzir as sessões com
`warmup` regenera esse arquivo; a DXVK o lê no próximo boot do jogo.

## report.md

Resumo consolidado: tabela de executáveis, shaders (convertidos/falhas),
layouts/pipelines gerados, avisos da tradução, resultado do capture/warmup/
validate e a divisão clara entre o que é offline × runtime.
