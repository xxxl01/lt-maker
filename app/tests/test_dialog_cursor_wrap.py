import unittest
from unittest.mock import MagicMock, patch

from app.tests.engine_harness import EngineTestCase
from app.engine import dialog, fonts, text_funcs

# Fits a default width text box with 3 pixels to spare -- but not with the waiting cursor after it
FULL_LINE = "Doesn't look like you've got anything to forge."

class DialogCursorWrapTests(EngineTestCase):
    def setUp(self):
        super().setUp()
        fonts.load_fonts(headless=True)

    def _process(self, text, **kwargs) -> dialog.Dialog:
        with patch.object(dialog.engine, 'create_surface', new=MagicMock()), \
                patch.object(dialog, 'create_base_surf', new=MagicMock()):
            box = dialog.Dialog(text, speaker='Narrator', **kwargs)
            box.warp_speed()
        return box

    def _line_widths(self, box: dialog.Dialog):
        return [box.tagged_text[start:stop].width() for start, stop in box.text_indices]

    def _cursor_right_edge(self, box: dialog.Dialog, line_width: int) -> int:
        return line_width + box.cursor_gap + box.cursor.get_width()

    def test_cursor_moves_last_word_to_next_line(self):
        '''
        Ram 9/29/25: a line that only just fits the box drew the waiting cursor over its border
        '''
        box = self._process(FULL_LINE)
        widths = self._line_widths(box)
        self.assertEqual(len(widths), 2)
        self.assertLessEqual(self._cursor_right_edge(box, widths[-1]), box.text_width)

    def test_cursor_at_mid_text_wait(self):
        box = self._process(FULL_LINE + "{w} Ok.")
        widths = self._line_widths(box)
        # The word before the wait leaves the first line, taking the cursor with it
        self.assertLess(widths[0], box.tagged_text[0:len(FULL_LINE)].width())
        self.assertEqual(len(widths), 2)
        before_wait = box.tagged_text[box.text_indices[1].start:len(FULL_LINE)].width()
        self.assertLessEqual(self._cursor_right_edge(box, before_wait), box.text_width)

    def test_autosized_box_is_built_wide_enough_for_the_cursor(self):
        '''
        Windward 9/24/26: an autosized box sized itself from a balanced split that
        knew nothing about the cursor, so the typing wrap dropped the last word to
        a line of its own and left the rest of the box empty
        '''
        for text in ("All right, back into the fray! Let's go, Franz!",
                     'She seems very...sincere.',
                     # Two spaces after a sentence, which the box measures as typed
                     "I suppose you're right.  Let's go."):
            with self.subTest(text=text):
                box = self._process(text, autosize=True)
                widths = self._line_widths(box)
                bare = self._line_widths(self._process(text, autosize=True, draw_cursor=False))
                self.assertEqual(len(widths), len(bare))
                self.assertLessEqual(self._cursor_right_edge(box, widths[-1]), box.text_width)

    def test_autosized_box_is_built_wide_enough_for_a_mid_text_cursor(self):
        '''
        Silvio: an autosized box reserved room for the cursor at the end of the text
        but not at a wait in the middle of it, so the word before that wait dropped
        to the next line and pushed the rest of the text onto a third
        '''
        text = "I shall do more than that!{w} Prepare yourself!"
        box = self._process(text, autosize=True)
        widths = self._line_widths(box)
        bare = self._line_widths(self._process(text, autosize=True, draw_cursor=False))
        self.assertEqual(widths, bare)
        for width in widths:
            self.assertLessEqual(self._cursor_right_edge(box, width), box.text_width)

    def test_no_room_reserved_without_cursor(self):
        self.assertEqual(len(self._line_widths(self._process(FULL_LINE, draw_cursor=False))), 1)
        self.assertEqual(len(self._line_widths(self._process(FULL_LINE + "{no_wait}"))), 1)
        # The cursor comes after the break, at the start of the next line
        self.assertEqual(len(self._line_widths(self._process(FULL_LINE + "{br}Ok."))), 2)

    def _use_cjk_metrics(self):
        # Deterministic fallback glyph sizes without an installed system font.
        patcher = patch.object(fonts.FONT['convo'], 'width', side_effect=lambda text: sum(
            12 if text_funcs.is_cjk(character) else 6 for character in text))
        patcher.start()
        self.addCleanup(patcher.stop)

    def _lines(self, box):
        return [''.join(chunk.text for chunk in box.tagged_text[start:stop])
                for start, stop in box.text_indices]

    def test_continuous_chinese_wraps_without_losing_characters(self):
        self._use_cjk_metrics()
        text = '艾莉卡公主！这边！我已经看不到古拉德的追兵了。既然我们走到了这里，确实该稍作休息了。'
        box = self._process(text)
        self.assertGreater(len(box.text_indices), 2)
        self.assertEqual(text, ''.join(self._lines(box)))
        self.assertTrue(all(width <= box.text_width for width in self._line_widths(box)))
        self.assertLessEqual(self._cursor_right_edge(box, self._line_widths(box)[-1]), box.text_width)

    def test_chinese_punctuation_stays_with_the_adjacent_character(self):
        self._use_cjk_metrics()
        text = '前往「烽火台」，立刻出发！我们必须取得援军。'
        box = self._process(text, width=64, draw_cursor=False)
        lines = self._lines(box)
        self.assertEqual(text, ''.join(lines))
        self.assertTrue(all(line[0] not in '，。！？」' for line in lines if line))
        self.assertTrue(all(line[-1] != '「' for line in lines if line))
        self.assertTrue(all(width <= box.text_width for width in self._line_widths(box)))

    def test_mixed_language_keeps_english_words_together(self):
        self._use_cjk_metrics()
        box = self._process('前往Renais寻求援军，Franz立刻出发！', width=88, draw_cursor=False)
        lines = self._lines(box)
        self.assertTrue(any('Renais' in line for line in lines))
        self.assertTrue(any('Franz' in line for line in lines))
        self.assertTrue(all(width <= box.text_width for width in self._line_widths(box)))

    def test_chinese_tags_waits_and_explicit_breaks_preserve_text(self):
        self._use_cjk_metrics()
        box = self._process('公主，<red>烽火台</>就在前面！{w}{br}我们走吧。', width=88)
        lines = self._lines(box)
        self.assertEqual('公主，烽火台就在前面！我们走吧。', ''.join(lines))
        self.assertIn('我们走吧。', lines[-1])
        self.assertTrue(all(width <= box.text_width for width in self._line_widths(box)))

    def test_chinese_measurement_and_typing_choose_the_same_breaks(self):
        self._use_cjk_metrics()
        text = '前往「烽火台」，Franz立刻出发！'
        box = self._process(text, width=88, draw_cursor=False)
        self.assertEqual(box._typed_line_starts(text, box.text_width),
                         [start for start, stop in box.text_indices])
        lines = text_funcs.line_wrap('convo', text, box.text_width)
        self.assertEqual(self._lines(box), lines)
        balanced = text_funcs.split('convo', text, 2, box.text_width)
        self.assertEqual(text, ''.join(balanced))
        self.assertTrue(all(fonts.FONT['convo'].width(line) <= box.text_width for line in balanced))

if __name__ == '__main__':
    unittest.main()
