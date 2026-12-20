"""Compose review images, compare sheets and silhouette metrics.

System Python (needs Pillow + numpy). Composites raw RGBA renders from
build/render_views.py over warm paper, then builds a REF | RENDER |
OVERLAY sheet for each view that has a Gray's plate, and measures the
silhouette IoU, aspect ratio and width profile after bounding-box
alignment (the same gate metric the image-to-3D skill uses).

Run:
  python3 build/compose_review.py --raw out/review/raw \
      --blockout-raw out/review/blockout_raw \
      --plates reference/plates --out out/review
"""
import os
import json
import argparse
from collections import deque

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

_RES = getattr(Image, "Resampling", Image)
LANCZOS = _RES.LANCZOS
NEAREST = _RES.NEAREST

PAPER = (246, 243, 236)
INK = (32, 34, 38)
ACCENT = (36, 126, 170)
LABEL_BG = (38, 40, 44)

# plate crop boxes as fractions (x0, y0, x1, y1) to exclude plate margins and
# lettering where possible; the mask step removes remaining disconnected labels.
PLATES = {
    "skull_anterior": ("Gray190_skull_anterior.png", (0.050, 0.004, 0.700, 0.998), 0.15),
    "skull_lateral": ("Gray188_skull_lateral.png", (0.015, 0.002, 0.992, 0.997), 0.15),
    "thorax_anterior": ("Gray112_thorax_anterior.png", (0.020, 0.035, 0.988, 0.992), 0.06),
    "thorax_posterior": ("Gray113_thorax_posterior.png", (0.025, 0.020, 0.975, 0.992), 0.06),
    "thorax_lateral": ("Gray114_thorax_lateral.png", (0.060, 0.035, 0.930, 0.985), 0.06),
    "pelvis": ("Gray241_pelvis.png", (0.008, 0.008, 0.992, 0.992), 0.10),
    "hip_bone": ("Gray235_hip_bone.png", (0.060, 0.020, 0.845, 0.990), 0.30),
    "spine_lateral": ("Gray111_vertebral_column_lateral.png", (0.14, 0.006, 0.995, 0.996), 0.10),
    "hand_right": ("Gray220_hand_volar.png", (0.050, 0.030, 0.870, 0.995), 0.20),
    "foot_right": ("Gray268_foot_dorsal.png", (0.055, 0.020, 0.930, 0.990), 0.20),
    "femur_right": ("Gray244_femur_anterior.png", (0.055, 0.010, 0.945, 0.992), 0.55),
    "leg_right": ("Gray258_leg_anterior.png", (0.045, 0.012, 0.955, 0.992), 0.15),
    "forearm_left": ("Gray213_forearm_anterior.png", (0.060, 0.010, 0.940, 0.990), 0.15),
    "humerus_left": ("Gray207_humerus_anterior.png", (0.100, 0.010, 0.900, 0.992), 0.50),
    "scapula_left": ("Gray203_scapula_posterior.png", (0.030, 0.010, 0.940, 0.990), 0.35),
    "sacrum": ("Gray96_sacrum_dorsal.png", (0.040, 0.030, 0.960, 0.985), 0.20),
}

BLOCKOUT_SHEETS = ("skull_anterior", "skull_lateral", "thorax_anterior",
                   "thorax_posterior", "thorax_lateral", "pelvis")


# ---------------------------------------------------------------------------
# image helpers
# ---------------------------------------------------------------------------

def load_font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def comp_on_paper(rgba, paper=PAPER):
    bg = Image.new("RGBA", rgba.size, (*paper, 255))
    return Image.alpha_composite(bg, rgba).convert("RGB")


def mask_bbox(mask):
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def crop_pad(img, mask, pad_frac=0.035):
    b = mask_bbox(mask)
    if b is None:
        return img, mask
    w, h = b[2] - b[0], b[3] - b[1]
    p = int(max(w, h) * pad_frac)
    x0 = max(0, b[0] - p)
    y0 = max(0, b[1] - p)
    x1 = min(img.width, b[2] + p)
    y1 = min(img.height, b[3] + p)
    return img.crop((x0, y0, x1, y1)), mask[y0:y1, x0:x1]


def fit_height(img, height):
    s = height / img.height
    return img.resize((max(1, int(round(img.width * s))), height), LANCZOS)


def fit_height_mask(mask, height):
    mh, mw = mask.shape
    w = max(1, int(round(mw * height / mh)))
    im = Image.fromarray((mask.astype(np.uint8) * 255)).resize((w, height), NEAREST)
    return np.asarray(im) > 127


