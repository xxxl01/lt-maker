'''
Plays the Prologue of the sample project, default.ltproj, through the real
engine: its intro, both turns, every event it triggers and the win. What
breaks the engine broadly, or breaks the sample project, breaks this first
'''
from unittest.mock import patch

from app.tests.engine_harness import EngineHarness, diff_saves, logged_errors_fail, shared_with_game
from app.data.resources.resources import RESOURCES
from app.engine import battle_animation, config, engine
from app.engine.combat import interaction
from app.engine.combat.animation_combat import AnimationCombat
from app.engine.sound import MUSIC
from app.tests.test_turnwheel import TurnwheelTestCase

PROJECT = 'default.ltproj'
# The Prologue: Eirika (4, 5) and Seth (4, 4), Seth already hurt by the
# intro, against the fighters 101 (9, 6) and 102 (8, 6), and O'Neill, the boss,
# guarding (10, 8)
LEVEL = '0'

def play_turn_1(harness: EngineHarness):
    '''
    The intro plays, Seth kills 102, Eirika waits, and in the enemy phase 101
    attacks Seth and dies, which leaves O'Neill alone
    '''
    harness.start_level(LEVEL)
    harness.run_until_state('free', 5000)
    harness.attack('Seth', (8, 5), 5000)
    harness.wait('Eirika', (6, 5))
    harness.run_until_player_turn(2, 10000)

def defeat_oneill(harness: EngineHarness):
    '''
    Seth fights O'Neill, who speaks, and kills him: the level is won, its
    outro plays, and the game asks to save before the next chapter
    '''
    harness.move_unit('Seth', (10, 7))
    harness.choose('Attack')
    harness.run_until_state('weapon_choice')
    harness.press('SELECT')
    harness.run_until_state('combat_targeting')
    harness.press('SELECT')
    harness.run_until_state('title_save', 10000)

