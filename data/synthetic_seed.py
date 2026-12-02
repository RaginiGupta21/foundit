"""Synthetic benchmark generator for FoundIt.

WHY: you need labelled (lost, found) pairs to develop and test the matcher before real pilot data
exists. This script fabricates objects, renders two *different* photos of each (random rotation,
scale, background, lighting, blur, noise) and writes two *independent* descriptions (synonyms,
typos, dropped details - the finder deliberately omits the secret detail).

HONESTY NOTE: results on this data are a smoke test, NOT evidence of real-world accuracy.
Real photos are harder. Replace data/ground_truth/ with your own collected pairs (same CSV
format - see docs/DATASET_GUIDE.md) before quoting any numbers in a report.

Run:  python -m data.synthetic_seed --out data/ground_truth/synthetic
"""
import argparse
import csv
import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

COLORS = {
    "black": (28, 28, 32), "white": (236, 236, 232), "blue": (40, 80, 170), "red": (190, 35, 40),
    "green": (40, 130, 70), "grey": (125, 125, 130), "brown": (110, 70, 40), "pink": (230, 120, 170),
    "yellow": (235, 200, 50), "purple": (110, 60, 150), "orange": (235, 130, 35),
    "silver": (190, 192, 198), "gold": (205, 170, 70),
}
COLOR_SYNONYMS = {"blue": ["navy", "dark blue"], "red": ["maroon", "crimson"], "grey": ["gray", "silver"],
                  "black": ["dark", "jet black"], "gold": ["golden"], "purple": ["violet"],
                  "white": ["off-white", "cream"], "brown": ["tan", "chocolate"]}
ACCENTS = [(230, 60, 60), (250, 200, 30), (60, 180, 90), (60, 120, 230), (240, 240, 240), (250, 140, 40), (160, 70, 200)]

