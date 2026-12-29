<div align="center">
  <p><strong>简体中文</strong> · <a href="README.en.md">English</a></p>
  <img src="modules/assets/logo.svg" width="76" height="76" alt="幻颜">
  <h1>幻颜 · FaceForge</h1>
  <p>在本机对比换脸前后的画面，导出图片和视频，或将直播预览送到虚拟摄像头。</p>
  <p><code>Python 3.12</code> · <code>PySide6</code> · <code>InsightFace</code> · <code>ONNX Runtime</code> · <code>pyvirtualcam</code> · <code>AGPL-3.0</code></p>
  <p><a href="#安装与启动">安装与启动</a> · <a href="#试用示例">试用示例</a> · <a href="#虚拟摄像头">虚拟摄像头</a> · <a href="docs/使用指南.md">图文指南</a> · <a href="#许可">许可</a></p>
</div>

![幻颜中文主窗口，左侧是两张虚构人物肖像和直播设置，右侧可调整换脸、遮罩、增强和导出](docs/workspace.png)

幻颜是免费的开源桌面工具，提供简体中文和英文界面。首次使用时，可以载入两张内置示例肖像，在本机对比处理前后的画面。**模型仅供非商业学习研究，请勿用于商业及侵权用途。**

## 安装与启动

### 双击启动

