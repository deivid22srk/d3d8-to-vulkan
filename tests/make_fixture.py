#!/usr/bin/env python3
"""Gera a fixture de teste sintética (mini-jogo D3D8) usada nos testes e demos.

Cria em tests/fixture_game/:
  bin/TestGame.exe        — PE x86 que importa d3d8.dll / Direct3DCreate8
                            (compilado com llvm-mingw quando disponível)
  shaders/test_vs.vsh     — vertex shader vs_1_1 estilo D3D8 (sem dcl)
  shaders/test_ps.psh     — pixel shader ps_1_4 (mov r0, c0)
  data/stream.rws         — binário com ps_1_1 embutido (mul por tex c0)
  textures/tex_dxt1.dds   — DDS DXT1 válido (1 bloco)
  textures/logo.png       — PNG 2x2
  setup.bat / readme.txt
"""
from __future__ import annotations

import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cli"))

from d8conv.dxso import (  # noqa: E402
    D3DVS_END, REG_CONST, REG_INPUT, REG_RASTEROUT, REG_ATTRIBUTOUT, REG_TEMP,
    REG_TEXTURE, encode_dest, encode_dcl_usage, encode_instruction, encode_src,
    version_token,
)

MINGW_I686 = "/home/z/my-project/tools/llvm-mingw-20261202-msvcrt-ubuntu-22.04-x86_64/bin/i686-w64-mingw32-gcc"

OUT = Path(__file__).resolve().parent / "fixture_game"


def vs_d3d8_tokens() -> list:
    """vs_1_1 estilo D3D8 SEM dcls (a declaração vai separada em D3D8)."""
    t = []
    t.append(version_token(True, 1, 1))
    # def c0 = (1,1,1,1)  — D3DSIO_DEF = 81
    t += [encode_instruction(81, 5), encode_dest(REG_CONST, 0)]
    t += list(struct.unpack("<4I", struct.pack("<4f", 1.0, 1.0, 1.0, 1.0)))
    # def c1 = (0,0,0,0)
    t += [encode_instruction(81, 5), encode_dest(REG_CONST, 1)]
    t += list(struct.unpack("<4I", struct.pack("<4f", 0.0, 0.0, 0.0, 0.0)))
    # mov oPos, v0
    t += [encode_instruction(0x01, 2), encode_dest(REG_RASTEROUT, 0),
          encode_src(REG_INPUT, 0)]
    # mov oD0, c0
    t += [encode_instruction(0x01, 2), encode_dest(REG_ATTRIBUTOUT, 0),
          encode_src(REG_CONST, 0)]
    t.append(D3DVS_END)
    return t


def vs_declaration_tokens() -> list:
    """Declaração D3D8: stream 0 com pos, normal, diffuse, tex0..1."""
    d = []
    d.append((1 << 29) | 0x00010000)       # D3DVSD_STREAM(0)
    d.append((2 << 29) | (3 << 11) | 0)    # REG v0, FLOAT3 (position)
    d.append((2 << 29) | (3 << 11) | 3)    # REG v3, FLOAT3 (normal)
    d.append((2 << 29) | (4 << 11) | 5)    # REG v5, D3DCOLOR (diffuse)
    d.append((2 << 29) | (2 << 11) | 7)    # REG v7, FLOAT2 (texcoord0)
    d.append((2 << 29) | (2 << 11) | 8)    # REG v8, FLOAT2 (texcoord1)
    d.append(0xFFFFFFFF)                   # END
    return d


def ps14_tokens() -> list:
    """ps_1_4: mov r0, c0 (constante de cor)."""
    t = [version_token(False, 1, 4)]
    t += [encode_instruction(0x01, 2), encode_dest(REG_TEMP, 0),
          encode_src(REG_CONST, 0)]
    t.append(D3DVS_END)
    return t


def ps11_tokens() -> list:
    """ps_1_1: tex t0; mul r0.rgb, t0, c0 (textura * cor)."""
    t = [version_token(False, 1, 1)]
    t += [encode_instruction(66, 1), encode_dest(REG_TEXTURE, 0)]  # tex t0
    t += [encode_instruction(0x05, 2), encode_dest(REG_TEMP, 0, 0x7),
          encode_src(REG_TEXTURE, 0), encode_src(REG_CONST, 0)]      # mul
    t.append(D3DVS_END)
    return t


