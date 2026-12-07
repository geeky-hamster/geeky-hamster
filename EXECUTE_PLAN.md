# EXECUTE PLAN

**Handoff for an autonomous agent.** Read this whole file before running anything. It describes the state of `D:\Projects\github-page`, what is already built, what is blocked, and the order to finish it in.

**Owner:** Soham — GitHub `geeky-hamster`, user id `110613129`, Mumbai.
**Source plan:** `github-portfolio-agent-plan (1).md` in this folder (git-ignored; section numbers below refer to it).
**Built on:** 2026-12-07, in an environment with no outbound network and no GitHub CLI.

---

## 0. Current state — verify before you start

Already built and locally verified:

| Path | What it is | State |
|------|------------|-------|
| `README.md` | The profile page (184 lines) | Draft. Six pitch lines are placeholders; repo slugs are unverified |
| `assets/hero-{dark,light}.svg` | 900×300 animated terminal hero | Done |
| `assets/divider-{dark,light}.svg` | 900×10 checkered divider, fades right | Done |
| `assets/cards/*.svg` | Six cards, three per theme | Placeholders rendering em dashes; real values come from the workflow |
| `scripts/build_cards.py` | Renders the cards from the GitHub API, refreshes the activity block | Tested offline; never run against the real API |
| `scripts/pin_actions.py` | Rewrites every `uses:` line to a 40-char SHA | Written; never run (needs `gh`) |
| `.github/workflows/update-profile.yml` | Twice-daily card render and commit | `actions/checkout` and `actions/setup-python` pinned |
| `.github/workflows/snake.yml` | Contribution snake to the `output` branch | **Two actions still `@__PIN__`** |
| `.github/dependabot.yml`, `requirements.txt` | Weekly actions + pip updates | Done |
| `docs/LAUNCH.md` | Human-facing launch steps | Done, superseded by this file |

Nothing has been pushed. No repository exists on GitHub yet. Phases 1, 4, 5, 6 and 7 of the source plan have not been executed.

Run this first:

```bash
cd "D:/Projects/github-page"
git status 2>/dev/null || echo "not a git repo yet"
grep -rn "__PIN__" .github/ || echo "all actions pinned"
grep -rn "one-line pitch" README.md | wc -l    # expect 6
gh auth status
```

---

## 1. Gate: credentials and access

Do not start until all three pass.

1. `gh --version` ≥ 2.40; install with `winget install --id GitHub.cli` if missing.
2. `gh auth login` (GitHub.com, HTTPS, browser). Then `gh auth status` and `gh api user --jq .login` must both print `geeky-hamster`. Required scopes: `repo`, `workflow`, `read:user`.
3. Network reachable: `gh api rate_limit --jq .rate.remaining` returns a number.

If authentication fails, stop and tell Soham. That is the only acceptable reason to stop before Phase A.

---

## 2. Task queue

Do these in order. Each has its own acceptance check; do not move on until it passes.

### Phase A — finish and publish the profile repo

1. **Resolve the action pins.**

   ```bash
   python scripts/pin_actions.py --check
   python scripts/pin_actions.py
   grep -rE "uses: [^#]*@[0-9a-f]{40}" .github/workflows/ | wc -l   # expect 4
   ```

2. **Verify the seven repo links.** The mapping below is inferred from the source plan, not looked up. For each, `gh repo view geeky-hamster/<slug>`; if it 404s, find the real repo with `gh repo list geeky-hamster --limit 100 --json name,description` and fix the slug in both the Projects table and the security-posture badge URLs.

   | Label | Assumed slug | Note |
   |-------|--------------|------|
   | P1 AI Monitor | `ai-monitor` | |
   | P2 EchoWraith | `EchoWraith` | |
   | P3 BOUND | `BOUND` | |
   | P4 LendLoop | `LendLoop` | Flagship |
   | P5 Comment Classifier | `MLP_Project_Comment_Category_Prediction` | |
   | P6 CanteenOS | `CanteenOS` | |
   | P7 Sponnect | `sponnect` | May be the repo `InfluSpons` — confirm, do not assume |