在 [GitHub Releases](https://github.com/yuezehan49-dot/face-forge/releases) 下载最新版的 `FaceForge-版本号-source.zip`，完整解压到可写的本地文件夹。打开包含 `run.py` 的目录，按下表操作。首次使用需要联网，预留几 GB 磁盘空间。安装时请保持窗口打开。

| 系统 | 首次启动 | 只安装和检查，暂不启动 |
| --- | --- | --- |
| macOS（Apple Silicon 推荐 14 及以上） | 双击 [启动幻颜.command](启动幻颜.command)，按回车确认 | `/bin/zsh ./启动幻颜.command --setup` |
| Windows 10/11 x64 | 双击 [run-faceforge.bat](run-faceforge.bat)，按 Y 确认 | `.\run-faceforge.bat --setup` |
| Linux（已安装 64 位 Python 3.12） | 执行右侧命令，再运行 `.venv/bin/python run.py` | `python3.12 setup_faceforge.py` |

启动器优先使用已有的项目环境。新安装时，Mac 和 Windows 会查找 Python 3.12，找不到时下载项目专用版本。随后自动创建 `.venv`、安装预编译依赖、补齐 FFmpeg 和 ffprobe 并检查环境。看到「正在启动幻颜」后，等待首次模型下载完成，进入主窗口点击 **载入示例**。以后双击同一文件即可。安装中断时重新双击即可重试。

自动安装使用 CPU 或 Apple CoreML，不需要手动激活环境或修改系统 PATH。依赖来自 PyPI。按需获取的 [Python](https://github.com/astral-sh/python-build-standalone/releases/tag/20261215) 和 [视频工具](https://github.com/zackees/ffmpeg_bins/tree/df95abcb0ce6efff710dda5ef28a2f6f1dc21493/v8.0) 会在解压前校验 SHA-256。只想查看问题可用 `--check`，不会安装软件。遇到下载中断、旧环境或启动问题，可查看[安装排查](docs/使用指南.md#安装与重试)。

<details>
<summary>手动安装和自定义显卡环境</summary>

如需 CUDA 或 DirectML，使用独立的项目副本按以下步骤安装，避免在自动安装的环境中混装不同的 ONNX Runtime。准备 64 位 Python 3.12 和 [FFmpeg 6+](https://ffmpeg.org/download.html)，确保 `ffmpeg -version` 与 `ffprobe -version` 均可运行。手动安装使用 InsightFace 0.7.3，可能需要 Visual Studio Build Tools 的 C++ 桌面开发工具或 Xcode 命令行工具。

**Windows · PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

**macOS / Linux**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python run.py
```

自定义运行设备的后续步骤见[运行设备](#运行设备)。

</details>

**界面和命令行帮助支持简体中文和英文**。中文系统默认显示简体中文，其他系统默认显示英文。旧快捷方式指定了其他语言时会自动使用英文。下表中的 `python` 指虚拟环境里的解释器。

| 操作 | 简体中文 | English |
| --- | --- | --- |
| 检查安装环境 | `python run.py -l zh --check` | `python run.py -l en --check` |
| 启动桌面应用 | `python run.py -l zh` | `python run.py -l en` |
| 查看分组帮助和示例 | `python run.py -l zh --help` | `python run.py -l en --help` |

**安装后可双击检查环境**。Windows 使用 [check-faceforge.bat](check-faceforge.bat)，macOS 使用 [检查环境.command](检查环境.command)。也可以运行 `python run.py --check`。它会查找核心 Python 模块、运行 FFmpeg 和 ffprobe 的版本查询，并检查已有模型文件。它不会下载模型、读取照片或打开摄像头。若提示「基础环境检查通过」，即可试用示例。首次使用时才会下载的模型会单独列出。遇到缺项可查看[环境检查说明](docs/使用指南.md#环境检查)。

首次启动时，幻颜会自动下载缺少的换脸模型。首次分析人脸、检查内容或开启增强时会继续下载相应权重。下载期间请留意终端进度。网络受限时可按[模型放置清单](models/instructions.txt)手动安装。

| 模型 | 用途 | 默认位置 |
| --- | --- | --- |
| inswapper_128.onnx 或 inswapper_128_fp16.onnx | 换脸，任选其一 | `models/` |
| buffalo_l | 人脸检测与识别 | `~/.insightface/models/buffalo_l/` |
| open_nsfw_weights.h5 | 内容检查 | `~/.opennsfw2/weights/` |
| GFPGAN / GPEN | 可选的画质增强 | `models/` |

## 试用示例

1. 点击 **载入示例**，左侧会出现两张 [AI 生成的虚构成年人肖像](media/README.md)。
2. 点 **预览**。左边是目标原图，右边是本机推理结果。拖动 **换脸强度**，观察五官变化。调整 **嘴部遮罩** 或 **额头保留**，可以保留更多目标特征。
3. 点 **开始导出**，选择新文件名。底部状态栏显示完成后即可打开文件。

下图使用 **画质增强 → GPEN-512**。增强默认关闭，首次选择后预览会额外下载约 271 MiB 的权重。

![虚构人物的原图与本机生成的 AI 换脸预览并排对照](docs/preview.png)

| 模式 | 操作和结果 |
| --- | --- |
| 图片 | 可直接拖入源图和目标图片。开启「多人脸映射」后点「开始导出」，为检测到的目标分别选择源图。 |
| 视频 | 选择 MP4 或 MKV，拖动预览滑块抽查。按需勾选「保持原帧率」和「保留音频」。幻颜会优先原样复制第一条音轨，输出格式不兼容时再转码。 |
| 直播 | 选择源图和物理摄像头，点「开启直播预览」。在本地检查实时画面，再决定是否输出。 |

也可以在终端处理示例图片。输入和输出请使用不同路径。

```bash
python run.py -l zh -s media/source.png -t media/target.png -o result.png
```

## 虚拟摄像头

1. 准备写入设备。Windows 可用 OBS Studio 26.1+ 或 Unity Capture，macOS 13 及以上建议 OBS 30+ 并批准相机扩展，Linux 使用 v4l2loopback。参阅[分平台安装步骤](docs/使用指南.md#虚拟摄像头)及 [pyvirtualcam 说明](https://github.com/letmaik/pyvirtualcam#installation)。
2. 在幻颜的直播预览中勾选 **输出到虚拟摄像头**。开关即时生效并保存在本机。状态栏会显示设备名。该功能只输出视频，音频由接收软件单独选择。
3. 在接收软件中选择对应的虚拟摄像头。避免在 OBS 中同时向同一虚拟设备写入。关闭预览会释放设备，已安装的驱动名称可能继续显示。

可在启动时预先打开开关或指定设备。下面两条命令任选一条，然后在窗口中选择源图并启动直播预览。

```bash
python run.py --virtual-cam
python run.py --virtual-cam-device "OBS Virtual Camera"
```

输出采用采集设备协商的分辨率与帧率，奇数宽高会补至偶数。实际更新速度受内容检查、模型和硬件影响。设备缺失或占用时会停止虚拟输出并保留本地预览。当前已在 Apple Silicon 上验证模拟输入与写入端、真实模型推理和缺驱动降级。Windows OBS、腾讯会议和钉钉实机联调仍待验证。

## 运行设备

用 `python run.py --help` 查看当前可选项。Apple Silicon 可用 `--execution-provider coreml`，通用回退选项为 `--execution-provider cpu`。使用 NVIDIA 的 CUDA 13.2 配置时，先核对显卡和驱动兼容性，再在基础环境中安装 `python -m pip install -r requirements-cuda.txt`，用 `python run.py --execution-provider cuda` 启动。

Windows 使用 DirectML 时，在单独的虚拟环境中安装基础依赖，然后切换 ONNX Runtime 发行版。

```powershell
.\.venv\Scripts\python.exe -m pip uninstall -y onnxruntime-gpu onnxruntime
.\.venv\Scripts\python.exe -m pip install onnxruntime-directml
.\.venv\Scripts\python.exe run.py --execution-provider dml
```

## 测试与排查

```bash
python -m pip install pytest ruff
python -m pytest tests/ -q
python -m ruff check
```

自动化测试使用模拟摄像头和无害样本，无需真实驱动。参阅[常见问题](docs/使用指南.md#常见问题)和[实机验收步骤](CONTRIBUTING.md)。本版本以源码运行，含自动安装脚本，不含预训练模型或独立应用安装包。

## 免责声明与伦理

- 使用真人肖像前请取得明确授权，尊重隐私、人格和著作权。分享或直播时清楚标注「AI 生成 / 换脸」。导出和虚拟输出不会自动添加标注。
- 请勿冒充他人、实施欺诈、骚扰、制作未经同意的私密内容，或处理裸露、血腥暴力、战争等敏感素材。内置 OpenNSFW2 会检查图片、视频采样帧与直播输入，无法识别所有风险。检测丢失时可能显示原脸，请勿依赖换脸匿名。
- 本地推理无需上传所选图片或视频。模型下载与随机人脸按钮会访问外部服务。开启虚拟输出后，接收应用可能读取画面。
- 使用者须遵守适用法律并自行承担违法或侵权使用造成的后果。项目可依法调整功能、添加水印或停止维护。以上为使用提醒，代码授权以许可证原文为准。

## 许可

- 代码采用 [GNU AGPL-3.0](LICENSE) 许可。2026 年 12 月的修改包括品牌、中文界面、内容检查和虚拟摄像头输出。
- 预训练权重按各自许可使用。[InsightFace 模型说明](https://pypi.org/project/insightface/0.7.3/)将预训练模型限定为非商业研究用途，包含本项目使用的 inswapper 和 buffalo_l。幻颜免费提供源码，不分发模型、不提供付费构建。
