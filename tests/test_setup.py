"""Offline coverage of desktop setup, recovery and launch boundaries."""

from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock
import zipfile

import pytest

import setup_faceforge as setup
from modules import media_tools

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path / "幻颜 Setup"
    env = root / ".venv"
    env.mkdir(parents=True)
    for name in ("requirements-desktop.txt", "requirements-common.txt"):
        shutil.copyfile(ROOT / name, root / name)
    monkeypatch.setattr(setup, "ROOT", root)
    monkeypatch.setattr(setup, "ENV", env)
    monkeypatch.setattr(setup, "PYTHON", env / "bin/python")
    monkeypatch.setattr(setup, "REQUIREMENTS", root / "requirements-desktop.txt")
    monkeypatch.setattr(sys, "prefix", str(env))
    monkeypatch.setattr(sys, "version_info", (3, 12, 0))
    monkeypatch.setattr(setup.metadata, "distributions", lambda: [SimpleNamespace(name="pip")])
    monkeypatch.setattr(setup.diagnostics, "missing_dependencies", lambda: ["cv2"])
    monkeypatch.setattr(media_tools, "configure_path", Mock())
    monkeypatch.setattr(media_tools, "install_tools", Mock())
    monkeypatch.setattr(shutil, "which", lambda name: name)
    monkeypatch.setattr(subprocess, "run", Mock())
    monkeypatch.setattr(subprocess, "call", Mock(return_value=0))
    return env


def test_fresh_setup_then_reuse_and_requirements_change(project, monkeypatch):
    monkeypatch.setenv("PIP_TARGET", "/outside")
    assert setup.prepare(startup=True) == 0
    install, check = subprocess.run.call_args_list
    command = install.args[0]
    assert "--require-virtualenv" in command and "--only-binary=:all:" in command
    assert command[-1] == str(setup.REQUIREMENTS)
    assert "PIP_TARGET" not in install.kwargs["env"]
    assert check.args[0][-1] == "check"
    assert subprocess.call.call_args.args[0][-1] == "--check"
    monkeypatch.setattr(setup.diagnostics, "missing_dependencies", lambda: [])
    subprocess.run.reset_mock()
    subprocess.call.reset_mock()
    assert setup.prepare(startup=True) == 0
    subprocess.run.assert_not_called()
    subprocess.call.assert_not_called()
    media_tools.install_tools.assert_not_called()
    (project.parent / "requirements-common.txt").write_text("numpy")
    assert setup.prepare(startup=True) == 0
    assert subprocess.run.call_count == 2


def test_interrupted_setup_retries_even_if_imports_exist(project, monkeypatch):
    subprocess.run.side_effect = subprocess.CalledProcessError(1, "pip")
    with pytest.raises(subprocess.CalledProcessError):
        setup.prepare(startup=True)
    subprocess.call.assert_not_called()
    media_tools.install_tools.assert_not_called()
    subprocess.run.side_effect = None
    monkeypatch.setattr(setup.diagnostics, "missing_dependencies", lambda: [])
    assert setup.prepare(startup=True) == 0
    assert subprocess.run.call_count == 3


def test_never_install_outside_project(project, monkeypatch):
    monkeypatch.setattr(sys, "prefix", sys.base_prefix)
    with pytest.raises(RuntimeError):
        setup.prepare(startup=False)
    subprocess.run.assert_not_called()
    media_tools.install_tools.assert_not_called()


def test_unknown_venv_is_preserved(project):
    keep = project / "private"
    keep.write_text("keep")
    with pytest.raises(RuntimeError):
        setup.environment_python()
    assert keep.read_text() == "keep"
    subprocess.run.assert_not_called()


@pytest.mark.parametrize("provider", ["onnxruntime-gpu", "onnxruntime-directml", "onnxruntime-openvino"])
def test_no_cpu_overwrite_of_custom_provider(project, monkeypatch, provider):
    monkeypatch.setattr(setup.metadata, "distributions", lambda: [SimpleNamespace(name=provider)])
    with pytest.raises(RuntimeError):
        setup.prepare(startup=True)
    subprocess.run.assert_not_called()
    assert not (project / ".faceforge-desktop").exists()


