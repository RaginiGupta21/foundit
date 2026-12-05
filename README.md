# 🔎 FoundIt — Smart Community Lost-and-Found Network

> Turn scattered "lost / found" posts into a **ranked, explainable match list** — and test it in a real community.

FoundIt is a full-stack data-science project: an interactive web app where people report lost or found items (with photos, descriptions, places and dates), a **multimodal matcher** ranks likely matches with understandable scores, and a **privacy-first claim workflow** gets the item home. It ships with an evaluation framework (ablation, ranking metrics, cross-validated weight tuning), analytics dashboard, pilot plan and survey kit.

| Home | Smart matches with score ring and reasons |
|---|---|
| ![home](docs/screenshots/home.png) | ![matches](docs/screenshots/item_matches.png) |

| Welcome dialog | Guided tour | In-app guide with demo mission |
|---|---|---|
| ![welcome](docs/screenshots/welcome.png) | ![tour](docs/screenshots/tour.png) | ![guide](docs/screenshots/guide.png) |

| Report wizard with live preview | Analytics dashboard (dark theme) | Mobile |
|---|---|---|
| ![report](docs/screenshots/report_step4.png) | ![dashboard](docs/screenshots/dashboard_dark.png) | ![mobile](docs/screenshots/mobile_home.png) |

*(Screenshots show the built-in **demo data** — see "Demo mode" below.)*

## Features

| Area | What you get |
|---|---|
| **Onboarding** | Welcome dialog, spotlight **guided tours** on every page (keyboard + screen-reader friendly, replay from the **?** button), in-app **User guide** with a tracked **2-minute demo mission**, contextual **?** help popovers, inline form errors and a "what happens next" screen |
| **Practice mode** | Anyone can post *practice* reports (pre-filled samples available); they match only other practice/demo reports, so they never confuse a real pilot, and admins delete them in one click |
| Design | Light and dark themes, responsive down to phones, vendored Inter font + Lucide icons (works offline), skeleton loading, empty states, reduced-motion support |
| Accessibility | Keyboard navigable, skip link, ARIA labels, visible focus; **automated axe-core WCAG 2.x A/AA audit in light and dark themes on every main page** (part of the test suite) |
| Reporting | 4-step lost/found wizard with live preview, drag-and-drop photo upload (auto-resized in the browser, EXIF/GPS stripped on the server), category tiles, colour swatches, places, dates |
| **Smart matching** | Description (TF-IDF word + character n-grams, synonyms) · photo (colour, texture, shape, hash on the object only) · category · place · date → one weighted score with a **per-signal breakdown and plain-English reasons** |
| Safe verification | Finder hides a secret detail; claimant answers; **finder decides**; contact revealed only after approval; status tracker |
| Discovery | Searchable listing with filters (type, category, place, status, dates), pagination |
| Status tracking | open → claim pending → matched → returned (+ closed / expired), full timeline |
| Analytics | Live dashboard: volume, categories, hotspot map, recovery rate, time-to-return, real-world Hit@3, suggestion ratings |
| Privacy & safety | No accounts (private manage keys), ID/document photos never stored, auto-expiry, delete-my-report, anonymised exports, rate limiting, honeypot, strict CSP, admin never sees contacts |
| Data science | Synthetic benchmark generator, evaluation (Hit@k, MRR, nDCG, precision/recall, PR-AUC), ablation, CV weight tuning, error analysis, 5 executed notebooks |
| Pilot kit | Pilot plan, consent form, privacy policy, SUS survey, interview guide, pilot report script |

## Quick start (≈ 2 minutes)

Requires **Python 3.10+** (developed and tested on 3.12).

**Mac / Linux**
```bash
cd foundit
./run.sh                 # creates .venv, installs deps, loads demo data, starts the server
```
**Windows** — double-click `run.bat` (or run it in a terminal).

Then open **http://127.0.0.1:8000** — Browse, report an item, open the dashboard.
Interactive API docs: http://127.0.0.1:8000/docs · Admin: http://127.0.0.1:8000/admin.html (password `change-me` until you set `FOUNDIT_ADMIN_PASSWORD`).

