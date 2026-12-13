#!/usr/bin/env python3
"""One-off: subset Inter into small WOFF2 files plus an advance-width table.

The cards embed these fonts as data URIs, because SVGs shown through <img>
cannot load external fonts. Rerun only when changing fonts or the glyph set:

  pip install fonttools brotli
  python3 scripts/make_fonts.py path/to/Inter-Regular.ttf path/to/Inter-SemiBold.ttf path/to/Inter-Bold.ttf
"""
import json
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

OUT = Path(__file__).resolve().parent.parent / "fonts"
CHARS = "".join(chr(c) for c in range(0x20, 0x7F)) + "·—–…’‘“”•"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    metrics = {}
    for path in sys.argv[1:]:
        font = TTFont(path)
        weight = font["OS/2"].usWeightClass
        opts = subset.Options()
        opts.flavor = "woff2"
        opts.layout_features = ["kern", "tnum", "calt"]
        opts.name_IDs = []
        opts.hinting = False
        sub = subset.Subsetter(opts)
        sub.populate(text=CHARS)
        sub.subset(font)
        font.flavor = "woff2"
        font.save(OUT / f"inter-{weight}.woff2")

        cmap, hmtx = font.getBestCmap(), font["hmtx"]
        upm = font["head"].unitsPerEm
        metrics[str(weight)] = {ch: round(hmtx[cmap[ord(ch)]][0] / upm, 4) for ch in CHARS if ord(ch) in cmap}
        print(f"inter-{weight}.woff2", (OUT / f"inter-{weight}.woff2").stat().st_size, "bytes")
    (OUT / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
