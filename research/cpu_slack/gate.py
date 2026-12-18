"""Bound plus a necessary condition on the public prefix. CPU only, no RNG."""
import json
from pathlib import Path

ROW = 1023


RULES = json.loads((Path(__file__).resolve().parents[2] / "support/guideline.json").read_bytes())


def shapes():
    result = {}
    rules = RULES
    for piece, meta in rules["minos"].items():
        coords = meta["coords"]
        masks = set()
        for _ in range(4):
            r = min(y for y, x in coords)
            c = min(x for y, x in coords)
            m = sum(1 << (10 * (y - r) + x - c) for y, x in coords)
            masks.update(m << x for x in range(10 + c - max(x for y, x in coords)))
            coords = [(-x, y) for y, x in coords]
        result[piece] = sorted(masks)
    return result


FORMS = shapes()


def sift(cap):
    rows = shift = 0
    while cap:
        row = cap & ROW
        if row != ROW:
            rows |= row << shift
            shift += 10
        cap >>= 10
    return rows


def successors(cap, hole, piece, spare):
    # Every real lock is grounded. Permit disconnected *paths*, i.e. even
    # locks impossible to reach by SRS, to keep the test one-sided.
    forms = FORMS[piece]
    for m in forms:
        if m & ROW == hole and not cap & (m >> 10):
            yield 1, cap | (m >> 10)
    if spare or piece == 'O':
        floor = (cap << 10) | (ROW ^ hole)
        for y in range((cap.bit_length() + 9) // 10 + 1):
            for m in forms:
                placed = m << (10 * y)
                if not placed & cap and placed & floor:
                    yield 0, cap | placed


def low(o):
    # At most four new rows above the stack. Even after refill to nine
    # garbage rows the following spawn is entirely represented by 20 rows.
    return not any(o["rows"][o["garbage_rows"] + 7:])


def impossible(o, upper, budget=1024, force=None):
    """Call only on histories that have been low() at *every* spawn so far.
    upper is the engine's public Bound(161). False includes 'ran out of work'.
    """
    left = 161 - o["locked"]
    rem = o["remaining"]
    credit = upper - rem
    if credit < 0:
        return True
    if credit > 4 or not low(o):
        return False
    g = o["garbage_rows"]
    holes = [ROW ^ r for r in reversed(o["rows"][:g])]
    initial = sum(r << (10 * i) for i, r in enumerate(o["rows"][g:]))
    pieces = ([o["hold"]] if o["hold"] else []) + [o["current"]] + o["next"]
    # A singleton at the end of the current bag is also public.
    offset = (o["locked"] + int(o["hold"] is not None) + 6) % 7
    if offset == 6:
        missing, = set("IOTSZJL") - set(pieces[-6:])
        pieces.append(missing)
    horizon = min(len(pieces) - 1, left)

    def possible(i, hand, cap, digs, waste):
        nonlocal budget
        if waste > credit or rem - digs > left - i:
            return False
        if i == horizon or digs == g or cap.bit_length() > 70:
            return True  # Unknown suffix, unknown holes or danger of ceiling.
        current = pieces[i + 1]
        for active, carry in ((hand, current), (current, hand)):
            for dig, raw in successors(cap, holes[digs], active, waste < credit):
                budget -= 1
                if budget < 0:
                    return True
                loss = int(not dig and active != "O")
                if possible(i + 1, carry, sift(raw), digs + dig, waste + loss):
                    return True
            if hand == current:
                break
        return False
    if force is None:
        return not possible(0, pieces[0], initial, 0, 0)
    # Independent check for an individual *already proposed* root action.
    swapped = force["inputs"][0] == "Hold"
    k = int(swapped == (o["hold"] is None))
    assert pieces[k] == force["piece"]
    cells = RULES["minos"][pieces[k]]["coords"]
    for _ in range(force["rotation"]):
        cells = [(-x, y) for y, x in cells]
    y0, x0 = min(y for y, x in cells), min(x for y, x in cells)
    heights = [(y-y0 + force["row"] - g, x-x0 + force["column"]) for y, x in cells]
    dig = int(force["row"] < g)
    placed = sum(1 << (10*y+x) for y, x in heights if y >= 0)
    assert not placed & initial
    return not possible(1, pieces[1-k], sift(initial | placed), dig,
                        int(not dig and pieces[k] != "O"))
