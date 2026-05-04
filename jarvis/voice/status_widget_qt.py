"""Status widget for JARVIS voice daemon using PyQt6.

Shows a small always-on-top circular orb with smooth transparency and animations.
"""
from __future__ import annotations

import sys
import math
import logging
from enum import Enum
from typing import Optional

logger = logging.getLogger(__name__)

try:
    from PyQt6.QtWidgets import QApplication, QWidget
    from PyQt6.QtCore import Qt, QTimer, QPropertyAnimation, QRect, pyqtProperty, QPoint
    from PyQt6.QtGui import QPainter, QColor, QRadialGradient, QPen, QBrush, QPainterPath
    _PYQT_AVAILABLE = True
except ImportError:
    _PYQT_AVAILABLE = False
    logger.error("PyQt6 required: pip install PyQt6")


class DaemonStatus(Enum):
    """Daemon status states."""
    LISTENING = ("", "#2ecc71")  # Green
    WAKE_DETECTED = ("", "#3498db")  # Blue
    PROCESSING = ("", "#f39c12")  # Orange
    SPEAKING = ("", "#9b59b6")  # Purple
    ERROR = ("", "#e74c3c")  # Red
    IDLE = ("", "#95a5a6")  # Gray


class CircularOrbWidget(QWidget):
    """Circular orb widget with transparency and animations."""

    def __init__(self, title: str = "JARVIS Voice", size: int = 60):
        super().__init__()

        if not _PYQT_AVAILABLE:
            raise ImportError("PyQt6 required: pip install PyQt6")

        self.size = size
        self.title = title
        self._current_color = QColor("#2ecc71")  # Green (LISTENING)
        self._wave_offset = 0.0
        self._animating = False

        # Window setup
        self.setWindowTitle(title)
        self.setFixedSize(size, size)

        # Make window frameless, transparent, always on top
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool |
            Qt.WindowType.WindowTransparentForInput  # Allow clicks to pass through edges
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.setStyleSheet("background: transparent; border: none;")
        # Position: bottom-right corner
        screen = QApplication.primaryScreen().geometry()
        x = screen.width() - size - 30
        y = screen.height() - size - 120
        self.move(x, y)

        # Animation timer
        self._animation_timer = QTimer(self)
        self._animation_timer.timeout.connect(self._animate_wave)

        # For dragging
        self._drag_pos = None



        logger.info("CircularOrbWidget initialized: size=%d", size)

    def _apply_circular_mask(self):
        """Apply circular mask to remove square border."""
        from PyQt6.QtGui import QRegion, QBitmap, QPainter, QPainterPath
        from PyQt6.QtCore import QRectF

        # Create a circular path
        path = QPainterPath()
        path.addEllipse(QRectF(0, 0, self.size, self.size))

        # Create bitmap mask
        bitmap = QBitmap(self.size, self.size)
        bitmap.fill(Qt.GlobalColor.color0)  # Transparent

        painter = QPainter(bitmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(Qt.GlobalColor.color1)  # Opaque
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(path)
        painter.end()

        self.setMask(bitmap)

    @pyqtProperty(float)
    def waveOffset(self):
        return self._wave_offset

    @waveOffset.setter
    def waveOffset(self, value):
        self._wave_offset = value
        self.update()

    def paintEvent(self, event):
        """Paint the circular orb."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        # Clear background to fully transparent
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
        painter.fillRect(self.rect(), Qt.GlobalColor.transparent)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)

        center_x = self.size / 2
        center_y = self.size / 2
        base_radius = self.size / 2.5  # Slightly smaller for better fit

        # Draw outer glow (soft ambient light)
        for i in range(15, 0, -1):
            glow_radius = base_radius + (i * 2)
            alpha = int((15 - i) / 30.0 * 255)

            gradient = QRadialGradient(center_x, center_y, glow_radius)
            color = QColor(self._current_color)
            color.setAlpha(alpha)
            gradient.setColorAt(0, color)
            color.setAlpha(0)
            gradient.setColorAt(1, color)

            painter.setBrush(QBrush(gradient))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(
                int(center_x - glow_radius),
                int(center_y - glow_radius),
                int(glow_radius * 2),
                int(glow_radius * 2)
            )

        # Draw wave rings (when animating)
        if self._animating:
            for i in range(3):
                wave_radius = base_radius + 15 + (i * 8) + (self._wave_offset * 4)
                alpha = max(0, int((0.5 - (i * 0.12) - (self._wave_offset * 0.04)) * 255))

                if alpha > 0:
                    color = QColor(self._current_color)
                    color.setAlpha(alpha)
                    pen = QPen(color)
                    pen.setWidth(2)
                    painter.setPen(pen)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawEllipse(
                        int(center_x - wave_radius),
                        int(center_y - wave_radius),
                        int(wave_radius * 2),
                        int(wave_radius * 2)
                    )

        # Draw main sphere with radial gradient (3D effect)
        gradient = QRadialGradient(
            center_x - base_radius * 0.2,  # Light from top-left
            center_y - base_radius * 0.3,
            base_radius * 1.8
        )

        # Core color (bright)
        bright_color = QColor(self._current_color).lighter(150)
        gradient.setColorAt(0, bright_color)

        # Mid color
        gradient.setColorAt(0.4, self._current_color)

        # Edge color (darker for 3D depth)
        dark_color = QColor(self._current_color).darker(140)
        gradient.setColorAt(1, dark_color)

        painter.setBrush(QBrush(gradient))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(
            int(center_x - base_radius),
            int(center_y - base_radius),
            int(base_radius * 2),
            int(base_radius * 2)
        )

        # Specular highlight (bright spot)
        highlight_gradient = QRadialGradient(
            center_x - base_radius * 0.25,
            center_y - base_radius * 0.35,
            base_radius * 0.4
        )

        white = QColor(255, 255, 255, 180)
        transparent = QColor(255, 255, 255, 0)
        highlight_gradient.setColorAt(0, white)
        highlight_gradient.setColorAt(1, transparent)

        painter.setBrush(QBrush(highlight_gradient))
        painter.drawEllipse(
            int(center_x - base_radius * 0.25 - base_radius * 0.4),
            int(center_y - base_radius * 0.35 - base_radius * 0.4),
            int(base_radius * 0.8),
            int(base_radius * 0.8)
        )

    def _animate_wave(self):
        """Animate wave effect."""
        self._wave_offset = (self._wave_offset + 0.2) % 10
        self.update()

    def start_animation(self):
        """Start wave animation."""
        if not self._animating:
            self._animating = True
            self._wave_offset = 0
            self._animation_timer.start(50)  # 20 FPS

    def stop_animation(self):
        """Stop wave animation."""
        self._animating = False
        self._animation_timer.stop()
        self.update()

    def set_status(self, status: DaemonStatus):
        """Update status color and animation."""
        _, color_hex = status.value
        self._current_color = QColor(color_hex)

        # Animate for SPEAKING, PROCESSING, WAKE_DETECTED
        if status in (DaemonStatus.SPEAKING, DaemonStatus.PROCESSING, DaemonStatus.WAKE_DETECTED):
            self.start_animation()
        else:
            self.stop_animation()

        self.update()

    def set_custom(self, text: str, color: str = "#3498db"):
        """Set custom status color."""
        self._current_color = QColor(color)
        self.update()

    def mousePressEvent(self, event):
        """Start dragging."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        """Handle dragging."""
        if event.buttons() == Qt.MouseButton.LeftButton and self._drag_pos:
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        """End dragging."""
        self._drag_pos = None

    def mouseDoubleClickEvent(self, event):
        """Hide on double-click (don't destroy)."""
        if event.button() == Qt.MouseButton.LeftButton:
            self.hide()


class StatusWidgetQt:
    """Qt-based status widget manager (compatible with tkinter version API)."""

    def __init__(self, title: str = "JARVIS Voice"):
        self.title = title
        self.widget: Optional[CircularOrbWidget] = None
        self._app: Optional[QApplication] = None

    def start(self):
        """Start widget (creates QApplication if needed)."""
        if self.widget is not None:
            return

        # Create QApplication if it doesn't exist
        if not QApplication.instance():
            self._app = QApplication(sys.argv)

        self.widget = CircularOrbWidget(self.title)
        self.widget.show()

        logger.info("StatusWidgetQt started")

    def set_status(self, status: DaemonStatus):
        """Update status."""
        if self.widget:
            self.widget.set_status(status)

    def set_custom(self, text: str, color: str = "#3498db"):
        """Set custom status."""
        if self.widget:
            self.widget.set_custom(text, color)

    def show(self):
        """Show widget."""
        if self.widget:
            self.widget.show()
            self.widget.raise_()
            self.widget.activateWindow()

    def stop(self):
        """Stop widget."""
        if self.widget:
            self.widget.hide()

    @staticmethod
    def is_available() -> bool:
        """Check if PyQt6 is available."""
        return _PYQT_AVAILABLE


if __name__ == "__main__":
    """Test widget."""
    import time

    logging.basicConfig(level=logging.INFO)

    app = QApplication(sys.argv)

    widget = CircularOrbWidget()
    widget.show()

    # Test status changes
    QTimer.singleShot(2000, lambda: widget.set_status(DaemonStatus.WAKE_DETECTED))
    QTimer.singleShot(4000, lambda: widget.set_status(DaemonStatus.PROCESSING))
    QTimer.singleShot(6000, lambda: widget.set_status(DaemonStatus.SPEAKING))
    QTimer.singleShot(8000, lambda: widget.set_status(DaemonStatus.LISTENING))

    sys.exit(app.exec())
