"""Find video tools for this process, or provision a verified local pair during setup."""

import hashlib
import os
from pathlib import Path
import platform
import shutil
import ssl
import sys
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile

from modules.gettext import _
from modules.paths import ROOT_DIR

# Immutable upstream Git LFS objects distributed by the static-ffmpeg project.
_BASE = ("https://media.githubusercontent.com/media/zackees/ffmpeg_bins/"
         "df95abcb0ce6efff710dda5ef28a2f6f1dc21493/v8.0")
_ARCHIVES = {
    ("darwin", "arm64"): ("darwin_arm64", "b2da44a8169c4d09a97db996250690c3346f72e4795521d23d3dbb1e72421207"),
    ("darwin", "x86_64"): ("darwin", "70fd5b21cb37b6ea97c8b584cf76b3cc6a90179831c9c269811b9716c28605fb"),
    ("win32", "x86_64"): ("win32", "92662c2241e93fe71b3f3a01e94a0b0dc8cfad726019f96b83bc109ce44c5d0b"),
    ("linux", "x86_64"): ("linux", "ca75b05e887c7a97676632f673031875847be83daa9794298fed9cef8cac14ad"),
    ("linux", "arm64"): ("linux_arm64", "e03efe471c03b999f10988d5db62ae3bd94837463291b3c7755528b100e97d6f"),
}


def configure_path() -> None:
    paths = [str(Path(sys.prefix) / "faceforge-tools"), ROOT_DIR, str(Path(sys.executable).parent)]
    paths.extend(os.environ.get("PATH", os.defpath).split(os.pathsep))
    if sys.platform == "darwin":
        paths.extend(("/opt/homebrew/bin", "/usr/local/bin"))
    os.environ["PATH"] = os.pathsep.join(dict.fromkeys(paths))


def install_tools(destination: Path) -> None:
    # Only reached after installing the desktop dependencies, never from --check.
    import certifi
    from tqdm import tqdm

    arch = platform.machine().lower()
    arch = {"amd64": "x86_64", "aarch64": "arm64"}.get(arch, arch)
    entry = _ARCHIVES.get((sys.platform, arch))
    if not entry:
        raise RuntimeError(_("Install both ffmpeg and ffprobe and add them to PATH."))
    name, digest = entry
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination) as folder:
        archive = Path(folder) / "tools.zip"
        sha = hashlib.sha256()
        context = ssl.create_default_context(cafile=certifi.where())
        with (
            urlopen(f"{_BASE}/{name}.zip", context=context, timeout=60) as response,
            archive.open("wb") as out,
            tqdm(desc="FFmpeg + ffprobe", unit="B", unit_scale=True,
                 total=int(response.headers.get("Content-Length", 0)) or None) as progress,
        ):
            while chunk := response.read(256 * 1024):
                sha.update(chunk)
                out.write(chunk)
                progress.update(len(chunk))
        if sha.hexdigest() != digest:
            raise RuntimeError(_("FFmpeg download failed verification. Please retry."))
        _unpack_tools(archive, name, destination)


def _unpack_tools(archive: Path, name: str, destination: Path) -> None:
    suffix = ".exe" if name == "win32" else ""
    with ZipFile(archive) as zip_file:
        files = [archive.parent / (tool + suffix) for tool in ("ffmpeg", "ffprobe")]
        for path in files:
            with zip_file.open(f"{name}/{path.name}") as src, path.open("wb") as out:
                shutil.copyfileobj(src, out)
            path.chmod(0o755)
        for path in files:
            path.replace(destination / path.name)
