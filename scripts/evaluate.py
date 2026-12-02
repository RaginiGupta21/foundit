"""Evaluate the FoundIt matcher on a labelled dataset.

    python scripts/evaluate.py                                  # synthetic benchmark (smoke test)
    python scripts/evaluate.py --data data/ground_truth/real/items.csv --label "Real pilot pairs"

Outputs: docs/results/*.csv|json, docs/figures/*.png, docs/EVALUATION_RESULTS.md
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve

from app import config
from app.matching import evaluation as ev
from app.matching import image_sim
from app.matching.fusion import SIGNALS, fuse_arrays


def md_table(df: pd.DataFrame, floatfmt="{:.3f}") -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(floatfmt.format(v) if isinstance(v, (float, np.floating)) else str(v) for v in r) + " |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data/ground_truth/synthetic/items.csv"))
    ap.add_argument("--label", default=None)
    ap.add_argument("--out", default=str(ROOT / "docs"))
    ap.add_argument("--step", type=float, default=0.05, help="weight-grid resolution")
    ap.add_argument("--folds", type=int, default=5)
    a = ap.parse_args()
    out = Path(a.out)
    (out / "results").mkdir(parents=True, exist_ok=True)
    (out / "figures").mkdir(parents=True, exist_ok=True)
    synthetic = "synthetic" in a.data
    label = a.label or ("Synthetic benchmark (generated)" if synthetic else "Ground-truth dataset")

    print("Loading data and extracting features ...")
    lost_df, found_df, lost, found, tidx = ev.load_ground_truth(a.data)
    sig = ev.build_signals(lost, found)
    L, F = len(lost), len(found)
    n_pos = int((tidx >= 0).sum())
    has_l = sum(r.features is not None for r in lost)
    has_f = sum(r.features is not None for r in found)
    print(f"{L} lost / {F} found reports, {n_pos} true pairs; photos: {has_l} lost, {has_f} found")

    # ------------------------------------------------------------ ablation
    rows, totals = [], {}
    for name, w in ev.default_ablation_configs().items():
        m, tot, ranks = ev.evaluate_config(sig, w, tidx)
        totals[name] = (tot, ranks)
        rows.append({"Configuration": name, **{k: m[k] for k in ("Hit@1", "Hit@3", "Hit@5", "MRR", "nDCG@5", "PR-AUC", "best_F1")}})
    # random baseline (expected values for a uniformly random ordering of the F found items)
    rand = {"Configuration": "Random ordering (expected)", **{f"Hit@{k}": k / F for k in (1, 3, 5)},
            "MRR": float(np.mean(1 / np.arange(1, F + 1))), "nDCG@5": float(np.mean([1 / np.log2(r + 1) if r <= 5 else 0 for r in range(1, F + 1)])),
            "PR-AUC": n_pos / (L * F), "best_F1": np.nan}
    print("Tuning weights (cross-validated) ...")
    cv = ev.cross_validated_tuning(sig, tidx, k=a.folds, step=a.step)
    mh = ev.rank_metrics(cv["heldout_ranks"])
    fw = cv["final_weights"]
    mt, tot_t, ranks_t = ev.evaluate_config(sig, fw, tidx)
    totals["Tuned weights"] = (tot_t, ranks_t)
    rows.append({"Configuration": f"Tuned weights ({a.folds}-fold CV, held-out)",
                 **{k: mh[k] for k in ("Hit@1", "Hit@3", "Hit@5", "MRR", "nDCG@5")}, "PR-AUC": mt["PR-AUC"], "best_F1": mt["best_F1"]})
    abl = pd.DataFrame(rows + [rand])
    abl.to_csv(out / "results/ablation.csv", index=False)

    # image-only diagnostic on the photo subset
    li = [i for i in range(L) if lost[i].features is not None and tidx[i] >= 0 and found[tidx[i]].features is not None]
    fi = [j for j in range(F) if found[j].features is not None]
    img_row = None
    if li and fi:
        cmp = image_sim.compare_matrix([lost[i].features for i in li], [found[j].features for j in fi])
        pos = {j: c for c, j in enumerate(fi)}
        sub_true = np.array([pos[tidx[i]] for i in li])
        rk = (cmp["score"] >= cmp["score"][np.arange(len(li)), sub_true][:, None]).sum(1)
        img_row = {k: v for k, v in ev.rank_metrics(rk, ks=(1, 3, 5)).items()}
        img_row["n_candidates"] = len(fi)

    # CIs for the default configuration
    default_ranks = totals["+ Date (default weights)"][1]
    ci = {f"Hit@{k}": ev.bootstrap_ci((default_ranks <= k).astype(float)) for k in (1, 3)}
    ci["MRR"] = ev.bootstrap_ci(1.0 / default_ranks)

    # classification metrics for default
    m_def, tot_def, _ = ev.evaluate_config(sig, config.FUSION_WEIGHTS, tidx)

    policy = ev.display_policy_table(tot_def, tidx)
    policy.to_csv(out / "results/display_policy.csv", index=False)
    print(policy.round(3).to_string(index=False))

    # error analysis
    by_cat, worst = ev.error_analysis(tot_def, tidx, lost_df, found_df)
    by_cat.to_csv(out / "results/errors_by_category.csv")
    worst.to_csv(out / "results/worst_cases.csv", index=False)

    # signal separability + image calibration suggestion
    truth = ev.truth_matrix((L, F), tidx)
    sep = []
    for k in SIGNALS:
        v = sig[k]
        ok = ~np.isnan(v)
        t, f = v[ok & truth], v[ok & ~truth]
        if len(t) and len(f):
            sep.append({"Signal": k, "mean(true pairs)": t.mean(), "mean(false pairs)": f.mean(),
                        "AUC-like": float((t[:, None] > np.random.default_rng(0).choice(f, 400)[None, :]).mean() + 0.5 * (t[:, None] == np.random.default_rng(0).choice(f, 400)[None, :]).mean())})
    sep = pd.DataFrame(sep)
    calib = None
    if li and fi:
        raw = image_sim.compare_matrix([lost[i].features for i in li], [found[j].features for j in fi], calibration=(0, 1))["raw"]
        tm = np.zeros(raw.shape, bool)
        tm[np.arange(len(li)), sub_true] = True
        calib = (float(np.median(raw[~tm])), float(np.quantile(raw[tm], 0.9)))

    json.dump({"label": label, "n_lost": L, "n_found": F, "n_true_pairs": n_pos, "tuned_weights": fw,
               "cv_weight_mean": cv["weight_mean"], "cv_weight_std": cv["weight_std"],
               "default_weights": config.FUSION_WEIGHTS, "suggested_image_calibration": calib},
              open(out / "results/tuning.json", "w"), indent=2)
    config.ARTIFACT_DIR.mkdir(exist_ok=True)
    json.dump(fw, open(config.ARTIFACT_DIR / "tuned_weights.json", "w"), indent=2)

    # ------------------------------------------------------------ figures
    fig, ax = plt.subplots(figsize=(9, 4.6))
    plot = abl[abl.Configuration != rand["Configuration"]]
    x = np.arange(len(plot))
    for i, (k, c) in enumerate((("Hit@1", "#a5b4fc"), ("Hit@3", "#6366f1"), ("MRR", "#312e81"))):
        ax.bar(x + (i - 1) * 0.26, plot[k], 0.26, label=k, color=c)
    ax.set_xticks(x)
    ax.set_xticklabels([c.replace(" (", "\n(") for c in plot.Configuration], fontsize=7.5)
    ax.set_ylim(0, 1)
    ax.set_ylabel("score")
    ax.set_title(f"Ablation: ranking quality as signals are added\n({label})", fontsize=10)
    ax.legend(frameon=False, ncol=3)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "figures/ablation.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.6, 4.4))
    for name, col in (("Text only", "#94a3b8"), ("+ Date (default weights)", "#4f46e5"), ("Tuned weights", "#f59e0b")):
        p, r, _ = precision_recall_curve(truth.ravel(), totals[name][0].ravel())
        ax.plot(r, p, label=name, color=col, lw=2)
    ax.set_xlabel("recall")
    ax.set_ylabel("precision")
    ax.set_title("Pair-level precision-recall", fontsize=10)
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "figures/pr_curves.png", dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 5, figsize=(14, 2.8))
    for ax, k in zip(axes, SIGNALS):
        v = sig[k]
        ok = ~np.isnan(v)
        ax.hist(v[ok & ~truth], bins=20, range=(0, 1), density=True, alpha=.6, color="#94a3b8", label="different items")
        ax.hist(v[ok & truth], bins=20, range=(0, 1), density=True, alpha=.7, color="#4f46e5", label="same item")
        ax.set_title(k, fontsize=10)
        ax.set_yticks([])
        ax.spines[["top", "right", "left"]].set_visible(False)
    axes[0].legend(frameon=False, fontsize=7)
    fig.suptitle("How well does each signal separate true pairs from false pairs?", fontsize=10)
    fig.tight_layout()
    fig.savefig(out / "figures/signal_distributions.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    capped = np.minimum(default_ranks, 11)
    ax.bar(range(1, 12), [(capped == r).mean() for r in range(1, 12)], color="#4f46e5")
    ax.set_xticks(range(1, 12))
    ax.set_xticklabels([str(i) for i in range(1, 11)] + ["10+"])
    ax.set_xlabel("rank of the true match in the suggestion list")
    ax.set_ylabel("share of lost reports")
    ax.set_title("Where does the correct item appear? (default weights)", fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "figures/rank_distribution.png", dpi=150)
    plt.close(fig)

    # ------------------------------------------------------------ report
    pm = m_def
    md = [f"# Evaluation results\n",
          f"**Dataset:** {label}  \n**Reports:** {L} lost, {F} found - {n_pos} lost reports have a true counterpart; "
          f"{L - n_pos} lost reports have none (they must *not* attract confident suggestions). Photos: {has_l}/{L} lost, {has_f}/{F} found.\n"]
    if synthetic:
        md.append("> **Read this first.** These numbers come from the *synthetic* benchmark produced by `data/synthetic_seed.py` "
                  "(rendered shapes, templated descriptions). They prove the pipeline runs end-to-end and show *relative* behaviour of the "
                  "signals, but they are **not** evidence of real-world accuracy. Re-run `python scripts/evaluate.py --data <your real items.csv>` "
                  "with pairs you collected yourself before quoting any number in a report or interview.\n")
    md += ["## 1. Ablation study (ranking quality)\n",
           "For every lost report we rank all found reports and ask where the true match lands. Ties are counted pessimistically.\n",
           md_table(abl.drop(columns=["best_F1"])), "",
           "*Tuned row: ranking metrics are held-out (cross-validated); its PR-AUC is computed in-sample on the final weights.*\n",
           f"95% bootstrap CIs for the default configuration: Hit@1 {ci['Hit@1'][0]:.2f}-{ci['Hit@1'][1]:.2f}, "
           f"Hit@3 {ci['Hit@3'][0]:.2f}-{ci['Hit@3'][1]:.2f}, MRR {ci['MRR'][0]:.2f}-{ci['MRR'][1]:.2f}.\n",
           "![ablation](figures/ablation.png)\n"]
    if img_row:
        md += ["**Image signal alone** (diagnostic; only lost reports whose true found item also has a photo, candidates = found items with photos): "
               f"Hit@1 {img_row['Hit@1']:.2f}, Hit@3 {img_row['Hit@3']:.2f}, MRR {img_row['MRR']:.2f} over {img_row['n_lost_with_match']} lost reports and {img_row['n_candidates']} candidate photos. "
               "Not comparable with the table above (different candidate set).\n"]
    md += ["## 2. Pair-level classification (default weights)\n",
           f"* PR-AUC (average precision): **{pm['PR-AUC']:.3f}**  (a random scorer would get {n_pos / (L * F):.4f})",
           f"* Best-F1 operating point: F1 {pm['best_F1']:.3f} at threshold {pm['best_threshold']:.2f} "
           f"(precision {pm['precision@best']:.3f}, recall {pm['recall@best']:.3f})",
           f"* At the app's display threshold ({pm['threshold_display']:.2f}): precision {pm['precision@display']:.3f}, recall {pm['recall@display']:.3f}\n",
           "Precision is low in absolute terms because we score *every* lost x found pair, so most pairs are negatives. "
           "That is why FoundIt shows a *ranked shortlist* (top-k) rather than a single yes/no decision.\n",
           "### Display policy (what a person actually sees)\n",
           "The app shows at most the top 10 candidates and hides anything below `MIN_DISPLAY_SCORE`. Choosing that threshold is a trade-off between *missing* the true match and *cluttering* the list:\n",
           md_table(policy), "",
           f"Current setting: `MIN_DISPLAY_SCORE = {config.MIN_DISPLAY_SCORE}`. Re-pick it on your real pilot data.\n",
           "![pr](figures/pr_curves.png)\n", "![ranks](figures/rank_distribution.png)\n",
           "## 3. Weight tuning\n",
           f"Exhaustive grid search (step {a.step}) maximising MRR, {a.folds}-fold cross-validation over lost reports. "
           f"Near-ties are resolved toward the default weights (regularisation).\n",
           md_table(pd.DataFrame({"signal": list(SIGNALS), "default": [config.FUSION_WEIGHTS[k] for k in SIGNALS],
                                  "tuned (all data)": [fw[k] for k in SIGNALS], "CV mean": [cv["weight_mean"][k] for k in SIGNALS],
                                  "CV std": [cv["weight_std"][k] for k in SIGNALS]})), "",
           f"Held-out MRR with tuned weights: **{mh['MRR']:.3f}** vs default **{rows[5]['MRR']:.3f}**. "
           "If the gain is within the bootstrap interval, keep the simple default weights. "
           "Large fold-to-fold standard deviations mean the data cannot pin that weight down.\n",
           "## 4. How separable is each signal?\n", md_table(sep), "",
           "![signals](figures/signal_distributions.png)\n"]
    if calib:
        md.append(f"Suggested `IMAGE_CALIBRATION` for this dataset: lo={calib[0]:.2f} (median raw score of non-matching pairs), "
                  f"hi={calib[1]:.2f} (90th percentile of matching pairs). Current setting: {config.IMAGE_CALIBRATION}.\n")
    md += ["## 5. Error analysis\n", "Hit@1 by category (worst first):\n", md_table(by_cat.reset_index()), "",
           "Hardest cases (`results/worst_cases.csv`):\n", md_table(worst[["lost_title", "true_found_title", "rank", "top_wrong_title", "top_wrong_score"]]), "",
           "## 6. Limitations\n",
           "* Small dataset -> wide confidence intervals; treat differences below ~5 points as noise.",
           "* Classical image features (colour/texture/shape) cannot tell apart two similar black phones; they mostly help rule out *different-looking* items. "
           "A small pretrained CNN embedding is the natural next experiment (see README, 'Future work').",
           "* Scores are heuristic similarities, **not calibrated probabilities**.",
           "* Cold start: a match needs both reports to exist; most lost items are never reported found.",
           "* Mixed-language descriptions (Hinglish/regional words) are only partly handled by the synonym map.",
           "* Missing photos change the normalisation of the score, so scores of pairs with and without photos are not perfectly comparable (this lowers pooled PR-AUC but not within-item ranking)."]
    (out / "EVALUATION_RESULTS.md").write_text("\n".join(md), encoding="utf-8")
    print("\n" + abl.round(3).to_string(index=False))
    print("tuned:", {k: round(v, 2) for k, v in fw.items()})
    print("wrote", out / "EVALUATION_RESULTS.md")


if __name__ == "__main__":
    main()
