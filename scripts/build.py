#!/usr/bin/env python3
"""Render the profile README cards as light/dark SVGs.

Usage:
  GITHUB_TOKEN=... python3 scripts/build.py --out dist
  python3 scripts/build.py --out dist --sample   # offline, fake activity data

Standard library only. Content lives in profile.json; activity comes from the
GitHub GraphQL API.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import datetime as dt
import json
import os
import random
import urllib.request
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FALLBACK = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
METRICS = json.loads((ROOT / "fonts" / "metrics.json").read_text())
# Inter for UI text (400/500/600); Inter Display, the cut drawn for large sizes,
# for headings and numbers (700). SVGs shown through <img> cannot fetch fonts, so
# the subsets are inlined.
FONT_FACES = "".join(
    "@font-face{font-family:%s;font-weight:%s;src:url(data:font/woff2;base64,%s) format('woff2')}"
    % ("InterDisplay" if key.startswith("display") else "Inter", key.split("-")[1],
       base64.b64encode((ROOT / "fonts" / f"{key}.woff2").read_bytes()).decode())
    for key in METRICS
)

ICONS = json.loads((ROOT / "icons.json").read_text())

THEMES = {
    "dark": {
        "key": "dark",
        "bg": "#0d1117", "panel": "#0d1117", "border": "#262c36", "grid": "#161b22",
        "text": "#e6edf3", "soft": "#c9d1d9", "muted": "#8b949e", "accent": "#4493f8", "pill": "#151b23",
        "mark": "#e6edf3", "glow": ".22",
        "heat": ["#151b23", "#0e2a4f", "#1a4b8c", "#2f72d0", "#6aa8ff"],
    },
    "light": {
        "key": "light",
        "bg": "#ffffff", "panel": "#ffffff", "border": "#d1d9e0", "grid": "#f3f5f7",
        "text": "#1f2328", "soft": "#31373d", "muted": "#59636e", "accent": "#0969da", "pill": "#f6f8fa",
        "mark": "#1f2328", "glow": ".12",
        "heat": ["#eff2f5", "#c6dcf5", "#8ab8ec", "#3d86d9", "#0b5cba"],
    },
}

# Content stays visible where CSS animation is unsupported: keyframes only set the
# start state, and "both" holds it during the stagger delay.
ANIMATE = True
ANIM = """  .rise { animation: rise .7s cubic-bezier(.2,.7,.2,1) both; }
  .fade { animation: fade .5s ease-out both; }
  @keyframes rise { from { opacity: 0; transform: translateY(6px); } }
  @keyframes fade { from { opacity: 0; } }
  @media (prefers-reduced-motion: reduce) { .rise, .fade { animation: none; } }
"""

VJ_PATHS = (
    "M19 29 L50 29 L92 112 L105 84 L110 84 L113 90 L83 145 L77 145 Z",
    "M141 29 L172 29 L160 61 L160 109 C160 137 147 157 125 166 C106 173 87 169 73 156 "
    "C92 160 108 154 120 142 C131 131 135 116 135 98 L147 64 L124 64 L132 48 Z",
)

LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


# ---------------------------------------------------------------- helpers

def text_width(s: str, size: float, weight: int = 400, tracking: float = 0) -> float:
    """Advance width from Inter's real metrics (kerning ignored)."""
    m = METRICS["display-700" if weight == 700 else f"text-{weight}"]
    return sum(m.get(ch, 0.6) for ch in s) * size + tracking * len(s)


def wrap(s: str, size: float, max_w: float, max_lines: int) -> list[str]:
    lines, cur = [], ""
    for word in s.split():
        trial = f"{cur} {word}".strip()
        if text_width(trial, size) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(".,") + "…"
    return lines


