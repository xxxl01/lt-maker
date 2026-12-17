from typing import Dict
import pygame

from app.data.resources.resources import RESOURCES
from app.engine import bmpfont, ui_localization
from app.utilities.typing import NID

NORMAL_FONT_COLORS = ['white', 'blue', 'green', 'red', 'orange', 'grey', 'yellow', 'brown', 'purple', 'navy']

# Load in default, uncolored fonts
FONT: Dict[NID, bmpfont.BmpFont] = {}
NORMAL_FONT_COLORS = set()
def load_fonts(headless: bool = False):
    """Load all fonts from RESOURCES into the FONT registry.

    Args:
        headless: If True, surfaces are created without convert_alpha().
            Pass True when no pygame display has been initialised
            (e.g. tests, editor tooling). Defaults to False for normal
            in-game use.
    """
    global FONT
    global NORMAL_FONT_COLORS
    FONT.clear()
    shared_specs = ui_localization.SIMPLIFIED_CHINESE_FONTS if ui_localization.uses_simplified_chinese() else {}
    shared_fonts: Dict[tuple, pygame.font.Font] = {}
    for font in RESOURCES.fonts.values():
        fallback = None
        spec = shared_specs.get(font.nid)
        y_offset = spec[2] if spec else 0
        if spec and not font.fallback_ttf:
            path, size, _ = spec
            if (path, size) not in shared_fonts:
                shared_fonts[(path, size)] = pygame.font.Font(str(path), size)
            fallback = shared_fonts[(path, size)]
        bmp_font = bmpfont.BmpFont(font, headless=headless, fallback=fallback, fallback_y_offset=y_offset)
        FONT[font.nid] = bmp_font
        for color_name in font.palettes:
            font_name_with_color = '%s-%s' % (font.nid, color_name)
            FONT[font_name_with_color] = bmp_font.with_default_color(color_name)
    NORMAL_FONT_COLORS = RESOURCES.fonts.get("text").palettes.keys()

def get_text_color_options() -> list[str]:
    text_font = RESOURCES.fonts.get('text')
    if not text_font or not text_font.palettes:
        return ['white']
    return list(text_font.palettes.keys())
