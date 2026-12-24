import unittest

from mondolino import HZ, X, Y, ZONE, Match

IDLE = (0, 0, 0)
KICK = (0, 0, 1)


class RestartTests(unittest.TestCase):
    def test_kickoff_excludes_opponents_until_a_real_touch(self):
        for seed, side in [(49, 0), (7, 1)]:
            m = Match((1, 1))
            views = m.reset(seed)
            mode = ("kick_off_left", "kick_off_right")[side]
            self.assertEqual([v.play_mode for v in views], [mode] * 2)
            taker, opponent = m.players[side], m.players[1-side]
            actions = [KICK, KICK]  # Out-of-reach kicks do nothing.
            actions[1-side] = (0, 1, 1)
            for _ in range(20):
                views, _, _ = m.step(actions)
                self.assertGreaterEqual(abs(opponent.pos), ZONE)
                self.assertEqual((m.play_mode, m.ball), (mode, 0j))
                self.assertFalse(views[0].kickoff)
            taker.pos = -.8 * taker.face
            m.step(actions)
            self.assertEqual((m.play_mode, m.last_touch), ("play", side))
            self.assertGreater(abs(m.ball_v), 0)
            self.assertLess(abs(opponent.pos), ZONE)

    def test_last_touch_and_kick_in_on_either_line(self):
        for seed, side, sign in [(49, 0, 1), (7, 1, -1)]:
            m = Match((1, 1))
            m.reset(seed)
            p = m.players[side]
            p.pos, p.face = -.8j * sign, 1j * sign
            m.step([KICK]*2)
            for _ in range(20):
                views, goal, _ = m.step([IDLE]*2)
                if m.restart_team is not None:
                    break
            self.assertIsNone(goal)
            self.assertEqual([v.play_mode for v in views], [("kick_in_right", "kick_in_left")[side]] * 2)
            self.assertEqual(m.restart_team, 1-side)
            self.assertAlmostEqual(m.ball, Y * sign * 1j)
            self.assertEqual(m.ball_v, 0j)
            # An outward kick directly from the line still puts the ball into play.
            taker = m.players[1-side]
            taker.pos, taker.face = m.ball - .8j * sign, 1j * sign
            m.step([KICK]*2)
            self.assertEqual(m.play_mode, "play")
            self.assertLess(abs(m.ball.imag), Y)
            self.assertEqual(m.last_touch, 1-side)

    def test_deflection_before_exit_and_kick_in_by_contact(self):
        m = Match((1, 1))
        m.reset(49)
        a, b = m.players
        a.pos, a.face = -.8j, 1j
        m.step([KICK, IDLE])
        self.assertEqual(m.last_touch, 0)
        m.ball, m.ball_v = 10.95j, 0j
        b.pos, b.face = 10.4j, 1j
        m.step([IDLE]*2)
        self.assertEqual((m.last_touch, m.play_mode), (1, "kick_in_left"))
        self.assertGreaterEqual(abs(b.pos - m.ball), ZONE)
        self.assertEqual(b.vel, 0j)
        a.pos, a.face = m.ball + .65j, -1j
        m.step([(0, 1, 0), IDLE])
        self.assertEqual((m.play_mode, m.last_touch), ("play", 0))
        self.assertLess(m.ball.imag, Y)

    def test_zone_expires_after_exactly_ten_seconds_from_each_restart(self):
        m = Match((1, 1))
        m.reset(7)
        for mode in ("kick_off_right", "kick_in_right"):
            if mode == "kick_in_right":
                m._restart("kick_in", 1, 11j)
            blocker = m.players[0]
            blocker.pos, blocker.face = m.ball - 3j, 1j
            for _ in range(10 * HZ):
                self.assertEqual(m.play_mode, mode)
                m.step([(0, 1, 1), IDLE])
                self.assertGreaterEqual(abs(blocker.pos - m.ball), ZONE)
            self.assertEqual(m.play_mode, "play")
            m.step([(0, 1, 0), IDLE])
            self.assertLess(abs(blocker.pos - m.ball), ZONE)

    def test_corner_projection_and_diagonal_crossing(self):
        m = Match((1, 1))
        m.reset(49)
        a, b = m.players
        m.ball, m.ball_v = complex(X-.05, Y-.1), 6+8j
        a.pos = complex(X+.6, Y+.6)
        m._touch(1, 0)
        m.step([IDLE]*2)
        self.assertAlmostEqual(m.ball, complex(X-.025, Y))
        self.assertGreaterEqual(abs(a.pos - m.ball), ZONE)
        self.assertLessEqual(abs(a.pos.real), X+1)
        self.assertLessEqual(abs(a.pos.imag), Y+1)
        self.assertEqual(m.restart_team, b.team)

    def test_single_team_practice_never_waits_for_an_absent_side(self):
        for side in (0, 1):
            m = Match((1-side, side))
            m.reset(7)
            self.assertEqual(m.restart_team, side)
            m.players[0].pos, m.players[0].face = -.8j, 1j
            m.step([KICK])
            for _ in range(15):
                m.step([IDLE])
            self.assertEqual(m.restart_team, side)
