"""Testes end-to-end: análise da fixture, conversão de shaders e `all`."""
import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "cli"))
sys.path.insert(0, str(ROOT / "tests"))

from d8conv.main import main as d8conv_main  # noqa: E402
from d8conv.shaders import find_native_tool  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / "fixture_game"

requires_d8spv = pytest.mark.skipif(find_native_tool() is None,
                                    reason="d8spv não compilado")


@pytest.fixture(scope="module", autouse=True)
def fixture():
    r = subprocess.run([sys.executable, str(ROOT / "tests" / "make_fixture.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return FIXTURE


def test_analyze_fixture(tmp_path):
    out = tmp_path / "analysis.json"
    rc = d8conv_main(["analyze", str(FIXTURE), "-o", str(out)])
    assert rc == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["main_exe"], "deve detectar exe principal"
    assert data["executables"], "deve listar executáveis"
    # shader embutido no .rws
    assert any(s["file"].endswith("stream.rws") for s in data["shaders_found"])
    assert any(t["kind"] == "DDS" for t in data["textures_found"])


@requires_d8spv
def test_shaders_conversion(tmp_path):
    out = tmp_path / "vkdata"
    rc = d8conv_main(["shaders", str(FIXTURE), "-o", str(out)])
    assert rc == 0
    manifest = json.loads(
        (out / "shaders" / "manifest.json").read_text(encoding="utf-8"))
    shaders = manifest["shaders"]
    assert len(shaders) >= 3  # vs_1_1, ps_1_4, ps_1_1 embutido
    valid = [s for s in shaders if s.get("validation") == "valido"]
    assert valid, "pelo menos um shader deve passar no spirv-val"
    # cada .spv declarado existe e tem magic SPIR-V
    for s in valid:
        f = Path(s["file"])
        assert f.exists()
        assert f.read_bytes()[:4] == b"\x03\x02\x23\x07"


@requires_d8spv
def test_cli_all_end_to_end(tmp_path):
    out = tmp_path / "vkdata_all"
    rc = d8conv_main(["all", str(FIXTURE), "-o", str(out)])
    assert rc == 0
    for name in ("analysis.json", "descriptor_layouts.json",
                 "pipeline_layouts.json", "samplers.json", "formats.json",
                 "report.md"):
        assert (out / name).exists(), name
    assert (out / "pipelines").is_dir()
    report = (out / "report.md").read_text(encoding="utf-8")
    assert "# Relatório de conversão D3D8 → Vulkan" in report
    assert "Layouts de descriptor" in report
