"""Counterfactual play in order of draw. All durations in ms."""
from dataclasses import dataclass

# Rounded measurements from calibrate.py. Include an HD confirmation even
# for the final lock. Do not charge a PPS sleep on a pre-decision stop.
WAIT, SCAN, KEY = 8.78, 61.0, 57.41


@dataclass(frozen=True)
class Clock:
    seconds: int = 180
    cap: int = 2
    pps: int = 4
    setup: int = 10000
    speed: float = 2.25
    key: float = KEY
    contact: float = 60.1
    glide: bool = True

    def slot(self, n):
        return 1000 / self.pps + WAIT + SCAN + n * self.key

    def price(self, move, proof=False):
        # (Linux search us, gate flag, bound flag, public cleared, raw and
        # processed key counts, contact tails, Glide us, plan error)
        n = move[4 + int(self.glide)]
        compute = (move[0] + self.glide * move[8]) / 1000 * self.speed
        compute += 15 * proof
        return self.slot(n) + max(0, compute - 1000 / self.pps)

    def unsafe(self, move):
        return move[9] or 3 + self.contact * move[6 + int(self.glide)] >= 350


def stop(rule, i, move, remaining, another, clock):
    if rule == "play":
        return None
    if move[2]:
        return "bound"
    if rule == "bound":
        return None
    if move[1]:
        return "gate"
    if rule == "reserve" and another and i >= 21:
        # Reserve one average-length full run if the current one is behind.
        # No knowledge of the time, key counts or score of any future action.
        margin = remaining - clock.setup - 161 * clock.slot(4.7)
        if 0 <= margin < clock.slot(5) and move[3] < 0.56 * i:
            return "give_up"
    return None


def session(games, rule, clock=Clock()):
    left = clock.seconds * 1000
    starts = []
    for game in games[:clock.cap]:
        if left < clock.setup + 100 * clock.slot(1):
            break
        start = left
        left -= clock.setup
        reason = game["status"]
        played = 0
        for i, move in enumerate(game["moves"]):
            why = stop(rule, i, move, left, len(starts)+1 < clock.cap, clock)
            if why:
                left = max(0, left - 15)
                reason = why
                break
            left -= clock.price(move, rule in {"gate", "reserve"})
            if left < 0:
                reason = "time"
                left = 0
                break
            if clock.unsafe(move):
                reason = "abort"
                break
            played += 1
        starts.append(dict(index=game["i"], left_before=start, played=played, reason=reason))
        # Fail closed. A controller abort never earns another start.
        if reason in {"finish", "abort", "time", "no_move"}:
            break
    return starts
