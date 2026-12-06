#!/usr/bin/env python3
"""
Build AhmiCode from AhmiPrint's strokes.

    pip install fonttools brotli skia-pathops ttfautohint-py afdko
    python build.py
    python check.py

AhmiCode is AhmiPrint on a fixed grid. Its characters are AhmiPrint's own strokes from
source/ahmi-print.strokes: each drawing is fitted into one 700-unit cell before the strokes
are expanded, so every letter keeps AhmiPrint's stroke weight and round ink-spread terminals.
A drawing wider than the cell is narrowed (its centerlines only; the stroke stays full
weight); every drawing is centered. AhmiPrint's slab I, l, 1 and i and its slashed zero
already tell code apart, so they are kept as drawn.

Added for code and terminals, as outlines that fill the cell so they join from cell to cell:
every box-drawing character, the block elements and shades, and the Powerline separators;
and the arrows and symbols of Remedy Symbols that AhmiPrint does not have.

Five weights (the same stroke weights as AhmiPrint), each upright and italic. The italics
slant the outlines 10 degrees; the box-drawing, block and Powerline characters stay upright
so they still join.
"""
from __future__ import annotations

import io
import math
import shutil
import subprocess
import sys
from pathlib import Path

import pathops
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

import ahmiprint as ap
import extras

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "fonts"
SYMBOLS = ROOT / "source" / "RemedySymbols-Regular.ttf"

FAMILY = "AhmiCode"
VERSION = "1.000"
DESCRIPTION = "AhmiCode is AhmiPrint on a fixed grid, for code and terminals."
VENDOR_URL = "https://github.com/AhmiDarrow/AhmiCode"

CELL = extras.CELL  # font units
CELL_GRID = CELL / ap.SCALE  # the same, on AhmiPrint's 24-unit grid
SIDE_GRID = 0.6  # least room between a drawing's ink and the cell's edge, grid units
SLANT = 10.0  # degrees, for the italics


# --- fitting AhmiPrint's drawings into the cell ------------------------------------------

def _extent(commands) -> tuple[float, float] | None:
    """The horizontal span of a drawing's centerlines (strokes not yet expanded)."""
    xs: list[float] = []
    for cmd in commands:
        kind = cmd[0]
        if kind == "L":
            xs += [cmd[1], cmd[3]]
        elif kind == "Q":
            xs += [cmd[1], cmd[3], cmd[5]]
        elif kind == "D":
            xs.append(cmd[1])
        elif kind in ("A", "E"):
            xs += [cmd[1] - cmd[3], cmd[1] + cmd[3]]
        elif kind == "P":
            xs += list(cmd[1::2])
    return (min(xs), max(xs)) if xs else None


def fit(commands, stroke: float):
    """The drawing narrowed to fit the cell when it is wider than it, and centered."""
    span = _extent(commands)
    if span is None:
        return commands
    x0, x1 = span
    room = CELL_GRID - 2 * SIDE_GRID - stroke
    width = x1 - x0
    s = min(1.0, room / width) if width > 0 else 1.0
    centre = (x0 + x1) / 2
    dx = CELL_GRID / 2 - centre * s
    return [ap._transform(cmd, dx, 0.0, s, 1.0) for cmd in commands]


# --- outlines -----------------------------------------------------------------------------

def _path_of(font, name):
    gs = font.getGlyphSet()
    rec = DecomposingRecordingPen(gs)
    gs[name].draw(rec)
    p = pathops.Path()
    rec.replay(p.getPen())
    return p


def _set_glyph(font, name, path, advance):
    pen = TTGlyphPen(None)
    path.draw(Cu2QuPen(pen, max_err=1.0, reverse_direction=False))
    g = pen.glyph()
    font["glyf"][name] = g
    g.recalcBounds(font["glyf"])
    font["hmtx"][name] = (advance, g.xMin if g.numberOfContours else 0)


def _symbols_fitted(stroke_units: float):
    """Remedy Symbols' characters, each fitted into the cell like the letters."""
    sym = TTFont(SYMBOLS)
    out = {}
    for cp, name in sym.getBestCmap().items():
        p = _path_of(sym, name)
        b = p.bounds
        if b == (0, 0, 0, 0):
            continue
        ink = b[2] - b[0]
        room = CELL - 2 * SIDE_GRID * ap.SCALE
        if ink > room:
            # Narrowed evenly, about its own middle, so the drawing keeps its shape.
            s = room / ink
            cy = (b[1] + b[3]) / 2
            p = extras.moved(p, (s, 0, 0, s, 0, cy * (1 - s)))
            b = p.bounds
        p = extras.moved(p, (1, 0, 0, 1, CELL / 2 - (b[0] + b[2]) / 2, 0))
        out[cp] = p
    return out


def add_code_glyphs(font, st) -> int:
    """Adds the box drawing, blocks, Powerline and symbols; returns how many characters."""
    stroke_units = st.stroke * ap.SCALE
    m = {
        "top": ap.LINE_ASCENT,
        "bottom": ap.LINE_DESCENT,
        "light": round(stroke_units * 0.8),
        "heavy": round(stroke_units * 1.6),
        "gap": round(stroke_units * 0.9),
    }
    cmap = {}
    for t in font["cmap"].tables:
        cmap.update(t.cmap)
    order = list(font.getGlyphOrder())
    added = {}
    for cp, path in _symbols_fitted(stroke_units).items():
        if cp in cmap or cp < 0x80:
            continue
        added[cp] = path
    for cp in extras.GENERATED:
        if 0x2500 <= cp < 0x2580:
            p = extras.box_glyph(cp, m)
        elif 0x2580 <= cp < 0x25A0:
            p = extras.block_glyph(cp, m)
        else:
            p = extras.powerline_glyph(cp, m)
        if p is not None:
            # Clipped to the cell, so mitred corners cannot poke past the line box.
            added[cp] = pathops.op(p, extras.rect(0, m["bottom"], CELL, m["top"]), pathops.PathOp.INTERSECTION)
    for cp, path in sorted(added.items()):
        name = ap.glyph_name(cp)
        if name not in order:
            order.append(name)
        font.setGlyphOrder(order)
        _set_glyph(font, name, path, CELL)
        cmap[cp] = name
    for t in font["cmap"].tables:
        if t.isUnicode():
            t.cmap = {cp: g for cp, g in cmap.items() if t.format != 4 or cp <= 0xFFFF}
    font["maxp"].recalc(font)
    return len(cmap)


