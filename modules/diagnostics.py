"""Read-only setup checks that work before the application dependencies are installed."""

from importlib.util import find_spec
from pathlib import Path
import platform
import subprocess
import sys

from modules import metadata
from modules.gettext import _
from modules.model_catalog import MODEL_SIZES
from modules.paths import MODELS_DIR


def missing_dependencies() -> list[str]:
    packages = [
        "numpy", "cv2", "PySide6", "PIL", "requests", "certifi", "tqdm", "sklearn",
        "onnx", "onnxruntime", "insightface", "keras", "opennsfw2",
    ]
    if sys.platform == "win32":
        packages.append("pygrabber")
    elif sys.platform == "darwin":
        packages.append("cv2_enumerate_cameras")
    missing = [name for name in packages if find_spec(name) is None]
    if not any(find_spec(name) for name in ("jax", "torch", "tensorflow")):
        missing.append("jax")
    return missing


def tool_version(name: str) -> str | None:
    try:
        result = subprocess.run([name, "-version"], capture_output=True, timeout=5, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    parts = result.stdout.decode(errors="replace").split()
    if len(parts) < 3 or parts[:2] != [name, "version"]:
        return None
    return parts[2]


def model_status(models: Path, home: Path) -> tuple[list[str], list[str]]:
    """Missing weights can download later. Existing but truncated files need attention."""
    missing, damaged = [], []
    swap_names = ("inswapper_128.onnx", "inswapper_128_fp16.onnx")
    if not any((models / name).exists() for name in swap_names):
        missing.append("inswapper_128")
    for name, size in MODEL_SIZES.items():
        if name in swap_names:
            path = models / name
            if not path.exists():
                continue
        elif name.startswith("buffalo_l/"):
            path = home / ".insightface" / "models" / "buffalo_l" / Path(name).name
            if not path.exists():
                missing.append(path.name)
                continue
        else:
            continue  # Enhancement models are optional.
        if not path.is_file() or path.stat().st_size != size:
            damaged.append(path.name)
    screening = home / ".opennsfw2" / "weights" / "open_nsfw_weights.h5"
    if not screening.exists():
        missing.append(screening.name)
    elif not screening.is_file() or not screening.stat().st_size:
        damaged.append(screening.name)
    return missing, damaged


def check_installation() -> int:
    print(f"{metadata.brand} {metadata.version}  ·  Python {platform.python_version()}  ·  {platform.system()} {platform.machine()}")
    print(_("Local setup check. No model downloads or camera access."))
    problems = missing_dependencies()
    if problems:
        print(_("Missing Python modules") + "  " + ", ".join(problems))
        if (Path(sys.prefix) / ".faceforge-desktop").is_file():
            print(_("Launch FaceForge again to repair the automatic installation."))
        else:
            print(_("In the project environment, run python -m pip install -r requirements.txt"))
    else:
        print(_("Core Python modules found."))
    if find_spec("pyvirtualcam") is None:
        print(_("Virtual camera output is optional. To enable it, install pyvirtualcam and a driver."))

    failed = bool(problems)
    for name in ("ffmpeg", "ffprobe"):
        version = tool_version(name)
        if version:
            print(f"{name}  {version}")
        else:
            print(_("Cannot run {tool}. Install FFmpeg and check PATH.").format(tool=name))
            failed = True

    try:
        missing, damaged = model_status(Path(MODELS_DIR), Path.home())
    except (OSError, RuntimeError):
        print(_("Cannot inspect the model folders. Check file permissions."))
        failed = True
    else:
        if missing:
            print(_("Downloaded on first use") + "  " + ", ".join(missing))
        if damaged:
            print(_("Unexpected model size. See models/instructions.txt for replacement files.") + "  " + ", ".join(damaged))
            failed = True
        if not missing and not damaged:
            print(_("Required model files found."))
    print(_("Fix the issues above and run --check again.") if failed else _("Basic checks passed."))
    return int(failed)
