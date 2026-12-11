# compare.py: pixel-compare every size of two builds at 12 points in the timeline.
# usage: python3 tools/compare.py <dist/cm360 of build A> <dist/cm360 of build B>
import os, sys, glob
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops
import numpy as np
times = [0.3, 0.6, 1.0, 1.4, 2.0, 2.8, 3.3, 3.8, 4.4, 4.9, 6.0, 9.0]
new_root, old_root = sys.argv[1], sys.argv[2]
worst = 0
with sync_playwright() as p:
    b = p.chromium.launch()
    for d in sorted(glob.glob(new_root + "/*/")):
        name = os.path.basename(d.rstrip("/")); size = name.split("_")[2]; w, h = map(int, size.split("x"))
        res = []
        for root in (new_root, old_root):
            pg = b.new_page(viewport={"width": w, "height": h})
            pg.goto("file://" + os.path.abspath(f"{root}/{name}/index.html")); pg.wait_for_timeout(300)
            shots = []
            for t in times:
                pg.evaluate(f"window.__ad.timeline.pause(); window.__ad.timeline.seek({t}); 0"); pg.wait_for_timeout(30)
                shots.append(np.asarray(Image.open(__import__('io').BytesIO(pg.locator('#ad').screenshot())).convert("RGB")).astype(int))
            pg.close(); res.append(shots)
        diffs = [int((np.abs(a - c).max(axis=2) > 8).sum()) for a, c in zip(*res)]
        worst = max(worst, max(diffs))
        print(f"{size:8} pixels differing per time point: {diffs}")
    b.close()
print("IDENTICAL" if worst == 0 else f"max differing pixels: {worst}")
