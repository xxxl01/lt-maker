import json
from functools import cache
from pathlib import Path


LOCALE_DIR = Path(__file__).with_name('locales')
SIMPLIFIED_CHINESE_FONT = LOCALE_DIR / 'fusion-pixel' / 'fusion-pixel-12px-proportional-zh_hans.ttf'

# These fonts use palettes and draw prose or UI labels. Numeric and icon
# fonts keep their project-defined glyph coverage.
SIMPLIFIED_CHINESE_FONT_SIZES = {
    'bconvo': 12, 'chapter': 12, 'convo': 12, 'iconvo': 12, 'info': 12,
    'narrow': 9, 'nconvo': 12, 'rank': 12, 'short': 8, 'small': 10, 'text': 10,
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
