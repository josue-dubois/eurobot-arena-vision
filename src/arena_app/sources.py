"""Video sources: V4L2 cameras (Linux) and image / video files.

Author: Claude.
"""

from pathlib import Path

import cv2
import numpy as np


def list_cameras() -> list[tuple[str, int]]:
    """Return (label, index) for each V4L2 capture device, e.g. ("/dev/video0 - scrcam", 0)."""
    cameras = []
    for dev in Path("/sys/class/video4linux").glob("video*"):
        if (dev / "index").read_text().strip() != "0":  # skip metadata nodes
            continue
        index = int(dev.name.removeprefix("video"))
        cameras.append((f"/dev/video{index} - {(dev / 'name').read_text().strip()}", index))
    return sorted(cameras, key=lambda camera: camera[1])


class Source:
    """A camera index, an image file (repeated forever) or a video file (looped)."""

    def __init__(self, target: int | str) -> None:
        self.target = target
        self.image = None
        self.capture = None
        if isinstance(target, str) and cv2.haveImageReader(target):
            self.image = cv2.imread(target)
        elif isinstance(target, int):
            self.capture = cv2.VideoCapture(target, cv2.CAP_V4L2)
            self.capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # always get the latest frame
        else:
            self.capture = cv2.VideoCapture(target)

    def read(self) -> np.ndarray | None:
        if self.image is not None:
            return self.image.copy()
        ok, frame = self.capture.read()
        if not ok and isinstance(self.target, str):  # end of video file: loop
            self.capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = self.capture.read()
        return frame if ok else None

    def release(self) -> None:
        if self.capture is not None:
            self.capture.release()
