"""Evaluation toolkit: ground-truth loading, ranking/classification metrics, ablation, weight tuning.

Everything here reuses app.matching.pipeline, so the numbers describe the real matcher.
Ranking convention: ranks are PESSIMISTIC about ties (a tied false pair counts as ranked above).
"""
import itertools
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image
from sklearn.metrics import average_precision_score, precision_recall_curve

from app import config
from app.matching.fusion import SIGNALS, fuse_arrays
from app.matching.image_features import extract_features
from app.matching.pipeline import Record, signal_matrices
from app.matching.text_sim import TextMatcher


# ------------------------------------------------------------------ data loading
def load_ground_truth(items_csv, zones_csv=None, use_images=True):
    """items.csv columns: item_id, object_id, kind, title, description, category, color, brand,
    zone_id, event_date, image_path.  Same object_id on a lost and a found row = true match."""
    items_csv = Path(items_csv)
    df = pd.read_csv(items_csv, dtype={"object_id": str}).fillna({"description": "", "color": "", "brand": "", "image_path": "", "object_id": ""})
    zones = pd.read_csv(zones_csv or config.ZONES_CSV).set_index("id")
    recs, ok_img = {}, 0
    for r in df.itertuples():
        feats = None
        if use_images and r.image_path and r.category not in config.SENSITIVE_CATEGORIES:
            p = items_csv.parent / r.image_path
            if p.exists():
                feats = extract_features(Image.open(p))
                ok_img += 1
        z = zones.loc[r.zone_id]
        text = " ".join(filter(None, [r.title, r.title, r.description, r.color, r.brand]))
        recs[r.item_id] = Record(id=r.item_id, text=text, category=r.category,
                                 event_date=date.fromisoformat(str(r.event_date)[:10]),
                                 xy=(float(z.x), float(z.y)), features=feats)
    lost_df = df[df.kind == "lost"].reset_index(drop=True)
    found_df = df[df.kind == "found"].reset_index(drop=True)
    lost = [recs[i] for i in lost_df.item_id]
    found = [recs[i] for i in found_df.item_id]
    obj_to_found = {o: j for j, o in enumerate(found_df.object_id) if o}
    true_idx = np.array([obj_to_found.get(o, -1) if o else -1 for o in lost_df.object_id])
    return lost_df, found_df, lost, found, true_idx


def build_signals(lost, found):
    matcher = TextMatcher().fit([r.text for r in lost + found])
    return signal_matrices(lost, found, matcher)


# ------------------------------------------------------------------ metrics
def ranks_from_matrix(total: np.ndarray, true_idx: np.ndarray) -> np.ndarray:
    """Pessimistic rank of the true found item for every lost item that has one."""
    rows = np.where(true_idx >= 0)[0]
    t = total[rows, true_idx[rows]]
    return (total[rows] >= t[:, None]).sum(1)


def rank_metrics(ranks: np.ndarray, ks=(1, 3, 5, 10)) -> dict:
    ranks = np.asarray(ranks)
    out = {f"Hit@{k}": float((ranks <= k).mean()) for k in ks}
    out["MRR"] = float((1.0 / ranks).mean())
    for k in (5, 10):
        out[f"nDCG@{k}"] = float(np.where(ranks <= k, 1.0 / np.log2(ranks + 1), 0.0).mean())
    out["n_lost_with_match"] = int(len(ranks))
    return out


def truth_matrix(shape, true_idx):
    t = np.zeros(shape, dtype=bool)
    rows = np.where(true_idx >= 0)[0]
    t[rows, true_idx[rows]] = True
    return t


def pair_metrics(total: np.ndarray, truth: np.ndarray, threshold: float | None = None) -> dict:
    """Pair-level classification: PR-AUC (average precision) and best-F1 operating point,
    plus precision/recall at the app's display threshold."""
    y, s = truth.ravel(), total.ravel()
    prec, rec, thr = precision_recall_curve(y, s)
    f1 = 2 * prec * rec / np.maximum(prec + rec, 1e-12)
    b = int(np.argmax(f1[:-1])) if len(thr) else 0
    th = config.MIN_DISPLAY_SCORE if threshold is None else threshold
    pred = s >= th
    tp = int((pred & y).sum())
    return {"PR-AUC": float(average_precision_score(y, s)), "best_F1": float(f1[b]),
            "best_threshold": float(thr[b]), "precision@best": float(prec[b]), "recall@best": float(rec[b]),
            "precision@display": tp / max(int(pred.sum()), 1), "recall@display": tp / max(int(y.sum()), 1),
            "threshold_display": th}


def bootstrap_ci(values, n=2000, seed=0, alpha=0.05):
    v = np.asarray(values, dtype=float)
    rng = np.random.default_rng(seed)
    means = np.array([v[rng.integers(0, len(v), len(v))].mean() for _ in range(n)])
    return float(np.quantile(means, alpha / 2)), float(np.quantile(means, 1 - alpha / 2))


# ------------------------------------------------------------------ ablation
def default_ablation_configs():
    d = config.FUSION_WEIGHTS
    return {
        "Text only": {"text": 1.0},
        "Context only (category+place+date)": {k: d[k] for k in ("category", "location", "date")},
        "Text + Image": {k: d[k] for k in ("text", "image")},
        "+ Category": {k: d[k] for k in ("text", "image", "category")},
        "+ Location": {k: d[k] for k in ("text", "image", "category", "location")},
        "+ Date (default weights)": dict(d),
    }


def evaluate_config(sig, weights, true_idx):
    total = fuse_arrays(sig, weights)
    ranks = ranks_from_matrix(total, true_idx)
    m = rank_metrics(ranks)
    m.update(pair_metrics(total, truth_matrix(total.shape, true_idx)))
    return m, total, ranks