CATS = {
    "Phone": dict(nouns=[["phone", "mobile", "smartphone"]], brands=["Samsung", "iPhone", "OnePlus", "Redmi", "Realme", "Vivo", "Oppo"],
                  colors=["black", "white", "blue", "red", "green", "gold", "silver"],
                  features=[("cracked screen", "screen is broken"), ("transparent back cover", "clear case"),
                            ("flower print case", "floral cover"), ("pop socket on the back", "popsocket"),
                            ("no case", "bare phone"), ("dual camera", "two cameras"), ("sticker on the back", "stickers at back")]),
    "Wallet": dict(nouns=[["wallet", "purse"], ["card holder"]], brands=["Wildcraft", "Fastrack", "Hidesign", "Puma", "Tommy"],
                   colors=["black", "brown", "blue", "red", "grey"],
                   features=[("has a college ID inside", "ID card inside"), ("zip pocket", "zipper compartment"), ("chain attached", "metal chain"),
                             ("some cash inside", "money inside"), ("metal logo", "logo plate")]),
    "Keys": dict(nouns=[["keys", "key bunch", "keychain"]], brands=[""], colors=["silver", "gold", "black", "red", "blue"],
                 features=[("red tag", "red keychain tag"), ("bike key", "motorcycle key"), ("three keys on a ring", "3 keys"),
                           ("Mickey keychain", "cartoon keychain"), ("room key number 214", "hostel room key"), ("rubber cap", "black rubber head")]),
    "Bag": dict(nouns=[["backpack", "bag", "rucksack"]], brands=["Wildcraft", "Skybags", "American Tourister", "Puma", "Nike", "Adidas"],
                colors=["black", "blue", "grey", "red", "green"],
                features=[("broken zip", "zipper is damaged"), ("laptop sleeve inside", "has laptop compartment"), ("two side pockets", "side pockets"),
                          ("keychain hanging", "key ring on the zip"), ("name tag", "tag with a name"), ("torn strap", "strap is ripped")]),
    "Bottle": dict(nouns=[["water bottle", "bottle", "flask"]], brands=["Milton", "Cello", "Tupperware", "Borosil", "Nalgene"],
                   colors=["blue", "silver", "black", "green", "pink", "red"],
                   features=[("dented on one side", "has a dent"), ("stickers on it", "covered in stickers"), ("steel", "stainless steel"),
                             ("straw lid", "sipper cap"), ("carry handle", "handle on the cap")]),
    "Earphones": dict(nouns=[["earphones", "earbuds"], ["headphones"]], brands=["boAt", "Sony", "JBL", "Apple", "Noise", "Realme"],
                      colors=["black", "white", "blue", "red"],
                      features=[("wired", "has a wire"), ("charging case", "comes in a case"), ("one side missing", "only one earbud"),
                                ("bluetooth", "wireless"), ("neckband", "band around the neck")]),
    "Clothing": dict(nouns=[["jacket"], ["hoodie", "sweatshirt"], ["scarf"]], brands=["Nike", "Adidas", "H&M", "Zara", "Levi's", "Puma"],
                     colors=["black", "blue", "grey", "red", "green", "brown", "white"],
                     features=[("college logo", "has the college crest"), ("zip front", "full zip"), ("hood", "with a hood"),
                               ("small stain on the sleeve", "stain on sleeve"), ("size L", "large size")]),
    "Books/Stationery": dict(nouns=[["notebook"], ["textbook"], ["calculator"], ["pencil case"]], brands=["Casio", "Classmate", "Camlin", "Parker", ""],
                             colors=["blue", "red", "green", "black", "yellow"],
                             features=[("name written inside", "has a name on the first page"), ("sticky notes inside", "post-its sticking out"),
                                       ("spiral binding", "spiral bound"), ("highlighted pages", "yellow highlights"), ("hard cover", "hardcover")]),
    "ID/Documents": dict(nouns=[["ID card", "student ID"], ["library card"], ["document folder"]], brands=[""], colors=["white", "blue", "green", "yellow"],
                         features=[("on a blue lanyard", "with lanyard"), ("plastic sleeve", "in a plastic cover"), ("photo ID", "has a photo"),
                                   ("laminated", "lamination")]),
    "Other": dict(nouns=[["umbrella"], ["charger"], ["pendrive"], ["watch"], ["glasses"]], brands=["Sandisk", "Casio", "Titan", "Ray-Ban", ""],
                  colors=["black", "blue", "red", "silver", "green", "grey"],
                  features=[("scratched", "has scratches"), ("with case", "in a case"), ("small sticker", "tiny sticker on it"),
                            ("black strap", "dark band"), ("almost new", "looks new")]),
}


# --------------------------------------------------------------------------- drawing
def _dark(c, f=0.55):
    return tuple(int(v * f) for v in c)


