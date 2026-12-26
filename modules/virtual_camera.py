"""A single virtual output owned by the live preview's Qt thread."""

import logging
import math

import cv2
import numpy as np

from modules.gettext import _

log = logging.getLogger("FGC.VIRTUAL-CAM")


class VirtualCamWriter:
    def __init__(self, width: int, height: int, fps: float, device: str | None = None):
        self._camera = None
        self._reason = ""
        self.device = device or ""
        if width <= 0 or height <= 0 or not math.isfinite(fps) or fps <= 0:
            self._reason = _("Camera reported an invalid resolution or frame rate.")
            return
        self._shape = (height, width, 3)
        self._right = width % 2
        self._bottom = height % 2
        try:
            import pyvirtualcam
        except Exception as exc:
            log.warning("Cannot import pyvirtualcam: %s", exc)
            self._reason = _("Install pyvirtualcam and restart FaceForge.")
            return
        try:
            # pyvirtualcam's default input format is RGB.
            self._camera = pyvirtualcam.Camera(
                width=width + self._right, height=height + self._bottom,
                fps=fps, device=device,
            )
            self.device = getattr(self._camera, "device", self.device)
        except Exception as exc:
            log.warning("Cannot open output: %s", exc)
            self._reason = _("Device busy or driver missing. Check the virtual camera setup.")
            self.close()

    @property
    def available(self) -> bool:
        return self._camera is not None

    @property
    def unavailable_reason(self) -> str:
        return self._reason

    def send(self, bgr_frame: np.ndarray) -> bool:
        if self._camera is None:
            return False
        try:
            if bgr_frame.shape != self._shape or bgr_frame.dtype != np.uint8:
                self._reason = _("The camera frame format changed. Restart Live.")
                self.close()
                return False
            rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
            if self._right or self._bottom:
                # An odd dimension needs exactly one extra pixel. Put the
                # indivisible remainder on the bottom/right, never stretch.
                rgb = cv2.copyMakeBorder(
                    rgb, 0, self._bottom, 0, self._right, cv2.BORDER_CONSTANT
                )
            self._camera.send(rgb)
            return True
        except Exception as exc:
            log.warning("Cannot write frame: %s", exc)
            self._reason = _("Could not send frames. Check the virtual camera driver.")
            self.close()
            return False

    def close(self) -> None:
        camera, self._camera = self._camera, None
        if camera is not None:
            try:
                camera.close()
            except Exception as exc:
                log.warning("Cannot close output: %s", exc)
