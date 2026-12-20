# 🔎 FoundIt

### Smart community lost-and-found network

*Post what you lost or found. FoundIt ranks the most likely matches, **explains why**, and hands items back safely.*

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688)
![Tests](https://img.shields.io/badge/tests-65%20backend%20%2B%2025%20browser-brightgreen)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

| Home | Smart matches |
|---|---|
| ![Home page](docs/screenshots/home.png) | ![Match cards with score ring and reasons](docs/screenshots/item_matches.png) |

---

## Contents

1. [About the project](#about-the-project)
2. [Features](#features)
3. [Quick start](#quick-start)
4. [Using the app](#using-the-app)
5. [How the matching works](#how-the-matching-works)
6. [Results](#results)
7. [Project structure](#project-structure)
8. [Tech stack](#tech-stack)
9. [Running the tests](#running-the-tests)
10. [Configuration](#configuration)
11. [Deployment](#deployment)
12. [Documentation](#documentation)
13. [Privacy and safety](#privacy-and-safety)
14. [Limitations](#limitations)
15. [Roadmap](#roadmap)
16. [Credits and licence](#credits-and-licence)

---

## About the project

**The problem.** People lose belongings in colleges, hostels and public places, and finders struggle to locate the rightful owners. Notice boards and group chats are noisy and unsearchable.

**The solution.** FoundIt is a web app where anyone can report a lost or found item with a photo, description, place and date. A matching engine compares every new report with open reports of the opposite kind and returns a **ranked shortlist with a score breakdown and plain-English reasons**. A privacy-first claim step (a secret question set by the finder) makes sure the item goes to its real owner.

**What makes it a data-science project.** The matcher combines text, image, category, place and date signals; it is evaluated with ranking metrics, an ablation study and cross-validated weight tuning; and it comes with a ready-to-run **community pilot kit** (plan, consent form, survey, analytics).

> **Status:** v1.0, ready for a community pilot. Accuracy numbers below come from a synthetic benchmark; see [Results](#results) for what that does and does not prove.

---

## Features

| Area | What you get |
|---|---|
| **Reporting** | 4-step lost/found wizard with live preview, drag-and-drop photo upload, category tiles, colour swatches |
| **Smart matching** | Description + photo + category + place + date combined into one score, with a per-signal breakdown and reasons |
| **Safe hand-over** | Finder keeps a secret detail, claimant answers, **finder decides**, contact is revealed only after approval, status tracking |
| **Discovery** | Search, filters (type, category, place, status, dates), pagination |
| **Analytics** | Live dashboard: volumes, categories, hotspot map, recovery rate, time to return, real-world top-3 hit rate |
| **Onboarding** | Welcome dialog, guided tours on every page, in-app user guide, a tracked 2-minute demo, contextual help |
| **Practice mode** | Practice reports never mix with real ones and are deleted in one click |
| **Privacy and security** | No accounts, private contacts, photo metadata stripped, ID cards never stored, auto-expiry, rate limiting, strict CSP |
| **Design** | Light and dark themes, mobile friendly, works offline (fonts, icons and charts are bundled) |
| **Quality** | Accessibility audit (WCAG) in the test suite, evaluation framework, 5 executed notebooks |

---

## Quick start

Requires **Python 3.10 or newer** (developed on 3.12).

```bash
git clone https://github.com/RaginiGupta21/foundit.git
cd foundit
```

**Windows (PowerShell)**
```powershell
.\run.bat
```

**Mac / Linux**
```bash
./run.sh
```

The script creates a virtual environment, installs dependencies, loads demo data and starts the server. Then open **<http://127.0.0.1:8000>**.

- Empty database instead of demo data: `.\run.bat --empty` or `./run.sh --empty`
- Admin console: <http://127.0.0.1:8000/admin.html> (password `change-me` until you set `FOUNDIT_ADMIN_PASSWORD`)
- Interactive API docs: <http://127.0.0.1:8000/docs>

<details>
<summary>Manual setup (without the script)</summary>

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python scripts/seed_demo_db.py     # optional demo data
uvicorn app.main:app --reload
```
</details>

> **Windows tip:** PowerShell needs the `.\` prefix to run a script from the current folder.

---

## Using the app

On your first visit a welcome dialog offers a tour. For a hands-on walkthrough open **[/guide.html#demo](http://127.0.0.1:8000/guide.html#demo)**: a six-step mission that uses sample data and takes about two minutes.

| If you... | Do this |
|---|---|
| **lost something** | Click *I lost something* → describe it → check **My reports** for smart matches → click *This is mine* on the right one |
| **found something** | Click *I found something* → keep one detail secret and write a question about it → review claims in **My reports** and approve only if convinced |
| **think a listing is yours** | Open the found item → *This is mine* → answer the finder's question → meet safely → *I got my item back* |

| Welcome dialog | Guided tour | In-app guide |
|---|---|---|
| ![Welcome dialog](docs/screenshots/welcome.png) | ![Guided tour](docs/screenshots/tour.png) | ![User guide](docs/screenshots/guide.png) |

A printable quick-start for participants is in [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md).

---

## How the matching works

```
New report (text + photo + place + date)
        │
        ▼
Compare with open reports of the opposite kind
   description · photo · category · place · date   →  weighted score + reasons
        │
        ▼
Ranked shortlist ──► Claim (secret question) ──► Finder approves ──► Contact revealed ──► Returned
```

The overall score is a weighted average of five signals, each between 0 and 1:

| Signal | Weight | Method |
|---|---|---|
| Description | 35% | Text cleaning, synonym map, TF-IDF on words and character n-grams (typo tolerant), cosine similarity |
| Photo | 25% | Background removal, then colour histogram, texture (LBP), shape (gradient histograms and silhouette) and perceptual hash |
| Category | 15% | Same = 1, related (for example phone / earphones) = 0.5, different = 0 |
| Place | 15% | `exp(-distance / 300 m)` using zone coordinates |
| Date | 10% | 0 if found before it was lost, otherwise `exp(-days / 7)` |

If a report has no photo, the photo weight is dropped and the rest are rescaled. Scores are **similarity scores, not probabilities**; the UI always shows the breakdown, and the secret question is what proves ownership.

---

## Results

Run `python scripts/evaluate.py` to regenerate [`docs/EVALUATION_RESULTS.md`](docs/EVALUATION_RESULTS.md) with figures. On the bundled **synthetic benchmark** (150 lost × 228 found reports, 120 true pairs, dense in time and place):

| Configuration | Hit@1 | Hit@3 | MRR |
|---|---|---|---|
| Random ordering | 0.004 | 0.013 | 0.026 |
| Text only | 0.575 | 0.775 | 0.696 |
| Place + date + category only | 0.608 | 0.858 | 0.747 |
| Text + photo | 0.575 | 0.775 | 0.699 |
| **All five signals (default weights)** | **0.792** | **0.908** | **0.858** |
| Tuned weights (5-fold cross-validation) | 0.775 | 0.942 | 0.864 |

*Hit@k = how often the true item is in the top k suggestions. MRR = mean reciprocal rank.*

**What this shows:** every independent signal adds value, the photo signal alone is clearly informative (Hit@3 of 0.51 against about 0.02 by chance), and tuning the weights gains very little over sensible defaults.

**What it does not show:** real-world accuracy. The benchmark is synthetic (rendered shapes, templated text). To get numbers you can quote, collect real pairs by following [`docs/DATASET_GUIDE.md`](docs/DATASET_GUIDE.md) and re-run the evaluation.

---

## Project structure

```
foundit/
├── app/                    Backend (FastAPI)
│   ├── main.py             App entry point
│   ├── config.py           All settings and matching constants
│   ├── routers/            HTTP endpoints: items, matches, claims, analytics, admin
│   ├── services/           Business rules: items, claims, matching, privacy, analytics
│   ├── matching/           Data-science code (no web imports): text, image, context, fusion, evaluation
│   └── db/                 SQLite models and setup
├── static/                 Website: HTML, CSS, JavaScript, fonts, icons, charts
├── scripts/                evaluate, seed_demo_db, clear_demo, pilot_report, sus_score, backup_db
├── data/                   Campus zones, synthetic data generator, ground-truth datasets
├── notebooks/              5 executed notebooks: EDA, text, image, fusion and evaluation, pilot analysis
├── tests/                  Backend tests, plus e2e/ browser tests
├── docs/                   Guides, pilot kit, evaluation results, figures, screenshots
├── run.sh / run.bat        One-command launchers
├── requirements.txt        Runtime dependencies
└── requirements-dev.txt    Plus testing, notebooks and evaluation tools
```

Design rule: `app/matching/` has no FastAPI imports, and the web app and `scripts/evaluate.py` share one scoring pipeline, so the evaluation describes exactly what the product does.

---

## Tech stack

**Backend:** Python, FastAPI, SQLAlchemy, SQLite
**Data science:** pandas, NumPy, scikit-learn, Pillow
**Frontend:** HTML, CSS, vanilla JavaScript, Chart.js
**Quality:** pytest, Playwright, axe-core

Everything is free and runs on a CPU. No paid APIs, no deep learning.

---

## Running the tests

```bash
pip install -r requirements-dev.txt

python -m pytest tests --ignore=tests/e2e -q      # 65 backend tests, about 8 seconds

playwright install chromium                       # one-time browser download
python -m pytest tests/e2e -q                     # 25 browser tests, about 1.5 minutes
```

The browser tests drive the real interface through the whole journey (report, match, claim, verify, approve, return) and also check mobile layout, dark mode, the guided tours, privacy rules and a WCAG accessibility audit.

---

## Configuration

Set these as environment variables (see `.env.example`):

| Variable | Purpose | Default |
|---|---|---|
| `FOUNDIT_ADMIN_PASSWORD` | Admin console password | `change-me` |
| `FOUNDIT_DATA_DIR` | Where the database and uploads are stored | project folder |
| `FOUNDIT_TRUST_PROXY` | Set to `1` behind Cloudflare or nginx | `0` |
| `FOUNDIT_RATE_LIMIT` | `0` disables rate limiting (tests only) | `1` |
| `FOUNDIT_WEIGHTS_FILE` | JSON file with custom matching weights | none |

Matching constants (decay distances, thresholds, categories) are in `app/config.py`. Campus places are in `data/campus_zones.csv`; edit it for your own campus.

**Before a real pilot:** run `python scripts/clear_demo.py` to remove demo and practice data, and set a real admin password.

---

## Deployment

| Goal | Option | Data kept? |
|---|---|---|
| Public demo link for your portfolio | **Render free plan** using the included `render.yaml` (about 10 minutes) | No, resets and re-seeds the demo |
| Real community pilot | **Campus PC + Cloudflare Tunnel** (free HTTPS) | Yes |

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/RaginiGupta21/foundit)

*(The button works once the repository is public. For a private repo use Render → New → Blueprint.)* Step-by-step instructions, troubleshooting and a launch checklist are in [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).

---

## Documentation

| Document | What it covers |
|---|---|
| [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md) | Printable quick-start for participants, WhatsApp message, onboarding session plan |
| [`docs/PILOT_PLAN.md`](docs/PILOT_PLAN.md) | Community pilot: goals, baseline, metrics, risks, analysis plan |
| [`docs/EVALUATION_RESULTS.md`](docs/EVALUATION_RESULTS.md) | Full evaluation: ablation, tuning, error analysis, figures |
| [`docs/DATASET_GUIDE.md`](docs/DATASET_GUIDE.md) | How to collect a real ground-truth dataset |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Architecture, database schema, status flow, API table |
| [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) | Render demo and campus-PC pilot setup, backups, launch checklist, troubleshooting |
| [`docs/PRIVACY_POLICY.md`](docs/PRIVACY_POLICY.md), [`docs/CONSENT_FORM.md`](docs/CONSENT_FORM.md) | Templates for your pilot |
| [`docs/SURVEY.md`](docs/SURVEY.md) | Usability survey (SUS) and interview guide |
| [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md) | A 5-minute demo and likely questions |
| [`docs/PROJECT_REPORT_TEMPLATE.md`](docs/PROJECT_REPORT_TEMPLATE.md) | Outline for your final write-up |

---

## Privacy and safety

- **No accounts.** A private manage key lets you edit or delete your own report.
- **Contacts stay private** until the finder approves a claim. Admins cannot see them.
- **Verification.** The finder keeps a secret detail and makes the final decision.
- **Photos** are re-encoded with location data removed. **ID cards and documents are never stored**, and their details are hidden.
- **Expiry and deletion.** Reports expire after 90 days; anyone can delete their own report.
- **Exports are anonymised.** No names, contacts or free-text answers.
- **Safe hand-over.** Meet in public, never share OTPs or bank details.

---

## Limitations

- The bundled evaluation data is synthetic, so real accuracy is unknown until you run the pilot.
- Classical image features cannot separate two near-identical items; the secret question handles that.
- A match needs both reports to exist, and there are no push notifications yet, so owners must check back.
- Mixed-language descriptions are only partly handled by the synonym map.
- Scores are heuristic similarities, not calibrated probabilities.
- Rate limiting is in-memory and designed for a single server process.

---

## Roadmap

- E-mail or WhatsApp notifications for new matches
- Learning-to-rank from pilot feedback and confirmed returns
- A pretrained image embedding as an extra photo signal, adopted only if the ablation shows it helps
- Synonym mining from real descriptions, and multilingual text
- PostgreSQL and a background worker for larger deployments

---

## Credits and licence

Released under the **MIT licence** (see `LICENSE`). Third-party assets keep their own licences: Chart.js (MIT), Inter font (SIL OFL), Lucide icons (ISC), and axe-core (MPL-2.0, used for tests only).

Built by [@RaginiGupta21](https://github.com/RaginiGupta21) as a BSc Data Science community project.
