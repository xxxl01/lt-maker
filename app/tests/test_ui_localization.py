import unittest

import pygame

from app.data.database.database import DB
from app.data.database.translations import Translation
from app.engine import fonts, text_funcs
from app.tests.engine_harness import EngineTestCase
from app.engine.game_menus.menu_options import BasicOption, TitleOption


class GameUILocalizationTests(EngineTestCase):
    project = 'default.ltproj'

    def test_shared_translations_and_project_overrides(self):
        self.assertEqual(text_funcs.translate('Options'), 'Options')
        DB.constants.restore([('game_ui_language', 'zh_CN')])
        self.assertEqual(text_funcs.translate('Options'), '设置')
        self.assertEqual(text_funcs.translate('Options_desc'), '修改设置和操作方式。')

        DB.translations.append(Translation('Options', '选项'))
        DB.translations.get('Options_desc').text = '自定义帮助'
        option = BasicOption(0, 'Options')
        self.assertEqual(option.display_text, '选项')
        self.assertEqual(option.get(), 'Options')
        self.assertEqual(text_funcs.translate('Options_desc'), '自定义帮助')

        DB.constants.restore([])
        self.assertEqual(DB.constants.value('game_ui_language'), 'en_US')
        self.assertEqual(text_funcs.translate('New Game'), 'New Game')

    def test_shared_font_draws_chinese_in_title_and_outlined_menu_fonts(self):
        pygame.font.init()
        DB.constants.restore([('game_ui_language', 'zh_CN')])
        fonts.load_fonts(headless=True)
        self.addCleanup(self.reset_fonts)

        title = TitleOption(0, 'New Game', 'title_menu_dark')
        self.assertEqual(title.display_text, '新游戏')
        self.assertEqual(title.get(), 'New Game')

        chapter = fonts.FONT[title.font]
        self.assertTrue(chapter.stacked)
        primary, shadow, advance = chapter._get_stacked_char_from_surf('新')
        self.assertIsNone(shadow)
        self.assertGreater(primary.get_bounding_rect().width, 0)
        self.assertEqual(advance, chapter.width('新'))

        text = fonts.FONT['text-blue']
        primary, advance = text._get_char_from_surf('新')
        self.assertGreater(primary.get_bounding_rect().width, 0)
        self.assertEqual(advance, text.width('新'))
        self.assertEqual(advance, primary.get_width())

    @staticmethod
    def reset_fonts():
        DB.constants.restore([])
        fonts.load_fonts(headless=True)


if __name__ == '__main__':
    unittest.main()