# ------------------------------------------------------------------ weight tuning
def weight_grid(step=0.05, signals=SIGNALS):
    n = int(round(1 / step))
    out = []
    for combo in itertools.product(range(n + 1), repeat=len(signals) - 1):
        if sum(combo) <= n:
            out.append(list(combo) + [n - sum(combo)])
    return np.array(out, dtype=float) / n


def _grid_mrr(sig, rows, true_idx, W, chunk=250):
    num = np.stack([np.nan_to_num(sig[k][rows]) for k in SIGNALS])            # (5, R, F)
    ok = np.stack([(~np.isnan(sig[k][rows])).astype(float) for k in SIGNALS])
    tcol = true_idx[rows]
    scores = np.zeros(len(W))
    for s in range(0, len(W), chunk):
        w = W[s:s + chunk]
        numer = np.tensordot(w, num, axes=(1, 0))                              # (m, R, F)
        denom = np.tensordot(w, ok, axes=(1, 0))
        tot = np.divide(numer, denom, out=np.zeros_like(numer), where=denom > 0)
        tv = np.take_along_axis(tot, tcol[None, :, None].repeat(len(w), 0), axis=2)
        rk = (tot >= tv).sum(2)                                                # (m, R)
        scores[s:s + chunk] = (1.0 / rk).mean(1)
    return scores


def tune_weights(sig, true_idx, rows=None, step=0.05, prior=None):
    """Exhaustive simplex grid; maximise MRR. Among near-ties prefer weights closest to the prior
    (a light regulariser against overfitting to noise)."""
    rows = np.where(true_idx >= 0)[0] if rows is None else rows
    W = weight_grid(step)
    mrr = _grid_mrr(sig, rows, true_idx, W)
    prior_v = np.array([(prior or config.FUSION_WEIGHTS)[k] for k in SIGNALS])
    near = np.where(mrr >= mrr.max() - 0.002)[0]
    best = near[np.argmin(np.linalg.norm(W[near] - prior_v, axis=1))]
    return dict(zip(SIGNALS, map(float, W[best]))), float(mrr[best])


def cross_validated_tuning(sig, true_idx, k=5, step=0.05, seed=0):
    """K-fold over lost items: tune on train folds, score on the held-out fold (honest estimate)."""
    rows = np.where(true_idx >= 0)[0]
    rng = np.random.default_rng(seed)
    perm = rng.permutation(rows)
    folds = np.array_split(perm, k)
    held_ranks, fold_weights = [], []
    for i in range(k):
        test = folds[i]
        train = np.concatenate([folds[j] for j in range(k) if j != i])
        w, _ = tune_weights(sig, true_idx, train, step)
        fold_weights.append(w)
        total = fuse_arrays(sig, w)
        t = total[test, true_idx[test]]
        held_ranks.append((total[test] >= t[:, None]).sum(1))
    final_w, final_train_mrr = tune_weights(sig, true_idx, rows, step)
    wdf = pd.DataFrame(fold_weights)
    return {"final_weights": final_w, "final_train_mrr": final_train_mrr,
            "heldout_ranks": np.concatenate(held_ranks), "fold_weights": wdf,
            "weight_mean": wdf.mean().to_dict(), "weight_std": wdf.std().to_dict()}


# ------------------------------------------------------------------ error analysis
def error_analysis(total, true_idx, lost_df, found_df, top_n=15):
    rows = np.where(true_idx >= 0)[0]
    recs = []
    for i in rows:
        j = true_idx[i]
        order = np.argsort(-total[i])
        rank = int((total[i] >= total[i, j]).sum())
        wrong = order[0] if order[0] != j else order[1]
        recs.append({"lost_id": int(lost_df.item_id[i]), "category": lost_df.category[i], "lost_title": lost_df.title[i],
                     "true_found_title": found_df.title[j], "rank": rank, "true_score": round(float(total[i, j]), 3),
                     "top_wrong_title": found_df.title[wrong], "top_wrong_score": round(float(total[i, wrong]), 3)})
    df = pd.DataFrame(recs)
    by_cat = df.groupby("category").agg(n=("rank", "size"), hit1=("rank", lambda s: (s <= 1).mean()),
                                        hit3=("rank", lambda s: (s <= 3).mean()), median_rank=("rank", "median")).round(3)
    return by_cat.sort_values("hit1"), df.sort_values("rank", ascending=False).head(top_n)


def display_policy_table(total: np.ndarray, true_idx: np.ndarray, thresholds=(0.30, 0.40, 0.45, 0.50, 0.60), top_k=10) -> pd.DataFrame:
    """What the USER experiences for each candidate display threshold (top-k list, hide scores below it):
    * true match shown     - share of lost reports whose true item appears in the list
    * avg suggestions      - list length a person has to read
    * false-alarm rate     - share of lost reports with NO true match that still get >=1 suggestion
    """
    rows = []
    has = true_idx >= 0
    for th in thresholds:
        shown_n, hit, alarm = [], [], []
        for i in range(total.shape[0]):
            order = np.argsort(-total[i])[:top_k]
            keep = order[total[i, order] >= th]
            shown_n.append(len(keep))
            if has[i]:
                hit.append(true_idx[i] in keep)
            else:
                alarm.append(len(keep) > 0)
        rows.append({"threshold": th, "true match shown": float(np.mean(hit)), "avg suggestions": float(np.mean(shown_n)),
                     "false-alarm rate (no true match)": float(np.mean(alarm)) if alarm else float("nan")})
    return pd.DataFrame(rows)
