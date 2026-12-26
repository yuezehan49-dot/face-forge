<div align="center">
  <p><a href="README.md">简体中文</a> · <strong>English</strong></p>
  <img src="modules/assets/logo.svg" width="76" height="76" alt="FaceForge">
  <h1>幻颜 · FaceForge</h1>
  <p>Compare faces side by side, export images and videos locally, or send the live preview to a virtual camera.</p>
  <p><code>Python 3.12</code> · <code>PySide6</code> · <code>InsightFace</code> · <code>ONNX Runtime</code> · <code>pyvirtualcam</code> · <code>AGPL-3.0</code></p>
  <p><a href="#installation">Installation</a> · <a href="#try-the-example">Try the example</a> · <a href="#virtual-camera">Virtual camera</a> · <a href="#acceleration">Acceleration</a> · <a href="#license-and-credits">License and credits</a></p>
</div>

![FaceForge with two fictional portraits and local camera, masking, enhancement and export controls](docs/workspace-en.png)

FaceForge is a free, open-source desktop application derived from [hacksider/Deep-Live-Cam](https://github.com/hacksider/Deep-Live-Cam). This version adds a redesigned bilingual workspace, local example portraits, a comparison view and live virtual camera output. **Use the pretrained models only for non-commercial research. Respect the rights of everyone depicted.**

## Installation

Use 64-bit Python 3.12 and [FFmpeg 6+](https://ffmpeg.org/download.html). Check that both `ffmpeg -version` and `ffprobe -version` work in a terminal. Building InsightFace may require a C++ compiler. Install the Desktop development with C++ workload from Visual Studio Build Tools on Windows, or Xcode Command Line Tools on macOS.

Extract the source archive or clone the repository. Run the following in the directory containing `run.py`.

**Windows · PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py -l en
```

**macOS / Linux**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python run.py -l en
```

After installation, double-click [run-faceforge.bat](run-faceforge.bat) on Windows or [启动幻颜.command](启动幻颜.command) on macOS. If startup fails on Windows, the launcher keeps the error visible. Check the selected Python environment, dependencies and FFmpeg installation.

**The interface and command-line help support English and Simplified Chinese.** Chinese systems default to Simplified Chinese. Other systems and shortcuts specifying an unsupported language use English. In the commands below, `python` refers to the interpreter in your virtual environment.

| Task | English | 简体中文 |
| --- | --- | --- |
| Start the desktop app | `python run.py -l en` | `python run.py -l zh` |
| Show grouped options and examples | `python run.py -l en --help` | `python run.py -l zh --help` |

The first launch downloads the swap model from the [upstream Hugging Face repository](https://huggingface.co/hacksider/deep-live-cam). Face analysis, content screening and optional enhancement weights download when needed. Follow the terminal progress or use the [manual placement guide](models/instructions.txt).

| Weights | Purpose | Default location |
| --- | --- | --- |
| inswapper_128.onnx or inswapper_128_fp16.onnx | Face swap, choose one | `models/` |
| buffalo_l | Detection and recognition | `~/.insightface/models/buffalo_l/` |
| open_nsfw_weights.h5 | Content screening | `~/.opennsfw2/weights/` |
| GFPGAN or GPEN | Optional enhancement | `models/` |

## Try the example

1. Click **Load example** (载入示例) to open the two [AI-generated fictional adult portraits](media/README.md).
2. Click **Preview** (预览). Compare the original target on the left to the locally generated result on the right. Try lowering **Opacity** to see more of the original face. **Mouth Mask** and **Forehead** preserve more of the target's mouth and hairline.
3. Choose **Start** (开始导出) and a new output filename. Check the status bar for completion before opening the file.

The screenshot below uses **Face Enhancer → GPEN-512**. Enhancement is off by default. The first preview with this model downloads approximately 271 MiB of additional weights.

![Real comparison view showing the target and the AI-generated face using the sample portraits](docs/preview-en.png)

| Mode | Workflow |
| --- | --- |
| Image | Drop an image into each panel. For multiple people, enable **Map faces**, click **Start**, select a source for each target and submit at least one pair. **Many faces** uses one source for all detected faces. |
| Video | Select an MP4 or MKV and scrub through the preview. Choose **Keep fps** and **Keep audio** as needed, then click **Start**. FaceForge copies the first audio track and falls back to transcoding if the output container rejects it. |
| Live | Select a source and a physical camera. Click **Live** for a local preview. In mapping mode, click **Add** and choose a source and a reference image of the person to match. |

To export the example from a terminal, use distinct input and output paths.

```bash
python run.py -l en -s media/source.png -t media/target.png -o result.png
```

## Virtual camera

Install the driver first. See the [pyvirtualcam platform notes](https://github.com/letmaik/pyvirtualcam#installation).

| Platform | Setup |
| --- | --- |
| Windows | Install [OBS Studio](https://obsproject.com/) 26.1+ or [Unity Capture](https://github.com/schellingb/UnityCapture). Only one program can write to the OBS camera at a time. |
| macOS | On macOS 13 or later use OBS 30+. Start the virtual camera once in OBS, approve the camera extension in System Settings, stop the output and quit OBS. Availability depends on system permissions and the receiving application. |
| Linux | Install v4l2loopback. On Ubuntu, run `sudo apt install v4l2loopback-dkms` followed by `sudo modprobe v4l2loopback devices=1 exclusive_caps=1`. |

1. Select a physical input, start **Live**, then enable **Output to virtual camera**. The switch takes effect immediately and is saved locally. The status bar reports the device name.
2. Select that camera in the receiving application. Select the microphone separately. To mix the feed in OBS and publish via OBS Virtual Camera on Windows, send FaceForge output to Unity Capture first.
3. Close the live window to release the devices. A registered driver may remain listed. Do not select the same device for input and output.

To start with the switch enabled, use either command, then select a source and start **Live** in the application.

```bash
python run.py --virtual-cam
python run.py --virtual-cam-device "OBS Virtual Camera"
```

Output uses the negotiated capture size and frame rate, padding odd dimensions to even values. Actual frame delivery depends on screening, inference and hardware. If the device is missing or busy, local preview continues. Apple Silicon checks covered real inference with simulated input and output, plus a missing driver. Windows OBS, Tencent Meeting and DingTalk still need physical device testing.

## Acceleration

Run `python run.py --help` for available providers. Use `--execution-provider coreml` on supported Apple Silicon systems or `--execution-provider cpu` for CPU inference. For compatible NVIDIA hardware and drivers, install the CUDA 13.2 dependencies with `python -m pip install -r requirements-cuda.txt` after the base requirements. Launch with `python run.py --execution-provider cuda`.

For Windows DirectML, use a separate environment. After installing base requirements, replace the ONNX Runtime distribution.

```powershell
.\.venv\Scripts\python.exe -m pip uninstall -y onnxruntime-gpu onnxruntime
.\.venv\Scripts\python.exe -m pip install onnxruntime-directml
.\.venv\Scripts\python.exe run.py --execution-provider dml
```

## Tests and troubleshooting

```bash
python -m pip install pytest ruff
python -m pytest tests/ -q
python -m ruff check
```

The tests use simulated devices. See [manual checks](CONTRIBUTING.md) and the [illustrated Chinese guide](docs/使用指南.md). This source distribution includes no installer or pretrained weights.

- **Camera unavailable** — check OS permissions, close applications holding the device, refresh the list and restart Live after changing capture resolution.
- **Model download or screening error** — check connectivity, certificates, disk space, installed dependencies and the [model locations](models/instructions.txt). Screening errors stop processing.
- **Low frame rate or memory pressure** — disable enhancement and Poisson blending, lower detection size to 320 and start with 640 × 480 capture. Async swap can help single-face previews, but expressions may lag.

## Disclaimer and ethics

- Get explicit consent before using a real person's likeness. Respect privacy, dignity and copyright. Clearly label all shared results and streams as **AI-generated face swaps**. Export and virtual output do not add an automatic disclosure.
- Avoid impersonation, fraud, harassment, non-consensual intimate content, nudity, graphic violence and sensitive material such as war footage. OpenNSFW2 screens images, sampled video frames and live inputs. It cannot detect every risk. The original face can appear when tracking is lost. Do not rely on this tool for anonymity.
- Inference is local. Model downloads and the random portrait button contact external services. A receiving application can read video when virtual output is enabled.
- Users are responsible for complying with applicable laws and for consequences of illegal or infringing use. The project may change features, add watermarks or cease maintenance when legally required. The code license governs software rights.

## License and credits

- Code is released under [GNU AGPL-3.0](LICENSE). Thanks to [hacksider/Deep-Live-Cam](https://github.com/hacksider/Deep-Live-Cam) and its contributors. Based on [b8ecb07](https://github.com/hacksider/Deep-Live-Cam/commit/b8ecb07079e4659ba186cd1a1b47b483b2081b94), modified in December 2026 for FaceForge branding, localization, screening integration and virtual camera support.
- Weights have separate terms. The [InsightFace model notice](https://pypi.org/project/insightface/0.7.3/) limits pretrained weights, including inswapper and buffalo_l, to non-commercial research. FaceForge provides source code for free, without bundled models or paid builds.
- Thanks to [OpenNSFW2](https://github.com/bhky/opennsfw2), [pyvirtualcam](https://github.com/letmaik/pyvirtualcam), [ONNX Runtime](https://onnxruntime.ai/), [GFPGAN](https://github.com/TencentARC/GFPGAN) and [GPEN](https://github.com/yangxy/GPEN).
