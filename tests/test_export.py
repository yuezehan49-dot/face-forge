"""Screening and failed stages must not publish an unprocessed image."""
import os
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from modules import core, globals as settings


@pytest.mark.parametrize("case", ["blocked", "failed", "original", "success"])
def test_image_output_is_only_replaced_on_success(tmp_path, monkeypatch, case):
    source = tmp_path / "源图.png"
    target = tmp_path / "目标.png"
    output = target if case == "original" else tmp_path / "导出.png"
    source.write_bytes(b"source")
    target.write_bytes(b"original")
    if case != "original":
        output.write_bytes(b"existing")
    processor = Mock(NAME="FGC.TEST")
    if case == "success":
        processor.process_image.side_effect = lambda src, inp, out: Path(out).write_bytes(b"result")
    monkeypatch.setattr(core, "get_frame_processors_modules", lambda names: [processor])
    checker = Mock(return_value=case == "blocked")
    monkeypatch.setattr(core.ui, "check_and_ignore_nsfw", checker)
    with patch.dict(vars(settings), source_path=str(source), target_path=str(target),
                    output_path=str(output), headless=True):
        core.start()
    if case != "original":
        checker.assert_called_once_with(str(target), core.destroy)
    if case in ("blocked", "original"):
        processor.process_image.assert_not_called()
    if case == "success":
        assert output.read_bytes() == b"result"
    elif case != "original":
        assert output.read_bytes() == b"existing"
    assert source.read_bytes() == b"source" and target.read_bytes() == b"original"
    assert set(tmp_path.iterdir()) == {source, target, output}


def test_frame_extraction_preserves_each_input_frame(monkeypatch):
    from modules import utilities

    ffmpeg = Mock(return_value=True)
    monkeypatch.setattr(utilities, "run_ffmpeg", ffmpeg)
    assert utilities.extract_frames("test.mp4")
    args = ffmpeg.call_args.args[0]
    assert args[args.index("-fps_mode") + 1] == "passthrough"
    assert "-vsync" not in args
    assert args[-1].endswith("%04d.png")


@pytest.mark.parametrize("mode", ["copy", "transcode", "failure"])
def test_audio_merge_protects_destination(tmp_path, monkeypatch, mode):
    from modules import utilities

    output = tmp_path / "成片.mp4"
    output.write_bytes(b"existing")
    attempts = []

    def encode(args):
        assert output.read_bytes() == b"existing"
        assert "1:a:0?" in args  # The source can be silent.
        assert args[args.index("-c:v") + 1] == "copy"
        copy = "-c:a" in args and args[args.index("-c:a") + 1] == "copy"
        attempts.append(copy)
        success = mode == "copy" or (mode == "transcode" and not copy)
        Path(args[-1]).write_bytes(b"merged" if success else b"partial")
        return success

    monkeypatch.setattr(utilities, "run_ffmpeg", encode)
    assert utilities.restore_audio("素材.mkv", str(output)) == (mode != "failure")
    assert attempts == ([True] if mode == "copy" else [True, False])
    assert output.read_bytes() == (b"existing" if mode == "failure" else b"merged")
    assert list(tmp_path.iterdir()) == [output]
