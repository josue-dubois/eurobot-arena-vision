"""Free-zone detector.

Author: Josué Dubois.
"""

import numpy as np

from .api import TABLE_MM, Param, Result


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

    def set_param(self, name: str, value: int | float | str) -> None:
        self.values[name] = value

    def set_reference(self, frame: np.ndarray) -> None:
        # TODO: warp the frame to a top view and store it.
        self.reference = frame.copy()

    def process(self, frame: np.ndarray) -> Result:
        # TODO: markers -> homography -> top view -> colour space -> difference
        #       -> threshold -> morphology -> contours -> grid
        cols = int(self.values["grid"].split("x")[0])
        return Result(cell_mm=TABLE_MM[0] / cols)
