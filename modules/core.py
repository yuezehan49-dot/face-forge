import os
import sys
# single thread doubles cuda performance - needs to be set before torch import
if any(arg.startswith('--execution-provider') for arg in sys.argv):
    os.environ['OMP_NUM_THREADS'] = '6'
# reduce tensorflow log level
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'
import warnings
from typing import List
import platform
import signal
import shutil
import tempfile
import argparse
try:
    import torch
    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False
import onnxruntime
try:
    import tensorflow
    HAS_TENSORFLOW = True
except ImportError:
    HAS_TENSORFLOW = False

import modules.globals
from modules.gettext import _, detect_language, language
import modules.metadata
from modules import platform_info
import modules.ui as ui
from modules.processors.frame.core import get_frame_processors_modules, process_video_in_memory
from modules.utilities import has_image_extension, is_image, is_video, detect_fps, create_video, extract_frames, get_temp_frame_paths, restore_audio, create_temp, move_temp, clean_temp, normalize_output_path

if HAS_TORCH and 'ROCMExecutionProvider' in modules.globals.execution_providers:
    del torch

warnings.filterwarnings('ignore', category=FutureWarning, module='insightface')
if HAS_TORCH:
    warnings.filterwarnings('ignore', category=UserWarning, module='torchvision')


class _HelpFormatter(argparse.RawDescriptionHelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        super().add_usage(usage, actions, groups, prefix or _("Usage") + "  ")


def _argument_parser() -> argparse.ArgumentParser:
    # argparse exits as soon as it sees --help. Read the language first so
    # both "--help -l zh" and "-l zh --help" render the same catalog.
    locale_parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    locale_parser.add_argument("-l", "--lang", default=detect_language())
    locale_args, _unknown = locale_parser.parse_known_args()
    language.load_language(locale_args.lang)

    program = argparse.ArgumentParser(
        add_help=False,
        formatter_class=_HelpFormatter,
        usage="%(prog)s " + _("[options]"),
        description=_("Start FaceForge without file arguments to open the desktop app."),
        epilog=_("Examples") + "\n"
               "  python run.py -l zh\n"
               "  python run.py -s media/source.png -t media/target.png -o result.png\n"
               "  python run.py --virtual-cam",
    )
    general = program.add_argument_group(_("General"))
    general.add_argument("-h", "--help", action="help", help=_("Show this help and exit"))
    general.add_argument("-v", "--version", action="version", help=_("Show the version and exit"),
                         version=f"{modules.metadata.name} {modules.metadata.version}")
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
    runtime.add_argument("--max-memory", type=int, default=suggest_max_memory(), metavar="GB",
                         help=_("Memory limit in GB where supported"))
    providers = suggest_execution_providers()
    runtime.add_argument("--execution-provider", default=[suggest_default_execution_provider()],
                         choices=providers, nargs="+", metavar=_("NAME"),
                         help=_("Available execution providers") + "  " + ", ".join(providers))
    runtime.add_argument("--execution-threads", type=int, metavar="N", help=_("Number of processing threads"))
    runtime.add_argument("--det-size", type=int, default=modules.globals.DEFAULT_DET_SIZE,
                         choices=[160, 320, 640], help=_("Face detection input size in pixels"))

    # register deprecated args
    program.add_argument('-f', '--face', help=argparse.SUPPRESS, dest='source_path_deprecated')
    program.add_argument('--cpu-cores', help=argparse.SUPPRESS, dest='cpu_cores_deprecated', type=int)
    program.add_argument('--gpu-vendor', help=argparse.SUPPRESS, dest='gpu_vendor_deprecated')
    program.add_argument('--gpu-threads', help=argparse.SUPPRESS, dest='gpu_threads_deprecated', type=int)

    return program


def parse_args() -> None:
    signal.signal(signal.SIGINT, lambda signal_number, frame: destroy())
    program = _argument_parser()
    args = program.parse_args()
    if any((args.source_path, args.source_path_deprecated, args.target_path, args.output_path)):
        if not ((args.source_path or args.source_path_deprecated) and args.target_path and args.output_path):
            program.error(_("File processing requires --source, --target and --output."))
        if args.virtual_cam or args.virtual_cam_device:
            program.error(_("--virtual-cam and --virtual-cam-device are for the Live window only."))

    modules.globals.source_path = args.source_path or args.source_path_deprecated
    modules.globals.target_path = args.target_path
    modules.globals.output_path = normalize_output_path(modules.globals.source_path, modules.globals.target_path, args.output_path)
    modules.globals.frame_processors = args.frame_processor
    modules.globals.headless = bool(args.target_path)
    modules.globals.keep_fps = args.keep_fps or not modules.globals.headless
    modules.globals.keep_audio = args.keep_audio
    modules.globals.keep_frames = args.keep_frames
    modules.globals.many_faces = args.many_faces
    modules.globals.mouth_mask = args.mouth_mask
    modules.globals.virtual_cam_enabled = args.virtual_cam or bool(args.virtual_cam_device)
    modules.globals.virtual_cam_device = args.virtual_cam_device
    modules.globals.map_faces = args.map_faces
    modules.globals.video_encoder = args.video_encoder
    modules.globals.video_quality = args.video_quality
    modules.globals.live_mirror = args.live_mirror
    modules.globals.live_resizable = args.live_resizable
    modules.globals.max_memory = args.max_memory
    modules.globals.execution_providers = decode_execution_providers(args.execution_provider)
    modules.globals.execution_threads = args.execution_threads
    modules.globals.det_size = args.det_size
    modules.globals.lang = language.current_language

    # The argparse default (None) avoids evaluating suggest_execution_threads()
    # before providers are decoded, and deprecated-arg overrides above may
    # have already set execution_threads.
    if modules.globals.execution_threads is None:
        modules.globals.execution_threads = suggest_execution_threads()

    #for ENHANCER tumblers:
    for enhancer_key in ('face_enhancer', 'face_enhancer_gpen256', 'face_enhancer_gpen512'):
        modules.globals.fp_ui[enhancer_key] = enhancer_key in args.frame_processor

    # translate deprecated args
    if args.source_path_deprecated:
        print('\033[33mArgument -f and --face are deprecated. Use -s and --source instead.\033[0m')
        modules.globals.source_path = args.source_path_deprecated
        modules.globals.output_path = normalize_output_path(args.source_path_deprecated, modules.globals.target_path, args.output_path)
    if args.cpu_cores_deprecated:
        print('\033[33mArgument --cpu-cores is deprecated. Use --execution-threads instead.\033[0m')
        modules.globals.execution_threads = args.cpu_cores_deprecated
    if args.gpu_vendor_deprecated == 'apple':
        print('\033[33mArgument --gpu-vendor apple is deprecated. Use --execution-provider coreml instead.\033[0m')
        modules.globals.execution_providers = decode_execution_providers(['coreml'])
    if args.gpu_vendor_deprecated == 'nvidia':
        print('\033[33mArgument --gpu-vendor nvidia is deprecated. Use --execution-provider cuda instead.\033[0m')
        modules.globals.execution_providers = decode_execution_providers(['cuda'])
    if args.gpu_vendor_deprecated == 'amd':
        print('\033[33mArgument --gpu-vendor amd is deprecated. Use --execution-provider cuda instead.\033[0m')
        modules.globals.execution_providers = decode_execution_providers(['rocm'])
    if args.gpu_threads_deprecated:
        print('\033[33mArgument --gpu-threads is deprecated. Use --execution-threads instead.\033[0m')
        modules.globals.execution_threads = args.gpu_threads_deprecated


def encode_execution_providers(execution_providers: List[str]) -> List[str]:
    return [execution_provider.replace('ExecutionProvider', '').lower() for execution_provider in execution_providers]


def decode_execution_providers(execution_providers: List[str]) -> List[str]:
    return [provider for provider, encoded_execution_provider in zip(onnxruntime.get_available_providers(), encode_execution_providers(onnxruntime.get_available_providers()))
            if any(execution_provider in encoded_execution_provider for execution_provider in execution_providers)]


def suggest_max_memory() -> int:
    if platform.system().lower() == 'darwin':
        return 4
    return 16


def suggest_default_execution_provider() -> str:
    """Pick the best available provider: cuda > rocm > coreml > openvino > dml > cpu."""
    available = encode_execution_providers(onnxruntime.get_available_providers())
    for pref in ('cuda', 'rocm', 'coreml', 'openvino', 'dml'):
        if pref in available:
            return pref
    return 'cpu'


def suggest_execution_providers() -> List[str]:
    return encode_execution_providers(onnxruntime.get_available_providers())


def suggest_execution_threads() -> int:
    """Suggest optimal thread count based on hardware and execution provider."""
    import os
    
    # Get CPU count
    cpu_count = os.cpu_count() or 4
    
    if 'DmlExecutionProvider' in modules.globals.execution_providers:
        return 1
    if 'ROCMExecutionProvider' in modules.globals.execution_providers:
        return 1
    if 'CUDAExecutionProvider' in modules.globals.execution_providers:
        return 2
    if 'OpenVINOExecutionProvider' in modules.globals.execution_providers:
        return 1
    
    # For CPU execution, use most cores but leave some for system
    return max(4, min(cpu_count - 2, 16))


def limit_resources() -> None:
    # prevent tensorflow memory leak
    if HAS_TENSORFLOW:
        gpus = tensorflow.config.experimental.list_physical_devices('GPU')
        for gpu in gpus:
            tensorflow.config.experimental.set_memory_growth(gpu, True)
    # limit memory usage
    if modules.globals.max_memory:
        # setrlimit(RLIMIT_DATA) fails with EINVAL on macOS, crashing on launch.
        # See https://github.com/hacksider/Deep-Live-Cam/issues/1848
        if platform.system().lower() == 'darwin':
            return
        memory = modules.globals.max_memory * 1024 ** 3
        if platform.system().lower() == 'windows':
            import ctypes
            kernel32 = ctypes.windll.kernel32
            kernel32.SetProcessWorkingSetSize(-1, ctypes.c_size_t(memory), ctypes.c_size_t(memory))
        else:
            import resource
            resource.setrlimit(resource.RLIMIT_DATA, (memory, memory))


def release_resources() -> None:
    if 'CUDAExecutionProvider' in modules.globals.execution_providers and HAS_TORCH:
        torch.cuda.empty_cache()


def pre_check() -> bool:
    if sys.version_info < (3, 10):
        update_status(_('Python version is not supported - please upgrade to 3.10 or higher.'))
        return False
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        update_status(_('Install both ffmpeg and ffprobe and add them to PATH.'))
        return False
    return True


def update_status(message: str, scope: str = 'FGC.CORE') -> None:
    print(f'[{scope}] {message}')
    if not modules.globals.headless:
        ui.update_status(message)

def start() -> None:
    """Start processing with performance monitoring."""
    import time
    
    start_time = time.time()
    
    for frame_processor in get_frame_processors_modules(modules.globals.frame_processors):
        if not frame_processor.pre_start():
            return
    update_status(_('Processing...'))
    
    target = modules.globals.target_path
    output = modules.globals.output_path
    if not target or not output:
        update_status(_("Select an image or video for target path."))
        return
    if any(path and os.path.realpath(path) == os.path.realpath(output)
           for path in (target, modules.globals.source_path)):
        update_status(_("Choose a new output file to protect the original."))
        return
    if ui.check_and_ignore_nsfw(target, destroy):
        return
    if has_image_extension(target):
        # A processor may return early when no face can be found. Never
        # expose a copy of the original as a successful swap in that case.
        try:
            parent = os.path.dirname(os.path.abspath(output))
            with tempfile.TemporaryDirectory(dir=parent) as tmp:
                current = target
                for index, processor in enumerate(get_frame_processors_modules(modules.globals.frame_processors)):
                    update_status(_("Progressing..."), processor.NAME)
                    result = os.path.join(tmp, str(index) + os.path.splitext(output)[1])
                    processor.process_image(modules.globals.source_path, current, result)
                    release_resources()
                    if not is_image(result) or not os.path.getsize(result):
                        update_status(_("Processing to image failed!"))
                        return
                    current = result
                if current == target:
                    update_status(_("Processing to image failed!"))
                    return
                os.replace(current, output)
        except Exception as exc:
            print(f"[FGC.CORE] {exc}")
            update_status(_("Processing to image failed!"))
            return
        elapsed = time.time() - start_time
        update_status(_("Processing to image succeed! (Time: {elapsed:.2f}s)").format(elapsed=elapsed))
        return

    # Detect FPS early (needed by both pipelines)
    if modules.globals.keep_fps:
        update_status(_('Detecting fps...'))
        fps = detect_fps(modules.globals.target_path)
    else:
        fps = 30.0

    video_created = False

    # --- In-memory pipeline (non-map_faces only) ---
    # Reads frames from FFmpeg pipe, processes in memory, encodes directly.
    # Eliminates all per-frame PNG disk I/O for a major speed-up.
    if not modules.globals.map_faces and not modules.globals.keep_frames:
        update_status(_("Processing video in-memory at {fps} fps...").format(fps=fps))
        create_temp(modules.globals.target_path)

        processing_start = time.time()
        video_created = process_video_in_memory(
            modules.globals.source_path,
            modules.globals.target_path,
            fps,
        )
        processing_time = time.time() - processing_start
        release_resources()

        if video_created:
            update_status(_("In-memory processing + encoding completed in {processing_time:.2f}s").format(processing_time=processing_time))

    # --- Disk-based fallback (required for map_faces, or if pipe failed) ---
    if not video_created:
        if not modules.globals.map_faces and not modules.globals.keep_frames:
            update_status(_('Falling back to disk-based processing...'))

        create_temp(modules.globals.target_path)
        update_status(_('Extracting frames...'))
        if not extract_frames(modules.globals.target_path):
            update_status(_("Frame extraction failed. Check FFmpeg and the input video."))
            clean_temp(modules.globals.target_path)
            return

        temp_frame_paths = get_temp_frame_paths(modules.globals.target_path)
        if not temp_frame_paths:
            update_status(_("Frame extraction failed. Check FFmpeg and the input video."))
            clean_temp(modules.globals.target_path)
            return
        total_frames = len(temp_frame_paths)
        update_status(_("Processing {total_frames} frames with {threads} threads...").format(total_frames=total_frames, threads=modules.globals.execution_threads))

        processing_start = time.time()
        for frame_processor in get_frame_processors_modules(modules.globals.frame_processors):
            update_status(_('Progressing...'), frame_processor.NAME)
            frame_processor.process_video(modules.globals.source_path, temp_frame_paths)
            release_resources()
        processing_time = time.time() - processing_start
        fps_processing = total_frames / processing_time if processing_time > 0 else 0
        update_status(_("Frame processing completed in {processing_time:.2f}s ({fps_processing:.2f} fps)").format(processing_time=processing_time, fps_processing=fps_processing))

        encoding_start = time.time()
        update_status(_("Creating video with {fps} fps...").format(fps=fps))
        video_created = create_video(modules.globals.target_path, fps)
        encoding_time = time.time() - encoding_start
        if video_created:
            update_status(_("Video encoding completed in {encoding_time:.2f}s").format(encoding_time=encoding_time))

    if not video_created:
        update_status(_('Video encoding failed. No temporary output video was created.'))
        clean_temp(modules.globals.target_path)
        return
    
    # handle audio
    if modules.globals.keep_audio:
        if modules.globals.keep_fps:
            update_status(_('Restoring audio...'))
        else:
            update_status(_('Restoring audio might cause issues as fps are not kept...'))
        if not restore_audio(modules.globals.target_path, modules.globals.output_path):
            clean_temp(modules.globals.target_path)
            update_status(_('Could not merge audio. Check the output format and destination.'))
            return
    else:
        move_temp(modules.globals.target_path, modules.globals.output_path)
    
    # clean and validate
    clean_temp(modules.globals.target_path)
    
    total_time = time.time() - start_time
    if is_video(modules.globals.target_path) and modules.globals.output_path and os.path.isfile(modules.globals.output_path):
        update_status(_("Video processing succeeded! Total time: {total_time:.2f}s").format(total_time=total_time))
    else:
        update_status(_('Processing to video failed!'))


def destroy(to_quit=True) -> None:
    if modules.globals.target_path:
        clean_temp(modules.globals.target_path)
    if to_quit:
        quit()


def run() -> None:
    parse_args()
    platform_info.print_banner()
    if not pre_check():
        raise SystemExit(1)
    for frame_processor in get_frame_processors_modules(modules.globals.frame_processors):
        if not frame_processor.pre_check():
            raise SystemExit(1)
    # Pre-load face analyser in main thread before GUI starts
    #from modules.face_analyser import get_face_analyser
    #get_face_analyser()
    limit_resources()
    if modules.globals.headless:
        start()
    else:
        window = ui.init(start, destroy, modules.globals.lang)
        window.mainloop()
