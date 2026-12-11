#!/usr/bin/env python3
"""Display Ad Builder: build key frame ads (the "Key frame animations" template) from Figma exports.

  python3 build_keyframes.py <spec.json>

spec.json:
  {
    "job": "SMFB Test", "client": "SMFB", "campaign": "nsgh", "version": "R00", "concept": "Option 1", "tag": "opt1",
    "out": "/abs/job/opt1", "loops": 1, "clickUrl": "", "networks": ["cm360"], "figmaUrl": "...", "fileKey": "...",
    "states": {size: {"1": {"hold": null|s, "layers": [{"role", "z", "box": [x,y,w,h], "opacity"}]}, "2": ..., "3": ...}},
    "assets": {size: {role: "/abs/file.svg|png|jpg"}},        # one file per layer role per size
    "boxes": {size: {role: "render"|"bbox"}}                     # optional; which box the file was exported at
  }

Layers are matched across a size's key frames by role (Figma layer name). Each layer gets one image and one
state per key frame ([x, y, w, h, opacity] or null when it isn't in that frame); ad.js glides and scales a layer
between frames it is in, fades it up when it arrives and out when it leaves. Holds: the frame name's
"· 2.5s", else 2 s, and 3 s for the last frame. Prints the preview entry and the validation report as JSON.
"""
import json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADKIT = os.path.join(HERE, "..", "adkit.py")
KF_IN, KF_MOVE = 0.5, 0.7
DEFAULT_HOLD, LAST_HOLD = 2.0, 3.0
LABELS = {"bg": "Background", "plates": "Photo", "headline": "Headline", "cta": "Offer", "logo": "Logo"}


def main():
    spec = json.load(open(sys.argv[1]))
    out = spec["out"]
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    sizes, preview = {}, []
    for size, frames in spec["states"].items():
        d = os.path.join(out, "sizes", size); os.makedirs(d)
        keys = sorted(frames, key=int)
        holds = [frames[k].get("hold") or (LAST_HOLD if i == len(keys) - 1 else DEFAULT_HOLD) for i, k in enumerate(keys)]
        # z order: the last frame's stacking, then layers that only appear earlier underneath
        order = []
        for k in reversed(keys):
            for l in sorted(frames[k]["layers"], key=lambda l: l["z"]):
                if l["role"] not in order: order.append(l["role"])
        last = [l["role"] for l in sorted(frames[keys[-1]]["layers"], key=lambda l: l["z"])]
        order = [r for r in order if r not in last] + last
        order = [r for r in order if r == "bg"] + [r for r in order if r != "bg"]   # the background always stays at the back
        layers = []
        for role in order:
            src = spec["assets"][size].get(role)
            if not src:
                print(f"warning: {size} {role}: no export; skipped", file=sys.stderr); continue
            fn = role + os.path.splitext(src)[1]
            shutil.copy(src, os.path.join(d, fn))
            states = []
            for k in keys:
                l = next((l for l in frames[k]["layers"] if l["role"] == role), None)
                states.append(None if l is None else l["box"][:4] + ([l["opacity"]] if l.get("opacity", 1) != 1 else []))
            layers.append({"id": role, "src": fn, "frames": states})
        sizes[size] = {"sequence": "keyframes", "elements": {}, "keyframes": {"holds": holds, "layers": layers}}
        total = KF_IN + sum(holds) + KF_MOVE * (len(keys) - 1)
        beats, t = [], KF_IN
        for i, k in enumerate(keys):
            if i: t += holds[i - 1] + KF_MOVE
            new = [l["role"] for l in frames[k]["layers"] if i == 0 or l["role"] not in [m["role"] for m in frames[keys[i - 1]]["layers"]]]
            beats.append({"label": f"Frame {i + 1}" + (": " + ", ".join(LABELS.get(r, r) for r in new if r != "bg") if new else ""), "t": round(t if i else 0, 2)})
        preview.append({"size": size, "path": f"{size}/index.html", "dur": round(total, 2), "loops": spec.get("loops", 1),
                        "beats": [{"label": b["label"], "t": b["t"]} for b in beats]})
    sb = {
        "_readme": "Built by app/build_keyframes.py from Figma key frames (Key frame animations). Type is outlined SVG.",
        "schema": "lavidge-display-ads/storyboard@1",
        "job": spec.get("job", ""), "client": spec.get("client", "Client"), "clientName": spec.get("client", "Client"),
        "campaign": spec.get("campaign", "campaign"), "campaignName": spec.get("concept", ""), "version": spec.get("version", "R01"),
        "clickUrl": spec.get("clickUrl") or "",
        "networks": spec.get("networks", ["cm360"]),
        "engine": {"motion": "ad.js (in this folder), key frame mode", "gsap": "3.15.1", "build": "adkit.py (in this folder)"},
        "style": {"fontFamily": "Arial, sans-serif", "color": "#fff", "backgroundColor": "#000", "border": "1px solid #c8c8c8"},
        "ariaLabel": spec.get("ariaLabel", ""),
        "sequences": {"keyframes": {"description": "Figma key frames: layers glide between frames, new ones fade in, leaving ones fade out.",
                                    "loops": spec.get("loops", 1), "beats": [], "frames": []}},
        "sizes": sizes,
        "assets": {"bg.jpg": "Figma render of the background.", "*.png": "Figma render of a photo layer (transparent).",
                   "*.svg": "Figma export (outlined type, logo, offer box)."},
        "changelog": [{"version": spec.get("version", "R01"), "changes": [f"Built from Figma key frames ({spec.get('concept', '')})."]}],
    }
    if spec.get("figmaUrl"):
        sb["figma"] = {"url": spec["figmaUrl"], "fileKey": spec.get("fileKey", ""), "frames": spec.get("frames", {})}
    json.dump(sb, open(os.path.join(out, "storyboard.json"), "w"), indent=2)
    r = subprocess.run([sys.executable, ADKIT, "all", out], capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-3000:], r.stderr[-3000:], file=sys.stderr); sys.exit(r.returncode)
    rep = json.load(open(os.path.join(out, "dist", "report.json")))
    print(json.dumps({"job": out, "log": r.stdout.strip().splitlines()[-12:],
                      "preview": {"name": spec.get("concept"), "status": "ready", "sizes": preview}, "report": rep}, indent=1))


if __name__ == "__main__":
    main()
