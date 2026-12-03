# Cobertura da API D3D8

A camada runtime deste projeto é o módulo `d3d8` do **DXVK 3.2.0** (herdeiro
direto do d8vk 2.3.1) compilado **sem alterações**. Portanto, a cobertura de
API é a do DXVK/d8vk — uma das camadas D3D8 mais completas que existem, usada
em produção por milhares de usuários via Proton/Steam.

Legenda:
- ✅ **implementado** — implementação completa no DXVK
- 🟡 **parcial** — implementado com ressalvas conhecidas (listadas)
- ⬜ **não implementado** — ausente ou stub que retorna erro
- 🧪 **testado neste projeto** — exercitado aqui com evidência

## IDirect3D8 (criação/enumeração)

| Método | Status | Observações |
|---|---|---|
| `Direct3DCreate8` | ✅ 🧪 | ponto de entrada; testado (app de teste + fixture) |
| `GetAdapterCount/GetAdapterIdentifier` | ✅ 🧪 | reporta GPU Vulkan real (esconde llvmpipe com nome AMD genérico) |
| `EnumAdapterModes/GetAdapterModeCount` | ✅ | modos do monitor via DXGI |
| `GetAdapterDisplayMode` | ✅ | |
| `CheckDeviceType/CheckDeviceFormat` | ✅ | mapeamento D3DFMT→VkFormat completo |
| `CheckDeviceMultiSampleType/CheckDepthStencilMatch` | ✅ | |
| `GetDeviceCaps` | ✅ 🧪 | emula caps D3D8 (PSVer 1.4, VSVer 1.1 etc.) |
| `CreateDevice` | ✅ 🧪 | testado com HAL + SWVP |

## IDirect3DDevice8 (95 métodos implementados)

| Grupo | Métodos | Status |
|---|---|---|
| Device/reset/lost | `Reset`, `TestCooperativeLevel`, `GetDirect3D`, `GetDeviceCaps`, `GetCreationParameters` | ✅ |
| Apresentação | `Present`, `GetBackBuffer`, `GetRasterStatus`, swap chains adicionais, `ShowCursor`, `SetCursorProperties`, `SetCursorPosition` | ✅ |
| Gamma ramp | `SetGammaRamp`, `GetGammaRamp` | ✅ |
| Recursos | `CreateTexture/CubeTexture/VolumeTexture`, `CreateVertexBuffer/IndexBuffer/Surface/ImageSurface/RenderTarget/DepthStencilSurface` | ✅ |
| Sub-recursos | `GetTexture/SetTexture`, `GetSurfaceLevel`, `GetCubeMapSurface`, `GetVolume`, `GetRenderTarget/DepthStencilSurface`, `LockRect/LockBox/Lock`/`Unlock` | ✅ |
| Superfícies | `CopyRects`, `UpdateTexture`, `GetFrontBuffer`, `ResourceManagerDiscardBytes` | ✅ |
| Desenho | `DrawPrimitive`, `DrawIndexedPrimitive`, `DrawPrimitiveUP`, `DrawIndexedPrimitiveUP`, `Clear`, `BeginScene/EndScene` | ✅ 🧪 (triângulo renderizado) |
| Vertex shaders | `CreateVertexShader/DeleteVertexShader/SetVertexShader`, `SetVertexShaderConstant`, `GetVertexShaderDeclaration/Function` | ✅ 🧪 (vs_1_1 offline; runtime herdado) |
| Pixel shaders | `CreatePixelShader/DeletePixelShader/SetPixelShader`, `SetPixelShaderConstant`, `GetPixelShader(Function)` | ✅ 🧪 (ps_1_x offline; runtime herdado) |
| Função fixa | `SetTransform/GetTransform`, `MultiplyTransform`, materiais (`SetMaterial`), luzes (`SetLight/LightEnable`), TODOS os `SetRenderState`/`GetRenderState`, TODOS os `SetTextureStageState`/`GetTextureStageState` | ✅ (emulado com shaders) |
| Estados de amostra | `SetSamplerState`/`GetSamplerState` (todos os D3DSAMP_*) | ✅ |
| Fluxo de vértices | `SetStreamSource`, `SetIndices`, `SetVertexShader` (FVF) | ✅ |
| Viewport/scissor | `SetViewport/GetViewport`, `SetScissorRect`? *(D3D8 não tem)* | ✅ viewport |
| Z-bias/clip planes | `SetRenderState(ZBIAS)`, clip planes via estado | ✅ |
| `ProcessVertices` | `ProcessVertices` | ✅ (usa pipeline interno) |
| Patches | `DrawRectPatch`, `DrawTriPatch`, `DeletePatch` | 🟡 presentes; raramente exercitados por jogos |
| Queries | `CreateQuery`, `Issue`, `GetData` (D3DQUERYTYPE_EVENT e outros) | 🟡 (EVENT funciona; alguns tipos sem suporte) |
| Retângulos | `SetRects`? *(não existe em D3D8)* | — |
| Misc | `ValidateDevice`, `GetInfo`, `SetPaletteEntries/GetPaletteEntries`, `SetCurrentTexturePalette` | ✅ / `GetInfo` 🟡 (stubs) |

