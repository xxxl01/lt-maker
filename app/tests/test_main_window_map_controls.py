import tempfile
import unittest

from app.tests.main_window_harness import run_report


class MainWindowMapControlsTests(unittest.TestCase):
    def test_real_map_picker_entries_save_and_windows_alt_wheel_zooms(self):
        with tempfile.TemporaryDirectory() as work:
            result = run_report('app.tests.main_window_map_controls', 'testing_proj.ltproj', work)
        self.assertEqual([], result['errors'])
        self.assertEqual(3, len(result['saves']))
        for saved in result['saves']:
            self.assertTrue(all(saved.values()), saved)
        self.assertEqual(9, len(result['zooms']))
        for name, before, enlarged, restored in result['zooms']:
            with self.subTest(view=name):
                self.assertEqual(before * 2, enlarged)
                self.assertEqual(before, restored)
