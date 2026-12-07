<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/hero-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/hero-light.svg">
  <img alt="Terminal-style intro: Soham, MCA student and aspiring security engineer" src="assets/hero-dark.svg" width="900">
</picture>

</div>

## 👋 About

MCA student in Mumbai, also pursuing a BSc in Data Science at IIT Madras. I build backend-heavy systems and I'm steering towards **cybersecurity**: threat modelling, secure design, and breaking things on purpose so I can fix them properly.

- 🔭 Currently building: **LendLoop hardening / NETRA**
- 🌱 Learning: **web app security, network fundamentals, threat modelling (STRIDE)**
- 🏆 Smart India Hackathon 2026: team lead, **NETRA** (disaster rescue orchestration and telemetry mapping)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/divider-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="assets/divider-light.svg">
  <img alt="" src="assets/divider-dark.svg" width="900">
</picture>

## 🧰 Stack

**Backend:** Java · Spring Boot · Node.js · Python · Flask
**Frontend:** React · Vite · Vue
**Data:** PostgreSQL · MySQL · Redis
**Security and ops:** Linux · Git · GitHub Actions · CodeQL

## 📊 Stats (self-hosted, updated daily)

<p align="center">
  <picture><source media="(prefers-color-scheme: dark)" srcset="assets/cards/stats-dark.svg"><source media="(prefers-color-scheme: light)" srcset="assets/cards/stats-light.svg"><img alt="GitHub stats: repositories, stars, followers, commits" src="assets/cards/stats-dark.svg" width="49%"></picture>
  <picture><source media="(prefers-color-scheme: dark)" srcset="assets/cards/languages-dark.svg"><source media="(prefers-color-scheme: light)" srcset="assets/cards/languages-light.svg"><img alt="Top languages by bytes of code" src="assets/cards/languages-dark.svg" width="49%"></picture>
</p>
<p align="center">
  <picture><source media="(prefers-color-scheme: dark)" srcset="assets/cards/wheel-dark.svg"><source media="(prefers-color-scheme: light)" srcset="assets/cards/wheel-light.svg"><img alt="Hamster Wheel: commits this month counted as laps" src="assets/cards/wheel-dark.svg" width="49%"></picture>
</p>

## 🚀 Featured projects

<table>
<tr>
<td width="50%" valign="top">

### [LendLoop](https://github.com/geeky-hamster/lendloop)
Peer-to-Peer Community Item-Sharing Platform (MCA project)
`Java 21 · Spring Boot · React 18 · Vite · PostgreSQL · Redis`
MCA project · threat model included

</td>
<td width="50%" valign="top">

### [EchoWraith](https://github.com/geeky-hamster/EchoWraith)
Stealth Cybersecurity Reconnaissance Framework
`Python · Linux`
Spectral WiFi security framework for ethical hackers and admins

</td>
</tr>
<tr>
<td width="50%" valign="top">

### [BOUND](https://github.com/geeky-hamster/BOUND)
Offline Post-Quantum Forensic Document Attribution
`Python · ML-KEM-768 · ML-DSA-65 · AES-256-GCM`
Post-quantum forensic watermarking and tamper-evident ledger

</td>
<td width="50%" valign="top">

### [Sponnect](https://github.com/geeky-hamster/sponnect)
Influencer Engagement & Sponsorship Coordination Platform
`Vue · Flask · Python · SQLite · Redis`
Campaign management and ad request system for sponsors and influencers

</td>
</tr>
<tr>
<td width="50%" valign="top">

### [NLP Comment Categorization](https://github.com/geeky-hamster/MLP_Project_Comment_Category_Prediction)
Multi-class classification pipeline for user comments
`Python · Jupyter Notebook · ML`
Text semantics and engagement metadata categorization for imbalanced datasets

</td>
<td width="50%" valign="top">

### [security-lab](https://github.com/geeky-hamster/security-lab)
Security learning log, writeups, and notes
`Documentation · Roadmap`
Security learning scaffold in progress

