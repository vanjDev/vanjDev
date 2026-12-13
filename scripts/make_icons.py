#!/usr/bin/env python3
"""One-off: pull brand icon paths from Simple Icons (CC0) into icons.json.

Rerun only when adding a tag that needs a new icon:

  python3 scripts/make_icons.py

Colors are per theme because some brand colors (black Rust, yellow Linux)
vanish on one background. "fill" icons use the path as a solid shape;
"stroke" icons are hand-drawn outlines on the same 24x24 grid.
"""
import json
import re
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "icons.json"
CDN = "https://cdn.jsdelivr.net/npm/simple-icons@16.41.0/icons/{}.svg"

# slug: (dark color, light color); "text"/"accent" resolve to the theme color.
BRANDS = {
    "rust": ("text", "text"),
    "python": ("#4b8bbe", "#3776ab"),
    "typescript": ("#3178c6", "#3178c6"),
    "react": ("#61dafb", "#087ea4"),
    "go": ("#00add8", "#007d9c"),
    "linux": ("#fcc624", "text"),
    "discord": ("#5865f2", "#5865f2"),
    "roblox": ("text", "text"),
    "luau": ("#00a2ff", "#00a2ff"),
}
OUTLINES = {
    "study": ("M4 19.5V5a2 2 0 0 1 2-2h14v15H6.5a2.5 2.5 0 0 0 0 5H20", "accent", "accent"),
    "security": ("M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z", "accent", "accent"),
    "live": ("", "#3fb950", "#1a7f37"),  # drawn as a dot in build.py
}


def main() -> None:
    icons = {}
    for slug, (dark, light) in BRANDS.items():
        svg = urllib.request.urlopen(CDN.format(slug)).read().decode()
        icons[slug] = {"d": re.search(r' d="([^"]+)"', svg)[1], "kind": "fill", "dark": dark, "light": light}
    for slug, (d, dark, light) in OUTLINES.items():
        icons[slug] = {"d": d, "kind": "stroke" if d else "dot", "dark": dark, "light": light}
    OUT.write_text(json.dumps(icons, indent=1) + "\n")
    print(f"wrote {len(icons)} icons to {OUT}")


if __name__ == "__main__":
    main()
