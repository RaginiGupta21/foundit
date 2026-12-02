# Architecture

```
Browser (HTML + CSS + vanilla JS, Chart.js vendored)
   │  fetch / JSON / multipart
FastAPI app ── routers/  (HTTP only: validation, headers, status codes)
   │           services/ (business rules: items, claims, privacy, analytics, match orchestration)
   │           matching/ (pure data-science code: no web imports; reused by scripts/evaluate.py)
   ├── SQLite (items, matches, claims, status_events, zones, feedback, flags)
   ├── uploads/   re-encoded JPEGs, EXIF stripped (never for ID/document categories)
   └── BackgroundTasks: score a new/edited item against the opposite kind, store matches
```

## Request flow for a new report
1. `POST /api/items` (multipart) → validate → sanitise image → extract image features → insert row + `status_events`.
2. Response returns immediately with a one-time **manage token** (only its SHA-256 is stored).
3. Background task: `match_service.compute_matches_for_item` builds `Record`s, fits TF-IDF on all item texts, calls `pipeline.signal_matrices` → `fusion.fuse_arrays`, stores the best 20 pairs (score ≥ 0.25) with reasons, then refreshes `rank_for_lost`.
4. `GET /api/items/{id}/matches` reads stored matches (instant), hides matches whose other side is no longer active or below the display threshold (0.45).

## Database (SQLite)

```mermaid
erDiagram
  zones ||--o{ items : "zone_id"
  items ||--o{ matches : "lost_id / found_id"
  items ||--o{ claims : "found_id (lost_id optional)"
  items ||--o{ status_events : ""
  items ||--o{ flags : ""
  zones { int id PK  string name  string area_type  float x  float y }
  items { int id PK  string kind  string title  text description  string category  string color  string brand  int zone_id FK  date event_date  string image_file  text image_features  string status  string reporter_contact  string manage_token_hash  string verification_question  string verification_answer  bool is_demo  datetime created_at  datetime expires_at }
  matches { int id PK  int lost_id FK  int found_id FK  float score_total  float score_text  float score_image  float score_category  float score_date  float score_location  text details  int rank_for_lost  string user_feedback }
  claims { int id PK  int found_id FK  int lost_id FK  string claimant_contact  string claimant_answer  float answer_similarity  string claim_token_hash  string status }
  status_events { int id PK  int item_id FK  string from_status  string to_status  datetime timestamp }
  feedback { int id PK  int rating  string comment }
```
*Private columns* (never in public responses): `reporter_contact`, `reporter_name`, `manage_token_hash`, `verification_answer`, `claimant_*`, `claim_token_hash`.

## Status machine

```mermaid
stateDiagram-v2
  [*] --> open
  open --> claim_pending: claim submitted
  claim_pending --> open: all claims rejected
  claim_pending --> matched: finder approves (contact revealed)
  matched --> returned: claimant or finder confirms hand-over
  open --> closed: reporter / admin closes
  open --> expired: 90 days
  returned --> [*]
```

## API summary (full interactive docs at `/docs`)

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| GET | `/health`, `/api/meta` | – | liveness; categories, zones, weights |
| POST | `/api/items` | – (rate-limited, honeypot) | create report (+ photo) |
| GET | `/api/items` | – | list; filters `kind, category, zone_id, status, date_from, date_to, q, limit, offset` |
| GET | `/api/items/{id}` | optional `X-Manage-Token` | public view, or private fields for the owner |
| GET | `/api/items/{id}/image?thumb=1` | – (sensitive: token) | photo |
| PATCH / DELETE | `/api/items/{id}` | manage token | edit / delete my report |
| POST | `/api/items/{id}/close`, `/returned` | manage token | close / mark returned |
| GET | `/api/items/{id}/matches` | – | ranked matches + breakdown + reasons |
| POST | `/api/matches/{id}/feedback` | manage token of either party | 👍 / 👎 |
| POST | `/api/claims` | – | claimant answers the verification question |
| GET | `/api/claims/{id}` | `X-Claim-Token` | status; finder contact only if approved |
| GET | `/api/items/{id}/claims` | manage token (finder) | review claims |
| POST | `/api/claims/{id}/decide`, `/received` | finder token / claim token | approve·reject / confirm receipt |
| GET | `/api/analytics/{summary,timeseries,by-category,hotspots,match-quality}` | – | dashboard data |
| POST | `/api/feedback`, `/api/items/{id}/flag` | – | satisfaction; report a listing |
| * | `/api/admin/*` | `X-Admin-Password` | moderation, recompute, expire, purge, anonymised export |

## Security & privacy controls
Token-based ownership (hashed at rest, constant-time compare) · contact/answers never in public or admin views · claim brute-force limited (finder approves; ≤5 pending claims per item; rate limits) · upload validation + re-encoding + EXIF strip · sensitive categories: no photo stored, details redacted, excluded from search · strict CSP (`default-src 'self'`) + `nosniff` + `X-Frame-Options: DENY` · all user text HTML-escaped in the UI · auto-expiry and delete-my-report · research export without names, contacts or free-text answers.
