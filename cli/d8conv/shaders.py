"""Extração e conversão de shaders para SPIR-V (subcomando `shaders`).

Fluxo (espelha o runtime do DXVK/d8vk):
1. Localiza bytecode SM1 (arquivos .vsh/.psh/.vso/.pso ou embutido em binários)
2. Para vertex shaders D3D8: aplica a tradução D3D8 -> D3D9-style
   (equivalente a TranslateVertexShader8)
3. Invoca o binário nativo `d8spv` (que usa a MESMA biblioteca dxbc-spirv
   do runtime) para gerar SPIR-V
4. Valida cada .spv com `spirv-val`
5. Grava shaders/*.spv + shaders/manifest.json
"""
from __future__ import annotations

import hashlib
import json
import shutil
import struct
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .dxso import (
    extract_shader_streams, is_vertex_shader, parse_vertex_declaration,
    shader_version, translate_vertex_shader8,
)

SHADER_EXT = {".vsh", ".psh", ".vso", ".pso", ".vsb", ".psb"}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def find_native_tool(explicit: Optional[str] = None) -> Optional[str]:
    if explicit and Path(explicit).is_file():
        return explicit
    here = Path(__file__).resolve().parent.parent.parent / "native" / "build" / "d8spv"
    if here.is_file():
        return str(here)
    which = shutil.which("d8spv")
    return which


def read_shader_tokens(data: bytes, offset: int) -> List[int]:
    """Lê um stream de shader a partir do offset até o token END (0x0000FFFF).

    Limita a 8192 tokens para evitar blobs gigantes de falsos positivos.
    """
    tokens: List[int] = []
    pos = offset
    while pos + 4 <= len(data) and len(tokens) < 8192:
        (tok,) = struct.unpack_from("<I", data, pos)
        tokens.append(tok)
        pos += 4
        if tok == 0x0000FFFF:
            break
    return tokens


def find_spirv_val() -> str:
    """Localiza spirv-val (PATH ou extração Debian sem root)."""
    import os
    which = shutil.which("spirv-val")
    if which:
        return which
    fallback = "/home/z/my-project/tools/spirv/usr/bin/spirv-val"
    if Path(fallback).is_file():
        return fallback
    return "spirv-val"


def _spirv_val_env() -> dict:
    import os
    env = {**os.environ}
    extra = "/home/z/my-project/tools/spirv/usr/lib/x86_64-linux-gnu"
    if Path(extra).is_dir():
        env["LD_LIBRARY_PATH"] = extra + ":" + env.get("LD_LIBRARY_PATH", "")
    return env


def extract_shaders(root: str, out_dir: Path) -> List[dict]:
    """Extrai streams de shader de arquivos do jogo para out_dir/raw/."""
    rootp = Path(root)
    raw = out_dir / "raw"
    raw.mkdir(parents=True, exist_ok=True)

    extracted: List[dict] = []
    seen_offsets: Dict[str, List[int]] = {}

    for path in sorted(rootp.rglob("*")):
        if not path.is_file():
            continue
        name_lower = path.name.lower()
        # ignora as DLLs da camada instalada por `install` (não são do jogo)
        if name_lower in ("d3d8.dll", "d3d9.dll", "dxgi.dll"):
            continue
        suffix = path.suffix.lower()
        try:
            data = path.read_bytes()
        except OSError:
            continue

        rel = str(path.relative_to(rootp))

        # arquivos dedicados: bytecode cru a partir do byte 0
        if suffix in SHADER_EXT and len(data) >= 8:
            tok = struct.unpack_from("<I", data, 0)[0]
            streams = [(0, tok)] if ((tok & 0xFFFF0000) in (0xFFFE0000, 0xFFFF0000)) else []
        else:
            streams = extract_shader_streams(data)

        if not streams:
            continue

        # limita a 64 shaders por arquivo para evitar falsos positivos
        streams = streams[:64]
        seen_offsets[rel] = []

        for off, tok in streams:
            major, minor = shader_version(tok)
            kind = "vertex" if is_vertex_shader(tok) else "pixel"
            tokens = read_shader_tokens(data, off)
            blob = struct.pack(f"<{len(tokens)}I", *tokens)
            name = f"{rel.replace('/', '_')}_{off}_{kind}_{major}{minor}"
            out_file = raw / f"{name}.dxbc"
            out_file.write_bytes(blob)
            seen_offsets[rel].append(off)
            extracted.append({
                "name": name,
                "file": rel,
                "offset": off,
                "token": f"0x{tok:08X}",
                "type": kind,
                "version": f"{major}.{minor}",
                "tokens": len(tokens),
                "raw_file": str(out_file),
                "sha256": _sha256(blob),
                "size_bytes": len(blob),
            })
    return extracted