# ---------------------------------------------------------------------------
# plate silhouette extraction
# ---------------------------------------------------------------------------

def components(mask):
    h, w = mask.shape
    seen = np.zeros((h, w), dtype=bool)
    comps = []
    for sy in range(h):
        row = np.where(mask[sy] & ~seen[sy])[0]
        for sx in row:
            if seen[sy, sx]:
                continue
            q = deque([(sy, sx)])
            seen[sy, sx] = True
            pix = []
            while q:
                y, x = q.popleft()
                pix.append((y, x))
                for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                    if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        q.append((ny, nx))
            comps.append(pix)
    return comps


def plate_mask_and_image(plate_img, crop, keep_frac=0.10):
    W, H = plate_img.size
    x0, y0, x1, y1 = crop
    box = (int(x0 * W), int(y0 * H), int(x1 * W), int(y1 * H))
    img = plate_img.crop(box).convert("RGB")
    # work at a convenient height
    if img.height > 760:
        s = 760 / img.height
        img = img.resize((max(1, int(img.width * s)), 760), LANCZOS)
    arr = np.asarray(img).astype(np.int16)
    R_, G_, B_ = arr[..., 0], arr[..., 1], arr[..., 2]
    gray = R_ * 0.299 + G_ * 0.587 + B_ * 0.114
    sat = arr.max(axis=2) - arr.min(axis=2)
    # red/pink ink in Gray's plates is editorial annotation (ligaments, labels)
    red_annot = (R_ > 105) & ((R_ - G_) > 32) & ((R_ - B_) > 32)
    ink = (((gray < 238) | (sat > 26)) & ~red_annot).astype(np.uint8) * 255
    # close hairline gaps in the engraved outline
    im_ink = Image.fromarray(ink)
    im_ink = im_ink.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    fg = np.asarray(im_ink) > 127
    # fill holes: flood the background from a one-pixel pad
    h, w = fg.shape
    pad = np.zeros((h + 2, w + 2), dtype=bool)
    pad[1:-1, 1:-1] = fg
    bg_seen = np.zeros_like(pad)
    q = deque([(0, 0)])
    bg_seen[0, 0] = True
    while q:
        y, x = q.popleft()
        if y > 0 and not pad[y - 1, x] and not bg_seen[y - 1, x]:
            bg_seen[y - 1, x] = True; q.append((y - 1, x))
        if y < h + 1 and not pad[y + 1, x] and not bg_seen[y + 1, x]:
            bg_seen[y + 1, x] = True; q.append((y + 1, x))
        if x > 0 and not pad[y, x - 1] and not bg_seen[y, x - 1]:
            bg_seen[y, x - 1] = True; q.append((y, x - 1))
        if x < w + 1 and not pad[y, x + 1] and not bg_seen[y, x + 1]:
            bg_seen[y, x + 1] = True; q.append((y, x + 1))
    sil = ~bg_seen[1:-1, 1:-1]
    # remove disconnected lettering / specks, keep the substantial bone parts
    comps = components(sil)
    if comps:
        areas = sorted((len(c) for c in comps), reverse=True)
        biggest = areas[0]
        keep_min = max(40, int(biggest * keep_frac))
        out = np.zeros_like(sil)
        for c in comps:
            if len(c) >= keep_min:
                for (y, x) in c:
                    out[y, x] = True
        sil = out
    # opening removes thin leader lines and label strokes still attached to bone
    sil_im = Image.fromarray(sil.astype(np.uint8) * 255)
    sil_im = sil_im.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))
    sil = np.asarray(sil_im) > 127
    comps = components(sil)
    if comps:
        areas = sorted((len(c) for c in comps), reverse=True)
        biggest = areas[0]
        keep_min = max(40, int(biggest * max(0.05, keep_frac * 0.6)))
        out = np.zeros_like(sil)
        for c in comps:
            if len(c) >= keep_min:
                for (y, x) in c:
                    out[y, x] = True
        sil = out
    return img, sil


def render_mask_and_image(raw_rgba):
    arr = np.asarray(raw_rgba)
    alpha = arr[..., 3]
    mask = alpha > 16
    return raw_rgba, mask


# ---------------------------------------------------------------------------
# metrics
# ---------------------------------------------------------------------------

