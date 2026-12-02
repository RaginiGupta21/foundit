from datetime import date

import numpy as np
from PIL import Image

from app.matching import context_sim, fusion
from app.matching.image_features import extract_features, features_from_json, features_to_json
from app.matching.image_sim import compare_matrix, image_similarity
from app.matching.text_sim import TextMatcher, answer_similarity, shared_terms, tokenize
from data.synthetic_seed import render_photo


# ---------------- text
def test_tokenize_synonyms_and_stemming():
    assert "earphone" in tokenize("Black EARBUDS")
    assert tokenize("keys") == tokenize("keychain")
    assert "blue" in tokenize("navy backpack") and "bag" in tokenize("navy backpack")


def test_text_ranks_same_item_first_even_with_synonyms_and_typos():
    corpus = ["black earbuds boat wired", "black earphones boAt", "red leather wallet", "brown purse", "silver keys red tag"]
    m = TextMatcher().fit(corpus)
    s = m.similarity(["black earbuds boat wired"], ["black earphones boAt", "brown purse", "blak earbds boat"])[0]
    assert s[0] > s[1] and s[2] > s[1]
    assert 0 <= s.min() and s.max() <= 1


def test_text_empty_corpus_is_safe():
    m = TextMatcher().fit(["", "  "])
    assert m.similarity(["a"], ["b"]).shape == (1, 1)


def test_shared_terms_explain():
    assert "samsung" in shared_terms("Black Samsung phone", "found a samsung mobile")


def test_answer_similarity():
    assert answer_similarity("mountain lake", "mountain lake") > 0.95
    assert answer_similarity("mountain", "mountain lake") > 0.4
    assert answer_similarity("cat photo", "mountain lake") < 0.4


# ---------------- image
def _feat(seed, color="black", cat="Phone", acc=0, aspect=1.0):
    return extract_features(render_photo(cat, "phone", color, acc, 0, np.random.default_rng(seed), aspect=aspect))


def test_image_same_object_beats_different_objects():
    a1, a2 = _feat(1, "red", "Bag", 2, 1.0), _feat(2, "red", "Bag", 2, 1.0)    # same object, 2 photos
    b = _feat(3, "blue", "Bottle", 4, 0.9)
    c = _feat(4, "green", "Keys", 1, 1.0)
    assert image_similarity(a1, a2) > image_similarity(a1, b)
    assert image_similarity(a1, a2) > image_similarity(a1, c)


def test_image_features_json_roundtrip_and_dominant_colour():
    f = _feat(5, "red", "Bag")
    g = features_from_json(features_to_json(f))
    assert g["dominant"] == f["dominant"] == "red"
    assert np.allclose(f["colour"], g["colour"], atol=1e-4)
    assert abs(g["colour"].sum() - 1) < 1e-3


def test_compare_matrix_shape_and_range():
    fs = [_feat(i, c) for i, c in enumerate(["red", "blue", "green"])]
    m = compare_matrix(fs, fs[:2])
    assert m["score"].shape == (3, 2) and 0 <= m["score"].min() and m["score"].max() <= 1
    assert m["score"][0, 0] > 0.9                                        # an image matches itself


# ---------------- context
def test_category_scores():
    cs = context_sim.category_score
    assert cs("Phone", "Phone") == 1 and cs("Phone", "Earphones") == 0.5 and cs("Phone", "Bag") == 0
    assert cs("Other", "Phone") == 0.3


def test_date_score_direction_and_decay():
    ds = context_sim.date_score
    d0 = date(2026, 5, 10)
    assert ds(d0, d0) == 1
    assert 0 < ds(d0, date(2026, 5, 17)) < ds(d0, date(2026, 5, 11)) < 1
    assert ds(d0, date(2026, 5, 9)) == 1            # 1 day grace
    assert ds(d0, date(2026, 5, 1)) == 0            # found long before it was lost: impossible


def test_location_score():
    assert context_sim.location_score(0) == 1
    assert context_sim.location_score(300) < context_sim.location_score(100)
    assert context_sim.location_score(None) == 0
    assert context_sim.zone_distance((0, 0), (3, 4)) == 5


# ---------------- fusion
def test_fusion_weighted_mean_and_renormalisation():
    w = {"text": 0.4, "image": 0.2, "category": 0.2, "location": 0.1, "date": 0.1}
    full = fusion.fuse({"text": 1, "image": 1, "category": 1, "location": 1, "date": 1}, w)
    assert abs(full - 1) < 1e-9
    no_img = fusion.fuse({"text": 1, "image": None, "category": 0, "location": 0, "date": 0}, w)
    assert abs(no_img - 0.4 / 0.8) < 1e-9           # image weight dropped, rest renormalised
    assert fusion.effective_weights({"text": 1, "image": None, "category": 1, "location": 1, "date": 1}, w)["text"] == 0.5


def test_confidence_labels():
    assert fusion.confidence(0.8) == "high" and fusion.confidence(0.55) == "medium" and fusion.confidence(0.3) == "low"
