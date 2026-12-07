#!/usr/bin/env python3
"""Generate the profile's self-hosted SVG stats and refresh the activity block.

Two images are rendered, each in a dark and a light variant:

    assets/cards/dashboard-*.svg   900x260  four headline numbers, a 52-week
                                             contribution heatmap, language bar
    assets/cards/laps-*.svg        900x96   lap counter (1 commit = 1 lap)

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
        "bg": "#0d1117", "panel": "#161b22", "border": "#30363d",
        "text": "#c9d1d9", "muted": "#8b949e", "green": "#3fb950",
        "cyan": "#58a6ff", "amber": "#d29922", "accent": "#ff7a1a",
        "purple": "#a371f7", "dot1": "#ff5f56", "dot2": "#ffbd2e",
        "dot3": "#27c93f", "track": "#21262d",
        "heat": ["#21262d", "#0e4429", "#006d32", "#26a641", "#39d353"],
    },
    "light": {
        "bg": "#ffffff", "panel": "#f6f8fa", "border": "#d0d7de",
        "text": "#24292f", "muted": "#57606a", "green": "#1a7f37",
        "cyan": "#0969da", "amber": "#9a6700", "accent": "#c2410c",
        "purple": "#8250df", "dot1": "#e5534b", "dot2": "#d4a72c",
        "dot3": "#57ab5a", "track": "#eaeef2",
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

def frame(theme: dict, name: str, width: int, height: int, aria: str, body: str) -> str:
    t = theme
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="t">\n'
        f'<title id="t">{esc(aria)}</title>\n'
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="10" '
        f'fill="{t["panel"]}" stroke="{t["border"]}"/>\n'
        f'<circle cx="25" cy="20" r="3.5" fill="{t["dot1"]}" opacity="0.75"/>\n'
        f'<circle cx="36" cy="20" r="3.5" fill="{t["dot2"]}" opacity="0.75"/>\n'
        f'<circle cx="47" cy="20" r="3.5" fill="{t["dot3"]}" opacity="0.75"/>\n'
        f'<text x="64" y="24" font-family="{FONT}" font-size="12" fill="{t["muted"]}">'
        f'<tspan fill="{t["accent"]}">$</tspan> {esc(name)}</text>\n'
        f'{body}'
        f'</svg>\n'
    )


def stat_block(theme: dict, x: int, label_y: int, label: str, value: str) -> str:
    t = theme
    return (
        f'<text x="{x}" y="{label_y}" font-family="{FONT}" font-size="10" '
        f'letter-spacing="0.5" fill="{t["muted"]}">{esc(label)}</text>\n'
        f'<text x="{x}" y="{label_y + 26}" font-family="{FONT}" font-size="24" '
        f'font-weight="600" fill="{t["text"]}" font-variant-numeric="tabular-nums">'
        f'{esc(value)}</text>\n'
    )


# --------------------------------------------------------------------------- #
# cards
# --------------------------------------------------------------------------- #

def dashboard_card(theme: dict, data: dict, weeks: list, langs: list[tuple[str, float]]) -> str:
    t = theme
    body = []

    body.append(
        f'<text x="874" y="24" text-anchor="end" font-family="{FONT}" font-size="9.5" '
        f'letter-spacing="0.6" fill="{t["muted"]}">LAST 52 WEEKS</text>\n'
    )

    # sector bar: three thin timing colours across the top edge (decorative)
    seg_w, gap = (848 - 8) / 3, 4
    for i, colour in enumerate((t["purple"], t["green"], t["amber"])):
        body.append(
            f'<rect x="{26 + i * (seg_w + gap):.1f}" y="38" width="{seg_w:.1f}" '
            f'height="3" rx="1.5" fill="{colour}"/>\n'
        )

    # headline numbers, 2x2 on the left
    body.append(stat_block(t, 26, 72, "REPOS", fmt(data.get("repos"))))
    body.append(stat_block(t, 176, 72, "STARS", fmt(data.get("stars"))))
    body.append(stat_block(t, 26, 130, "FOLLOWERS", fmt(data.get("followers"))))
    body.append(stat_block(t, 176, 130, "COMMITS · 12 MO", fmt(data.get("commits"))))

    body.append(heatmap(t, weeks, 336, 66))
    body.append(
        f'<text x="751" y="150" font-family="{FONT}" font-size="9" '
        f'fill="{t["muted"]}">less</text>\n'
    )
    for i in range(5):
        body.append(
            f'<rect x="{776 + i * 11}" y="143" width="8" height="8" rx="2" '
            f'fill="{t["heat"][i]}"/>\n'
        )
    body.append(
        f'<text x="836" y="150" font-family="{FONT}" font-size="9" '
        f'fill="{t["muted"]}">more</text>\n'
    )

    # top languages: one stacked bar plus an inline legend; the legend names the
    # first three and folds the rest into "other" so the percentages total 100
    body.append(language_bar(t, langs, 26, 176, 848, 8))
    if len(langs) > 3:
        head = [(n, round(p)) for n, p in langs[:3]]
        other_pct = max(100 - sum(p for _, p in head), 0)
        items = head + [("other", other_pct)]
    else:
        items = [(n, round(p)) for n, p in langs]
    for i, (name, pct) in enumerate(items):
        x = 26 + i * 212
        colour = t["muted"] if name == "other" else LANG_COLOURS.get(name, "#8b949e")
        body.append(
            f'<circle cx="{x + 4}" cy="{196}" r="4" fill="{colour}"/>\n'
            f'<text x="{x + 15}" y="{200}" font-family="{FONT}" font-size="10.5" '
            f'fill="{t["text"]}">{esc(name)}</text>\n'
            f'<text x="{x + 150}" y="{200}" font-family="{FONT}" font-size="10.5" '
            f'fill="{t["muted"]}">{pct}%</text>\n'
        )

    body.append(
        f'<text x="26" y="232" font-family="{FONT}" font-size="9" letter-spacing="0.4" '
        f'fill="{t["muted"]}">self-hosted · rendered from the GitHub API twice a day</text>\n'
    )

    aria = ("GitHub dashboard: public repositories, stars, followers and commits over the last "
            "year, a 52-week contribution heatmap, and top languages by bytes of code")
    return frame(theme, "github", 900, 260, aria, "".join(body))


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
                    f'<text x="{x0 + wi * step}" y="{y0 - 6}" font-family="{FONT}" '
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
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{t["track"]}"/>\n'
    parts = [
        f'<clipPath id="lang"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4"/></clipPath>\n',
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{t["track"]}"/>\n',
        '<g clip-path="url(#lang)">',
    ]
    cursor = float(x)
    for name, pct in langs:
        seg = w * pct / 100
        parts.append(f'<rect x="{cursor:.2f}" y="{y}" width="{seg:.2f}" height="{h}" '
                     f'fill="{LANG_COLOURS.get(name, "#8b949e")}"/>')
        cursor += seg
    remainder = (x + w) - cursor
    if remainder > 0.5:
        parts.append(f'<rect x="{cursor:.2f}" y="{y}" width="{remainder:.2f}" height="{h}" '
                     f'fill="{t["muted"]}"/>')
    parts.append("</g>\n")
    return "".join(parts)


def laps_strip(theme: dict, data: dict) -> str:
    """Compact lap counter: 1 commit = 1 lap, tyre rotating slowly."""
    t = theme
    cx, cy, r = 58, 53, 20
    tyre = (
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{t["border"]}" stroke-width="6"/>\n'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{t["accent"]}" stroke-width="6" '
        f'stroke-linecap="round" stroke-dasharray="31 95" transform="rotate(-90 {cx} {cy})">'
        f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" '
        f'to="360 {cx} {cy}" dur="14s" repeatCount="indefinite"/></circle>\n'
    )
    cols = [
        (120, "LAPS THIS MONTH", fmt(data.get("month")), t["text"], 18),
        (340, "LAPS THIS YEAR", fmt(data.get("year")), t["text"], 18),
        (560, "FASTEST LAP", data.get("best") or "—", t["purple"], 14),
    ]
    body = tyre
    for x, label, value, colour, size in cols:
        body += (
            f'<text x="{x}" y="40" font-family="{FONT}" font-size="9" letter-spacing="0.6" '
            f'fill="{t["muted"]}">{label}</text>\n'
            f'<text x="{x}" y="66" font-family="{FONT}" font-size="{size}" font-weight="600" '
            f'fill="{colour}" font-variant-numeric="tabular-nums">{esc(value)}</text>\n'
        )
    body += (
        f'<text x="874" y="66" text-anchor="end" font-family="{FONT}" font-size="9" '
        f'fill="{t["muted"]}">1 commit = 1 lap</text>\n'
    )
    aria = ("Lap counter: commits this month and this year, the best single day, "
            "and 1 commit = 1 lap")
    return frame(theme, "laps", 900, 96, aria, body)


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
            f"assets/cards/dashboard-{scheme}.svg":
                dashboard_card(theme, data["stats"], data["weeks"], data["languages"]),
            f"assets/cards/laps-{scheme}.svg": laps_strip(theme, data["laps"]),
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
