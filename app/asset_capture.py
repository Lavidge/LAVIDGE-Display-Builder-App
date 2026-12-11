#!/usr/bin/env python3
"""Asset capture for the Display Ad Builder's `done-designing` request.

The Figma side is figma/export-assets.js (read-only). The flow, per concept page:
  1. Run export-assets.js with SHOTS = []  -> save the result as <job>/assets/list-<page>.json
  2. python3 asset_capture.py plan <job>   -> prints batches of up to 5 layer ids still to capture
  3. For each batch, run export-assets.js with SHOTS = batch. The PNGs land in the tool-results folder
     in the order of the result's `shots` (a large layer comes as several strips, `strips` in its entry).
     Ids it didn't reach are in the result's `left`: run them next. Then:
     python3 asset_capture.py collect <job> '<result.shots json>' <png1> <png2> ...
  4. python3 asset_capture.py summary <job> -> prints the `assets` object for the job document.

Photos become JPG (quality 85) named after their layer, e.g. assets/opt1_970x250_photo.jpg; other image
layers stay PNG. A layer whose source image gives under 2 pixels per layer pixel is flagged "low".
"""
import json, os, sys, glob
from PIL import Image


def layers(job):
    out = []
    for f in sorted(glob.glob(os.path.join(job, "assets", "list-*.json"))):
        d = json.load(open(f))
        for l in d.get("layers", []):
            l["page"] = d.get("page")
            out.append(l)
    return out


def manifest_path(job):
    return os.path.join(job, "assets", "manifest.json")


def manifest(job):
    p = manifest_path(job)
    return json.load(open(p)) if os.path.exists(p) else {}


def fname(l):
    base = "".join(c if c.isalnum() or c in "-_" else "_" for c in l["name"]) or l["id"].replace(":", "-")
    if l["role"] != "photo":
        base = f'{(l.get("page") or "page").replace(" ", "").lower()}_{l["frame"]}_{base}'
    return base + (".jpg" if l["role"] == "photo" else ".png")


def plan(job):
    done = manifest(job)
    todo = [l["id"] for l in layers(job) if l["id"] not in done]
    batches = [todo[i:i + 5] for i in range(0, len(todo), 5)]
    print(json.dumps({"left": len(todo), "batches": batches}))


def collect(job, shots_json, pngs):
    shots = [s for s in json.loads(shots_json) if not s.get("error")]
    need = sum(s.get("strips", 1) for s in shots)
    if need != len(pngs):
        sys.exit(f"{need} images expected but {len(pngs)} PNGs given: pass them in the order the tool result showed them")
    by_id = {l["id"]: l for l in layers(job)}
    m = manifest(job)
    os.makedirs(os.path.join(job, "assets"), exist_ok=True)
    it = iter(pngs)
    for s in shots:
        parts = [Image.open(next(it)) for _ in range(s.get("strips", 1))]
        l = by_id.get(s["id"])
        if not l:
            continue
        if len(parts) == 1:
            im = parts[0]
        elif s.get("vertical", True):     # strips stacked top to bottom
            im = Image.new("RGBA", (max(p.width for p in parts), sum(p.height for p in parts)))
            y = 0
            for p in parts:
                im.paste(p, (0, y)); y += p.height
        else:                              # strips left to right
            im = Image.new("RGBA", (sum(p.width for p in parts), max(p.height for p in parts)))
            x = 0
            for p in parts:
                im.paste(p, (x, 0)); x += p.width
        want = (round(s["w"] * 2), round(s["h"] * 2)) if "w" in s else None
        if want and abs(im.width - want[0]) > 2 or want and abs(im.height - want[1]) > 2:
            print(f"warning: {l['name']} came out {im.width}x{im.height}, expected {want[0]}x{want[1]}", file=sys.stderr)
        fn = fname(l)
        dst = os.path.join(job, "assets", fn)
        if fn.endswith(".jpg"):
            im.convert("RGB").save(dst, "JPEG", quality=85, optimize=True, progressive=True)
        else:
            im.save(dst, optimize=True)
        m[l["id"]] = {"file": fn, "w": im.width, "h": im.height, "page": l.get("page"), "frame": l["frame"],
                      "role": l["role"], "scale": l.get("scale")}
    json.dump(m, open(manifest_path(job), "w"), indent=1)
    print(json.dumps({"captured": len(shots), "total": len(m)}))


def summary(job):
    ls, m = layers(job), manifest(job)
    photos = [l for l in ls if l["role"] == "photo"]
    others = [l for l in ls if l["role"] != "photo"]
    ready = sum(1 for l in ls if l["id"] in m and (l.get("scale") is None or l["scale"] >= 2))
    issues = []
    low = {}
    for l in ls:
        if l.get("scale") is not None and l["scale"] < 2:
            low.setdefault(l.get("page"), []).append(l)
    for page, items in low.items():
        lo, hi = min(i["scale"] for i in items), max(i["scale"] for i in items)
        total = sum(1 for l in ls if l.get("page") == page)
        sizes = f"all {total} sizes" if len(items) == total else ", ".join(i["frame"] for i in items)
        res = f"{lo}x" if lo == hi else f"{lo}x to {hi}x"
        issues.append({"kind": "low", "text": f"{page}: the photo is only {res} in {sizes} (2x needed). "
                       "Place a larger image in Figma and click Done designing again, or drop a hi-res export on the assets box."})
    missing = [l for l in ls if l["id"] not in m]
    if missing:
        issues.append({"kind": "missing", "text": f"{len(missing)} image layer(s) couldn't be captured: " +
                       ", ".join(f'{l.get("page")} {l["frame"]}' for l in missing[:6])})
    parts = [f"{len(photos)} photos captured at 2x" if photos else ""] + ([f"{len(others)} other image layers"] if others else [])
    print(json.dumps({"total": len(ls), "ready": ready, "summary": ", ".join(p for p in parts if p),
                      "issues": issues}, indent=1))


if __name__ == "__main__":
    cmd, job = sys.argv[1], sys.argv[2]
    if cmd == "plan":
        plan(job)
    elif cmd == "collect":
        collect(job, sys.argv[3], sys.argv[4:])
    elif cmd == "summary":
        summary(job)
    else:
        sys.exit(__doc__)
