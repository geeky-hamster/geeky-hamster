#!/usr/bin/env python3
"""Generate the profile's self-hosted SVG stats and refresh the activity block.

Two images are rendered, each in a dark and a light variant:

    assets/cards/dashboard-*.svg   900x310  four KPI tiles, 52-week sparkline +
                                             contribution heatmap, language telemetry
    assets/cards/laps-*.svg        900x112  pit-wall lap counter (1 commit = 1 lap)

Usage
    python scripts/build_cards.py               # normal run (needs GITHUB_TOKEN)
    python scripts/build_cards.py --dry-run     # write to a temp dir, touch nothing
    python scripts/build_cards.py --placeholder # offline layout check, no API calls

Environment
    GITHUB_TOKEN              required for a real run
    GITHUB_REPOSITORY_OWNER   defaults to "geeky-hamster"

Fail-soft by design: any API problem leaves the existing files untouched, prints
a warning and exits 0, so a red workflow never blocks the profile. Files are
written only when their bytes actually change.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

try:
    import requests
except ImportError:  # pragma: no cover - installed by the workflow
    requests = None

OWNER = os.environ.get("GITHUB_REPOSITORY_OWNER") or "geeky-hamster"
API = "https://api.github.com"
GRAPHQL = "https://api.github.com/graphql"
UA = "geeky-hamster-profile-cards"

FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

THEMES = {
    "dark": {
        "bg": "#0d1117", "bay": "#0b0f14", "panel": "#161b22", "header": "#1c2128",
        "border": "#30363d", "text": "#e6edf3", "subtext": "#c9d1d9",
        "muted": "#8b949e", "dim": "#6e7681", "green": "#3fb950",
        "cyan": "#58a6ff", "amber": "#d29922", "accent": "#ff7a1a",
        "purple": "#a371f7", "dot1": "#ff5f56", "dot2": "#ffbd2e",
        "dot3": "#27c93f", "track": "#21262d",
        "heat": ["#21262d", "#0e4429", "#006d32", "#26a641", "#39d353"],
    },
    "light": {
        "bg": "#ffffff", "bay": "#ffffff", "panel": "#f6f8fa", "header": "#eef1f4",
        "border": "#d0d7de", "text": "#1f2328", "subtext": "#24292f",
        "muted": "#57606a", "dim": "#6e7781", "green": "#1a7f37",
        "cyan": "#0969da", "amber": "#9a6700", "accent": "#c2410c",
        "purple": "#8250df", "dot1": "#cf222e", "dot2": "#bf8700",
        "dot3": "#1a7f37", "track": "#eaeef2",
        "heat": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
    },
}

# GitHub's own language colours, so the bar reads like the repo language bar.
LANG_COLOURS = {
    "Java": "#b07219", "JavaScript": "#f1e05a", "TypeScript": "#3178c6",
    "Python": "#3572a5", "HTML": "#e34c26", "CSS": "#563d7c",
    "SCSS": "#c6538c", "Jupyter Notebook": "#da5b0b", "Shell": "#89e051",
    "C++": "#f34b7d", "C": "#555555", "C#": "#178600", "Kotlin": "#a97bff",
    "Go": "#00add8", "Rust": "#dea584", "Ruby": "#701516", "PHP": "#4f5d95",
    "Vue": "#41b883", "Dockerfile": "#384d54", "HCL": "#844fba",
    "Makefile": "#427819", "TeX": "#3d6117", "Batchfile": "#c1f12e",
    "Assembly": "#6e4c13", "Solidity": "#aa6746", "Dart": "#00b4ab",
}
NOISE = {"HTML", "CSS", "Jupyter Notebook", "SCSS"}

MARK_START = "<!--ACTIVITY:START-->"
MARK_END = "<!--ACTIVITY:END-->"


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #

def esc(value) -> str:
    return escape(str(value), {'"': "&quot;"})


def fmt(n) -> str:
    if n is None:
        return "—"
    return f"{int(n):,}"


def write_if_changed(path: Path, content: str) -> bool:
    if path.exists() and path.read_text(encoding="utf-8") == content:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return True


def relative_time(when: dt.datetime, now: dt.datetime) -> str:
    seconds = max(int((now - when).total_seconds()), 0)
    if seconds < 60:
        return "just now"
    if seconds < 3600:
        n = seconds // 60
        return f"{n} minute{'s' if n != 1 else ''} ago"
    if seconds < 86400:
        n = seconds // 3600
        return f"{n} hour{'s' if n != 1 else ''} ago"
    days = seconds // 86400
    if days < 30:
        return f"{days} day{'s' if days != 1 else ''} ago"
    months = days // 30
    if months < 12:
        return f"{months} month{'s' if months != 1 else ''} ago"
    years = days // 365
    return f"{years} year{'s' if years != 1 else ''} ago"


# --------------------------------------------------------------------------- #
# SVG scaffolding
# --------------------------------------------------------------------------- #

def frame(theme: dict, name: str, width: int, height: int, aria: str, body: str,
          right_badge: str = "") -> str:
    t = theme
    badge = ""
    if right_badge:
        badge = (
            f'<text x="{width - 22}" y="25" text-anchor="end" font-family="{FONT}" '
            f'font-size="9" letter-spacing="0.8" fill="{t["dim"]}">{esc(right_badge)}</text>\n'
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="t">\n'
        f'<title id="t">{esc(aria)}</title>\n'
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="10" '
        f'fill="{t["panel"]}" stroke="{t["border"]}"/>\n'
        f'<circle cx="22" cy="21" r="3.5" fill="{t["dot1"]}" opacity="0.8"/>\n'
        f'<circle cx="34" cy="21" r="3.5" fill="{t["dot2"]}" opacity="0.8"/>\n'
        f'<circle cx="46" cy="21" r="3.5" fill="{t["dot3"]}" opacity="0.8"/>\n'
        f'<text x="64" y="25" font-family="{FONT}" font-size="11.5" fill="{t["muted"]}">'
        f'<tspan fill="{t["accent"]}">$</tspan> {esc(name)}</text>\n'
        f'{badge}'
        f'{body}'
        f'</svg>\n'
    )


def stat_tile(theme: dict, x: int, y: int, w: int, h: int, label: str, value: str,
              sub: str, accent: str) -> str:
    t = theme
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" '
        f'fill="{t["bay"]}" stroke="{t["border"]}"/>\n'
        f'<rect x="{x + 12}" y="{y}" width="28" height="2.5" rx="1.2" fill="{accent}"/>\n'
        f'<text x="{x + 12}" y="{y + 20}" font-family="{FONT}" font-size="9" '
        f'letter-spacing="0.7" fill="{t["muted"]}">{esc(label)}</text>\n'
        f'<text x="{x + 12}" y="{y + 48}" font-family="{FONT}" font-size="22" '
        f'font-weight="600" fill="{t["text"]}" font-variant-numeric="tabular-nums">'
        f'{esc(value)}</text>\n'
        f'<text x="{x + w - 10}" y="{y + 48}" text-anchor="end" font-family="{FONT}" '
        f'font-size="8.5" fill="{t["dim"]}">{esc(sub)}</text>\n'
    )


def sparkline(theme: dict, weeks: list, x: int, y: int, w: int, h: int) -> str:
    """52-week weekly activity curve with area fill."""
    t = theme
    totals = [sum((d.get("count") or 0) for d in wk[:7]) for wk in (weeks or [])][-52:]
    if not totals or max(totals) == 0:
        return (
            f'<line x1="{x}" y1="{y + h}" x2="{x + w}" y2="{y + h}" '
            f'stroke="{t["border"]}" stroke-dasharray="2 3"/>\n'
        )
    n = len(totals)
    peak = max(totals)
    step = w / max(n - 1, 1)
    pts = [(x + i * step, y + h - (val / peak) * (h - 2)) for i, val in enumerate(totals)]
    line_pts = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
    area_pts = f"{x:.1f},{y + h:.1f} {line_pts} {x + (n - 1) * step:.1f},{y + h:.1f}"
    grad_id = f"spark-{t['bg'].strip('#')}"
    return (
        f'<defs><linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{t["green"]}" stop-opacity="0.28"/>'
        f'<stop offset="1" stop-color="{t["green"]}" stop-opacity="0"/>'
        f'</linearGradient></defs>\n'
        f'<polygon points="{area_pts}" fill="url(#{grad_id})"/>\n'
        f'<polyline points="{line_pts}" fill="none" stroke="{t["green"]}" '
        f'stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"/>\n'
    )


# --------------------------------------------------------------------------- #
# cards
# --------------------------------------------------------------------------- #

def dashboard_card(theme: dict, data: dict, weeks: list, langs: list[tuple[str, float]]) -> str:
    t = theme
    body = []

    # sector bar: three thin timing colours across the top edge (decorative)
    seg_w, gap = (860 - 8) / 3, 4
    for i, colour in enumerate((t["purple"], t["green"], t["amber"])):
        body.append(
            f'<rect x="{20 + i * (seg_w + gap):.1f}" y="38" width="{seg_w:.1f}" '
            f'height="2.5" rx="1.2" fill="{colour}"/>\n'
        )

    # left 2x2 recessed KPI tiles
    body.append(stat_tile(t, 20, 52, 138, 64, "REPOS", fmt(data.get("repos")), "public", t["cyan"]))
    body.append(stat_tile(t, 166, 52, 138, 64, "STARS", fmt(data.get("stars")), "earned", t["amber"]))
    body.append(stat_tile(t, 20, 124, 138, 64, "FOLLOWERS", fmt(data.get("followers")), "network", t["purple"]))
    body.append(stat_tile(t, 166, 124, 138, 64, "COMMITS · 12M", fmt(data.get("commits")), "52w", t["green"]))

    # right panel: 52-week velocity sparkline + heatmap
    body.append(
        f'<rect x="318" y="52" width="562" height="136" rx="8" '
        f'fill="{t["bay"]}" stroke="{t["border"]}"/>\n'
        f'<text x="334" y="68" font-family="{FONT}" font-size="9" '
        f'letter-spacing="0.7" fill="{t["muted"]}">CONTRIBUTION TELEMETRY</text>\n'
    )

    days = [d for w in (weeks or [])[-52:] for d in w[:7]]
    total_contribs = sum((d.get("count") or 0) for d in days)
    active_days = sum(1 for d in days if (d.get("count") or 0) > 0)
    peak_day = max(((d.get("count") or 0) for d in days), default=0)
    summary = f"52W {total_contribs}  ·  ACTIVE {active_days}D  ·  PEAK {peak_day}/D" if days else "52W —"
    body.append(
        f'<text x="864" y="68" text-anchor="end" font-family="{FONT}" font-size="8.5" '
        f'letter-spacing="0.5" fill="{t["dim"]}">{esc(summary)}</text>\n'
    )

    body.append(sparkline(t, weeks, 334, 72, 530, 12))
    body.append(heatmap(t, weeks, 334, 105))

    body.append(
        f'<text x="748" y="182" font-family="{FONT}" font-size="8" fill="{t["dim"]}">less</text>\n'
    )
    for i in range(5):
        body.append(
            f'<rect x="{772 + i * 11}" y="175" width="7" height="7" rx="1.5" '
            f'fill="{t["heat"][i]}"/>\n'
        )
    body.append(
        f'<text x="832" y="182" font-family="{FONT}" font-size="8" fill="{t["dim"]}">more</text>\n'
    )

    # bottom panel: top languages stacked bar + inline legend
    body.append(
        f'<rect x="20" y="198" width="860" height="86" rx="8" '
        f'fill="{t["bay"]}" stroke="{t["border"]}"/>\n'
        f'<text x="36" y="218" font-family="{FONT}" font-size="9" '
        f'letter-spacing="0.7" fill="{t["muted"]}">LANGUAGE DISTRIBUTION</text>\n'
        f'<text x="864" y="218" text-anchor="end" font-family="{FONT}" font-size="8.5" '
        f'letter-spacing="0.6" fill="{t["dim"]}">TOP BY BYTES</text>\n'
    )
    body.append(language_bar(t, langs, 36, 230, 828, 9))
    if len(langs) > 3:
        head = [(n, round(p)) for n, p in langs[:3]]
        other_pct = max(100 - sum(p for _, p in head), 0)
        items = head + [("other", other_pct)]
    else:
        items = [(n, round(p)) for n, p in langs]
    for i, (name, pct) in enumerate(items):
        x = 36 + i * 207
        colour = t["muted"] if name == "other" else LANG_COLOURS.get(name, "#8b949e")
        body.append(
            f'<circle cx="{x + 4}" cy="260" r="4" fill="{colour}"/>\n'
            f'<text x="{x + 15}" y="264" font-family="{FONT}" font-size="10.5" '
            f'fill="{t["text"]}">{esc(name)}</text>\n'
            f'<text x="{x + 118}" y="264" font-family="{FONT}" font-size="10.5" '
            f'fill="{t["muted"]}" font-variant-numeric="tabular-nums">{pct}%</text>\n'
        )

    body.append(
        f'<text x="20" y="300" font-family="{FONT}" font-size="8.5" letter-spacing="0.4" '
        f'fill="{t["dim"]}">self-hosted · rendered from the GitHub API twice a day</text>\n'
        f'<text x="880" y="300" text-anchor="end" font-family="{FONT}" font-size="8.5" '
        f'letter-spacing="0.6" fill="{t["dim"]}">github.com/{esc(OWNER)}</text>\n'
    )

    aria = ("GitHub dashboard: public repositories, stars, followers and commits over the last "
            "year, a 52-week contribution sparkline and heatmap, and top languages by bytes of code")
    return frame(theme, "github --telemetry", 900, 312, aria, "".join(body), "LAST 52 WEEKS")


def heatmap(theme: dict, weeks: list, x0: int, y0: int, cell: int = 8, step: int = 10) -> str:
    """One <path> per intensity level - 364 <rect>s would blow the 30 KB budget."""
    t = theme
    out = []
    if not weeks:
        weeks = [[{"date": "", "count": 0} for _ in range(7)] for _ in range(52)]
    weeks = weeks[-52:]  # keep the most recent year, including the partial week

    buckets: dict[int, list[str]] = {0: [], 1: [], 2: [], 3: [], 4: []}
    last_month = None
    for wi, week in enumerate(weeks):
        first = week[0].get("date") if week else None
        if first and len(first) == 10:
            month = first[5:7]
            if month != last_month:
                out.append(
                    f'<text x="{x0 + wi * step}" y="{y0 - 5}" font-family="{FONT}" '
                    f'font-size="8" fill="{t["muted"]}">{MONTHS[int(month) - 1]}</text>'
                )
                last_month = month
        for di, day in enumerate(week[:7]):
            count = day.get("count") or 0
            level = 0 if count <= 0 else 1 if count <= 2 else 2 if count <= 5 else 3 if count <= 9 else 4
            buckets[level].append(f'M{x0 + wi * step} {y0 + di * step}h{cell}v{cell}h-{cell}z')

    for level, squares in buckets.items():
        if squares:
            out.append(f'<path d="{"".join(squares)}" fill="{t["heat"][level]}"/>')
    return "".join(out)


def language_bar(theme: dict, langs: list[tuple[str, float]], x: int, y: int,
                 w: int, h: int) -> str:
    t = theme
    if not langs:
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4.5" fill="{t["track"]}"/>\n'
    parts = [
        f'<clipPath id="lang"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4.5"/></clipPath>\n',
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4.5" fill="{t["track"]}"/>\n',
        '<g clip-path="url(#lang)">',
    ]
    cursor = float(x)
    for i, (name, pct) in enumerate(langs):
        seg = w * pct / 100
        parts.append(f'<rect x="{cursor:.2f}" y="{y}" width="{seg:.2f}" height="{h}" '
                     f'fill="{LANG_COLOURS.get(name, "#8b949e")}"/>')
        if i > 0 and seg > 2:
            parts.append(f'<line x1="{cursor:.2f}" y1="{y}" x2="{cursor:.2f}" y2="{y + h}" '
                         f'stroke="{t["bay"]}" stroke-width="1.5"/>')
        cursor += seg
    remainder = (x + w) - cursor
    if remainder > 0.5:
        parts.append(f'<line x1="{cursor:.2f}" y1="{y}" x2="{cursor:.2f}" y2="{y + h}" '
                     f'stroke="{t["bay"]}" stroke-width="1.5"/>')
        parts.append(f'<rect x="{cursor:.2f}" y="{y}" width="{remainder:.2f}" height="{h}" '
                     f'fill="{t["muted"]}"/>')
    parts.append("</g>\n")
    return "".join(parts)


def laps_strip(theme: dict, data: dict) -> str:
    """Pit-wall lap counter: 1 commit = 1 lap, animated wheel & sector readouts."""
    t = theme
    cx, cy = 62, 69
    tyre = (
        f'<circle cx="{cx}" cy="{cy}" r="22" fill="none" stroke="{t["border"]}" stroke-width="6"/>\n'
        f'<circle cx="{cx}" cy="{cy}" r="14" fill="none" stroke="{t["border"]}" stroke-width="1" opacity="0.6"/>\n'
        f'<circle cx="{cx}" cy="{cy}" r="22" fill="none" stroke="{t["accent"]}" stroke-width="4" '
        f'stroke-linecap="round" stroke-dasharray="33 105" transform="rotate(-90 {cx} {cy})">'
        f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" '
        f'to="360 {cx} {cy}" dur="12s" repeatCount="indefinite"/></circle>\n'
        f'<circle cx="{cx}" cy="{cy}" r="22" fill="none" stroke="{t["purple"]}" stroke-width="2.5" '
        f'stroke-linecap="round" stroke-dasharray="15 123" transform="rotate(90 {cx} {cy})">'
        f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" '
        f'to="360 {cx} {cy}" dur="12s" repeatCount="indefinite"/></circle>\n'
        f'<g stroke="{t["muted"]}" stroke-width="1.2" opacity="0.55">\n'
        f'  <line x1="{cx}" y1="{cy - 12}" x2="{cx}" y2="{cy + 12}"/>\n'
        f'  <line x1="{cx - 12}" y1="{cy}" x2="{cx + 12}" y2="{cy}"/>\n'
        f'  <animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" '
        f'to="360 {cx} {cy}" dur="12s" repeatCount="indefinite"/>\n'
        f'</g>\n'
        f'<circle cx="{cx}" cy="{cy}" r="4.5" fill="{t["bay"]}" stroke="{t["accent"]}" stroke-width="2"/>\n'
    )
    bays = [
        (114, "SECTOR 1 · THIS MONTH", fmt(data.get("month")), t["text"], 20, t["accent"]),
        (322, "SECTOR 2 · THIS YEAR", fmt(data.get("year")), t["text"], 20, t["green"]),
        (530, "SECTOR 3 · FASTEST LAP", data.get("best") or "—", t["purple"], 15, t["purple"]),
    ]
    body = [
        f'<rect x="20" y="38" width="860" height="62" rx="8" fill="{t["bay"]}" stroke="{t["border"]}"/>\n',
        tyre,
    ]
    for bx, label, value, colour, size, pip in bays:
        body.append(
            f'<line x1="{bx - 10}" y1="48" x2="{bx - 10}" y2="90" stroke="{t["border"]}" stroke-dasharray="2 3"/>\n'
            f'<circle cx="{bx + 4}" cy="55" r="2.5" fill="{pip}"/>\n'
            f'<text x="{bx + 12}" y="58" font-family="{FONT}" font-size="8.5" letter-spacing="0.7" '
            f'fill="{t["muted"]}">{label}</text>\n'
            f'<text x="{bx + 2}" y="84" font-family="{FONT}" font-size="{size}" font-weight="600" '
            f'fill="{colour}" font-variant-numeric="tabular-nums">{esc(value)}</text>\n'
        )
    # subtle 4x2 checkered finish glyph on right
    for row in range(2):
        for col in range(4):
            fill = t["border"] if (row + col) % 2 == 0 else t["panel"]
            body.append(f'<rect x="{842 + col * 5}" y="{64 + row * 5}" width="5" height="5" fill="{fill}"/>\n')
    aria = ("Lap counter: commits this month and this year, the best single day, "
            "and 1 commit = 1 lap")
    return frame(theme, "telemetry --laps", 900, 112, aria, "".join(body), "1 COMMIT = 1 LAP")


# --------------------------------------------------------------------------- #
# GitHub data
# --------------------------------------------------------------------------- #

def get(url: str, token: str, **params):
    resp = requests.get(
        url, headers={"Authorization": f"Bearer {token}",
                      "Accept": "application/vnd.github+json", "User-Agent": UA},
        params=params, timeout=20,
    )
    resp.raise_for_status()
    return resp.json()


def graphql(query: str, variables: dict, token: str) -> dict:
    resp = requests.post(
        GRAPHQL, json={"query": query, "variables": variables},
        headers={"Authorization": f"Bearer {token}", "User-Agent": UA}, timeout=20,
    )
    resp.raise_for_status()
    payload = resp.json()
    if "errors" in payload:
        raise RuntimeError(payload["errors"][0].get("message", "GraphQL error"))
    return payload["data"]


CONTRIB_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    followers { totalCount }
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      totalPullRequestContributions
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def collect(token: str) -> dict:
    user = get(f"{API}/users/{OWNER}", token)
    repos = get(f"{API}/users/{OWNER}/repos", token, per_page=100, type="owner", sort="pushed")
    mine = [r for r in repos if not r.get("fork") and not r.get("private")]

    now = dt.datetime.now(dt.timezone.utc)
    iso = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")
    year_from = now - dt.timedelta(days=365)

    gql = graphql(CONTRIB_QUERY, {"login": OWNER, "from": iso(year_from), "to": iso(now)}, token)
    cal = gql["user"]["contributionsCollection"]

    month_from = now - dt.timedelta(days=30)
    month = graphql(CONTRIB_QUERY,
                    {"login": OWNER, "from": iso(month_from), "to": iso(now)}, token)
    month_commits = month["user"]["contributionsCollection"]["totalCommitContributions"]

    weeks = [
        [{"date": d["date"], "count": d["contributionCount"]} for d in w["contributionDays"]]
        for w in cal["contributionCalendar"]["weeks"]
    ]
    best_day = max((d["count"] for w in weeks for d in w), default=0)

    lang_bytes: dict[str, int] = {}
    for repo in mine[:30]:
        try:
            for name, count in get(f"{API}/repos/{OWNER}/{repo['name']}/languages", token).items():
                lang_bytes[name] = lang_bytes.get(name, 0) + count
        except Exception:
            continue

    events = []
    for ev in get(f"{API}/users/{OWNER}/events/public", token, per_page=30):
        repo = ev.get("repo", {}).get("name", "")
        if repo.lower() == f"{OWNER}/geeky-hamster".lower():
            continue
        line = event_line(ev, repo, now)
        if line:
            events.append(line)
        if len(events) == 5:
            break

    return {
        "stats": {
            "repos": len(mine),
            "stars": sum(r.get("stargazers_count", 0) for r in mine),
            "followers": user.get("followers", gql["user"]["followers"]["totalCount"]),
            "commits": cal["totalCommitContributions"],
            "prs": cal["totalPullRequestContributions"],
        },
        "languages": top_languages(lang_bytes),
        "laps": {
            "month": month_commits,
            "year": cal["totalCommitContributions"],
            "best": f"{best_day} contributions in a day" if best_day else "—",
        },
        "weeks": weeks,
        "events": events,
    }


def top_languages(lang_bytes: dict[str, int]) -> list[tuple[str, float]]:
    total = sum(lang_bytes.values())
    if not total:
        return []
    noise = sum(v for k, v in lang_bytes.items() if k in NOISE)
    if noise / total > 0.40:
        for key in NOISE:
            lang_bytes.pop(key, None)
        total = sum(lang_bytes.values())
        if not total:
            return []
    ranked = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)[:6]
    return [(name, bytes_ / total * 100) for name, bytes_ in ranked]


def event_line(ev: dict, repo: str, now: dt.datetime) -> str | None:
    kind = ev.get("type", "")
    url = f"https://github.com/{repo}"
    name = repo.split("/")[-1]
    try:
        when = dt.datetime.fromisoformat(ev["created_at"].replace("Z", "+00:00"))
    except Exception:
        return None
    ago = relative_time(when, now)
    if kind == "PushEvent":
        what = "pushed to"
    elif kind == "PullRequestEvent":
        action = ev.get("payload", {}).get("action", "opened")
        what = f"{action} a pull request in"
    elif kind == "CreateEvent":
        ref = ev.get("payload", {}).get("ref_type", "repository")
        what = f"created a {ref} in" if ref != "repository" else "created"
    elif kind == "ReleaseEvent":
        what = "published a release in"
    else:
        return None
    return f"- {what} [{name}]({url}) · {ago}"


# --------------------------------------------------------------------------- #
# README activity block
# --------------------------------------------------------------------------- #

def update_activity(readme: Path, events: list[str]) -> bool:
    if not readme.exists():
        return False
    text = readme.read_text(encoding="utf-8")
    if MARK_START not in text or MARK_END not in text:
        print("  ! activity markers not found, README left alone")
        return False
    # the profile page no longer covers security-lab; keep it out of the feed
    events = [e for e in events if "security-lab" not in e]
    head, rest = text.split(MARK_START, 1)
    _, tail = rest.split(MARK_END, 1)
    block = "\n".join(events) if events else "_No public activity in the last 90 days._"
    updated = f"{head}{MARK_START}\n{block}\n{MARK_END}{tail}"
    if updated == text:
        return False
    readme.write_text(updated, encoding="utf-8")
    return True


# --------------------------------------------------------------------------- #
# entry point
# --------------------------------------------------------------------------- #

PLACEHOLDER = {
    "stats": {"repos": None, "stars": None, "followers": None, "commits": None, "prs": None},
    "languages": [],
    "laps": {"month": None, "year": None, "best": "—"},
    "weeks": [],
    "events": [],
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true", help="write to a temp directory")
    ap.add_argument("--placeholder", action="store_true", help="render empty cards, no API calls")
    ap.add_argument("--seed-json", help="render cards from a local JSON snapshot (offline)")
    ap.add_argument("--out", help="output directory (defaults to the repo root)")
    args = ap.parse_args()

    root = Path(__file__).resolve().parent.parent
    if args.out:
        out = Path(args.out).resolve()
    elif args.dry_run:
        out = Path(tempfile.mkdtemp(prefix="cards-"))
    else:
        out = root
    out.mkdir(parents=True, exist_ok=True)

    if args.dry_run and (root / "README.md").exists():
        shutil.copy2(root / "README.md", out / "README.md")

    if args.placeholder:
        data = PLACEHOLDER
    elif args.seed_json:
        data = json.loads(Path(args.seed_json).read_text(encoding="utf-8"))
        data["languages"] = [tuple(x) for x in data.get("languages", [])]
    else:
        token = os.environ.get("GITHUB_TOKEN", "").strip()
        if not token:
            print("warning: GITHUB_TOKEN is not set - leaving cards untouched")
            return 0
        try:
            data = collect(token)
        except Exception as exc:  # fail soft by design
            print(f"warning: could not fetch GitHub data ({exc.__class__.__name__}: {exc}); "
                  f"leaving existing files untouched")
            return 0

    written = []
    for scheme, theme in THEMES.items():
        files = {
            f"assets/cards/dashboard-{scheme}.svg":
                dashboard_card(theme, data["stats"], data["weeks"], data["languages"]),
            f"assets/cards/laps-{scheme}.svg": laps_strip(theme, data["laps"]),
        }
        for rel, content in files.items():
            if write_if_changed(out / rel, content):
                written.append(rel)

    if not args.placeholder and not args.seed_json and update_activity(out / "README.md", data["events"]):
        written.append("README.md")

    if written:
        print("updated: " + ", ".join(written))
    else:
        print("nothing to do - all files current")
    if args.dry_run:
        print(f"dry run output: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
