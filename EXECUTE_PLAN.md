# EXECUTE PLAN

**Handoff for an autonomous agent.** Read this whole file before running anything. It describes the state of `D:\Projects\github-page`, what is already built, what is blocked, and the order to finish it in.

**Owner:** Soham — GitHub `geeky-hamster`, user id `110613129`, Mumbai.
**Source plan:** `github-portfolio-agent-plan (1).md` in this folder (git-ignored; section numbers below refer to it).
**Revised:** 2026-12-08 — the hero is now a neofetch-style card with the Arch logo, the four pitch lines are written from the repos, and the card script's language bar was polished.

---

## 0. Current state — verify before you start

| Path | What it is | State |
|------|------------|-------|
| `README.md` | The profile page (105 lines) | Pitches written; repo slugs partly verified (CanteenOS lives under `pratima1609`) |
| `assets/hero-{dark,light}.svg` | 900×380 neofetch card: Arch ASCII art, eight key/value rows, colour swatches | Done |
| `assets/divider-{dark,light}.svg` | 900×10 checkered divider, fades right | Done |
| `assets/cards/dashboard-{dark,light}.svg` | 900×260: four numbers, 52-week heatmap, language bar | Placeholder values |
| `assets/cards/laps-{dark,light}.svg` | 900×96 lap counter | Placeholder values |
| `assets/icons/*.svg` | Six 24px stroke icons used in section headings | Done |
| `assets/quote-{dark,light}.svg` | 900×96 pull-quote card (serif quote + mono attribution) | Done |
| `scripts/build_cards.py` | Renders both cards from the API, refreshes activity | Tested offline, never run live |
| `scripts/pin_actions.py` | Rewrites `uses:` lines to 40-char SHAs | Written; not needed — actions are already pinned |
| `.github/workflows/update-profile.yml` | Twice-daily card render and commit | Pinned, unrun |
| `.github/workflows/snake.yml` | Contribution snake to the `output` branch | Pinned, unrun |
| `.github/dependabot.yml`, `requirements.txt` | Weekly actions + pip updates | Done |

Nothing has been pushed from this machine. The repo already exists at `geeky-hamster/geeky-hamster`; local `main` is ahead of `origin/main` and `git push origin main` publishes it.

Run this first — read-only, no side effects:

```bash
cd "D:/Projects/github-page"
git status 2>/dev/null || echo "not a git repo yet"
grep -rn "@[0-9a-f]\{40\}" .github/workflows/ | wc -l    # expect 3
grep -rn "one line from the repo\|TODO(verify)" README.md | wc -l   # expect 0
python -c "import ast; ast.parse(open('scripts/build_cards.py').read()); print('script ok')"
gh auth status
```

Do **not** run `scripts/build_cards.py --placeholder` to check it: it renders placeholder numbers over the four committed cards and the real values are only restored by regenerating from the API. The parse check above is the safe version.

---

## 1. Gate: credentials and access

Do not start until all three pass.

1. `gh --version` ≥ 2.40; install with `winget install --id GitHub.cli` if missing.
2. `gh auth login` (GitHub.com, HTTPS, browser). Then `gh auth status` and `gh api user --jq .login` must both print `geeky-hamster`. Scopes: `repo`, `workflow`, `read:user`.
3. Network reachable: `gh api rate_limit --jq .rate.remaining` returns a number.

If authentication fails, stop and tell Soham. That is the only acceptable reason to stop before Phase A.

---

## 2. Task queue

### Phase A — finish and publish the profile repo

1. **Verify the seven repo links.** The mapping is inferred, not looked up. For each, `gh repo view geeky-hamster/<slug>`; if it 404s, find the real repo with `gh repo list geeky-hamster --limit 100 --json name,description` and fix the slug everywhere it appears.

   | Shown as | Assumed slug | Note |
   |----------|--------------|------|
   | AI Monitor (P1) | `ai-monitor` | |
   | EchoWraith (P2) | `EchoWraith` | |
   | CanteenOS (P3) | `pratima1609/CanteenOS` | Not under `geeky-hamster` — confirmed on the page |
   | BOUND (P4) | `BOUND` | SIH 2026 main entry |
   | Sponnect | `sponnect` | May be `InfluSpons` — confirm, do not assume |
   | Comment classifier | `MLP_Project_Comment_Category_Prediction` | |
   | LendLoop | `lendloop` | MCA project, not active; slug is lowercase |
   | gruvxmo | `gruvxmo` | |

