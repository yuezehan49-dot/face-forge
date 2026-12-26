"""No physical input, virtual driver, model or network is required."""
import json
import os
import queue
import sys
import threading
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from modules import core, globals as settings, ui
from modules.gettext import language
from modules.virtual_camera import VirtualCamWriter


@pytest.fixture
def driver(monkeypatch):
    factory = Mock()
    factory.return_value.device = "Test Camera"
    monkeypatch.setitem(sys.modules, "pyvirtualcam", SimpleNamespace(Camera=factory))
    return factory


@pytest.mark.parametrize("w,h", [(4, 2), (3, 2), (4, 1), (3, 1)])
def test_native_rgb_and_even_padding(driver, w, h):
    writer = VirtualCamWriter(w, h, 29.97, "Test Camera")
    driver.assert_called_once_with(width=4, height=2, fps=29.97, device="Test Camera")
    frame = np.full((h, w, 3), [10, 20, 30], np.uint8)
    assert writer.available and writer.send(frame)
    expected = np.zeros((2, 4, 3), np.uint8)
    expected[:h, :w] = [30, 20, 10]
    rgb = driver.return_value.send.call_args.args[0]
    np.testing.assert_array_equal(rgb, expected)
    assert rgb.flags.c_contiguous and not np.shares_memory(frame, rgb)
    driver.return_value.sleep_until_next_frame.assert_not_called()
    writer.close()
    writer.close()
    driver.return_value.close.assert_called_once()
    assert not writer.available and not writer.send(frame)


