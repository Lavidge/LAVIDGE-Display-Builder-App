# frames.py: key-frame contact sheet for one built ad.
# usage: python3 tools/frames.py <dist/.../index.html> <w> <h> <figma-ref.png or -> <out.png> <t1,t2,...>
import sys, os
from playwright.sync_api import sync_playwright
from PIL import Image
html, w, h, ref, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5]
times = [float(t) for t in sys.argv[6].split(",")]
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": w, "height": h})
    pg.goto("file://" + os.path.abspath(html)); pg.wait_for_timeout(300)
    shots = []
    for t in times:
        pg.evaluate(f"window.__ad.timeline.pause(); window.__ad.timeline.seek({t}); 0")
        pg.wait_for_timeout(60); f = f"/tmp/fr_{t}.png"; pg.locator("#ad").screenshot(path=f); shots.append(f)
    b.close()
ims = [Image.open(s) for s in shots] + ([Image.open(ref)] if ref != "-" else [])
vert = w > h * 2
gap = 12
if vert:
    sheet = Image.new("RGB", (w, (h + gap) * len(ims)), "white")
    for i, im in enumerate(ims): sheet.paste(im.convert("RGB").resize((w, h)), (0, i * (h + gap)))
else:
    sheet = Image.new("RGB", ((w + gap) * len(ims), h), "white")
    for i, im in enumerate(ims): sheet.paste(im.convert("RGB").resize((w, h)), (i * (w + gap), 0))
sheet.save(out)
