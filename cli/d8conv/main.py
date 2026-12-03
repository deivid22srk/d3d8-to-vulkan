"""CLI principal da d8conv.

Subcomandos:
  analyze   <pasta_do_jogo>            analisa imports, shaders, texturas
  install   <pasta_do_jogo>            instala a camada de tradução
  shaders   <pasta_do_jogo> [-o out]   extrai e converte shaders p/ SPIR-V
  capture   <exe>                      roda com logging DXVK + coleta cache
  warmup    <exe>                      aquece caches de pipeline
  validate  <exe>                      roda com validation layers
  all       <pasta_do_jogo>            fluxo completo -> vkdata/
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__
from .analyze import analyze_game, to_json
from .formats import formats_table
from .pipelines import (
    build_default_pipeline, build_descriptor_layouts, build_formats_json,
    build_pipeline_layouts, default_samplers, vertex_input_from_elements,
)
from .report import build_report
from .runtime import collect_dxvk_cache, run_game, validate_run
from .shaders import extract_shaders, summarize, translate_and_convert, write_manifest


def cmd_analyze(args) -> int:
    info = analyze_game(args.game_root)
    data = to_json(info)
    print(json.dumps(data, indent=2, ensure_ascii=False))
    if args.out:
        Path(args.out).write_text(json.dumps(data, indent=2, ensure_ascii=False),
                                  encoding="utf-8")
    return 0


def cmd_install(args) -> int:
    from .install import install
    result = install(args.game_root, args.artifacts, args.engine, args.exe)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _prepare_out(args) -> Path:
    out = Path(args.out) if args.out else Path("vkdata")
    out.mkdir(parents=True, exist_ok=True)
    return out


def cmd_shaders(args) -> int:
    out = _prepare_out(args)
    extracted = extract_shaders(args.game_root, out)
    results, warnings = translate_and_convert(
        extracted, args.game_root, out,
        native_tool=args.d8spv, swvp=args.swvp)
    manifest = write_manifest(results, out)
    summary = summarize(results)
    print(json.dumps({"summary": summary,
                      "manifest": str(manifest)}, indent=2))
    return 0


def _run_variant(args, extra_env) -> dict:
    return run_game(args.exe, args.workdir, args.timeout, extra_env,
                    wine=args.wine, wine_prefix=args.wine_prefix,
                    lavapipe_icd=args.lavapipe_icd)


def cmd_capture(args) -> int:
    out = _prepare_out(args)
    env = {
        "DXVK_LOG_LEVEL": "debug",
        "DXVK_LOG_PATH": str(out),
        "DXVK_STATE_CACHE": "1",
    }
    res = _run_variant(args, env)
    log = out / "dxvk.log"
    caches = collect_dxvk_cache(args.workdir or str(Path(args.exe).parent), out)
    log.write_text(f"--- STDOUT ---\n{res['stdout']}\n--- STDERR ---\n{res['stderr']}",
                   encoding="utf-8")
    print(json.dumps({"returncode": res["returncode"],
                      "log": str(log), "dxvk_cache": caches or None},
                     indent=2))
    return 0


def cmd_warmup(args) -> int:
    out = _prepare_out(args)
    env = {"DXVK_STATE_CACHE": "1", "DXVK_LOG_LEVEL": "info"}
    res = _run_variant(args, env)
    caches = collect_dxvk_cache(args.workdir or str(Path(args.exe).parent), out)
    print(json.dumps({"returncode": res["returncode"],
                      "warmup_cache": caches or None,
                      "note": "o .dxvk-cache é pré-aquecido com as variantes "
                              "de pipeline usadas na sessão"},
                     indent=2))
    return 0


def cmd_validate(args) -> int:
    out = _prepare_out(args)
    res = validate_run(args.exe, args.workdir, args.timeout, args.wine,
                       args.wine_prefix, args.lavapipe_icd, args.layer_path)
    (out / "validation.log").write_text(
        f"--- STDOUT ---\n{res['stdout']}\n--- STDERR ---\n{res['stderr']}",
        encoding="utf-8")
    print(json.dumps({"returncode": res["returncode"],
                      "validation_error_count": res["validation_error_count"],
                      "errors": res["validation_errors"][:20],
                      "log": str(out / "validation.log")}, indent=2))
    return res["returncode"] if res["returncode"] in (0, 1) else 0


def cmd_all(args) -> int:
    out = _prepare_out(args)
    root = args.game_root

    # 1. análise
    info = analyze_game(root)
    info_json = to_json(info)
    (out / "analysis.json").write_text(
        json.dumps(info_json, indent=2, ensure_ascii=False), encoding="utf-8")

    # 2. install (se houver artefatos disponíveis)
    install_result = None
    try:
        from .install import install
        install_result = install(root, args.artifacts, args.engine, args.exe)
    except Exception as exc:
        install_result = {"error": str(exc)}

    # 3. shaders
    extracted = extract_shaders(root, out)
    results, warnings = translate_and_convert(
        extracted, root, out, native_tool=args.d8spv, swvp=args.swvp)
    manifest = write_manifest(results, out)
    summary = summarize(results)

    # 4. layouts / pipelines / samplers / formats
    descriptor_layouts = build_descriptor_layouts(manifest_to_list(manifest))
    pipeline_layouts = build_pipeline_layouts(descriptor_layouts)
    samplers = default_samplers()
    formats = build_formats_json()

    default_vertex_input = []
    if results and results[0]["type"] == "vertex":
        default_vertex_input = vertex_input_from_elements([])
    pipelines = [
        build_default_pipeline("ffp_default", default_vertex_input).to_json(),
        build_default_pipeline("ffp_alpha_blend", default_vertex_input,
                               blending=True).to_json(),
        build_default_pipeline("ffp_depth", default_vertex_input,
                               depth_format="VK_FORMAT_D24_UNORM_S8_UINT").to_json(),
        build_default_pipeline("ffp_depth_alpha", default_vertex_input,
                               depth_format="VK_FORMAT_D24_UNORM_S8_UINT",
                               blending=True).to_json(),
    ]

    (out / "descriptor_layouts.json").write_text(
        json.dumps(descriptor_layouts, indent=2), encoding="utf-8")
    (out / "pipeline_layouts.json").write_text(
        json.dumps(pipeline_layouts, indent=2), encoding="utf-8")
    (out / "samplers.json").write_text(
        json.dumps(samplers, indent=2), encoding="utf-8")
    (out / "formats.json").write_text(
        json.dumps(formats, indent=2), encoding="utf-8")
    pdir = out / "pipelines"
    pdir.mkdir(exist_ok=True)
    for p in pipelines:
        (pdir / f"{p['name']}.json").write_text(
            json.dumps(p, indent=2), encoding="utf-8")

    # 5. capture + warmup + validate (somente se o exe foi informado)
    capture = validation = None
    exe = args.exe or info_json.get("main_exe")
    if exe and Path(exe).is_file():
        wdir = args.workdir or str(Path(exe).parent)
        cap_env = {"DXVK_LOG_LEVEL": "debug", "DXVK_LOG_PATH": str(out),
                   "DXVK_STATE_CACHE": "1"}
        cap = run_game(exe, wdir, args.timeout, cap_env, wine=args.wine,
                       wine_prefix=args.wine_prefix,
                       lavapipe_icd=args.lavapipe_icd)
        caches = collect_dxvk_cache(wdir, out)
        capture = {"returncode": cap["returncode"], "dxvk_cache": caches or None}

        val = validate_run(exe, wdir, args.timeout, args.wine,
                           args.wine_prefix, args.lavapipe_icd, args.layer_path)
        validation = {"returncode": val["returncode"],
                      "validation_error_count": val["validation_error_count"],
                      "validation_errors": val["validation_errors"]}
        (out / "validation.log").write_text(
            f"--- STDOUT ---\n{val['stdout']}\n--- STDERR ---\n{val['stderr']}",
            encoding="utf-8")

    # 6. report.md
    note = (
        "- `shaders/*.spv`: SPIR-V gerado offline pelo d8spv (dxbc-spirv/sm3), "
        "validado com spirv-val.\n"
        "- `shaders/manifest.json`: origem, hashes e assinaturas.\n"
        "- `descriptor_layouts.json` / `pipeline_layouts.json`: layouts "
        "derivados do modelo de recursos do DXVK (SM1: CBV cN, SRV tN).\n"
        "- `pipelines/*.json`: estado gráfico VkGraphicsPipelineCreateInfo-like "
        "para combos comuns (função fixa sem/profundidade/blend).\n"
        "- `samplers.json`, `formats.json`: samplers padrão D3D8 e mapa "
        "D3DFMT → VkFormat.\n"
        "- `pipeline_cache.dxvk-cache`: cache interno da DXVK coletado no "
        "warmup (quando o jogo roda no ambiente local)."
    )
    report = build_report(info_json, results, summary, descriptor_layouts,
                          pipelines, warnings, capture, validation, note)
    (out / "report.md").write_text(report, encoding="utf-8")

    print(json.dumps({
        "vkdata": str(out),
        "shaders": summary,
        "layouts": len(descriptor_layouts),
        "pipelines": len(pipelines),
        "install": install_result,
        "capture": capture,
        "validation": validation,
    }, indent=2, ensure_ascii=False))
    return 0


def manifest_to_list(manifest_path: Path) -> List[dict]:
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        return data.get("shaders", [])
    except (OSError, json.JSONDecodeError):
        return []


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="d8conv",
        description="Ferramenta de conversão D3D8 → Vulkan (baseada em d8vk/DXVK)")
    p.add_argument("--version", action="version", version=__version__)

    sub = p.add_subparsers(dest="cmd", required=True)

    pa = sub.add_parser("analyze", help="analisa o jogo")
    pa.add_argument("game_root")
    pa.add_argument("-o", "--out", help="grava analysis.json")
    pa.set_defaults(func=cmd_analyze)

    pi = sub.add_parser("install", help="instala a camada de tradução")
    pi.add_argument("game_root")
    pi.add_argument("--artifacts", help="diretório de artefatos (dxvk/d8vk)")
    pi.add_argument("--engine", default="dxvk", choices=["dxvk", "d8vk"])
    pi.add_argument("--exe", help="exe alvo (padrão: detectado)")
    pi.set_defaults(func=cmd_install)

    ps = sub.add_parser("shaders", help="extrai e converte shaders para SPIR-V")
    ps.add_argument("game_root")
    ps.add_argument("-o", "--out", default="vkdata")
    ps.add_argument("--d8spv", help="caminho do binário d8spv")
    ps.add_argument("--swvp", action="store_true", help="limites SWVP p/ VS")
    ps.set_defaults(func=cmd_shaders)

    for name, help_txt, func in (
            ("capture", "roda o jogo com logging DXVK e coleta cache", cmd_capture),
            ("warmup", "aquece caches de pipeline", cmd_warmup),
            ("validate", "roda com validation layers", cmd_validate)):
        pr = sub.add_parser(name, help=help_txt)
        pr.add_argument("exe")
        pr.add_argument("--workdir")
        pr.add_argument("--timeout", type=int, default=30)
        pr.add_argument("--wine", default=None)
        pr.add_argument("--wine-prefix", default=None)
        pr.add_argument("--lavapipe-icd", default=None)
        pr.add_argument("--layer-path", default=None)
        pr.add_argument("-o", "--out", default="vkdata")
        pr.set_defaults(func=func)
    # wine default resolvido em runtime
    from .runtime import WINE_DEFAULT
    for name in ("capture", "warmup", "validate"):
        sub.choices[name].set_defaults(wine=WINE_DEFAULT)

    pall = sub.add_parser("all", help="fluxo completo de ponta a ponta")
    pall.add_argument("game_root")
    pall.add_argument("-o", "--out", default="vkdata")
    pall.add_argument("--d8spv")
    pall.add_argument("--swvp", action="store_true")
    pall.add_argument("--artifacts")
    pall.add_argument("--engine", default="dxvk", choices=["dxvk", "d8vk"])
    pall.add_argument("--exe", help="exe para capture/warmup/validate")
    pall.add_argument("--workdir")
    pall.add_argument("--timeout", type=int, default=30)
    pall.add_argument("--wine", default=None)
    pall.add_argument("--wine-prefix", default=None)
    pall.add_argument("--lavapipe-icd", default=None)
    pall.add_argument("--layer-path", default=None)
    pall.set_defaults(func=cmd_all, wine=WINE_DEFAULT)

    return p


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "wine", None):
        from .runtime import WINE_DEFAULT
        args.wine = WINE_DEFAULT
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