3. **Write the six pitch lines.** Read each repo's README and replace `*one-line pitch — to be filled from the repo*` with one line taken from what the code actually does. Never describe a feature you did not see. Keep each cell under ~200 characters.

4. **Confirm the LendLoop deep-dive.** The five bullets under "Engineering decisions: LendLoop" come from Soham's own notes: pessimistic locking on bookings, credit-ledger pattern, three Redis use cases, booking state machine, threat model. Check each against the code and delete anything the code does not support.

5. **Decide on the security-posture table.** Every row currently claims Dependabot ✅, SECURITY.md ✅ and a CodeQL badge. That becomes true after Phase B. Either land Phase B first, or replace the ✅ with `—` until it does. Shipping it early makes the page lie.

6. **Publish.**

   ```bash
   git init -b main
   git config user.name "geeky-hamster"
   git config user.email "110613129+geeky-hamster@users.noreply.github.com"
   git add -A
   git commit -m "feat: profile README with self-hosted cards and terminal hero"
   gh repo create geeky-hamster/geeky-hamster --public --source=. --push --description "Profile README"
   ```

   If the repo already exists, add it as a remote and push instead. The name must be exactly `geeky-hamster`.

7. **Run both workflows once and fix failures.**

   ```bash
   gh workflow run update-profile.yml && gh run watch
   gh workflow run snake.yml && gh run watch
   ```

   The cards keep em dashes until `update-profile.yml` succeeds; the snake 404s until `snake.yml` publishes the `output` branch. If a push step fails with 403, check Settings → Actions → General → Workflow permissions is "Read and write".

8. **Set the profile fields** (source plan §6). Bio must stay under 160 characters, no `blog` URL until Phase E exists.

   ```bash
   gh api -X PATCH user \
     -f name="Soham" \
     -f bio="MCA student · building secure, distributed backends · aspiring security engineer" \
     -f location="Mumbai, India"
   ```

**Acceptance for Phase A:** logged-out fetch of `github.com/geeky-hamster` shows the bio and the README; all `assets/` URLs return 200; both workflows succeeded; no `__PIN__` remains; no placeholder pitch text remains; `33` appears exactly once in the rendered page; no F1 logo, team or driver name anywhere.

### Phase B — upgrade the seven project repos (source plan §8)

Per repo, on branch `portfolio/polish`, then PR, then squash-merge:

- `gh repo edit` description and 5–10 lowercase topics.
- Add `LICENSE` (MIT, holder Soham, 2026) only where absent; add `.gitignore`, `SECURITY.md`, `.github/dependabot.yml`, `.github/workflows/codeql.yml` (pinned SHAs, `security-events: write`), `docs/ARCHITECTURE.md` with a Mermaid diagram.
- Rewrite the README from the §8.3 template using only verified content.
- LendLoop additionally gets `docs/THREAT_MODEL.md` per §8.4, citing real file paths for every mitigation.
- Enable private vulnerability reporting: `gh api -X PUT repos/geeky-hamster/{repo}/private-vulnerability-reporting`.
- No F1 touches in project repos.

**Acceptance:** all seven repos carry the files above; Mermaid renders; the first CodeQL run completed; the profile's security table matches reality.

### Phase C — `security-lab` scaffold (source plan §9)

Create the repo and the file tree exactly as listed, with **every roadmap box unchecked** and no invented writeups. Link it from the README's Learning bullet (already pointing at it).

**Acceptance:** nothing in the repo claims an achievement Soham did not state.

### Phase D — QR code and resume v2 (source plan §10)

1. Generate `github-qr.png` and `github-qr.svg` for `https://github.com/geeky-hamster`; verify the decoded text matches exactly (`zbarimg`).
2. The resume `.docx` is **not** in this folder. Ask Soham for its path before doing anything; if it does not exist, deliver the QR files plus one line on placement and skip the resume.
3. If it exists: copy to `_v2`, keep Times New Roman and two pages, remove per-project QR codes, add one QR (~2.0 cm) beside the header with a clickable `github.com/geeky-hamster` link, and add plain-text repo links under each project. Render to PDF and confirm two pages, crisp QR, working links.

