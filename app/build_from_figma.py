#!/usr/bin/env python3
"""Display Ad Builder: build one concept's ads from Figma parts, in one step.

  python3 build_from_figma.py <spec.json>

spec.json (Claude writes it from the Figma tool results; paths are files on disk):
  {
    "job": "test 3", "client": "APS", "campaign": "test-3", "version": "R00",
    "concept": "Option 4", "tag": "opt4", "clickUrl": "https://…", "networks": ["cm360"],
    "out": "/home/claude/jobs/<jobId>/<tag>",               # job folder to (re)create
    "parts": <figma/collect-parts.js result>,             # per size: bg, logo and cta boxes, text layers
    "shots": {"300x250:bg": "/tmp/…png", "logo": "/tmp/…png", "cta": "/tmp/…png", …},
    "text": <figma/export-text.js result for the master frame (and any rebroken sizes)>,
    "bgFormat": {"300x600": "PNG"},                      # optional: per-size background format from Layout > Assets (default JPG)
    "template": "Logo + photo at start, headline, copy, CTA (recommended)",   # or another Animate template
    "loops": 1,                                         # plays once and holds on the end frame
    "seconds": 7,                                       # optional: fixed length; leave out to end 3 s after the last entrance
    "beats": {...}                                        # optional: per-element overrides {"headline-2": {"anim": "left", "at": 1.0}}
  }

What it does:
  - every text layer becomes one outlined SVG per line (headline-1, headline-2, body-1 …). A size whose layer has the
    same characters as the master frame reuses the master's lines, scaled to the layer's box; a size exported on its
    own (rebroken copy) uses its own lines.
  - background, logo and CTA are the Figma renders.
  - motion comes from the template; each block's lines enter 0.12 s apart.
  - writes storyboard.json and runs `adkit.py all`.
Prints JSON: {"job": folder, "preview": {name, status, sizes: [{size, path, dur, loops, beats}]}, "report": [...]}
"""
import json, os, re, shutil, subprocess, sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ADKIT = os.path.join(HERE, "..", "adkit.py")
STAGGER = 0.12
ENTER = 0.55
END_HOLD = 3.0     # the end frame (everything, CTA included, on screen) holds this long, then the ad stops

TEMPLATES = {
    # block -> (start, anim)
    # recommended (the default): logo + photo (background) at the start, then headline, copy, CTA
    "house": {"bg": (0, "fade"), "logo": (0, "fade"), "headline": (0.6, "up"), "body": (1.1, "up"), "cta": (1.8, "pop")},
    "headline-first": {"headline": (0.3, "up"), "body": (0.8, "up"), "bg": (1.4, "fade"), "cta": (2.0, "pop"), "logo": (2.4, "fade")},
    "end-frame": {"bg": (0, "fade"), "headline": (0.3, "fade"), "body": (0.3, "fade"), "cta": (0.3, "fade"), "logo": (0.3, "fade")},
}


def template_key(name):
    n = (name or "").lower()
    if "headline first" in n: return "headline-first"
    if "end frame" in n: return "end-frame"
    return "house"


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")[:20] or "text"


def text_roles(texts):
    """Name a frame's text blocks top to bottom: headline (the largest type), then body, body-b, body-c."""
    if not texts: return {}
    by_y = sorted(texts, key=lambda t: t["box"][1])
    head = max(by_y, key=lambda t: (t.get("size") or 0, -t["box"][1]))
    names, n = {}, 0
    for t in by_y:
        if t is head: names[t["id"]] = "headline"
        else:
            names[t["id"]] = "body" if n == 0 else "body-" + "bcdefg"[n - 1]; n += 1
    return names


