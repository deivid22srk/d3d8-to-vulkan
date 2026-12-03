"""Análise estática de um jogo D3D8.

- Parses de PE (imports/exports) com pefile
- Detecção de uso de D3D8 (d3d8.dll, Direct3DCreate8, d3d8thk)
- Varredura de bytecode de shaders embutido (tokens de versão SM1-3)
- Varredura de assets (DDS, paletizados, streams RenderWare .rws/.stream)
- Modos de vídeo declarados nos recursos
"""
from __future__ import annotations

import os
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

try:
    import pefile
    _HAS_PEFILE = True
except ImportError:  # pragma: no cover
    _HAS_PEFILE = False

from .dxso import extract_shader_streams, shader_version


D3D8_IMPORT_HINTS = ("d3d8.dll", "d3d8thk.dll", "ddraw.dll", "dinput.dll",
                     "dinput8.dll", "dsound.dll", "dxdiag.dll")
FUNCTION_HINTS = ("Direct3DCreate8", "Direct3DCreate",)


@dataclass
class ExeInfo:
    path: str
    arch: str = "unknown"           # x86 / x64
    imports: List[str] = field(default_factory=list)
    d3d8_api: bool = False
    direct3d_create8: bool = False
    d3d8thk: bool = False
    overlay_direct3d8: bool = False  # substituto deve ir na pasta local
    notes: List[str] = field(default_factory=list)


@dataclass
class GameInfo:
    root: str
    executables: List[ExeInfo] = field(default_factory=list)
    main_exe: Optional[str] = None
    shaders: List[dict] = field(default_factory=list)
    textures: List[dict] = field(default_factory=list)
    audio_modules: List[str] = field(default_factory=list)
    engine_guess: str = "desconhecida"
    notes: List[str] = field(default_factory=list)


def _pe_arch(pe) -> str:
    machine = pe.FILE_HEADER.Machine
    return {0x14C: "x86", 0x8664: "x64"}.get(machine, f"0x{machine:04X}")


