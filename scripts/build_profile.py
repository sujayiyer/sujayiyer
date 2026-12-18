#!/usr/bin/env python3
"""Build the two SVGs on the profile README.

  profile.svg    neofetch-style card: ASCII portrait + "car dashboard" info panel
  elevation.svg  the last 12 months of contributions drawn as a mountain range

Stats come from the GitHub GraphQL API (needs GITHUB_TOKEN). Without a token,
run with --sample to render a preview from made-up numbers; the card is then
marked "sample data" so it never gets mistaken for real stats.

  python scripts/build_profile.py            # live (CI)
  python scripts/build_profile.py --sample   # offline preview
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import os
import random
import urllib.request
from pathlib import Path

from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "profile.json").read_text())
LOGIN = CONFIG["login"]

# ---------------------------------------------------------------- stats ----

# Build/config files GitHub counts as "languages"; leave them off the card.
NOT_LANGUAGES = {"Makefile", "Dockerfile", "Procfile", "Batchfile", "CMake", "Nix", "HCL"}

GQL = """
query($login: String!, $from: DateTime, $to: DateTime) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    repositoriesContributedTo(contributionTypes: [COMMIT, PULL_REQUEST]) { totalCount }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, first: 100) {
      totalCount
      nodes {
        stargazerCount isFork
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def gql(token: str, variables: dict) -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": GQL, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-readme-builder"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if "errors" in body:
        raise RuntimeError(body["errors"])
    return body["data"]["user"]


def live_stats(token: str) -> dict:
    now = dt.datetime.now(dt.timezone.utc)
    user = gql(token, {"login": LOGIN})
    created = dt.datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00"))

    # All-time commits: one contributionsCollection per calendar year (API limit).
    commits = 0
    for year in range(created.year, now.year + 1):
        start = max(created, dt.datetime(year, 1, 1, tzinfo=dt.timezone.utc))
        end = min(now, dt.datetime(year, 12, 31, 23, 59, 59, tzinfo=dt.timezone.utc))
        cc = gql(token, {"login": LOGIN, "from": start.isoformat(), "to": end.isoformat()})[
            "contributionsCollection"]
        commits += cc["totalCommitContributions"] + cc["restrictedContributionsCount"]

    repos = [r for r in user["repositories"]["nodes"] if not r["isFork"]]
    lang_bytes: dict[str, int] = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            lang_bytes[e["node"]["name"]] = lang_bytes.get(e["node"]["name"], 0) + e["size"]

    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [(d["date"], d["contributionCount"]) for w in cal["weeks"] for d in w["contributionDays"]]
    return {
        "created": created,
        "followers": user["followers"]["totalCount"],
        "repos": user["repositories"]["totalCount"],
        "contributed": user["repositoriesContributedTo"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in repos),
        "commits": commits,
        "languages": [l for l in sorted(lang_bytes, key=lang_bytes.get, reverse=True)
                      if l not in NOT_LANGUAGES],
        "days": days,
        "sample": False,
    }


def sample_stats() -> dict:
    """Made-up numbers, only for previewing the layout offline."""
    rnd = random.Random(7)
    today = dt.date.today()
    days = []
    for i in range(364, -1, -1):
        d = today - dt.timedelta(days=i)
        wave = 1 + math.sin(i / 23) + 0.6 * math.sin(i / 9)
        n = 0 if d.weekday() >= 5 and rnd.random() < 0.7 else max(0, int(rnd.gauss(wave * 3, 2)))
        days.append((d.isoformat(), n))
    return {
        "created": dt.datetime(2021, 9, 1, tzinfo=dt.timezone.utc),
        "followers": 12, "repos": 7, "contributed": 2, "stars": 9, "commits": 842,
        "languages": ["Python", "Jupyter Notebook", "SQL", "Shell"],
        "days": days, "sample": True,
    }


def streaks(days: list[tuple[str, int]]) -> tuple[int, int]:
    longest = run = 0
    for _, n in days:
        run = run + 1 if n else 0
        longest = max(longest, run)
    current = 0
    for _, n in reversed(days[:-1] if days and days[-1][1] == 0 else days):
        if not n:
            break
        current += 1
    return longest, current


def uptime(created: dt.datetime) -> str:
    today = dt.date.today()
    c = created.date()
    months = (today.year - c.year) * 12 + today.month - c.month - (today.day < c.day)
    y, m = divmod(months, 12)
    anchor_month = c.month + months
    anchor = dt.date(c.year + (anchor_month - 1) // 12, (anchor_month - 1) % 12 + 1, 1)
    d = (today - anchor.replace(day=min(c.day, 28))).days
    part = lambda n, w: f"{n} {w}{'' if n == 1 else 's'}"
    return f"{part(y, 'year')}, {part(m, 'month')}, {part(d, 'day')}"


# ------------------------------------------------------------- the card ----

FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
STYLE = """
.bg{fill:#0d1117}.key{fill:#ffa657}.val{fill:#a5d6ff}.dim{fill:#484f58}.head{fill:#e6edf3}.acc{fill:#7ee787}text{fill:#c9d1d9;white-space:pre}.art{filter:saturate(1.15)}
@media (prefers-color-scheme: light){.bg{fill:#f6f8fa}.key{fill:#953800}.val{fill:#0a3069}.dim{fill:#afb8c1}.head{fill:#1f2328}.acc{fill:#1a7f37}text{fill:#1f2328}.art{filter:brightness(.7) saturate(1.3)}}
.l{opacity:0;animation:in .35s ease-out forwards}@keyframes in{from{opacity:0;transform:translateX(-6px)}to{opacity:1;transform:none}}
.cur{animation:blink 1s steps(1) infinite}@keyframes blink{50%{opacity:0}}
"""
DENSE = "%#@"   # all dense glyphs: the colour carries the picture


def ascii_portrait(x0: int, y0: int, cols: int, rows: int, char_w: float, line_h: float) -> str:
    img = Image.open(ROOT / "assets" / "avatar.png").convert("RGB")
    w, h = img.size
    # Tight on the person; take as much height as the grid's aspect ratio needs,
    # anchored at the bottom of the photo so the face stays in frame.
    left, right = int(w * 0.06), int(w * 0.80)
    crop_h = min(h, int((right - left) * rows * line_h / (cols * char_w)))
    img = img.crop((left, h - crop_h, right, h))
    img = ImageEnhance.Contrast(img).enhance(1.2)
    img = img.point(lambda v: int(255 * (v / 255) ** 0.85))   # lift shadows on the dark card
    img = img.resize((cols, rows), Image.LANCZOS)
    out = []
    for r in range(rows):
        runs: list[list] = []
        for c in range(cols):
            R, G, B = img.getpixel((c, r))
            lum = (0.299 * R + 0.587 * G + 0.114 * B) / 255
            ch = DENSE[min(len(DENSE) - 1, int(lum * len(DENSE)))]
            col = "#%02x%02x%02x" % tuple(min(255, (v // 10) * 10 + 5) for v in (R, G, B))
            if runs and runs[-1][0] == col:
                runs[-1][1] += ch
            else:
                runs.append([col, ch])
        spans = "".join(f'<tspan fill="{c}">{html.escape(s)}</tspan>' for c, s in runs)
        out.append(f'<text class="l" style="animation-delay:{r * 0.012:.2f}s" '
                   f'x="{x0}" y="{y0 + r * line_h:.1f}">{spans}</text>')
    return '<g class="art" font-size="8px">\n' + "\n".join(out) + "\n</g>"


def fmt(n: int) -> str:
    return f"{n:,}"


def build_card(stats: dict) -> str:
    longest, current = streaks(stats["days"])
    fill = {
        "uptime": uptime(stats["created"]),
        "languages": ", ".join(stats["languages"][:3]) or "Python",
        "repos": f"{fmt(stats['repos'])} {{Contributed: {stats['contributed']}}}",
        "stars": fmt(stats["stars"]),
        "commits": fmt(stats["commits"]),
        "contributions": fmt(sum(n for _, n in stats["days"])),
        "longest_streak": f"{longest} day{'' if longest == 1 else 's'} (now: {current})",
        "followers": fmt(stats["followers"]),
    }

    W, X, Y0, LH, WIDTH = 62, 488, 48, 20, 1021   # W = text columns in the right panel
    lines, delay, y = [], 0.30, Y0
    first = True
    for item in CONFIG["card"]:
        if not item:
            y += LH
            delay += 0.07
            continue
        if "section" in item:
            name = item["section"]
            if first:
                body = f'<tspan class="key">{html.escape(name)}</tspan>'
                pad = W - len(name) - 1
            else:
                body = f'<tspan class="dim">- </tspan><tspan class="head">{html.escape(name)}</tspan>'
                pad = W - len(name) - 3
            line = f'{body} <tspan class="dim">{"─" * pad}</tspan>'
            first = False
        else:
            key, val = item["key"], item["value"].format(**fill)
            room = W - len(key) - 7
            if len(val) > room:
                val = val[:room - 1].rstrip(", ") + "…"
            dots = max(2, W - len(key) - len(val) - 5)
            line = (f'<tspan class="dim">. </tspan><tspan class="key">{html.escape(key)}</tspan>:'
                    f'<tspan class="dim"> {"." * dots} </tspan><tspan class="val">{html.escape(val)}</tspan>')
        lines.append(f'<text class="l" style="animation-delay:{delay:.2f}s" x="{X}" y="{y}">{line}</text>')
        y += LH
        delay += 0.07

    prompt = (f'<tspan class="key">{CONFIG["handle"]}</tspan><tspan class="dim">@github:~$ </tspan>'
              f'<tspan class="acc">git push origin weekend --to=alps</tspan> <tspan class="cur">▍</tspan>')
    lines.append(f'<text class="l" style="animation-delay:{delay:.2f}s" x="{X}" y="{y}">{prompt}</text>')
    height = y + 28
    if stats["sample"]:
        lines.append(f'<text x="{WIDTH - 16}" y="{height - 10}" text-anchor="end" font-size="11px" '
                     f'class="dim">sample data · run the workflow for live stats</text>')

    rows = int((height - 56) / 9.6)
    art = ascii_portrait(28, 44, 92, rows, 4.8, 9.6)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
            f'viewBox="0 0 {WIDTH} {height}" font-family="{FONT}" font-size="14px">\n'
            f"<style>{STYLE}</style>\n"
            f'<rect class="bg" width="{WIDTH}" height="{height}" rx="12"/>\n'
            f"{art}\n" + "\n".join(lines) + "\n</svg>\n")


# ------------------------------------------------------ elevation chart ----

def smooth_path(pts: list[tuple[float, float]], floor: float) -> str:
    """Catmull-Rom through pts, as cubic Béziers; control points never dip below floor."""
    d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
    for i in range(len(pts) - 1):
        p0, p1, p2 = pts[max(i - 1, 0)], pts[i], pts[i + 1]
        p3 = pts[min(i + 2, len(pts) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, min(floor, p1[1] + (p2[1] - p0[1]) / 6))
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, min(floor, p2[1] - (p3[1] - p1[1]) / 6))
        d += f" C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}"
    return d


def build_elevation(stats: dict) -> str:
    days = stats["days"][-364:]
    weeks = [days[i:i + 7] for i in range(0, len(days), 7)]
    totals = [sum(n for _, n in w) for w in weeks]
    peak = max(totals) or 1
    summit_i = totals.index(peak)
    total = sum(totals)
    weekends = [(d, n) for d, n in days if dt.date.fromisoformat(d).weekday() >= 5]
    sat = {}
    for d, n in weekends:
        day = dt.date.fromisoformat(d)
        key = day - dt.timedelta(days=day.weekday() - 5)
        sat[key] = sat.get(key, 0) + n
    offline = sum(1 for v in sat.values() if v == 0)

    WIDTH, H = 1021, 318
    L, R, TOP, BASE = 40, WIDTH - 40, 118, 270
    step = (R - L) / (len(totals) - 1)
    yf = lambda v: BASE - (BASE - TOP) * (v / peak) ** 0.6

    front = [(L + i * step, yf(v)) for i, v in enumerate(totals)]
    # A softer range behind: 4-week rolling max, lifted a bit, for depth.
    back_vals = [sum(totals[max(0, i - 3):i + 4]) / len(totals[max(0, i - 3):i + 4])
                 for i in range(len(totals))]
    back = [(L + i * step, yf(min(peak, v * 1.35)) - 10) for i, v in enumerate(back_vals)]

    def area(pts):
        return smooth_path(pts, BASE) + f" L{R:.1f},{BASE} L{L:.1f},{BASE} Z"

    snow_line = yf(peak * 0.62)
    zig, x, k = [f"M{L},{TOP - 30}", f"L{R},{TOP - 30}"], R, 0
    while x > L:   # jagged lower edge, so the caps read as snow and not as a flat cut
        zig.append(f"L{x:.1f},{snow_line + (6 if k % 2 else -2) + (k * 7 % 5):.1f}")
        x -= 9
        k += 1
    zig.append(f"L{L},{snow_line:.1f} Z")
    snow = " ".join(zig)
    sx, sy = front[summit_i]
    summit_week = dt.date.fromisoformat(weeks[summit_i][0][0])
    fd = 14 if sx < R - 120 else -14   # flag direction

    months = []
    for i, w in enumerate(weeks):
        d = dt.date.fromisoformat(w[0][0])
        if d.day <= 7:
            months.append(f'<text class="dim" x="{L + i * step:.1f}" y="{BASE + 22}" '
                          f'font-size="11px" text-anchor="middle">{d.strftime("%b")}</text>')

    stat = lambda k, v: f'<tspan class="dim">{k} </tspan><tspan class="val">{v}</tspan>'
    caption = "   ".join([
        stat("ascent", f"{fmt(total)} contributions"),
        stat("summit", f"{peak} · week of {summit_week.strftime('%d %b')}"),
        stat("weekends offline", f"{offline}/{len(sat)}"),
    ])
    sample = ('<text class="dim" x="%d" y="%d" text-anchor="end" font-size="11px">sample data</text>'
              % (WIDTH - 16, H - 10)) if stats["sample"] else ""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{H}" viewBox="0 0 {WIDTH} {H}" font-family="{FONT}" font-size="13px">
<style>
text{{white-space:pre}}.bg{{fill:#0d1117}}.dim{{fill:#6e7681}}.head{{fill:#e6edf3}}.val{{fill:#a5d6ff}}.key{{fill:#ffa657}}
.back{{fill:#1f3b2c}}.front{{fill:url(#rock)}}.snow{{fill:#e6edf3}}.ridge{{fill:none;stroke:#7ee787;stroke-width:1.5}}.base{{stroke:#30363d}}
@media (prefers-color-scheme: light){{.bg{{fill:#f6f8fa}}.dim{{fill:#6e7781}}.head{{fill:#1f2328}}.val{{fill:#0a3069}}.key{{fill:#953800}}.back{{fill:#c8e6d0}}.snow{{fill:#ffffff}}.ridge{{stroke:#1a7f37}}.base{{stroke:#d0d7de}}}}
.draw{{stroke-dasharray:3000;stroke-dashoffset:3000;animation:draw 2.4s ease-out .2s forwards}}@keyframes draw{{to{{stroke-dashoffset:0}}}}
.rise{{transform-origin:0 {BASE}px;transform:scaleY(0);animation:rise 1.2s cubic-bezier(.2,.8,.2,1) forwards}}@keyframes rise{{to{{transform:scaleY(1)}}}}
.flag{{opacity:0;animation:pop .4s ease-out 2.2s forwards}}@keyframes pop{{to{{opacity:1}}}}
</style>
<defs>
<linearGradient id="rock" x1="0" y1="{TOP}" x2="0" y2="{BASE}" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#2ea043"/><stop offset="1" stop-color="#0e4429"/></linearGradient>
<clipPath id="mtn"><path d="{area(front)}"/></clipPath>
</defs>
<rect class="bg" width="{WIDTH}" height="{H}" rx="12"/>
<text x="{L}" y="40"><tspan class="key">{CONFIG["handle"]}@github</tspan><tspan class="dim">:~$ </tspan><tspan class="head">elevation --contributions --last 12mo</tspan></text>
<text x="{L}" y="66" font-size="12px">{caption}</text>
<g class="rise"><path class="back" d="{area(back)}" opacity=".8"/></g>
<g class="rise" style="animation-delay:.15s"><path class="front" d="{area(front)}"/>
<path class="snow" clip-path="url(#mtn)" d="{snow}" opacity=".9"/></g>
<path class="ridge draw" d="{smooth_path(front, BASE)}"/>
<line class="base" x1="{L}" x2="{R}" y1="{BASE}" y2="{BASE}"/>
<g class="flag"><line x1="{sx:.1f}" x2="{sx:.1f}" y1="{sy:.1f}" y2="{sy - 26:.1f}" stroke="#f85149" stroke-width="1.5"/>
<path d="M{sx:.1f},{sy - 26:.1f} l{fd},5 l{-fd},5 Z" fill="#f85149"/>
<text class="dim" x="{sx + (18 if sx < R - 120 else -18):.1f}" y="{sy - 16:.1f}" font-size="11px" text-anchor="{'start' if sx < R - 120 else 'end'}">summit · {peak}</text></g>
{''.join(months)}
{sample}
</svg>
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true", help="offline preview with made-up numbers")
    args = ap.parse_args()
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if args.sample:
        stats = sample_stats()
    elif token:
        stats = live_stats(token)
    else:
        raise SystemExit("Set GITHUB_TOKEN, or pass --sample for an offline preview.")
    (ROOT / "profile.svg").write_text(build_card(stats))
    (ROOT / "elevation.svg").write_text(build_elevation(stats))
    print("wrote profile.svg and elevation.svg", "(sample data)" if stats["sample"] else "")


if __name__ == "__main__":
    main()
