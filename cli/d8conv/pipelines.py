"""Geração dos dados Vulkan (layouts, pipelines, samplers) a partir da
análise D3D8.

Os JSONs refletem o modelo de recursos do DXVK/dxbc-spirv (módulo sm3):
- CBV  : registradores de constantes cN (binding = N, set 0)
- SRV  : texturas tN (binding = N, set 0, mapeado pelo d8spv)
- Samplers independentes (modelo D3D9/DXVK moderno usa sampler dinâmico).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Tuple

from .formats import formats_table


def _sha1(obj) -> str:
    return hashlib.sha1(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:12]


# ------------------------------------------------------- descriptor layouts --

def build_descriptor_layouts(shader_manifest: List[dict]) -> Dict[str, dict]:
    """Constrói VkDescriptorSetLayout-like para cada shader do manifest.

    Cada shader tem set 0 com: CBV (cN), SRV (tN), samplers (implícitos).
    """
    layouts: Dict[str, dict] = {}
    for entry in shader_manifest:
        name = entry["name"]
        stage = ("VK_SHADER_STAGE_VERTEX_BIT"
                 if entry.get("type") == "vertex"
                 else "VK_SHADER_STAGE_FRAGMENT_BIT")
        bindings: List[dict] = []

        for i, cbv in enumerate(entry.get("constant_buffers", [])):
            bindings.append({
                "binding": cbv["binding"],
                "descriptor_type": "VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER",
                "descriptor_count": 1,
                "stage_flags": entry["stage"],
                "register": f"c{cbv['binding']}",
            })

        for srv in entry.get("textures", []):
            bindings.append({
                "binding": srv["binding"],
                "descriptor_type": "VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE",
                "descriptor_count": 1,
                "stage_flags": entry["stage"],
                "register": f"t{srv['binding']}",
            })

        for sampler in entry.get("samplers", []):
            bindings.append({
                "binding": sampler["binding"],
                "descriptor_type": "VK_DESCRIPTOR_TYPE_SAMPLER",
                "descriptor_count": 1,
                "stage_flags": entry["stage"],
                "register": f"s{samplers_idx(sampler)}",
            })

        if not bindings:
            bindings = []

        key = f"dsl_{stage.split('_')[1].lower()}_{name}"
        layouts[key] = {
            "source_shader": name,
            "stage": stage,
            "flags": 0,
            "bindings": bindings,
            "hash": _sha1(bindings),
        }
    return layouts


def samplers_idx(s: dict) -> int:
    return int(s.get("binding", 0))


def build_pipeline_layouts(descriptor_layouts: Dict[str, dict]) -> Dict[str, dict]:
    """Um pipeline layout por layout de descriptor (set 0 único, sem push
    constants para SM1)."""
    layouts: Dict[str, dict] = {}
    for key, dsl in descriptor_layouts.items():
        layouts[f"pl_{key.replace('dsl_', '')}"] = {
            "set_layouts": [key],
            "push_constant_ranges": [],
            "hash": _sha1(dsl),
        }
    return layouts


# ---------------------------------------------------------------- samplers --

D3DTEXF_POINT, D3DTEXF_LINEAR, D3DTEXF_ANISOTROPIC = 1, 2, 3
D3DTADDRESS_WRAP, D3DTADDRESS_MIRROR, D3DTADDRESS_CLAMP = 1, 2, 3
D3DTADDRESS_BORDER, D3DTADDRESS_MIRRORONCE = 4, 5

_ADDRESS_MODE = {
    D3DTADDRESS_WRAP: "VK_SAMPLER_ADDRESS_MODE_REPEAT",
    D3DTADDRESS_MIRROR: "VK_SAMPLER_ADDRESS_MODE_MIRRORED_REPEAT",
    D3DTADDRESS_CLAMP: "VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE",
    D3DTADDRESS_BORDER: "VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_BORDER",
    D3DTADDRESS_MIRRORONCE: "VK_SAMPLER_ADDRESS_MODE_MIRROR_CLAMP_TO_EDGE",
}


def default_samplers() -> Dict[str, dict]:
    """Samplers D3D8 padrão (D3DSAMP_*): filtragem bilinear, wrap."""
    out = {}
    for stage in range(8):
        key = f"sampler_{stage}"
        out[key] = {
            "stage": stage,
            "min_filter": "VK_FILTER_LINEAR",
            "mag_filter": "VK_FILTER_LINEAR",
            "mipmap_mode": "VK_SAMPLER_MIPMAP_MODE_LINEAR",
            "address_mode_u": _ADDRESS_MODE[D3DTADDRESS_WRAP],
            "address_mode_v": _ADDRESS_MODE[D3DTADDRESS_WRAP],
            "address_mode_w": _ADDRESS_MODE[D3DTADDRESS_WRAP],
            "max_anisotropy": 16.0,
            "mip_lod_bias": 0.0,
            "max_lod": 65535.0,
            "compare_enable": False,
            "border_color": "VK_BORDER_COLOR_FLOAT_OPAQUE_BLACK",
            "unnormalized_coordinates": False,
        }
    return out


# ---------------------------------------------------------------- pipelines --

@dataclass
class PipelineState:
    """Estado gráfico derivado de render states D3D8 observados/defaults."""
    name: str
    vertex_shader: Optional[str] = None
    pixel_shader: Optional[str] = None
    vertex_input: List[dict] = field(default_factory=list)
    topology: str = "VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST"
    fill_mode: str = "VK_POLYGON_MODE_FILL"
    cull_mode: str = "VK_CULL_MODE_NONE"
    front_face: str = "VK_FRONT_FACE_COUNTER_CLOCKWISE"
    blend_enable: bool = False
    blend_src_color: str = "VK_BLEND_FACTOR_ONE"
    blend_dst_color: str = "VK_BLEND_FACTOR_ZERO"
    blend_src_alpha: str = "VK_BLEND_FACTOR_ONE"
    blend_dst_alpha: str = "VK_BLEND_FACTOR_ZERO"
    blend_op: str = "VK_BLEND_OP_ADD"
    depth_test: bool = False
    depth_write: bool = False
    depth_compare: str = "VK_COMPARE_OP_LESS"
    stencil_test: bool = False
    color_format: str = "VK_FORMAT_B8G8R8A8_UNORM"
    depth_format: Optional[str] = None
    sample_count: int = 1
    dynamic_states: List[str] = field(default_factory=lambda: [
        "VK_DYNAMIC_STATE_VIEWPORT",
        "VK_DYNAMIC_STATE_SCISSOR",
        "VK_DYNAMIC_STATE_LINE_WIDTH",
        "VK_DYNAMIC_STATE_DEPTH_BIAS",
        "VK_DYNAMIC_STATE_BLEND_CONSTANTS",
        "VK_DYNAMIC_STATE_STENCIL_REFERENCE",
    ])

    def to_json(self) -> dict:
        d = asdict(self)
        d["hash"] = _sha1({k: v for k, v in d.items() if k != "name"})
        return d


def build_default_pipeline(name: str = "ffp_default",
                           vertex_input: Optional[List[dict]] = None,
                           depth_format: Optional[str] = None,
                           blending: bool = False) -> PipelineState:
    st = PipelineState(
        name=name,
        vertex_input=vertex_input or [],
        depth_format=depth_format,
        blend_enable=blending,
    )
    if blending:
        st.blend_src_color = st.blend_src_alpha = "VK_BLEND_FACTOR_SRC_ALPHA"
        st.blend_dst_color = st.blend_dst_alpha = "VK_BLEND_FACTOR_INV_SRC_ALPHA"
    return st


def vertex_input_from_elements(elements: List[dict]) -> List[dict]:
    """Converte elementos de declaração D3D8 (parseados por dxso.py) para a
    cadeia VkVertexInputBindingDescription + AttributeDescription."""
    if not elements:
        return []
    by_stream: Dict[int, dict] = {}
    bindings: List[dict] = []
    attrs: List[dict] = []
    location = 0
    for el in elements:
        stream = el["stream"]
        if stream not in by_stream:
            binding_index = len(by_stream)
            by_stream[stream] = binding_index
            bindings.append({
                "binding": binding_index,
                "stride": _stream_stride(elements, stream),
                "input_rate": "VK_VERTEX_INPUT_RATE_VERTEX",
            })
        attrs.append({
            "location": location,
            "binding": by_stream[stream],
            "offset": el["offset"],
            "format": _decl_type_vk_format(el["type"]),
        })
        location += 1
    return [{"bindings": bindings, "attributes": attrs}]


def _stream_stride(elements: List[dict], stream: int) -> int:
    last = max((el for el in elements if el["stream"] == stream),
               key=lambda e: e["offset"], default=None)
    if not last:
        return 0
    sizes = {0: 4, 1: 8, 2: 12, 3: 16, 4: 4, 5: 4, 6: 8, 7: 8}
    return last["offset"] + sizes.get(last["type"], 0)


def _decl_type_vk_format(t: int) -> str:
    return {
        0: "VK_FORMAT_R32_SFLOAT",          # FLOAT1
        1: "VK_FORMAT_R32G32_SFLOAT",       # FLOAT2
        2: "VK_FORMAT_R32G32B32_SFLOAT",    # FLOAT3
        3: "VK_FORMAT_R32G32B32A32_SFLOAT", # FLOAT4
        4: "VK_FORMAT_B8G8R8A8_UNORM",      # D3DCOLOR
        5: "VK_FORMAT_R8G8B8A8_UINT",       # UBYTE4
        6: "VK_FORMAT_R16G16_SSCALED",      # SHORT2
        7: "VK_FORMAT_R16G16B16A16_SSCALED",# SHORT4
    }.get(t, "VK_FORMAT_R32G32B32A32_SFLOAT")


def build_formats_json() -> dict:
    return formats_table()
