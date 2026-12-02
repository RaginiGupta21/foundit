# Project report template — FoundIt  *(fill the [brackets] with YOUR real results)*

1. **Problem & motivation** — lost/found friction in [community]; baseline process and its failures (numbers from your baseline).
2. **Objectives & hypotheses** — H1–H5 from `PILOT_PLAN.md`.
3. **Related approaches** — notice boards/WhatsApp, commercial lost-and-found services, image-retrieval and record-linkage literature (cite what you actually read).
4. **System design** — architecture, schema, status machine, privacy-by-design (`ARCHITECTURE.md`).
5. **Data** — how you collected [N] real pairs (`DATASET_GUIDE.md`), consent, distractors, preprocessing, EDA (notebook 01).
6. **Methods** — text (TF-IDF word+char, synonyms), image (masking, colour/texture/shape/hash), context scores, fusion; design choices and why no deep learning *yet*.
7. **Evaluation** — metrics (Hit@k, MRR, nDCG, precision/recall/PR-AUC), ablation table, tuning with CV, error analysis — **on real data**: [paste from `EVALUATION_RESULTS.md`]. Keep the synthetic results in an appendix, labelled as such.
8. **Pilot** — setting, duration, participants, procedure, measures, baseline comparison [table], funnel, SUS [score ± CI], interview themes [quotes].
9. **Results & discussion** — what worked, what didn't, surprises; failure cases; confounders; what you would change.
10. **Ethics, privacy & limitations** — consent, data minimisation, incidents (none/describe), limitations (small N, single community, look-alikes, cold start, language mix).
11. **Future work** — CNN embeddings, notifications, learning-to-rank, multilingual, scale-up.
12. **Appendices** — survey instrument, consent form, config values, reproduction commands (`run.sh`, `pytest`, `evaluate.py`).

**Portfolio one-liner (fill with real numbers):** *"Built and piloted an explainable multimodal lost-and-found matcher with [N] users over [W] weeks: Hit@3 [x]% on [M] real pairs (baseline text-only [y]%), recovery rate [a]% vs [b]% before, SUS [s]."*
