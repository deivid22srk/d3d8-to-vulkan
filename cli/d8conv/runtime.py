"""Captura, warmup e validação em runtime (subcomandos capture/warmup/validate).

Estes comandos executam o jogo (ou app de teste) sob Wine com a camada
instalada e coletam evidências:
- capture : roda com DXVK_LOG_LEVEL=debug e captura logs + .dxvk-cache
- warmup  : roda por N segundos para aquecer caches de pipeline da DXVK
- validate: roda com VK_LAYER_KHRONOS_validation e captura erros

Limitação honesta: "capture" não faz hook completo da API D3D8 (isso exigiria
um proxy d3d8 com logging total); ele coleta os dados que o DXVK expõe por
log + cache de pipelines, que é o suficiente para warmup e validação.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

def _default_wine() -> str:
    """Localiza o wine: env D8CONV_WINE > build local do projeto > PATH."""
    import os
    env = os.environ.get("D8CONV_WINE")
    if env and Path(env).is_file():
        return env
    candidate = Path(__file__).resolve().parent.parent.parent / \
        ".." / "tools" / "wine-11.23-amd64-wow64" / "bin" / "wine"
    if candidate.is_file():
        return str(candidate.resolve())
    candidate2 = Path("/home/z/my-project/tools/wine-11.23-amd64-wow64/bin/wine")
    if candidate2.is_file():
        return str(candidate2)
    which = shutil.which("wine")
    return which or "wine"


WINE_DEFAULT = _default_wine()


def _wine_env(extra: Optional[Dict[str, str]] = None,
              wine_prefix: Optional[str] = None,
              lavapipe_icd: Optional[str] = None) -> Dict[str, str]:
    env = {**os.environ}
    env["WINEPREFIX"] = wine_prefix or str(
        Path(__file__).resolve().parent.parent.parent / ".wine")
    env.setdefault("DISPLAY", ":99")
    env["WINEDEBUG"] = "fixme-all" if extra is None else "fixme-all,-winediag"
    if lavapipe_icd:
        env["VK_DRIVER_FILES"] = lavapipe_icd
        env["VK_ICD_FILENAMES"] = lavapipe_icd
    if extra:
        env.update(extra)
    return env


def _ensure_xvfb() -> subprocess.Popen:
    import time
    try:
        out = subprocess.run(["pgrep", "-x", "Xvfb"], capture_output=True)
        if out.returncode == 0:
            return None
    except FileNotFoundError:
        pass
    proc = subprocess.Popen(["Xvfb", ":99", "-screen", "0", "800x600x24"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.0)
    return proc


def run_game(exe: str, workdir: Optional[str] = None, timeout: int = 30,
             extra_env: Optional[Dict[str, str]] = None,
             wine: str = WINE_DEFAULT, wine_prefix: Optional[str] = None,
             lavapipe_icd: Optional[str] = None,
             log_file: Optional[str] = None) -> dict:
    xvfb = _ensure_xvfb()
    env = _wine_env(extra_env, wine_prefix, lavapipe_icd)
    wdir = workdir or str(Path(exe).parent)
    cmd = [wine, exe]
    try:
        proc = subprocess.run(cmd, cwd=wdir, env=env, timeout=timeout,
                              capture_output=True, text=True)
        out, err, code = proc.stdout, proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as exc:
        out = (exc.stdout or b"").decode("utf-8", "ignore") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = (exc.stderr or b"").decode("utf-8", "ignore") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        code = -1
    finally:
        if xvfb:
            xvfb.terminate()

    if log_file:
        Path(log_file).write_text(f"--- STDOUT ---\n{out}\n--- STDERR ---\n{err}",
                                  encoding="utf-8")
    return {"returncode": code, "stdout": out, "stderr": err}


def collect_dxvk_cache(game_root: str, out_vkdata: Path) -> List[str]:
    """Coleta arquivos .dxvk-cache do diretório do jogo."""
    caches = list(Path(game_root).rglob("*.dxvk-cache"))
    copied = []
    if caches:
        dst = out_vkdata / "pipeline_cache.dxvk-cache"
        shutil.copy2(caches[0], dst)
        copied.append(str(dst))
    return copied


VALIDATION_ERROR_RE = re.compile(
    r"(VALIDATION|Validation|Error:|error:|-?[0-9]+\] VK_ERROR)", re.I)


def parse_validation_log(text: str) -> List[str]:
    return [ln.strip()[:300] for ln in text.splitlines()
            if VALIDATION_ERROR_RE.search(ln)]


def validate_run(exe: str, workdir: Optional[str] = None, timeout: int = 30,
                 wine: str = WINE_DEFAULT, wine_prefix: Optional[str] = None,
                 lavapipe_icd: Optional[str] = None,
                 layer_path: Optional[str] = None) -> dict:
    extra = {
        "VK_INSTANCE_LAYERS": "VK_LAYER_KHRONOS_validation",
        "DXVK_LOG_LEVEL": "info",
    }
    if layer_path:
        extra["VK_LAYER_PATH"] = layer_path
    res = run_game(exe, workdir, timeout, extra, wine, wine_prefix, lavapipe_icd)
    blob = res["stdout"] + "\n" + res["stderr"]
    errors = parse_validation_log(blob)
    return {**res, "validation_errors": errors,
            "validation_error_count": len(errors)}
