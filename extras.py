"""The glyphs AhmiCode adds for code and terminals, drawn as outlines to fill the cell:
every box-drawing character, the block elements and shades, and the Powerline separators."""
import math
import unicodedata

import pathops
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen

CELL = 700

# --- outlines -------------------------------------------------------------------------------

def to_path(glyphset, name):
    rec = DecomposingRecordingPen(glyphset)
    glyphset[name].draw(rec)
    p = pathops.Path()
    rec.replay(p.getPen())
    return p


def moved(path, t):
    out = pathops.Path()
    path.draw(TransformPen(out.getPen(), t))
    return out


def union(paths):
    out = pathops.Path()
    pen = out.getPen()
    for p in paths:
        p.draw(pen)
    out.simplify(fix_winding=True)
    return out


def rect(x0, y0, x1, y1):
    x0, x1 = min(x0, x1), max(x0, x1)
    y0, y1 = min(y0, y1), max(y0, y1)
    p = pathops.Path()
    pen = p.getPen()
    pen.moveTo((x0, y0)); pen.lineTo((x1, y0)); pen.lineTo((x1, y1)); pen.lineTo((x0, y1)); pen.closePath()
    return p


def poly(points):
    p = pathops.Path()
    pen = p.getPen()
    pen.moveTo(points[0])
    for pt in points[1:]:
        pen.lineTo(pt)
    pen.closePath()
    return p


def ring_quarter(cx, cy, r, w, start_deg):
    """A quarter of a ring centered on (cx, cy), radius r, stroke w, from start_deg to +90."""
    pts = []
    steps = 24
    for i in range(steps + 1):
        a = math.radians(start_deg + 90 * i / steps)
        pts.append((cx + (r + w / 2) * math.cos(a), cy + (r + w / 2) * math.sin(a)))
    for i in range(steps, -1, -1):
        a = math.radians(start_deg + 90 * i / steps)
        pts.append((cx + (r - w / 2) * math.cos(a), cy + (r - w / 2) * math.sin(a)))
    return poly(pts)


def stroke_line(x0, y0, x1, y1, w):
    dx, dy = x1 - x0, y1 - y0
    n = math.hypot(dx, dy) or 1
    ox, oy = -dy / n * w / 2, dx / n * w / 2
    return poly([(x0 + ox, y0 + oy), (x1 + ox, y1 + oy), (x1 - ox, y1 - oy), (x0 - ox, y0 - oy)])


# --- box drawing ----------------------------------------------------------------------------

DIRS = {"UP", "DOWN", "LEFT", "RIGHT"}


def parse_box(name):
    """The arms of a box-drawing character: {dir: 'LIGHT'|'HEAVY'|'DOUBLE'}, or a special kind."""
    words = name.replace("BOX DRAWINGS ", "").split()
    if "ARC" in words:
        return ("arc", words)
    if "DIAGONAL" in words:
        return ("diag", words)
    if "DASH" in words:
        return ("dash", words)
    arms = {}
    groups, cur = [], []
    for w in words:
        if w == "AND":
            groups.append(cur); cur = []
        else:
            cur.append(w)
    groups.append(cur)
    weight = None
    pending = []
    for g in groups:
        ws = [w for w in g if w in ("LIGHT", "HEAVY", "DOUBLE", "SINGLE")]
        ds = []
        for w in g:
            if w == "HORIZONTAL":
                ds += ["LEFT", "RIGHT"]
            elif w == "VERTICAL":
                ds += ["UP", "DOWN"]
            elif w in DIRS:
                ds.append(w)
        if ws:
            weight = "LIGHT" if ws[-1] == "SINGLE" else ws[-1]
            for d in pending + ds:
                arms[d] = weight
            pending = []
        else:
            pending += ds
    for d in pending:
        arms[d] = weight or "LIGHT"
    return ("arms", arms)


