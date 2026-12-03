"""Mapeamento de formatos D3D8 (D3DFMT_*) para VkFormat.

Tabela derivada do mapeamento do DXVK/d8vk (src/d3d9/d3d9_format.cpp e
src/d3d8/d3d8_format.h). Formatos sem equivalente nativo recebem uma nota
de conversão/emulação.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple


@dataclass(frozen=True)
class FormatInfo:
    d3dfmt: int
    name: str
    vk_format: Optional[str]
    bytes_per_block: int
    block_width: int = 1
    block_height: int = 1
    note: str = ""


# D3DFMT_* (d3d8types.h)
D3DFMT_UNKNOWN = 0
D3DFMT_R5G6B5 = 21
D3DFMT_A1R5G5B5 = 22
D3DFMT_R8G8B8 = 23
D3DFMT_A8R8G8B8 = 24
D3DFMT_X8R8G8B8 = 25
D3DFMT_P8 = 40
D3DFMT_L8 = 50
D3DFMT_A8L8 = 51
D3DFMT_A4L4 = 52
D3DFMT_V8U8 = 60
D3DFMT_Q8W8V8U8 = 63
D3DFMT_V16U16 = 64
D3DFMT_UYVY = 827606349   # FourCC 'UYVY'
D3DFMT_YUY2 = 844715353   # FourCC 'YUY2'
D3DFMT_DXT1 = 827611204   # 'DXT1'
D3DFMT_DXT2 = 844388420   # 'DXT2'
D3DFMT_DXT3 = 861165636   # 'DXT3'
D3DFMT_DXT4 = 877942852   # 'DXT4'
D3DFMT_DXT5 = 894720068   # 'DXT5'
D3DFMT_D16 = 80
D3DFMT_D15S1 = 73
D3DFMT_D24S8 = 75
D3DFMT_D16_LOCKABLE = 70
D3DFMT_D32 = 71
D3DFMT_S8_LOCKABLE = 71 + 1  # 72
D3DFMT_L6V5U5 = 61
D3DFMT_X8L8V8U8 = 62
D3DFMT_A8 = 28
D3DFMT_A8P8 = 41
D3DFMT_R3G3B2 = 35
D3DFMT_A4R4G4B4 = 29
D3DFMT_X4R4G4B4 = 30
D3DFMT_A8R3G3B2 = 31
D3DFMT_A2B10G10R10 = 32  # A2R10G10B10 em d3d8? ver docs
D3DFMT_G16R16 = 34
D3DFMT_W11V11U10 = 65
D3DFMT_A2W10V10U10 = 67


_FORMATS: Tuple[FormatInfo, ...] = (
    FormatInfo(D3DFMT_UNKNOWN, "D3DFMT_UNKNOWN", None, 0, note="inválido"),
    # --- cores ---
    FormatInfo(D3DFMT_R5G6B5, "D3DFMT_R5G6B5", "VK_FORMAT_R5G6B5_UNORM_PACK16", 2),
    FormatInfo(D3DFMT_A1R5G5B5, "D3DFMT_A1R5G5B5", "VK_FORMAT_B5G5R5A1_UNORM_PACK16", 2),
    FormatInfo(D3DFMT_R8G8B8, "D3DFMT_R8G8B8", None, 3,
               note="24bpp não suportado no Vulkan; runtime converte para X8R8G8B8"),
    FormatInfo(D3DFMT_A8R8G8B8, "D3DFMT_A8R8G8B8", "VK_FORMAT_B8G8R8A8_UNORM", 4),
    FormatInfo(D3DFMT_X8R8G8B8, "D3DFMT_X8R8G8B8", "VK_FORMAT_B8G8R8A8_UNORM", 4,
               note="canal A ignorado (aspecto de cor)"),
    FormatInfo(D3DFMT_A4R4G4B4, "D3DFMT_A4R4G4B4", "VK_FORMAT_B4G4R4A4_UNORM_PACK16", 2),
    FormatInfo(D3DFMT_X4R4G4B4, "D3DFMT_X4R4G4B4", "VK_FORMAT_B4G4R4A4_UNORM_PACK16", 2,
               note="canal A ignorado"),
    FormatInfo(D3DFMT_A8, "D3DFMT_A8", "VK_FORMAT_R8_UNORM", 1,
               note="usado como alpha-only; requer aspect de alpha"),
    FormatInfo(D3DFMT_R3G3B2, "D3DFMT_R3G3B2", None, 1,
               note="conversão por software para A8R8G8B8 em lock"),
    FormatInfo(D3DFMT_A8R3G3B2, "D3DFMT_A8R3G3B2", None, 2,
               note="conversão por software para A8R8G8B8 em lock"),
    FormatInfo(D3DFMT_A8P8, "D3DFMT_A8P8", None, 2,
               note="paletizado com alpha: expande para A8R8G8B8 via paleta 256"),
    FormatInfo(D3DFMT_G16R16, "D3DFMT_G16R16", "VK_FORMAT_R16G16_UNORM", 4,
               note="B=1 exposto como constante"),
    # --- paletizados ---
    FormatInfo(D3DFMT_P8, "D3DFMT_P8", "VK_FORMAT_R8_UINT", 1,
               note="textura paletizada: runtime faz lookup de paleta em shader (R8_UINT + paleta em CBV)"),
    # --- luminância/bump ---
    FormatInfo(D3DFMT_L8, "D3DFMT_L8", "VK_FORMAT_R8_UNORM", 1,
               note="L8 -> R8_UNORM (replicado para RGB em shader)"),
    FormatInfo(D3DFMT_A8L8, "D3DFMT_A8L8", "VK_FORMAT_R8G8_UNORM", 2,
               note="swizzle A/L em shader"),
    FormatInfo(D3DFMT_A4L4, "D3DFMT_A4L4", "VK_FORMAT_R4G4_UNORM_PACK8", 1,
               note="emulação parcial"),
    FormatInfo(D3DFMT_V8U8, "D3DFMT_V8U8", "VK_FORMAT_R8G8_SNORM", 2,
               note="bump: B derivado por shader (d3d9 bumpmap)"),
    FormatInfo(D3DFMT_Q8W8V8U8, "D3DFMT_Q8W8V8U8", "VK_FORMAT_RGBA8_SNORM", 4),
    FormatInfo(D3DFMT_V16U16, "D3DFMT_V16U16", "VK_FORMAT_R16G16_SNORM", 4),
    FormatInfo(D3DFMT_L6V5U5, "D3DFMT_L6V5U5", None, 2,
               note="conversão por software"),
    FormatInfo(D3DFMT_X8L8V8U8, "D3DFMT_X8L8V8U8", None, 4,
               note="bump luma; conversão por software"),
    FormatInfo(D3DFMT_W11V11U10, "D3DFMT_W11V11U10", None, 4,
               note="sem suporte nativo; conversão por software"),
    FormatInfo(D3DFMT_A2W10V10U10, "D3DFMT_A2W10V10U10", None, 4,
               note="sem suporte nativo; conversão por software"),
    # --- comprimidos ---
    FormatInfo(D3DFMT_DXT1, "D3DFMT_DXT1", "VK_FORMAT_BC1_RGBA_UNORM_BLOCK", 8, 4, 4),
    FormatInfo(D3DFMT_DXT2, "D3DFMT_DXT2", "VK_FORMAT_BC2_UNORM_BLOCK", 16, 4, 4,
               note="DXT2 ~ DXT3 com premultiplicação"),
    FormatInfo(D3DFMT_DXT3, "D3DFMT_DXT3", "VK_FORMAT_BC2_UNORM_BLOCK", 16, 4, 4),
    FormatInfo(D3DFMT_DXT4, "D3DFMT_DXT4", "VK_FORMAT_BC3_UNORM_BLOCK", 16, 4, 4,
               note="DXT4 ~ DXT5 com premultiplicação"),
    FormatInfo(D3DFMT_DXT5, "D3DFMT_DXT5", "VK_FORMAT_BC3_UNORM_BLOCK", 16, 4, 4),
    # --- YUV ---
    FormatInfo(D3DFMT_UYVY, "D3DFMT_UYVY", None, 4, 2, 1,
               note="YUV: conversão por software/em shader"),
    FormatInfo(D3DFMT_YUY2, "D3DFMT_YUY2", None, 4, 2, 1,
               note="YUV: conversão por software/em shader"),
    # --- depth/stencil ---
    FormatInfo(D3DFMT_D16_LOCKABLE, "D3DFMT_D16_LOCKABLE", "VK_FORMAT_D16_UNORM", 2),
    FormatInfo(D3DFMT_D32, "D3DFMT_D32", "VK_FORMAT_D32_SFLOAT", 4,
               note="D32 sem stencil; runtime pode preferir D32_SFLOAT_S8_UINT"),
    FormatInfo(D3DFMT_D15S1, "D3DFMT_D15S1", None, 2,
               note="sem equivalente; usa D16_UNORM_S8_UINT ou emulação"),
    FormatInfo(D3DFMT_D16, "D3DFMT_D16", "VK_FORMAT_D16_UNORM", 2),
    FormatInfo(D3DFMT_D24S8, "D3DFMT_D24S8", "VK_FORMAT_D24_UNORM_S8_UINT", 4),
    FormatInfo(D3DFMT_S8_LOCKABLE, "D3DFMT_S8_LOCKABLE", "VK_FORMAT_S8_UINT", 1),
)


def _fourcc(name: str) -> int:
    v = 0
    for i, ch in enumerate(name):
        v |= ord(ch) << (8 * i)
    return v


D3DFMT_BY_NAME = {f.name: f for f in _FORMATS}
D3DFMT_BY_VALUE = {f.d3dfmt: f for f in _FORMATS}


def get_format(d3dfmt: int) -> Optional[FormatInfo]:
    return D3DFMT_BY_VALUE.get(d3dfmt)


def formats_table() -> Dict[str, dict]:
    """Tabela serializável para vkdata/formats.json."""
    return {
        str(f.d3dfmt): {
            "name": f.name,
            "vk_format": f.vk_format,
            "bytes_per_block": f.bytes_per_block,
            "block_width": f.block_width,
            "block_height": f.block_height,
            "note": f.note,
        }
        for f in _FORMATS
    }


def is_depth_format(name: str) -> bool:
    return name.startswith("D3DFMT_D") and "LOCKABLE" not in name
