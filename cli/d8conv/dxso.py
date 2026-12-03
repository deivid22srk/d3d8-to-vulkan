"""Manipulação de bytecode DXSO (D3D8/D3D9 SM 1.x).

Implementa em Python a mesma tradução de vertex shaders D3D8 -> D3D9 que o
DXVK/d8vk faz em runtime (src/d3d8/d3d8_shader.cpp, TranslateVertexShader8):
parse dos tokens D3DVSD_* da declaração, emissão de instruções `dcl` para os
registros de entrada v0-v16, conversão de constantes DEF e o fixup de swizzle
para RSQ/RCP/EXP/LOG.

Referências:
  https://learn.microsoft.com/en-us/windows/win32/direct3d8/vertex-shader-formats
  https://learn.microsoft.com/en-us/windows-hardware/drivers/display/instruction-token
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

# ---------------------------------------------------------------- tokens ---
D3DVSD_END = 0xFFFFFFFF
D3DVSD_MASK_TESSUV = 0x10000000
D3DVSD_MASK_SKIP = 0x10000000  # D3DVSD_SKIP(...)
D3DVSD_MASK_SKIPBYTES = 0x38000000

# D3DVSD_TOKENTYPE (bits 29-31)
D3DVSD_TOKEN_NOP = 0
D3DVSD_TOKEN_STREAM = 1
D3DVSD_TOKEN_STREAMDATA = 2
D3DVSD_TOKEN_TESSELLATOR = 3
D3DVSD_TOKEN_CONSTMEM = 4

SHIFT_TOKENTYPE = 29
MASK_TOKENTYPE = 0xE0000000
SHIFT_STREAMNUMBER = 0
MASK_STREAMNUMBER = 0x000007FF
SHIFT_DATALOADTYPE = 26
MASK_DATALOADTYPE = 0x04000000
SHIFT_VERTEXREG = 0
MASK_VERTEXREG = 0x000007FF
SHIFT_VERTEXREGIN = 0
MASK_VERTEXREGIN = 0x000007FF
SHIFT_DATATYPE = 11
MASK_DATATYPE = 0x0000F800
SHIFT_CONSTADDRESS = 0
MASK_CONSTADDRESS = 0x000007FF
SHIFT_CONSTCOUNT = 11
MASK_CONSTCOUNT = 0x0000F800
SHIFT_CONSTRS = 18
MASK_CONSTRS = 0x00040000
SHIFT_CONSTTYPE = 19
MASK_CONSTTYPE = 0x00180000
SHIFT_SKIPCOUNT = 16
MASK_SKIPCOUNT = 0x00FF0000
SHIFT_EXTINFO = 16
MASK_EXTINFO = 0x00FF0000
SHIFT_EXTCOUNT = 22
MASK_EXTCOUNT = 0x003FC000

# D3DVSDT_* (tipos de dados da declaração D3D8)
D3DVSDT_FLOAT1, D3DVSDT_FLOAT2, D3DVSDT_FLOAT3, D3DVSDT_FLOAT4 = 0, 1, 2, 3
D3DVSDT_D3DCOLOR = 4
D3DVSDT_UBYTE4 = 5
D3DVSDT_SHORT2, D3DVSDT_SHORT4 = 6, 7

# Tamanhos em bytes por tipo (mesma tabela do d3d8_shader.cpp do DXVK)
DECL_TYPE_SIZES = {
    D3DVSDT_FLOAT1: 4, D3DVSDT_FLOAT2: 8, D3DVSDT_FLOAT3: 12, D3DVSDT_FLOAT4: 16,
    D3DVSDT_D3DCOLOR: 4, D3DVSDT_UBYTE4: 4,
    D3DVSDT_SHORT2: 8, D3DVSDT_SHORT4: 8,
}

# D3DVSDE_* (registradores de entrada D3D8 vN) -> (usage D3D9, usageIndex)
D3DVSDE_POSITION = 0
D3DVSDE_BLENDWEIGHT = 1
D3DVSDE_BLENDINDICES = 2
D3DVSDE_NORMAL = 3
D3DVSDE_PSIZE = 4
D3DVSDE_DIFFUSE = 5
D3DVSDE_SPECULAR = 6
D3DVSDE_TEXCOORD0 = 7
D3DVSDE_TEXCOORD1 = 8
D3DVSDE_TEXCOORD2 = 9
D3DVSDE_TEXCOORD3 = 10
D3DVSDE_TEXCOORD4 = 11
D3DVSDE_TEXCOORD5 = 12
D3DVSDE_TEXCOORD6 = 13
D3DVSDE_TEXCOORD7 = 14
D3DVSDE_POSITION2 = 15
D3DVSDE_NORMAL2 = 16

VERTEX_INPUT_REGISTERS = {
    D3DVSDE_POSITION: (0, 0),      # dcl_position     v0
    D3DVSDE_BLENDWEIGHT: (1, 0),   # dcl_blendweight  v1
    D3DVSDE_BLENDINDICES: (2, 0),  # dcl_blendindices v2
    D3DVSDE_NORMAL: (3, 0),        # dcl_normal       v3
    D3DVSDE_PSIZE: (4, 0),         # dcl_psize        v4
    D3DVSDE_DIFFUSE: (10, 0),      # dcl_color0       v5
    D3DVSDE_SPECULAR: (10, 1),     # dcl_color1       v6
    D3DVSDE_TEXCOORD0: (5, 0),     # dcl_texcoord0    v7
    D3DVSDE_TEXCOORD1: (5, 1),
    D3DVSDE_TEXCOORD2: (5, 2),
    D3DVSDE_TEXCOORD3: (5, 3),
    D3DVSDE_TEXCOORD4: (5, 4),
    D3DVSDE_TEXCOORD5: (5, 5),
    D3DVSDE_TEXCOORD6: (5, 6),
    D3DVSDE_TEXCOORD7: (5, 7),
    D3DVSDE_POSITION2: (0, 1),     # dcl_position1    v15
    D3DVSDE_NORMAL2: (3, 1),       # dcl_normal1      v16
}

# ------------------------------------------------------------------ DXSO ---
VS_VERSION = 0xFFFE0000
PS_VERSION = 0xFFFF0000
D3DVS_END = 0x0000FFFF      # D3DSIO_END
VS_BIT_PARAM = 0x80000000   # bit 31 = token de parâmetro

D3DSI_OPCODE_MASK = 0x0000FFFF
D3DSP_REGNUM_MASK = 0x000007FF

# DxsoRegisterType (dxso_enums.h)
REG_TEMP, REG_INPUT, REG_CONST, REG_TEXTURE = 0, 1, 2, 3
REG_RASTEROUT, REG_ATTRIBUTOUT, REG_OUTPUT = 4, 5, 6
REG_COLOROUT, REG_DEPTHOUT, REG_SAMPLER = 8, 9, 10

D3DSP_REGTYPE_SHIFT = 28
D3DSP_REGTYPE_MASK = 0x70000000
D3DSP_REGTYPE_SHIFT2 = 11
D3DSP_REGTYPE_MASK2 = 0x00001800

# Uso/semântica de dcl (DxsoUsage)
USAGE_POSITION, USAGE_BLENDWEIGHT, USAGE_BLENDINDICES = 0, 1, 2
USAGE_NORMAL, USAGE_PSIZE, USAGE_TEXCOORD = 3, 4, 5
USAGE_COLOR, USAGE_FOG, USAGE_DEPTH = 10, 11, 12


def version_token(is_vertex: bool, major: int, minor: int) -> int:
    base = VS_VERSION if is_vertex else PS_VERSION
    return base | ((major & 0xFF) << 8) | (minor & 0xFF)


def is_vertex_shader(token: int) -> bool:
    return (token & 0xFFFF0000) == VS_VERSION


def shader_version(token: int) -> Tuple[int, int]:
    return (token >> 8) & 0xFF, token & 0xFF


def _type_bits(reg_type: int) -> int:
    """Codifica o tipo de registrador de 5 bits: baixo em 28-30, alto em 11-12."""
    return (((reg_type & 0x7) << D3DSP_REGTYPE_SHIFT) & D3DSP_REGTYPE_MASK) | \
           (((reg_type >> 3) & 0x3) << D3DSP_REGTYPE_SHIFT2) & D3DSP_REGTYPE_MASK2


def encode_dest(reg_type: int, num: int, mask: int = 0xF) -> int:
    """Token de parâmetro de destino (write mask em bits 16-19)."""
    return 0x80000000 | _type_bits(reg_type) | (num & D3DSP_REGNUM_MASK) | ((mask & 0xF) << 16)


def encode_src(reg_type: int, num: int, swizzle: int = 0xE4) -> int:
    """Token de parâmetro de origem (swizzle em bits 16-23; 0xE4 = .xyzw)."""
    return 0x80000000 | _type_bits(reg_type) | (num & D3DSP_REGNUM_MASK) | ((swizzle & 0xFF) << 16)


def encode_instruction(opcode: int, length: int) -> int:
    """Token de instrução: opcode bits 0-15, comprimento bits 16-27."""
    return (opcode & 0xFFFF) | ((length & 0xFFF) << 16)


def encode_dcl_usage(usage: int, index: int) -> int:
    return 0x80000000 | (usage & 0xF) | ((index & 0xF) << 16)


def def_token(addr: int, x: float, y: float, z: float, w: float) -> List[int]:
    """Instrução DEF (vs): opcode(5 tokens de comprimento) + dest + 4 floats."""
    f = struct.pack("<4f", x, y, z, w)
    words = struct.unpack("<4I", f)
    return [encode_instruction(81, 5), encode_dest(REG_CONST, addr), *words]


# ------------------------------------------------------------------ parse ---

@dataclass
class VertexElement:
    stream: int
    offset: int
    reg: int          # D3DVSDE_* (vN)
    type: int         # D3DVSDT_*
    usage: int
    usage_index: int


@dataclass
class DeclParseResult:
    elements: List[VertexElement] = field(default_factory=list)
    constants: List[Tuple[int, float, float, float, float]] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


def parse_vertex_declaration(tokens: List[int]) -> DeclParseResult:
    """Percorre tokens D3DVSD_* e devolve elementos + constantes DEF."""
    res = DeclParseResult()
    stream, offset = 0, 0
    i = 0
    token = 0
    while i < len(tokens):
        token = tokens[i]
        i += 1
        ttype = (token & MASK_TOKENTYPE) >> SHIFT_TOKENTYPE

        if token == D3DVSD_END:
            break

        if ttype == D3DVSD_TOKEN_NOP:
            continue

        if ttype == D3DVSD_TOKEN_STREAM:
            if token & 0x10000000:  # STREAMTESS
                res.warnings.append("D3DVSD_STREAMTESSMASK não suportado (ignorado)")
            stream = token & MASK_STREAMNUMBER
            offset = 0
            continue

        if ttype == D3DVSD_TOKEN_STREAMDATA:
            if token & D3DVSD_MASK_SKIP:
                count = (token & MASK_SKIPCOUNT) >> SHIFT_SKIPCOUNT
                offset += count * 4
                continue
            load_type = (token & MASK_DATALOADTYPE) >> SHIFT_DATALOADTYPE
            if load_type != 0:
                res.warnings.append("D3DVSD_DATALOADTYPE != 0 não suportado (ignorado)")
                continue
            dtype = (token & MASK_DATATYPE) >> SHIFT_DATATYPE
            reg = token & MASK_VERTEXREG
            usage, uidx = VERTEX_INPUT_REGISTERS.get(reg, (0, 0))
            res.elements.append(VertexElement(stream, offset, reg, dtype, usage, uidx))
            offset += DECL_TYPE_SIZES.get(dtype, 0)
            continue

        if ttype == D3DVSD_TOKEN_CONSTMEM:
            count = (token & MASK_CONSTCOUNT) >> SHIFT_CONSTCOUNT
            addr = token & MASK_CONSTADDRESS
            reg_count = count * 4
            values = tokens[i:i + reg_count]
            i += reg_count
            for j in range(0, reg_count, 4):
                fx, fy, fz, fw = struct.unpack("<4f", struct.pack("<4I", *values[j:j+4]))
                res.constants.append((addr + j // 4, fx, fy, fz, fw))
            continue

        if ttype == D3DVSD_TOKEN_TESSELLATOR:
            res.warnings.append("D3DVSD_TOKEN_TESSELLATOR não suportado (ignorado)")
            continue

        res.warnings.append(f"token de declaração desconhecido: 0x{token:08X}")

    return res


def translate_vertex_shader8(
    declaration: List[int],
    function: Optional[List[int]],
    swvp: bool = False,
) -> Tuple[List[int], List[VertexElement], List[str]]:
    """Traduz shader D3D8 (decl + func) para bytecode D3D9-style (DXSO).

    Espelha TranslateVertexShader8 do DXVK/d8vk: insere `dcl` para cada
    registrador de entrada usado, emite DEF das constantes declaradas e
    aplica o fixup de swizzle w para RSQ/RCP/EXP/LOG/EXPP/LOGP.

    Retorna (tokens_d9_style, elementos, avisos).
    """
    parsed = parse_vertex_declaration(declaration)
    warnings = list(parsed.warnings)

    input_regs = 0
    for el in parsed.elements:
        input_regs |= 1 << el.reg

    tokens: List[int] = []

    if function:
        tokens.append(function[0])  # token de versão

        # dcl para cada registrador de entrada habilitado
        # D3DSIO_DCL = 31 na numeração D3D9 (a que o runtime/sm3 espera)
        for vn in range(17):
            if input_regs & (1 << vn):
                usage, index = VERTEX_INPUT_REGISTERS[vn]
                tokens.append(encode_instruction(31, 2))            # D3DSIO_DCL
                tokens.append(encode_dcl_usage(usage, index))
                tokens.append(encode_dest(REG_INPUT, vn))

        # DEF das constantes definidas na declaração
        for addr, fx, fy, fz, fw in parsed.constants:
            tokens.extend(def_token(addr, fx, fy, fz, fw))

        # copiar instruções, aplicando o fixup de swizzle
        i = 1
        token = 0
        while i < len(function):
            token = function[i]
            i += 1
            if not (token & VS_BIT_PARAM):
                opcode = token & D3DSI_OPCODE_MASK
                # opcodes com replicate swizzle: se não houver swizzle
                # explícito, força uso do componente w (d8vk#43)
                if opcode in (7, 6, 14, 15, 78, 79):  # RSQ,RCP,EXP,LOG,EXPP,LOGP
                    tokens.append(token)
                    if i < len(function):
                        tokens.append(function[i])
                        i += 1
                    if i < len(function):
                        src = function[i]
                        i += 1
                        if (src & 0x00FF0000) >> 16 == 0xE4:  # NOSWIZZLE (bits 16-23)
                            src = (src & ~0x00FF0000) | (0xFF << 16)
                        tokens.append(src)
                    continue
            tokens.append(token)
            if token == D3DVS_END:
                break
        if token != D3DVS_END:
            tokens.append(D3DVS_END)
    else:
        # FVF sem função: emite apenas o token de versão vs_1_1
        tokens.append(version_token(True, 1, 1))

    return tokens, parsed.elements, warnings


def extract_shader_streams(data: bytes) -> List[Tuple[int, int]]:
    """Varre dados binários procurando tokens de versão de shader D3D8.

    Heurística conservadora: apenas SM1 (D3D8): vs_1_0/1_1 e ps_1_0..1_4,
    seguidos de token de instrução plausível. Versões SM2/3 têm enumeração
    própria e ficam fora do escopo D3D8.
    """
    found: List[Tuple[int, int]] = []
    if len(data) < 8:
        return found
    for off in range(0, len(data) - 4, 4):
        tok = struct.unpack_from("<I", data, off)[0]
        hi = tok & 0xFFFF0000
        major, minor = shader_version(tok)
        if hi == VS_VERSION or hi == PS_VERSION:
            if major == 1 and minor <= 4:
                nxt = struct.unpack_from("<I", data, off + 4)[0]
                # primeiro token seguinte deve ser instrução (bit31=0) ou END
                if not (nxt & 0x80000000) or nxt == D3DVS_END:
                    found.append((off, tok))
    return found
