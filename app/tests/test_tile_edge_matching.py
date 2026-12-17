import unittest

from app.editor.tile_editor.edge_matching import make_tile, rank_candidates


def tile(nid='source', pos=(0, 0), color=(80, 100, 120), edge=None, edge_color=(220, 60, 30)):
    pixels = bytearray(color * 256)
    if edge:
        for i in range(16):
            x, y = (0 if edge == 'W' else 15, i) if edge in ('W', 'E') else (i, 0 if edge == 'N' else 15)
            offset = (y * 16 + x) * 3
            pixels[offset:offset + 3] = bytes(edge_color)
    return make_tile(nid, pos, bytes(pixels))


class TileEdgeMatchingTests(unittest.TestCase):
    def test_each_direction_compares_the_opposite_candidate_edge(self):
        opposite = {'N': 'S', 'S': 'N', 'E': 'W', 'W': 'E'}
        for direction, other in opposite.items():
            with self.subTest(direction=direction):
                source = tile(edge=direction)
                correct = tile('other-sheet', color=(50, 50, 50), edge=other)
                wrong = tile('wrong', color=(20, 20, 20), edge=direction)
                ranked = rank_candidates(source, [wrong, correct], direction)
                self.assertIs(ranked[0].tile, correct)
                self.assertAlmostEqual(0, ranked[0].score)

    def test_identical_images_across_sheets_are_returned_once(self):
        first, duplicate = tile('one'), tile('two', (2, 3))
        distinct = tile('three', color=(81, 100, 120))
        matches = rank_candidates(first, [first, duplicate, distinct], 'E')
        self.assertEqual(2, len(matches))
        self.assertIs(first, matches[0].tile)

    def test_same_edges_with_different_interiors_are_not_duplicates(self):
        first = tile()
        pixels = bytearray(first.pixels)
        pixels[(8 * 16 + 8) * 3] += 1
        different = make_tile('other', (1, 0), bytes(pixels))
        self.assertEqual(2, len(rank_candidates(first, [first, different], 'E')))

    def test_black_placeholders_can_be_excluded_or_included(self):
        black, valid = tile('black', color=(0, 0, 0)), tile('valid')
        self.assertTrue(black.blank)
        self.assertEqual(['valid'], [m.tile.tileset_nid for m in rank_candidates(valid, [black, valid], 'N')])
        self.assertEqual(2, len(rank_candidates(valid, [black, valid], 'N', skip_blank=False)))

    def test_raw_color_distance_has_the_demo_scale(self):
        source = tile(color=(100, 100, 100))
        other = tile(color=(151, 151, 151))
        match = rank_candidates(source, [other], 'N')[0]
        self.assertAlmostEqual(20, match.raw)
        self.assertAlmostEqual(20, match.smooth)
        self.assertEqual(0, match.gradient)
        self.assertAlmostEqual(17, match.score)


class TileEdgePanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app.tests import qt_headless  # noqa: F401
        from PyQt5.QtWidgets import QApplication
        from app.editor.editor_locale import init_locale
        init_locale()
        cls.app = QApplication.instance() or QApplication([])

    @classmethod
    def tearDownClass(cls):
        from app.data.resources.resources import RESOURCES
        from app.data.database.database import DB
        from app.data.serialization.versions import CURRENT_SERIALIZATION_VERSION as V
        from app.editor.edit_history import HISTORY
        RESOURCES.load('testing_proj.ltproj', V)
        DB.load('testing_proj.ltproj', V)
        HISTORY.clear()

    def setUp(self):
        from PyQt5.QtCore import Qt
        from PyQt5.QtGui import QPixmap, QColor, QPainter
        from app.data.resources.resources import RESOURCES
        from app.data.resources.tiles import TileSet, TileMapPrefab
        from app.data.database.database import DB
        from app.data.serialization.versions import CURRENT_SERIALIZATION_VERSION as V
        from app.editor.edit_history import HISTORY
        from app.editor.tilemap_editor import MapEditor
        DB.load('testing_proj.ltproj', V)
        RESOURCES.load('testing_proj.ltproj', V)
        for nid, colors in [('EdgeTestA', ['#805040', '#805040', '#ffffff']),
                            ('EdgeTestB', ['#805040', '#805041', '#000000'])]:
            pixmap = QPixmap(48, 16)
            pixmap.fill(Qt.black)
            painter = QPainter(pixmap)
            for x, color in enumerate(colors):
                painter.fillRect(x * 16, 0, 16, 16, QColor(color))
            painter.end()
            sheet = TileSet(nid)
            sheet.set_pixmap(pixmap)
            RESOURCES.tilesets.append(sheet)
        self.map = TileMapPrefab('EdgeTest')
        self.map.tilesets = ['EdgeTestA', 'EdgeTestB']
        self.map.layers[0].set_sprite((1, 1), 'EdgeTestA', (0, 0))
        self.map.layers[0].set_sprite((0, 0), 'EdgeTestA', (0, 0))
        RESOURCES.tilemaps.append(self.map)
        HISTORY.clear()
        self.history = HISTORY
        self.editor = MapEditor(None, self.map)
        self.addCleanup(self.editor.deleteLater)
        self.addCleanup(self.editor.reject)
        self.panel = self.editor.candidate_panel

    def click_reference(self, coord=(1, 1)):
        from PyQt5.QtCore import Qt
        from PyQt5.QtTest import QTest
        self.editor.show()
        self.app.processEvents()
        self.editor.candidates_action.trigger()
        pos = self.editor.view.mapFromScene(coord[0] * 16 + 8, coord[1] * 16 + 8)
        QTest.mouseClick(self.editor.view.viewport(), Qt.LeftButton, pos=pos)

    def test_map_click_queries_all_sheets_without_editing_or_undo_steps(self):
        import copy
        before = copy.deepcopy(self.map.save())
        self.click_reference()
        self.assertEqual(before, self.map.save())
        self.assertIsNone(self.history.last_change())
        self.assertEqual((1, 1), self.panel.reference_pos)
        self.assertEqual(3, len(self.panel.matches))
        self.assertEqual({'EdgeTestA', 'EdgeTestB'}, {m.tile.tileset_nid for m in self.panel.matches})
        self.assertEqual(len(self.panel.matches), len({m.tile.pixels for m in self.panel.matches}))

    def test_placing_neighbor_is_one_undoable_edit_and_redo_restores_it(self):
        self.click_reference()
        self.panel.set_direction('S')
        self.panel.place_button.click()
        placed = self.map.layers[0].sprite_grid[(1, 2)].save()
        self.editor.undo()
        self.assertNotIn((1, 2), self.map.layers[0].sprite_grid)
        self.editor.redo()
        self.assertEqual(placed, self.map.layers[0].sprite_grid[(1, 2)].save())

    def test_candidate_can_become_the_paintbrush_across_sheets(self):
        self.click_reference()
        row = next(i for i, m in enumerate(self.panel.matches) if m.tile.tileset_nid == 'EdgeTestB')
        self.panel.results.setCurrentRow(row)
        match = self.panel.selected()
        self.panel.brush_button.click()
        sheet, coords = self.editor.get_tileset_coords()
        self.assertEqual('EdgeTestB', sheet.nid)
        self.assertEqual({match.tile.position}, coords)
        self.assertIsNone(self.history.last_change())

    def test_opening_the_candidates_tab_enables_query_mode(self):
        from app.editor.tilemap_editor import PaintTool
        self.editor.resource_tabs.setCurrentWidget(self.panel)
        self.assertEqual(PaintTool.Candidates, self.editor.current_tool)
        self.assertTrue(self.editor.candidates_action.isChecked())
        self.editor.resource_tabs.setCurrentWidget(self.editor.tileset_menu)
        self.assertEqual(PaintTool.Brush, self.editor.current_tool)

    def test_empty_reference_and_out_of_bounds_destination_do_not_edit(self):
        self.click_reference((3, 3))
        self.assertEqual([], self.panel.matches)
        self.assertFalse(self.panel.place_button.isEnabled())
        self.panel.inspect((0, 0))
        self.panel.set_direction('N')
        self.assertTrue(self.panel.matches)
        self.assertFalse(self.panel.place_button.isEnabled())
        self.assertIsNone(self.history.last_change())

    def test_replacing_a_sheet_image_invalidates_cached_descriptors(self):
        from PyQt5.QtGui import QPixmap, QColor
        from app.data.resources.resources import RESOURCES
        sheet = RESOURCES.tilesets.get('EdgeTestB')
        first = self.panel.index.tiles(sheet)
        replacement = QPixmap(16, 16)
        replacement.fill(QColor('#ff0000'))
        sheet.set_pixmap(replacement)
        second = self.panel.index.tiles(sheet)
        self.assertNotEqual(first[(0, 0)].pixels, second[(0, 0)].pixels)
        self.assertEqual(1, len(second))

    def test_transparent_slots_deduplicate_against_black_slots(self):
        from PyQt5.QtCore import Qt
        from PyQt5.QtGui import QPixmap
        from app.data.resources.tiles import TileSet
        from app.editor.tile_editor.edge_matching import rank_candidates
        transparent = TileSet('Transparent')
        pixmap = QPixmap(16, 16)
        pixmap.fill(Qt.transparent)
        transparent.set_pixmap(pixmap)
        empty = self.panel.index.tiles(transparent)[(0, 0)]
        black = tile('Black', color=(0, 0, 0))
        self.assertEqual(black.pixels, empty.pixels)
        self.assertEqual(1, len(rank_candidates(black, [empty, black], 'N', skip_blank=False)))
