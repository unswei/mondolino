"""A football match in metres, seconds and complex vectors. Team 0 attacks right."""

from cmath import phase, rect
from collections import namedtuple
from dataclasses import dataclass
from itertools import combinations
from math import copysign, isfinite, pi
from random import Random

HZ = 10
X, Y, GOAL = 18, 11, 3           # Half-length, half-width and half a goal
R, BALL = 0.45, 0.18
TURN = pi / 8
View = namedtuple("View", "team shirt tick score kickoff velocity ball players posts lines")
Goal = namedtuple("Goal", "team ball poses at")

corners = (X+Y*1j, -X+Y*1j, -X-Y*1j, X-Y*1j)
circle = tuple(rect(3, i*pi/8) for i in range(16))
LINES = [(Y*1j, -Y*1j)]
for ring in (corners, circle):
    LINES.extend(zip(ring, ring[1:] + ring[:1]))
for x in (-X, X):
    box = [complex(u, v) for u, v in ((x, -5), (x*2/3, -5), (x*2/3, 5), (x, 5))]
    LINES.extend(zip(box, box[1:]))
POSTS = [(side, complex(x, y)) for side, x in enumerate((-X, X)) for y in (-GOAL, GOAL)]


def visible(z):
    return z.real >= abs(z.imag)  # 90 degrees, forward + left * 1j


def markings(pos, rotation):
    """Clip each segment to both half-planes of the player's view."""
    for start, end in LINES:
        a, b = (start - pos) * rotation, (end - pos) * rotation
        for sign in (1, -1):
            u = a.real + sign * a.imag
            v = b.real + sign * b.imag
            if u < 0 and v < 0:
                break
            if u < 0:
                a += (b - a) * (u / (u - v))
            elif v < 0:
                b += (a - b) * (v / (v - u))
        else:
            if abs(b - a) > 1e-9:
                yield a, b


def limit(z, speed):
    length = abs(z)
    return z if length <= speed else z * (speed / length)


@dataclass
class Player:
    team: int
    shirt: int
    pos: complex
    face: complex
    vel: complex = 0j


