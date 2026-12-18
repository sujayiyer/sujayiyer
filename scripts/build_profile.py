#!/usr/bin/env python3
"""Build profile.svg, the neofetch-style "car dashboard" card on the profile README.

Stats come from the GitHub GraphQL API (needs GITHUB_TOKEN). Without a token,
run with --sample to render a preview from made-up numbers; it is then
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
.bg{fill:#0d1117}.key{fill:#ffa657}.val{fill:#a5d6ff}.dim{fill:#484f58}.head{fill:#e6edf3}.acc{fill:#7ee787}text{fill:#c9d1d9;white-space:pre}
@media (prefers-color-scheme: light){.bg{fill:#f6f8fa}.key{fill:#953800}.val{fill:#0a3069}.dim{fill:#afb8c1}.head{fill:#1f2328}.acc{fill:#1a7f37}text{fill:#1f2328}}
.l{opacity:0;animation:in .35s ease-out forwards}@keyframes in{from{opacity:0;transform:translateX(-6px)}to{opacity:1;transform:none}}
.cur{animation:blink 1s steps(1) infinite}@keyframes blink{50%{opacity:0}}
"""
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

    W, X, Y0, LH = 62, 28, 48, 20   # W = text columns
    WIDTH = int(X * 2 + W * 8.43)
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

    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
            f'viewBox="0 0 {WIDTH} {height}" font-family="{FONT}" font-size="14px">\n'
            f"<style>{STYLE}</style>\n"
            f'<rect class="bg" width="{WIDTH}" height="{height}" rx="12"/>\n'
            + "\n".join(lines) + "\n</svg>\n")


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
    print("wrote profile.svg", "(sample data)" if stats["sample"] else "")


if __name__ == "__main__":
    main()
