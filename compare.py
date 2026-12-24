"""Does holding back for a closer teammate help? Play both ends on each seed."""

from example import chase, support
from mondolino import Match


def match(seed, left, right):
    game = Match(teams=(3, 3), seconds=600)
    players = [left] * 3 + [right] * 3
    views = game.reset(seed)
    while True:
        actions = [player(view) for player, view in zip(players, views)]
        views, _, done = game.step(actions)
        if done:
            return game.score


if __name__ == "__main__":
    print("Seed    Chasers v Support    Support v Chasers    Support margin")
    for seed in range(5):
        c1, s1 = match(seed, chase, support)
        s2, c2 = match(seed, support, chase)
        margin = (s1 - c1) + (s2 - c2)
        print(f"{seed:4}         {c1:2} - {s1:<2}              {s2:2} - {c2:<2}            {margin:+4}")