def test_dependency_absent(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyvirtualcam", None)
    writer = VirtualCamWriter(16, 16, 30)
    assert not writer.available and "pyvirtualcam" in writer.unavailable_reason
    writer.close()


def test_driver_failure_and_language(driver):
    driver.side_effect = RuntimeError("taken")
    previous = language.current_language
    try:
        language.load_language("zh")
        writer = VirtualCamWriter(16, 16, 30)
        assert not writer.available and "驱动" in writer.unavailable_reason
    finally:
        language.load_language(previous)


def test_invalid_format_or_driver_disconnect(driver):
    assert not VirtualCamWriter(16, 16, float("nan")).available
    writer = VirtualCamWriter(16, 16, 30)
    assert not writer.send(np.zeros((16, 8, 3), np.uint8))
    driver.return_value.send.assert_not_called()
    assert not writer.available and writer.unavailable_reason
    writer = VirtualCamWriter(16, 16, 30)
    driver.return_value.send.side_effect = RuntimeError("disconnected")
    driver.return_value.close.side_effect = RuntimeError("closed")
    assert not writer.send(np.zeros((16, 16, 3), np.uint8))
    assert not writer.available and writer.unavailable_reason
    writer.close()
    assert driver.return_value.close.call_count == 2


@pytest.fixture
def studio(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ui, "get_available_cameras", lambda: ([0], ["Test"]))
    monkeypatch.setattr(ui, "_emit_status", Mock())
    cap = Mock(actual_width=8, actual_height=6, actual_fps=24.5)
    monkeypatch.setattr(ui, "VideoCapturer", lambda index: cap)
    # Drive the processed queue by hand, with no background readers.
    monkeypatch.setattr(ui._CaptureWorker, "start", lambda self: None)
    monkeypatch.setattr(ui._ProcessingWorker, "start", lambda self: None)
    with patch.dict(vars(settings), virtual_cam_enabled=False,
                    virtual_cam_device="Test Camera", virtual_cam_fps=None):
        main = ui.MainWindow(lambda: None, lambda: None)
        monkeypatch.setattr(ui, "_MAIN", main)
        try:
            yield main, cap
        finally:
            ui._close_live_windows()
            main.close()
            app.processEvents()


def test_toggle_uses_native_frame_then_releases_output(studio, driver):
    main, cap = studio
    ui._open_webcam_preview(0)
    window = ui._WEBCAM_PREVIEW
    frame = np.full((6, 8, 3), [3, 5, 7], np.uint8)
    window._processed_queue.put(frame)
    window._tick()
    driver.assert_not_called()
    main.sw_virtual_cam.click()
    driver.assert_called_once_with(width=8, height=6, fps=24.5, device="Test Camera")
    window._processed_queue.put(frame)
    window._tick()
    np.testing.assert_array_equal(driver.return_value.send.call_args.args[0], frame[:, :, ::-1])
    assert not window._image_label.pixmap().isNull()
    main.sw_virtual_cam.click()
    driver.return_value.close.assert_called_once()
    assert window.isVisible() and window._vcam is None
    main.sw_virtual_cam.click()
    window.close()
    assert driver.return_value.close.call_count == 2
    cap.release.assert_called_once()
    assert json.loads(open("switch_states.json").read())["virtual_cam_enabled"] is True


@pytest.mark.parametrize("failure", ["open", "write", "raise"])
def test_one_shot_failure_keeps_preview_and_clears_preference(studio, driver, failure):
    main, cap = studio
    main.sw_virtual_cam.click()
    if failure == "open":
        driver.side_effect = RuntimeError("unavailable")
    ui._open_webcam_preview(0)
    window = ui._WEBCAM_PREVIEW
    if failure == "write":
        driver.return_value.send.side_effect = RuntimeError("unplugged")
    elif failure == "raise":
        window._vcam.send = Mock(side_effect=RuntimeError("unexpected"))
    for _ in range(3):
        window._processed_queue.put(np.zeros((6, 8, 3), np.uint8))
        window._tick()
    assert window.isVisible() and not window._image_label.pixmap().isNull()
    assert not main.sw_virtual_cam.isChecked() and not settings.virtual_cam_enabled
    assert not json.loads(open("switch_states.json").read())["virtual_cam_enabled"]
    assert window._vcam is None
    assert ui._emit_status.call_count == (1 if failure == "open" else 2)
    driver.assert_called_once()
    cap.release.assert_not_called()


def test_flags_and_saved_state(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    config = tmp_path / "switch_states.json"
    config.write_text('{"virtual_cam_enabled": false, "nsfw_filter": false}')
    previous = language.current_language
    with patch.dict(vars(settings), fp_ui=settings.fp_ui.copy()), patch.object(core.signal, "signal"):
        try:
            monkeypatch.setattr(sys, "argv", [
                "run.py", "--virtual-cam", "--virtual-cam-device", "Test Camera", "-l", "en",
            ])
            core.parse_args()
            ui.load_switch_states()
            assert settings.virtual_cam_enabled and settings.virtual_cam_device == "Test Camera"
            assert language.current_language == "en" and not settings.headless
            ui.save_switch_states()
            settings.virtual_cam_enabled = False
            ui.load_switch_states()
            assert settings.virtual_cam_enabled
            assert "nsfw_filter" not in json.loads(config.read_text())
        finally:
            language.load_language(previous)


@pytest.mark.parametrize("mapped", [True, False])
@pytest.mark.parametrize("error", [None, RuntimeError("no model")])
def test_blocked_live_input_cannot_reach_processing_or_output(monkeypatch, mapped, error):
    checker = Mock(return_value=True, side_effect=error)
    monkeypatch.setitem(sys.modules, "modules.predicter", SimpleNamespace(
        predict_frame=checker, predict_video=None, predict_image=None,
    ))
    monkeypatch.setattr(settings, "map_faces", mapped)
    monkeypatch.setattr(settings, "color_correction", False)
    processor = Mock()
    monkeypatch.setattr(ui, "get_frame_processors_modules", lambda names: [processor])
    incoming, outgoing, stop = queue.Queue(), queue.Queue(), threading.Event()
    frame = np.full((4, 4, 3), [9, 22, 77], np.uint8)
    incoming.put(frame)
    worker = ui._ProcessingWorker(incoming, outgoing, stop, 24)
    worker.start()
    try:
        assert worker.wait(1500)
        assert stop.is_set() and outgoing.empty()
        checker.assert_called_once()
        np.testing.assert_array_equal(checker.call_args.args[0], frame[:, :, ::-1])
        assert not processor.method_calls
    finally:
        stop.set()
        worker.wait()


def test_real_pyvirtualcam_rgb_interface(monkeypatch):
    """Use the installed Python library with an in-memory native backend."""
    import pyvirtualcam.camera as api

    sink = Mock()
    sink.device.return_value = "Test Camera"
    backend = Mock(return_value=sink)
    monkeypatch.setattr(api, "BACKENDS", {"test": backend})
    writer = VirtualCamWriter(3, 1, 24.0)
    assert writer.available and writer.device == "Test Camera"
    try:
        assert writer.send(np.full((1, 3, 3), [11, 22, 33], dtype=np.uint8))
        flat = sink.send.call_args.args[0]
        assert flat.size == 2 * 4 * 3
        assert flat[:3].tolist() == [33, 22, 11]
    finally:
        writer.close()
    sink.close.assert_called_once()
