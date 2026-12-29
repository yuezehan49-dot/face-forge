"""Installation checks must work even if the desktop dependencies are missing."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
from unittest.mock import Mock

import pytest

from modules import diagnostics as diag
from modules import metadata
from modules.gettext import language

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("arguments,code,expected", [
    (["--help", "-l", "zh"], 0, "检查本机安装环境"),
    (["-l", "en", "--help"], 0, "Check the local installation"),
    (["--version"], 0, f"FaceForge {metadata.version}"),
    (["-l", "zh", "--check"], 1, "缺少以下 Python 模块"),
    (["--check", "--lang=en"], 1, "python -m pip install -r requirements.txt"),
    (["-l", "en"], 1, "run.py --check"),
    (["--check", "-s", "x.png", "-l", "zh"], 2, "请单独运行"),
])
def test_no_site_packages(tmp_path, arguments, code, expected):
    env = {**os.environ, "HOME": str(tmp_path), "USERPROFILE": str(tmp_path)}
    result = subprocess.run(
        [sys.executable, "-E", "-S", "-X", "utf8", str(ROOT / "run.py"), *arguments],
        env=env, cwd=tmp_path, capture_output=True, timeout=20,
    )
    output = (result.stdout + result.stderr).decode("utf-8", errors="replace")
    assert result.returncode == code, output
    assert expected in output and "Traceback" not in output
    assert not (tmp_path / ".insightface").exists()
    assert not (tmp_path / ".opennsfw2").exists()


@pytest.fixture
def clean_setup(tmp_path, monkeypatch):
    previous = language.current_language
    language.load_language("en")
    monkeypatch.setattr(diag, "find_spec", lambda module: object())
    monkeypatch.setattr(diag, "tool_version", lambda name: "7.1")
    monkeypatch.setattr(diag, "MODELS_DIR", str(tmp_path / "models"))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    try:
        yield tmp_path
    finally:
        language.load_language(previous)


def test_first_use_is_read_only(clean_setup, capsys):
    assert diag.check_installation() == 0
    text = capsys.readouterr().out
    assert "Downloaded on first use" in text and "open_nsfw_weights.h5" in text
    assert "det_10g.onnx" in text and "inswapper_128" in text
    assert not list(clean_setup.iterdir())


def test_reports_all_missing_tools_and_modules(clean_setup, monkeypatch, capsys):
    monkeypatch.setattr(diag, "find_spec", lambda name: None)
    monkeypatch.setattr(diag, "tool_version", lambda name: None)
    assert diag.check_installation() == 1
    text = capsys.readouterr().out
    assert all(word in text for word in ("PySide6", "jax", "opennsfw2", "ffmpeg", "ffprobe"))


def test_partial_weights_and_fp16_alternative(clean_setup, monkeypatch, capsys):
    models = clean_setup / "models"
    models.mkdir()
    monkeypatch.setattr(diag, "MODEL_SIZES", {
        "inswapper_128.onnx": 10, "inswapper_128_fp16.onnx": 5,
        "buffalo_l/buffalo_l/det_10g.onnx": 2,
    })
    swap = models / "inswapper_128_fp16.onnx"
    detector = clean_setup / ".insightface/models/buffalo_l/det_10g.onnx"
    screening = clean_setup / ".opennsfw2/weights/open_nsfw_weights.h5"
    for file in (swap, detector, screening):
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"")
    assert diag.check_installation() == 1
    text = capsys.readouterr().out
    assert all(file.name in text for file in (swap, detector, screening))
    swap.write_bytes(b"12345")
    detector.write_bytes(b"12")
    screening.write_bytes(b"1")
    assert diag.check_installation() == 0
    assert "Required model files found" in capsys.readouterr().out


def test_tool_probe_exits_on_timeout(monkeypatch):
    run = Mock(side_effect=subprocess.TimeoutExpired("ffprobe", 5))
    monkeypatch.setattr(subprocess, "run", run)
    assert diag.tool_version("ffprobe") is None
    assert run.call_args.kwargs["timeout"] == 5


@pytest.mark.parametrize("command,output,expected", [
    ("ffmpeg", b"ffmpeg version 7.1 Copyright", "7.1"),
    ("ffprobe", b"ffprobe version n6.1.2", "n6.1.2"),
    ("ffprobe", b"command unavailable", None),
])
def test_tool_probe_reads_the_reported_version(monkeypatch, command, output, expected):
    run = Mock(return_value=subprocess.CompletedProcess([], 0, stdout=output))
    monkeypatch.setattr(subprocess, "run", run)
    assert diag.tool_version(command) == expected
    run.assert_called_once_with([command, "-version"], capture_output=True, timeout=5, check=True)


if sys.platform in ("darwin", "win32"):
    @pytest.mark.parametrize("exit_code", [0, 1])
    def test_desktop_checker_uses_project_and_propagates_result(tmp_path, exit_code):
        project = tmp_path / "FaceForge 例子"
        project.mkdir()
        (project / "run.py").write_text(
            "import sys\nassert sys.argv[1:] == ['--check', '-l', 'en']\n"
            f"print('checker invoked')\nsys.exit({exit_code})\n", encoding="utf-8",
        )
        if sys.platform == "win32":
            scripts = ["check-faceforge.bat", "run-faceforge.bat"]
            command = ["cmd.exe", "/d", "/c", "call", str(project / scripts[0])]
        else:
            scripts = ["检查环境.command", "启动幻颜.command"]
            python_dir = project / ".venv/bin"
            python_dir.mkdir(parents=True)
            (python_dir / "python").symlink_to(sys.executable)
            (python_dir / "activate").write_text('export PATH="$PWD/.venv/bin:$PATH"\n')
            command = ["/bin/zsh", str(project / scripts[0])]
        for script in scripts:
            shutil.copyfile(ROOT / script, project / script)
        result = subprocess.run(
            [*command, "-l", "en"], cwd=tmp_path, capture_output=True, input=b"\r\n", timeout=20,
        )
        assert b"checker invoked" in result.stdout, result
        assert result.returncode == exit_code