2. **Spot-check the pitch lines.** All four have been written from the repo READMEs (AI Monitor: HTTPS proxy that classifies PII at the prompt; EchoWraith: Linux WiFi auditing; CanteenOS: multi-outlet ordering; Sponnect: creator–sponsor campaigns). BOUND's line names `ML-KEM-768` / `ML-DSA-65` and the four-node ledger. Re-read each repo before publishing and correct anything the code no longer does — never describe a feature you did not see.

3. **Confirm the emphasis order.** P1–P4 are the featured cards, in this order: AI Monitor, EchoWraith, CanteenOS, BOUND, with LendLoop last in the list. Soham asked that SIH stop reading as the page's headline achievement, so BOUND sits at P4; the other three are a guess from repo names. Ask him to reorder if he disagrees — it is a two-minute edit.

4. **Check the SIH wording.** The About section says he led the team, BOUND was the main-round entry with results still out, and NETRA was built for the internal qualifier. All four are his own statements — do not add a placement, a prize, or a selection claim anywhere.

5. **Publish.** The repo already exists, so this is a push:

   ```bash
   git add -A
   git commit -m "feat: profile README"
   git push origin main
   ```

   If push fails with a proxy/403 error, the sandbox has no egress — run the same commands on the host.

6. **Run both workflows once and fix failures.**

   ```bash
   gh workflow run update-profile.yml && gh run watch
   gh workflow run snake.yml && gh run watch
   ```

   The dashboard shows em dashes until the first run; the snake 404s until the second. If a push step fails with 403, set Settings → Actions → General → Workflow permissions to "Read and write".

7. **Set the profile fields** (source plan §6; bio under 160 characters).

   ```bash
   gh api -X PATCH user \
     -f name="Soham" \
     -f bio="MCA student · building secure backends · aspiring security engineer" \
     -f location="Mumbai, India"
   ```

**Acceptance for Phase A:** logged-out `github.com/geeky-hamster` shows the bio and README; every `assets/` URL returns 200; both workflows green; no placeholder pitch text remains; no claim about hackathon placement; `33` appears exactly once on the page.

### Phase B — upgrade the seven project repos (source plan §8)

Do this **after** Phase A, so the page is never live with a promise it does not keep. Per repo, on branch `portfolio/polish`, then PR, then squash-merge:

- `gh repo edit` description and 5–10 lowercase topics.
- Add `LICENSE` (MIT, holder Soham, 2026) only where absent; add `.gitignore`, `SECURITY.md`, `.github/dependabot.yml`, `.github/workflows/codeql.yml` (pinned SHAs, `security-events: write`), `docs/ARCHITECTURE.md` with a Mermaid diagram.
- Rewrite each README from the §8.3 template using only verified content.
- LendLoop: the repo is not under active development. Do **not** add a threat model or a roadmap that implies current work; a short honest note in its README is correct.
- No F1 touches in project repos.

**Acceptance:** all seven repos carry the files above, Mermaid renders, first CodeQL run completed.

### Phase C — QR code and resume v2 (source plan §10)

1. Generate `github-qr.png` and `github-qr.svg` for `https://github.com/geeky-hamster`; verify the decoded text matches exactly (`zbarimg`).
2. The resume `.docx` is **not** in this folder. Ask Soham for its path; if there is none, deliver the QR files plus one line on placement and skip the rest.
3. If it exists: copy to `_v2`, keep Times New Roman and two pages, remove per-project QR codes, add one QR (~2.0 cm) beside the header with a clickable `github.com/geeky-hamster` link, and add plain-text repo links under each project. Render to PDF; confirm two pages, crisp QR, working links.

**Acceptance:** QR decodes to the exact URL; resume v2 is two pages with exactly one QR.

### Phase D — Pages site (source plan §11, stretch)

Only after A–C are verified. Single `index.html`, no framework, no external requests, same palette and the same seven F1 touches, typewriter intro respecting `prefers-reduced-motion`, Lighthouse ≥ 95 on all four axes. Then set the profile `blog` field.

### Phase E — final verification and report (source plan §12–13)

Run every check in §12 against live GitHub, write `REPORT.md` here, and finish with the manual checklist for Soham: profile photo, pin six repos (leave out the one with the oldest last push), include private contributions, email privacy, 2FA, and a re-check of Actions in two months.

---

## 3. Guardrails — non-negotiable