def measure(ref_mask, ren_mask, bands=10, height=256):
    # align silhouettes by their tight bounding boxes (as the skill's
    # compose_review.py does); never measure the letterbox frame.
    rb = mask_bbox(ref_mask)
    nb = mask_bbox(ren_mask)
    if rb is None or nb is None:
        return {"iou": 0.0, "aspect_ref": 0.0, "aspect_render": 0.0, "aspect_diff": 0.0,
                "band_widths_ref": [0] * bands, "band_widths_render": [0] * bands,
                "band_width_diff": [0] * bands}
    rm = ref_mask[rb[1]:rb[3], rb[0]:rb[2]]
    nm = ren_mask[nb[1]:nb[3], nb[0]:nb[2]]
    r = fit_height_mask(rm, height)
    n = fit_height_mask(nm, height)
    W = max(r.shape[1], n.shape[1])
    rc = np.zeros((height, W), dtype=bool)
    nc = np.zeros((height, W), dtype=bool)
    rx = (W - r.shape[1]) // 2
    nx = (W - n.shape[1]) // 2
    rc[:, rx:rx + r.shape[1]] = r
    nc[:, nx:nx + n.shape[1]] = n
    inter = int((rc & nc).sum())
    union = int((rc | nc).sum())
    iou = round(inter / union, 4) if union else 0.0

    def profile(mask):
        widths = []
        for i in range(bands):
            y = int((i + 0.5) * height / bands)
            xs = np.where(mask[y])[0]
            widths.append(round(float(xs.max() - xs.min() + 1) / height, 4) if len(xs) else 0.0)
        return widths

    rp, npf = profile(rc), profile(nc)
    ref_aspect = round(rm.shape[1] / rm.shape[0], 4)
    ren_aspect = round(nm.shape[1] / nm.shape[0], 4)
    return {
        "iou": iou,
        "aspect_ref": ref_aspect,
        "aspect_render": ren_aspect,
        "aspect_diff": round(ren_aspect - ref_aspect, 4),
        "band_widths_ref": rp,
        "band_widths_render": npf,
        "band_width_diff": [round(b - a, 4) for a, b in zip(rp, npf)],
    }


# ---------------------------------------------------------------------------
# sheet building
# ---------------------------------------------------------------------------

def compose_sheet(ref_img, ref_mask, ren_rgba, ren_mask, title, out_path, H=700):
    # crop to padded silhouettes
    ref_c, rm_c = crop_pad(ref_img, ref_mask)
    ren_c, nm_c = crop_pad(ren_rgba, ren_mask)
    rn_rgb = comp_on_paper(ren_c)

    ref_p = fit_height(ref_c, H)
    ren_p = fit_height(rn_rgb, H)

    # overlay: grayscale plate + translucent silhouette of render
    ref_g = Image.eval(ref_p.convert("L"), lambda v: int(255 - (255 - v) * 0.95)).convert("RGBA")
    nm_h = fit_height_mask(nm_c, H)
    ow = max(ref_g.width, nm_h.shape[1]) + 24
    oh = H
    overlay = Image.new("RGBA", (ow, oh), (*PAPER, 255))
    gx = (ow - ref_g.width) // 2
    overlay.alpha_composite(ref_g, (gx, 0))
    sil_rgba = Image.new("RGBA", (ow, oh), (0, 0, 0, 0))
    arr = np.zeros((oh, ow, 4), dtype=np.uint8)
    ox = (ow - nm_h.shape[1]) // 2
    sub = arr[:, ox:ox + nm_h.shape[1]]
    sub[nm_h] = (*ACCENT, 110)
    sil_rgba = Image.fromarray(arr, "RGBA")
    overlay = Image.alpha_composite(overlay, sil_rgba).convert("RGB")

    metrics = measure(ref_mask, ren_mask)
    gap, top_h, label_h = 18, 56, 30
    panels = [(ref_p, "REFERENCE PLATE"), (ren_p, "3D RENDER"), (overlay, "OVERLAY  render silhouette in blue")]
    widths = [p[0].width for p in panels]
    W = sum(widths) + gap * (len(panels) + 1)
    Hsheet = top_h + label_h + H + gap
    sheet = Image.new("RGB", (W, Hsheet), LABEL_BG)
    d = ImageDraw.Draw(sheet)
    f_title = load_font(25)
    f_label = load_font(17)
    f_small = load_font(16)
    d.text((gap, 12), title, fill=(245, 245, 245), font=f_title)
    stat = "silhouette IoU %.3f   aspect render/ref %.2f / %.2f (%+.2f)   height bands diff max %.2f" % (
        metrics["iou"], metrics["aspect_render"], metrics["aspect_ref"],
        metrics["aspect_diff"], max(abs(x) for x in metrics["band_width_diff"]))
    d.text((gap + 2, 38), stat, fill=(190, 205, 215), font=f_small)
    x = gap
    for (im, label), width in zip(panels, widths):
        d.text((x, top_h - 6), label, fill=(225, 228, 232), font=f_label)
        sheet.paste(im, (x, top_h + label_h))
        x += width + gap
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    sheet.save(out_path)
    return metrics, sheet.size


