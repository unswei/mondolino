# Two experiments on a small pitch

[Back to the pitch](../README.md) · [Player interface and rules](guide.md)

## Does it help?

All three [Chasers](../example.py#L9-L13) run at the ball. During open play a [Support](../example.py#L16-L23) player checks whether a visible teammate is closer. If so, it still turns towards the ball but stops accelerating and kicking. It needs no messages from teammates. At kick-ins and kick-offs both teams chase.

Does that single rule help a team score more goals than it concedes? Run [the comparison](../compare.py) from the repository root.

```sh
python3 compare.py
```

Both games in a pair start from the same seeded positions. Each policy gets a turn on each side. The margin is Support's goals minus the Chasers' goals across both games.

| Seed | Chasers v Support | Support v Chasers | Support margin |
| ---: | :---: | :---: | ---: |
| 0 | 6–7 | 6–9 | −2 |
| 1 | 6–9 | 9–14 | −2 |
| 2 | 10–6 | 5–4 | −3 |
| 3 | 9–9 | 6–10 | −4 |
| 4 | 9–4 | 10–6 | −1 |

Support won four, drew one and lost five. It scored **71 goals to the Chasers' 83**. Its margin was negative in every pair, even though it won the opening match. Five pairs against one opponent tell us little about whether the same rule would help against another team.

To watch the reversal in the first row, run

```sh
python3 demo.py --seed 0 --replay first.html
python3 demo.py --seed 0 --swap --replay return.html
```

**Try a variation.** Make Support yield only when the teammate is at least one metre closer. Change the comparison to `abs(ball - mate) + 1 < abs(ball)`. Use the same fixtures while developing the rule, then compare the two versions on fresh seeds. Keep the pair together when summarising results.

## Record a match

What information did a player actually receive? Recreate the first six seconds of the [opening clip](kickoff.gif).

```sh
python3 demo.py --seconds 6 --seed 49 --trace opening.jsonl
```

Find each tick when orange #1 could no longer see the ball.

```python
import json

with open("opening.jsonl") as stream:
    rows = map(json.loads, stream)
    fields = next(rows)["fields"]
    for row in rows:
        view = dict(zip(fields, row["views"][0]))
        if view["ball"] is None:
            print(view["tick"], end=" ")
```

On the recorded run this prints `35 36 37 38 39 40 41 42 43`. Step through `match.html` with Chasers #1 selected. At tick 19 the mode changes to `kick_in_left`. At tick 35 the ball leaves the player's view just as the mode returns to `play`.

### Reading a trace

The first line describes the run, including seed, team sizes, tick rate, number of ticks, pitch dimensions and field names. Version 2 adds the exclusion radius (`zone`), time limit (`restart_ticks`) and a [play mode](guide.md#play-modes) in each view. Each following line contains one pre-action observation per shirt in roster order and the outcome of that joint action. The last line holds the terminal state with no actions.

| Field | Use |
| --- | --- |
| `views[i]` | Player *i*'s own observation. Pair with the header's `fields` array. Local vectors are `[forward, left]`. |
| `actions[i]`, `missed` | Action submitted to the simulator and indices of any players who missed the deadline |
| `ball`, `ball_v`, `poses` | Pre-action evaluation data in world coordinates. Poses are `[x, y, heading_in_radians]`. |
| `goal`, `done` | Goal event in the header's `goal_fields` order, or `null`, and the full-time flag |

For a decentralised policy, keep global evaluation fields, other views and other actions out of its inputs. To predict the next observation, pair `views[i]` and `actions[i]` on one row with `views[i]` on the next. Check for a change into a restart mode before treating those positions as continuous motion.

### Replay from the actions

The following loop checks every recorded ball position without importing either team. Run it with the same simulator revision and Python build. Floating-point trajectories can diverge across platforms. With a decision deadline, keep the action log because scheduling can change which actions arrive on time.

```python
import json
from mondolino import Match

with open("opening.jsonl") as stream:
    rows = map(json.loads, stream)
    header = next(rows)
    game = Match(header["teams"], header["ticks"] / header["hz"])
    game.reset(header["seed"])
    for row in rows:
        assert game.ball == complex(*row["ball"])
        if "actions" in row:
            game.step(row["actions"])
    assert game.tick == header["ticks"]
    print(game.score)
```

Use JSON Lines for measurement. The portable HTML replay rounds positions to millimetres for display. The [tests](../tests/test_match.py) check observations, goals and encoded frames against a reconstructed match.

## Speed

Ten simulated minutes take 6,000 joint steps. At 11 v 11 that means 132,000 individual player decisions. The following medians include local policies and all observations, excluding interpreter startup and JSON logging. Measured on an Apple M5 Pro with CPython 3.14.11.

| Teams | Match only | With HTML export | Median replay |
| --- | ---: | ---: | ---: |
| 3 v 3 | 0.40 s | 0.42 s | 389 kB |
| 11 v 11 | 1.83 s | 1.91 s | 1.30 MB |

To time the same workload on your machine, save this snippet beside `demo.py` and run it with Python.

```python
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from demo import play
from example import chase, support
from mondolino import Match

with TemporaryDirectory() as folder:
    for n in (3, 11):
        players = [chase] * n + [support] * n
        def decide(views):
            return [p(v) for p, v in zip(players, views)]

        for output in (None, Path(folder) / "match.html"):
            times, sizes = [], []
            for seed in (0, 1, 2, 3, 7):
                game = Match((n, n))
                start = perf_counter()
                play(game, decide, seed, replay=output)
                times.append(perf_counter() - start)
                if output:
                    sizes.append(output.stat().st_size)
            print(n, median(times), median(sizes) if sizes else 0)
```

Run `python3 -m unittest -v` to check the simulator and player runner. When reporting a result, include the [software citation](../CITATION.cff), commit, platform, Python version, policies, seeds, match duration, team sizes and any deadline.