def svg(width: int, height: int, body: str, t: dict, label: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}">
<style>
  {FONT_FACES}
  text {{ font-family: Inter,{FALLBACK}; font-kerning: normal; text-rendering: geometricPrecision; }}
  .d {{ font-family: InterDisplay,Inter,{FALLBACK}; }}
  .num {{ font-feature-settings: 'tnum' 1; }}
{ANIM if ANIMATE else ''}</style>
<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="12" fill="{t['panel']}" stroke="{t['border']}"/>
{body}
</svg>
"""


def icon(label: str, x: float, y: float, s: float, t: dict, color: str | None = None) -> str:
    """Brand/outline glyph for a tag ("Rust core" uses the Rust icon), or "" if none."""
    ic = ICONS.get(label.lower().split()[0])
    if not ic:
        return ""
    c = color or ic[t["key"]]
    c = t.get(c, c)
    if ic["kind"] == "dot":
        r = s / 2
        return (f'<circle cx="{x + r:.1f}" cy="{y + r:.1f}" r="{r * .9:.1f}" fill="{c}" opacity=".25"/>'
                f'<circle cx="{x + r:.1f}" cy="{y + r:.1f}" r="{r * .45:.1f}" fill="{c}"/>')
    paint = (f'fill="{c}"' if ic["kind"] == "fill" else
             f'fill="none" stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"')
    return f'<path transform="translate({x:.1f} {y:.1f}) scale({s / 24:.4f})" d="{ic["d"]}" {paint}/>'


def pill(x: float, y: float, label: str, t: dict, size: float = 12) -> tuple[str, float]:
    s = round(size + 1)
    glyph = icon(label, x + 9, y + (24 - s) / 2, s, t)
    lead = 9 + s + 6 if glyph else 10
    w = lead + text_width(label, size, 500) + 11
    return (
        f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="24" rx="12" fill="{t["pill"]}" stroke="{t["border"]}"/>'
        f'{glyph}<text x="{x + lead:.1f}" y="{y + 16}" font-size="{size}" font-weight="500" fill="{t["soft"]}">{escape(label)}</text>',
        w,
    )


def mark(x: float, y: float, scale: float, fill: str) -> str:
    paths = "".join(f'<path d="{d}"/>' for d in VJ_PATHS)
    return f'<g transform="translate({x} {y}) scale({scale}) translate(-12 -22)" fill="{fill}">{paths}</g>'


# ---------------------------------------------------------------- cards

def hero(p: dict, t: dict) -> str:
    W, H = 840, 230
    grid = "".join(
        f'<line x1="{x}" y1="1" x2="{x}" y2="{H - 1}" stroke="{t["grid"]}"/>' for x in range(40, W, 40)
    ) + "".join(f'<line x1="1" y1="{y}" x2="{W - 1}" y2="{y}" stroke="{t["grid"]}"/>' for y in range(40, H, 40))
    glow = (
        f'<defs><radialGradient id="g" cx="50%" cy="50%" r="50%">'
        f'<stop offset="0" stop-color="{t["accent"]}" stop-opacity="{t["glow"]}"/>'
        f'<stop offset="1" stop-color="{t["accent"]}" stop-opacity="0"/></radialGradient>'
        f'<clipPath id="c"><rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="11"/></clipPath></defs>'
    )
    meta = f'  <tspan fill="{t["border"]}">/</tspan>  '.join(escape(m) for m in p["meta"])
    pills, x = [], 210
    for s in p["stack"]:
        el, w = pill(x, 158, s, t)
        pills.append(el)
        x += w + 8
    body = f"""{glow}
<g clip-path="url(#c)">{grid}<circle cx="112" cy="115" r="120" fill="url(#g)"/></g>
<g class="rise">{mark(52, 58, 0.72, t['mark'])}</g>
<g class="rise" style="animation-delay:.12s">
  <text x="210" y="80" font-size="32" font-weight="700" fill="{t['text']}" letter-spacing="-.4" class="d">{escape(p['name'])}</text>
  <text x="210" y="110" font-size="16" fill="{t['muted']}">{escape(p['tagline'])}</text>
  <text x="210" y="138" font-size="13" font-weight="500" fill="{t['accent']}">{meta}</text>
