"""Exercises map pickers through their real modal event loops on a project copy."""
from pathlib import Path
import copy
import traceback

from app.tests.main_window_harness import open_main_window, report


def main(source_proj: str, work: str) -> dict:
    run = open_main_window(source_proj, work)
    from PyQt5.QtCore import QPoint, QPointF, Qt, QTimer
    from PyQt5.QtGui import QWheelEvent
    from PyQt5.QtTest import QTest
    from PyQt5.QtWidgets import QApplication, QDialogButtonBox
    from app.data.database.database import DB
    from app.editor.edit_history import HISTORY
    from app.data.serialization.disk_loader import load_resources
    from app.data.serialization.versions import CURRENT_SERIALIZATION_VERSION

    window = run.window
    zooms, saves = [], []

    def check_zoom(view):
        before = view.transform().m11()
        scales = []
        # Windows maps Alt+wheel to angleDelta.x(), with y() == 0.
        for delta in (120, -120):
            event = QWheelEvent(
                QPointF(50, 50), QPointF(50, 50), QPoint(), QPoint(delta, 0),
                Qt.NoButton, Qt.AltModifier, Qt.NoScrollPhase, False)
            QApplication.sendEvent(view.viewport(), event)
            scales.append(view.transform().m11())
        zooms.append([type(view).__name__, before, *scales])

    def terrain_on_disk(tilemap):
        resources = load_resources(
            Path(window.project_save_load_handler.current_proj) / 'resources',
            CURRENT_SERIALIZATION_VERSION)
        saved = next(m for m in resources['tilemaps'] if m['nid'] == tilemap.nid)
        return saved['layers'][0]['terrain_grid'].get('0,0')

    def drive_map():
        editor = QApplication.activeModalWidget()
        try:
            check_zoom(editor.view)
            check_zoom(editor.tileset_menu.view)
            button = editor.buttonbox.button(QDialogButtonBox.Save)
            result = {'enabled': button.isEnabled(), 'owner': editor.project_editor() is window}
            tilemap = editor.current
            before_query, history_before = copy.deepcopy(tilemap.save()), HISTORY.mark()
            editor.candidates_action.trigger()
            editor.candidate_panel.inspect((1, 1))
            result['query_unchanged'] = tilemap.save() == before_query and HISTORY.mark() is history_before
            original = tilemap.layers[0].terrain_grid.get((0, 0))
            target = next(t.nid for t in DB.terrain if t.nid != original)
            tilemap.layers[0].terrain_grid[(0, 0)] = target
            editor.commit_edit()
            QTest.mouseClick(button, Qt.LeftButton)
            run.settle()
            result['button_saved'] = terrain_on_disk(tilemap) == target
            target = next(t.nid for t in DB.terrain if t.nid != target)
            tilemap.layers[0].terrain_grid[(0, 0)] = target
            editor.commit_edit()
            QTest.keyClick(editor, Qt.Key_S, Qt.ControlModifier)
            run.settle()
            result['shortcut_saved'] = terrain_on_disk(tilemap) == target
            result['still_open'] = editor.isVisible()
            saves.append(result)
        except Exception:
            run.errors.append(traceback.format_exc())
        finally:
            editor.reject()

    def drive_picker():
        picker = QApplication.activeModalWidget()
        try:
            picker.tab.view.setCurrentIndex(picker.tab.model.index(0))
            QTimer.singleShot(0, drive_map)
            picker.tab.edit_current()
        except Exception:
            run.errors.append(traceback.format_exc())
        finally:
            picker.reject()

    window.edit_global()
    run.settle()
    check_zoom(window.global_editor.map_view)
    window.edit_level()
    run.settle()
    check_zoom(window.level_editor.map_view)
    check_zoom(window.overworld_editor.map_view)
    # These used to open a picker without a parent, disabling Save downstream.
    for select in (window.level_editor.properties_menu.select_tilemap,
                   window.level_editor.properties_menu.select_bg_tilemap,
                   window.overworld_editor.properties_menu.select_tilemap):
        QTimer.singleShot(0, drive_picker)
        select()
        run.settle()
    return {'errors': run.errors, 'zooms': zooms, 'saves': saves}


if __name__ == '__main__':
    report(main)
