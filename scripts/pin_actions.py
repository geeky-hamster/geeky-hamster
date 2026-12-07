#!/usr/bin/env python3
"""Rewrite every third-party `uses:` line to a full 40-character commit SHA.

Uses the GitHub CLI for authentication, so run `gh auth login` first.

    python scripts/pin_actions.py            # rewrite in place
    python scripts/pin_actions.py --check    # exit 1 if anything is unpinned

Annotated tags are dereferenced to the commit they point at. Only the first two
path segments of an action are used for the lookup, so
`Platane/snk/svg-only@v3` resolves against the `Platane/snk` repository.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

WORKFLOW_DIR = Path(".github/workflows")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
USES_RE = re.compile(r"^(?P<lead>\s*-?\s*uses:\s*)(?P<spec>[^#\s]+)(?P<rest>.*)$")


def gh_api(path: str) -> dict:
    out = subprocess.run(
        ["gh", "api", path], capture_output=True, text=True, check=True
    ).stdout
    return json.loads(out)


def resolve(action: str, ref: str) -> str:
    owner, repo = action.split("/")[:2]
    data = gh_api(f"repos/{owner}/{repo}/git/ref/tags/{ref}")
    sha, kind = data["object"]["sha"], data["object"]["type"]
    if kind == "tag":  # annotated tag: follow it to the commit
        sha = gh_api(f"repos/{owner}/{repo}/git/tags/{sha}")["object"]["sha"]
    if not SHA_RE.match(sha):
        raise RuntimeError(f"{action}@{ref} resolved to a non-commit object")
    return sha


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="report only, change nothing")
    args = ap.parse_args()

    changed, bad = [], []
    for path in sorted(WORKFLOW_DIR.glob("*.yml")):
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        touched = False
        for i, line in enumerate(lines):
            m = USES_RE.match(line.rstrip("\n"))
            if not m:
                continue
            spec = m.group("spec")
            if spec.startswith("./"):
                continue  # local action
            if "@" not in spec:
                bad.append(f"{path.name}: {spec} has no version")
                continue
            action, ref = spec.rsplit("@", 1)
            if SHA_RE.match(ref):
                continue
            if args.check:
                bad.append(f"{path.name}: {spec} is not pinned")
                continue
            sha = resolve(action, ref)
            comment = m.group("rest")
            if "#" not in comment:
                comment = f"   # {ref}"
            new = f"{m.group('lead')}{action}@{sha}{comment}\n"
            lines[i] = new
            touched = True
            changed.append(f"{path.name}: {spec} -> {sha}")
        if touched and not args.check:
            path.write_text("".join(lines), encoding="utf-8")

    for line in changed or bad:
        print(line)
    if args.check and bad:
        return 1
    print("all actions pinned" if not changed else f"pinned {len(changed)} action(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