</g>
<g class="rise" style="animation-delay:.24s">{''.join(pills)}</g>"""
    return svg(W, H, body, t, f"{p['name']} — {p['tagline']}")


def kind_line(pr: dict, t: dict, x: float = 24, y: float = 34) -> str:
    """KIND label with its icon, then an optional award (trophy) or note, in muted caps."""
    def caps(s: str, x: float, color: str, glyph: str | None, gcolor: str | None) -> tuple[str, float]:
        g = icon(glyph, x, y - 10.5, 13, t, gcolor) if glyph else ""
        tx = x + 19 if g else x
        s = s.upper()
        el = f'{g}<text x="{tx:.1f}" y="{y}" font-size="10.5" font-weight="600" fill="{color}" letter-spacing="1">{escape(s)}</text>'
        return el, tx + text_width(s, 10.5, 600, 1)

    out, end = caps(pr["kind"], x, t["accent"], pr["kind"], "accent")
    for extra, glyph in ((pr.get("award"), "award"), (pr.get("note"), None)):
        if extra:
            el, end = caps(extra, end + 14, t["muted"], glyph, None)
            out += el
    return out


def project(pr: dict, t: dict, delay: float = 0) -> str:
    W, H = 410, 164
    lines = wrap(pr["description"], 13.5, W - 48, 2)
    desc = "".join(
        f'<text x="24" y="{88 + i * 20}" font-size="13.5" fill="{t["muted"]}">{escape(l)}</text>'
        for i, l in enumerate(lines)
    )
    tags, x = [], 24
    for tag in pr["tags"]:
        el, w = pill(x, H - 42, tag, t, 11.5)
        tags.append(el)
        x += w + 6
    tw = text_width(pr["title"], 19, 700, -0.2)
    body = f"""<g class="rise" style="animation-delay:{delay}s">
  {kind_line(pr, t)}
  <text x="24" y="61" font-size="19" font-weight="700" fill="{t['text']}" letter-spacing="-.2" class="d">{escape(pr['title'])}</text>
  <path d="M{24 + tw + 10:.1f} 56 l7 -7 m-5 0 h5 v5" fill="none" stroke="{t['muted']}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
  {desc}
  {''.join(tags)}