def make_dds_dxt1(w: int = 8, h: int = 8) -> bytes:
    """DDS mínimo DXT1 com dois blocos BC1."""
    hdr = bytearray(128)
    hdr[0:4] = b"DDS "
    struct.pack_into("<I", hdr, 12, w)
    struct.pack_into("<I", hdr, 16, h)
    struct.pack_into("<I", hdr, 84, 32)        # pixelFormat size
    struct.pack_into("<I", hdr, 88, 0x00000004)  # DDPF_FOURCC
    hdr[92:96] = b"DXT1"
    struct.pack_into("<I", hdr, 108, 0x00001000)  # DDSCAPS_TEXTURE
    blocks = bytes.fromhex("0000ffff" "ccccffff" "0000ffff" "ccccffff")
    return bytes(hdr) + blocks


def make_png(w: int = 2, h: int = 2) -> bytes:
    import zlib
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + bytes([0x40, 0x80, 0xC0] * w) for _ in range(h))
    def chunk(tag: bytes, data: bytes) -> bytes:
        c = struct.pack(">I", len(data)) + tag + data
        c += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return c
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def build_test_exe(dest: Path) -> bool:
    """Compila PE x86 que importa d3d8.dll/Direct3DCreate8."""
    src = dest / "testmain.c"
    src.write_text(
        "#include <windows.h>\n"
        "#include <d3d8.h>\n"
        "int WINAPI WinMain(HINSTANCE h, HINSTANCE p, LPSTR c, int n) {\n"
        "  (void)h; (void)p; (void)c; (void)n;\n"
        "  IDirect3D8* d3d = Direct3DCreate8(D3D_SDK_VERSION);\n"
        "  if (d3d) IDirect3D8_Release(d3d);\n"
        "  return 0;\n"
        "}\n", encoding="utf-8")
    import os
    if not os.path.exists(MINGW_I686):
        return False
    r = subprocess.run([MINGW_I686, str(src), "-o", str(dest / "TestGame.exe"),
                        "-ld3d8", "-mwindows"], capture_output=True, text=True)
    return r.returncode == 0 and (dest / "TestGame.exe").is_file()


def main() -> int:
    import shutil
    shutil.rmtree(OUT, ignore_errors=True)
    (OUT / "bin").mkdir(parents=True)
    (OUT / "shaders").mkdir(parents=True)
    (OUT / "data").mkdir(parents=True)
    (OUT / "textures").mkdir(parents=True)

    (OUT / "shaders" / "test_vs.vsh").write_bytes(
        struct.pack(f"<{len(vs_d3d8_tokens())}I", *vs_d3d8_tokens()))
    (OUT / "shaders" / "test_vs_decl.bin").write_bytes(
        struct.pack(f"<{len(vs_declaration_tokens())}I", *vs_declaration_tokens()))
    (OUT / "shaders" / "test_ps.psh").write_bytes(
        struct.pack(f"<{len(ps14_tokens())}I", *ps14_tokens()))

    # rws com ps_1_1 embutido no meio de lixo binário
    junk = b"RW\x00\x00" + bytes(range(256)) * 4
    ps11 = struct.pack(f"<{len(ps11_tokens())}I", *ps11_tokens())
    (OUT / "data" / "stream.rws").write_bytes(junk + ps11 + junk)

    (OUT / "textures" / "tex_dxt1.dds").write_bytes(make_dds_dxt1())
    (OUT / "textures" / "logo.png").write_bytes(make_png())
    (OUT / "setup.bat").write_bytes(b"@echo off\r\nbin\\TestGame.exe\r\n")
    (OUT / "readme.txt").write_bytes(b"Fixture de teste d8conv\r\n")

    ok = build_test_exe(OUT / "bin")
    print(f"fixture em {OUT} (exe={'ok' if ok else 'ausente: mingw não encontrado'})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
