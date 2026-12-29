"""Parse options before loading Qt, OpenCV or the inference pipeline."""

import argparse
import sys

import modules.globals
import modules.metadata
from modules.gettext import _, language


def encode_execution_providers(execution_providers: list[str]) -> list[str]:
    return [execution_provider.replace('ExecutionProvider', '').lower() for execution_provider in execution_providers]


def available_providers() -> list[str]:
    # Help can still explain how to install a missing or broken runtime.
    try:
        import onnxruntime
        return encode_execution_providers(onnxruntime.get_available_providers())
    except (ImportError, OSError, RuntimeError):
        return []


class _HelpFormatter(argparse.RawDescriptionHelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        super().add_usage(usage, actions, groups, prefix or _("Usage") + "  ")


def select_language(default_language: str) -> list[str]:
    # argparse exits as soon as it sees --help. Read the language first so
    # both "--help -l zh" and "-l zh --help" render the same catalog.
    locale_parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    locale_parser.add_argument("-l", "--lang", default=default_language)
    locale_args, remaining = locale_parser.parse_known_args()
    language.load_language(locale_args.lang)
    return remaining


def parse_options(default_language: str) -> argparse.Namespace:
    remaining = select_language(default_language)
    program = argparse.ArgumentParser(
        add_help=False,
        formatter_class=_HelpFormatter,
        usage="%(prog)s " + _("[options]"),
        description=_("Start FaceForge without file arguments to open the desktop app."),
        epilog=_("Examples") + "\n"
               "  python run.py --check\n"
               "  python run.py -l zh\n"
               "  python run.py -s media/source.png -t media/target.png -o result.png\n"
               "  python run.py --virtual-cam",
    )
    general = program.add_argument_group(_("General"))
    general.add_argument("-h", "--help", action="help", help=_("Show this help and exit"))
    general.add_argument("-v", "--version", action="version", help=_("Show the version and exit"),
                         version=f"{modules.metadata.name} {modules.metadata.version}")
    general.add_argument("--check", action="store_true",
                         help=_("Check the local installation without downloading models or opening the camera"))
    general.add_argument("-l", "--lang", default=language.current_language, metavar="zh|en",
                         help=_("UI and help language. Defaults to the system language."))

    files = program.add_argument_group(_("File processing"))
    files.add_argument("-s", "--source", dest="source_path", metavar=_("IMAGE"), help=_("Source portrait"))
    files.add_argument("-t", "--target", dest="target_path", metavar=_("FILE"), help=_("Target image or video"))
    files.add_argument("-o", "--output", dest="output_path", metavar=_("PATH"), help=_("Output file or directory"))
    processors = ["face_swapper", "face_enhancer", "face_enhancer_gpen256", "face_enhancer_gpen512"]
    files.add_argument("--frame-processor", default=["face_swapper"], choices=processors,
                       nargs="+", metavar=_("NAME"), help=_("Processing order") + "  " + ", ".join(processors))
    files.add_argument("--many-faces", action="store_true", help=_("Apply one source to all faces"))
    files.add_argument("--map-faces", action="store_true", help=_("Match each source face to a target"))
    files.add_argument("--mouth-mask", action="store_true", help=_("Preserve the target mouth"))
    # Accepted for compatibility. Content screening is always on.
    files.add_argument("--nsfw-filter", help=argparse.SUPPRESS, action="store_true")

    video = program.add_argument_group(_("Video export"))
    video.add_argument("--keep-fps", action="store_true", help=_("Keep the original frame rate"))
    video.add_argument("--keep-audio", action="store_true", default=True, help=_("Keep the first audio track (default)"))
    video.add_argument("--keep-frames", action="store_true", help=_("Keep extracted frames after export"))
    video.add_argument("--video-encoder", default="libx264", choices=["libx264", "libx265", "libvpx-vp9"],
                       help=_("Video encoder (default: libx264)"))
    video.add_argument("--video-quality", type=int, default=18, choices=range(52), metavar="0-51",
                       help=_("Video quality setting (default: 18)"))

    live = program.add_argument_group(_("Live preview"))
    live.add_argument("--virtual-cam", action="store_true", help=_("Send the live preview to a virtual camera"))
    live.add_argument("--virtual-cam-device", metavar=_("DEVICE"),
                      help=_("Virtual camera name or /dev/videoN. Enables output."))
    live.add_argument("--live-mirror", action="store_true", help=_("Mirror the live camera image"))
    live.add_argument("--live-resizable", action="store_true", help=_("Allow resizing the live preview"))

    runtime = program.add_argument_group(_("Performance"))
    runtime.add_argument("--max-memory", type=int, default=4 if sys.platform == "darwin" else 16, metavar="GB",
                         help=_("Memory limit in GB where supported"))
    providers = [] if remaining in (["--check"], ["-v"], ["--version"]) else available_providers()
    preferred = next((name for name in ("cuda", "rocm", "coreml", "openvino", "dml", "cpu")
                      if name in providers), "cpu")
    provider_help = (_("Available execution providers") + "  " + ", ".join(providers)
                     if providers else _("Install ONNX Runtime to list execution providers"))
    runtime.add_argument("--execution-provider", default=[preferred],
                         choices=providers or None, nargs="+", metavar=_("NAME"),
                         help=provider_help)
    runtime.add_argument("--execution-threads", type=int, metavar="N", help=_("Number of processing threads"))
    runtime.add_argument("--det-size", type=int, default=modules.globals.DEFAULT_DET_SIZE,
                         choices=[160, 320, 640], help=_("Face detection input size in pixels"))

    # register deprecated args
    program.add_argument('-f', '--face', help=argparse.SUPPRESS, dest='source_path_deprecated')
    program.add_argument('--cpu-cores', help=argparse.SUPPRESS, dest='cpu_cores_deprecated', type=int)
    program.add_argument('--gpu-vendor', help=argparse.SUPPRESS, dest='gpu_vendor_deprecated')
    program.add_argument('--gpu-threads', help=argparse.SUPPRESS, dest='gpu_threads_deprecated', type=int)

    args = program.parse_args()
    if args.check:
        if remaining != ["--check"]:
            program.error(_("Use --check alone or with --lang."))
        from modules.diagnostics import check_installation
        raise SystemExit(check_installation())
    if any((args.source_path, args.source_path_deprecated, args.target_path, args.output_path)):
        if not ((args.source_path or args.source_path_deprecated) and args.target_path and args.output_path):
            program.error(_("File processing requires --source, --target and --output."))
        if args.virtual_cam or args.virtual_cam_device:
            program.error(_("--virtual-cam and --virtual-cam-device are for the Live window only."))

    return args