</g>"""
    return svg(W, H, body, t, f"{pr['title']}: {pr['description']}")


def activity(a: dict, t: dict) -> str:
    W = 840
    cell, gap = 11, 3
    weeks = a["weeks"][-53:]
    gw = len(weeks) * (cell + gap) - gap
    gx = (W - gw) / 2
    gy = 118
    H = gy + 7 * (cell + gap) + 46

    stats = [
        (f"{a['total']:,}", "contributions this year"),
        (f"{a['streak']}", "day current streak"),
        (f"{a['longest']}", "day longest streak"),
        (f"{a['best']}", "on busiest day"),
    ]
    col = (W - 48) / len(stats)
    nums = "".join(
        f'<g class="rise" style="animation-delay:{i * .08:.2f}s">'
        f'<text x="{24 + col * i + col / 2:.1f}" y="58" font-size="28" font-weight="700" fill="{t["text"]}" text-anchor="middle" letter-spacing="-.3" class="d num">{v}</text>'
        f'<text x="{24 + col * i + col / 2:.1f}" y="80" font-size="12" fill="{t["muted"]}" text-anchor="middle">{escape(l)}</text></g>'
        for i, (v, l) in enumerate(stats)
    )
    rule = f'<line x1="24" y1="100" x2="{W - 24}" y2="100" stroke="{t["border"]}"/>'

    cols = []
    for wi, week in enumerate(weeks):
        x = gx + wi * (cell + gap)
        rects = "".join(
            f'<rect x="{x:.1f}" y="{gy + d["weekday"] * (cell + gap)}" width="{cell}" height="{cell}" '
            f'rx="2.5" fill="{t["heat"][d["level"]]}"/>'
            for d in week
        )
        cols.append(f'<g class="fade" style="animation-delay:{0.3 + wi * 0.012:.3f}s">{rects}</g>')
    grid = "".join(cols)

    ly = gy + 7 * (cell + gap) + 22
    legend = "".join(
        f'<rect x="{W - gx - (5 - i) * (cell + gap) + gap:.1f}" y="{ly - 9}" width="{cell}" height="{cell}" rx="2.5" fill="{c}"/>'
        for i, c in enumerate(t["heat"])
    )
    lx = W - gx - 5 * (cell + gap)
    footer = (
        f'<text x="{gx:.1f}" y="{ly}" font-size="11" fill="{t["muted"]}">Updated {escape(a["updated"])}</text>'
        f'<text x="{lx - 8:.1f}" y="{ly}" font-size="11" fill="{t["muted"]}" text-anchor="end">Less</text>{legend}'
        f'<text x="{W - gx + 8:.1f}" y="{ly}" font-size="11" fill="{t["muted"]}">More</text>'
    )
    return svg(W, int(H), nums + rule + grid + footer, t, f"{a['total']} contributions in the last year")


# ---------------------------------------------------------------- data

QUERY = """query($login:String!){ user(login:$login){ contributionsCollection{ contributionCalendar{
  totalContributions weeks{ contributionDays{ date weekday contributionCount contributionLevel } } } } } }"""


def fetch_activity(login: str, token: str) -> list[list[dict]]:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "vanjDev-profile"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [
        [{"date": d["date"], "weekday": d["weekday"], "count": d["contributionCount"],
          "level": LEVELS[d["contributionLevel"]]} for d in w["contributionDays"]]
        for w in weeks
    ]


def sample_activity() -> list[list[dict]]:
    rng = random.Random(7)
    end = dt.date.today()
    start = end - dt.timedelta(days=364 + (end.weekday() + 1) % 7)
    weeks, week, d = [], [], start
    while d <= end:
        c = 0 if rng.random() < 0.18 else int(rng.expovariate(1 / 9))
        lvl = 0 if c == 0 else min(4, 1 + c // 6)
        week.append({"date": d.isoformat(), "weekday": (d.weekday() + 1) % 7, "count": c, "level": lvl})
        if len(week) == 7 or d == end:
            weeks.append(week)
            week = []
        d += dt.timedelta(days=1)
    return weeks


def summarize(weeks: list[list[dict]]) -> dict:
    days = [d for w in weeks for d in w]
    longest = run = 0
    for d in days:
        run = run + 1 if d["count"] else 0
        longest = max(longest, run)
    streak = 0
    for i, d in enumerate(reversed(days)):
        if d["count"]:
            streak += 1
        elif i > 0:  # today with no contributions yet does not break the streak
            break
    return {
        "weeks": weeks,
        "total": sum(d["count"] for d in days),
        "streak": streak,
        "longest": longest,
        "best": max((d["count"] for d in days), default=0),
        "updated": dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime("%b %d, %Y"),
    }


# ---------------------------------------------------------------- readme

RAW = "https://raw.githubusercontent.com/{login}/{login}/output"


def readme(p: dict) -> str:
    base = RAW.format(login=p["login"])
    # Hash of everything that shapes the cards: a design change gives new image URLs,
    # so browsers and GitHub skip their cached copies.
    h = hashlib.sha1()
    for f in ["profile.json", "icons.json", "scripts/build.py", *sorted(str(x.relative_to(ROOT)) for x in (ROOT / "fonts").iterdir())]:
        h.update((ROOT / f).read_bytes())
    v = f"?v={h.hexdigest()[:8]}"

    def pic(name: str, alt: str, width: str, href: str | None = None) -> str:
        s = (f'<picture><source media="(prefers-color-scheme: dark)" srcset="{base}/{name}-dark.svg{v}">'
             f'<img src="{base}/{name}-light.svg{v}" alt="{escape(alt)}" width="{width}"></picture>')
        return f'<a href="{href}">{s}</a>' if href else s

    rows = [pic("hero", f"{p['name']} — {p['tagline']}", "100%", p["links"][0]["url"])]
    projs = p["projects"]
    for i in range(0, len(projs), 2):
        rows.append(" ".join(
            pic(f"project-{x['slug']}", f"{x['title']}: {x['description']}", "49%", x["url"])
            for x in projs[i:i + 2]))
    rows.append(pic("activity", "Contribution activity over the last year", "100%"))
    rows.append(" · ".join(f"[{l['label']}]({l['url']})" for l in p["links"]))
    return (
        "<!-- Generated by scripts/build.py --readme from profile.json. Edit those, not this file. -->\n"
        '<div align="center">\n\n' + "\n\n".join(rows) + "\n\n</div>\n"
    )


# ---------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="dist")
    ap.add_argument("--sample", action="store_true", help="use offline sample activity")
    ap.add_argument("--static", action="store_true", help="omit animation (for screenshots)")
    ap.add_argument("--readme", action="store_true", help="regenerate README.md and exit")
    args = ap.parse_args()
    global ANIMATE
    ANIMATE = not args.static

    p = json.loads((ROOT / "profile.json").read_text())
    if args.readme:
        (ROOT / "README.md").write_text(readme(p))
        print("wrote README.md")
        return
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    if args.sample:
        weeks = sample_activity()
    else:
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            raise SystemExit("GITHUB_TOKEN is required (or pass --sample)")
        weeks = fetch_activity(p["login"], token)
    a = summarize(weeks)

    for name, t in THEMES.items():
        (out / f"hero-{name}.svg").write_text(hero(p, t))
        (out / f"activity-{name}.svg").write_text(activity(a, t))
        for i, pr in enumerate(p["projects"]):
            (out / f"project-{pr['slug']}-{name}.svg").write_text(project(pr, t, 0.05 * (i % 2)))
    print(f"wrote {len(list(out.glob('*.svg')))} SVGs to {out} ({a['total']} contributions)")


if __name__ == "__main__":
    main()
