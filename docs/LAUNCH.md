# Launch checklist

> Superseded by `EXECUTE_PLAN.md` in the repo root, which is the machine-readable
> handoff for an agent. This file is the shorter human version.

This folder is the `geeky-hamster/geeky-hamster` profile repo, built from
`github-portfolio-agent-plan.md`. The page renders from files in this repo and
nothing else, so it stays up when third-party stat services fail.

## Do these first (they need a network and your GitHub login)

1. **Pin the actions.** Two workflows ship with `@__PIN__` placeholders because
   the SHAs could not be resolved offline. From the repo root:

   ```bash
   gh auth login
   python scripts/pin_actions.py --check   # lists what is unpinned
   python scripts/pin_actions.py           # rewrites every uses: line to a 40-char SHA
   ```

2. **Check the seven repo links.** The mapping is a guess from the plan, not a
   verified lookup. Open each URL, fix the slug where it 404s, and confirm the
   security-posture table afterwards. The links are in the Projects table and in
   the badge URLs.

   | Label | Assumed repo |
   |-------|--------------|
   | P1 AI Monitor | `ai-monitor` |
   | P2 EchoWraith | `EchoWraith` |
   | P3 BOUND | `BOUND` |
   | P4 LendLoop | `LendLoop` |
   | P5 Comment Classifier | `MLP_Project_Comment_Category_Prediction` |
   | P6 CanteenOS | `CanteenOS` |
   | P7 Sponnect | `sponnect` (the plan flags that this might be `InfluSpons`) |

3. **Replace the six pitch lines** marked `*one-line pitch — to be filled from
   the repo*`. Write one line each from the repo's own README. Do not describe
   features that are not in the code.

4. **Check the LendLoop bullets.** The engineering-decisions block and the
   threat-model link follow the plan's notes; confirm each against the code
   before the page goes public.

5. **Decide on the security table.** Every row claims Dependabot, SECURITY.md
   and a CodeQL run. That becomes true after the Phase 4 upgrade of each repo.
   Publish this README after that upgrade, or delete the table until then.

6. **Delete the draft banner** at the top of `README.md` once 1–5 are done.

## Push it

```bash
cd /path/to/this/folder
git init -b main
git config user.name "geeky-hamster"
git config user.email "110613129+geeky-hamster@users.noreply.github.com"
git add -A
git commit -m "feat: profile README with self-hosted cards and terminal hero"
gh repo create geeky-hamster/geeky-hamster --public --source=. --push \
  --description "Profile README"
```

The repo must be named exactly `geeky-hamster` for GitHub to use it as the
profile page. If a profile repo already exists, add it as a remote instead.

## Then

```bash
gh workflow run update-profile.yml && gh run watch
gh workflow run snake.yml && gh run watch
```

The snake images 404 until `snake.yml` has run once — it publishes the `output`
branch that the README points at. The cards show em dashes until
`update-profile.yml` runs, which also fills `<!--ACTIVITY:START-->`.

Verify locally without touching anything:

```bash
python scripts/build_cards.py --dry-run     # needs GITHUB_TOKEN
python scripts/build_cards.py --placeholder # layout check, no network
```

## Manual, in the GitHub UI (about 5 minutes)

- [ ] Upload a profile photo (Settings → Public profile).
- [ ] Set bio and location: `MCA student · building secure, distributed backends · aspiring security engineer`, `Mumbai, India`.
- [ ] Pin six repos in resume order; leave out the one with the oldest last push (7 projects, 6 slots). No API for this.
- [ ] Tick "Include private contributions on my profile".
- [ ] Confirm "Keep my email addresses private" and "Block command line pushes that expose my email".
- [ ] Enable two-factor authentication.
- [ ] In about 2 months, check the Actions tab — GitHub disables scheduled workflows after 60 days of inactivity. Click "Enable workflow" if needed.

## Still open from the plan

Phases 4–7 are not in this folder: the per-repo README/security upgrade, the
`security-lab` scaffold, the QR code and resume v2, and the Pages site. Each
needs `gh` and network access.

Two deliberate deviations, both reversible:

- **P-labels follow resume order** (P1 AI Monitor … P7 Sponnect). The plan's
  README sketch showed LendLoop first; Section 3.1 asks for resume order.
- **"Fastest lap" counts contributions, not commits**, because the daily
  calendar the API exposes counts all contributions. Relabelling it "commits"
  would overstate.
