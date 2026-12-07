#!/usr/bin/env python3
"""Generate self-hosted profile cards (stats, languages, hamster wheel) and update README activity block.

Reads GITHUB_TOKEN and GITHUB_REPOSITORY_OWNER from the environment.
Idempotent: writes files only when content changes. Exits 0 on transient API errors.
"""

import argparse
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timedelta, timezone

import requests

GRAPHQL_URL = "https://api.github.com/graphql"
REST_URL = "https://api.github.com"

DARK = {
    "bg": "#0d1117",
    "panel": "#161b22",
    "border": "#30363d",
    "text": "#c9d1d9",
    "muted": "#8b949e",
    "green": "#3fb950",
    "cyan": "#58a6ff",
    "amber": "#d29922",
}
LIGHT = {
    "bg": "#ffffff",
    "panel": "#f6f8fa",
    "border": "#d0d7de",
    "text": "#24292f",
    "muted": "#57606a",
    "green": "#1a7f37",
    "cyan": "#0969da",
    "amber": "#9a6700",
}

FONT = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
CARD_W, CARD_H = 495, 195


def env_or_fail(name):
    val = os.environ.get(name)
    if not val:
        print(f"WARNING: {name} not set; exiting without changes", file=sys.stderr)
        sys.exit(0)
    return val


def gh_request(session, path, accept="application/vnd.github+json"):
    headers = {"Accept": accept}
    r = session.get(f"{REST_URL}{path}", headers=headers, timeout=30)
    if r.status_code >= 400:
        print(f"WARNING: REST {path} returned {r.status_code}; exiting without changes", file=sys.stderr)
        sys.exit(0)
    return r


def gh_graphql(session, token, query, variables=None):
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"query": query}
    if variables:
        payload["variables"] = variables
    r = requests.post(GRAPHQL_URL, headers=headers, json=payload, timeout=30)
    if r.status_code >= 400:
        print(f"WARNING: GraphQL returned {r.status_code}; exiting without changes", file=sys.stderr)
        sys.exit(0)
    data = r.json()
    if "errors" in data:
        print(f"WARNING: GraphQL errors: {data['errors']}; exiting without changes", file=sys.stderr)
        sys.exit(0)
    return data


