# Arquitetura

## Visão geral

A solução é **híbrida** (necessária porque um executável compilado não pode
ser "recompilado" para Vulkan sem o código-fonte):

1. **Camada de tradução em runtime** — um `d3d8.dll` substituto que implementa
   toda a API D3D8 e traduz para Vulkan, frame a frame. É o DXVK (módulo
   `d3d8`) / d8vk **compilados sem alterações**.
2. **Ferramenta offline (`d8conv` + `d8spv`)** — analisa o jogo, instala a
   camada, extrai e converte tudo o que é convertido antes da execução
   (shaders, layouts, formatos) e gera os dados em `vkdata/`.

```mermaid
flowchart LR
    subgraph offline["Ferramenta offline (d8conv)"]
        A[analyze\nPE/imports/shaders/texturas] --> B[install\ncopia DLLs + dxvk.conf]
        A --> C[shaders\nextrai bytecode SM1]
        C --> D[d8spv\nSM1 -> IR -> SPIR-V]
        D --> E[spirv-val\nvalidação]
        E --> F[vkdata/\nspv+layouts+pipelines+report]
        B --> G[capture / warmup\nlogs DXVK + .dxvk-cache]
        G --> F
        B --> H[validate\nVK_LAYER_KHRONOS_validation]
        H --> F
    end
    F -.pré-aquece.-> R
```

## Camada de tradução (runtime)

O DXVK 3.2.0 contém o módulo `d3d8` oficial (herdado do d8vk, que foi
arquivado após a incorporação upstream na 2.4). Fluxo por frame:

```mermaid
flowchart TD
    subgraph jogo["Processo do jogo (x86)"]
        J[Game.exe\nDirect3DCreate8] --> D8[d3d8.dll DXVK\nIDirect3D8/Device8]
        D8 --> T8[TranslateVertexShader8\ndcl + DEF + fixup RSQ/EXP]
        D8 --> T9[render states / FFP\n-> estado D3D9 interno]
        T8 --> D9[d3d9.dll DXVK\nD3D9DeviceEx]
        T9 --> D9
    end
    subgraph dxspv["dxbc-spirv (sm3)"]
        D9 --> P[sm3::Converter\nbytecode DXSO -> IR]
        P --> L[legalizeIr\n~25 passes de lowering]
        L --> S[SpirvBuilder\nIR -> SPIR-V]
    end
    S --> V[Driver Vulkan\nRADV / NVK / lavapipe...]
```

- **Shaders programáveis**: `CreateVertexShader/CreatePixelShader` D3D8 são
  re-escritos para bytecode D3D9-style (dcls inseridos a partir da declaração
  `D3DVSD_*`, constantes `DEF` da declaração, fixup de swizzle para
  `RSQ/RCP/EXP/LOG`) e compilados **em runtime** pelo `dxbc-spirv` (módulo
  `sm3`).
- **Função fixa**: iluminação, fog, texture stage states, transformações etc.
  são emulados com shaders pré-compilados que acompanham o `d3d9.dll` do DXVK
  (variantes geradas conforme o estado, com cache).

### O que é convertido offline × traduzido em runtime

| Item | Offline (`d8conv`) | Runtime (DXVK) |
|---|---|---|
| Bytecode SM1 → SPIR-V | ✅ via `d8spv` (mesma lib do runtime) | ✅ (idem, quando o jogo cria o shader) |
| Declaração de vértice → dcls | ✅ (tradução `TranslateVertexShader8`) | ✅ |
| Layouts de descriptor/pipeline | ✅ (JSONs em `vkdata/`) | ✅ (criação real dos objetos) |
| Função fixa (ILUMINÇÃO/fog/TSS) | ❌ catálogo de combos + cache | ✅ gera variantes conforme o estado |
| `VkPipelineCache` serializado | ⚠️ apenas o `.dxvk-cache` interno coletado pelo `warmup` | ✅ |
| Texturas (formatos) | ✅ mapa D3DFMT→VkFormat | ✅ conversão/emulação real |

## CLI offline

```mermaid
flowchart TD
    M[main.py\nd8conv] --> AN[analyze.py\npefile + scanner DXSO]
    M --> IN[install.py\ncopia artifacts/{dxvk,d8vk}/{x86,x64}]
    M --> SH[shaders.py\nextrai -> d8spv -> spirv-val -> manifest]
    M --> RT[runtime.py\nwine + DXVK env + lavapipe + layers]
    M --> PI[pipelines.py\nlayouts/pipelines/samplers/formats]
    M --> RE[report.py\nreport.md]
    SH --> NA[native/d8spv\nC++/dxbc-spirv]
```

### Por que C++ para o `d8spv` e Python para a CLI?

- **C++**: o `d8spv` liga diretamente à biblioteca `dxbc-spirv` (a MESMA que o
  `d3d9.dll` do DXVK usa em runtime), garantindo SPIR-V equivalente ao gerado
  durante o jogo — em Python seria preciso reimplementar o compilador inteiro.
- **Python**: orquestração (arquivos, JSON, subprocessos, testes) é muito mais
  rápida de desenvolver e manter; `pefile` cobre a análise de PE.

## Fluxo `all` (ponta a ponta)

```mermaid
sequenceDiagram
    participant U as Usuário
    participant C as d8conv all
    participant G as Pasta do jogo
    participant W as Wine/Vulkan
    U->>C: d8conv all <jogo> -o vkdata
    C->>G: analyze (imports, shaders, texturas)
    C->>G: install (d3d8/d3d9/dxgi.dll + dxvk.conf)
    C->>C: shaders (extrai → d8spv → spirv-val → manifest)
    C->>C: layouts, pipelines, samplers, formats
    C->>W: capture (DXVK_LOG_LEVEL=debug) + warmup (.dxvk-cache)
    C->>W: validate (VK_LAYER_KHRONOS_validation)
    C->>U: vkdata/report.md
```
