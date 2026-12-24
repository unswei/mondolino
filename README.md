# Mondolino

Write a player, run a football match and watch the replay. The whole [simulator](mondolino.py) fits in **196 lines of Python**. Python 3.9+ and a browser are enough.

```sh
python3 demo.py
```

Open `match.html` in a browser. It contains the entire ten-minute match and works offline. Jump to a goal, step back a few ticks and click a shirt. The cone shows where that player faces. The coloured strip below the timeline shows when the ball was in its observation. Click empty grass to deselect.

The [Chasers](example.py) all go for the ball. **Support** adds one rule. If a visible teammate is closer to the ball, hold back. Try changing that rule, then play the return leg.

```sh
python3 demo.py --swap --replay return.html
python3 demo.py --teams 11 11 --seconds 600 --seed 42 --replay eleven.html
python3 demo.py --teams 2 1 --seconds 30 --trace play.jsonl
```

## Write a player

Each turn, return `(turn, dash, kick)`. This player searches left, then runs straight at anything in front of it.

```python
def rookie(view):
    if view.ball is None:
        return 1, 0, 0
    return 0, 1, 1
```

To play against the Chasers, save the function in `team.py` and append this code. Run `python3 team.py`.

```python
from demo import play
from example import chase
from mondolino import Match
from players import start_players

if __name__ == "__main__":
    with start_players([rookie] * 3 + [chase] * 3) as decide:
        play(Match(), decide, names=("Rookies", "Chasers"))
```

Each shirt gets its own Python process. For memory, pass a class with a no-argument constructor and a `__call__(self, view)` method, like [Scout](example.py). Only run trusted code. Processes keep ordinary Python state separate but can still access files and the network.

The demo calls its stateless functions locally by default. Use `--processes` to run the same match in separate processes or `--timeout 0.05` to give them a shared 50 ms decision budget. A late player idles until ready. The runner discards stale replies and exposes missed slots in `decide.missed`. Without a deadline it waits for everyone.

## Inside a match

Only `mondolino.py` is needed for training or running your own loop. Team 0 starts on the left and attacks right. Each side can have 0–11 players, with at least one player in total.

```python
from mondolino import Match
from example import chase, support

game = Match(teams=(1, 1), seconds=60)
a, b = game.reset(seed=7)
while True:
    (a, b), goal, done = game.step([chase(a), support(b)])
    if done:
        break
print(game.score)
```

All players act on the same instant. Each step advances 100 ms. An immutable `View` describes one player's world. Positions use complex numbers in metres. For example, `3-2j` means three metres ahead and two to the right.

| Field | Meaning |
| --- | --- |
| `team`, `shirt` | Team index and shirt number starting at 1 |
| `tick`, `score`, `kickoff` | Elapsed ticks, both scores and whether play has just started or restarted |
| `velocity` | Own velocity in the player's frame, in m/s |
| `ball` | Relative position or `None` |
| `players` | Visible neighbours as `(team, shirt, position)` |
| `posts`, `lines` | Visible `(is_own, position)` posts and clipped pairs of line endpoints |

Sight spans 90° with unlimited range, no noise and no occlusion. Turn first, up to 22.5° per tick (−1 right, +1 left). Dash adds up to 1 m/s forwards after drag, capped at 5 m/s. Kick adds up to 15 m/s forwards if the ball is within 1 m and in the new cone. Dash and kick are clipped to [0, 1]. Simultaneous kicks combine before the 16 m/s ball speed limit.

The ball rebounds at the lines of the 36 × 22 m pitch. Players have a metre of run-off to recover balls in corners. Six short physics steps handle disc contacts. Posts are landmarks. When the ball centre crosses between them, `goal` contains the scoring team, ball, player poses and fractional tick of crossing. Otherwise it is `None`. After scoring, play restarts immediately unless time is up.

## Record and reproduce

`--trace play.jsonl` writes a header, one row per joint action and a final observation. The header names the fields of views and goals. Vectors are pairs of numbers. Each row contains the pre-action views, evaluation state, actions, any missed slots and the resulting event. Only pass an individual view to a player.

Replay the actions on the same Python build to reconstruct a match without the original policies. Floating-point results can vary across platforms. The HTML display rounds positions to millimetres.

```python
import json
from mondolino import Match

with open("play.jsonl") as stream:
    rows = map(json.loads, stream)
    header = next(rows)
    game = Match(header["teams"], header["ticks"] / header["hz"])
    game.reset(header["seed"])
    for row in rows:
        if "actions" in row:
            game.step(row["actions"])
print(game.score)
```

## Size and speed

Median seconds per ten-minute match on an Apple M5 Pro, Python 3.14.11. Five seeds (0, 1, 2, 3, 7), local example policies, all observations, no research trace. Timings cover `demo.play` with `replay=None` or an output filename, excluding interpreter startup.

| Players | Simulation | Including HTML export | Median replay |
| --- | ---: | ---: | ---: |
| 3 v 3 | 0.41 s | 0.42 s | 385 kB |
| 11 v 11 | 1.90 s | 1.95 s | 1.31 MB |

Alongside the core, the [viewer](replay.html) takes 145 lines, [match runner and export](demo.py) 84, [examples](example.py) 42 and the optional [subprocess runner](players.py) 110. Counts include comments and blank lines. Run `python3 -m unittest -v` for the tests.

Inspired by [RoboCup Soccer Simulation](https://rcsoccersim.github.io/).