def fetch_stats(session, owner):
    r = gh_request(session, f"/users/{owner}/repos?per_page=100&type=owner&sort=updated")
    repos = [repo for repo in r.json() if not repo.get("fork")]
    total_repos = len(repos)
    total_stars = sum(repo.get("stargazers_count", 0) for repo in repos)

    lang_bytes = {}
    for repo in repos:
        name = repo["name"]
        lr = gh_request(session, f"/repos/{owner}/{name}/languages")
        for lang, bytes_ in lr.json().items():
            lang_bytes[lang] = lang_bytes.get(lang, 0) + bytes_

    fr = gh_request(session, f"/users/{owner}")
    followers = fr.json().get("followers", 0)

    token = os.environ["GITHUB_TOKEN"]
    gql = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to: $to) {
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
        }
      }
    }
    """
    now = datetime.now(timezone.utc)
    year_ago = (now - timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%SZ")
    month_ago = (now - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    data = gh_graphql(session, token, gql, {"login": owner, "from": year_ago, "to": now_iso})
    cc = data.get("data", {}).get("user", {}).get("contributionsCollection", {})
    commits_year = cc.get("totalCommitContributions", 0)
    prs_year = cc.get("totalPullRequestContributions", 0)
    issues_year = cc.get("totalIssueContributions", 0)

    data30 = gh_graphql(session, token, gql, {"login": owner, "from": month_ago, "to": now_iso})
    commits_month = (
        data30.get("data", {}).get("user", {}).get("contributionsCollection", {}).get("totalCommitContributions", 0)
    )

    return {
        "public_repos": total_repos,
        "total_stars": total_stars,
        "followers": followers,
        "commits_year": commits_year,
        "prs_year": prs_year,
        "issues_year": issues_year,
        "commits_month": commits_month,
        "languages": dict(sorted(lang_bytes.items(), key=lambda x: -x[1])),
    }


def fetch_events(session, owner):
    r = gh_request(session, f"/users/{owner}/events/public?per_page=20")
    events = []
    for ev in r.json():
        repo_name = ev.get("repo", {}).get("name", "")
        if repo_name == f"{owner}/{owner}":
            continue
        events.append(ev)
        if len(events) >= 5:
            break
    return events


def relative_time(iso_str):
    try:
        dt = datetime.strptime(iso_str, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except Exception:
        return "recently"
    now = datetime.now(timezone.utc)
    delta = now - dt
    seconds = int(delta.total_seconds())
    if seconds < 60:
        return "just now"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes}m ago"
    hours = minutes // 60
    if hours < 24:
        return f"{hours}h ago"
    days = hours // 24
    if days < 7:
        return f"{days}d ago"
    weeks = days // 7
    return f"{weeks}w ago"


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def svg_header(palette, title):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_W}" height="{CARD_H}" '
        f'viewBox="0 0 {CARD_W} {CARD_H}">\n'
        f'  <rect width="{CARD_W}" height="{CARD_H}" fill="{palette["bg"]}"/>\n'
        f'  <rect x="20" y="16" width="{CARD_W - 40}" height="{CARD_H - 32}" rx="8" '
        f'fill="{palette["panel"]}" stroke="{palette["border"]}" stroke-width="1"/>\n'
        f'  <text x="40" y="40" fill="{palette["text"]}" font-family="{FONT}" font-size="13" font-weight="600">{esc(title)}</text>\n'
    )


def render_stats(palette, data):
    lines = [svg_header(palette, "~/stats")]
    y = 66
    rows = [
        ("Public repos", str(data["public_repos"]), palette["text"]),
        ("Stars earned", str(data["total_stars"]), palette["green"]),
        ("Followers", str(data["followers"]), palette["cyan"]),
        ("Commits (1 yr)", str(data["commits_year"]), palette["muted"]),
        ("Pull requests", str(data["prs_year"]), palette["muted"]),
    ]
    for label, value, color in rows:
        lines.append(
            f'  <text x="40" y="{y}" fill="{palette["muted"]}" font-family="{FONT}" font-size="12">{esc(label)}</text>\n'
            f'  <text x="280" y="{y}" fill="{color}" font-family="{FONT}" font-size="14" font-weight="600">{esc(value)}</text>\n'
        )
        y += 24
    lines.append("</svg>")
    return "".join(lines)


def render_languages(palette, data):
    lines = [svg_header(palette, "~/languages")]
    langs = list(data["languages"].items())[:6]
    total = sum(b for _, b in langs)
    if total == 0:
        lines.append(f'  <text x="40" y="100" fill="{palette["muted"]}" font-family="{FONT}" font-size="12">No language data</text>\n')
        lines.append("</svg>")
        return "".join(lines)

    markup = {"HTML", "CSS", "Jupyter Notebook"}
    markup_bytes = sum(b for lang, b in langs if lang in markup)
    filtered = langs
    if markup_bytes / total > 0.40:
        filtered = [(l, b) for l, b in langs if l not in markup]
        total = sum(b for _, b in filtered) or total

    bar_y = 118
    bar_h = 20
    colors = [palette["green"], palette["cyan"], palette["amber"], palette["muted"], palette["text"], palette["green"]]
    cx = 40
    bar_w_total = 415
    for i, (lang, bytes_) in enumerate(filtered):
        pct = bytes_ / total if total else 0
        w = pct * bar_w_total
        lines.append(
            f'  <rect x="{cx}" y="{bar_y}" width="{w}" height="{bar_h}" rx="3" fill="{colors[i % len(colors)]}"/>\n'
        )
        cx += w
    ly = bar_y + bar_h + 16
    lx = 40
    for i, (lang, bytes_) in enumerate(filtered):
        pct = bytes_ / total if total else 0
        lines.append(
            f'  <rect x="{lx}" y="{ly}" width="9" height="9" fill="{colors[i % len(colors)]}"/>\n'
            f'  <text x="{lx + 13}" y="{ly + 8}" fill="{palette["muted"]}" font-family="{FONT}" font-size="10">'
            f"{esc(lang)} {pct:.0%}</text>\n"
        )
        lx += 130
    lines.append("</svg>")
    return "".join(lines)


WHEEL_GLYPH = """<g transform="translate(240, 86)">
  <circle cx="0" cy="0" r="24" fill="none" stroke="{color}" stroke-width="3">
    <animateTransform attributeName="transform" type="rotate" from="0 0 0" to="360 0 0" dur="4s" repeatCount="indefinite"/>
  </circle>
  <line x1="0" y1="-24" x2="0" y2="24" stroke="{color}" stroke-width="3"/>
  <line x1="-24" y1="0" x2="24" y2="0" stroke="{color}" stroke-width="3"/>
  <line x1="-17" y1="-17" x2="17" y2="17" stroke="{color}" stroke-width="3"/>
  <line x1="17" y1="-17" x2="-17" y2="17" stroke="{color}" stroke-width="3"/>
