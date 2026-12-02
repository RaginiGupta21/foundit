"""Image similarity from the classical features. Vectorised: compare many photos at once."""
import numpy as np

from app import config


def compare_matrix(feats_a: list[dict], feats_b: list[dict], part_weights: dict | None = None,
                   calibration: tuple[float, float] | None = None) -> dict[str, np.ndarray]:
    """Return matrices [len(a), len(b)] for each part and the calibrated overall `score`.

    colour / texture : histogram intersection  (sum of element-wise minima, in [0,1])
    shape            : mean of HOG-lite cosine and silhouette-geometry similarity
    hash             : 1 - normalised Hamming distance, rescaled so 'random' (0.5) -> 0
    score            : weighted raw similarity, linearly stretched with `calibration`
                       so unrelated photos land near 0 (constants re-fit on real data).
    """
    pw = part_weights or config.IMAGE_PART_WEIGHTS
    lo, hi = calibration or config.IMAGE_CALIBRATION
    na, nb = len(feats_a), len(feats_b)
    if na == 0 or nb == 0:
        z = np.zeros((na, nb))
        return {"colour": z, "texture": z, "shape": z, "hash": z, "raw": z, "score": z}

    def stack(key, fs):
        return np.stack([f[key] for f in fs]).astype(np.float64)

    out = {}
    for key in ("colour", "texture"):
        A, B = stack(key, feats_a), stack(key, feats_b)
        out[key] = np.minimum(A[:, None, :], B[None, :, :]).sum(-1)
    A, B = stack("shape", feats_a), stack("shape", feats_b)
    hog = np.clip(A @ B.T, 0.0, 1.0)
    GA, GB = stack("geom", feats_a), stack("geom", feats_b)
    geo = np.clip(1.0 - 2.5 * np.linalg.norm(GA[:, None, :] - GB[None, :, :], axis=-1), 0.0, 1.0)
    out["shape"] = 0.5 * hog + 0.5 * geo
    A, B = stack("hash", feats_a), stack("hash", feats_b)
    ham = (A[:, None, :] != B[None, :, :]).sum(-1) / A.shape[1]
    out["hash"] = np.clip((1.0 - ham - 0.5) * 2.0, 0.0, 1.0)

    out["raw"] = sum(pw[k] * out[k] for k in ("colour", "texture", "shape", "hash"))
    out["score"] = np.clip((out["raw"] - lo) / (hi - lo), 0.0, 1.0)
    return out


def image_similarity(fa: dict, fb: dict) -> float:
    return float(compare_matrix([fa], [fb])["score"][0, 0])
