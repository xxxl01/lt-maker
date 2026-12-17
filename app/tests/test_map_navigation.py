import unittest

from app.tests import qt_headless  # noqa: F401 -- before QApplication
from PyQt5.QtCore import QPoint, QPointF, Qt
from PyQt5.QtGui import QWheelEvent
from PyQt5.QtWidgets import QApplication, QGraphicsView

from app.extensions.map_navigation import MapNavigationMixin


class NavigableMap(MapNavigationMixin, QGraphicsView):
    def __init__(self):
        super().__init__()
        self.screen_scale = 1
        self.setSceneRect(0, 0, 4000, 4000)
        self.resize(300, 300)

    def zoom_in(self):
        self.screen_scale += 1
        self.scale(2, 2)

    def zoom_out(self):
        self.screen_scale -= 1
        self.scale(.5, .5)


class MapNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.view = NavigableMap()
        self.addCleanup(self.view.deleteLater)
        self.view.show()
        self.app.processEvents()
        self.view.horizontalScrollBar().setValue(1000)
        self.view.verticalScrollBar().setValue(1000)

    def wheel(self, modifiers=Qt.NoModifier, delta=120, horizontal=False):
        event = QWheelEvent(
            QPointF(100, 100), QPointF(100, 100), QPoint(),
            QPoint(delta, 0) if horizontal else QPoint(0, delta),
            Qt.NoButton, modifiers, Qt.NoScrollPhase, False)
        QApplication.sendEvent(self.view.viewport(), event)

    def test_plain_wheel_scrolls_vertically_without_zooming(self):
        self.wheel()
        self.assertLess(self.view.verticalScrollBar().value(), 1000)
        self.assertEqual(self.view.horizontalScrollBar().value(), 1000)
        self.assertEqual(self.view.transform().m11(), 1)

    def test_shift_wheel_scrolls_horizontally_without_zooming(self):
        self.wheel(Qt.ShiftModifier)
        self.assertLess(self.view.horizontalScrollBar().value(), 1000)
        self.assertEqual(self.view.verticalScrollBar().value(), 1000)
        self.assertEqual(self.view.transform().m11(), 1)

    def test_alt_wheel_zooms_both_directions(self):
        self.wheel(Qt.AltModifier)
        self.assertEqual(self.view.transform().m11(), 2)
        self.wheel(Qt.AltModifier, -120)
        self.assertEqual(self.view.transform().m11(), 1)

    def test_alt_takes_precedence_over_shift(self):
        self.wheel(Qt.AltModifier | Qt.ShiftModifier)
        self.assertEqual(self.view.transform().m11(), 2)

    def test_windows_alt_wheel_reports_horizontal_delta(self):
        self.wheel(Qt.AltModifier, horizontal=True)
        self.assertEqual(self.view.transform().m11(), 2)
        self.wheel(Qt.AltModifier, -120, horizontal=True)
        self.assertEqual(self.view.transform().m11(), 1)

    def test_native_horizontal_wheel_still_scrolls(self):
        self.wheel(horizontal=True)
        self.assertLess(self.view.horizontalScrollBar().value(), 1000)
        self.assertEqual(self.view.verticalScrollBar().value(), 1000)
