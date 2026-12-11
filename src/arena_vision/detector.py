"""Free-zone detector.

Author: Josué Dubois.
"""

import cv2
import numpy as np

from .api import TABLE_MM, Param, Result

ARUCO_DICT = cv2.aruco.DICT_4X4_50
MARKER_SIZE_MM = 100.0
MARKER_CENTERS_MM = {20: (600, 600), 21: (2400, 600), 22: (600, 1400), 23: (2400, 1400)}
CORNER_OFFSETS = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * MARKER_SIZE_MM / 2
MARKER_CORNERS_MM = {i: np.array(c, np.float64) + CORNER_OFFSETS for i, c in MARKER_CENTERS_MM.items()}

TOP_PX_PER_MM = 0.2
TOP_SIZE = (round(TABLE_MM[0] * TOP_PX_PER_MM), round(TABLE_MM[1] * TOP_PX_PER_MM))

class Detector:
    def __init__(self) -> None:
        self.params = [
            Param("grid", "60x40", choices=["12x8", "15x10", "24x16", "30x20", "60x40", "120x80"]),
            Param("occupied_pct", 30, min=0, max=100),
            Param("color_space", "lab", choices=["gray", "bgr", "hsv", "lab", "lab_ab"]),
            Param("blur", 5, min=1, max=31, step=2),
            Param("threshold", 30, min=0, max=255),
            Param("morph_kernel", 3, min=1, max=21, step=2),
            Param("morph_iterations", 1, min=0, max=10),
            Param("min_area_mm2", 2000, min=0, max=100_000, step=500),
        ]
        self.values = {p.name: p.default for p in self.params}
        self.reference: np.ndarray | None = None
        self.aruco = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(ARUCO_DICT))

    def set_param(self, name: str, value: int | float | str) -> None:
        self.values[name] = value

    def set_reference(self, frame: np.ndarray) -> None:
        markers = self.find_markers(frame)
        mm_to_image = self.find_homography(markers)
        if mm_to_image is None:
            raise ValueError("arena not located: at least 2 floor markers (20-23) are needed")
        self.reference = self.top_view(frame, mm_to_image)

    def process(self, frame: np.ndarray) -> Result:
        cols, rows = (int(n) for n in self.values["grid"].split("x"))
        result = Result(cell_mm=TABLE_MM[0] / cols)
        result.markers = self.find_markers(frame)

        mm_to_image = self.find_homography(result.markers)
        if mm_to_image is None:
            return result
        result.to_image = lambda points: cv2.perspectiveTransform(
            np.asarray(points, np.float64).reshape(-1, 1, 2), mm_to_image
        ).reshape(-1, 2)

        top = self.top_view(frame, mm_to_image)
        result.debug["top view"] = top
        if self.reference is None:
            result.grid = np.zeros((rows, cols), bool)
            return result

        mask = self.occupancy_mask(top, self.reference, result.debug)
        fraction = cv2.resize(mask.astype(np.float32), (cols, rows), interpolation=cv2.INTER_AREA)
        result.grid = fraction > self.values["occupied_pct"] / 100
        return result

    def find_markers(self, frame: np.ndarray) -> dict[int, np.ndarray]:
        """Detect the floor markers, ignoring every other ArUco ID."""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        corners, ids, _ = self.aruco.detectMarkers(gray)
        if ids is None:
            return {}
        return {int(i): c.reshape(4, 2) for i, c in zip(ids.ravel(), corners) if i in MARKER_CENTERS_MM}

    @staticmethod
    def find_homography(markers: dict[int, np.ndarray]) -> np.ndarray | None:
        """Homography from table mm to image pixels, from all corners of the visible markers."""
        if len(markers) < 2:
            return None
        src = np.concatenate([MARKER_CORNERS_MM[i] for i in markers])
        dst = np.concatenate(list(markers.values())).astype(np.float64)
        homography, _ = cv2.findHomography(src, dst)
        return homography

    @staticmethod
    def top_view(frame: np.ndarray, mm_to_image: np.ndarray) -> np.ndarray:
        """Warp the frame to a top view of the arena, TOP_PX_PER_MM pixels per mm."""
        top_to_mm = np.diag([1 / TOP_PX_PER_MM, 1 / TOP_PX_PER_MM, 1])
        image_to_top = np.linalg.inv(mm_to_image @ top_to_mm)
        return cv2.warpPerspective(frame, image_to_top, TOP_SIZE)

    def convert(self, image: np.ndarray) -> np.ndarray:
        """Blur then convert a BGR image to the selected colour space, as float channels."""
        k = int(self.values["blur"]) | 1
        image = cv2.GaussianBlur(image, (k, k), 0)
        space = self.values["color_space"]
        if space == "gray":
            out = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)[:, :, None]
        elif space == "hsv":
            out = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        elif space == "lab":
            out = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        elif space == "lab_ab":
            out = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)[:, :, 1:]
        else:
            out = image
        return out.astype(np.float32)

    def occupancy_mask(self, top: np.ndarray, reference: np.ndarray, debug: dict) -> np.ndarray:
        """Binary mask (top view) of what differs from the reference photo."""
        current, empty = self.convert(top), self.convert(reference)
        if self.values["color_space"] == "hsv":
            hue = np.abs(current[:, :, 0] - empty[:, :, 0])
            current[:, :, 0], empty[:, :, 0] = np.minimum(hue, 180 - hue), 0
        difference = np.linalg.norm(current - empty, axis=2)
        difference = np.clip(difference, 0, 255).astype(np.uint8)
        debug["difference"] = difference

        _, mask = cv2.threshold(difference, self.values["threshold"], 255, cv2.THRESH_BINARY)
        debug["threshold"] = mask

        k = int(self.values["morph_kernel"]) | 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        iterations = int(self.values["morph_iterations"])
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=iterations)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=iterations)
        debug["morphology"] = mask

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        min_area_px = self.values["min_area_mm2"] * TOP_PX_PER_MM**2
        objects = [c for c in contours if cv2.contourArea(c) >= min_area_px]
        filled = np.zeros_like(mask)
        cv2.drawContours(filled, objects, -1, 255, cv2.FILLED)
        outlined = top.copy()
        cv2.drawContours(outlined, objects, -1, (0, 0, 255), 2)
        debug["contours"] = outlined
        return filled > 0
