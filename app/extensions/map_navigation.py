from PyQt5.QtCore import QPoint, Qt
from PyQt5.QtGui import QWheelEvent
from PyQt5.QtWidgets import QGraphicsView


class MapNavigationMixin:
    """Scroll maps normally, horizontally with Shift, and zoom only with Alt."""

    def wheelEvent(self, event):
        if event.modifiers() & Qt.AltModifier:
            # On Windows Qt reports Alt+vertical-wheel on the horizontal axis.
            angle = event.angleDelta()
            delta = angle.y() or angle.x()
            if delta > 0:
                self.zoom_in()
            elif delta < 0:
                self.zoom_out()
            event.accept()
        elif event.modifiers() & Qt.ShiftModifier:
            pixels, angle = event.pixelDelta(), event.angleDelta()
            horizontal = QWheelEvent(
                event.posF(), event.globalPosF(),
                QPoint(pixels.y() or pixels.x(), 0),
                QPoint(angle.y() or angle.x(), 0),
                event.buttons(), event.modifiers() & ~Qt.ShiftModifier,
                event.phase(), event.inverted(), event.source())
            QGraphicsView.wheelEvent(self, horizontal)
            event.setAccepted(horizontal.isAccepted())
        else:
            QGraphicsView.wheelEvent(self, event)