def analyze_executable(path: Path) -> ExeInfo:
    info = ExeInfo(path=str(path))
    if not _HAS_PEFILE:
        info.notes = ["pefile indisponível — análise de imports limitada"]
        data = path.read_bytes()
        # fallback ingênuo: nomes de DLL em texto
        for dll in D3D8_IMPORT_HINTS:
            if dll.encode("ascii", "ignore") in data:
                info.imports.append(dll)
        info.d3d8_api = any("d3d8" in i for i in info.imports)
        return info

    try:
        pe = pefile.PE(str(path), fast_load=True)
        pe.parse_data_directories(
            directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
                          pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXPORT"]])
    except Exception as exc:  # pragma: no cover
        info.notes.append(f"PE inválido: {exc}")
        return info

    info.arch = _pe_arch(pe)
    for entry in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
        dll = entry.dll.decode("ascii", "ignore").lower()
        info.imports.append(dll)
        if dll == "d3d8.dll":
            info.d3d8_api = True
        if dll == "d3d8thk.dll":
            info.d3d8thk = True
        for func in entry.imports:
            name = (func.name or b"").decode("ascii", "ignore")
            if name in FUNCTION_HINTS:
                info.direct3d_create8 = name == "Direct3DCreate8"

    # Direct3DCreate8 resolvido dinamicamente (GetProcAddress)?
    if not info.direct3d_create8:
        try:
            blob = path.read_bytes()
            if b"Direct3DCreate8" in blob:
                info.direct3d_create8 = True
                info.d3d8_api = True
                info.notes.append("Direct3DCreate8 resolvido dinamicamente (GetProcAddress)")
        except OSError:
            pass
    pe.close()
    return info


def scan_for_shaders(root: Path, max_file_size: int = 256 * 1024 * 1024) -> List[dict]:
    """Varre arquivos binários por streams de shader SM1-3."""
    results: List[dict] = []
    skip_ext = {".png", ".jpg", ".jpeg", ".bmp", ".wav", ".mp3", ".htm",
                ".html", ".txt", ".url", ".ico", ".bat", ".md"}
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() in skip_ext:
            continue
        if path.stat().st_size > max_file_size:
            continue
        try:
            data = path.read_bytes()
        except OSError:
            continue
        streams = extract_shader_streams(data)
        for off, tok in streams:
            major, minor = shader_version(tok)
            kind = "vertex" if (tok & 0xFFFF0000) == 0xFFFE0000 else "pixel"
            results.append({
                "file": str(path.relative_to(root)),
                "offset": off,
                "token": f"0x{tok:08X}",
                "type": kind,
                "version": f"{major}.{minor}",
                "size_bytes": 0,  # preenchido ao extrair
            })
    return results


def scan_for_textures(root: Path) -> List[dict]:
    """Identifica texturas: arquivos DDS e extensões de assets conhecidas."""
    results: List[dict] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        entry: Optional[dict] = None
        if suffix == ".dds":
            entry = {"file": str(path.relative_to(root)), "kind": "DDS"}
        elif suffix in (".png", ".tga", ".bmp"):
            entry = {"file": str(path.relative_to(root)), "kind": "imagem"}
        if entry:
            try:
                if path.stat().st_size >= 128 and suffix == ".dds":
                    head = path.read_bytes()[:128]
                    if head[:4] == b"DDS ":
                        fmt = struct.unpack_from("<I", head, 84)[0]
                        w, h = struct.unpack_from("<II", head, 12)
                        entry.update({"width": w, "height": h, "fourcc_or_fmt": fmt})
                elif suffix == ".png":
                    head = path.read_bytes()[:33]
                    if head[:8] == b"\x89PNG\r\n\x1a\n":
                        w, h = struct.unpack_from(">II", head, 16)
                        entry.update({"width": w, "height": h})
            except (OSError, struct.error):
                pass
            results.append(entry)
    return results


def guess_engine(root: Path, main: Optional[ExeInfo]) -> str:
    texts = 0
    rws = 0
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        sfx = path.suffix.lower()
        if sfx == ".rws":
            rws += 1
        if sfx == ".stream":
            texts += 1
    if main and any("bink" in i for i in main.imports):
        return "engine própria com Bink Video (streams RenderWare)" if rws \
            else "engine própria com Bink Video"
    if rws:
        return "streams RenderWare (.rws)"
    return "desconhecida"


def analyze_game(root: str) -> GameInfo:
    rootp = Path(root)
    if not rootp.is_dir():
        raise FileNotFoundError(root)

    info = GameInfo(root=str(rootp))
    exes = [p for p in rootp.rglob("*.exe") if p.is_file()]
    for exe in exes:
        info.executables.append(analyze_executable(exe))

    # exe principal: maior exe com d3d8 ou, na falta, o maior
    d3d8_exes = [e for e in info.executables if e.d3d8_api]
    if d3d8_exes:
        info.main_exe = max(d3d8_exes, key=lambda e: os.path.getsize(e.path)).path
    elif info.executables:
        info.main_exe = max(info.executables, key=lambda e: os.path.getsize(e.path)).path
    else:
        info.notes.append("Nenhum executável encontrado")

    info.shaders = scan_for_shaders(rootp)
    info.textures = scan_for_textures(rootp)

    for path in rootp.rglob("*"):
        if path.suffix.lower() in (".rws",) and "Audio" in str(path):
            info.audio_modules.append(str(path.relative_to(rootp)))

    main = next((e for e in info.executables if e.path == info.main_exe), None)
    info.engine_guess = guess_engine(rootp, main)

    if main:
        if main.d3d8_api:
            info.notes.append("Importa d3d8.dll: instalar substituto na pasta do executável")
        elif main.direct3d_create8:
            info.notes.append("Usa Direct3DCreate8 dinamicamente: substituto na pasta local")
        else:
            info.notes.append("Nenhum uso direto de D3D8 detectado no exe principal")
    return info


def to_json(info: GameInfo) -> dict:
    return {
        "root": info.root,
        "main_exe": info.main_exe,
        "engine": info.engine_guess,
        "executables": [
            {
                "path": e.path,
                "arch": e.arch,
                "imports": e.imports,
                "d3d8_api": e.d3d8_api,
                "direct3d_create8": e.direct3d_create8,
                "d3d8thk": e.d3d8thk,
                "notes": e.notes,
            }
            for e in info.executables
        ],
        "shaders_found": info.shaders,
        "textures_found": info.textures,
        "audio_modules": info.audio_modules,
        "notes": info.notes,
    }