class Match:
    def __init__(self, teams=(3, 3), seconds=600):
        self.teams = tuple(teams)
        self.ticks = round(seconds * HZ)
        if len(self.teams) != 2 or not all(type(n) is int and 0 <= n <= 11 for n in self.teams):
            raise ValueError("Supply two integer team sizes from 0 to 11")
        if not sum(self.teams) or self.ticks < 1:
            raise ValueError("A match needs at least one player and one tick")

    def reset(self, seed=0):
        self.rng = Random(seed)
        self.tick, self.score = 0, (0, 0)
        self._start(self.rng.randrange(2))
        return self.views()

    def _start(self, first):
        self.ball = self.ball_v = 0j
        self.kickoff = True
        self.players = []
        for team, size in enumerate(self.teams):
            sign = 1 - 2 * team
            for i in range(size):
                # A striker, then rows of up to four additional players.
                x, y = (2 if team == first else 4), 0
                if i:
                    row, col = divmod(i - 1, 4)
                    count = min(4, size - 1 - 4 * row)
                    x, y = 7 + 4 * row, Y * (2 * col + 1 - count) / count
                pos = sign * complex(-x, y + self.rng.uniform(-1, 1))
                self.players.append(Player(team, i + 1, pos, -pos / abs(pos)))

    def observe(self, p):
        rot = p.face.conjugate()
        ball = (self.ball - p.pos) * rot
        others = tuple((q.team, q.shirt, z) for q in self.players
                       if q is not p and visible(z := (q.pos - p.pos) * rot))
        posts = tuple((side == p.team, z) for side, point in POSTS
                      if visible(z := (point - p.pos) * rot))
        return View(p.team, p.shirt, self.tick, self.score, self.kickoff, p.vel * rot,
                    ball if visible(ball) else None, others, posts, tuple(markings(p.pos, rot)))

    def views(self):
        return tuple(self.observe(p) for p in self.players)

    def poses(self):
        return tuple((p.pos.real, p.pos.imag, phase(p.face)) for p in self.players)

    def step(self, actions):
        """Apply a joint action. Return new local views, Goal or None, and full time."""
        if self.tick >= self.ticks:
            raise RuntimeError("Match over. Call reset() to play again.")
        actions = [(float(t), float(d), float(k)) for t, d, k in actions]
        if len(actions) != len(self.players) or not all(isfinite(x) for a in actions for x in a):
            raise ValueError("Supply one finite (turn, dash, kick) per player")
        self.kickoff = False
        impulse = 0j
        for p, (turn, dash, kick) in zip(self.players, actions):
            p.face = rect(1, phase(p.face) + TURN * max(-1, min(1, turn)))
            p.vel = limit(.86 * p.vel + p.face * max(0, min(1, dash)), 5)
            offset = self.ball - p.pos
            if abs(offset) <= 1 and visible(offset * p.face.conjugate()):
                impulse += 15 * max(0, min(1, kick)) * p.face
        self.ball_v = limit(self.ball_v + impulse, 16)
        self.tick += 1
        done = self.tick == self.ticks
        goal = None
        # Even at closing speed (16 + 5 m/s), travel less than a ball diameter.
        steps = 6
        for k in range(steps):
            crossing = self._move(1 / (HZ * steps))
            if crossing is not None:
                team = int(self.ball.real < 0)
                goal = Goal(team, self.ball, self.poses(), self.tick - 1 + (k + crossing) / steps)
                self.score = tuple(s + (i == team) for i, s in enumerate(self.score))
                if not done:
                    self._start(1 - team)
                break
        self.ball_v *= .95
        if abs(self.ball_v) < .05:
            self.ball_v = 0j
        return self.views(), goal, done

    def _move(self, dt):
        # Accumulate corrections from the same positions, then apply together.
        players = self.players
        pos = [p.pos + dt * p.vel for p in players]
        shifts = [0j] * len(pos)
        for i, j in combinations(range(len(pos)), 2):
            delta = pos[i] - pos[j]
            d = abs(delta)
            if d < 2 * R:
                push = (R - d / 2) * (delta / d if d else players[i].face)
                shifts[i] += push
                shifts[j] -= push

        old = self.ball
        ball = old + dt * self.ball_v
        push = bounce = 0j
        for p, z, shift in zip(players, pos, shifts):
            z += shift
            # A metre of run-off lets a player get behind a ball against the boards.
            x = max(-X-1, min(X+1, z.real))
            y = max(-Y-1, min(Y+1, z.imag))
            if abs(x) > X - R and abs(y) < GOAL + R:  # Don't enter the net.
                if abs(p.pos.real) <= X - R:
                    x = copysign(X - R, x)
                else:
                    y = copysign(GOAL + R, y)
            at = complex(x, y)
            p.vel = limit((at - p.pos) / dt, 5)
            p.pos = at
            delta = ball - p.pos
            d = abs(delta)
            if d < R + BALL:
                normal = delta / d if d else p.face
                push += (R + BALL - d) * normal
                closing = ((self.ball_v - p.vel) * normal.conjugate()).real
                bounce -= 1.5 * min(0, closing) * normal
        self.ball_v = limit(self.ball_v + bounce, 16)
        self.ball = ball + push
        if abs(self.ball.real) >= X and self.ball.real != old.real:
            edge = X if self.ball.real > 0 else -X
            fraction = (edge - old.real) / (self.ball.real - old.real)
            cross = old + (self.ball - old) * fraction
            if abs(cross.imag) < GOAL:
                self.ball = complex(edge, cross.imag)
                return fraction
            self.ball = complex(2 * edge - self.ball.real, self.ball.imag)
            self.ball_v = -.8 * self.ball_v.conjugate()
        if abs(self.ball.imag) >= Y:
            edge = Y if self.ball.imag > 0 else -Y
            self.ball = complex(self.ball.real, 2 * edge - self.ball.imag)
            self.ball_v = .8 * self.ball_v.conjugate()