Start with an **empty** database instead: `./run.sh --empty` (Windows: `run.bat --empty`).

<details><summary>Manual setup</summary>

```bash
python3 -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python scripts/seed_demo_db.py                             # optional demo data
uvicorn app.main:app --reload
```
</details>

## Run the tests

```bash
pip install -r requirements-dev.txt
python -m pytest tests --ignore=tests/e2e -q      # 63 unit + API tests (~3 s)
playwright install chromium && python -m pytest tests/e2e -q   # 25 browser end-to-end tests (~1.5 min)
```
The browser suite drives the real UI through the whole journey (report → smart match → claim → verify → approve → returned) with two separate browser sessions, and checks JavaScript errors, mobile layout (nothing may poke out of the viewport), theme switching, privacy rules a WCAG accessibility audit (axe-core) in light and dark themes (also with the welcome dialog and tour open), the guided tours (keyboard, focus trap, mobile) and the guide page. Add `SCREENSHOT_DIR=docs/screenshots` to regenerate the screenshots above.

## Demo mode

`scripts/seed_demo_db.py` loads ~84 simulated reports (flagged `is_demo`; new users get a welcome dialog, a tour and a guided **2-minute demo** at `/guide.html#demo` that creates *practice* reports) with a month of claims and returns so the dashboard is lively. It also writes `artifacts/demo_tokens.json` with owner keys so you can show the *owner view*. The dashboard shows a banner while demo data is present. **Before a real pilot:** `python scripts/clear_demo.py` (or Admin → "Delete demo & practice data"). Practice reports are demo-flagged too, are matched only with other practice/demo reports, and can be hidden in Browse.

## How the matcher works

For a lost report *L* and a found report *F*, each signal is a score in [0, 1]:

```
S = 0.35·text + 0.25·image + 0.15·category + 0.15·location + 0.10·date
```

| Signal | Method |
|---|---|
| text | Normalise (lower-case, stop-words, light stemming, synonym map) → TF-IDF on words (1–2-grams) **and** characters (3–5-grams, typo tolerant) → cosine |
| image | Border-based **background removal**, then colour histogram (HSV), texture (LBP), shape (gradient histograms + rotation-invariant silhouette), perceptual hash; histogram intersection / cosine; linear calibration |
| category | same = 1 · related (Phone/Earphones…) = 0.5 · different = 0 |
| location | `exp(−distance / 300 m)` using zone coordinates in `data/campus_zones.csv` |
| date | 0 if found > 1 day *before* lost, else `exp(−Δdays / 7)` |

If a report has no photo its weight is dropped and the rest renormalised. Scores are **similarity scores, not probabilities**; the UI shows the breakdown and reasons for every match.

### Evaluation (read the caveat!)

`python scripts/evaluate.py` → `docs/EVALUATION_RESULTS.md` (+ figures). On the bundled **synthetic** benchmark (150 lost × 228 found, 120 true pairs, dense in time and place):

| Configuration | Hit@1 | Hit@3 | MRR |
|---|---|---|---|
| Random ordering | 0.004 | 0.013 | 0.026 |
| Text only | 0.575 | 0.775 | 0.696 |
| Context only (category + place + date) | 0.608 | 0.858 | 0.747 |
| Text + image | 0.575 | 0.775 | 0.699 |
| **All five signals (default weights)** | **0.792** | **0.908** | **0.858** |
| Tuned weights (5-fold CV, held-out) | 0.775 | 0.942 | 0.864 |

What this *does* show: each independent signal (place, date) adds measurably; the image signal alone is genuinely informative (Hit@3 0.51 vs 0.02 by chance on 176 candidate photos); tuning the weights gains little over sensible defaults. What it does **not** show: real-world accuracy. The data is synthetic (rendered shapes, templated text, and a synonym map that shares vocabulary with the generator). **Replace it with pairs you collect yourself** ([docs/DATASET_GUIDE.md](docs/DATASET_GUIDE.md)) and re-run before quoting any number.

## Project structure

