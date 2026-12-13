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
    # Project kind / award glyphs (Lucide, ISC).
    "product": ("M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73zM12 22V12M3.29 7 12 12l8.71-5M7.5 4.27l9 5.15", "accent", "accent"),
    "thesis": ("M21.42 10.922a1 1 0 0 0-.019-1.838L12.83 5.18a2 2 0 0 0-1.66 0L2.6 9.08a1 1 0 0 0 0 1.832l8.57 3.908a2 2 0 0 0 1.66 0zM22 10v6M6 12.5V16a6 3 0 0 0 12 0v-3.5", "accent", "accent"),
    "award": ("M6 9H4.5a2.5 2.5 0 0 1 0-5H6M18 9h1.5a2.5 2.5 0 0 0 0-5H18M4 22h16M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22M18 2H6v7a6 6 0 0 0 12 0V2Z", "#d29922", "#9a6700"),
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
