import json
from functools import cache
from pathlib import Path


LOCALE_DIR = Path(__file__).with_name('locales')
FONT_DIR = LOCALE_DIR / 'fusion-pixel'
SIMPLIFIED_CHINESE_FONT_12 = FONT_DIR / 'fusion-pixel-12px-proportional-zh_hans.ttf'
SIMPLIFIED_CHINESE_FONT_10 = FONT_DIR / 'fusion-pixel-10px-monospaced-zh_hans.ttf'
SIMPLIFIED_CHINESE_FONT = SIMPLIFIED_CHINESE_FONT_12

# Fusion Pixel is a bitmap-designed font: it is only crisp at its native size,
# and scaling it (e.g. the 12px build at 9-10) distorts the glyphs. So every
# font is mapped to (ttf, native size): small UI labels use the 10px build at
# 10, dialogue/large text use the 12px build at 12.
# These fonts use palettes and draw prose or UI labels. Numeric and icon
# fonts keep their project-defined glyph coverage.
SIMPLIFIED_CHINESE_FONTS = {
    'bconvo': (SIMPLIFIED_CHINESE_FONT_12, 12), 'chapter': (SIMPLIFIED_CHINESE_FONT_12, 12),
    'convo': (SIMPLIFIED_CHINESE_FONT_12, 12), 'iconvo': (SIMPLIFIED_CHINESE_FONT_12, 12),
    'nconvo': (SIMPLIFIED_CHINESE_FONT_12, 12), 'rank': (SIMPLIFIED_CHINESE_FONT_12, 12),
    'info': (SIMPLIFIED_CHINESE_FONT_10, 10), 'narrow': (SIMPLIFIED_CHINESE_FONT_10, 10),
    'short': (SIMPLIFIED_CHINESE_FONT_10, 10), 'small': (SIMPLIFIED_CHINESE_FONT_10, 10),
    'text': (SIMPLIFIED_CHINESE_FONT_10, 10),
}


def uses_simplified_chinese() -> bool:
    from app.data.database.database import DB

    return DB.constants.value('game_ui_language') == 'zh_CN'


@cache
def _simplified_chinese_messages():
    return json.loads((LOCALE_DIR / 'zh_CN.json').read_text(encoding='utf-8'))


def translate_ui(text: str, project_text: str | None) -> str:
    if uses_simplified_chinese():
        messages = _simplified_chinese_messages()
        default = messages['defaults'].get(text)
        if default and (project_text is None or project_text == default[0]):
            # Many projects still carry the original English help text verbatim.
            return default[1]
        if project_text is None:
            return messages['labels'].get(text, text)
    return text if project_text is None else project_text