def make_contact_sheet(raw_dir, names, out_path, cell_w=500, cell_h=760):
    imgs = []
    for name in names:
        p = os.path.join(raw_dir, name + ".png")
        if os.path.exists(p):
            imgs.append(comp_on_paper(Image.open(p).convert("RGBA")))
    if not imgs:
        return
    cols = 2
    rows = (len(imgs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), LABEL_BG)
    d = ImageDraw.Draw(sheet)
    f = load_font(18)
    for i, (im, name) in enumerate(zip(imgs, names)):
        r, c = divmod(i, cols)
        th = cell_h - 34
        tw = cell_w - 16
        s = min(tw / im.width, th / im.height)
        res = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), LANCZOS)
        x = c * cell_w + (cell_w - res.width) // 2
        y = r * cell_h + 28 + (th - res.height) // 2
        sheet.paste(res, (x, y))
        d.text((c * cell_w + 12, r * cell_h + 6), name.replace("_", " "), fill=(235, 235, 235), font=f)
    sheet.save(out_path)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def process(raw_dir, plates_dir, sheet_dir, out_dir, names_subset=None, titles=None, write_plain=True):
    os.makedirs(sheet_dir, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)
    if not os.path.isdir(raw_dir):
        print("missing raw dir", raw_dir)
        return {}
    raw_files = sorted(f for f in os.listdir(raw_dir) if f.endswith(".png"))
    # composite every raw render on paper
    if write_plain:
        for fn in raw_files:
            view = fn[:-4]
            raw = Image.open(os.path.join(raw_dir, fn)).convert("RGBA")
            comp_on_paper(raw).save(os.path.join(out_dir, view + ".png"))
    results = {}
    for view, (plate_name, crop, keep_frac) in PLATES.items():
        if names_subset is not None and view not in names_subset:
            continue
        raw_path = os.path.join(raw_dir, view + ".png")
        plate_path = os.path.join(plates_dir, plate_name)
        if not os.path.exists(raw_path) or not os.path.exists(plate_path):
            continue
        plate = Image.open(plate_path).convert("RGB")
        ref_img, ref_mask = plate_mask_and_image(plate, crop, keep_frac=keep_frac)
        raw = Image.open(raw_path).convert("RGBA")
        ren_img, ren_mask = render_mask_and_image(raw)
        title = (titles or {}).get(view, view.replace("_", " ").title()) + "  vs  " + plate_name
        out_path = os.path.join(sheet_dir, "compare_%s.png" % view)
        metrics, size = compose_sheet(ref_img, ref_mask, ren_img, ren_mask, title, out_path)
        results[view] = metrics
        print("SHEET %-18s IoU %.3f  aspect %+.3f  max band diff %.3f" % (
            view, metrics["iou"], metrics["aspect_diff"],
            max(abs(x) for x in metrics["band_width_diff"])))
    with open(os.path.join(sheet_dir, "metrics.json"), "w") as f:
        json.dump(results, f, indent=2)
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="out/review/raw")
    ap.add_argument("--blockout-raw", default="out/review/blockout_raw")
    ap.add_argument("--plates", default="reference/plates")
    ap.add_argument("--out", default="out/review")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    final = process(args.raw, args.plates, os.path.join(args.out, "sheets"), args.out)
    block = process(args.blockout_raw, args.plates, os.path.join(args.out, "blockout_sheets"),
                    args.out, names_subset=BLOCKOUT_SHEETS, write_plain=False)
    # contact sheets for convenient review
    make_contact_sheet(args.raw, ["anterior", "posterior", "lateral", "threequarter"],
                       os.path.join(args.out, "overview.png"), cell_w=520, cell_h=800)
    make_contact_sheet(args.raw, ["skull_anterior", "skull_lateral", "thorax_anterior",
                                  "thorax_posterior", "thorax_lateral", "pelvis",
                                  "spine_lateral", "hand_right", "foot_right", "femur_right",
                                  "leg_right", "forearm_left", "humerus_left", "scapula_left",
                                  "sacrum"],
                       os.path.join(args.out, "closeups.png"), cell_w=460, cell_h=620)
    print("compose done. final sheets:", len(final), "blockout sheets:", len(block))


if __name__ == "__main__":
    main()