```
foundit/
├── app/
│   ├── main.py  config.py  deps.py  schemas.py  errors.py
│   ├── db/            database.py (SQLite engine, seeding) · models.py (7 tables)
│   ├── routers/       items · matches · claims · analytics · admin   (HTTP only)
│   ├── services/      item · match · claim · analytics · privacy       (business rules)
│   └── matching/      text_sim · image_features · image_sim · context_sim · fusion
│                      pipeline (shared scoring) · evaluation          (pure DS code, no web imports)
├── static/            HTML + CSS + vanilla JS; Chart.js, Inter font and Lucide icons vendored — works offline
├── data/              campus_zones.csv · synthetic_seed.py · ground_truth/
├── scripts/           evaluate · seed_demo_db · clear_demo · pilot_report · sus_score · backup_db
├── notebooks/         01 EDA · 02 text · 03 image · 04 fusion & evaluation · 05 pilot analysis
├── tests/             unit + API tests · e2e/ (Playwright)
└── docs/              architecture · dataset guide · pilot plan · privacy · consent · survey · deployment · demo script · user guide
```
Design rule: `app/matching/` has **no FastAPI imports**, and the web app and `scripts/evaluate.py` share one scoring pipeline — so evaluation numbers describe exactly what the product does.

## The community pilot

[docs/PILOT_PLAN.md](docs/PILOT_PLAN.md) covers scope (one hostel block / department, 4–6 weeks), baseline measurement, success criteria, outcome metrics, privacy safeguards, risks and the analysis plan. Ready-to-adapt [consent form](docs/CONSENT_FORM.md), [privacy policy](docs/PRIVACY_POLICY.md) and [SUS survey + interview guide](docs/SURVEY.md) are included; `python scripts/pilot_report.py` produces the results table from the live database, and `notebooks/05_pilot_analysis.ipynb` adds the funnel, time-to-return, baseline comparison and SUS analysis.

## Configuration

Environment variables (see `.env.example`): `FOUNDIT_ADMIN_PASSWORD`, `FOUNDIT_DATA_DIR` (database + uploads location), `FOUNDIT_RATE_LIMIT` (0 disables), `FOUNDIT_TRUST_PROXY` (1 behind Cloudflare/nginx), `FOUNDIT_WEIGHTS_FILE` (JSON of fusion weights, e.g. `artifacts/tuned_weights.json`). Matching constants (τ for date/location, thresholds, categories, zones) live in `app/config.py`; campus places in `data/campus_zones.csv` (x/y in metres — edit it for your campus).

## Limitations (stated openly)

* Evaluation data bundled here is synthetic; real accuracy is unknown until you run the pilot / collect pairs.
* Classical image features cannot separate two near-identical items (two black phones); that is what the human verification step is for.
* A match needs both reports to exist; most lost items are never reported found. Owners must come back to the site — there are no push notifications (see Future work).
* Mixed-language text is only partly handled by the synonym map (extend `SYNONYMS` from your real reports).
* Scores are heuristics, not calibrated probabilities; scores for pairs with vs. without photos are normalised differently.
* Rate limiting is in-memory (single process); manage keys are bearer secrets — whoever has the key controls the report.
* Docker files are provided but were not run in the build environment; deployment notes are in `docs/DEPLOYMENT.md`.

## Future work

Pretrained CNN embedding as an extra image sub-score (justify with the ablation); e-mail/WhatsApp notifications for new suggestions; learning-to-rank from pilot feedback (👍/👎 and confirmed returns); synonym mining from real descriptions; multilingual text; PostgreSQL + background worker for larger deployments.

## Tech stack

Python · FastAPI · SQLAlchemy/SQLite · Pandas · NumPy · scikit-learn · Pillow · HTML/CSS/vanilla JS · Chart.js · pytest · Playwright. Everything is free and CPU-only.

MIT licensed — see `LICENSE`. Third-party assets keep their own licences: Chart.js (MIT, `static/js/vendor/`), Inter font (SIL OFL, `static/fonts/`), Lucide icons (ISC, `static/js/LUCIDE_LICENSE.txt`), axe-core (MPL-2.0, `tests/e2e/vendor/`, tests only).
