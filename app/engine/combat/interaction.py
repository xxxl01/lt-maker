import sys
from typing import Iterator

from app.utilities import utils

from app.engine import item_system, skill_system, battle_animation
from app.engine.game_state import game
from app.engine.input_manager import get_input_manager

from app.engine.combat.simple_combat import SimpleCombat
from app.engine.combat.map_combat import MapCombat
from app.engine.combat.base_combat import BaseCombat
from app.engine.combat.animation_combat import AnimationCombat
from app.engine import config as cf

from app.engine.objects.unit import UnitObject
from app.engine.objects.item import ItemObject

def _animation_defender(attacker: UnitObject, target: tuple,
                        force_animation=False, force_no_animation=False):
    defender = game.board.get_unit(target)
    if not defender or defender is attacker or force_no_animation:
        return None

    setting = cf.SETTINGS['animation']
    wanted = (setting == 'Always' or
              (setting == 'Your Turn' and attacker.team == 'player') or
              (setting == 'Combat Only' and skill_system.check_enemy(attacker, defender)))
    toggle_anim = get_input_manager().is_pressed('START')
    if force_animation or wanted != toggle_anim:
        return defender
    return None


def has_animation(attacker: UnitObject, item: ItemObject, main_target: tuple,
                  force_animation=False, force_no_animation=False) -> bool:
    defender = _animation_defender(attacker, main_target, force_animation, force_no_animation)
    if not defender:
        return False

    distance = utils.calculate_distance(attacker.position, defender.position) if attacker.position and defender.position else 1
    attacker_anim = battle_animation.resolve_battle_anim(attacker, item, distance)
    defender_anim = battle_animation.resolve_battle_anim(defender, defender.get_weapon(), distance)
    return bool(attacker_anim and defender_anim)


def preload_battle_animations(attacker: UnitObject, item: ItemObject, target: tuple) -> Iterator[None]:
    """Warm one combatant at a time while the player is choosing a target."""
    if sys.platform == 'emscripten':
        # A sheet may still be downloading. Looking at a target should never force a fetch.
        return
    main_target, splash = item_system.splash(attacker, item, target)
    if not main_target or splash:
        return
    defender = _animation_defender(attacker, main_target)
    if not defender:
        return

    distance = utils.calculate_distance(attacker.position, defender.position) if attacker.position and defender.position else 1
    battle_animation.preload_battle_anim(attacker, item, distance)
    yield
    battle_animation.preload_battle_anim(defender, defender.get_weapon(), distance)
    yield


def engage(attacker: UnitObject, positions: list, main_item: ItemObject, skip: bool = False, script: list = None,
           total_rounds: int = 1, force_animation: bool = False, force_no_animation: bool = False, arena_combat: bool = False):
    """
    Builds the correct combat controller for this interaction

    Targets each of the positions in "positions" with the item
    Determines what kind of combat (Simple, Map, or Animation), should be used for this kind of interaction
    "positions" is a list. The subelements of positions can also be a list, if the item is a multitargeting item
    """
    target_positions = []
    main_targets = []
    splashes = []
    if main_item.sequence_item:
        items = main_item.subitems
    else:
        items = [main_item]

    multitarget_items = items[:]
    for idx, position in enumerate(positions):
        item = items[idx]

        if isinstance(position, list):  # Treat multi-target like sequence item
            for pos in position:
                main_target, splash = item_system.splash(attacker, item, pos)
                target_positions.append(pos)
                main_targets.append(main_target)
                splashes.append(splash)

            # To separate out each instance of the multi-target item so that
            # each positional target pretends to be it's own item-target pair for the next combat.
            # Earlier multi-target items are already expanded, so this item sits where its first target does
            first_target_idx = len(target_positions) - len(position)
            multitarget_items[first_target_idx:first_target_idx] = [item] * (len(position) - 1)

        elif position:
            main_target, splash = item_system.splash(attacker, item, position)
            target_positions.append(position)
            main_targets.append(main_target)
            splashes.append(splash)

        else:  # Using an item in the base/prep
            target_positions.append(None)
            main_targets.append(None)
            splashes.append([])

    # To account for any multitarget items that have been duplicated in the preceding for loop
    items = multitarget_items

    if target_positions[0] is None:
        # If we are targeting None, (which means we're in base using an item)
        combat = BaseCombat(attacker, main_item, attacker, script, total_rounds)
    elif skip:
        # If we are skipping
        combat = SimpleCombat(attacker, main_item, items, target_positions, main_targets, splashes, script, total_rounds)
        game.highlight.remove_highlights()
    # If more than one target position or more than one item being used, cannot use animation combat
    elif len(positions) > 1 or len(items) > 1:
        combat = MapCombat(attacker, main_item, items, target_positions, main_targets, splashes, script, total_rounds)
    # If affecting more than one target, cannot use animation combat
    elif not main_targets[0] or splashes[0]:
        combat = MapCombat(attacker, main_item, items, target_positions, main_targets, splashes, script, total_rounds)
    elif has_animation(attacker, item, main_target, force_animation, force_no_animation):
        defender = game.board.get_unit(main_target)
        def_item = defender.get_weapon()
        combat = AnimationCombat(attacker, item, defender, def_item, script, total_rounds, arena_combat)
    else:
        combat = MapCombat(attacker, main_item, items, target_positions, main_targets, splashes, script, total_rounds)
    return combat

def choose_targets(unit: UnitObject, target: tuple, item: ItemObject) -> list:
    """
    Fills out the targets of an item used against the single position `target`,
    in the shape `engage` takes: one entry per item (or sequence subitem), a list
    of positions for a multi-target item. Without `allow_same_target` (checked on
    the sequence item itself for its subitems, as the player's targeting does),
    each further target is the valid target closest to `target` not yet chosen,
    and an item takes fewer targets than it could when no more are left.
    """
    subitems = item.subitems if item.sequence_item else [item]
    allow_same_target = item_system.allow_same_target(unit, item)
    chosen = []
    targets = []
    for subitem in subitems:
        num_targets = item_system.num_targets(unit, subitem)
        if allow_same_target:
            positions = [target] * num_targets
        elif num_targets == 1 and target not in chosen:
            positions = [target]
        else:
            unused = game.target_system.get_valid_targets(unit, subitem) - set(chosen)
            if target not in chosen:
                unused.add(target)
            closest = sorted(unused, key=lambda pos: (utils.calculate_distance(target, pos), pos))
            # A sequence subitem with no unused target left falls back on the main target
            positions = closest[:num_targets] or [target]
        chosen += positions
        targets.append(positions if len(positions) > 1 else positions[0])
    return targets

def start_combat(unit: UnitObject, target: tuple, item: ItemObject, skip: bool = False,
                 ai_combat: bool = False, event_combat: bool = False, script: list = None,
                 total_rounds: int = 1, arena: bool = False, force_animation: bool = False, 
                 force_no_animation: bool = False):
    """
    Target is a position tuple
    """
    targets = choose_targets(unit, target, item)

    # State change happens first, so if anything changes state during 
    # initialization of combat, that will happen before combat really
    # starts
    game.state.change('combat')
    combat = engage(
        unit, targets, item, skip=skip, script=script, total_rounds=total_rounds,
        arena_combat=arena, force_animation=force_animation, force_no_animation=force_no_animation)
    combat.ai_combat = ai_combat  # Must mark this so we can come back!
    combat.event_combat = event_combat  # Must mark this so we can come back!
    combat.arena_combat = arena
    game.combat_instance.append(combat)
