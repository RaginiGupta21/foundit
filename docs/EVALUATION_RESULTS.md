# Evaluation results

**Dataset:** Synthetic benchmark (generated)  
**Reports:** 150 lost, 228 found - 120 lost reports have a true counterpart; 30 lost reports have none (they must *not* attract confident suggestions). Photos: 73/150 lost, 176/228 found.

> **Read this first.** These numbers come from the *synthetic* benchmark produced by `data/synthetic_seed.py` (rendered shapes, templated descriptions). They prove the pipeline runs end-to-end and show *relative* behaviour of the signals, but they are **not** evidence of real-world accuracy. Re-run `python scripts/evaluate.py --data <your real items.csv>` with pairs you collected yourself before quoting any number in a report or interview.

## 1. Ablation study (ranking quality)

For every lost report we rank all found reports and ask where the true match lands. Ties are counted pessimistically.

| Configuration | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | PR-AUC |
|---|---|---|---|---|---|---|
| Text only | 0.575 | 0.775 | 0.842 | 0.696 | 0.721 | 0.460 |
| Context only (category+place+date) | 0.608 | 0.858 | 0.917 | 0.747 | 0.782 | 0.462 |
| Text + Image | 0.575 | 0.775 | 0.842 | 0.699 | 0.725 | 0.487 |
| + Category | 0.575 | 0.800 | 0.867 | 0.708 | 0.739 | 0.449 |
| + Location | 0.667 | 0.858 | 0.900 | 0.771 | 0.797 | 0.596 |
| + Date (default weights) | 0.792 | 0.908 | 0.950 | 0.858 | 0.878 | 0.746 |
| Tuned weights (5-fold CV, held-out) | 0.775 | 0.942 | 0.958 | 0.864 | 0.884 | 0.777 |
| Random ordering (expected) | 0.004 | 0.013 | 0.022 | 0.026 | 0.013 | 0.004 |

*Tuned row: ranking metrics are held-out (cross-validated); its PR-AUC is computed in-sample on the final weights.*

95% bootstrap CIs for the default configuration: Hit@1 0.72-0.86, Hit@3 0.85-0.96, MRR 0.81-0.90.

![ablation](figures/ablation.png)

**Image signal alone** (diagnostic; only lost reports whose true found item also has a photo, candidates = found items with photos): Hit@1 0.20, Hit@3 0.51, MRR 0.39 over 49 lost reports and 176 candidate photos. Not comparable with the table above (different candidate set).

## 2. Pair-level classification (default weights)

* PR-AUC (average precision): **0.746**  (a random scorer would get 0.0035)
* Best-F1 operating point: F1 0.701 at threshold 0.69 (precision 0.730, recall 0.675)
* At the app's display threshold (0.45): precision 0.113, recall 0.967

Precision is low in absolute terms because we score *every* lost x found pair, so most pairs are negatives. That is why FoundIt shows a *ranked shortlist* (top-k) rather than a single yes/no decision.

### Display policy (what a person actually sees)

The app shows at most the top 10 candidates and hides anything below `MIN_DISPLAY_SCORE`. Choosing that threshold is a trade-off between *missing* the true match and *cluttering* the list:

| threshold | true match shown | avg suggestions | false-alarm rate (no true match) |
|---|---|---|---|
| 0.300 | 0.958 | 10.000 | 1.000 |
| 0.400 | 0.958 | 8.433 | 1.000 |
| 0.450 | 0.958 | 6.260 | 1.000 |
| 0.500 | 0.942 | 4.080 | 0.933 |
| 0.600 | 0.850 | 1.627 | 0.567 |

Current setting: `MIN_DISPLAY_SCORE = 0.45`. Re-pick it on your real pilot data.

![pr](figures/pr_curves.png)

![ranks](figures/rank_distribution.png)

## 3. Weight tuning

Exhaustive grid search (step 0.05) maximising MRR, 5-fold cross-validation over lost reports. Near-ties are resolved toward the default weights (regularisation).