def box_glyph(cp, m):
    """The outline of box-drawing character `cp`, in a cell from m['bottom'] to m['top']."""
    name = unicodedata.name(chr(cp), "")
    kind, data = parse_box(name)
    L, H = m["light"], m["heavy"]
    g = m["gap"]  # half the distance between the lines of a double line
    cx, cy = CELL / 2, (m["top"] + m["bottom"]) / 2
    x0, x1, y0, y1 = 0, CELL, m["bottom"], m["top"]
    w_of = {"LIGHT": L, "HEAVY": H}
    parts = []
    if kind == "arcs" or kind == "arc":
        # ╭ ╮ ╯ ╰: a quarter circle joining the two arms.
        words = data
        dirs = [w for w in words if w in DIRS]
        r = min(CELL, y1 - y0) * 0.36
        sx = 1 if "RIGHT" in dirs else -1
        sy = 1 if "UP" in dirs else -1
        ccx, ccy = cx + sx * r, cy + sy * r
        start = {(1, -1): 90, (-1, -1): 0, (-1, 1): 270, (1, 1): 180}[(sx, sy)]
        parts.append(ring_quarter(ccx, ccy, r, L, start))
        parts.append(rect(ccx, cy - L / 2, x1 if sx > 0 else x0, cy + L / 2))
        parts.append(rect(cx - L / 2, ccy, cx + L / 2, y1 if sy > 0 else y0))
        return union(parts)
    if kind == "diag":
        words = " ".join(data)
        if "UPPER RIGHT TO LOWER LEFT" in words or "CROSS" in words:
            parts.append(stroke_line(x1, y1, x0, y0, L))
        if "UPPER LEFT TO LOWER RIGHT" in words or "CROSS" in words:
            parts.append(stroke_line(x0, y1, x1, y0, L))
        return union(parts)
    if kind == "dash":
        words = data
        w = H if "HEAVY" in words else L
        n = {"DOUBLE": 2, "TRIPLE": 3, "QUADRUPLE": 4}[next(x for x in words if x in ("DOUBLE", "TRIPLE", "QUADRUPLE"))]
        if "HORIZONTAL" in words:
            seg = CELL / n
            for i in range(n):
                parts.append(rect(i * seg + seg * 0.15, cy - w / 2, (i + 1) * seg - seg * 0.15, cy + w / 2))
        else:
            seg = (y1 - y0) / n
            for i in range(n):
                parts.append(rect(cx - w / 2, y0 + i * seg + seg * 0.15, cx + w / 2, y0 + (i + 1) * seg - seg * 0.15))
        return union(parts)
    arms = data
    if not arms:
        return None
    # How far an arm reaches past the center, to fill the joint: half the widest arm across it.
    def across(d):
        perp = ("LEFT", "RIGHT") if d in ("UP", "DOWN") else ("UP", "DOWN")
        m_ = 0
        for p in perp:
            if p in arms:
                m_ = max(m_, g + L / 2 if arms[p] == "DOUBLE" else w_of[arms[p]] / 2)
        return m_
    for d, wgt in arms.items():
        horiz = d in ("LEFT", "RIGHT")
        sign = 1 if d in ("RIGHT", "UP") else -1
        edge = (x1 if sign > 0 else x0) if horiz else (y1 if sign > 0 else y0)
        c = cx if horiz else cy
        if wgt != "DOUBLE":
            w = w_of[wgt]
            reach = across(d)
            a, b = c - sign * reach, edge
            parts.append(rect(a, cy - w / 2, b, cy + w / 2) if horiz else rect(cx - w / 2, a, cx + w / 2, b))
            continue
        # A double arm: two light lines. Each runs to the line it meets, or through the
        # center to the far side's corner when nothing crosses on its side.
        opposite = {"LEFT": "RIGHT", "RIGHT": "LEFT", "UP": "DOWN", "DOWN": "UP"}[d]
        perp = ("UP", "DOWN") if horiz else ("RIGHT", "LEFT")
        for side, p in ((1, perp[0]), (-1, perp[1])):
            off = side * g
            other = perp[1] if p == perp[0] else perp[0]
            if p in arms and arms[p] == "DOUBLE":
                end = c + sign * (g - L / 2)  # the inner corner, where it meets that arm's near line
            elif p in arms:
                end = c + sign * (w_of[arms[p]] / 2)  # against the single line crossing it
            elif opposite in arms:
                end = c  # straight on, into the opposite arm
            elif other in arms and arms[other] == "DOUBLE":
                end = c - sign * (g + L / 2)  # the outer corner of two double lines
            elif other in arms:
                end = c - sign * (w_of[arms[other]] / 2)  # the corner against a single line
            else:
                end = c
            if horiz:
                parts.append(rect(end, cy + off - L / 2, edge, cy + off + L / 2))
            else:
                parts.append(rect(cx + off - L / 2, end, cx + off + L / 2, edge))
    return union(parts)


