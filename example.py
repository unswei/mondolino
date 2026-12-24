"""Try two independent players on sample observations, without a match."""

from cmath import phase
from types import SimpleNamespace

from mondolino import TURN


def chase(view):
    if view.ball is None:
        return 1, 0, 0  # Look left.
    angle = phase(view.ball)
    return max(-1, min(1, angle / TURN)), int(abs(angle) < TURN), int(abs(angle) < .2)


def support(view):
    """In open play, leave space when a visible teammate is nearer the ball."""
    ball = view.ball
    if ball is not None and view.play_mode == "play":
        for team, _, mate in view.players:
            if team == view.team and abs(ball - mate) < abs(ball):
                return chase(view)[0], 0, 0
    return chase(view)


class Scout:
    def __init__(self):
        self.direction = 1

    def __call__(self, view):
        if view.ball is None:
            return self.direction, 0, 0
        self.direction = 1 if view.ball.imag >= 0 else -1
        return chase(view)


if __name__ == "__main__":
    from players import start_players

    with start_players([chase, Scout]) as decide:
        print(decide([SimpleNamespace(ball=2+1j), SimpleNamespace(ball=2-1j)]))
        print(decide([SimpleNamespace(ball=None), SimpleNamespace(ball=None)]))