1. **Never fabricate.** No invented features, metrics, placements, certifications, employers or dates. The four pitch placeholders exist because no repo was readable when the draft was written.
2. **Never print, log or commit a secret.** `gh auth login` only. Never echo `GITHUB_TOKEN`.
3. **Never delete repos or rewrite history.** No force-push, no `git filter-repo`. Branch and PR; the profile repo may commit to `main`.
4. **Pin every third-party action to a 40-character SHA** with the tag in a trailing comment.
5. **Minimal workflow permissions**, declared at the top level.
6. **Light and dark everywhere:** every image is a `<picture>` with `prefers-color-scheme` and real `alt` text.
7. **Keep the page short.** No badge walls, no emoji headings, no visitor counters, no third-party stat services. One stats surface, one hero.
8. **F1 references stay hints.** Orange accent, `#33`, "lights out", "Simply lovely", lap counter, P-labels, the "orange has been my colour" line. Do not add a driver name, team name, logo, or livery. If a touch looks loud in a screenshot, remove it.
9. **Do not commit** `github-portfolio-agent-plan (1).md` — git-ignored on purpose.
10. **Ask, don't guess,** when only Soham knows the answer (resume path, whether Sponnect is `InfluSpons`, project order). Record every other decision in the report.

---

## 4. Facts you may use

Only these. Everything else must come from a repo you actually read.

- Name Soham; GitHub `geeky-hamster`; Mumbai, India.
- MCA student in Mumbai; pursuing a BSc in Data Science at IIT Madras; previously BCA.
- Positioning: cybersecurity, DevOps and Linux administration, aiming at security engineering. Interests: secure backends, distributed systems, blockchain, Formula 1. He does not consider himself a strong programmer; do not rank Python against Java anywhere on the page.
- **Team lead** of his Smart India Hackathon 2026 team.
- **SIH 2026:** they built **BOUND** for the main round — **results not yet announced**. Earlier, for the internal qualifier, they built **NETRA**: disaster-rescue orchestration and telemetry mapping. Never describe NETRA as an SIH main-round project.
- Resume projects: AI Monitor, EchoWraith, BOUND, LendLoop, an NLP comment-categorisation project, CanteenOS, Sponnect.
- **LendLoop is not his strongest project and is no longer being developed.** Java 21 + Spring Boot, React + Vite, PostgreSQL, Redis, per his own notes; verify before repeating anything technical.
- Existing signals: Pull Shark and YOLO achievements; `gruvxmo` is the most-starred repo.

---

## 5. Decisions already made — do not silently reverse

| Decision | Why |
|----------|-----|
| Security-lab repo cancelled | Soham asked for it removed; do not recreate it |
| Security-posture table and race-log timeline removed | Same request; stats replaced them |
| LendLoop demoted to the compact list, labelled "not under active development" | It is neither his strongest project nor in development |
| Featured order AI Monitor → EchoWraith → CanteenOS → BOUND | Soham: SIH must not read as his only achievement; BOUND moved to P4. Remaining order is a guess — confirm with Soham |
| NETRA described as the internal qualifier | Their SIH main-round entry was BOUND |
| Results of SIH never stated | They are not out yet |
| "Fastest lap" counts contributions, not commits | The daily calendar the API exposes counts all contribution types |
| Certifications section omitted | No resume file, so no verify links |
| One 900×260 dashboard instead of a 2×2 card grid | Fewer, larger visuals read better and match current profile-README style |
| Linux, Git, GitHub Actions lead the Stack row | Soham works closer to ops/security than to app development; never rank Python against Java on the page |
| No emoji anywhere | Soham asked for none; headings are plain |
| Crest and icon panel in the hero, no mascot | Soham disliked the ASCII hamster; the crest was later replaced — see the next row |
| Hero is a neofetch card with the Arch ASCII logo | Soham asked for "neofetch style... use arch btw". The logo replaced the crest panel; art width is pinned with `textLength` and indentation uses non-breaking spaces so the logo keeps its shape in every renderer |
| Section headings carry inline stroke icons | He asked for tasteful visual detail without leaving minimalism |
| Pull-quote card between Stats and Projects | Quote lines were requested; a serif italic line with mono attribution reads as editorial, not decorative |
| Verstappen references are quotes, not colours | Orange alone reads as McLaren, so the F1 signal is carried by verified radio lines ("simply, simply lovely") and #33 |

---

## 6. Definition of done

`github.com/geeky-hamster` loads logged out with the bio and README intact; every image returns 200 in both themes; the dashboard shows real numbers and a populated heatmap; both workflows are green and pinned; all seven project repos carry a README, architecture diagram, SECURITY.md, dependabot and CodeQL; no security-lab repo exists; the QR decodes correctly; `REPORT.md` exists here with the manual checklist at the end.