# --- block elements and Powerline -----------------------------------------------------------

def block_glyph(cp, m):
    x0, x1, y0, y1 = 0, CELL, m["bottom"], m["top"]
    h = y1 - y0
    if cp == 0x2580:
        return rect(x0, y0 + h / 2, x1, y1)
    if 0x2581 <= cp <= 0x2588:  # lower eighths .. full
        return rect(x0, y0, x1, y0 + h * (cp - 0x2580) / 8)
    if 0x2589 <= cp <= 0x258F:  # left seven eighths .. one eighth
        return rect(x0, y0, x0 + CELL * (0x2590 - cp) / 8, y1)
    if cp == 0x2590:
        return rect(x0 + CELL / 2, y0, x1, y1)
    if cp in (0x2591, 0x2592, 0x2593):  # shades: a grid of squares
        density = {0x2591: 0.25, 0x2592: 0.5, 0x2593: 0.75}[cp]
        cols, rows = 4, 8
        cw, rh = CELL / cols, h / rows
        parts = []
        for r in range(rows):
            for c in range(cols):
                on = ((c + r) % 2 == 0) if density == 0.5 else ((c % 2 == 0 and r % 2 == 0) if density == 0.25 else not (c % 2 == 1 and r % 2 == 1))
                if on:
                    parts.append(rect(c * cw, y0 + r * rh, (c + 1) * cw, y0 + (r + 1) * rh))
        return union(parts)
    if cp == 0x2594:
        return rect(x0, y1 - h / 8, x1, y1)
    if cp == 0x2595:
        return rect(x1 - CELL / 8, y0, x1, y1)
    quads = {  # upper-left, upper-right, lower-left, lower-right
        0x2596: (0, 0, 1, 0), 0x2597: (0, 0, 0, 1), 0x2598: (1, 0, 0, 0), 0x2599: (1, 0, 1, 1),
        0x259A: (1, 0, 0, 1), 0x259B: (1, 1, 1, 0), 0x259C: (1, 1, 0, 1), 0x259D: (0, 1, 0, 0),
        0x259E: (0, 1, 1, 0), 0x259F: (0, 1, 1, 1),
    }
    if cp in quads:
        ul, ur, ll, lr = quads[cp]
        mx, my = CELL / 2, y0 + h / 2
        parts = []
        if ul: parts.append(rect(x0, my, mx, y1))
        if ur: parts.append(rect(mx, my, x1, y1))
        if ll: parts.append(rect(x0, y0, mx, my))
        if lr: parts.append(rect(mx, y0, x1, my))
        return union(parts)
    return None


def powerline_glyph(cp, m):
    x0, x1, y0, y1 = 0, CELL, m["bottom"], m["top"]
    cy = (y0 + y1) / 2
    L = m["light"]
    if cp == 0xE0B0:
        return poly([(x0, y0), (x1, cy), (x0, y1)])
    if cp == 0xE0B2:
        return poly([(x1, y0), (x0, cy), (x1, y1)])
    if cp == 0xE0B1:
        return union([stroke_line(x0, y1, x1 - L, cy, L), stroke_line(x1 - L, cy, x0, y0, L)])
    if cp == 0xE0B3:
        return union([stroke_line(x1, y1, x0 + L, cy, L), stroke_line(x0 + L, cy, x1, y0, L)])
    return None


GENERATED = list(range(0x2500, 0x2580)) + list(range(0x2580, 0x25A0)) + [0xE0B0, 0xE0B1, 0xE0B2, 0xE0B3]