class DefaultProjectTests(TurnwheelTestCase):
    project = PROJECT

    def setUp(self):
        super().setUp()
        self.harness.click_through_events = True

    def test_the_prologue_plays_to_its_end(self):
        with logged_errors_fail():
            play_turn_1(self.harness)
            self.assertEqual(["O'Neill"], [unit.nid for unit in self.harness.game.get_enemy_units()])
            defeat_oneill(self.harness)
        self.assertTrue(self.harness.game.get_unit("O'Neill").dead)

    def test_result_labels_float_and_fade_as_whole_words(self):
        from app.engine.animations import Animation, MapAnimation
        for kind, name, full_frame in (
                (Animation, 'MissBlue', 19), (Animation, 'NoDamageRed', 24),
                (Animation, 'GlancingHitGreen', 24), (MapAnimation, 'MapMiss', 9),
                (MapAnimation, 'MapNoDamage', 8), (MapAnimation, 'MapGlancingHit', 8)):
            with self.subTest(name=name):
                resource = RESOURCES.animations.get(name)
                label = kind(resource, (0, 0))
                def image_frame():
                    x, y = label.image.get_offset()
                    return y // label.height * label.frame_x + x // label.width

                self.assertEqual(full_frame, image_frame())
                label.position = (12, 12)
                resting_bounds = label.image.get_bounding_rect().move(*label.position)

                def draw_at(elapsed):
                    surface = engine.create_surface((label.width + 24, label.height + 24), transparent=True)
                    with patch.object(engine, 'get_time', return_value=label.first_update + elapsed):
                        label.draw(surface)
                    bounds = surface.get_bounding_rect()
                    opacity = max((surface.get_at((x, y)).a
                                   for x in range(bounds.left, bounds.right)
                                   for y in range(bounds.top, bounds.bottom)), default=0)
                    return bounds, opacity

                entry, entry_alpha = draw_at(0)
                rising, rising_alpha = draw_at(45)
                settled, settled_alpha = draw_at(120)
                exit_bounds, exit_alpha = draw_at(label.label_duration - 75)
                self.assertEqual(resting_bounds, settled)
                self.assertEqual(resting_bounds.move(0, 4), entry)
                self.assertLess(settled.y, rising.y)
                self.assertLess(rising.y, entry.y)
                self.assertLess(exit_bounds.y, settled.y)
                self.assertEqual(exit_bounds.size, settled.size)
                self.assertTrue(0 < entry_alpha < rising_alpha < settled_alpha)
                self.assertTrue(0 < exit_alpha < settled_alpha)
                self.assertEqual(0, draw_at(label.label_duration)[1])

                for _ in range(sum(resource.frame_times) - 1):
                    self.assertFalse(label.update())
                    self.assertEqual(full_frame, image_frame())
                self.assertTrue(label.update())

    def test_opening_backgrounds_are_read_only_during_loading(self):
        h = self.harness
        config.SETTINGS['debug'] = 1  # Enables the global BlackBackground event.
        h.start_level(LEVEL)
        panoramas = [RESOURCES.panoramas.get(nid) for nid in ('BlackBackground', 'Forest')]
        reads = []
        image_load = engine.image_load

        def track_load(path, *args, **kwargs):
            if path in (panorama.full_path for panorama in panoramas):
                reads.append((path, h.state))
            return image_load(path, *args, **kwargs)

        with patch.object(engine, 'image_load', side_effect=track_load):
            h.run_until_state('free', 5000)
        self.assertCountEqual(reads, [(p.full_path, 'start_level_asset_loading') for p in panoramas])
        for panorama in panoramas:
            self.assertTrue(panorama.images)
            self.assertIsNone(panorama.preloaded_image)

    def test_level_loading_preloads_the_title_and_game_over_songs(self):
        h = self.harness
        h.start_level(LEVEL)
        h.run_until_state('free', 5000)
        self.assertIsNotNone(MUSIC['Main Theme'])
        self.assertIsNotNone(MUSIC['Game Over'])

    def test_first_animated_combat_uses_frames_prepared_during_targeting(self):
        config.SETTINGS['animation'] = 'Always'
        h = self.harness
        h.start_level(LEVEL)
        h.run_until_state('free', 5000)
        self.assertIsNotNone(RESOURCES.animations.get('HitSpark').image)
        h.move_unit('Seth', (8, 5))
        h.choose('Attack')
        h.run_until_state('weapon_choice')
        h.press('SELECT')
        h.run_until_state('combat_targeting')
        h.step(2)

        target = h.game.cursor.position
        attacker = h.game.cursor.cur_unit
        item = h.game.memory['item']
        with patch.object(battle_animation.BattleAnimation, 'get_anim') as get_anim:
            self.assertTrue(interaction.has_animation(attacker, item, target))
            get_anim.assert_not_called()

        apply = battle_animation.BattleAnimation.apply_palette
        with patch.object(battle_animation.BattleAnimation, 'apply_palette', autospec=True,
                          side_effect=apply) as apply_palette:
            h.press('SELECT')
            self.assertIsInstance(h.game.memory['current_combat'], AnimationCombat)
            h.run_until_state('free', 5000)
            apply_palette.assert_not_called()

    def test_a_loaded_game_plays_out_the_same(self):
        '''A save after Seth's first combat, loaded straight back, changes nothing that follows'''
        with logged_errors_fail():
            play_turn_1(self.harness)
            straight_through, _ = self.harness.game.save()

            self.harness.start_level(LEVEL)
            self.harness.run_until_state('free', 5000)
            self.harness.attack('Seth', (8, 5), 5000)
            self.harness.round_trip()
            self.harness.run_until_state('free')
            self.harness.wait('Eirika', (6, 5))
            self.harness.run_until_player_turn(2, 10000)
            with_a_load, _ = self.harness.game.save()

            for s_dict in (straight_through, with_a_load):
                # Counts frames, and the cursor walks a different route after a load
                del s_dict['playtime']
                # FreeState.begin marks the end of an action group every time it
                # begins, and it begins again on load
                del s_dict['action_log']
            self.assertEqual([], diff_saves(straight_through, with_a_load))
            defeat_oneill(self.harness)

    def test_a_save_shares_nothing_with_the_game(self):
        '''The Prologue has overworlds and speak styles, which testing_proj's saves leave empty'''
        play_turn_1(self.harness)
        s_dict, _ = self.harness.game.save()
        self.assertEqual([], shared_with_game(s_dict, self.harness.game))

    def test_the_turnwheel_runs_back_through_the_first_turn(self):
        with logged_errors_fail():
            self.assertTurnwheelUndoesAndRedoes(lambda: play_turn_1(self.harness))
