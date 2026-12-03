# Build

## Resumo das dependências

| Dependência | Onde usada | Versão testada |
|---|---|---|
| meson + ninja | DXVK, d8vk, d8spv | meson 1.12.1 / ninja 1.13 |
| **mingw-w64** (GCC) ou **llvm-mingw** | cross-compile das DLLs | gcc-mingw-w64 x86/x64 ou llvm-mingw 20261202 |
| **llvm-mingw 20240726** | d8vk 2.3.1 (libc++ antiga) | obrigatório se compilar o d8vk |
| glslang (`glslangValidator`) | DXVK compila GLSL interno | 15.2.0 |
| Vulkan-Headers | incluídos como submódulo/subprojeto | 1.4.x |
| Python 3.9+ + pefile | CLI | 3.12 |
| spirv-tools (`spirv-val`) | validação | 2025.1 |
| Wine (opcional, Linux) | testes runtime | 11.23 wow64 |
| Mesa lavapipe (opcional) | Vulkan por software | Mesa 25.0.7 (Vulkan 1.4.305) |

> **Nota honesta**: d8vk 2.3.1 (jul/2024) **não compila** com llvm-mingw ≥2026
> (`std::transform` sem `<algorithm>` após mudança na libc++). Duas opções:
> compilar com llvm-mingw 20240726 (sem alterações de código, como feito aqui)
> ou adicionar `#include <algorithm>` ao `src/util/config/config.cpp`.

## Linux — compilar DXVK 3.2.0 (x64 e x86)

```bash
git clone --depth 1 https://github.com/doitsujin/dxvk.git
cd dxvk
git submodule update --init --recursive   # inclui dxbc-spirv, Vulkan-Headers etc.

./package-release.sh master ./out --no-package   # ou manualmente:

meson setup --cross-file build-win64.txt --buildtype release build64
ninja -C build64 && ninja -C build64 install     # → rel/bin/*.dll (x64)

meson setup --cross-file build-win32.txt --buildtype release build32
ninja -C build32 && ninja -C build32 install     # → rel32/bin/*.dll (x86)
```

Resultados validados neste projeto: **241 alvos (x64) e 329 alvos (x86)**,
gerando `d3d8.dll`, `d3d9.dll`, `dxgi.dll`.

## Linux — compilar d8vk 2.3.1 (x64 e x86)

```bash
git clone --depth 1 https://github.com/AlpyneDreams/d8vk.git
cd d8vk
# submódulos: Vulkan-Headers, SPIRV-Headers, mingw-directx-headers e
# libdisplay-info no commit fixado (275e6459, branch windows do
# JoshuaAshton/libdisplay-info — evita exigir hwdata/pnp.ids)
meson setup --cross-file build-win64.txt --buildtype release build64
ninja -C build64
meson setup --cross-file build-win32.txt --buildtype release build32
ninja -C build32
```

## Compilar o `d8spv` (host, Linux)

```bash
cd native
meson setup build            # usa o subprojeto dxbc-spirv (wrap)
ninja -C build               # → build/d8spv
```

## Compilar o app de teste D3D8 (Windows, x86/x64)

```bash
cd tests/testapp
i686-w64-mingw32-g++ testapp.cpp -o testapp_x86.exe -O2 -std=c++17
x86_64-w64-mingw32-g++ testapp.cpp -o testapp_x64.exe -O2 -std=c++17
# (o d3d8.dll não precisa estar no link: o app usa LoadLibraryA/GetProcAddress)
```

## Windows (nativo)

No Windows, o DXVK pode ser compilado com MSVC (ver docs oficiais do DXVK)
ou com mingw-w64 (MSYS2):

```bash
pacman -S mingw-w64-x86_64-gcc mingw-w64-x86_64-meson mingw-w64-x86_64-ninja
meson setup --buildtype release build64   # sem cross-file
ninja -C build64
```

O `d8spv` compila igualmente no Windows com meson+ninja (código 100% C++17).
A CLI Python funciona em qualquer Python 3.9+ (`pip install ./cli`).

## Testes

```bash
pip install pytest pefile
python3 tests/make_fixture.py            # gera a fixture sintética
python3 -m pytest tests/ -v              # 13 testes (unitários + e2e)
```

Os testes de conversão requerem o `d8spv` compilado e `spirv-val` no PATH.
