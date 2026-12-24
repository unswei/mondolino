# A player's guide to Mondolino

[Back to the pitch](../README.md) · [Experiments and traces](research.md)

## Run your own team

Save this as `team.py` beside [`mondolino.py`](../mondolino.py). Run `python3 team.py` and open `match.html`.

```python
from demo import play
from example import chase
from mondolino import Match
from players import start_players

def rookie(view):
    if view.ball is None:
        return 1, 0, 0
    return 0, 1, 1

if __name__ == "__main__":
    with start_players([rookie] * 3 + [chase] * 3) as decide:
        play(Match(), decide, names=("Rookies", "Chasers"))
```

A Rookie runs straight ahead whenever it sees the ball. Try steering it. The sign of `view.ball.imag` tells you which way to turn.

Want a player with memory? Replace `rookie` with [`Scout`](../example.py#L26-L34). Pass the class itself. The runner constructs one instance per shirt, calls it once per decision and preserves its memory across goals. For a mixed team, try `[Scout, rookie, chase]` on one side.

## What a player sees

At kick-off `game.reset(seed=7)` returns a tuple of [views](../mondolino.py#L127-L139), one per player. The order is team 0 first, then team 1, each in shirt order. It stays fixed throughout the match. Team 0 attacks right on the spectator pitch. Each side can have 0–11 players, with at least one player in total. Try `Match(teams=(1, 0), seconds=30)` for shooting practice.

| View field | Contents |
| --- | --- |
| `team`, `shirt` | Team 0 or 1, and a shirt number starting at 1 |
| `tick`, `score`, `kickoff` | Elapsed 100 ms ticks, scores in team order and a one-tick flag at the start of each centre kick-off |
| `play_mode` | Open play or the type and owner of the current restart |
| `velocity` | Own velocity in metres per second, relative to the direction faced |
| `ball` | Ball position in metres, or `None` |
| `players` | Visible neighbours as `(team, shirt, position)` |
| `posts` | Visible goalposts as `(is_own, position)` |
| `lines` | Visible parts of pitch markings as pairs of endpoints |

The pitch uses complex numbers as two-dimensional vectors. Suppose a player at `2+1j` faces north and the ball is at `4+4j`. The [coordinate transform](../mondolino.py#L127-L129) takes one line.

```python
position, facing, ball = 2+1j, 1j, 4+4j
local = (ball - position) * facing.conjugate()
assert local == 3-2j
```

The real part is forward and the imaginary part is left. The ball is three metres ahead and two to the right. With a 90° cone, the entire visibility test is `local.real >= abs(local.imag)`. A painted line can cross that cone even when both endpoints are outside it, so the simulator [clips each segment](../mondolino.py#L33-L48) against both edges.

Sight has unlimited range, no noise and no occlusion. Other players' velocities, headings and actions are private. In the spectator replay, clicking a shirt draws its cone over the full pitch. The coloured timeline uses the actual ball sightings supplied by Python.

## Play modes

Every player receives the same `view.play_mode`, even with the ball out of sight. The runner can read `game.play_mode` and `game.restart_team` (0, 1 or `None`). Left means team 0 and right means team 1.

| Mode | Who can touch the ball? |
| --- | --- |
| `play` | Either team |
| `kick_off_left`, `kick_off_right` | The named side starts at the centre. The seed picks the opening side. After a goal, the conceding team kicks off. |
| `kick_in_left`, `kick_in_right` | The opposite side to the last touch restarts where the ball crossed a touchline. Both kicks and deflections count. |

At a restart the ball stops. Opponents inside the dashed circle move out immediately. Their centres must stay at least **3 m** from the ball. Open play resumes on the first successful kick or body contact by the team taking the restart, or after **10 simulated seconds** (100 steps), whichever comes first. A missed kick changes nothing. In one-sided practice the available team takes every restart.

On the first tick from a touchline, an outward touch rebounds into the pitch. This keeps two players chasing the ball from repeatedly kicking it straight out. For simultaneous touches the larger total kick power or contact overlap determines the last team to touch the ball. Exact ties preserve the previous touch.

## What happens in a tick

The match accepts one `(turn, dash, kick)` triple of finite numbers per shirt. Everyone chooses from the same instant. The simulator clips the inputs and applies these rules in order.

1. **Turn** by up to 22.5°. Positive values turn left, negative values turn right. A magnitude of 1 gives a full turn for that tick.
2. **Dash** forwards. The player retains 86% of its velocity, then adds up to 1 m/s along the new heading. The speed limit is 5 m/s.
3. **Kick** forwards if the ball is within one metre and in the new cone. Each kick adds up to 15 m/s. Simultaneous kicks add together before the ball speed is capped at 16 m/s. Dash and kick take values from 0 to 1.
4. **Move** in six substeps. Disc contacts can deflect the ball. On the 36 × 22 m pitch the ball rebounds off the end boards outside the goals. Crossing a touchline gives a kick-in. Players have a metre of run-off. The ball retains 95% of its speed per tick and stops below 0.05 m/s.

`game.step(actions)` returns `(views, goal, done)`. A goal counts when the ball centre crosses the line between the posts. Posts are landmarks. On a goal, `goal.team` is the scoring team, `goal.at` is the fractional tick of crossing and `goal.ball` and `goal.poses` describe the finish. Otherwise `goal` is `None`.

After a goal the next views show a fresh kick-off with the conceding side closer to the ball. A last-tick goal counts without another kick-off. Stop when `done` is true. A draw stands.

## Choosing a runner

For a fast training loop, call the policies directly as in [`compare.py`](../compare.py). Put only one player's view into each call. You decide how to compute rewards and which information is available during training.

For private Python state, use [`start_players`](../players.py). Define functions or classes at module level in a Python file. Keep the main guard in the example above. Only run trusted code. Separate processes can still access files and the network.

| Command | Behaviour |
| --- | --- |
| `python3 demo.py` | Local calls to the two stateless example policies |
| `python3 demo.py --processes` | One persistent subprocess per player |
| `python3 demo.py --timeout 0.05` | Subprocesses with one shared 50 ms decision budget |

By default the runner waits for every action. A timeout is a wall-clock budget, independent of simulated time. A late player idles with `(0, 0, 0)` and receives no new views while busy. The runner discards the stale action when it arrives. `decide.missed` lists the affected zero-based roster slots. Startup has its own deadline, 30 seconds by default.
