import math
import re
import unicodedata
from typing import List

from app.engine import ui_localization
from app.engine.graphics.text.text_renderer import text_width


def translate(string):
    from app.data.database.database import DB

    project_translation = DB.translations.get(string)
    return ui_localization.translate_ui(string, project_translation.text if project_translation is not None else None)


def text_evaluate(string, local_args=None):
    import logging
    from app.engine.game_state import game
    from app.engine.text_evaluator import TextEvaluator
    result = TextEvaluator(logging.getLogger(), game,
                           local_args=local_args)._evaluate_all(string)
    return result


def translate_and_text_evaluate(string, unit=None, self=None, local_args=None):
    local_args = {} if local_args is None else local_args
    if unit is not None:
        local_args['unit'] = unit
    if self is not None:
        local_args['self'] = self
    # evaluate first in case translate includes anything evaluable
    string = text_evaluate(string, local_args=local_args)
    # try to fetch translation
    string = translate(string)
    # then evaluate again in case translation includes anything evaluable
    return text_evaluate(string, local_args=local_args)


def get_max_width(font_name, text_list):
    return max(text_width(font_name, t) for t in text_list)


def is_cjk(character: str) -> bool:
    return bool(character) and unicodedata.east_asian_width(character) in ('W', 'F')


def can_break_between(previous: str, following: str) -> bool:
    """CJK break opportunity, keeping opening and closing punctuation attached."""
    if not previous or not following or previous.isspace() or following.isspace():
        return False
    if following in ',.!?:;)]}，。、；：？！）】》」』〉〕］｝…％%”’':
        return False
    if previous in '([{（【《「『〈〔［｛“‘' or unicodedata.combining(following):
        return False
    return is_cjk(previous) or is_cjk(following)


def next_wrap_unit_end(string: str, start: int) -> int:
    end = start + 1
    while end < len(string):
        if string[end] == ' ' or can_break_between(string[end - 1], string[end]):
            break
        end += 1
    return end


def _cjk_line_wrap(font_name, string: str, width: int, pad: bool) -> List[str]:
    # Tags stay in the text but do not introduce break opportunities themselves.
    units = []
    current = ''
    previous = ''
    for token in re.findall(r'<[^>]*>|[\s\S]', string.strip()):
        if not token.startswith('<') or len(token) == 1:
            if token == ' ' or previous == ' ' or can_break_between(previous, token):
                units.append(current)
                current = ''
            previous = token
        current += token
    units.append(current)

    lines = []
    current = ''
    for unit in units:
        if current and text_width(font_name, current + unit) > width:
            lines.append(current.rstrip() + (' ' if pad else ''))
            current = ''
        if current or unit.strip():
            current += unit
    if current:
        lines.append(current.rstrip() + (' ' if pad else ''))
    return lines


def split(font_name, string, num_lines, max_width):
    """
    This takes a string of text and wraps it into multiple lines
    In general, unlike the text_wrap function below, it tries
    to make the lines roughly equal in length,
    and no more than `max_width` pixels in length
    No method to force a skip: (`\n`, {br}) are ignored
    """
    total_length = text_width(font_name, string)
    if any(is_cjk(character) for character in string):
        width = min(max_width, max(1, math.ceil(total_length / max(1, num_lines))))
        return line_wrap(font_name, string, width)
    lines = []
    for line in range(num_lines):
        lines.append([])
    new_line = False
    which_line = 0
    angle_bracket_counter = 0
    for character in string:
        if character == '<':
            angle_bracket_counter += 1
        elif character == '>':
            angle_bracket_counter -= 1

        if new_line and character == ' ':
            which_line += 1
            new_line = False
            if which_line >= len(lines):
                break
            else:
                continue

        if which_line >= len(lines):
            lines.append([])  # This shouldn't happen normally
        if angle_bracket_counter == 0 and character != '>':
            lines[which_line].append(character)
        length_so_far = text_width(font_name, ''.join(lines[which_line]))
        if num_lines > 1 and length_so_far >= total_length // num_lines - 5:
            new_line = True
        elif length_so_far >= max_width:
            new_line = True

    return [''.join(line) for line in lines]


def line_chunk(string: str) -> list:
    chunks = string.strip().split(' ')
    chunks = [x for x in chunks if x]  # Remove empty chunks
    return chunks


def line_wrap(font_name, string: str, width: int, pad=False) -> List[str]:
    """
    Adapted from text wrap module
    This takes a string of text and wraps it into multiple lines
    Each line cannot be more than `width` pixels wide
    Splits on spaces.
    No method to force a skip: (`\n`, {br}) are ignored
    """
    assert width > 0
    if any(is_cjk(character) for character in string):
        return _cjk_line_wrap(font_name, string, width, pad)
    chunks = line_chunk(string)
    chunks.reverse()
    space_length = text_width(font_name, ' ')

    lines = []
    while chunks:
        # Start the list of chunks that will make up the current line
        # cur_len is the length of all chunks in cur_line
        cur_line = []
        cur_len = 0

        while chunks:
            length = text_width(font_name, chunks[-1])

            # Can at least squeeze this chunk on the current line
            if cur_len + length <= width:
                cur_line.append(chunks.pop())
                cur_len += length
                cur_len += space_length

            # Nope, this line is full
            else:
                break

        if cur_line:
            line = ' '.join(cur_line)
            if pad:
                line += ' '
            lines.append(line)
        else:
            # one chunk is TOO BIG
            lines.append(chunks.pop())

    return lines


if __name__ == '__main__':
    from app.engine.fonts import FONT
    font = FONT['text-white']
    text = 'Hello there, General Kenobi. A pleasure doing business with you'
    lines = line_wrap('text-white', text, 220)
    print(lines)
    lines = split('text-white', text, 2, 220)
    print(lines)
