# Collecting a real ground-truth dataset

The bundled benchmark is **synthetic**. To make credible claims you need real *(lost report, found report)* pairs that you know belong together. Aim for **80–150 real objects**.

## Protocol (one afternoon with friends/classmates)
1. **Objects.** Borrow everyday items (phones, bottles, bags, keys, wallets, earphones, jackets, calculators…). Never use real ID cards, bank cards or documents.
2. **Two photographers.** Person A photographs the object (this is the *lost* photo — optional for ~50 %). Person B photographs it **again** in a different place, angle and light (the *found* photo). This reproduces the real gap between an owner's photo and a finder's photo.
3. **Two descriptions, written independently.** A (the "owner") writes title + description from memory without looking at B's text. B (the "finder") writes theirs **without seeing A's** and keeps one detail secret (as a real finder would).
4. **Place and date.** For each object pick where/when it was "lost" and "found" using the app's zones (found place = same, nearby or random; found date = same day … two weeks later).
5. **Distractors.** Add 30–60 found-only objects and 20–30 lost-only objects (no counterpart) — plus deliberate look-alikes (same category + colour). Without distractors, ranking is trivially easy.
6. **Consent.** Participants agree their descriptions/photos may be used for the project (see `CONSENT_FORM.md`). No faces, no personal information in photos.

## Format — `data/ground_truth/<name>/items.csv` + `images/`
| column | meaning |
|---|---|
| `item_id` | unique integer per row |
| `object_id` | **same value on the lost and the found row of one object**; empty for distractors |
| `kind` | `lost` or `found` |
| `title`, `description`, `category`, `color`, `brand` | as typed in the app (`category` from `app/config.py`) |
| `zone_id` | id from `data/campus_zones.csv` |
| `event_date` | `YYYY-MM-DD` |
| `image_path` | path relative to the CSV, or empty |

A starter file is in `data/ground_truth/real_template/items.csv`.

## Evaluate
```bash
python scripts/evaluate.py --data data/ground_truth/real/items.csv --label "Real collected pairs (n=..)"
```
This regenerates `docs/EVALUATION_RESULTS.md`, figures, tuned weights and the display-policy table. Then re-pick `IMAGE_CALIBRATION`, `MIN_DISPLAY_SCORE` and (if the CV gain is real) the weights in `app/config.py`.

## Good practice
* Split/cross-validate **by object**, never by row (the scripts already do this per lost report).
* Report confidence intervals; with ~100 objects differences < 5 points are noise.
* Keep a held-out set you never tune on, for the final number.
* Mine `SYNONYMS` from your real descriptions (e.g. local words for "bag", "tiffin", "copy").
* Document everything you excluded and why.
