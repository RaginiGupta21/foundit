"""Classical, CPU-only image features (NumPy + Pillow, no deep learning).

Step 0 - foreground mask: the photo border is assumed to be background; pixels far from the
border's median colour are "object". Backgrounds differ between a lost and a found photo, so
every descriptor below is computed on the OBJECT only.
  colour   : joint HSV histogram (12 hue x 3 sat x 3 value bins, hue ignored for greys)
  texture  : Local Binary Pattern histogram (256 codes, flat codes dropped)
  shape    : HOG-lite (gradient-orientation histograms on a 4x4 grid) + rotation-invariant
             silhouette geometry (aspect ratio, compactness)
  hash     : 64-bit difference hash (near-duplicate check; weak across different photos)
plus a human-readable `dominant` colour name used in match explanations.
"""
import json

import numpy as np
from PIL import Image, ImageFilter, ImageOps

COLOUR_NAMES = ["black", "white", "grey", "red", "orange", "yellow", "green",
                "blue", "purple", "pink", "brown"]
_BINS_S = np.array([51, 153])     # saturation 0..255 -> 3 bins
_BINS_V = np.array([85, 170])     # value      0..255 -> 3 bins


def _square(img: Image.Image) -> Image.Image:
    img = ImageOps.exif_transpose(img).convert("RGB")
    w, h = img.size
    side = min(w, h)
    left, top = (w - side) // 2, (h - side) // 2
    return img.crop((left, top, left + side, top + side))


def _name_pixels(hsv: np.ndarray) -> np.ndarray:
    h = hsv[..., 0] * 360.0 / 255.0
    s, v = hsv[..., 1], hsv[..., 2]
    out = np.full(h.shape, 3, dtype=np.int8)                      # default red
    out[(h >= 15) & (h < 40)] = 4                                 # orange
    out[(h >= 40) & (h < 70)] = 5                                 # yellow
    out[(h >= 70) & (h < 165)] = 6                                # green
    out[(h >= 165) & (h < 260)] = 7                               # blue
    out[(h >= 260) & (h < 300)] = 8                               # purple
    out[(h >= 300) & (h < 345)] = 9                               # pink
    out[(h >= 15) & (h < 40) & (v < 170)] = 10                    # dark orange -> brown
    out[((h < 15) | (h >= 345)) & (v < 90)] = 10                  # very dark red -> brown
    out[(s < 45) & (v > 190)] = 1                                 # white
    out[(s < 45) & (v <= 190)] = 2                                # grey
    out[v < 50] = 0                                               # black
    return out


def foreground_mask(rgb: np.ndarray) -> np.ndarray:
    """Cheap object/background split: assume the photo border is background.
    Pixels far (in RGB) from the border's median colour are 'object'. The threshold adapts to how
    noisy / gradient-like the border is. Falls back to 'everything' if the result looks implausible."""
    h, w, _ = rgb.shape
    b = max(3, int(0.07 * min(h, w)))
    border = np.concatenate([rgb[:b].reshape(-1, 3), rgb[-b:].reshape(-1, 3),
                             rgb[:, :b].reshape(-1, 3), rgb[:, -b:].reshape(-1, 3)])
    bg = np.median(border, axis=0)
    spread = float(np.linalg.norm(border.std(axis=0)))
    mask = np.linalg.norm(rgb - bg, axis=2) > max(38.0, 2.2 * spread)
    cover = float(mask.mean())
    return mask if 0.02 <= cover <= 0.85 else np.ones_like(mask, dtype=bool)


def _geometry(mask: np.ndarray) -> list[float]:
    """Rotation- and scale-invariant silhouette descriptors: aspect ratio and compactness."""
    ys, xs = np.nonzero(mask)
    if len(xs) < 20:
        return [0.0, 0.0]
    ev = np.linalg.eigvalsh(np.cov(np.stack([xs, ys]).astype(float)))
    ev = np.maximum(ev, 1e-6)
    aspect = float(np.sqrt(ev[0] / ev[1]))
    compact = float(min(1.0, (len(xs) / ev.sum()) / 8.0))
    return [aspect, compact]


