"""Testes do tradutor DXSO (D3D8 -> D3D9-style) e do scanner de shaders."""
from __future__ import annotations

import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cli"))

from d8conv.dxso import (  # noqa: E402
    D3DVS_END, REG_CONST, REG_INPUT, REG_RASTEROUT, REG_TEMP, REG_TEXTURE,
    VS_VERSION, PS_VERSION, encode_dest, encode_instruction, encode_src,
    extract_shader_streams, parse_vertex_declaration, shader_version,
    translate_vertex_shader8, version_token,
)


def test_version_tokens():
    assert version_token(True, 1, 1) == 0xFFFE0101
    assert version_token(False, 1, 4) == 0xFFFF0104
    is_vs = (version_token(True, 1, 1) & 0xFFFF0000) == VS_VERSION
    assert is_vs
    assert shader_version(version_token(False, 1, 4)) == (1, 4)


def test_parse_declaration_stream_skip_and_reg():
    decl = [
        (1 << 29) | 0x00010000,              # STREAM 0 (tokentype=1)
        (2 << 29) | 0x10000000 | (2 << 16),  # STREAMDATA SKIP 2 dwords
        (2 << 29) | (2 << 11) | 0,           # REG v0 FLOAT3 (12 bytes)
        (2 << 29) | (4 << 11) | 5,           # REG v5 D3DCOLOR
        0xFFFFFFFF,
    ]
    res = parse_vertex_declaration(decl)
    assert len(res.elements) == 2
    assert res.elements[0].reg == 0 and res.elements[0].offset == 8
    assert res.elements[1].offset == 20
    assert res.elements[1].type == 4


def test_parse_declaration_constmem_def():
    f = struct.pack("<4f", 1.0, 2.0, 3.0, 4.0)
    words = struct.unpack("<4I", f)
    # token CONSTMEM correto: TOKENTYPE=4 (shift 29), count=1 (bits 11-15)
    const_token = (4 << 29) | (1 << 11) | 0
    decl = [0x00010000, const_token, *words, 0xFFFFFFFF]
    res = parse_vertex_declaration(decl)
    assert len(res.constants) == 1
    addr, x, y, z, w = res.constants[0]
    assert (x, y, z, w) == (1.0, 2.0, 3.0, 4.0)


def test_translate_adds_dcl_for_declared_regs():
    decl = [
        (1 << 29) | 0x00010000,
        (2 << 29) | (3 << 11) | 0,     # v0 FLOAT3 position
        (2 << 29) | (4 << 11) | 5,     # v5 D3DCOLOR diffuse
        0xFFFFFFFF,
    ]
    func = [
        version_token(True, 1, 1),
        encode_instruction(0x01, 2), encode_dest(REG_RASTEROUT, 0),
        encode_src(REG_INPUT, 0),
        D3DVS_END,
    ]
    tokens, elements, warns = translate_vertex_shader8(decl, func)
    # versão + 2 dcls (3 tokens cada) + instruções + end
    assert tokens[0] == version_token(True, 1, 1)
    assert (tokens[1] & 0xFFFF) == 31           # D3DSIO_DCL (numeração D3D9)
    assert (tokens[4] & 0xFFFF) == 31
    assert elements[0].usage in (0, 10)          # position ou color
    assert warns == []


def test_extract_shader_streams_finds_ps11():
    junk = bytes(range(256)) * 4
    ps11 = [version_token(False, 1, 1),
            encode_instruction(0x05, 2), encode_dest(REG_TEMP, 0, 0x7),
            encode_src(REG_TEMP, 1), encode_src(REG_CONST, 0), D3DVS_END]
    blob = junk + struct.pack(f"<{len(ps11)}I", *ps11) + junk
    found = extract_shader_streams(blob)
    assert len(found) == 1
    off, tok = found[0]
    assert tok == version_token(False, 1, 1)
    major, minor = shader_version(tok)
    assert (major, minor) == (1, 1)
