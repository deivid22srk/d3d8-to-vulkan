"""Testes do mapeamento D3DFMT -> VkFormat."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cli"))

from d8conv.formats import (  # noqa: E402
    D3DFMT_A1R5G5B5, D3DFMT_A8R8G8B8, D3DFMT_DXT1, D3DFMT_DXT5, D3DFMT_P8,
    D3DFMT_R5G6B5, D3DFMT_X8R8G8B8, get_format, formats_table, is_depth_format,
)


def test_backbuffer_formats():
    f = get_format(D3DFMT_A8R8G8B8)
    assert f.vk_format == "VK_FORMAT_B8G8R8A8_UNORM"
    x = get_format(D3DFMT_X8R8G8B8)
    assert x.vk_format == "VK_FORMAT_B8G8R8A8_UNORM"
    assert "A ignorado" in x.note


def test_16bit_formats():
    assert get_format(D3DFMT_R5G6B5).vk_format == "VK_FORMAT_R5G6B5_UNORM_PACK16"
    assert get_format(D3DFMT_A1R5G5B5).vk_format == "VK_FORMAT_B5G5R5A1_UNORM_PACK16"


def test_dxt_blocks():
    d1 = get_format(D3DFMT_DXT1)
    assert d1.vk_format == "VK_FORMAT_BC1_RGBA_UNORM_BLOCK"
    assert d1.block_width == 4 and d1.block_height == 4
    assert d1.bytes_per_block == 8
    d5 = get_format(D3DFMT_DXT5)
    assert d5.vk_format == "VK_FORMAT_BC3_UNORM_BLOCK"
    assert d5.bytes_per_block == 16


def test_palette_has_conversion_note():
    p8 = get_format(D3DFMT_P8)
    assert p8.vk_format == "VK_FORMAT_R8_UINT"
    assert "paleta" in p8.note.lower()


def test_table_serializable_and_depth():
    table = formats_table()
    assert str(D3DFMT_DXT1) in table
    assert is_depth_format("D3DFMT_D24S8")
    assert not is_depth_format("D3DFMT_A8R8G8B8")
