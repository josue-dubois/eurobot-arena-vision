"""arena-vision: occupancy grid of the Eurobot 2027 arena from a single image."""

from .api import TABLE_MM, Param, Result
from .detector import Detector

__all__ = ["TABLE_MM", "Detector", "Param", "Result"]
