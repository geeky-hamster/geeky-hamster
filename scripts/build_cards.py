#!/usr/bin/env python3
"""Generate the profile's self-hosted SVG cards and refresh the activity block.

Everything on the profile page that looks like a third-party stat service is
rendered here instead, from the GitHub API, into six static SVGs (three cards,
each in a dark and a light variant).

Usage
    python scripts/build_cards.py              # normal run (needs GITHUB_TOKEN)
    python scripts/build_cards.py --dry-run    # write to a temp dir, touch nothing
    python scripts/build_cards.py --placeholder  # offline layout check, no API calls

Environment
    GITHUB_TOKEN              required for a real run
    GITHUB_REPOSITORY_OWNER   defaults to "geeky-hamster"

The script is deliberately fail-soft: any API problem leaves the existing files
untouched, prints a warning and exits 0, so a red workflow never blocks the
profile. Files are written only when their bytes actually change.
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
except ImportError:  # pragma: no cover - requests is installed by the workflow
    requests = None

OWNER = os.environ.get("GITHUB_REPOSITORY_OWNER") or "geeky-hamster"
API = "https://api.github.com"
GRAPHQL = "https://api.github.com/graphql"
UA = "geeky-hamster-profile-cards"

CARD_W, CARD_H = 495, 195
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"

THEMES = {
    "dark": {
        "bg": "#0d1117", "panel": "#161b22", "border": "#30363d",
        "text": "#c9d1d9", "muted": "#8b949e", "green": "#3fb950",
        "cyan": "#58a6ff", "amber": "#d29922", "accent": "#ff7a1a",
        "purple": "#a371f7", "dot1": "#ff5f56", "dot2": "#ffbd2e",
        "dot3": "#27c93f", "track": "#21262d",
    },
    "light": {
        "bg": "#ffffff", "panel": "#f6f8fa", "border": "#d0d7de",
        "text": "#24292f", "muted": "#57606a", "green": "#1a7f37",
        "cyan": "#0969da", "amber": "#9a6700", "accent": "#c2410c",
        "purple": "#8250df", "dot1": "#e5534b", "dot2": "#d4a72c",
        "dot3": "#57ab5a", "track": "#eaeef2",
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
    "Makefile": "#427819", "Batchfile": "#c1f12e", "TeX": "#3d6117",
    "Assembly": "#6e4c13", "Solidity": "#aa6746", "Dart": "#00b4ab",
}
NOISE = {"HTML", "CSS", "Jupyter Notebook", "SCSS"}

MARK_START = "<!--ACTIVITY:START-->"
MARK_END = "<!--ACTIVITY:END-->"


# --------------------------------------------------------------------------- #
# small helpers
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
    delta = now - when
    seconds = max(int(delta.total_seconds()), 0)
    if seconds < 60:
        return "just now"
    if seconds < 3600:
        minutes = seconds // 60
        return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
    if seconds < 86400:
        hours = seconds // 3600
        return f"{hours} hour{'s' if hours != 1 else ''} ago"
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

def frame(theme: dict, name: str, aria: str, body: str) -> str:
    """Card shell: rounded panel, border, three window-control dots, "$ ~/name"."""
    t = theme
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_W}" height="{CARD_H}" '
        f'viewBox="0 0 {CARD_W} {CARD_H}" role="img" aria-labelledby="t">\n'
        f'<title id="t">{esc(aria)}</title>\n'
        f'<rect x="0.5" y="0.5" width="{CARD_W - 1}" height="{CARD_H - 1}" rx="10" '
        f'fill="{t["panel"]}" stroke="{t["border"]}"/>\n'
        f'<circle cx="25" cy="20" r="3.5" fill="{t["dot1"]}" opacity="0.75"/>\n'
        f'<circle cx="36" cy="20" r="3.5" fill="{t["dot2"]}" opacity="0.75"/>\n'
        f'<circle cx="47" cy="20" r="3.5" fill="{t["dot3"]}" opacity="0.75"/>\n'
        f'<text x="64" y="24" font-family="{FONT}" font-size="12" fill="{t["muted"]}">'
        f'<tspan fill="{t["accent"]}">$</tspan> {esc(name)}</text>\n'
        f'{body}'
        f'</svg>\n'
    )


def row(theme: dict, y: int, label: str, value: str, colour: str | None = None,
        value_size: float = 13.5) -> str:
    t = theme
    return (
        f'<text x="26" y="{y}" font-family="{FONT}" font-size="11.5" '
        f'fill="{t["muted"]}">{esc(label)}</text>\n'
        f'<text x="{CARD_W - 26}" y="{y}" text-anchor="end" font-family="{FONT}" '
        f'font-size="{value_size}" font-weight="600" fill="{colour or t["text"]}" '
        f'font-variant-numeric="tabular-nums">{esc(value)}</text>\n'
    )


# --------------------------------------------------------------------------- #
# cards
# --------------------------------------------------------------------------- #

def stats_card(theme: dict, data: dict) -> str:
    t = theme
    segments = (t["purple"], t["green"], t["amber"])
    seg_w, gap = (CARD_W - 52 - 8) / 3, 4
    bar = "".join(
        f'<rect x="{26 + i * (seg_w + gap):.1f}" y="33" width="{seg_w:.1f}" '
        f'height="3" rx="1.5" fill="{c}"/>'
        for i, c in enumerate(segments)
    )
    rows = [
        ("public repos", fmt(data.get("repos"))),
        ("stars earned", fmt(data.get("stars"))),
        ("followers", fmt(data.get("followers"))),
        ("commits · last year", fmt(data.get("commits"))),
        ("pull requests · last year", fmt(data.get("prs"))),
    ]
    body = bar + "".join(row(t, 70 + i * 26, label, value) for i, (label, value) in enumerate(rows))
    aria = ("GitHub stats card: public repositories, stars earned, followers, "
            "commits in the last year, pull requests in the last year")
    return frame(theme, "stats", aria, body)


def languages_card(theme: dict, langs: list[tuple[str, float]]) -> str:
    t = theme
    x0, y0, w, h = 26, 52, CARD_W - 52, 14
    parts = []
    if not langs:
        parts.append(
            f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" rx="7" fill="{t["track"]}"/>'
        )
        parts.append(
            f'<text x="{x0}" y="{y0 + 46}" font-family="{FONT}" font-size="11.5" '
            f'fill="{t["muted"]}">populated on the first workflow run</text>\n'
        )
    else:
        bar = []
        cursor = x0
        for i, (name, pct) in enumerate(langs):
            seg = w * pct / 100
            right = 7 if i == len(langs) - 1 else 0
            bar.append(
                f'<rect x="{cursor:.2f}" y="{y0}" width="{seg:.2f}" height="{h}" '
                f'rx="{right}" fill="{LANG_COLOURS.get(name, "#8b949e")}"/>'
            )
            cursor += seg
        parts.append(
            f'<clipPath id="bar"><rect x="{x0}" y="{y0}" width="{w}" height="{h}" rx="7"/></clipPath>\n'
            f'<g clip-path="url(#bar)">{"".join(bar)}</g>\n'
        )
        for i, (name, pct) in enumerate(langs[:6]):
            col = i % 2
            line = i // 2
            cx = 26 + col * 224
            cy = 98 + line * 25
            parts.append(
                f'<rect x="{cx}" y="{cy - 7}" width="8" height="8" rx="2" '
                f'fill="{LANG_COLOURS.get(name, "#8b949e")}"/>\n'
                f'<text x="{cx + 15}" y="{cy}" font-family="{FONT}" font-size="11.5" '
                f'fill="{t["text"]}">{esc(name)}</text>\n'
                f'<text x="{cx + 176}" y="{cy}" text-anchor="end" font-family="{FONT}" '
                f'font-size="11.5" fill="{t["muted"]}">{pct:.0f}%</text>\n'
            )
    aria = "Top languages by bytes of code, as a stacked bar with a legend"
    return frame(theme, "languages", aria, "".join(parts))


def laps_card(theme: dict, data: dict) -> str:
    """Lap counter: 1 commit = 1 lap, with a slowly rotating tyre glyph."""
    t = theme
    cx, cy, r = 431, 110, 30
    ring = t["border"]
    tyre = (
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{ring}" stroke-width="8"/>\n'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{t["accent"]}" '
        f'stroke-width="8" stroke-linecap="round" stroke-dasharray="47 142" '
        f'transform="rotate(-90 {cx} {cy})">'
        f'<animateTransform attributeName="transform" type="rotate" '
        f'from="0 {cx} {cy}" to="360 {cx} {cy}" dur="14s" repeatCount="indefinite"/>'
        f'</circle>\n'
        f'<circle cx="{cx}" cy="{cy}" r="{r - 12}" fill="none" stroke="{ring}" '
        f'stroke-width="1" opacity="0.7"/>\n'
    )
    blocks = [
        ("laps this month", fmt(data.get("month")), t["text"], 19),
        ("laps this year", fmt(data.get("year")), t["text"], 19),
        ("fastest lap", data.get("best") or "—", t["purple"], 14),
    ]
    body = tyre
    for i, (label, value, colour, size) in enumerate(blocks):
        top = 62 + i * 42
        body += (
            f'<text x="26" y="{top}" font-family="{FONT}" font-size="10.5" '
            f'letter-spacing="0.4" fill="{t["muted"]}">{esc(label)}</text>\n'
            f'<text x="26" y="{top + 21}" font-family="{FONT}" font-size="{size}" '
            f'font-weight="600" fill="{colour}" font-variant-numeric="tabular-nums">'
            f'{esc(value)}</text>\n'
        )
    body += (
        f'<text x="26" y="186" font-family="{FONT}" font-size="9.5" '
        f'fill="{t["muted"]}">1 commit = 1 lap</text>\n'
    )
    aria = ("Lap counter: commits this month and this year, and the best single day, "
            "1 commit = 1 lap")
    return frame(theme, "laps", aria, body)


# --------------------------------------------------------------------------- #
# GitHub data
# --------------------------------------------------------------------------- #

def get(url: str, token: str, **params):
    resp = requests.get(
        url, headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                      "User-Agent": UA}, params=params, timeout=20,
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
      totalIssueContributions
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
    gql_month = graphql(CONTRIB_QUERY, {"login": OWNER, "from": iso(month_from), "to": iso(now)}, token)
    month_commits = gql_month["user"]["contributionsCollection"]["totalCommitContributions"]

    days = [
        d for week in cal["contributionCalendar"]["weeks"] for d in week["contributionDays"]
    ]
    best_day = max((d["contributionCount"] for d in days), default=0)

    lang_bytes: dict[str, int] = {}
    for repo in mine[:30]:
        try:
            for name, count in get(f"{API}/repos/{OWNER}/{repo['name']}/languages", token).items():
                lang_bytes[name] = lang_bytes.get(name, 0) + count
        except Exception:
            continue

    langs = top_languages(lang_bytes)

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
        "languages": langs,
        "laps": {
            "month": month_commits,
            "year": cal["totalCommitContributions"],
            "best": f"{best_day} contributions in a day" if best_day else "—",
        },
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
    "events": [],
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true", help="write to a temp directory")
    ap.add_argument("--placeholder", action="store_true", help="render empty cards, no API calls")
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
            f"assets/cards/stats-{scheme}.svg": stats_card(theme, data["stats"]),
            f"assets/cards/languages-{scheme}.svg": languages_card(theme, data["languages"]),
            f"assets/cards/laps-{scheme}.svg": laps_card(theme, data["laps"]),
        }
        for rel, content in files.items():
            if write_if_changed(out / rel, content):
                written.append(rel)

    if not args.placeholder and update_activity(out / "README.md", data["events"]):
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
