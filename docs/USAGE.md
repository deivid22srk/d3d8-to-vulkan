# Uso da CLI (`d8conv`)

Instalação:

```bash
pip install ./cli        # instala o comando `d8conv`
# ou rodar direto do código:
PYTHONPATH=cli python3 -m d8conv --help
```

O binário nativo `d8spv` precisa estar compilado (`native/build/d8spv`) ou no
`PATH` — a CLI procura automaticamente em `../native/build/d8spv`. O
`spirv-val` precisa estar disponível (pacote `spirv-tools`).

---

## `analyze` — análise estática

```bash
d8conv analyze "/pasta/do/jogo" -o analysis.json
```

- Detecta executáveis PE (x86/x64), imports (`d3d8.dll`, `d3d8thk.dll`...),
  uso de `Direct3DCreate8` (estático ou via `GetProcAddress`).
- Varre todos os arquivos por **streams de bytecode D3D8** (vs_1_0/1_1,
  ps_1_0..1_4) — em arquivos dedicados (`.vsh/.psh/.vso/.pso`) ou embutidos.
- Inventaria texturas (DDS com FourCC, PNG etc.) e sugere a engine.
- Saída: JSON completo (e imprime no stdout).

Saída típica (jogo Madagascar):

```json
{
  "main_exe": ".../Game/Game.exe",
  "engine": "engine própria com Bink Video (streams RenderWare)",
  "executables": [{"path": ".../Game.exe", "arch": "x86",
                   "d3d8_api": true, "direct3d_create8": true}],
  "shaders_found": [{"file": "Game/Game.exe", "offset": 2139904,
                     "type": "pixel", "version": "1.0"}]
}
```

## `install` — instalação da camada

```bash
d8conv install "/pasta/do/jogo" --engine dxvk     # ou d8vk
```

- Detecta a arquitetura do exe principal (x86/x64).
- Copia `d3d8.dll`, `d3d9.dll`, `dxgi.dll` de `artifacts/<engine>/<arch>/`
  para a pasta do executável.
- Grava um `dxvk.conf` com opções recomendadas para D3D8.
- No **Windows**, a `d3d8.dll` na pasta local já tem precedência; no **Wine**,
  use `WINEDLLOVERRIDES='d3d8,d3d9,dxgi=n,b'`.

## `shaders` — extração e conversão para SPIR-V

```bash
d8conv shaders "/pasta/do/jogo" -o vkdata [--swvp]
```

- Extrai cada stream de shader para `vkdata/raw/*.dxbc`.
- **Vertex shaders D3D8 sem `dcl`** recebem a tradução D3D8→D3D9
  (equivalente ao que o runtime faz) com uma declaração genérica padrão
  (posição/normal/diffuse/texcoord0-3), registrada no manifest.
- Converte com `d8spv` (legalização + lowering de built-ins legacy) e valida
  cada `.spv` com `spirv-val`.
- Grava `vkdata/shaders/*.spv` + `vkdata/shaders/manifest.json` (origem, hash,
  status, log de validação).

## `capture` — execução com logging

```bash
d8conv capture "/pasta/do/jogo/Game.exe" --workdir "/pasta/do/jogo" \
    [--wine ...] [--wine-prefix ...] [--lavapipe-icd ...] [--timeout 30] -o vkdata
```

- Roda o jogo sob Wine com `DXVK_LOG_LEVEL=debug` e `DXVK_STATE_CACHE=1`.
- Coleta `vkdata/dxvk.log` e o `.dxvk-cache` produzido (cópia para
  `vkdata/pipeline_cache.dxvk-cache`).

## `warmup` — aquecimento de caches

```bash
d8conv warmup "/pasta/do/jogo/Game.exe" --workdir "/pasta/do/jogo" -o vkdata
```

- Executa o jogo por `--timeout` segundos com o cache de estado ativo; as
  variantes de pipeline usadas nessa sessão ficam gravadas no `.dxvk-cache`
  (pré-aquecimento real de pipeline, no formato interno da DXVK).

## `validate` — validation layers

```bash
d8conv validate "/pasta/do/jogo/Game.exe" --workdir "/pasta/do/jogo" \
    --lavapipe-icd /caminho/lvp_icd.x86_64.json \
    --layer-path /caminho/explicit_layer.d -o vkdata
```

- Roda com `VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation`.
- Grava `vkdata/validation.log` e lista os erros VUID encontrados.

## `all` — fluxo completo

```bash
d8conv all "/pasta/do/jogo" -o vkdata \
    [--exe /caminho/Game.exe] [--engine dxvk|d8vk] [--artifacts dir] \
    [--wine ...] [--wine-prefix ...] [--lavapipe-icd ...] [--layer-path ...]
```

Executa na ordem: `analyze` → `install` → `shaders` → geração de layouts/
pipelines/samplers/formats → `capture` + `warmup` → `validate` → `report.md`.
Cada etapa degrada graciosamente: se o Wine não estiver disponível, as etapas
de runtime são registradas como indisponíveis no relatório.

---

## Variáveis de ambiente úteis

| Variável | Função |
|---|---|
| `D8CONV_WINE` | caminho do binário `wine` (senão: busca padrão → PATH) |
| `WINEDLLOVERRIDES=d3d8,d3d9,dxgi=n,b` | força as DLLs nativas (DXVK) no Wine |
| `VK_DRIVER_FILES` | ICD do Vulkan (ex.: lavapipe) |
| `VK_LAYER_PATH` | diretório de manifests das layers |
| `VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation` | ativa a validation layer |
| `DXVK_HUD=full` | HUD de FPS/driver da DXVK |

## Exemplo completo em Windows (nativo)

```bat
pip install .\cli
meson setup native\build && ninja -C native\build        :: d8spv
d8conv all "C:\Jogos\Madagascar" -o vkdata --exe "C:\Jogos\Madagascar\Game\Game.exe"
:: rodar o jogo: apenas Game.exe (d3d8.dll local tem precedência)
```
