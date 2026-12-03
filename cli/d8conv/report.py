"""Geração do vkdata/report.md e do relatório consolidado."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional


def build_report(game_info: dict, shaders: List[dict], shader_summary: dict,
                 layouts: Dict[str, dict], pipelines: List[dict],
                 warnings: List[dict], capture: Optional[dict],
                 validation: Optional[dict], vkdata_note: str) -> str:
    lines: List[str] = []
    ap = lines.append

    ap("# Relatório de conversão D3D8 → Vulkan")
    ap("")
    ap(f"Jogo: `{game_info.get('main_exe', 'desconhecido')}` — engine: "
       f"{game_info.get('engine', 'desconhecida')}")
    ap("")

    ap("## Executáveis analisados")
    ap("")
    ap("| Exe | Arquitetura | D3D8 | Direct3DCreate8 |")
    ap("|---|---|---|---|")
    for e in game_info.get("executables", []):
        ap(f"| {Path(e['path']).name} | {e['arch']} | {e['d3d8_api']} | "
           f"{e['direct3d_create8']} |")
    ap("")

    ap("## Shaders")
    ap("")
    ap(f"- Streams encontrados: **{shader_summary.get('total', 0)}**")
    ap(f"- Convertidos e validados (spirv-val): **{shader_summary.get('validados', 0)}**")
    ap(f"- Falhas: **{shader_summary.get('falhas', 0)}**")
    ap("")
    if shaders:
        ap("| Shader | Tipo | Versão | Status | Validação |")
        ap("|---|---|---|---|---|")
        for s in shaders[:60]:
            ap(f"| {s['name']} | {s['type']} | {s['version']} | "
               f"{s['status']} | {s.get('spirv_validation', '—')} |")
        if len(shaders) > 60:
            ap(f"| … ({len(shaders) - 60} restantes no manifest.json) | | | | |")
    else:
        ap("Nenhum shader programável encontrado — o jogo usa apenas função "
           "fixa (típico de jogos 2007); a camada de tradução gera as variantes "
           "FFP em runtime a partir dos templates compilados no d3d9.dll do DXVK.")
    ap("")

    ap("## Dados Vulkan gerados")
    ap("")
    ap(vkdata_note)
    ap("")

    ap("## Layouts de descriptor gerados")
    ap("")
    ap(f"- `{len(layouts)}` layout(s) de descriptor set (ver descriptor_layouts.json)")
    ap("")

    ap("## Pipelines")
    ap("")
    ap("| Pipeline | Topology | Cull | Blend | Depth |")
    ap("|---|---|---|---|---|")
    for p in pipelines[:40]:
        ap(f"| {p['name']} | {p['topology'].replace('VK_PRIMITIVE_TOPOLOGY_', '')} | "
           f"{p['cull_mode'].replace('VK_CULL_MODE_', '')} | "
           f"{p['blend_enable']} | {p['depth_test']} |")
    ap("")

    if warnings:
        ap("## Avisos de tradução")
        ap("")
        for w in warnings[:40]:
            ap(f"- {w.get('shader', '?')}: {w.get('warning', '')}")
        ap("")

    if capture:
        ap("## Captura em runtime")
        ap("")
        ap(f"- returncode: {capture.get('returncode')}")
        cache = capture.get("dxvk_cache")
        ap(f"- cache de pipelines: {cache or 'nenhum .dxvk-cache produzido'}")
        ap("")

    if validation:
        ap("## Validation layers")
        ap("")
        ap(f"- Erros reportados: **{validation.get('validation_error_count', 0)}**")
        for err in validation.get("validation_errors", [])[:20]:
            ap(f"  - `{err[:200]}`")
        ap("")

    ap("## Limitações")
    ap("")
    ap("- O que é convertido offline: bytecode de shaders (SM1 → SPIR-V "
       "via dxbc-spirv), layouts de descriptor/pipeline, mapeamento de "
       "formatos, samplers e estado de pipeline derivado da análise estática.")
    ap("- O que é traduzido em runtime: estado de função fixa (iluminação, "
       "texture stages, fog, transformações) e pipelines completos conforme o "
       "jogo seta render states; caches de pipeline (VkPipelineCache) só "
       "podem ser serializados por um device Vulkan real — o warmup coleta o "
       "cache interno da DXVK (.dxvk-cache).")
    return "\n".join(lines)
