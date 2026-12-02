import numpy as np

from app.matching import evaluation as ev


def test_rank_metrics_known_values():
    total = np.array([[0.9, 0.1, 0.2], [0.3, 0.8, 0.5], [0.2, 0.9, 0.4]])
    true_idx = np.array([0, 2, 0])
    ranks = ev.ranks_from_matrix(total, true_idx)
    assert ranks.tolist() == [1, 2, 3]
    m = ev.rank_metrics(ranks, ks=(1, 3))
    assert abs(m["Hit@1"] - 1 / 3) < 1e-9 and m["Hit@3"] == 1.0
    assert abs(m["MRR"] - (1 + 0.5 + 1 / 3) / 3) < 1e-9
    assert abs(m["nDCG@5"] - (1 + 1 / np.log2(3) + 1 / 2) / 3) < 1e-9


def test_ties_are_pessimistic_and_unmatched_rows_ignored():
    total = np.array([[0.5, 0.5, 0.5], [0.1, 0.2, 0.3]])
    ranks = ev.ranks_from_matrix(total, np.array([1, -1]))
    assert ranks.tolist() == [3] and len(ranks) == 1


def test_pair_metrics_perfect_and_random():
    truth = np.zeros((3, 4), bool)
    truth[0, 0] = truth[1, 1] = truth[2, 2] = True
    perfect = truth.astype(float)
    m = ev.pair_metrics(perfect, truth)
    assert m["PR-AUC"] == 1.0 and m["best_F1"] == 1.0


def test_weight_grid_is_a_simplex():
    W = ev.weight_grid(0.25)
    assert np.allclose(W.sum(1), 1) and (W >= 0).all() and len(W) == 70      # C(4+4,4)


def test_tuning_prefers_the_informative_signal():
    rng = np.random.default_rng(0)
    L, F = 40, 40
    informative = rng.uniform(0, 0.5, (L, F))
    informative[np.arange(L), np.arange(L)] = rng.uniform(0.8, 1.0, L)           # true pair stands out
    noise = lambda: rng.uniform(0, 1, (L, F))
    sig = {"text": informative, "image": np.full((L, F), np.nan), "category": noise(), "location": noise(), "date": noise()}
    tidx = np.arange(L)
    w, mrr = ev.tune_weights(sig, tidx, step=0.1)
    assert w["text"] == max(w.values()) and mrr > 0.95
    cv = ev.cross_validated_tuning(sig, tidx, k=4, step=0.1)
    assert ev.rank_metrics(cv["heldout_ranks"])["MRR"] > 0.9


def test_bootstrap_ci_brackets_the_mean():
    v = np.array([1, 0, 1, 1, 0, 1, 1, 1, 0, 1], float)
    lo, hi = ev.bootstrap_ci(v)
    assert lo <= v.mean() <= hi


def test_end_to_end_on_tiny_synthetic_dataset(tmp_path):
    from data.synthetic_seed import generate_dataset
    generate_dataset(tmp_path, n_matched=12, n_lost_only=3, n_found_only=5, seed=3)
    lost_df, found_df, lost, found, tidx = ev.load_ground_truth(tmp_path / "items.csv")
    assert (tidx >= 0).sum() == 12
    sig = ev.build_signals(lost, found)
    m, total, ranks = ev.evaluate_config(sig, {"text": .35, "image": .25, "category": .15, "location": .15, "date": .1}, tidx)
    assert total.shape == (len(lost), len(found)) and m["Hit@5"] > 0.5      # far above random (5/~20)
    by_cat, worst = ev.error_analysis(total, tidx, lost_df, found_df)
    assert len(worst) > 0 and "hit1" in by_cat.columns
