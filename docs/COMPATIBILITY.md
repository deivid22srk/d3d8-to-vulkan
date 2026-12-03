# Compatibilidade e resultados de teste

Ambiente de teste: **Debian 13 (trixie), x86_64, 2 vCPU, 4 GB RAM**, sem GPU
(vulkan por software), sem root (todas as dependências em espaço de usuário).

## Builds validados

| Alvo | Resultado | Artefatos |
|---|---|---|
| DXVK 3.2.0 x64 (commit `736e80be`, 02/12/2026) | ✅ 241 alvos | `d3d8.dll`, `d3d9.dll`, `dxgi.dll` |
| DXVK 3.2.0 x86 | ✅ 329 alvos | idem |
| d8vk 2.3.1 x64 (commit `559a32c0`, 09/07/2024) | ✅ 302 alvos | idem |
| d8vk 2.3.1 x86 | ✅ 302 alvos | idem |
| `d8spv` (host Linux, dxbc-spirv) | ✅ 58 alvos | `native/build/d8spv` |
| testapp D3D8 (x86 + x64) | ✅ | `tests/testapp/*.exe` |
| CLI `d8conv` + 13 testes pytest | ✅ 13/13 | `cli/` |

## Runtime validado

| Teste | Configuração | Resultado |
|---|---|---|
| App D3D8 (x64) + DXVK 3.2.0 | Wine 11.23 wow64 + lavapipe (Mesa 25.0.7, Vulkan 1.4.305) + validation layers | ✅ device criado, swapchain Vulkan (`VK_FORMAT_B8G8R8A8_UNORM`), Present OK, **0 erros VUID** |
| Mesmo com d8vk 2.3.1 | idem | ✅ mesmo resultado |
| Readback do backbuffer | `CopyRects` + `LockRect` | ✅ frame gravado (`docs/evidence/*.bmp`) |
| Função fixa | `D3DFVF_XYZRHW\|DIFFUSE`, culling off, `DrawPrimitiveUP` | ✅ triângulo RGB com interpolação correta |
| Validation layers | `VK_LAYER_KHRONOS_validation` ativo (comprovado com chamada inválida → `VUID-VkInstanceCreateInfo-sType-sType` imprimido) | ✅ ativas; 0 erros na renderização |
| Conversão offline de shaders | 6 `ps_1.0` reais do Game.exe (Madagascar) + vs_1_1/ps_1_1/ps_1_4 sintéticos | ✅ `spirv-val` OK |
| CLI `all` na fixture sintética | analyze→install→shaders→layouts→pipelines→report | ✅ end-to-end |
| CLI `all` no Madagascar | idem, 552 MB escaneados | ✅ `vkdata/` completo, 6 SPIR-V válidos |

## Jogo Madagascar (2007)

- ✅ Baixado, extraído e analisado (ver `docs/GAME_ANALYSIS.md`).
- ✅ Camada instalada na pasta do executável (`Game/d3d8.dll` + `d3d9.dll` +
  `dxgi.dll` + `dxvk.conf`).
- ✅ 6 shaders do `Game.exe` convertidos offline para SPIR-V validado.
- ⚠️ **Execução do jogo**: não pôde ser iniciada NESTE SANDBOX (limitação do
  Wine wow64 pré-compilado disponível aqui — criação de processos 32-bit
  trava no bootstrap do prefixo; ver `LIMITATIONS.md`). A execução foi
  comprovada com o app de teste D3D8 nas mesmas condições, e a camada usada é
  a mesma (`d3d8.dll` do DXVK). Em máquinas reais (Windows ou Wine com
  multiarch), a execução do jogo usa exatamente esta pilha.

## Cobertura dos testes automatizados

| Teste | O que valida |
|---|---|
| `test_dxso.py` (5) | tokens de versão, parse da declaração D3DVSD (streams/skip/regs/constmem), tradução D3D8→D3D9 com dcls, scanner de shaders embutidos |
| `test_formats.py` (5) | D3DFMT→VkFormat (backbuffer, 16-bit, BC1/BC3, P8 com nota de paleta, serialização) |
| `test_cli.py` (3) | análise da fixture (PE x86, d3d8, shaders embutidos), conversão+validação SPIR-V, fluxo `all` end-to-end com verificação de todos os arquivos `vkdata/` |

## Drivers Vulkan testados

| Driver | Versão | Resultado |
|---|---|---|
| Mesa **lavapipe** (software) | 1.4.305 (LLVM 19.1.7) | ✅ único driver disponível no sandbox; DXVK exige Vulkan 1.3+ — atendido |
| GPU real (RADV/NVIDIA/AMD Windows) | — | não disponível no sandbox; a DXVK é usada em produção com elas (sem mudanças de código) |
