from app.utilities import utils
from app.constants import WINWIDTH, WINHEIGHT

from app.engine import config as cf
from app.engine.sprites import SPRITES
from app.engine.fonts import FONT
from app.engine.game_menus import menu_options
from app.engine import text_funcs, image_mods, \
    gui, base_surf, help_menu, engine, menus, joy_bindings

VALUE_LEFT = 112
VALUE_RIGHT = 216
VALUE_WIDTH = VALUE_RIGHT - VALUE_LEFT
INLINE_GAP = '    '


def fit_text(text, font_name, max_width):
    font = FONT[font_name]
    if font.width(text) <= max_width:
        return font, text
    font = FONT.get(font_name.replace('text', 'narrow', 1), font)
    if font.width(text) <= max_width:
        return font, text
    while text and font.width(text + '...') > max_width:
        text = text[:-1]
    return font, text + '...' if text else ''


class ControlOption(menu_options.BasicOption):
    def __init__(self, idx, name, icon):
        self.idx = idx
        self.name = name
        self.display_name = text_funcs.translate(name)
        self.icon = icon
        self.help_box = None
        self.ignore = False

    def get(self):
        return self.name

    def width(self):
        return 224

    def height(self):
        return 16

    def draw(self, surf, x, y, active=False, get_input=False):
        name_font = 'text'
        key_font = 'text-blue'
        if active and get_input:
            name_font = 'text-yellow'
            key_font = 'text-yellow'
        surf.blit(self.icon, (x + 32 - self.icon.get_width()//2, y + 8 - self.icon.get_height()//2))
        FONT[name_font].blit(self.display_name, surf, (x + 56, y))
        FONT[key_font].blit(self.get_binding_name(), surf, (x + 128, y))

    def get_binding_name(self) -> str:
        return engine.get_key_name(cf.SETTINGS[self.name])

class JoyControlOption(ControlOption):
    def get_binding_name(self) -> str:
        return joy_bindings.display_bindings(joy_bindings.parse_bindings(cf.SETTINGS[self.name]))

class FixedControlOption(ControlOption):
    """
    A read-only row for a control that cannot be rebound
    """
    def __init__(self, idx, name, binding_name, icon):
        super().__init__(idx, name, icon)
        self.binding_name = binding_name
        self.ignore = True

    def get_binding_name(self) -> str:
        return self.binding_name

    def draw(self, surf, x, y, active=False, get_input=False):
        surf.blit(self.icon, (x + 32 - self.icon.get_width()//2, y + 8 - self.icon.get_height()//2))
        FONT['text-grey'].blit(self.display_name, surf, (x + 56, y))
        FONT['text-grey'].blit(self.binding_name, surf, (x + 128, y))

class ConfigOption(menu_options.BasicOption):
    def __init__(self, idx, name, values, icon):
        self.idx = idx
        self.name = name
        self.display_name = text_funcs.translate(name).replace('_', ' ').capitalize()
        self.icon = icon
        self.help_box = None
        self.values = values
        self.ignore = False

    def get(self):
        return self.name

    def width(self):
        return 224

    def height(self):
        return 16

    def get_value(self):
        return cf.SETTINGS[self.name]

    def draw_label(self, surf, x, y):
        surf.blit(self.icon, (x + 16, y))
        font, text = fit_text(self.display_name, 'text', VALUE_LEFT - 36)
        font.blit(text, surf, (x + 32, y))

    def move_left(self):
        value = self.get_value()
        if value in self.values:
            idx = self.values.index(value)
            idx = utils.clamp(idx - 1, 0, len(self.values) - 1)
            cf.SETTINGS[self.name] = self.values[idx]
        else:
            cf.SETTINGS[self.name] = self.values[0]

    def move_right(self):
        value = self.get_value()
        if value in self.values:
            idx = self.values.index(value)
            idx = utils.clamp(idx + 1, 0, len(self.values) - 1)
            cf.SETTINGS[self.name] = self.values[idx]
        else:
            cf.SETTINGS[self.name] = self.values[-1]

    def move_next(self):
        """
        Always move to the next one, even if it has to backwards
        """
        value = self.get_value()
        if value in self.values:
            idx = self.values.index(value)
            idx = (idx + 1) % len(self.values)
            cf.SETTINGS[self.name] = self.values[idx]
        else:
            cf.SETTINGS[self.name] = self.values[-1]

class SliderOption(ConfigOption):
    def __init__(self, idx, name, values, icon):
        super().__init__(idx, name, values, icon)
        self.counter = 0
        self.anim = [0, 0, 0, 0, 0, 0, 0, 1, 1, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 4, 3, 3, 2, 2, 2, 1, 1, 1, 1]

    def draw(self, surf, x, y, active=False):
        self.counter = (self.counter + 1) % len(self.anim)
        self.draw_label(surf, x, y)
        slider_bar = SPRITES.get('health_bar_bg')
        if not slider_bar:
            return
        surf.blit(slider_bar, (x + 112, y + 4))
        slider_cursor = SPRITES.get('slider_cursor')
        if not slider_cursor:
            return
        value = cf.SETTINGS[self.name]
        if value in self.values:
            slider_fraction = self.values.index(value) / float(len(self.values) - 1)
        else:
            slider_fraction = value - self.values[0] / float(self.values[-1] - self.values[0])
        offset = slider_fraction * (slider_bar.get_width() - 6)
        if active:
            slider_bop = self.anim[self.counter] // 2 - 1
        else:
            slider_bop = 0
        surf.blit(slider_cursor, (x + 112 + offset, y + 4 + slider_bop))

class ChoiceOption(ConfigOption):
    def __init__(self, idx, name, values, icon):
        super().__init__(idx, name, values, icon)
        self.left_arrow = gui.ScrollArrow('left', (0, 0), 0)
        self.right_arrow = gui.ScrollArrow('right', (0, 0), 0.5)

    def move_left(self):
        value = cf.SETTINGS[self.name]
        if value in self.values:
            idx = self.values.index(value)
            idx = (idx - 1) % len(self.values)
            cf.SETTINGS[self.name] = self.values[idx]
        else:
            cf.SETTINGS[self.name] = self.values[0]
        self.left_arrow.pulse()

    def move_right(self):
        value = cf.SETTINGS[self.name]
        if value in self.values:
            idx = self.values.index(value)
            idx = (idx + 1) % len(self.values)
            cf.SETTINGS[self.name] = self.values[idx]
        else:
            cf.SETTINGS[self.name] = self.values[-1]
        self.right_arrow.pulse()

    def draw(self, surf, x, y, active=False):
        self.draw_label(surf, x, y)
        display_value = text_funcs.translate(self.get_value())
        font, text = fit_text(display_value, 'text-blue', VALUE_WIDTH - 28)
        font.blit_center(text, surf, (x + (VALUE_LEFT + VALUE_RIGHT)//2, y))
        self.draw_side_arrows(surf, x, y, active)

    def draw_side_arrows(self, surf, x, y, active):
        self.left_arrow.x = x + VALUE_LEFT
        self.right_arrow.x = x + VALUE_RIGHT - 12  # Space for the arrow's outward pulse
        self.left_arrow.y = self.right_arrow.y = y
        self.left_arrow.draw(surf)
        self.right_arrow.draw(surf)

class SimpleOption(ConfigOption):
    def get_value(self):
        return str(cf.SETTINGS[self.name])

    def draw(self, surf, x, y, active=False):
        self.draw_label(surf, x, y)
        value = self.get_value()

        running_width = 0
        for choice in self.values:
            if choice == value:
                font = FONT['text-blue']
            else:
                font = FONT['text-grey']
            text = text_funcs.translate(choice)
            font.blit(text, surf, (x + VALUE_LEFT + running_width, y))
            running_width += font.width(text + INLINE_GAP)

class ScreenSizeOption(SliderOption):
    def get_value(self):
        return int(cf.SETTINGS[self.name])

    def update_screen_size(self):
        n = self.get_value()
        true_n = min(n, 5)
        requested_screensize = (WINWIDTH * true_n, WINHEIGHT * true_n)
        if n == self.values[-1]:
            cf.SETTINGS['fullscreen'] = 1
        else:
            cf.SETTINGS['fullscreen'] = 0
        engine.DISPLAYSURF = engine.build_display(requested_screensize)

    def move_left(self):
        super().move_left()
        self.update_screen_size()

    def move_right(self):
        super().move_right()
        self.update_screen_size()

    def move_next(self):
        super().move_next()
        self.update_screen_size()

class BoolOption(ConfigOption):
    def move_left(self):
        value = cf.SETTINGS[self.name]
        if not value:
            cf.SETTINGS[self.name] = 1

    def move_right(self):
        value = cf.SETTINGS[self.name]
        if value:
            cf.SETTINGS[self.name] = 0

    def move_next(self):
        value = cf.SETTINGS[self.name]
        if value:
            cf.SETTINGS[self.name] = 0
        else:
            cf.SETTINGS[self.name] = 1

    def draw(self, surf, x, y, active=False):
        self.draw_label(surf, x, y)
        value = cf.SETTINGS[self.name]

        if value:
            on_font = FONT['text-blue']
            off_font = FONT['text-grey']
        else:
            on_font = FONT['text-grey']
            off_font = FONT['text-blue']
        on_str = text_funcs.translate('ON') + '    '
        on_font.blit(on_str, surf, (x + 112, y))
        off_font.blit(text_funcs.translate('OFF'), surf, (x + 112 + on_font.width(on_str), y))

class Controls(menus.Simple):
    # Top edge of the menu, leaving room for the tabs above it
    top = 32

    def __init__(self, owner, options, background, icons, info=None):
        self.icons = icons
        super().__init__(owner, options, None, background, info)
        self.set_limit((WINHEIGHT - 64)// 16)

    def create_options(self, options, info_descs=None):
        self.options.clear()
        for idx, option in enumerate(options):
            option = ControlOption(idx, option, self.icons[idx])
            if info_descs:
                option.help_box = help_menu.HelpDialog(info_descs[idx])
            self.options.append(option)

    def move_left(self):
        pass

    def move_right(self):
        pass

    def move_next(self):
        pass

    def get_topleft(self):
        return ((WINWIDTH - self.get_menu_width()) // 2, self.top)

    def scroll_rows(self, rows):
        target = utils.clamp(self.scroll + rows, 0, max(0, len(self.options) - self.limit))
        if target == self.scroll:
            return
        self.scroll = target
        visible = [option.idx for option in self.options[target:target + self.limit] if not option.ignore]
        if visible:
            self.current_index = min(visible, key=lambda idx: abs(idx - self.current_index))
        self.cursor.y_offset = 0

    def draw(self, surf, get_input=False):
        topleft = self.get_topleft()
        bg_surf = base_surf.create_base_surf(self.get_menu_width(), self.get_menu_height(), self.background)
        bg_surf = image_mods.make_translucent(bg_surf, .1)
        surf.blit(bg_surf, topleft)

        if len(self.options) > self.limit:
            self.draw_scroll_bar(surf, topleft)

        end_index = self.scroll + self.limit
        choices = self.options[self.scroll:end_index]
        running_height = 0

        for idx, choice in enumerate(choices):
            top = topleft[1] + 4 + running_height
            left = topleft[0] - 4

            active = (idx + self.scroll == self.current_index and self.takes_input)
            if get_input:
                choice.draw(surf, left, top, active, True)
            else:
                choice.draw(surf, left, top, active)
            if active:
                self.cursor.draw(surf, left + 8, top)

            running_height += choice.height()

        return surf

    def get_rects(self):
        topleft = self.get_topleft()
        end_index = self.scroll + self.limit
        choices = self.options[self.scroll:end_index]
        running_height = 0
        idxs, rects = [], []
        for idx, choice in enumerate(choices):
            top = topleft[1] + 4 + running_height
            left = topleft[0] - 4
            rect = (left, top, choice.width(), choice.height())
            rects.append(rect)
            idxs.append(self.scroll + idx)

            running_height += choice.height()
        return idxs, rects

class JoyControls(Controls):
    def __init__(self, owner, options, background, icons, fixed_options, fixed_icons):
        # (name, binding_name) rows shown after the rebindable ones
        self.fixed_options = fixed_options
        self.fixed_icons = fixed_icons
        super().__init__(owner, options, background, icons)

    def create_options(self, options, info_descs=None):
        self.options.clear()
        for idx, option in enumerate(options):
            self.options.append(JoyControlOption(idx, option, self.icons[idx]))
        for (name, binding_name), icon in zip(self.fixed_options, self.fixed_icons):
            self.options.append(FixedControlOption(len(self.options), name, binding_name, icon))

class Config(Controls):
    def __init__(self, owner, options, background, icons, info=None):
        super().__init__(owner, options, background, icons, info)

    def create_options(self, options, info_descs=None):
        self.options.clear()
        for idx, option in enumerate(options):
            if option[1] is bool:
                option = BoolOption(idx, option[0], option[1], self.icons[idx])
            elif option[0] == 'screen_size':
                option = ScreenSizeOption(idx, option[0], option[1], self.icons[idx])
            elif isinstance(option[1][0], int) or isinstance(option[1][0], float):
                option = SliderOption(idx, option[0], option[1], self.icons[idx])
            else:  # Is a list of text options or bool
                choices = INLINE_GAP.join(text_funcs.translate(value) for value in option[1])
                if FONT['text'].width(choices) > VALUE_WIDTH:
                    option = ChoiceOption(idx, option[0], option[1], self.icons[idx])
                else:  # Short list
                    option = SimpleOption(idx, option[0], option[1], self.icons[idx])
            if info_descs:
                option.help_box = help_menu.HelpDialog(info_descs[idx])
            self.options.append(option)

    # These return whether the option's value actually changed, so that the
    # settings menu knows whether to play its scroll sound
    def move_left(self):
        option = self.get_current_option()
        old_value = option.get_value()
        option.move_left()
        return option.get_value() != old_value

    def move_right(self):
        option = self.get_current_option()
        old_value = option.get_value()
        option.move_right()
        return option.get_value() != old_value

    def move_next(self):
        option = self.get_current_option()
        old_value = option.get_value()
        option.move_next()
        return option.get_value() != old_value