</td>
</tr>
</table>

<details>
<summary><b>🔍 Engineering decisions: LendLoop</b> (click to expand)</summary>

- **Pessimistic locking on bookings** to prevent double-booking under concurrent requests.
- **Credit ledger pattern** so trust credits stay consistent and auditable (append-only entries instead of mutable balances).
- **Three distinct Redis use cases**, each chosen for a different semantic need.
- **Booking state machine** with explicit allowed transitions.
- Full write-up: [`docs/THREAT_MODEL.md`](https://github.com/geeky-hamster/lendloop/blob/main/docs/THREAT_MODEL.md)

</details>

<details>
<summary><b>More projects</b></summary>

- gruvxmo — xmonad config based on gruvbox palette (10 stars)
- mentoring_platform — mentorship platform (Python, Mako, PostgreSQL)
- Quizmaster — quiz application (TypeScript)
- DeadMansSwitch — dead man's switch service (JavaScript, Solidity)
- uniSync — cross-platform sync tool (Dart, Kotlin)

</details>

## 🛡️ Security posture of my flagship repos

| Repo | CodeQL | Dependabot | SECURITY.md | Secret scan | Threat model |
|------|--------|------------|-------------|-------------|--------------|
| LendLoop | — | — | — | ✅ clean | — |
| EchoWraith | — | — | — | ✅ clean | — |
| BOUND | — | — | — | ✅ clean | — |
| Sponnect | — | — | — | ✅ clean | — |
| MLP_Project_Comment_Category_Prediction | — | — | — | ✅ clean | — |
| security-lab | — | — | — | ✅ clean | — |

<sub>Secret scan status from gitleaks at time of profile setup. CodeQL, Dependabot, and SECURITY.md are being added to each flagship (Phase 4).</sub>

## 🧭 Journey

```mermaid
timeline
    title From BCA to security engineer
    Foundation : BCA completed
    Now : MCA in Mumbai : BSc Data Science at IIT Madras
    2026 : Smart India Hackathon, NETRA (team lead, team of 6)
    Next : Cybersecurity roles : security-lab writeups
```

## 📜 Certifications

- NPTEL, IIT Madras | Jul–Oct 2026 | Elite + Silver | [Verify](https://beta.nptel.ac.in/verify/NOC-EJBG-DQXR-F8KTG)
- NPTEL, IIT Kharagpur | Jul–Oct 2026 | Elite | [Verify](https://beta.nptel.ac.in/verify/NOC-SCWA-GXZC-EQ6RH)
- NPTEL, IIT Madras | Jul–Oct 2026 | Elite | [Verify](https://beta.nptel.ac.in/verify/NOC-S06J-S4WK-A86M7)
- Google Professional Cybersecurity Certificate | [Verify](https://www.coursera.org/account/accomplishments/professional-cert/UJB3J6TCMHQ7)
- Google Digital Marketing & E-commerce Professional Certificate | [Verify](https://www.coursera.org/account/accomplishments/professional-cert/OTVQFZ9ZK8ID)

## 🔥 Recent activity

<!--ACTIVITY:START-->
- push to [geeky-hamster/cake-portfolio](https://github.com/geeky-hamster/cake-portfolio) · 1 day ago
<!--ACTIVITY:END-->




<p align="center">
  <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/geeky-hamster/geeky-hamster/output/github-snake-dark.svg"><source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/geeky-hamster/geeky-hamster/output/github-snake.svg"><img alt="Contribution graph animated as a snake eating contributions" src="https://raw.githubusercontent.com/geeky-hamster/geeky-hamster/output/github-snake.svg"></picture>
</p>

## 📫 Reach me

[LinkedIn](https://www.linkedin.com/in/soham-khobrekar-112504k) · [GitHub](https://github.com/geeky-hamster)

<sub>Everything on this page (cards, wheel, activity, snake) is generated by GitHub Actions from my own repo. No third-party stat services.</sub>
