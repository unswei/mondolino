# mondolino

A tiny soccer simulator for multi-agent research. The physics and each player's view of the game fit in [256 lines of pure Python](mondolino.py). Python 3.9+, no dependencies.

![The opening goal from two perspectives. On the left, orange number 1 turns and loses sight of the ball. On the right, its local observation changes to None until it finds the ball again.](docs/kickoff.gif)

Watch orange **#1** take the kick-in. The dashed circle disappears on contact. So does the ball, as far as #1 is concerned. For the next nine decisions, `view.ball` is `None`.

## Play a match

```sh
python3 demo.py
```

Open **`match.html`** in your browser. You have a ten-minute, three-a-side match in a single offline file. Click a shirt to see its viewing cone, jump to a goal and step backwards. The coloured strip under the timeline shows when that player saw the ball.

```sh
python3 demo.py --teams 11 11 --seed 42 --replay eleven.html
python3 demo.py --teams 2 1 --seconds 30 --trace play.jsonl
```

## Write a player

A player is a function from an observation to three numbers, `(turn, dash, kick)`. Here's the entire strategy of the orange team.

```python
from cmath import phase
from mondolino import TURN

def chase(view):
    if view.ball is None:
        return 1, 0, 0  # turn left until we find it
    angle = phase(view.ball)
    turn = max(-1, min(1, angle / TURN))
    dash = int(abs(angle) < TURN)
    kick = int(abs(angle) < 0.2)
    return turn, dash, kick
```

`view.ball` is a complex number in the player's coordinate system. `3-2j` means three metres ahead and two to the right. That gives us the distance for free with `abs(view.ball)` and the angle to turn with `phase(view.ball)`.

Every shirt runs the same function on its own view. [Support](example.py#L16-L23) adds one rule during open play. If a teammate you can see is closer to the ball, let them go for it.

## Does it help?

```sh
python3 compare.py
```

In the first match, Support won **7–6**. We swapped ends, kept the seed and ran it again. Support lost **6–9**.

[The experiment](compare.py) takes 24 lines. It plays ten three-a-side matches, two per seed. Support won four matches but lost all five pairs on aggregate. Try changing the rule in [`example.py`](example.py) and running the same fixtures. [See all five pairs and how to interpret them.](docs/research.md#does-it-help)

## Use it in your own loop

Here's a one-on-one match using the example player. Once you supply your own policy, [`mondolino.py`](mondolino.py) is the only file you need.

```python
from example import chase
from mondolino import Match

game = Match(teams=(1, 1), seconds=60)
a, b = game.reset(seed=7)
while True:
    (a, b), goal, done = game.step([chase(a), chase(b)])
    if done:
        break
print(game.score)
```

Both players decide at the same instant. Each step advances 100 ms. The simulator keeps the full state for evaluation. Each player gets one immutable local view, including the [play mode](docs/guide.md#play-modes) even when the ball is out of sight.

A ten-minute match took **0.40 s for 3 v 3** and **1.83 s for 11 v 11** on an Apple M5 Pro, including observations and local policies. [Benchmark details](docs/research.md#speed).

## Where to go next

- [Run your own team](docs/guide.md#run-your-own-team) with one persistent Python process per player.
- [Read the rules](docs/guide.md#what-a-player-sees) or jump straight to [restarts](mondolino.py#L99-L125), [vision](mondolino.py#L127-L139), [actions](mondolino.py#L144-L191) and [contacts](mondolino.py#L193-L256).
- [Record and replay an experiment](docs/research.md#record-a-match) from the actions alone.

Inspired by [RoboCup Soccer Simulation](https://rcsoccersim.github.io/). Mondolino is available under the [MIT licence](LICENSE). If you use it in research, please [cite the software](CITATION.cff) and include the commit and seeds.
