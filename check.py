#!/usr/bin/env python3
"""
Check the built AhmiCode files.

    python check.py

A missing font is a failure. Build first with build.py.
"""
from __future__ import annotations

import sys
from io import BytesIO
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

import ahmiprint as ap
import build
import extras

ROOT = Path(__file__).resolve().parent
FONTS = ROOT / "fonts"
WEIGHTS = [st.name for st in ap.STYLES]
WEIGHT_CLASS = {st.name: st.weight_class for st in ap.STYLES}
LINE = {"ascent": 1038, "descent": -329, "lineGap": 0}

# Closed counters: the contour count (outer plus holes) in every style.
HOLES = {"O": 2, "o": 2, "zero": 3, "eight": 3}

# Characters that must line up with their neighbours, so they fill the cell edge to edge.
JOINS_ACROSS = [0x2500, 0x2501, 0x2550, 0x253C, 0x254B, 0x256C, 0x2588, 0x2592, 0x2593]
JOINS_DOWN = [0x2502, 0x2503, 0x2551, 0x253C, 0x254B, 0x256C, 0x2588]


def style_names() -> list[str]:
    out = []
    for w in WEIGHTS:
        out.append(w)
        out.append("Italic" if w == "Regular" else f"{w}Italic")
    return out


def fail(message: str) -> None:
    print(f"fail: {message}", file=sys.stderr)
    raise SystemExit(1)


def target_set(strokes) -> set[int]:
    """Every AhmiPrint character, the box drawing and blocks, and the Powerline separators."""
    return {cp for cp, _, _ in strokes} | set(extras.GENERATED) | {0x00A0}


def check_font(font, file_style: str, weight: str, italic: bool, strokes) -> None:
    cmap = font.getBestCmap()
    missing = sorted(target_set(strokes) - set(cmap))
    if missing:
        fail(f"{file_style} is missing {len(missing)} characters: "
             + " ".join(f"U+{cp:04X}" for cp in missing[:12]))

    glyf, hmtx = font["glyf"], font["hmtx"]
    os2, hhea, post = font["OS/2"], font["hhea"], font["post"]
    gs = font.getGlyphSet()
    for name in font.getGlyphOrder():
        if hmtx[name][0] != build.CELL:
            fail(f"{file_style} {name} advance {hmtx[name][0]} is not the cell ({build.CELL})")
        g = glyf[name]
        if g.numberOfContours > 0 and (g.yMax > os2.usWinAscent or -g.yMin > os2.usWinDescent):
            fail(f"{file_style} {name} ({g.yMin}..{g.yMax}) is outside usWin")
    for cp in (0x20, 0xA0):
        if glyf[cmap[cp]].numberOfContours:
            fail(f"{file_style} U+{cp:04X} is not empty")
    for cp in cmap:
        if cp in (0x20, 0xA0) or 0x2000 <= cp <= 0x200A or cp == 0x202F:
            continue
        if glyf[cmap[cp]].numberOfContours <= 0:
            fail(f"{file_style} U+{cp:04X} has no outline")

    # Box drawing and blocks reach the cell's edges, so lines and shades join.
    for cp in JOINS_ACROSS:
        pen = BoundsPen(gs)
        gs[cmap[cp]].draw(pen)
        x0, _, x1, _ = pen.bounds
        if x0 > 0 or x1 < build.CELL:
            fail(f"{file_style} U+{cp:04X} spans {x0}..{x1}, not the whole cell")
    for cp in JOINS_DOWN:
        pen = BoundsPen(gs)
        gs[cmap[cp]].draw(pen)
        _, y0, _, y1 = pen.bounds
        if y0 > LINE["descent"] or y1 < LINE["ascent"]:
            fail(f"{file_style} U+{cp:04X} spans {y0}..{y1}, not the whole line")

    for name, contours in HOLES.items():
        if glyf[name].numberOfContours != contours:
            fail(f"{file_style} {name} has {glyf[name].numberOfContours} contours, expected {contours}")

    names = {r.nameID: r.toUnicode() for r in font["name"].names if r.platformID == 3}
    ribbi = weight in ("Regular", "Bold")
    want_family = build.FAMILY if ribbi else f"{build.FAMILY} {weight}"
    if ribbi:
        want_sub = ("Bold " if weight == "Bold" else "") + ("Italic" if italic else "")
        want_sub = want_sub.strip() or "Regular"
    else:
        want_sub = "Italic" if italic else "Regular"
    if names.get(1) != want_family or names.get(2) != want_sub:
        fail(f"{file_style} names are {names.get(1)!r}/{names.get(2)!r}")
    if names.get(6) != f"{build.FAMILY}-{file_style}":
        fail(f"{file_style} PostScript name is {names.get(6)!r}")
    if any("AhmiPrint" in v and i not in (0,) for i, v in names.items() if i != 10):
        bad = [i for i, v in names.items() if "AhmiPrint" in v]
        fail(f"{file_style} name ids {bad} still say AhmiPrint")
    if (not ribbi or italic) and (names.get(16) != build.FAMILY):
        fail(f"{file_style} typographic family is {names.get(16)!r}")

    if not post.isFixedPitch or os2.panose.bProportion != 9 or os2.xAvgCharWidth != build.CELL:
        fail(f"{file_style} is not flagged monospaced")
    if bool(os2.fsSelection & 1) != italic or bool(font["head"].macStyle & 2) != italic:
        fail(f"{file_style} italic bits are wrong")
    if italic and post.italicAngle != -build.SLANT:
        fail(f"{file_style} italic angle is {post.italicAngle}")
    if bool(os2.fsSelection & 0x20) != (weight == "Bold"):
        fail(f"{file_style} bold bit is wrong")
    if os2.usWeightClass != WEIGHT_CLASS[weight]:
        fail(f"{file_style} weight class {os2.usWeightClass}")
    for field, got in (("ascent", hhea.ascent), ("descent", hhea.descent), ("lineGap", hhea.lineGap)):
        if got != LINE[field]:
            fail(f"{file_style} hhea.{field} is {got}")
    if (os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap) != (LINE["ascent"], LINE["descent"], 0):
        fail(f"{file_style} typo metrics differ from the line box")
    if not os2.fsSelection & 0x80:
        fail(f"{file_style} USE_TYPO_METRICS is not set")
    if os2.fsType != 0:
        fail(f"{file_style} fsType is {os2.fsType}")

    buf = BytesIO()
    font.save(buf)
    if TTFont(buf).getGlyphOrder() != font.getGlyphOrder():
        fail(f"{file_style} did not round-trip")