| signal | default | tuned (all data) | CV mean | CV std |
|---|---|---|---|---|
| text | 0.350 | 0.250 | 0.260 | 0.042 |
| image | 0.250 | 0.100 | 0.120 | 0.091 |
| category | 0.150 | 0.200 | 0.210 | 0.065 |
| location | 0.150 | 0.300 | 0.200 | 0.061 |
| date | 0.100 | 0.150 | 0.210 | 0.022 |

Held-out MRR with tuned weights: **0.864** vs default **0.858**. If the gain is within the bootstrap interval, keep the simple default weights. Large fold-to-fold standard deviations mean the data cannot pin that weight down.

## 4. How separable is each signal?

| Signal | mean(true pairs) | mean(false pairs) | AUC-like |
|---|---|---|---|
| text | 0.588 | 0.037 | 0.993 |
| image | 0.643 | 0.101 | 0.868 |
| category | 0.950 | 0.186 | 0.945 |
| location | 0.801 | 0.474 | 0.837 |
| date | 0.855 | 0.234 | 0.934 |

![signals](figures/signal_distributions.png)

Suggested `IMAGE_CALIBRATION` for this dataset: lo=0.23 (median raw score of non-matching pairs), hi=0.72 (90th percentile of matching pairs). Current setting: (0.25, 0.65).

## 5. Error analysis

Hit@1 by category (worst first):

| category | n | hit1 | hit3 | median_rank |
|---|---|---|---|---|
| ID/Documents | 9 | 0.444 | 0.667 | 2.000 |
| Earphones | 15 | 0.600 | 0.733 | 1.000 |
| Keys | 8 | 0.625 | 0.750 | 1.000 |
| Bag | 10 | 0.700 | 1.000 | 1.000 |
| Books/Stationery | 13 | 0.769 | 1.000 | 1.000 |
| Bottle | 20 | 0.900 | 0.900 | 1.000 |
| Wallet | 11 | 0.909 | 1.000 | 1.000 |
| Other | 12 | 0.917 | 1.000 | 1.000 |
| Phone | 13 | 0.923 | 1.000 | 1.000 |
| Clothing | 9 | 1.000 | 1.000 | 1.000 |

Hardest cases (`results/worst_cases.csv`):

| lost_title | true_found_title | rank | top_wrong_title | top_wrong_score |
|---|---|---|---|---|
| Blue Realme earbuds | Dark blue earphones | 20 | Blue headphones | 0.592 |
| Dark Milton bottle | Black bottle | 18 | Jet black Milton bottle | 0.627 |
| Dark blue Tupperware bottle | Blue water bottle | 14 | Blue Tupperware bottle | 0.622 |
| Black earphones | Dark Noise earbuds | 11 | Blue headphones | 0.554 |
| White library card | Cream library card | 11 | White library card | 0.710 |
| Blue ID card | Blue student ID | 6 | White ID card | 0.593 |
| Navy headphones | Blue Apple headphones | 5 | Blue headphones | 0.693 |
| Off-white earbuds | White Sony earbuds | 5 | White headphones | 0.683 |
| Green student ID | Green ID card | 5 | White student ID | 0.611 |
| Silver keys | Silver key bunch | 4 | Silver keys | 0.581 |
| Black key bunch | Black keys | 4 | Silver key bunch | 0.624 |
| Off-white ID card | White student ID | 3 | Off-white ID card | 0.738 |
| White headphones | Cream Realme headphones | 3 | White earbuds | 0.697 |
| Blue Redmi phone | Blue smartphone | 3 | White iPhone mobile | 0.548 |
| Grey Skybags backpack | Gray bag | 3 | Gray rucksack | 0.588 |

## 6. Limitations

* Small dataset -> wide confidence intervals; treat differences below ~5 points as noise.
* Classical image features (colour/texture/shape) cannot tell apart two similar black phones; they mostly help rule out *different-looking* items. A small pretrained CNN embedding is the natural next experiment (see README, 'Future work').
* Scores are heuristic similarities, **not calibrated probabilities**.
* Cold start: a match needs both reports to exist; most lost items are never reported found.
* Mixed-language descriptions (Hinglish/regional words) are only partly handled by the synonym map.
* Missing photos change the normalisation of the score, so scores of pairs with and without photos are not perfectly comparable (this lowers pooled PR-AUC but not within-item ranking).