def translate_and_convert(extracted: List[dict], root: str, out_dir: Path,
                          native_tool: Optional[str] = None,
                          spirv_val: str = "spirv-val",
                          swvp: bool = False) -> Tuple[List[dict], List[dict]]:
    """Traduz D3D8->D3D9 e converte cada shader para SPIR-V.

    Vertex shaders D3D8 precisam da declaração; como bytecode embutido não a
    carrega junto, usamos uma declaração padrão derivada do uso do jogo
    (heurística) — em runtime o jogo passa a declaração real em
    CreateVertexShader. Aqui o pipeline registra a assinatura de entrada
    resultante no manifest.
    """
    tool = find_native_tool(native_tool)
    spv_dir = out_dir / "shaders"
    spv_dir.mkdir(parents=True, exist_ok=True)

    results: List[dict] = []
    warnings: List[dict] = []

    for entry in extracted:
        raw_file = Path(entry["raw_file"])
        data = raw_file.read_bytes()
        tokens = list(struct.unpack(f"<{len(data)//4}I", data))
        name = entry["name"]

        if entry["type"] == "vertex" and entry["version"].startswith("1"):
            # VS D3D9-style já contém dcls (extraídos do jogo D3D9 ou já
            # traduzidos). Para bytecode D3D8 sem dcl, usamos declaração
            # genérica: posição, normal, diffuse, texcoord0-3.
            has_dcl = any((t & 0xFFFF) == 31 and not (t & 0x80000000)
                          for t in tokens[1:-1])
            if not has_dcl:
                generic_decl = [
                    (1 << 29) | 0x00010000,               # STREAM 0
                    (2 << 29) | (3 << 11) | 0,   # REG v0 FLOAT3 (position)
                    (2 << 29) | (3 << 11) | 3,   # REG v3 FLOAT3 (normal)
                    (2 << 29) | (4 << 11) | 5,   # REG v5 D3DCOLOR (diffuse)
                    (2 << 29) | (2 << 11) | 7,   # REG v7 FLOAT2 (tex0)
                    (2 << 29) | (2 << 11) | 8,   # REG v8 FLOAT2 (tex1)
                    (2 << 29) | (2 << 11) | 9,   # REG v9 FLOAT2 (tex2)
                    (2 << 29) | (2 << 11) | 10,  # REG v10 FLOAT2 (tex3)
                    0xFFFFFFFF,
                ]
                tokens, elements, warns = translate_vertex_shader8(
                    generic_decl, tokens, swvp)
                for w in warns:
                    warnings.append({"shader": name, "warning": w})
                raw_file.write_bytes(struct.pack(f"<{len(tokens)}I", *tokens))
                entry["tokens"] = len(tokens)

        if tool is None:
            results.append({**entry, "status": "sem d8spv",
                            "error": "ferramenta nativa não encontrada"})
            continue

        spv_file = spv_dir / f"{name}.spv"
        cmd = [tool, str(raw_file), "-o", str(spv_file), "--name", name]
        if swvp and entry["type"] == "vertex":
            cmd.append("--swvp")
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True,
                                  timeout=120)
            ok = proc.returncode == 0 and spv_file.exists()
            if not ok:
                results.append({**entry, "status": "falha", "error":
                                (proc.stderr or proc.stdout).strip()[-500:]})
                continue
        except (subprocess.TimeoutExpired, OSError) as exc:
            results.append({**entry, "status": "falha", "error": str(exc)})
            continue

        spv = spv_file.read_bytes()
        # validação com spirv-val
        val_status = "nao_validado"
        val_log = ""
        spirv_val = find_spirv_val()
        try:
            pv = subprocess.run([spirv_val, str(spv_file)],
                                capture_output=True, text=True, timeout=60,
                                env=_spirv_val_env())
            val_status = "valido" if pv.returncode == 0 else "invalido"
            val_log = (pv.stderr or "").strip()[-500:]
        except (subprocess.TimeoutExpired, OSError) as exc:
            val_log = str(exc)

        results.append({
            **entry,
            "status": "convertido" if val_status == "valido" else f"convertido ({val_status})",
            "spirv_file": str(spv_file),
            "spirv_sha256": _sha256(spv),
            "spirv_bytes": len(spv),
            "spirv_validation": val_status,
            "spirv_validation_log": val_log,
        })

    return results, warnings


def write_manifest(results: List[dict], out_dir: Path) -> Path:
    manifest = {
        "version": 1,
        "generator": "d8conv/d8spv (dxbc-spirv sm3)",
        "shaders": [
            {
                "name": r["name"],
                "source": {"file": r["file"], "offset": r["offset"],
                           "token": r["token"]},
                "type": r["type"],
                "version": r["version"],
                "tokens": r["tokens"],
                "sha256": r.get("spirv_sha256"),
                "file": r.get("spirv_file"),
                "bytes": r.get("spirv_bytes"),
                "validation": r.get("spirv_validation"),
                "status": r["status"],
                "error": r.get("error"),
            }
            for r in results
        ],
    }
    path = out_dir / "shaders" / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return path


def summarize(results: List[dict]) -> dict:
    total = len(results)
    ok = sum(1 for r in results if r.get("spirv_validation") == "valido")
    failed = sum(1 for r in results if r["status"].startswith("falha"))
    return {"total": total, "validados": ok, "falhas": failed,
            "outros": total - ok - failed}
