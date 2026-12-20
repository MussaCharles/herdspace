"""Move the focused pane next to its neighbor, so that a stack of panes
becomes a row of panes, and back.

Herdr moves a pane only to the right of or below a target pane. To put the
focused pane on the left of or above its neighbor, the neighbor moves onto
the focused pane instead.
"""
import json

from . import core, panes

# What the person asks for: the side of the neighbor where the focused pane goes.
SIDES = ("right", "left", "above", "below")


def _center(rect):
    return rect["x"] + rect["width"] / 2, rect["y"] + rect["height"] / 2


def _rects(layout):
    return {p["pane_id"]: _center(p["rect"]) for p in layout.get("panes", [])}


def choose_neighbor(layout, side):
    """The pane that the focused pane goes next to, or None when the tab has
    one pane. With two panes, it is the other pane. With more, it is the
    nearest pane on the opposite side of SIDE (for "right", the nearest pane
    on the left), or the nearest pane when none is there."""
    centers = _rects(layout)
    here = layout.get("focused_pane_id")
    if here not in centers:
        return None
    others = {pane: c for pane, c in centers.items() if pane != here}
    if len(others) <= 1:
        return next(iter(others), None)
    hx, hy = centers[here]
    opposite = {"right": lambda x, y: x < hx, "left": lambda x, y: x > hx,
                "below": lambda x, y: y < hy, "above": lambda x, y: y > hy}[side]
    pool = {pane: c for pane, c in others.items() if opposite(*c)} or others
    return min(pool, key=lambda pane: (pool[pane][0] - hx) ** 2 + (pool[pane][1] - hy) ** 2)


def stack_side(layout):
    """The side for "switch the direction of the stack": "right" when the
    focused pane is above or below the other pane, and "below" when it is
    beside it. None unless the tab has exactly two panes."""
    centers = _rects(layout)
    here = layout.get("focused_pane_id")
    if len(centers) != 2 or here not in centers:
        return None
    other = next(c for pane, c in centers.items() if pane != here)
    (hx, hy), (ox, oy) = centers[here], other
    return "right" if abs(oy - hy) > abs(ox - hx) else "below"


def move_args(side, focused, neighbor):
    """The arguments of "herdr pane move" for SIDE: the pane that moves, the
    pane that it goes next to, and the split."""
    if side == "right":
        return [focused, "--target-pane", neighbor, "--split", "right"]
    if side == "below":
        return [focused, "--target-pane", neighbor, "--split", "down"]
    if side == "left":
        return [neighbor, "--target-pane", focused, "--split", "right"]
    return [neighbor, "--target-pane", focused, "--split", "down"]


def read_layout(pane):
    try:
        return json.loads(panes.herdr("pane", "layout", "--pane", pane)).get("result", {}).get("layout", {})
    except ValueError:
        return {}


def move_next_to(pane, side):
    """Move PANE to SIDE (right, left, above, or below) of its neighbor, or,
    with side "stack", switch the direction of a stack of two panes. The
    focus stays on PANE. Returns "" or, when it did nothing, the reason."""
    layout = read_layout(pane)
    if layout.get("focused_pane_id") != pane:
        # The palette has the focus of its popup. Read the layout of the pane.
        layout = dict(layout, focused_pane_id=pane)
    if side == "stack":
        side = stack_side(layout)
        if side is None:
            return "  This needs a tab with exactly two panes."
    neighbor = choose_neighbor(layout, side)
    if neighbor is None:
        return "  There is no other pane in this tab."
    if panes.herdr_run("pane", "move", *move_args(side, pane, neighbor), "--no-focus") != 0:
        raise core.Fail("Herdr did not move the pane.")
    panes.focus_pane(pane)
    return ""
