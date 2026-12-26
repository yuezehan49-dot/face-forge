"""Exercise language selection before help, startup checks and file processing."""
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import Mock, patch

import pytest

from modules import core, globals as settings, metadata
from modules.gettext import language

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def isolate_cli(monkeypatch):
    previous = language.current_language
    monkeypatch.setattr(core.signal, "signal", Mock())
    monkeypatch.setattr(core, "detect_language", lambda: "zh")
    with patch.dict(vars(settings), fp_ui=settings.fp_ui.copy()):
        try:
            yield
        finally:
            language.load_language(previous)


@pytest.mark.parametrize("args, expected", [
    (["--help"], "直播预览"),
    (["--help", "-l", "zh"], "直播预览"),
    (["--lang=en", "--help"], "Live preview"),
    (["-h", "--lang", "en"], "Live preview"),
    (["-l", "de", "--help"], "Live preview"),
])
def test_localized_help_exits_before_startup(monkeypatch, capsys, args, expected):
    monkeypatch.setattr(sys, "argv", ["run.py", *args])
    monkeypatch.setattr(core, "pre_check", Mock(side_effect=AssertionError("preflight during help")))
    with pytest.raises(SystemExit) as stopped:
        core.run()
    assert stopped.value.code == 0
    out, err = capsys.readouterr()
    assert expected in out and not err
    assert "--virtual-cam-device" in out and "--execution-provider" in out
    assert "--nsfw-filter" not in out and "Cannot load language" not in out
    assert "media/source.png" in out and "accelerator:" not in out


def test_old_shortcut_resets_language_without_warnings(monkeypatch, capsys):
    language.load_language("zh")
    monkeypatch.setattr(sys, "argv", ["run.py", "-l", "pt-br"])
    core.parse_args()
    assert settings.lang == language.current_language == "en"
    assert language._("Preview") == "Preview"
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize("mode", ["tools", "model"])
def test_preflight_failure_reaches_launcher(monkeypatch, mode):
    monkeypatch.setattr(sys, "argv", ["run.py", "-l", "en"])
    monkeypatch.setattr(core.shutil, "which", lambda name: None if mode == "tools" else name)
    processor = Mock()
    processor.pre_check.return_value = False
    monkeypatch.setattr(core, "get_frame_processors_modules", lambda names: [processor])
    with pytest.raises(SystemExit) as stopped:
        core.run()
    assert stopped.value.code == 1
    assert processor.pre_check.call_count == int(mode == "model")


def test_file_arguments_and_legacy_source_flag(monkeypatch):
    monkeypatch.setattr(sys, "argv", [
        "run.py", "-l", "en", "-f", "source.png", "-t", "clip.mp4", "-o", "out.mp4",
        "--keep-fps", "--keep-frames", "--execution-provider", "cpu", "--execution-threads", "2",
    ])
    core.parse_args()
    assert settings.source_path == "source.png" and settings.output_path == "out.mp4"
    assert settings.headless and settings.keep_frames and settings.keep_audio and settings.keep_fps
    assert settings.execution_threads == 2 and "CPUExecutionProvider" in settings.execution_providers


@pytest.mark.parametrize("args, expected_code, message", [
    (["--version"], 0, f"FaceForge {metadata.version}"),
    (["--source", "example.png", "-l", "zh"], 2, "处理文件时需同时指定"),
])
def test_launcher_output_and_exit_code(args, expected_code, message):
    launcher = (["cmd.exe", "/d", "/c", "run-faceforge.bat"] if sys.platform == "win32"
                else [sys.executable, "run.py"])
    result = subprocess.run(
        [*launcher, *args], cwd=ROOT, input=b"\r\n", capture_output=True, timeout=90,
        env={**os.environ, "PYTHONUTF8": "1", "QT_QPA_PLATFORM": "offscreen"},
    )
    output = (result.stdout + result.stderr).decode("utf-8", errors="replace")
    assert result.returncode == expected_code, output
    assert message in output, output
    if sys.platform == "win32" and expected_code:
        assert "README.en.md" in output and "README.md" in output
