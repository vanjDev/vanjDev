#!/usr/bin/env python3
"""One-off: subset Inter into small WOFF2 files plus an advance-width table.

The cards embed these fonts as data URIs, because SVGs shown through <img>
cannot load external fonts. Rerun only when changing fonts or the glyph set.
Each argument is <key>=<ttf>; the key names the output file and metrics entry.
Get the TTFs from https://github.com/rsms/inter/releases (extras/ttf/):

  pip install fonttools brotli
  python3 scripts/make_fonts.py text-400=Inter-Regular.ttf text-500=Inter-Medium.ttf \\
      text-600=Inter-SemiBold.ttf display-700=InterDisplay-Bold.ttf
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
    for old in OUT.glob("*.woff2"):
        old.unlink()
    metrics = {}
    for arg in sys.argv[1:]:
        key, path = arg.split("=", 1)
        font = TTFont(path)
        opts = subset.Options()
        opts.flavor = "woff2"
        opts.layout_features = ["kern", "tnum", "calt", "ss01", "cv11"]
        opts.name_IDs = []
        opts.hinting = False
        sub = subset.Subsetter(opts)
        sub.populate(text=CHARS)
        sub.subset(font)
        font.flavor = "woff2"
        font.save(OUT / f"{key}.woff2")

        cmap, hmtx = font.getBestCmap(), font["hmtx"]
        upm = font["head"].unitsPerEm
        metrics[key] = {ch: round(hmtx[cmap[ord(ch)]][0] / upm, 4) for ch in CHARS if ord(ch) in cmap}
        print(f"{key}.woff2", (OUT / f"{key}.woff2").stat().st_size, "bytes")
    (OUT / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
