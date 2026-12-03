"""Instalação da camada de tradução no jogo (subcomando `install`).

- Copia d3d8.dll/d3d9.dll/dxgi.dll da arquitetura correta (artifacts/)
- Grava dxvk.conf com opções recomendadas para jogos D3D8
- Detecta loader (Wine -> DLL overrides; Windows -> pasta local é suficiente)
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Optional

from .analyze import analyze_game, GameInfo

DEFAULT_CONF = """\
# dxvk.conf gerado por d8conv install — ajustes recomendados p/ D3D8
dxgi.maxDeviceMemory = 0
dxgi.maxSharedMemory = 0
d3d9.presentInterval = -1
d3d9.floatEmulation = True
d3d9.swvpFloatEmulation = True
d3d9.maxFrameLatency = 1
d3d9.enableDialogMode = False
# HUD opcional: DXVK_HUD=full / 1
# dxvk.hud = fps,devinfo
"""


def find_artifacts(artifacts_root: Optional[str], engine: str, arch: str) -> Optional[Path]:
    """Localiza DLLs compiladas (DXVK 3.x ou d8vk 2.3.1)."""
    candidates = []
    if artifacts_root:
        base = Path(artifacts_root)
    else:
        base = Path(__file__).resolve().parent.parent.parent / "artifacts"
        if not base.is_dir():
            return None
    if (base / f"dxvk-3.2.0/{'x86' if arch == 'x86' else 'x64'}").is_dir():
        candidates.append(base / f"dxvk-3.2.0/{'x86' if arch == 'x86' else 'x64'}")
    if (base / f"d8vk-2.3.1/{'x86' if arch == 'x86' else 'x64'}").is_dir():
        candidates.append(base / f"d8vk-2.3.1/{'x86' if arch == 'x86' else 'x64'}")
    return candidates[0] if candidates else None


def install(game_root: str, artifacts_root: Optional[str] = None,
            engine: str = "dxvk", exe_path: Optional[str] = None) -> dict:
    root = Path(game_root)
    info = analyze_game(str(root))

    target_exe = Path(exe_path) if exe_path else (
        Path(info.main_exe) if info.main_exe else None)
    if target_exe is None:
        raise FileNotFoundError("Nenhum executável principal para instalar")

    arch = "x86" if target_exe.suffix.lower() == ".exe" else "x64"
    try:
        import pefile
        pe = pefile.PE(str(target_exe), fast_load=True)
        arch = "x86" if pe.FILE_HEADER.Machine == 0x14C else "x64"
        pe.close()
    except Exception:
        pass

    src = find_artifacts(artifacts_root, engine, arch)
    if src is None:
        raise FileNotFoundError(
            f"Artefatos {engine} para {arch} não encontrados (build primeiro)")

    exe_dir = target_exe.parent
    copied = []
    for dll in ("d3d8.dll", "d3d9.dll", "dxgi.dll"):
        s = src / dll
        if s.is_file():
            shutil.copy2(s, exe_dir / dll)
            copied.append(dll)

    conf = exe_dir / "dxvk.conf"
    conf.write_text(DEFAULT_CONF, encoding="utf-8")

    return {
        "game_root": str(root),
        "exe": str(target_exe),
        "arch": arch,
        "engine": engine,
        "dlls": copied,
        "dxvk_conf": str(conf),
        "wine_overrides": "WINEDLLOVERRIDES='d3d8,d3d9,dxgi=n,b'",
        "note": ("No Windows, d3d8.dll na pasta local do exe já tem precedência "
                 "sobre o sistema (LoadLibrary busca a pasta do processo primeiro). "
                 "No Wine, use os overrides acima."),
    }