</g>"""


def render_wheel(palette, data):
    lines = [svg_header(palette, "~/hamster-wheel")]
    laps_month = data["commits_month"]
    laps_year = data["commits_year"]
    lines.append(WHEEL_GLYPH.format(color=palette["green"]))
    lines.append(
        f'  <text x="320" y="80" fill="{palette["text"]}" font-family="{FONT}" font-size="16">laps this month: {laps_month}</text>\n'
    )
    lines.append(
        f'  <text x="320" y="104" fill="{palette["muted"]}" font-family="{FONT}" font-size="14">laps this year: {laps_year}</text>\n'
    )
    lines.append(
        f'  <text x="320" y="128" fill="{palette["muted"]}" font-family="{FONT}" font-size="11">hamster-wheel · 1 commit = 1 lap</text>\n'
    )
    lines.append("</svg>")
    return "".join(lines)


def render_activity(events):
    if not events:
        return "<!--ACTIVITY:START-->\n<!--ACTIVITY:END-->\n"
    items = []
    for ev in events:
        repo = ev.get("repo", {}).get("name", "unknown")
        url = "https://github.com/" + repo
        action = ev.get("type", "Event").replace("Event", "")
        created = ev.get("created_at", "")
        when = relative_time(created)
        items.append(f"- {action.lower()} to [{esc(repo)}]({esc(url)}) · {when}")
    return "<!--ACTIVITY:START-->\n" + "\n".join(items) + "\n<!--ACTIVITY:END-->\n"


def write_if_changed(path, content):
    try:
        with open(path, "r", encoding="utf-8") as f:
            existing = f.read()
    except FileNotFoundError:
        existing = None
    if existing != content:
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return True
    return False


def update_readme_activity(repo_root, events):
    readme_path = os.path.join(repo_root, "README.md")
    try:
        with open(readme_path, "r", encoding="utf-8") as f:
            content = f.read()
    except FileNotFoundError:
        print("WARNING: README.md not found; skipping activity update", file=sys.stderr)
        return
    new_block = render_activity(events)
    pattern = re.compile(r"<!--ACTIVITY:START-->.*?<!--ACTIVITY:END-->", re.DOTALL)
    new_content, count = pattern.subn(new_block, content, count=1)
    if count == 1 and new_content != content:
        write_if_changed(readme_path, new_content)


def main():
    parser = argparse.ArgumentParser(description="Build profile cards")
    parser.add_argument("--dry-run", action="store_true", help="Write to a temp directory instead of the repo root")
    args = parser.parse_args()

    owner = env_or_fail("GITHUB_REPOSITORY_OWNER")
    token = os.environ.get("GITHUB_TOKEN", "")
    session = requests.Session()
    session.headers.update(
        {
            "Authorization": f"token {token}",
            "User-Agent": "portfolio-build-cards",
            "Accept": "application/vnd.github+json",
        }
    )

    try:
        data = fetch_stats(session, owner)
        events = fetch_events(session, owner)
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        print(f"WARNING: API error: {exc}; exiting without changes", file=sys.stderr)
        sys.exit(0)

    root = tempfile.mkdtemp(prefix="build_cards_") if args.dry_run else os.getcwd()
    cards_dir = os.path.join(root, "assets", "cards")
    os.makedirs(cards_dir, exist_ok=True)

    changed = []
    for name, render_fn in (
        ("stats-dark.svg", lambda: render_stats(DARK, data)),
        ("stats-light.svg", lambda: render_stats(LIGHT, data)),
        ("languages-dark.svg", lambda: render_languages(DARK, data)),
        ("languages-light.svg", lambda: render_languages(LIGHT, data)),
        ("wheel-dark.svg", lambda: render_wheel(DARK, data)),
        ("wheel-light.svg", lambda: render_wheel(LIGHT, data)),
    ):
        path = os.path.join(cards_dir, name)
        if write_if_changed(path, render_fn()):
            changed.append(name)

    update_readme_activity(root, events)

    if args.dry_run:
        print(f"Dry run complete. Files in {root}")
        for name in changed:
            print(f"  would write: assets/cards/{name}")
    else:
        print(f"Cards updated: {', '.join(changed) if changed else 'none (no changes)'}")


if __name__ == "__main__":
    main()
