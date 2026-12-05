# 5-minute demo script (and interview talking points)

**Setup:** `./run.sh` (demo data loaded). The first visit shows a welcome dialog; choose *Show me around* for the built-in tour, or open `/guide.html#demo` for the tracked 2-minute mission (it pre-fills sample reports, so you can demo the whole journey in one browser). Tip: show the dark theme with the moon icon, and resize the window to show the mobile layout. Open `http://127.0.0.1:8000`. Have `artifacts/demo_tokens.json` ready for the owner view.

| Min | Show | Say |
|---|---|---|
| 0:00 | Home page | "People lose things on campus and finders can't find owners. FoundIt ranks likely matches and explains why." |
| 0:30 | **I found something** wizard (don't submit all) | "A finder keeps one detail secret. Photos have GPS stripped; ID cards are never photographed." |
| 1:15 | Item page of a lost item (use `item.html?id=…`) → **Smart matches** | "Each match has a score *and* a breakdown: description, photo, category, place, date. Reasons are in plain English. It is a similarity score, not a probability." |
| 2:00 | Click the thumbs-up / thumbs-down buttons | "This feedback becomes real-world training/evaluation data in the pilot." |
| 2:15 | **This is mine** → claim form | "Owner answers the finder's private question. Contact is hidden." |
| 2:45 | Finder view (token from `demo_tokens.json` in My reports → add) → claims | "The finder sees both answers and decides. Only then is contact revealed." Approve → claimant page shows contact → "I got my item back". |
| 3:30 | **Dashboard** | "Recovery rate, median time to return, and real-world Hit@3 from confirmed returns. (Demo data banner — pilot data will replace it.)" |
| 4:15 | `docs/EVALUATION_RESULTS.md` figure | "Ablation: text only → +place → +date. Photos alone beat chance 30×. Weight tuning barely helps, so I kept simple weights." |
| 4:45 | Pilot plan | "Baseline, success criteria, consent, privacy — written before launch." |

## Likely questions — honest answers
* **"How accurate is it?"** On my *synthetic* benchmark Hit@3 ≈ 0.91; I don't claim that for real data. The pilot data re-evaluates it, with confidence intervals.
* **"Why not deep learning?"** Dataset is small, CPU-only, and I wanted explainability. The ablation shows what classical features add; a pretrained CNN is the planned experiment and I'd adopt it only if it earns its complexity.
* **"What if two items look identical?"** The verification question, answered privately and judged by the finder, exists exactly for that.
* **"Privacy?"** No accounts, hashed manage keys, hidden contacts, EXIF stripped, ID photos never stored, 90-day expiry, deletion, admins can't see contacts, anonymised exports.
* **"What failed?"** (Real examples from development) background colours swamped the colour histogram until I added foreground masking (Hit@3 0.04 → 0.51 on photo-only ranking); a button `id="reset"` shadowed `form.reset()`; my first synthetic data had unrelated nouns for the same object and made text look worse than it was — found by reading failure cases.
* **"What would you do next?"** Notifications, learning-to-rank from pilot feedback, synonym mining, multilingual text.