**Acceptance:** QR decodes to the exact URL; resume v2 is two pages with exactly one QR.

### Phase E — Pages site (source plan §11, stretch)

Only after A–D are verified. Single `index.html`, no framework, no external requests, same palette and the same seven F1 touches, typewriter intro respecting `prefers-reduced-motion`, Lighthouse ≥ 95 on all four axes. Then set the profile `blog` field to the URL.

### Phase F — final verification and report (source plan §12–13)

Run every check in §12 against live GitHub, write `REPORT.md` here, and include the "ACTION REQUIRED" section for any leaked credential or real CodeQL finding. Then hand Soham the manual checklist: profile photo, pin six repos in resume order (leave out the one with the oldest last push), include private contributions, email privacy settings, 2FA, and a re-check of Actions in two months.

---

## 3. Guardrails — non-negotiable

1. **Never fabricate.** No invented features, metrics, certifications, employers or dates. If the code does not show it, it does not ship. The six placeholder pitches exist precisely because no repo was readable when the draft was written.
2. **Never print, log or commit a secret.** Authenticate with `gh auth login` only. Never echo `GITHUB_TOKEN`.
3. **Never delete repos or rewrite history.** No force-push, no `git filter-repo`. Branch and PR instead; the profile repo may commit to `main` directly.
4. **Pin every third-party action to a 40-character SHA** with the tag in a trailing comment.
5. **Minimal workflow permissions**, declared at the top level of each workflow.
6. **Light and dark everywhere:** every README image is a `<picture>` with `prefers-color-scheme`, every image has real `alt` text.
7. **Do not commit** `github-portfolio-agent-plan (1).md` — it is git-ignored on purpose.
8. **Ask, don't guess,** when a decision needs Soham's own knowledge (resume path, whether Sponnect is `InfluSpons`). Everything else: make the call and record it.

---

## 4. Facts you may use

Only these are established. Everything else must come from a repo you actually read.

- Name Soham; GitHub `geeky-hamster`; location Mumbai, India.
- MCA student in Mumbai; pursuing a BSc in Data Science at IIT Madras; previously BCA.
- Target: cybersecurity roles. Interests: cybersecurity, distributed systems, blockchain, backend architecture; Formula 1.
- Resume projects, in resume order: AI Monitor, EchoWraith, BOUND, LendLoop, the NLP comment-categorisation project, CanteenOS, Sponnect.
- LendLoop: peer-to-peer community item sharing, MCA project, Java 21 + Spring Boot, React 18 + Vite, PostgreSQL, Redis; pessimistic locking, credit ledger, three Redis roles, booking state machine. **Verify every point against the code before publishing.**
- SIH 2026: NETRA, disaster rescue orchestration and telemetry mapping.
- Existing signals: Pull Shark and YOLO achievements; `gruvxmo` is the most-starred repo.
- The resume file and any certificate links are **not available**.

---

## 5. Decisions already made — do not silently reverse

| Decision | Why | How to change it |
|----------|-----|------------------|
| P-labels follow resume order (P1 AI Monitor … P7 Sponnect) | Source plan §3.1 asks for resume order, though its own sketch showed LendLoop first | Reorder the table rows and relabel |
| "Fastest lap" counts contributions, not commits | The daily calendar the API exposes counts all contribution types; calling it "commits" would overstate | Change `laps_card` and the README alt text |
| Certifications section omitted | No resume file was found, so no verify links exist | Add the section once links are known |
| Two actions ship as `@__PIN__` | SHAs cannot be resolved offline | `python scripts/pin_actions.py` |
| Profile repo built locally, not pushed | No network in the build environment | Phase A step 6 |

---

## 6. Definition of done

`github.com/geeky-hamster` loads logged out with the bio and README intact; every image returns 200 in both themes; both workflows are green and pinned; all seven project repos carry a README, architecture diagram, SECURITY.md, dependabot and CodeQL; LendLoop has a threat model citing real files; `security-lab` exists with an all-unchecked roadmap; the QR decodes correctly; `REPORT.md` exists here with the manual checklist at the end.
