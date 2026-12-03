# Avisos de terceiros (THIRD PARTY NOTICES)

Este projeto é construído sobre trabalhos de terceiros. Todos os direitos
reservados aos autores originais.

## 1. DXVK (camada runtime, x86/x64)

- Fonte: https://github.com/doitsujin/dxvk (commit `736e80be`, v3.2.0, 2026)
- Licença: **zlib/libpng** (ver LICENSE de origem abaixo)
- Uso: os binários `d3d8.dll`, `d3d9.dll`, `dxgi.dll` em `artifacts/dxvk-3.2.0/`
  (Release assets) são builds não modificados do DXVK.
- Copyright (c) Philip Rebohle e contribuidores do DXVK.

```
zlib/libpng license

Copyright (c) 2017-2025 Philip Rebohle

This software is provided 'as-is', without any express or implied
warranty. ...
```

## 2. d8vk (referência de D3D8 para DXVK)

- Fonte: https://github.com/AlpyneDreams/d8vk (commit `559a32c0`, v2.3.1, 2024)
- Licença: **zlib/libpng**
- Uso: build alternativo da camada runtime (`artifacts/d8vk-2.3.1/`); o módulo
  d3d8 do d8vk foi incorporado ao DXVK upstream na v2.4.
- Copyright (c) Joshua Ashton e contribuidores do d8vk.

## 3. dxbc-spirv (compilador SM1–SM3 → SPIR-V)

- Fonte: https://github.com/doitsujin/dxbc-spirv
- Licença: **MIT** (Copyright (c) 2025 Philip Rebohle)
- Uso: biblioteca central do conversor offline `d8spv` (`native/`); é a MESMA
  biblioteca que o `d3d9.dll` do DXVK usa em runtime para compilar shaders.
- Copyright (c) doitsujin e contribuidores.

## 4. libdisplay-info (dependência de build do DXVK/d8vk)

- Fonte: https://gitlab.freedesktop.org/JoshuaAshton/libdisplay-info (branch
  windows, commit `275e6459`) e fork https://github.com/doitsujin/libdisplay-info
- Licença: MIT
- Uso: apenas como subprojeto de build das DLLs (não distribuído).

## 5. Vulkan-Headers / SPIRV-Headers (Khronos)

- Fonte: https://github.com/KhronosGroup/Vulkan-Headers,
  https://github.com/KhronosGroup/SPIRV-Headers
- Licença: Apache-2.0 / MIT (Khronos)
- Uso: headers para builds e para o `vkprobe` de teste.

## 6. llvm-mingw (toolchain de cross-compile)

- Fonte: https://github.com/mstorsjo/llvm-mingw (releases 20261202 e 20240726)
- Licença: LLVM/Clang + mingw-w64 (varias licenças permissivas)
- Uso: toolchain de build apenas; não distribuída com o projeto.

## 7. Wine (testes runtime)

- Fonte: builds pré-compilados de https://github.com/Kron4ek/Wine-Builds
  (wine 11.23 amd64-wow64)
- Licença: LGPL-2.1
- Uso: ambiente de teste apenas.

## 8. Mesa / lavapipe (driver Vulkan por software)

- Fonte: pacote Debian `mesa-vulkan-drivers` 25.0.7 (Mesa)
- Licença: MIT/X11
- Uso: driver Vulkan por software para os testes no sandbox.

## 9. pefile (análise de PE na CLI)

- Fonte: https://github.com/erocarrera/pefile
- Licença: BSD
- Uso: `cli/d8conv/analyze.py`.

## Nota sobre o jogo usado nos testes

O jogo **Madagascar (2007)** foi fornecido pelo usuário apenas para teste
local e **não é distribuído** por este repositório (`.gitignore` exclui
`game/` e qualquer asset). Nenhum material do jogo é incluído em commits,
releases ou documentação.
