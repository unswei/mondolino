import multiprocessing as mp
import os
import time
import unittest
from types import SimpleNamespace

from example import Scout, chase
from players import start_players


calls = 0


def identify(view):
    global calls
    calls += 1
    return os.getpid(), calls, view.pop()


def delayed(view):
    seconds, value = view
    time.sleep(seconds)
    return 0, value, 0


def broken(view):
    raise ValueError("bad player")


def invalid(view):
    return 0, float("nan"), 0


class Concurrent:
    def __init__(self, barrier):
        self.barrier = barrier

    def __call__(self, view):
        self.barrier.wait(timeout=3)
        return 0, view, 0


class SlowStart:
    def __init__(self):
        time.sleep(30)

    def __call__(self, view):
        return 0, 0, 0


class PlayerTests(unittest.TestCase):
    def setUp(self):
        self.existing = set(mp.active_children())

    def tearDown(self):
        self.assertFalse(set(mp.active_children()) - self.existing)

    def test_independent_processes_and_persistent_memory(self):
        views = [[1], [2]]
        with start_players([identify, identify]) as decide:
            first = decide(views)
            second = decide(views)
            self.assertEqual(views, [[1], [2]])
            self.assertEqual(len({os.getpid(), first[0][0], first[1][0]}), 3)
            for i, (pid, count, value) in enumerate(first):
                self.assertEqual((count, value), (1, i + 1))
                self.assertEqual(second[i], (pid, 2, i + 1))
            self.assertEqual(decide.missed, ())
        self.assertEqual(calls, 0)

    def test_example_and_roster_order(self):
        with start_players([Scout, chase, Scout]) as decide:
            with self.assertRaisesRegex(ValueError, "Expected 3 views"):
                decide([None])
            decide(SimpleNamespace(ball=b) for b in [1-1j, None, 1+1j])
            self.assertEqual(decide([SimpleNamespace(ball=None)] * 3),
                             [(-1, 0, 0), (1, 0, 0), (1, 0, 0)])

    def test_both_players_can_act_before_either_replies(self):
        barrier = mp.get_context("spawn").Barrier(2)
        with start_players([Concurrent(barrier), Concurrent(barrier)]) as decide:
            self.assertEqual(decide([.2, .3]), [(0, .2, 0), (0, .3, 0)])

    def test_late_reply_is_discarded_and_player_recovers(self):
        with start_players([delayed, delayed], timeout=0.1) as decide:
            self.assertEqual(decide([(.5, .1), (0, .2)]), [(0, 0, 0), (0, .2, 0)])
            self.assertEqual(decide.missed, (0,))
            self.assertEqual(decide([(0, .3), (0, .4)]), [(0, 0, 0), (0, .4, 0)])
            time.sleep(.55)
            self.assertEqual(decide([(0, .5), (0, .6)]), [(0, .5, 0), (0, .6, 0)])
            self.assertEqual(decide.missed, ())

    def test_stop_a_stuck_player(self):
        with start_players([delayed], timeout=.05) as decide:
            self.assertEqual(decide([(30, 1)]), [(0, 0, 0)])

    def test_startup_deadline(self):
        with self.assertRaisesRegex(TimeoutError, "still starting"):
            with start_players([SlowStart], startup_timeout=.1):
                self.fail("The player is still initialising")

    def test_errors_identify_the_player(self):
        for player, message in [(broken, "bad player"), (invalid, "finite")]:
            with self.subTest(player=player):
                with self.assertRaisesRegex(RuntimeError, "(?s)Player 1.*" + message):
                    with start_players([identify, player]) as decide:
                        decide([[1], None])


if __name__ == "__main__":
    unittest.main()
