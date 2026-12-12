import unittest
from unittest.mock import patch

import pygame

from app.data.database.database import DB
from app.engine import config as cf
from app.engine import driver, engine
from app.engine.input_manager import get_input_manager
from app.tests.engine_harness import EngineTestCase

class GameSpeedTests(EngineTestCase):
    '''The SPEED button (Tab, or the right stick on a pad) steps the game through x1 to x4'''

    def press(self, *buttons: str):
        '''Presses and releases buttons together. What the frame's state got as its event'''
        inp = get_input_manager()
        event = inp.process_input([pygame.event.Event(engine.KEYDOWN, key=cf.SETTINGS['key_' + button]) for button in buttons])
        self.speed = driver.update_game_speed(inp, self.speed)
        inp.process_input([pygame.event.Event(engine.KEYUP, key=cf.SETTINGS['key_' + button]) for button in buttons])
        return event

    def setUp(self):
        super().setUp()
        self.speed = 1

    def test_steps_through_x1_to_x4_and_back(self):
        speeds = []
        for _ in range(5):
            self.press('SPEED')
            speeds.append(self.speed)
        self.assertEqual([2, 3, 4, 1, 2], speeds)

    def test_stays_at_x1_if_the_game_does_not_allow_it(self):
        constant = DB.constants.get('speed_up')
        self.addCleanup(setattr, constant, 'value', constant.value)
        constant.value = False
        self.press('SPEED')
        self.assertEqual(1, self.speed)

    def test_never_an_event_for_a_state(self):
        self.assertIsNone(self.press('SPEED'))
        self.assertEqual('SELECT', self.press('SPEED', 'SELECT'))
        self.assertEqual('RIGHT', self.press('RIGHT', 'SPEED'))

class PlanUpdatesTests(unittest.TestCase):
    '''How many updates a frame of real time gets'''

    def run_frames(self, frame_times: list, update_ms: float = 1, game_speed: int = 1) -> list:
        '''The updates each frame ran, for frames that took frame_times of real time'''
        behind = engine.FRAME_MS  # As driver.run starts
        updates = []
        for frame_ms in frame_times:
            num_updates, behind = driver.plan_updates(behind, update_ms, game_speed)
            updates.append(num_updates)
            behind += frame_ms
        return updates

    def test_one_update_a_frame_on_time(self):
        self.assertEqual([1] * 60, self.run_frames([16, 17, 17] * 20))

    def test_catches_up_after_a_slow_frame(self):
        self.assertEqual([1, 1, 2, 1, 1], self.run_frames([17, 34, 17, 17, 17]))

    def test_catches_up_at_most_one_frame(self):
        # A long hitch is dropped rather than run as a burst of updates
        self.assertEqual([1, 1, 2, 2, 1, 1], self.run_frames([17, 500, 17, 17, 17, 17]))

    def test_no_catching_up_if_two_updates_do_not_fit_a_frame(self):
        self.assertEqual([1, 1, 1, 1], self.run_frames([17, 34, 34, 34], update_ms=10))

    def test_sped_up_runs_that_many_updates_and_never_catches_up(self):
        self.assertEqual([4, 4, 4], self.run_frames([17, 100, 17], update_ms=30, game_speed=4))

class ManualClock:
    def __init__(self):
        self.now = 0
        self.sleep_calls = []
        self.overshoot_ns = 0

    def perf_counter_ns(self):
        return self.now

    def sleep(self, seconds):
        self.sleep_calls.append(seconds)
        self.now += round(seconds * 1_000_000_000) + engine.Clock.SPIN_NS + self.overshoot_ns


class FrameClockTests(unittest.TestCase):
    def setUp(self):
        self.time = ManualClock()
        patcher = patch.object(engine, 'time', self.time)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.clock = engine.Clock()

    def test_small_overshoots_do_not_shift_the_schedule(self):
        self.time.overshoot_ns = 200_000
        self.clock.tick()
        self.time.overshoot_ns = 100_000
        self.clock.tick()

        self.assertEqual(2 * engine.Clock.FRAME_NS + 100_000, self.time.now)

    def test_long_hitch_restarts_the_schedule_without_a_burst(self):
        self.time.now = 500_000_000
        self.assertEqual(500, self.clock.tick())
        self.assertEqual([], self.time.sleep_calls)
        self.assertAlmostEqual(engine.FRAME_MS, self.clock.tick(), places=5)

    def test_measuring_for_the_async_loop_does_not_wait(self):
        self.time.now = 7_250_000
        self.assertEqual(7.25, self.clock.measure())
        self.assertEqual([], self.time.sleep_calls)


if __name__ == '__main__':
    unittest.main()