def _mark(d, box, acc, style):
    x0, y0, x1, y1 = box
    if style == 0:
        d.rectangle((x0, y0, x1, y0 + (y1 - y0) // 4), fill=acc)
    elif style == 1:
        r = max(5, (y1 - y0) // 6)
        d.ellipse((x1 - 2 * r - 4, y0 + 4, x1 - 4, y0 + 4 + 2 * r), fill=acc)
    else:
        d.polygon([(x0, y1), (x0 + (x1 - x0) // 3, y1), (x0, y1 - (y1 - y0) // 3)], fill=acc)


def _draw_object(cat, noun, rgb, acc, style):
    im = Image.new("RGBA", (220, 220), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    dk = _dark(rgb)
    if cat == "Phone":
        d.rounded_rectangle((70, 15, 150, 205), 14, fill=rgb)
        d.rounded_rectangle((77, 30, 143, 185), 6, fill=(15, 15, 22))
        d.ellipse((120, 18, 136, 30), fill=dk)
        _mark(d, (70, 188, 150, 204), acc, style)
    elif cat == "Wallet":
        d.rounded_rectangle((25, 60, 195, 165), 12, fill=rgb)
        d.line((25, 105, 195, 105), fill=dk, width=4)
        d.ellipse((100, 98, 120, 118), fill=dk)
        _mark(d, (150, 60, 195, 165), acc, style)
    elif cat == "Keys":
        d.ellipse((80, 15, 140, 75), outline=(150, 150, 155), width=7)
        for k, x in enumerate((92, 112, 128)):
            d.rectangle((x, 70, x + 9, 150 + 10 * k), fill=(190, 192, 198) if k else (205, 170, 70))
            d.rectangle((x + 9, 125 + 10 * k, x + 18, 135 + 10 * k), fill=(160, 160, 165))
        d.rounded_rectangle((85, 160, 135, 205), 8, fill=rgb)
        _mark(d, (85, 160, 135, 205), acc, style)
    elif cat == "Bag":
        d.arc((80, 12, 140, 70), 180, 360, fill=dk, width=8)
        d.rounded_rectangle((45, 45, 175, 205), 22, fill=rgb)
        d.rounded_rectangle((65, 125, 155, 190), 10, fill=dk)
        _mark(d, (65, 125, 155, 190), acc, style)
    elif cat == "Bottle":
        d.rectangle((95, 8, 125, 38), fill=dk)
        d.rounded_rectangle((78, 35, 142, 208), 16, fill=rgb)
        _mark(d, (78, 90, 142, 150), acc, style)
    elif cat == "Earphones":
        d.arc((55, 30, 165, 190), 0, 180, fill=rgb, width=5)
        d.ellipse((38, 150, 78, 195), fill=rgb)
        d.ellipse((142, 150, 182, 195), fill=rgb)
        d.rounded_rectangle((80, 20, 140, 60), 8, fill=dk)
        _mark(d, (80, 20, 140, 60), acc, style)
    elif cat == "Clothing":
        d.polygon([(70, 40), (150, 40), (200, 90), (178, 130), (160, 105), (160, 205), (60, 205), (60, 105), (42, 130), (20, 90)], fill=rgb)
        d.line((110, 40, 110, 205), fill=dk, width=4)
        _mark(d, (62, 150, 158, 205), acc, style)
    elif cat == "Books/Stationery":
        d.rectangle((50, 22, 172, 200), fill=rgb)
        d.rectangle((50, 22, 66, 200), fill=dk)
        d.rectangle((82, 60, 156, 112), fill=(235, 235, 230))
        _mark(d, (82, 60, 156, 112), acc, style)
    elif cat == "ID/Documents":
        d.polygon([(95, 0), (125, 0), (118, 60), (102, 60)], fill=acc)
        d.rounded_rectangle((30, 60, 190, 170), 8, fill=(240, 240, 238))
        d.rectangle((30, 60, 190, 85), fill=rgb)
        d.rectangle((42, 98, 82, 152), fill=(150, 150, 160))
        _mark(d, (95, 98, 178, 152), acc, style)
    else:
        if noun == "umbrella":
            d.pieslice((15, 20, 205, 150), 180, 360, fill=rgb)
            d.line((110, 85, 110, 200), fill=dk, width=6)
            d.arc((110, 180, 140, 210), 0, 180, fill=dk, width=6)
            _mark(d, (50, 55, 170, 85), acc, style)
        else:
            d.rounded_rectangle((55, 45, 165, 150), 14, fill=rgb)
            d.rectangle((90, 20, 130, 45), fill=dk)
            d.arc((20, 120, 200, 215), 20, 160, fill=dk, width=5)
            _mark(d, (55, 45, 165, 150), acc, style)
    return im


def _background(rng, size):
    kind = rng.integers(0, 3)
    base = rng.integers(60, 235, 3)
    arr = np.zeros((size, size, 3), dtype=np.float32) + base
    if kind == 1:                                   # gradient
        arr += np.linspace(-45, 45, size)[None, :, None] * rng.choice([-1, 1])
    elif kind == 2:                                 # noisy texture (table / floor)
        arr += rng.normal(0, 14, (size, size, 1))
        arr += (np.sin(np.arange(size) / rng.uniform(3, 9))[None, :, None] * 10)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def render_photo(cat, noun, color_name, acc_idx, style, rng, size=256, aspect=1.0):
    obj = _draw_object(cat, noun, COLORS[color_name], ACCENTS[acc_idx], style)
    a = aspect * rng.uniform(0.96, 1.04)
    obj = obj.resize((max(8, int(obj.width * a)), obj.height), Image.BICUBIC)       # proportions differ per object
    obj = obj.rotate(rng.uniform(-35, 35), expand=True, resample=Image.BICUBIC)
    scale = rng.uniform(0.7, 1.0) * size * 0.8 / max(obj.size)
    obj = obj.resize((max(8, int(obj.width * scale)), max(8, int(obj.height * scale))), Image.BICUBIC)
    bg = _background(rng, size).convert("RGBA")
    ox = (size - obj.width) // 2 + int(rng.integers(-20, 21))
    oy = (size - obj.height) // 2 + int(rng.integers(-20, 21))
    bg.alpha_composite(obj, (max(0, ox), max(0, oy)))
    img = bg.convert("RGB")
    img = ImageEnhance.Brightness(img).enhance(rng.uniform(0.75, 1.25))
    img = ImageEnhance.Contrast(img).enhance(rng.uniform(0.8, 1.2))
    if rng.random() < 0.5:
        img = img.filter(ImageFilter.GaussianBlur(rng.uniform(0.3, 1.6)))
    arr = np.asarray(img, dtype=np.float32) + rng.normal(0, 4, (size, size, 3))
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


# --------------------------------------------------------------------------- text
def _typo(text, rng):
    words = text.split()
    cand = [i for i, w in enumerate(words) if len(w) > 4 and w.isalpha()]
    if not cand:
        return text
    i = int(rng.choice(cand))
    w = words[i]
    k = int(rng.integers(1, len(w) - 1))
    words[i] = w[:k] + w[k + 1] + w[k] + w[k + 2:]
    return " ".join(words)


def _color_word(color, rng, p_syn=0.3):
    if color in COLOR_SYNONYMS and rng.random() < p_syn:
        return str(rng.choice(COLOR_SYNONYMS[color]))
    return color


def _title_desc(obj, kind, rng):
    noun = str(rng.choice(obj["noun_group"]))
    color = _color_word(obj["color"], rng)
    brand = obj["brand"] if obj["brand"] and rng.random() < (0.85 if kind == "lost" else 0.65) else ""
    name = " ".join(x for x in (color, brand, noun) if x)
    feats = obj["features"]
    parts = []
    for ph in feats:
        keep = rng.random() < (0.9 if kind == "lost" else 0.45)    # finders hide the secret detail
        if keep:
            parts.append(ph[int(rng.integers(0, 2))])
    if kind == "lost":
        opener = str(rng.choice(["Lost my {n}.", "I lost my {n} yesterday.", "Missing {n}.", "Cannot find my {n}."]))
        closer = str(rng.choice(["Please contact me if found.", "Very important to me.", "", "Reward for return."]))
    else:
        opener = str(rng.choice(["Found a {n}.", "Picked up a {n} lying around.", "Someone left a {n}.", "Found this {n}."]))
        closer = str(rng.choice(["Kept with me.", "", "Can hand it over.", "Waiting for the owner."]))
    desc = " ".join(x for x in (opener.format(n=name), (". ".join(parts) + ".") if parts else "", closer) if x)
    if rng.random() < 0.2:
        desc = _typo(desc, rng)
    return name[0].upper() + name[1:], desc, noun, color, brand


# --------------------------------------------------------------------------- dataset
def _random_object(rng, cat=None, color=None):
    cat = cat or str(rng.choice(list(CATS)))
    spec = CATS[cat]
    nouns = spec["nouns"]
    nf = int(rng.integers(1, 3))
    feats = [spec["features"][i] for i in rng.choice(len(spec["features"]), nf, replace=False)]
    group = nouns[int(rng.integers(0, len(nouns)))]
    return {"category": cat, "noun": group[0], "noun_group": group, "aspect": float(rng.uniform(0.78, 1.28)), "brand": str(rng.choice(spec["brands"])),
            "color": color or str(rng.choice(spec["colors"])), "features": feats,
            "acc": int(rng.integers(0, len(ACCENTS))), "style": int(rng.integers(0, 3))}


def generate_dataset(out_dir, n_matched=120, n_lost_only=30, n_found_only=60, seed=42,
                     zones_csv="data/campus_zones.csv", lost_photo_p=0.5, found_photo_p=0.9):
    rng = np.random.default_rng(seed)
    out = Path(out_dir)
    (out / "images").mkdir(parents=True, exist_ok=True)
    zones = list(csv.DictReader(open(zones_csv, newline="", encoding="utf-8")))
    xy = np.array([[float(z["x"]), float(z["y"])] for z in zones])
    zid = [int(z["id"]) for z in zones]
    near = {i: [j for j in np.argsort(np.hypot(*(xy - xy[i]).T)) if j != i][:3] for i in range(len(zones))}
    base = date(2026, 3, 1)

    pop = np.array([1.0, .6, 2.0, 1.5, 1.5, 1.2, .8, .6, 2.0, 1.5, 1.5, 1.2, 1.2, 1.0, .8, .6, .8, .8, .3, .6])[:len(zones)]
    pop = pop / pop.sum()                       # busy places (library, canteen, hostels) get more reports

    def pick_zone_pair():
        i = int(rng.choice(len(zones), p=pop))
        r = rng.random()
        j = i if r < 0.5 else int(rng.choice(near[i])) if r < 0.85 else int(rng.choice(len(zones), p=pop))
        return i, j

    objects = [(_random_object(rng), "matched") for _ in range(n_matched)]
    objects += [(_random_object(rng), "lost_only") for _ in range(n_lost_only)]
    objects += [(_random_object(rng), "found_only") for _ in range(n_found_only)]
    # hard negatives: same category + colour as a matched object, different brand/details
    for k in range(int(n_matched * 0.4)):
        src = objects[int(rng.integers(0, n_matched))][0]
        hard = _random_object(rng, src["category"], src["color"])
        objects.append((hard, "hard_found"))

    rows, counter = [], {"lost": 0, "found": 0}

    def add(kind, obj, oid, day, zi, photo):
        counter[kind] += 1
        iid = counter[kind] if kind == "lost" else 1000 + counter[kind]
        title, desc, noun, color, brand = _title_desc(obj, kind, rng)
        path = ""
        if photo:
            fn = f"images/{kind}_{iid}.jpg"
            render_photo(obj["category"], obj["noun"], obj["color"], obj["acc"], obj["style"], rng, aspect=obj["aspect"]).save(out / fn, quality=85)
            path = fn
        rows.append({"item_id": iid, "object_id": oid, "kind": kind, "title": title, "description": desc,
                     "category": obj["category"], "color": color, "brand": brand, "zone_id": zid[zi],
                     "event_date": (base + timedelta(days=int(day))).isoformat(), "image_path": path})

    for n, (obj, role) in enumerate(objects):
        oid = f"O{n:04d}" if role == "matched" else ""
        day = int(rng.integers(0, 30))      # dense: ~12 reports/day, so date+place alone cannot solve it
        zl, zf = pick_zone_pair()
        gap = int(rng.choice([0, 1, 2, 3, 5, 9, 14], p=[0.45, 0.25, 0.1, 0.08, 0.06, 0.04, 0.02]))
        if role == "matched":
            add("lost", obj, oid, day, zl, rng.random() < lost_photo_p)
            add("found", obj, oid, day + gap, zf, rng.random() < found_photo_p)
        elif role == "lost_only":
            add("lost", obj, "", day, zl, rng.random() < lost_photo_p)
        elif role == "found_only":
            add("found", obj, "", day, zl, rng.random() < found_photo_p)
        else:   # hard negative placed near/at a matched object's zone-and-time (competes in ranking)
            tgt = rows[int(rng.integers(0, max(1, len(rows))))]
            zi = zid.index(int(tgt["zone_id"]))
            day2 = (date.fromisoformat(tgt["event_date"]) - base).days + int(rng.integers(0, 3))
            add("found", obj, "", day2, zi, rng.random() < found_photo_p)

    with open(out / "items.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/ground_truth/synthetic")
    ap.add_argument("--matched", type=int, default=120)
    ap.add_argument("--lost-only", type=int, default=30)
    ap.add_argument("--found-only", type=int, default=60)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    r = generate_dataset(a.out, a.matched, a.lost_only, a.found_only, a.seed)
    print(f"wrote {len(r)} items to {a.out}")
