import base64
import json
import struct
import unittest
from cmath import rect
from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory

from demo import encode, play
from example import chase, support
from mondolino import HZ, RESTART_TICKS, X, Y, ZONE, Match
from players import start_players

IDLE = (0, 0, 0)


def game(teams=(1, 1), seconds=600):
    m = Match(teams, seconds)
    m.reset(7)
    return m


def open_play():
    m = game()
    for _ in range(RESTART_TICKS):
        m.step([IDLE]*2)
    return m


class FootballTests(unittest.TestCase):
    def test_only_local_information(self):
        m = game()
        a, b = m.players
        a.pos, a.face, a.vel = 0j, 1j, 1+2j
        m.ball, b.pos = 2-4j, -5j
        view = m.observe(a)
        self.assertIsNone(view.ball)
        self.assertEqual(view.players, ())
        self.assertEqual(view.velocity, 2-1j)
        self.assertIn((Y-Y*1j, Y+Y*1j), view.lines)  # Both endpoints were outside.
        m.ball, b.pos = -5-3j, -6j
        self.assertEqual(view, m.observe(a))
        m.ball, b.pos = -2+4j, 2j
        self.assertEqual(m.observe(a).ball, 4+2j)
        self.assertEqual(m.observe(a).players, ((1, 1, 2+0j),))
        self.assertIsNone(view.ball)

    def test_action_validation_before_motion(self):
        m = game()
        start = m.views()
        for bad in [[IDLE], [IDLE, (0, float('nan'), 0)]]:
            with self.assertRaises(ValueError):
                m.step(bad)
            self.assertEqual(start, m.views())
        self.assertEqual(m.step([(2, 2, -1)]*2), game().step([(1, 1, 0)]*2))

    def test_opposing_kicks_cancel(self):
        m = open_play()
        for p, side in zip(m.players, (1, -1)):
            p.pos, p.face = -.8*side, side
        m.step([(0, 0, 1)]*2)
        self.assertAlmostEqual(abs(m.ball_v), 0)

    def test_fast_contact_and_rebound(self):
        m = game((1, 0))
        m.players[0].pos = .8
        m.ball_v = 16
        m.step([IDLE])
        self.assertLess(m.ball_v.real, 0)
        m.ball, m.ball_v = X-.1+4j, 16
        self.assertIsNone(m.step([IDLE])[1])
        self.assertLess(m.ball.real, X)
        self.assertLess(m.ball_v.real, 0)

    def test_stopped_ball_and_blocked_player(self):
        m = game((1, 0))
        p = m.players[0]
        p.pos, p.face = 12j, 1j
        m.ball_v = .04
        m.step([(0, 1, 0)])
        stopped = m.ball
        for _ in range(10):
            m.step([IDLE])
        self.assertAlmostEqual(p.vel, 0j)
        self.assertEqual((m.ball_v, m.ball), (0j, stopped))

    def test_chaser_escapes_corner_and_orbit(self):
        for corner in (True, False):
            m = game((1, 0))
            p = m.players[0]
            if corner:
                m.ball = complex(X - .05, Y - .05)
                p.face = rect(1, pi/4)
                p.pos = m.ball - 2*p.face
            else:
                p.pos, p.vel, p.face = -1j, 5, 1
            initial = m.ball
            for _ in range(30):
                m.step([chase(m.observe(p))])
                if abs(m.ball - initial) > 1.5:
                    break
            self.assertGreater(abs(m.ball - initial), 1.5)

    def test_mirrored_contest(self):
        def contest(sign):
            m = open_play()
            m.ball_v = sign * (1+.5j)
            for p, x in zip(m.players, (-1, 1)):
                p.face = -sign*x
                p.pos = sign*x*.75
            m.step([(0, 1, 1), (0, 1, .6)])
            return m.ball*sign, m.ball_v*sign
        for a, b in zip(contest(1), contest(-1)):
            self.assertAlmostEqual(a, b)

    def test_goal_restart_and_final_tick(self):
        m = game(seconds=.2)
        for i, side in enumerate((1, -1)):
            m.ball, m.ball_v = (X-.2)*side, 14*side
            views, goal, done = m.step([IDLE]*2)
            self.assertEqual(goal.team, i)
            self.assertAlmostEqual(goal.ball.real, X*side)
            self.assertAlmostEqual(goal.at, i + .2*HZ/14)
            self.assertEqual(done, i == 1)
            self.assertEqual(views[0].kickoff, not done)
            if not done:
                self.assertEqual(views[0].play_mode, "kick_off_right")
            self.assertEqual(m.ball, goal.ball if done else 0)
        self.assertEqual(m.score, (1, 1))
        with self.assertRaises(RuntimeError):
            m.step([IDLE]*2)

    def test_full_time(self):
        m = game((1, 0))
        for _ in range(600*HZ):
            views, goal, done = m.step([IDLE])
        self.assertTrue(done)
        self.assertEqual((views[0].tick, m.score, m.ball), (6000, (0, 0), 0j))

    def test_trace_replays_without_policies(self):
        with TemporaryDirectory() as folder:
            trace, replay = Path(folder)/"game.jsonl", Path(folder)/"game.html"
            m = game(seconds=30)
            play(m, lambda v: [chase(v[0]), support(v[1])], 7, replay, trace)
            html = replay.read_text()
            data = json.JSONDecoder().raw_decode(html.split("goals} = ", 1)[1])[0]
            frames = base64.b64decode(data["frames"])
            rows = iter(map(json.loads, trace.read_text().splitlines()))
            header = next(rows)
            self.assertEqual(header["version"], 2)
            self.assertEqual((header["zone"], header["restart_ticks"]), (ZONE, 10*HZ))
            views = m.reset(header["seed"])
            events, lost, modes = [], set(), []
            self.assertTrue(all(v.ball is not None for v in views))
            for t in range(m.ticks + 1):
                lost.update(i for i, v in enumerate(views) if v.ball is None)
                row = next(rows)
                if not modes or modes[-1][1] != m.play_mode:
                    modes.append([t, m.play_mode])
                self.assertTrue(all(v.play_mode == m.play_mode for v in views))
                self.assertEqual(row["views"], json.loads(encode(views)))
                self.assertEqual(row["poses"], json.loads(encode(m.poses())))
                self.assertEqual(complex(*row["ball_v"]), m.ball_v)
                self.assertEqual(frames[18*t+10], int(views[0].ball is not None))
                x, y = struct.unpack_from("<hh", frames, 18*t)
                self.assertLess(abs(complex(x, y)/1000 - m.ball), .001)
                if t < m.ticks:
                    views, goal, done = m.step(row["actions"])
                    if goal:
                        events.append((goal.at, goal.team))
                    self.assertEqual(row["goal"], json.loads(encode(goal)))
                    self.assertEqual(row["done"], done)
            self.assertTrue(events)
            self.assertEqual(data["modes"], modes)
            self.assertTrue(any(mode.startswith("kick_in") for _, mode in modes))
            self.assertEqual(lost, {0, 1})
            self.assertEqual(events, [(g[0], g[1]) for g in data["goals"]])
            self.assertTrue(row["done"])
            self.assertIsNone(next(rows, None))

    def test_player_processes_receive_real_views(self):
        m = game()
        with start_players([chase, support]) as decide:
            for _ in range(10):
                a, b = m.views()
                actions = decide([a, b])
                self.assertEqual(actions, [chase(a), support(b)])
                m.step(actions)
