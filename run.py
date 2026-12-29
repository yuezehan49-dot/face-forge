#!/usr/bin/env python3

import os
import sys

if __name__ == "__main__" and sys.version_info < (3, 10):
    sys.exit("请使用 Python 3.10 或更高版本。 / Python 3.10 or newer is required.")

from modules.media_tools import configure_path

configure_path()

# These queries must also work before installing any native packages.
inspection_only = any(arg in ("--check", "-v", "--version") for arg in sys.argv[1:])

# On Windows, register NVIDIA CUDA DLL directories so onnxruntime-gpu can
# find cuDNN/cublas. Python 3.8+ ignores PATH for extension-module native deps —
# os.add_dll_directory() is required. Also keep PATH for child processes/ffmpeg.
if sys.platform == "win32" and not inspection_only:
    _site_packages = os.path.join(sys.prefix, "Lib", "site-packages")
    _torch_lib = os.path.join(_site_packages, "torch", "lib")
    _candidate_dirs = [_torch_lib]
    # cu132 wheels bundle their own CUDA and cuDNN DLLs. Do not register
    # stale cu12 wheels alongside them, especially same-named cuDNN 9 DLLs.
    if os.path.isfile(os.path.join(_torch_lib, "cudart64_13.dll")):
        _toolkit = os.environ.get("CUDA_PATH_V13_2")
        if _toolkit and os.path.isdir(_toolkit):
            os.environ["CUDA_PATH"] = os.environ["CUDA_HOME"] = _toolkit
            _candidate_dirs.extend([os.path.join(_toolkit, "bin"), os.path.join(_toolkit, "bin", "x64")])
    else:
        _nvidia_dir = os.path.join(_site_packages, "nvidia")
        if os.path.isdir(_nvidia_dir):
            for _pkg in os.listdir(_nvidia_dir):
                _bin_dir = os.path.join(_nvidia_dir, _pkg, "bin")
                if os.path.isdir(_bin_dir):
                    _candidate_dirs.append(_bin_dir)
    _dll_handles = []
    for _d in reversed(_candidate_dirs):
        if os.path.isdir(_d):
            os.environ["PATH"] = _d + os.pathsep + os.environ["PATH"]
            try:
                _dll_handles.append(os.add_dll_directory(_d))
            except OSError:
                pass

    # On Windows, register OpenVINO DLL directories so onnxruntime's
    # OpenVINOExecutionProvider can find openvino.dll.  This must happen
    # before any ONNX InferenceSession is created.  Failure is non-fatal:
    # OpenVINO simply isn't installed, and onnxruntime will fall back to CPU.
    try:
        from onnxruntime.tools.add_openvino_win_libs import (  # type: ignore[import-untyped]  # noqa: E501
            add_openvino_libs_to_path,
        )
        add_openvino_libs_to_path()
    except ImportError:
        # onnxruntime build without the OpenVINO tooling module — no-op.
        pass
    except FileNotFoundError:
        # OpenVINO site-packages dir absent — no-op.
        pass
    except SystemExit as exc:
        # add_openvino_libs_to_path() calls sys.exit() when OpenVINO libs
        # can't be located (e.g. OPENVINO_LIB_PATHS unset).  Log the message
        # it raised with so the failure is visible, but keep startup alive.
        print(
            f"[startup] OpenVINO DLL registration skipped: {exc}",
            flush=True,
        )

# On Linux, pre-load NVIDIA shared libraries (cuDNN, cuBLAS, nvrtc...) shipped
# inside the active environment via pip wheels. LD_LIBRARY_PATH
# cannot be set after Python starts, so we use ctypes.CDLL with RTLD_GLOBAL
# instead. This makes symbols available to onnxruntime when it dlopens its
# CUDA provider.
if sys.platform.startswith("linux") and not inspection_only:
    import ctypes
    import glob
    import sysconfig
    _nvidia_dir = os.path.join(sysconfig.get_path("purelib"), "nvidia")
    if os.path.isdir(_nvidia_dir):
        for _pkg in os.listdir(_nvidia_dir):
            _lib_dir = os.path.join(_nvidia_dir, _pkg, "lib")
            if not os.path.isdir(_lib_dir):
                continue
            # Also expose the directory to child processes, without
            # duplicating an entry that is already present.
            _ldp = os.environ.get("LD_LIBRARY_PATH", "")
            if _lib_dir not in _ldp.split(os.pathsep):
                os.environ["LD_LIBRARY_PATH"] = (
                    _lib_dir + (os.pathsep + _ldp if _ldp else "")
                )
            for _so in sorted(glob.glob(os.path.join(_lib_dir, "lib*.so*"))):
                try:
                    ctypes.CDLL(_so, mode=ctypes.RTLD_GLOBAL)
                except OSError:
                    pass

if __name__ == "__main__":
    from modules.cli import parse_options, select_language
    from modules.gettext import detect_language, _

    # Informational commands exit during parsing. For normal launches keep
    # the original native library initialization order (Torch before ONNX).
    if inspection_only or "-h" in sys.argv or "--help" in sys.argv:
        parse_options(detect_language())
    try:
        from modules import core
    except (ImportError, OSError) as error:
        select_language(detect_language())
        print(error, file=sys.stderr)
        sys.exit(_("Could not load the application. Run python run.py --check to inspect the installation."))
    core.run()
