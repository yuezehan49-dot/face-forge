# 验收与贡献 · Checks and contributions

从 [README](README.md) 安装依赖后，在虚拟环境中执行以下检查。

Install the [base dependencies](README.en.md) first, then run these checks in the virtual environment.

```bash
python -m pip install pytest ruff
python -m pytest tests/ -q
python -m ruff check
python -m compileall -q run.py setup_faceforge.py modules
```

新增界面文本请用 `_()` 包裹英文原文，更新 [中文词条](locales/zh.json)，保持格式占位符一致。请勿提交模型、用户设置、个人文件路径或未经授权的人脸。

Wrap new UI text in `_()` and update the [Chinese catalog](locales/zh.json) with matching placeholders. Exclude models, local preferences, private paths and unauthorized faces.

## 实机验收 · Device checks

记录系统、运行设备、输入分辨率、帧率、驱动及接收软件版本。仅使用虚构或已授权素材。

Record the OS, execution provider, negotiated input size and FPS, driver and receiver versions. Use fictional or authorized material.

| 场景 / Scenario | 预期结果 / Expected result |
| --- | --- |
| 首次启动 / First launch | 将源码解压到新的可写目录，先取消一次，确认未安装。再次启动，确认后进入主窗口。Test cancellation in a clean folder, then confirm setup and wait for the main window. |
| 重复启动 / Relaunch | 关闭后再次双击，确认不重复安装依赖。Reopen the app and check that setup skips completed downloads. |
| 中文和英文 / Chinese and English | 启动时指定 `-l zh`、`-l en`，分别检查主窗口、预览、映射和提示。Check both languages in all windows and tooltips. |
| 图片 / Images | 载入示例，对照预览并导出。开启映射后再导出一次。Compare and export the samples with mapping off and on. |
| 视频 / Video | 选择带音轨的视频，用 ffprobe 核对时长、帧率和音频。Verify duration, FPS and audio with ffprobe. |
| 直播 / Live | 检查单脸、多人脸映射、切换源图、增强开关与摄像头断开。Check tracking, mapping, source changes, enhancement and camera loss. |
| Windows + OBS | 在幻颜中启用虚拟输出，OBS 添加视频采集设备。检查颜色、分辨率、帧率和延迟。Verify colors, dimensions, FPS and latency in an OBS video capture source. |
| 腾讯会议、钉钉 / Tencent Meeting, DingTalk | 在各应用的本地设备预览中选择输出设备，无需入会。Check each application's local camera preview without joining a meeting. |
| 开关与释放 / Toggle and release | 关输出保留预览，再开输出。关闭直播后其他程序能重新占用设备。Toggle without losing preview, then close Live and confirm another writer can acquire the device. |
| 驱动不可用 / Missing driver | 只提示一次，开关复位，本地预览正常。Expect one warning, a reset switch and continued preview. |
| 内容检查 / Screening | 用无害的模拟返回值验证拦截和模型异常，不收集敏感样本。Use simulated positive and error responses. Verify neither reaches the output. |