def main():
    spec = json.load(open(sys.argv[1]))
    out = spec["out"]
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    tag = spec.get("tag", "c1")
    parts = spec["parts"]["frames"]
    shots = spec["shots"]
    # text lines by (frame, characters); the master frame's lines are reused where characters match
    exported = spec["text"]["texts"] if isinstance(spec["text"], dict) else spec["text"]
    by_frame = {(t["frame"], t["characters"]): t for t in exported if not t.get("group")}
    master = spec.get("master", "300x250")
    master_by_chars = {t["characters"]: t for t in exported if t["frame"] == master and not t.get("group")}

    tk = template_key(spec.get("template"))
    tpl = TEMPLATES[tk]
    fixed = spec.get("seconds")        # a set length, only when the brief asks for one
    loops = int(spec.get("loops", 1))
    overrides = spec.get("beats", {})

    sizes, sequences, preview = {}, {}, []
    logo_png, cta_png = shots.get("logo"), shots.get("cta")
    for size, fr in parts.items():
        W, H = map(int, size.split("x"))
        d = os.path.join(out, "sizes", size); os.makedirs(d)
        els, order = {}, []
        bgk = shots.get(f"{size}:bg")
        if bgk:
            if (spec.get("bgFormat") or {}).get(size, "JPG").upper() == "PNG":   # the format picked in Layout > Assets
                Image.open(bgk).convert("RGB").save(os.path.join(d, "bg.png"), optimize=True); bgf = "bg.png"
            else:
                Image.open(bgk).convert("RGB").save(os.path.join(d, "bg.jpg"), quality=82, optimize=True, progressive=True); bgf = "bg.jpg"
            els["bg"] = {"src": bgf, "box": [0, 0, W, H]}; order.append(("bg", ["bg"]))
        names = text_roles(fr.get("texts", []))
        for t in sorted(fr.get("texts", []), key=lambda t: t["box"][1]):
            role = names[t["id"]]
            own = by_frame.get((size, t["chars"]))
            src = own or master_by_chars.get(t["chars"])
            if not src:
                print(f"warning: {size} {role}: no outlined export for this text; export this frame with export-text.js", file=sys.stderr)
                continue
            # scale and offset: the source layer's lines are relative to its frame; map them into this layer's box
            lines = src["lines"]
            sx0, sy0 = min(l["box"][0] for l in lines), min(l["box"][1] for l in lines)
            sw = max(l["box"][0] + l["box"][2] for l in lines) - sx0
            k = 1.0 if own else (t["box"][2] / sw if sw else 1.0)
            ids = []
            for i, ln in enumerate(lines, 1):
                eid = f"{role}-{i}"
                fn = f"{tag}_{role}-{i}.svg"
                open(os.path.join(d, fn), "w").write(ln["svg"])
                bx, by, bw, bh = ln["box"]
                box = [bx, by, bw, bh] if own else [round(t["box"][0] + (bx - sx0) * k, 2), round(t["box"][1] + (by - sy0) * k, 2), round(bw * k, 2), round(bh * k, 2)]
                els[eid] = {"src": fn, "box": box}
                ids.append(eid)
            order.append((role.split("-")[0] if role.startswith("body") else role, ids))
        for role in ("cta", "logo"):
            p = fr.get(role)
            png = cta_png if role == "cta" else logo_png
            if p and png:
                ext = "svg" if png.lower().endswith(".svg") else "png"   # SVG when Layout > Assets asks for it
                shutil.copy(png, os.path.join(d, f"{role}.{ext}"))
                els[role] = {"src": f"{role}.{ext}", "box": p["box"]}
                order.append((role, [role]))
        # beats from the template: a block's lines one after another
        beats, marks = [], []
        for block, ids in order:
            start, anim = tpl.get(block, tpl.get("body", (1.1, "up")))
            for i, eid in enumerate(ids):
                b = {"el": eid, "anim": anim, "at": round(start + STAGGER * i, 2)}
                b.update({k2: v for k2, v in overrides.get(eid, {}).items() if k2 in ("anim", "at")})
                beats.append(b)
            if block != "bg":
                marks.append({"label": block.capitalize() if block not in ("cta",) else "CTA", "t": round(start, 2)})
        last = max(b["at"] for b in beats) if beats else 0
        # the last entrance finishes at last + ENTER; then hold END_HOLD seconds (or fill a set length)
        hold = round(max(float(fixed) - ENTER, last + 1.5), 2) if fixed else round(last + END_HOLD, 2)
        seconds = round(hold + ENTER, 2)
        sig = "seq-" + "-".join(sorted({b["el"].split("-")[0] for b in beats}))
        sequences.setdefault(sig, {"description": f"{tk} template", "loops": loops, "beats": beats,
                                    "frames": [{"hold": hold, "elements": [], "note": f"end frame; {seconds} s per loop"}]})
        # sequences are shared by name: if the beats differ for this size, give it its own
        if sequences[sig]["beats"] != beats:
            sig = f"seq-{size}"
            sequences[sig] = {"description": f"{tk} template", "loops": loops, "beats": beats,
                              "frames": [{"hold": hold, "elements": [], "note": f"end frame; {seconds} s per loop"}]}
        sizes[size] = {"sequence": sig, "elements": els}
        preview.append({"size": size, "path": f"{size}/index.html", "dur": round(hold + ENTER, 2), "loops": loops,
                        "beats": sorted({(m["label"], m["t"]) for m in marks}, key=lambda m: m[1])})

    words = []
    for t in sorted(parts.get(master, next(iter(parts.values()))).get("texts", []), key=lambda t: t["box"][1]):
        words.append(t["chars"].replace("\n", " ").strip())
    sb = {
        "_readme": "Built by app/build_from_figma.py from Figma parts. Type is outlined SVG, one file per line.",
        "schema": "lavidge-display-ads/storyboard@1",
        "job": spec.get("job", ""), "client": spec.get("client", "Client"), "clientName": spec.get("client", "Client"),
        "campaign": spec.get("campaign", "campaign"), "campaignName": spec.get("concept", ""), "version": spec.get("version", "R01"),
        "clickUrl": spec.get("clickUrl") or "",   # empty: clickTag = "" and the ad server fills it
        "networks": spec.get("networks", ["cm360"]),
        "engine": {"motion": "ad.js (in this folder)", "gsap": "3.15.1", "build": "adkit.py (in this folder)"},
        "style": {"fontFamily": "Arial, sans-serif", "color": "#fff", "backgroundColor": "#000", "border": "1px solid #c8c8c8"},
        "ariaLabel": " ".join(words) + ("" if not words else ""),
        "sequences": sequences, "sizes": sizes,
        "assets": {"bg.jpg": "Figma render of the background (photo and overlays) for this size.",
                   "logo.svg|png": "Figma export of the logo (SVG when picked in Layout > Assets).", "cta.svg|png": "Figma export of the CTA button (SVG when picked in Layout > Assets).",
                   "*.svg": "Outlined type from Figma, one file per line. The text stays editable in Figma."},
        "changelog": [{"version": spec.get("version", "R01"), "changes": [f"Built from Figma ({spec.get('concept', '')}), {tk} motion."]}],
    }
    if spec.get("figmaUrl"):   # lets "Open a saved storyboard" fill in the Figma link
        sb["figma"] = {"url": spec["figmaUrl"], "fileKey": spec.get("fileKey", ""), "frames": spec.get("frames", {})}
    if spec.get("build"):
        sb["build"] = spec["build"]
    json.dump(sb, open(os.path.join(out, "storyboard.json"), "w"), indent=2)
    r = subprocess.run([sys.executable, ADKIT, "all", out], capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-3000:], r.stderr[-3000:], file=sys.stderr); sys.exit(r.returncode)
    rep = json.load(open(os.path.join(out, "dist", "report.json")))
    print(json.dumps({"job": out, "log": r.stdout.strip().splitlines()[-12:],
                      "preview": {"name": spec.get("concept"), "status": "ready",
                                  "sizes": [dict(p, beats=[{"label": l, "t": t} for l, t in p["beats"]]) for p in preview]},
                      "report": rep}, indent=1))


if __name__ == "__main__":
    main()