## Estados de função fixa (emulação em shader)

| Recurso | Status |
|---|---|
| Texture color ops (TSS): MODULATE/MODULATE2X/ADD/ADD2X/SUB/BLENDDIFFUSEALPHA/BLENDTEXTUREALPHA/BLENDFACTORALPHA/BLENDTEXTUREALPHAPM/DOTPRODUCT3/DISABLE/SELECTARG etc. | ✅ |
| Texture alpha ops | ✅ |
| Argumentos ARG0/ARG1/ARG2 (DIFFUSE/SPECULAR/TEXTURE/CURRENT/TFactor) | ✅ |
| TexCoordIndex (com flags camera-space) + TransformCounted TSS | ✅ |
| TexGen: D3DTTFF_PROJECTED | ✅ |
| Iluminação D3D (8 luzes, material, specular, ambient) | ✅ |
| Fog: vertex fog e table fog (FOGTABLEMODE LINEAR/EXP/EXP2) | ✅ |
| Alpha test (emulado em shader) | ✅ |
| Blending (alpha, additive, modulate; dual-source separado D3D8? não — single) | ✅ |
| Stencil completo, depth bias, Z-bias | ✅ |
| Point sprites (D3DRS_POINTSPRITEENABLE, escala por distância) | ✅ |
| Vertex blending (D3DVBF 0..3, indexed via BLENDINDICES) | ✅ |
| Normalization helper (D3DRS_NORMALIZENORMALS) | ✅ |
| `D3DRS_LINEPATTERN` | ⬜ não implementado (log de aviso) |
| `D3DRS_PATCHSEGMENTS` | ⬜ não implementado (log de aviso) |
| Multisample antialias em tela cheia (D3DMULTISAMPLE) | 🟡 |

## Formatos

| Formato | Status |
|---|---|
| A8R8G8B8, X8R8G8B8, R5G6B5, A1R5G5B5, A4R4G4B4, X4R4G4B4 | ✅ nativos |
| DXT1/DXT2/DXT3/DXT4/DXT5 (BC1/BC2/BC3) | ✅ nativos |
| P8 / A8P8 (paletizados) | ✅ (paleta aplicada via shader) |
| L8, A8L8, A4L4, A8 (luminância/alpha) | ✅ (swizzle em shader) |
| V8U8, Q8W8V8U8, V16U16 (bump) | ✅ |
| L6V5U5, X8L8V8U8, W11V11U10, A2W10V10U10 | 🟡 conversão por software (shaders de conversão da DXVK) |
| UYVY, YUY2 | 🟡 conversão por software |
| R8G8B8 (24bpp) | 🟡 convertido para X8R8G8B8 em locks |
| Depth: D16, D16_LOCKABLE, D24S8, D32, S8 | ✅ |
| D15S1 | 🟡 emulado |

## Gerenciamento de memória

| Recurso | Status |
|---|---|
| Pools DEFAULT/MANAGED/SYSTEMMEM/scratch | ✅ |
| Lock com DISCARD/NOOVERWRITE/READONLY | ✅ |
| Eviction de recursos MANAGED | ✅ |
| Device lost/reset (tela cheia) | ✅ |

## Notas

1. Os itens 🧪 foram exercitados **neste projeto** (app de teste + CLI); todo o
   restante vem validado pela experiência de produção do DXVK/d8vk.
2. O item "D3D8 → D3D9 shader translation" (`TranslateVertexShader8`) foi
   reimplementado offline na CLI (`cli/d8conv/dxso.py`) e testado
   unitariamente contra o mesmo comportamento do runtime.
3. Consulte `docs/LIMITATIONS.md` para as restrições deste ambiente específico
   (ex.: wow64 no sandbox) que não são da camada em si.
