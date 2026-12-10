"""Main window: source selection, live view with overlay, settings.

Author: Claude.
"""

import time
import traceback
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QMainWindow, QPushButton, QSizePolicy, QSlider, QSpinBox, QVBoxLayout, QWidget,
)

import arena_vision as av

from .overlay import as_bgr, draw_overlay
from .sources import Source, list_cameras

CAMERA_VIEW = "camera + overlay"
CAPTURES_DIR = Path("captures")


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("arena-vision")
        self.detector = av.Detector()
        self.source: Source | None = None
        self.frame: np.ndarray | None = None
        self.shown: np.ndarray | None = None  # last displayed image, for snapshots
        self.files: list[str] = []
        self.last_error = ""
        self.last_tick = time.perf_counter()

        self.view = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.view.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.view.setMinimumSize(640, 360)

        self.sources = QComboBox()
        self.sources.activated.connect(self.select_source)
        refresh = QPushButton("Refresh", clicked=self.refresh_sources)
        open_file = QPushButton("Open file…", clicked=self.open_file)
        reference = QPushButton("Take reference photo", clicked=self.take_reference)
        snapshot = QPushButton("Save snapshot", clicked=self.save_snapshot)
        self.views = QComboBox()
        self.views.addItem(CAMERA_VIEW)
        # Settings and reference photo are saved on every change and restored at startup
        # (~/.config/arena-vision/).
        self.settings = QSettings("arena-vision", "arena-app")
        self.reference_file = Path(self.settings.fileName()).with_name("reference.png")
        self.reference_file.parent.mkdir(parents=True, exist_ok=True)
        opacity = self.settings.value("app/overlay_opacity", 40, type=int)
        self.alpha = QSlider(Qt.Orientation.Horizontal, minimum=0, maximum=100, value=opacity)
        self.alpha.valueChanged.connect(lambda value: self.settings.setValue("app/overlay_opacity", value))

        settings = QFormLayout()
        settings.addRow("view", self.views)
        settings.addRow("overlay opacity", self.alpha)
        for param in self.detector.params:
            settings.addRow(param.name, self.make_editor(param))

        source_row = QHBoxLayout()
        source_row.addWidget(self.sources, 1)
        source_row.addWidget(refresh)
        panel = QVBoxLayout()
        panel.addLayout(source_row)
        panel.addWidget(open_file)
        panel.addWidget(reference)
        panel.addWidget(snapshot)
        panel.addLayout(settings)
        panel.addStretch()
        side = QWidget()
        side.setLayout(panel)
        side.setFixedWidth(340)

        root = QHBoxLayout()
        root.addWidget(self.view, 1)
        root.addWidget(side)
        central = QWidget()
        central.setLayout(root)
        self.setCentralWidget(central)
        self.info = QLabel()
        self.statusBar().addPermanentWidget(self.info)

        self.refresh_sources()
        self.load_reference()
        self.timer = QTimer(timeout=self.tick)
        self.timer.start(30)

    # --- settings -------------------------------------------------------

    def make_editor(self, param: av.Param) -> QWidget:
        """One editor per library setting: list, integer or decimal box."""
        def update(value):
            self.detector.set_param(param.name, value)

            self.settings.setValue(f"detector/{param.name}", value)

        saved = self.settings.value(f"detector/{param.name}", param.default, type=type(param.default))
        if param.choices:
            editor = QComboBox()
            editor.addItems(param.choices)
            editor.setCurrentText(str(saved))  # ignored if no longer a valid choice
            editor.currentTextChanged.connect(update)
            value = editor.currentText()
        else:
            number = int if isinstance(param.default, int) else float
            editor = QSpinBox() if number is int else QDoubleSpinBox()
            editor.setRange(number(param.min), number(param.max))
            editor.setSingleStep(number(param.step))
            editor.setValue(saved)  # clamped to the range if the range changed
            editor.valueChanged.connect(update)
            value = editor.value()
        self.detector.set_param(param.name, value)
        return editor

    # --- sources --------------------------------------------------------

    def refresh_sources(self) -> None:
        self.sources.clear()
        self.sources.addItem("- select a source -", None)
        for label, index in list_cameras():
            self.sources.addItem(label, index)
        for path in self.files:
            self.sources.addItem(Path(path).name, path)
        self.select_source()

    def open_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Open image or video", "", "Images and videos (*.png *.jpg *.jpeg *.mp4 *.mkv *.avi *.webm)"
        )
        if path:
            self.files.append(path)
            self.sources.addItem(Path(path).name, path)
            self.sources.setCurrentIndex(self.sources.count() - 1)
            self.select_source()

    def select_source(self) -> None:
        if self.source is not None:
            self.source.release()
        target = self.sources.currentData()
        self.source = None if target is None else Source(target)
        self.frame = None

    # --- actions --------------------------------------------------------

    def take_reference(self) -> None:
        if self.frame is None:
            self.statusBar().showMessage("No frame to use as reference", 3000)
        elif self.set_reference(self.frame):
            cv2.imwrite(str(self.reference_file), self.frame)
            self.statusBar().showMessage("Reference photo taken", 3000)

    def load_reference(self) -> None:
        """Restore the reference photo taken in a previous session, if any."""
        if self.reference_file.exists() and self.set_reference(cv2.imread(str(self.reference_file))):
            self.statusBar().showMessage(f"Reference photo restored from {self.reference_file}", 5000)

    def set_reference(self, frame: np.ndarray) -> bool:
        try:
            self.detector.set_reference(frame)
            return True
        except Exception as error:
            traceback.print_exc()
            self.statusBar().showMessage(f"set_reference failed: {error!r}", 5000)
            return False

    def save_snapshot(self) -> None:
        if self.frame is None:
            return
        CAPTURES_DIR.mkdir(exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        cv2.imwrite(str(CAPTURES_DIR / f"{stamp}-frame.png"), self.frame)
        cv2.imwrite(str(CAPTURES_DIR / f"{stamp}-view.png"), self.shown)
        self.statusBar().showMessage(f"Saved {CAPTURES_DIR}/{stamp}-*.png", 3000)

    # --- main loop ------------------------------------------------------

    def tick(self) -> None:
        frame = self.source.read() if self.source is not None else None
        if frame is None:
            return
        self.frame = frame
        try:
            result, error = self.detector.process(frame), ""
        except Exception as exc:  # keep the app alive while the library is being developed
            result, error = None, f"process failed: {exc!r}"
            if error != self.last_error:
                traceback.print_exc()
        self.last_error = error

        if result is not None:
            self.update_views(list(result.debug))
        view = self.views.currentText()
        if result is not None and view in result.debug:
            self.shown = as_bgr(result.debug[view])
        elif result is not None:
            self.shown = draw_overlay(frame, result, self.alpha.value() / 100)
        else:
            self.shown = frame
        self.show_image(self.shown)

        now = time.perf_counter()
        fps, self.last_tick = 1 / max(now - self.last_tick, 1e-6), now
        self.info.setText(error or self.describe(result) + f"  |  {fps:4.1f} fps")

    def update_views(self, debug_names: list[str]) -> None:
        names = [CAMERA_VIEW, *debug_names]
        if names != [self.views.itemText(i) for i in range(self.views.count())]:
            current = self.views.currentText()
            self.views.blockSignals(True)
            self.views.clear()
            self.views.addItems(names)
            self.views.setCurrentText(current if current in names else CAMERA_VIEW)
            self.views.blockSignals(False)

    @staticmethod
    def describe(result: av.Result) -> str:
        markers = "markers " + (",".join(map(str, sorted(result.markers))) or "none")
        if result.grid is None:
            return markers + "  |  arena not located"
        return markers + f"  |  {result.grid.mean():.0%} occupied"

    def show_image(self, image: np.ndarray) -> None:
        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        qimage = QImage(rgb.data, w, h, rgb.strides[0], QImage.Format.Format_RGB888)
        pixmap = QPixmap.fromImage(qimage).scaled(
            self.view.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
        self.view.setPixmap(pixmap)

    def closeEvent(self, event) -> None:
        if self.source is not None:
            self.source.release()
        super().closeEvent(event)
