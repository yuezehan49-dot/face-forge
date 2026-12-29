"""Prepare a project-local environment. No models, media or camera access."""

import argparse
import hashlib
from importlib import metadata
from http.client import HTTPException
import os
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import BadZipFile

from modules import diagnostics, media_tools
from modules.gettext import _, detect_language, language

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
REQUIREMENTS = ROOT / "requirements-desktop.txt"


def environment_python() -> Path:
    if not PYTHON.is_file():
        if ENV.is_symlink() or (ENV.exists() and any(ENV.iterdir())):
            raise RuntimeError(_("The project .venv is incomplete. Rename it and retry."))
        if sys.version_info[:2] != (3, 12) or sys.maxsize <= 2**32:
            raise RuntimeError(_("Use 64-bit Python 3.12 for automatic setup."))
        print(_("[1/3] Creating the project environment…"), flush=True)
        subprocess.run([sys.executable, "-I", "-m", "venv", str(ENV)], check=True)
    return PYTHON


def install_dependencies() -> bool:
    marker = ENV / ".faceforge-desktop"
    inputs = REQUIREMENTS.read_bytes() + (ROOT / "requirements-common.txt").read_bytes()
    fingerprint = hashlib.sha256(inputs).hexdigest()
    managed = marker.is_file()
    if (not managed or marker.read_bytes() == fingerprint.encode()) and not diagnostics.missing_dependencies():
        return False

    # Never mix CPU and accelerator distributions in the same site-packages.
    installed = {dist.name.lower().replace("_", "-") for dist in metadata.distributions() if dist.name}
    if installed & {"onnxruntime-gpu", "onnxruntime-directml", "onnxruntime-openvino", "onnxruntime-rocm"} or (
        not managed and "insightface" in installed and metadata.version("insightface") != "1.0.1"
    ):
        raise RuntimeError(_("Custom environment detected. Run --check and repair it manually."))
    if sys.version_info[:2] != (3, 12) or sys.maxsize <= 2**32:
        raise RuntimeError(_("Use 64-bit Python 3.12 for automatic setup."))
    print(_("[2/3] Installing desktop dependencies. This may take several minutes…"), flush=True)
    marker.write_bytes(b"installing")
    if "pip" not in installed:
        subprocess.run([sys.executable, "-I", "-m", "ensurepip"], check=True)
    command = [sys.executable, "-I", "-m", "pip", "--require-virtualenv", "--disable-pip-version-check"]
    env = {key: value for key, value in os.environ.items()
           if key.upper() not in {"PIP_TARGET", "PIP_PREFIX", "PIP_ROOT", "PIP_USER", "PIP_PYTHON"}}
    subprocess.run([*command, "install", "--only-binary=:all:", "-r", str(REQUIREMENTS)], env=env, check=True)
    subprocess.run([*command, "check"], env=env, check=True)
    marker.write_bytes(fingerprint.encode())
    return True


def prepare(startup: bool) -> int:
    if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != ENV.resolve() or ENV.is_symlink():
        raise RuntimeError(_("Cannot verify the project environment. No packages were installed."))
    media_tools.configure_path()
    changed = install_dependencies()
    tools = ("ffmpeg", "ffprobe")
    if any(not shutil.which(tool) or (not startup and not diagnostics.tool_version(tool)) for tool in tools):
        print(_("[3/3] Installing FFmpeg and ffprobe in the project…"), flush=True)
        media_tools.install_tools(ENV / "faceforge-tools")
        changed = True
    if changed or not startup:
        # A fresh interpreter can see .pth files created during installation.
        return subprocess.call([sys.executable, "run.py", "--check"], cwd=ROOT)
    return 0


def main() -> int:
    language.load_language(detect_language())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--startup", action="store_true", help="Skip repeated checks on a ready environment")
    parser.add_argument("--inside", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        if args.inside or Path(sys.prefix).resolve() == ENV.resolve():
            return prepare(args.startup)
        python = environment_python()
        return subprocess.call([str(python), "-E", "-X", "utf8", str(Path(__file__).resolve()),
                                "--inside", *sys.argv[1:]], cwd=ROOT)
    except (OSError, RuntimeError, HTTPException, subprocess.CalledProcessError, BadZipFile, KeyError) as error:
        print(error, file=sys.stderr)
        print(_("Setup stopped. Check the error above, free space and network, then relaunch."), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
