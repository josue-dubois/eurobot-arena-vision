"""Drawing of the detection result on top of the camera frame.

Author: Claude. All geometry comes from Result.to_image (arena_vision).
"""

import cv2
import numpy as np

from arena_vision import TABLE_MM, Result

FREE, OCCUPIED = (0, 200, 0), (0, 0, 220)  # BGR
MARKER, BORDER, CELL_EDGE = (255, 255, 0), (0, 255, 255), (40, 40, 40)


def draw_overlay(frame: np.ndarray, result: Result, alpha: float) -> np.ndarray:
    out = frame.copy()
    if result.to_image is not None and result.grid is not None:
        cells = cell_polygons(result)
        free = [poly for poly, occupied in zip(cells, result.grid.flat) if not occupied]
        taken = [poly for poly, occupied in zip(cells, result.grid.flat) if occupied]
        layer = frame.copy()
        cv2.fillPoly(layer, free, FREE)
        cv2.fillPoly(layer, taken, OCCUPIED)
        out = cv2.addWeighted(layer, alpha, out, 1 - alpha, 0)
        cv2.polylines(out, cells, True, CELL_EDGE, 1)
    if result.to_image is not None:
        w, h = TABLE_MM
        border = result.to_image(np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float64))
        cv2.polylines(out, [border.round().astype(np.int32)], True, BORDER, 2)
    for marker_id, corners in result.markers.items():
        corners = corners.round().astype(np.int32)
        cv2.polylines(out, [corners], True, MARKER, 2)
        cv2.putText(out, str(marker_id), tuple(corners[0]), cv2.FONT_HERSHEY_SIMPLEX, 0.8, MARKER, 2)
    return out


def cell_polygons(result: Result) -> list[np.ndarray]:
    """Image-space polygon of each grid cell, in row-major order (same order as grid.flat)."""
    rows, cols = result.grid.shape
    w, h = TABLE_MM
    xs = np.minimum(np.arange(cols + 1) * result.cell_mm, w)  # last cell may be partial
    ys = np.minimum(np.arange(rows + 1) * result.cell_mm, h)
    corners_mm = np.stack(np.meshgrid(xs, ys), axis=-1).reshape(-1, 2).astype(np.float64)
    corners = result.to_image(corners_mm).reshape(rows + 1, cols + 1, 2).round().astype(np.int32)
    return [
        np.array([corners[i, j], corners[i, j + 1], corners[i + 1, j + 1], corners[i + 1, j]])
        for i in range(rows)
        for j in range(cols)
    ]


def as_bgr(image: np.ndarray) -> np.ndarray:
    """Make any debug image (bool mask, float map, grey or colour) displayable."""
    if image.dtype != np.uint8:
        image = cv2.normalize(image.astype(np.float32), None, 0, 255, cv2.NORM_MINMAX, cv2.CV_8U)
    return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR) if image.ndim == 2 else image
