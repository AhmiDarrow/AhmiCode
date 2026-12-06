# AhmiCode

[![Release](https://img.shields.io/github/v/release/AhmiDarrow/AhmiCode?color=7fd1a8)](https://github.com/AhmiDarrow/AhmiCode/releases/latest)
[![License: OFL-1.1](https://img.shields.io/badge/license-OFL--1.1-9fc4ff)](LICENSE)
![Characters](https://img.shields.io/badge/characters-815-e8c37a)
![Styles](https://img.shields.io/badge/styles-10-f0a7c0)
![Formats](https://img.shields.io/badge/formats-ttf%20%7C%20otf%20%7C%20woff2-66786d)

AhmiCode is [AhmiPrint](https://github.com/AhmiDarrow/AhmiPrint) on a fixed grid, for code and terminals. Every letter is AhmiPrint's own strokes, with the same round, ink-spread terminals and slab serifs, fitted into one cell. It comes in five weights, Light, Semilight, Regular, Semibold and Bold, each upright and italic.

Version 1.000. The latest release is [v1.0.0](https://github.com/AhmiDarrow/AhmiCode/releases/tag/v1.0.0).

![AhmiCode specimen](specimen.png)

## What's here

| Path | What it is |
|---|---|
| `fonts/` | Ready-to-use files: `AhmiCode-Light`, `-Semilight`, `-Regular`, `-Semibold`, `-Bold` and their italics (`-LightItalic` … `-Italic` … `-BoldItalic`), each as `.ttf`, `.otf` and `.woff2`. The `.ttf` and `.woff2` are hinted with ttfautohint; the `.otf` carries PostScript hints from otfautohint |
| `source/ahmi-print.strokes` | AhmiPrint's stroke source, the drawings every letter comes from |
| `source/RemedySymbols-Regular.ttf` | The interface arrows and symbols AhmiPrint does not draw |
| `build.py` | Fits the strokes into the cell and writes the font files |
| `ahmiprint.py` | AhmiPrint's build, which `build.py` uses to expand and hint the strokes |
| `extras.py` | The box drawing, block and Powerline characters |
| `check.py` | Checks every style: one advance, coverage, joining box drawing, names, metrics and flags |
| `specimen.html` | Open in a browser to see the font |
| `LICENSE` | SIL Open Font License 1.1 |
| `CHANGELOG.md` | Release history |

## Using it in an editor or terminal

Install the ten `.ttf` files (or the ten `.otf` files; install one format, not both). On Windows, select the files, right-click, and choose Install. On macOS, open them in Font Book and choose Install. Then set the font family to `AhmiCode`:

```jsonc
// VS Code settings.json
"editor.fontFamily": "AhmiCode",
"editor.fontSize": 14,
"editor.lineHeight": 1.4
```

```jsonc
// Windows Terminal settings.json, in a profile
"font": { "face": "AhmiCode", "size": 12 }
```

Regular, Italic, Bold and Bold Italic are one style-linked family. Light, Semilight and Semibold show up as AhmiCode Light, AhmiCode Semilight and AhmiCode Semibold in apps that list families the old way, and inside the one AhmiCode family in apps that read typographic names.

The Powerline separators (U+E0B0 to U+E0B3) are included, so shell prompts that use them work without a patched font.

## Using it on a web page

```css
@font-face {
  font-family: "AhmiCode";
  src: url("fonts/AhmiCode-Regular.woff2") format("woff2");
  font-weight: 400;
}
@font-face {
  font-family: "AhmiCode";
  src: url("fonts/AhmiCode-Italic.woff2") format("woff2");
  font-weight: 400;
  font-style: italic;
}
@font-face {
  font-family: "AhmiCode";
  src: url("fonts/AhmiCode-Bold.woff2") format("woff2");
  font-weight: 700;
}
code, pre { font: 400 15px/1.4 "AhmiCode", monospace; }
```

Add Light (300), Semilight (350) and Semibold (600) the same way.

## Characters

815 characters in each style:

- Every AhmiPrint character: Basic Latin, Latin-1 Supplement and Latin Extended-A, Ș ș Ț ț and ƒ; modern Greek; Cyrillic U+0400 to U+045F and the Kazakh and Central Asian letters; punctuation, currency signs, arrows, maths signs and AhmiPrint's interface shapes. That covers Western, Central and Northern European, Baltic, Turkish, Romanian, Greek, Russian, Ukrainian, Belarusian, Bulgarian, Serbian, Macedonian and Kazakh.
- Box drawing: all 128 characters from U+2500 to U+257F, light, heavy, double, dashed and rounded, each reaching the edges of the cell so lines join from character to character and line to line.
- Block elements: halves, eighths, quadrants and the three shades.
- Powerline: the solid and thin right and left separators.
- 67 more arrows and symbols from Remedy Symbols: ↖ ↗ ↘ ↙ ↺ ↻ ⇄ ⇅ ⇆ ⇐ ⇒ ⇔ ⇤ ⇥ ⟵ ⟶ ⟷, ≡ ⋮ ⋯, ⌂ ⌕ ⌘ ⏏ ⏸ ⏹ ⏺, the filled and outlined squares, triangles, diamonds and circles, ★ ☆ ☰ ⚙ ⚠, ✔ ✕ ✖ ✘ ✦ ✧, ‣ ⁃.

Code reads cleanly without ligatures: AhmiPrint's slab I, l, 1 and i and its slashed zero already tell those characters apart, and every operator is its own character.

## How it is made

Every advance is 700 units on a 1000-unit em, so a cell is 0.7 em wide. `build.py` reads AhmiPrint's stroke file and, for each drawing, measures its stroke centerlines. A drawing wider than the cell (M, W, m, w, the wide symbols) is narrowed to fit; the stroke itself is never narrowed, so every letter keeps its weight. Then the drawing is centered and AhmiPrint's own build expands, joins and hints it. The weights are AhmiPrint's stroke weights: 1.75 (Light), 2.2 (Semilight), 2.6 (Regular), 3.15 (Semibold) and 3.8 (Bold).

The italics slant the outlines 10 degrees. Box drawing, blocks and Powerline stay upright so they still join. The Remedy Symbols characters are drawn at one weight and are the same in every style.

Line spacing is AhmiPrint's: ascent 1038, descent -329, no line gap, in both the hhea and typo metrics, with USE_TYPO_METRICS set. Box drawing fills that line exactly, so boxes join with the font's own line height. The fonts are flagged monospaced (post isFixedPitch, PANOSE proportion 9), so editors and terminals list them as fixed-width.

## Building it

```bash
pip install fonttools brotli skia-pathops ttfautohint-py afdko
python build.py
python check.py
```

To change a letter, edit its strokes in `source/ahmi-print.strokes` (the comments at the top of that file explain the commands) and rebuild.

## About

AhmiCode is the monospaced font of the Remedy family, made for code views and terminals in RemedyUI.

Hope this helps
- Ahmi

## License

AhmiCode is licensed under the [SIL Open Font License, Version 1.1](LICENSE). You can use it freely in personal and commercial projects, embed it in apps, games and websites, and modify or redistribute it under the same license. The font itself may not be sold on its own. There is no Reserved Font Name.