def test_only_missing_tools_installed_and_failed_check_propagates(project, monkeypatch):
    monkeypatch.setattr(setup.diagnostics, "missing_dependencies", lambda: [])
    monkeypatch.setattr(shutil, "which", lambda name: name if name == "ffmpeg" else None)
    subprocess.call.return_value = 1
    assert setup.prepare(startup=True) == 1
    media_tools.install_tools.assert_called_once_with(project / "faceforge-tools")
    subprocess.run.assert_not_called()


def test_project_bin_is_available_to_child_processes(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "prefix", str(tmp_path))
    monkeypatch.setenv("PATH", "original")
    media_tools.configure_path()
    media_tools.configure_path()
    paths = os.environ["PATH"].split(os.pathsep)
    assert paths[0] == str(tmp_path / "faceforge-tools")
    assert paths.count(paths[0]) == 1 and "original" in paths


@pytest.mark.parametrize("kind", ["valid", "tampered", "incomplete"])
def test_only_verified_video_pair_can_be_installed(tmp_path, monkeypatch, kind):
    data = BytesIO()
    with zipfile.ZipFile(data, "w") as package:
        package.writestr("win32/ffmpeg.exe", "new")
        package.writestr("../unexpected", "rejected")
        if kind != "incomplete":
            package.writestr("win32/ffprobe.exe", "probe")
    raw = data.getvalue()
    digest = "invalid" if kind == "tampered" else sha256(raw).hexdigest()
    data.headers = {"Content-Length": str(len(raw))}
    data.seek(0)
    monkeypatch.setattr(media_tools.platform, "machine", lambda: "AMD64")
    monkeypatch.setattr(media_tools, "_ARCHIVES", {(sys.platform, "x86_64"): ("win32", digest)})
    request = Mock(return_value=data)
    monkeypatch.setattr(media_tools, "urlopen", request)
    target = tmp_path / "tools"
    target.mkdir()
    old = target / "ffmpeg.exe"
    old.write_text("old")
    if kind == "valid":
        media_tools.install_tools(target)
        assert old.read_text() == "new"
        assert (target / "ffprobe.exe").read_text() == "probe"
    else:
        with pytest.raises((RuntimeError, KeyError)):
            media_tools.install_tools(target)
        assert old.read_text() == "old" and list(target.iterdir()) == [old]
    assert not (target / "unexpected").exists()
    assert request.call_args.kwargs["context"].check_hostname


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS launcher")
def test_cancel_before_download(tmp_path):
    shutil.copyfile(ROOT / "启动幻颜.command", tmp_path / "启动幻颜.command")
    result = subprocess.run(["/bin/zsh", "启动幻颜.command"], input=b"n\n", capture_output=True,
                            cwd=tmp_path, timeout=10)
    assert result.returncode == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == ["启动幻颜.command"]


@pytest.mark.skipif(sys.platform not in ("darwin", "win32"), reason="desktop launcher")
@pytest.mark.parametrize("setup_only,failed", [(True, False), (False, True), (False, False)])
def test_launch_stops_on_setup_failure(tmp_path, setup_only, failed):
    folder = tmp_path / "幻颜 Setup"
    folder.mkdir()
    if sys.platform == "darwin":
        launcher = "启动幻颜.command"
        command = ["/bin/zsh", launcher]
        python = folder / ".venv/bin/python"
        python.parent.mkdir(parents=True)
        python.symlink_to(sys.executable)
    else:
        launcher = "run-faceforge.bat"
        command = ["cmd.exe", "/d", "/c", launcher]
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", ".venv"], cwd=folder, check=True)
    shutil.copyfile(ROOT / launcher, folder / launcher)
    (folder / "setup_faceforge.py").write_text(
        "import sys\nprint('preparing', sys.argv[1:])\n" + f"sys.exit({int(failed)})")
    (folder / "run.py").write_text("print('launched desktop')")
    result = subprocess.run([*command, *(["--setup"] if setup_only else [])],
                            input=b"\r\n", cwd=folder, capture_output=True, timeout=15)
    assert result.returncode == int(failed), result
    assert b"preparing" in result.stdout
    assert (b"--startup" in result.stdout) == (not setup_only)
    assert (b"launched desktop" in result.stdout) == (not failed and not setup_only)