def main() -> int:
    strokes = ap.parse(ROOT / "source" / "ahmi-print.strokes")
    loaded = {}
    for weight in WEIGHTS:
        for italic in (False, True):
            file_style = (weight if weight != "Regular" or not italic else "") + ("Italic" if italic else "")
            for ext in (".ttf", ".woff2", ".otf"):
                path = FONTS / f"{build.FAMILY}-{file_style}{ext}"
                if not path.is_file():
                    fail(f"missing {path.name}")
            ttf = TTFont(FONTS / f"{build.FAMILY}-{file_style}.ttf")
            for ext in (".woff2", ".otf"):
                other = TTFont(FONTS / f"{build.FAMILY}-{file_style}{ext}")
                if set(other.getBestCmap()) != set(ttf.getBestCmap()):
                    fail(f"{file_style}{ext} covers different characters from the .ttf")
            check_font(ttf, file_style, weight, italic, strokes)
            loaded[file_style] = ttf

    regular = loaded["Regular"]
    for style, font in loaded.items():
        if set(font.getBestCmap()) != set(regular.getBestCmap()):
            fail(f"{style} covers different characters from Regular")
        for attr in ("usWinAscent", "usWinDescent"):
            if getattr(font["OS/2"], attr) != getattr(regular["OS/2"], attr):
                fail(f"family OS/2.{attr} differs in {style}")

    n = len(regular.getBestCmap())
    print(f"ok: {len(loaded)} styles, {n} characters each, every advance {build.CELL} units, "
          f"box drawing and blocks joining, line {LINE['ascent']}/{LINE['descent']}, "
          f"usWin {regular['OS/2'].usWinAscent}/{regular['OS/2'].usWinDescent}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
