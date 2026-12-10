"""Data types shared between the library and the application.

Author: Claude (plumbing only, no image processing here).
"""

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

# Size of the arena in millimetres of the real Eurobot table, x along the long side.
# Every length in the project is in real-table mm, even when testing on the 9.5 % model.
TABLE_MM = (3000.0, 2000.0)


@dataclass
class Param:
    """A tunable setting; the application builds one editor per Param."""

    name: str
    default: int | float | str
    min: float = 0
    max: float = 10_000
    step: float = 1
    choices: list[str] | None = None  # if set, the setting is picked from a list


@dataclass
class Result:
    """Everything the application needs to display one processed frame."""

    # Corners (4, 2) in image pixels of each detected floor marker, by ArUco ID.
    markers: dict[int, np.ndarray] = field(default_factory=dict)
    # Occupancy grid (rows, cols), True = occupied. None if the arena was not located.
    grid: np.ndarray | None = None
    # Size of one grid cell in mm (cell (i, j) starts at x = j * cell_mm, y = i * cell_mm).
    cell_mm: float = 0
    # Maps (N, 2) points in table mm to (N, 2) points in image pixels. None if not located.
    to_image: Callable[[np.ndarray], np.ndarray] | None = None
    # Intermediate images of the pipeline, shown in the application's debug view.
    debug: dict[str, np.ndarray] = field(default_factory=dict)