def italic_of(font):
    """A copy of `font` slanted 10 degrees, all but the cell-filling characters."""
    buf = io.BytesIO()
    font.save(buf)
    buf.seek(0)
    it = TTFont(buf)
    upright = {ap.glyph_name(cp) for cp in extras.GENERATED}
    k = math.tan(math.radians(SLANT))
    pivot = ap.fu(ap.X_HEIGHT) / 2
    for name in it.getGlyphOrder():
        if name in upright:
            continue
        g = it["glyf"][name]
        if not g.numberOfContours:
            continue
        p = _path_of(it, name)
        p = extras.moved(p, (1, 0, k, 1, -k * pivot, 0))
        _set_glyph(it, name, p, it["hmtx"][name][0])
    it["post"].italicAngle = -SLANT
    return it


def name_font(font, weight: str, italic: bool) -> str:
    """Names, style bits and monospace flags; returns the style name."""
    style = (weight if weight != "Regular" else "") + (" Italic" if italic else "")
    style = style.strip() or "Regular"
    ribbi = weight in ("Regular", "Bold")
    if ribbi:
        family = FAMILY
        sub = ("Bold " if weight == "Bold" else "") + ("Italic" if italic else "")
        sub = sub.strip() or "Regular"
    else:
        family = f"{FAMILY} {weight}"
        sub = "Italic" if italic else "Regular"
    ps = f"{FAMILY}-{style.replace(' ', '')}"
    name = font["name"]
    name.names = [r for r in name.names if r.nameID not in (16, 17)]
    for nid, val in {
        0: ap.COPYRIGHT,
        1: family,
        2: sub,
        3: f"{FAMILY} {style} {VERSION}",
        4: FAMILY if style == "Regular" else f"{FAMILY} {style}",
        5: f"Version {VERSION}",
        6: ps,
        10: DESCRIPTION,
        11: VENDOR_URL,
        19: "fn main() { let count = 0; } // Il1| O0o",
    }.items():
        name.setName(val, nid, 3, 1, 0x409)
    if not ribbi or italic:
        name.setName(FAMILY, 16, 3, 1, 0x409)
        name.setName(style, 17, 3, 1, 0x409)
    os2 = font["OS/2"]
    sel = os2.fsSelection & ~0b1100001
    if italic:
        sel |= 0b1
    if weight == "Bold":
        sel |= 0b100000
    if weight == "Regular" and not italic:
        sel |= 0b1000000
    os2.fsSelection = sel | 0x80  # USE_TYPO_METRICS
    os2.xAvgCharWidth = CELL
    os2.panose.bProportion = 9  # monospaced
    font["post"].isFixedPitch = 1
    font["hhea"].advanceWidthMax = CELL
    font["head"].macStyle = (1 if weight == "Bold" else 0) | (2 if italic else 0)
    font["head"].fontRevision = float(VERSION)
    return style


def save(font, style: str, stroke: float) -> Path:
    """The hinted .ttf and .woff2 (ttfautohint), and the hinted .otf (otfautohint)."""
    OUT.mkdir(exist_ok=True)
    stem = OUT / f"{FAMILY}-{style.replace(' ', '')}"
    otf = stem.with_suffix(".otf")
    ap._otf_from(font, stroke).save(otf)
    hinter = shutil.which("otfautohint")
    if hinter is None:
        raise SystemExit("otfautohint not found: pip install afdko")
    subprocess.run([hinter, str(otf)], check=True, capture_output=True)
    hinted = ap._ttfautohint(font)
    ttf = stem.with_suffix(".ttf")
    ttf.write_bytes(hinted)
    web = TTFont(io.BytesIO(hinted))
    web.flavor = "woff2"
    web.save(stem.with_suffix(".woff2"))
    return ttf


def main() -> int:
    ap.FAMILY = FAMILY
    ap.VERSION = VERSION
    ap.VENDOR_URL = VENDOR_URL
    glyphs = ap.parse(ROOT / "source" / "ahmi-print.strokes")
    fonts, bounds = {}, {}
    for st in ap.STYLES:
        fitted = [(cp, CELL_GRID, fit(cmds, st.stroke)) for cp, _adv, cmds in glyphs]
        font, y_min, y_max = ap.build_weight(st, fitted)
        font["hmtx"][".notdef"] = (CELL, font["hmtx"][".notdef"][1])
        fonts[st.name] = font
        bounds[st.name] = (y_min, y_max)
    ap.apply_family_metrics(fonts, bounds)
    for st in ap.STYLES:
        upright = fonts[st.name]
        n = add_code_glyphs(upright, st)
        for italic in (False, True):
            font = italic_of(upright) if italic else upright
            style = name_font(font, st.name, italic)
            path = save(font, style, st.stroke)
            print(f"built {path.relative_to(ROOT)}, .woff2 and .otf ({n} characters, weight {st.stroke})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