def extract_features(img: Image.Image) -> dict:
    sq = _square(img).resize((112, 112), Image.BILINEAR).filter(ImageFilter.GaussianBlur(1.0))
    rgb = np.asarray(sq, dtype=np.float32)
    mask_full = foreground_mask(rgb)
    sl = slice(8, 104)                                            # ignore the outer frame
    rgb_c, mask = rgb[sl, sl], mask_full[sl, sl]
    if mask.sum() < 30:
        mask = np.ones_like(mask)
    obj = Image.fromarray(rgb_c.astype(np.uint8))

    # --- colour: joint HSV histogram of OBJECT pixels only ----------------------
    hsv = np.asarray(obj.convert("HSV"), dtype=np.float32)
    sb = np.digitize(hsv[..., 1], _BINS_S)
    vb = np.digitize(hsv[..., 2], _BINS_V)
    hb = np.minimum((hsv[..., 0] * 12 / 256).astype(int), 11)
    hb[sb == 0] = 0                                               # grey: hue is noise
    idx = (hb * 9 + sb * 3 + vb)[mask]
    colour = np.bincount(idx, minlength=108).astype(np.float64)
    colour /= colour.sum()
    names = _name_pixels(hsv)[mask]
    dominant = COLOUR_NAMES[int(np.bincount(names, minlength=len(COLOUR_NAMES)).argmax())]

    # --- texture (LBP) and shape (HOG-lite) on grey with background flattened ----
    gray = np.asarray(obj.convert("L"), dtype=np.float32)
    flat = np.where(mask, gray, gray[mask].mean())
    g = np.asarray(Image.fromarray(flat.astype(np.uint8)).resize((64, 64), Image.BILINEAR), dtype=np.float32)
    c = g[1:-1, 1:-1]
    nbrs = [g[0:-2, 0:-2], g[0:-2, 1:-1], g[0:-2, 2:], g[1:-1, 2:],
            g[2:, 2:], g[2:, 1:-1], g[2:, 0:-2], g[1:-1, 0:-2]]
    code = np.zeros(c.shape, dtype=np.uint16)
    for i, n in enumerate(nbrs):
        code += (n >= c + 2).astype(np.uint16) << i               # +2: ignore sensor noise
    texture = np.bincount(code.ravel(), minlength=256).astype(np.float64)
    texture[0] = texture[255] = 0.0                               # flat regions carry no information
    texture = texture / texture.sum() if texture.sum() > 0 else texture

    gy, gx = np.gradient(g)
    mag = np.hypot(gx, gy)
    ang = np.arctan2(gy, gx) % np.pi
    bins = np.minimum((ang / np.pi * 9).astype(int), 8)
    cells = []
    for i in range(4):
        for j in range(4):
            sl2 = (slice(i * 16, (i + 1) * 16), slice(j * 16, (j + 1) * 16))
            cells.append(np.bincount(bins[sl2].ravel(), weights=mag[sl2].ravel(), minlength=9))
    shape = np.concatenate(cells)
    shape = shape / (np.linalg.norm(shape) + 1e-8)

    d = np.asarray(Image.fromarray(flat.astype(np.uint8)).resize((9, 8), Image.BILINEAR), dtype=np.float32)
    hash_bits = (d[:, 1:] > d[:, :-1]).astype(np.uint8).ravel()

    return {"colour": colour, "texture": texture, "shape": shape, "hash": hash_bits,
            "geom": np.asarray(_geometry(mask)), "dominant": dominant}


def features_to_json(f: dict) -> str:
    return json.dumps({
        "v": 1,
        "colour": np.round(f["colour"], 5).tolist(),
        "texture": np.round(f["texture"], 5).tolist(),
        "shape": np.round(f["shape"], 5).tolist(),
        "hash": [int(b) for b in f["hash"]],
        "geom": np.round(f["geom"], 4).tolist(),
        "dominant": f["dominant"],
    })


def features_from_json(s: str) -> dict:
    d = json.loads(s)
    return {"colour": np.asarray(d["colour"]), "texture": np.asarray(d["texture"]),
            "shape": np.asarray(d["shape"]), "hash": np.asarray(d["hash"], dtype=np.uint8),
            "geom": np.asarray(d.get("geom", [0.0, 0.0])),
            "dominant": d.get("dominant", "")}
