#!/usr/bin/env python3
"""Generate the profile's self-hosted SVG stats and refresh the activity block.

Each card is rendered in a dark and a light variant:

    assets/cards/dashboard-*.svg          wide GitHub stats and heatmap
    assets/cards/dashboard-compact-*.svg  stacked layout for narrow screens
    assets/cards/laps-*.svg               legacy lap counter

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

WORKBENCH_THEMES = {
    "dark": {
        "bg": "#131b15", "panel": "#1a251d", "border": "#37493a",
        "text": "#f3f8ec", "muted": "#b5c8b2", "accent": "#cdf788",
        "heat": ["#2a392d", "#3b5537", "#557d45", "#8ab760", "#cdf788"],
    },
    "light": {
        "bg": "#f3f7ed", "panel": "#fafcf6", "border": "#c3d1bc",
        "text": "#182b20", "muted": "#455e49", "accent": "#306238",
        "heat": ["#e5eddf", "#c2dfad", "#91be79", "#5e964f", "#306238"],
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


# --------------------------------------------------------------------------- #
# cards
# --------------------------------------------------------------------------- #

def dashboard_card(theme: dict, data: dict, weeks: list, langs: list[tuple[str, float]],
                   *, compact: bool = False) -> str:
    t = theme
    width, height = (480, 599) if compact else (900, 352)
    margin = 18 if compact else 22
    gap = 12
    cols = 2 if compact else 4
    cell = (width - 2 * margin - (cols - 1) * gap) // cols
    metrics = (
        ("PUBLIC REPOS", "repos"), ("STARS", "stars"),
        ("FOLLOWERS", "followers"), ("COMMITS / 12 MO", "commits"),
    )

    def panel(x: int, y: int, w: int, h: int) -> str:
        return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="11" '
                f'fill="{t["panel"]}" stroke="{t["border"]}"/>\n')

    def text(x: int, y: int, value: str, size: int = 16, *,
             fill: str | None = None, weight: int = 500, right: bool = False) -> str:
        anchor = ' text-anchor="end"' if right else ""
        return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                f'fill="{fill or t["muted"]}"{anchor}>{esc(value)}</text>\n')

    caption = f'AS OF {data["as_of"]} UTC' if data.get("as_of") else "GITHUB DATA"
    body = [
        f'<circle cx="{margin + 10}" cy="27" r="4" fill="{t["accent"]}"/>\n',
        text(margin + 23, 32, "GITHUB TELEMETRY", 16, fill=t["text"], weight=700),
        text(width - margin - 5, 32, caption, 13, right=True),
    ]
    for i, (label, key) in enumerate(metrics):
        x = margin + i % cols * (cell + gap)
        y = 54 + i // cols * 100
        body.extend((
            panel(x, y, cell, 88),
            text(x + 16, y + 28, label, 16, weight=600),
            text(x + 14, y + 72, fmt(data.get(key)), 44,
                 fill=t["accent"] if key == "commits" else t["text"], weight=700),
        ))

    chart_x, chart_y = margin, 254 if compact else 154
    chart_w = width - 2 * margin if compact else 570
    chart_h = 176
    total = sum((day.get("count") or 0) for week in weeks[-52:] for day in week[:7])
    count = f"{total:,} / 52 WEEKS" if weeks else "NO DATA"
    body.extend((
        panel(chart_x, chart_y, chart_w, chart_h),
        text(chart_x + 16, chart_y + 28, "CONTRIBUTIONS", 16, fill=t["text"], weight=700),
        text(chart_x + chart_w - 16, chart_y + 28, count, 14, right=True),
        heatmap(t, weeks, chart_x + 16, chart_y + 64,
                cell=6 if compact else 8, step_x=8 if compact else 10.4),
        text(chart_x + 16, chart_y + 157, "LESS", 12),
        text(chart_x + 117, chart_y + 157, "MORE", 12),
    ))
    for i, shade in enumerate(t["heat"]):
        body.append(
            f'<rect x="{chart_x + 54 + 11 * i}" y="{chart_y + 148}" width="8" '
            f'height="8" rx="1" fill="{shade}"/>\n'
        )

    lang_x, lang_y = (margin, 442) if compact else (chart_x + chart_w + gap, chart_y)
    lang_w = width - margin - lang_x
    head = langs[:3]
    body.extend((
        panel(lang_x, lang_y, lang_w, 139 if compact else chart_h),
        text(lang_x + 16, lang_y + 28, "TOP LANGUAGES", 16, fill=t["text"], weight=700),
        text(lang_x + lang_w - 16, lang_y + 28, "BY BYTES", 12, right=True),
        language_bar(t, head, lang_x + 16, lang_y + 43, lang_w - 32, 8),
    ))
    for i, (name, pct) in enumerate(head):
        y = lang_y + 76 + i * 23
        colour = LANG_COLOURS.get(name, t["muted"])
        label = name if len(name) <= 19 else name[:18].rstrip() + "…"
        body.append(
            f'<circle cx="{lang_x + 20}" cy="{y - 5}" r="4" fill="{colour}"/>\n'
        )
        body.append(text(lang_x + 32, y, label, 15, fill=t["text"]))
        body.append(text(lang_x + lang_w - 16, y, f"{pct:.0f}%", 15, right=True))
    if not head:
        body.append(text(lang_x + 16, lang_y + 76, "No language data", 15))

    aria = "; ".join(f"{fmt(data.get(key))} {label.lower()}" for label, key in metrics)
    aria += f". Contribution heatmap: {count.lower()}. Top languages by bytes."
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="t">\n'
        f'<title id="t">{esc(aria)}</title>\n'
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="16" '
        f'fill="{t["bg"]}" stroke="{t["border"]}"/>\n'
        f'<g font-family="{FONT}" font-variant-numeric="tabular-nums">\n'
        + "".join(body) + '</g>\n</svg>\n'
    )


def heatmap(theme: dict, weeks: list, x0: int, y0: int, *, cell: int, step_x: float) -> str:
    """Use one compact path per intensity level; weeks begin on Sunday."""
    out = []
    if not weeks:
        weeks = [[{"count": 0}] * 7 for _ in range(52)]

    buckets: list[list[str]] = [[] for _ in range(5)]
    last_month = None
    last_label_week = -4
    for wi, week in enumerate(weeks[-52:]):
        x = f"{x0 + wi * step_x:g}"
        for di, day in enumerate(week[:7]):
            date = dt.date.fromisoformat(day["date"]) if day.get("date") else None
            if date and date.month != last_month and wi - last_label_week >= 4:
                out.append(
                    f'<text x="{x}" y="{y0 - 7}" font-size="11" fill="{theme["muted"]}">'
                    f'{MONTHS[date.month - 1]}</text>\n'
                )
                last_month, last_label_week = date.month, wi
            row = (date.weekday() + 1) % 7 if date else di
            count = day.get("count") or 0
            level = sum(count > threshold for threshold in (0, 2, 5, 9))
            buckets[level].append(f'M{x} {y0 + row * 10}h{cell}v{cell}h-{cell}z')

    for level, squares in enumerate(buckets):
        if squares:
            out.append(f'<path d="{"".join(squares)}" fill="{theme["heat"][level]}"/>\n')
    return "".join(out)


def language_bar(theme: dict, langs: list[tuple[str, float]], x: int, y: int,
                 w: int, h: int) -> str:
    parts = [
        f'<defs><clipPath id="lang"><rect x="{x}" y="{y}" width="{w}" height="{h}" '
        f'rx="{h / 2:g}"/></clipPath></defs>\n',
        f'<g clip-path="url(#lang)"><rect x="{x}" y="{y}" width="{w}" height="{h}" '
        f'fill="{theme["heat"][0]}"/>\n',
    ]
    cursor = float(x)
    for name, pct in langs:
        seg = w * pct / 100
        parts.append(f'<rect x="{cursor:.2f}" y="{y}" width="{seg:.2f}" height="{h}" '
                     f'fill="{LANG_COLOURS.get(name, theme["muted"])}"/>\n')
        cursor += seg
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
    excluded_repos = {f"{OWNER}/{OWNER}".lower(), f"{OWNER}/security-lab".lower()}
    for ev in get(f"{API}/users/{OWNER}/events/public", token, per_page=30):
        repo = ev.get("repo", {}).get("name", "")
        if not repo or repo.lower() in excluded_repos:
            continue
        line = event_line(ev, repo)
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
            "as_of": now.date().isoformat(),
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


def event_line(ev: dict, repo: str) -> str | None:
    kind = ev.get("type", "")
    url = f"https://github.com/{repo}"
    name = repo.split("/")[-1]
    try:
        when = dt.datetime.fromisoformat(ev["created_at"].replace("Z", "+00:00"))
    except Exception:
        return None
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
    return f"- {what.capitalize()} [{name}]({url}) · {when.date().isoformat()}"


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
        workbench = WORKBENCH_THEMES[scheme]
        files = {
            f"assets/cards/dashboard-{scheme}.svg":
                dashboard_card(workbench, data["stats"], data["weeks"], data["languages"]),
            f"assets/cards/dashboard-compact-{scheme}.svg":
                dashboard_card(workbench, data["stats"], data["weeks"], data["languages"], compact=True),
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
