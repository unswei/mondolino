"""Run a line-up of Python players, one persistent process per shirt."""

from contextlib import contextmanager, suppress
from math import isfinite
from multiprocessing import get_context
from multiprocessing.connection import wait
from time import monotonic
from traceback import format_exc


def _play(pipe, player):
    with pipe:
        try:
            if isinstance(player, type):
                player = player()
            if not callable(player):
                raise TypeError("Expected a function or callable player")
            pipe.send(None)  # Ready, including any model loading.
            while True:
                try:
                    view = pipe.recv()
                except EOFError:
                    return
                turn, dash, kick = player(view)
                action = float(turn), float(dash), float(kick)
                if not all(map(isfinite, action)):
                    raise ValueError("Actions must be finite")
                pipe.send(action)
        except Exception:
            with suppress(OSError):  # The match may have ended during a late turn.
                pipe.send(format_exc())


@contextmanager
def start_players(roster, *, timeout=None, startup_timeout=30):
    """Yield decide(views). Pass top-level functions or zero-argument classes.

    Timeouts are in seconds. A late player idles until its old reply is discarded.
    Use from a guarded main function, with trusted Python code only.
    """
    for limit in (timeout, startup_timeout):
        if limit is not None and (not isfinite(limit) or limit <= 0):
            raise ValueError("Use a positive timeout in seconds or None")

    ctx = get_context("spawn")
    workers, slots, late = [], {}, set()

    def receive(pipe):
        try:
            reply = pipe.recv()
        except (EOFError, OSError) as error:
            raise RuntimeError(f"Player {slots[pipe]} exited") from error
        if isinstance(reply, str):
            raise RuntimeError(f"Player {slots[pipe]} failed\n{reply}")
        return reply

    def collect(pending, seconds):
        end = None if seconds is None else monotonic() + seconds
        actions = [(0.0, 0.0, 0.0)] * len(slots)
        while pending:
            ready = wait(pending, None if end is None else max(0, end - monotonic()))
            if not ready:
                break
            for pipe in ready:
                actions[slots[pipe]] = receive(pipe)
                pending.remove(pipe)
        return actions

    def decide(views):
        views = tuple(views)
        if len(views) != len(slots):
            raise ValueError(f"Expected {len(slots)} views, got {len(views)}")
        pending = set()
        for pipe, i in slots.items():
            if pipe in late:
                if not pipe.poll():
                    continue  # Never queue another view behind a slow decision.
                receive(pipe)  # Discard the stale action, but surface errors.
                late.remove(pipe)
            pipe.send(views[i])
            pending.add(pipe)
        actions = collect(pending, timeout)
        late.update(pending)
        decide.missed = tuple(sorted(slots[p] for p in late)) if late else ()
        return actions

    try:
        for i, player in enumerate(roster):
            parent, child = ctx.Pipe()
            slots[parent] = i
            with child:
                worker = ctx.Process(target=_play, args=(child, player))
                worker.start()
                workers.append(worker)
        starting = set(slots)
        collect(starting, startup_timeout)
        if starting:
            raise TimeoutError(f"Players still starting: {sorted(slots[p] for p in starting)}")
        decide.missed = ()
        yield decide
    finally:
        for pipe in slots:
            pipe.close()
        end = monotonic() + 0.25
        for worker in workers:
            worker.join(max(0, end - monotonic()))
            if worker.is_alive():
                worker.kill()
                worker.join()
            worker.close()
