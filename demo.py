"""Play a match, saving a portable replay and optionally a full JSON Lines trace."""

import argparse
import base64
import json
from contextlib import nullcontext
from pathlib import Path
from struct import pack

from example import chase, support
from mondolino import GOAL, HZ, RESTART_TICKS, X, Y, ZONE, Goal, Match, View


def encode(obj):
    return json.dumps(obj, default=lambda z: (z.real, z.imag), separators=(",", ":"))


def play(game, decide, seed=7, replay="match.html", trace=None, names=("Chasers", "Support")):
    views = game.reset(seed)
    info = dict(version=2, seed=seed, teams=game.teams, names=names, ticks=game.ticks,
                hz=HZ, field=(X, Y, GOAL), fields=View._fields, zone=ZONE, restart_ticks=RESTART_TICKS)
    frames, goals, modes = bytearray(), [], []
    with open(trace, "w", encoding="utf8") if trace else nullcontext() as log:
        if log:
            print(encode(dict(info, goal_fields=Goal._fields)), file=log)
        while True:
            if replay or log:
                poses = game.poses()
            if log:
                record = dict(views=views, ball=game.ball, ball_v=game.ball_v, poses=poses)
            if replay:
                if not modes or modes[-1][1] != game.play_mode:
                    modes.append((game.tick, game.play_mode))
                frames.extend(pack("<hh", round(game.ball.real*1000), round(game.ball.imag*1000)))
                for (x, y, a), view in zip(poses, views):
                    frames.extend(pack("<hhh?", round(x*1000), round(y*1000), round(a*10000),
                                       view.ball is not None))
            if game.tick == game.ticks:
                if log:
                    print(encode(dict(record, done=True)), file=log)
                break
            actions = decide(views)
            if log:
                actions = [tuple(map(float, a)) for a in actions]
            following, goal, done = game.step(actions)
            if replay and goal:
                # Reserve the integer tick for the new kick-off, even on an exact crossing.
                goals.append((min(goal.at, game.tick - 1e-6), goal.team, goal.ball, goal.poses))
            if log:
                record.update(actions=actions, missed=getattr(decide, "missed", ()), goal=goal, done=done)
                print(encode(record), file=log)
            views = following
    if replay:
        template = Path(__file__).with_name("replay.html").read_text(encoding="utf8")
        data = encode(dict(info, modes=modes, goals=goals, frames=base64.b64encode(frames).decode()))
        Path(replay).write_text(template.replace("/*MATCH*/", data.replace("<", "\\u003c")), encoding="utf8")
    return game.score


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--teams", nargs=2, type=int, default=(3, 3))
    parser.add_argument("--seconds", type=float, default=600)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--trace", metavar="FILE")
    parser.add_argument("--replay", default="match.html")
    parser.add_argument("--swap", action="store_true", help="swap the tactics for a return leg")
    parser.add_argument("--processes", action="store_true")
    parser.add_argument("--timeout", type=float, help="shared deadline in seconds, implies --processes")
    args = parser.parse_args()
    game = Match(args.teams, args.seconds)
    names, policies = ("Chasers", "Support"), (chase, support)
    if args.swap:
        names, policies = names[::-1], policies[::-1]
    roster = [p for n, p in zip(game.teams, policies) for _ in range(n)]

    def local(views):
        return [p(v) for p, v in zip(roster, views)]

    runner = nullcontext(local)
    if args.processes or args.timeout is not None:
        from players import start_players
        runner = start_players(roster, timeout=args.timeout)
    with runner as decide:
        score = play(game, decide, args.seed, args.replay, args.trace, names)
    print(f"{names[0]} {score[0]} – {score[1]} {names[1]}   {args.replay}")
