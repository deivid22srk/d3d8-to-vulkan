# Limitações conhecidas

Sendo honesto: estas são as limitações reais da entrega, separadas em
**ambiente (sandbox)** e **projeto**.

## Limitações do ambiente de sandbox (não do código)

1. **Execução de processos 32-bit sob Wine indisponível.** O único Wine
   disponível sem root foi o build wow64 pré-compilado (Kron4ek 11.23). Neste
   sandbox, a criação de processos 32-bit trava no bootstrap do prefixo
   (`wineboot --init` → `rundll32 setupapi InstallHinfSection wine.inf`
   bloqueia em `pipe_read`; os processos ficam todos bloqueados em
   comunicação com o `wineserver` sob seccomp). Reproduzido de forma estável
   com dois builds (base e staging). Consequência: o **jogo Madagascar
   (x86) não pôde ser iniciado aqui** — o caminho D3D8→Vulkan foi comprovado
   com um app de teste D3D8 x64 real sob a mesma camada + lavapipe.
   Em um Linux com Wine multiarch i386 (ou Windows), a execução do jogo
   usa exatamente a pilha instalada por `d8conv install`.
2. **Sem GPU**: todos os testes de renderização usaram Mesa **lavapipe**
   (software, Vulkan 1.4.305). Isso valida correção, não performance.
3. **Sem root**: impossibilitou instalar `mesa-vulkan-drivers` do sistema,
   wine da distro (multiarch i386) e `hwdata`; tudo foi contornado com
   extrações `dpkg -x` em espaço de usuário.
4. **Sem hook completo de API**: o `capture` não faz interposição de todas as
   chamadas D3D8 (isso exigiria um proxy d3d8 próprio); ele coleta o que o
   DXVK expõe em log + o cache de pipelines. A captura de render states
   granular (para regenerar pipelines offline exatos) ficou para uma próxima
   iteração.

## Limitações do projeto

1. **`d8spv` não replica 100% do pipeline do runtime**: o DXVK roda um pass
   próprio (`DxvkIrLowerBindingModelPass`, ~2k linhas) que mapeia bindings
   para o layout de heaps da DXVK. O `d8spv` usa a receita do tool oficial
   `dxbc_compiler` (lowering de built-ins legacy → CBV + BasicResourceMapping),
   que gera SPIR-V **equivalente em conteúdo**, com layout de bindings
   simples (set 0, binding = índice de registrador). Ou seja: os SPIR-V do
   `vkdata/` servem para análise/warmup/atualização, mas os bytecodes podem
   diferir em IDs/bindings dos que o runtime gera em jogo.
2. **Shaders embutidos sem declaração**: um VS D3D8 armazenado em arquivo não
   carrega a declaração `D3DVSD_*` (que em runtime o jogo passa separadamente
   em `CreateVertexShader`). O `d8conv shaders` usa uma declaração genérica
   (position/normal/diffuse/texcoord0-3) e registra isso no manifest; a
   assinatura real pode diferir por chamada.
3. **Falsos positivos no scanner**: streams de shader em assets comprimidos
   podem gerar candidatos inválidos; eles falham na conversão e aparecem
   como falhas no relatório (comportamento honesto por design).
4. **Pipelines offline são derivados de defaults** (mais shaders encontrados),
   não de capturas de render states reais — quando o `capture` rodar num
   ambiente com o jogo executando, os `.dxvk-cache` do `warmup` cobrem o
   aquecimento real.
5. **Função fixa**: as variantes FFP não são geradas offline (os templates
   GLSL do DXVK dependem de uma matriz de macros compilada no build da DXVK);
   o runtime gera as variantes conforme o estado e o `warmup` as aquece.
6. **Formatos legados** (L6V5U5, W11V11U10, UYVY/YUY2 etc.): dependem dos
   shaders de conversão por software da DXVK — funcionais, mas com custo.
7. **d8vk 2.3.1 exige toolchain 2024** (ver `docs/BUILD.md`) — decisão
   documentada de compilar sem alterar o código-fonte.

## O que ficaria para uma v0.2

- Proxy `d3d8.dll` de captura com logging completo de API (render states,
  draws, formatos) para gerar pipelines offline exatos.
- Serialização de `VkPipelineCache` real via `vkWarmup` com device dedicado
  (lavapipe headless).
- Teste de execução do Madagascar em máquina com Wine 32-bit/Windows e
  screenshots comparativos.
- Porta da matriz de variantes FFP para pré-geração offline.
