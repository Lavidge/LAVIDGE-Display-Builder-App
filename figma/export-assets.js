// Display Ad Builder: capture a concept page's image assets at 2x. Fill %PAGE% and %SHOTS%.
// With SHOTS = [] it only lists: every image layer in every size frame, with its size, the source image's pixel
// size and the resulting scale (source pixels per layer pixel; under 2 means the 2x export is upscaled).
// With SHOTS = [node ids] it captures those layers at 2x, at most 5 images per call. The screenshot channel drops
// any image over about 500 KB, so a layer whose 2x PNG is larger is captured in strips: a temporary clipping
// frame off-canvas holds a clone of the layer, one strip per screenshot, and is deleted straight after. Nothing
// else in the file changes. The result's `shots` lists, in order, every layer captured and how many strips
// (PNGs, in the order shown) make it up; ids not reached this call are in `left`.
const SHOTS = %SHOTS%;
const LIMIT = 420000;          // bytes per screenshot PNG that reliably come through
const BUDGET = 5;              // screenshots per call
const page = await figma.getNodeByIdAsync("%PAGE%"); if (!page || page.type !== "PAGE") return { error: "page" };
await figma.setCurrentPageAsync(page);
const r1 = v => Math.round(v * 10) / 10;
const out = { page: page.name };
if (!SHOTS.length) {
  out.layers = [];
  for (const f of page.children.filter(n => n.type === "FRAME" && /^\d+x\d+$/.test(n.name))) {
    const imgs = f.findAll(n => "fills" in n && Array.isArray(n.fills) && n.fills.some(p => p.type === "IMAGE" && p.visible !== false) && n.visible);
    for (const n of imgs) {
      const p = n.fills.find(q => q.type === "IMAGE");
      let src = null;
      try { const im = figma.getImageByHash(p.imageHash); if (im) src = await im.getSizeAsync(); } catch (e) {}
      let scale = null;
      if (src) {   // FILL/CROP: cover, so the tighter side decides (CROP is approximate)
        const k = p.scaleMode === "FIT" ? Math.max(src.width / n.width, src.height / n.height) : Math.min(src.width / n.width, src.height / n.height);
        scale = Math.round(k * 100) / 100;
      }
      out.layers.push({ id: n.id, frame: f.name, name: n.name, role: /_photo/.test(n.name) ? "photo" : "image",
        w: r1(n.width), h: r1(n.height), src, scale, mode: p.scaleMode });
    }
  }
  return out;
}
out.shots = []; out.left = [];
let used = 0;
for (let i = 0; i < SHOTS.length; i++) {
  const id = SHOTS[i];
  const n = await figma.getNodeByIdAsync(id);
  if (!n) { out.shots.push({ id, error: "missing", strips: 0 }); continue; }
  let pg = n; while (pg.type !== "PAGE") pg = pg.parent;            // ids may come from several pages
  if (figma.currentPage !== pg) await figma.setCurrentPageAsync(pg);
  const bytes = (await n.exportAsync({ format: "PNG", constraint: { type: "SCALE", value: 2 } })).length;
  const strips = Math.max(1, Math.ceil(bytes / LIMIT));
  if (used + strips > BUDGET) { if (strips > BUDGET && used === 0) { out.shots.push({ id, error: "too large", strips: 0 }); continue; } out.left = SHOTS.slice(i); break; }
  if (strips === 1) { await n.screenshot({ scale: 2 }); }
  else {
    const vertical = n.height >= n.width;            // cut across the longer side
    const W = n.absoluteBoundingBox.width, H = n.absoluteBoundingBox.height, step = (vertical ? H : W) / strips;
    const boxes = [];                                // one frame per strip: the channel keeps one image per node
    try {
      for (let k = 0; k < strips; k++) {
        const a = Math.round(k * step), b = Math.round((k + 1) * step);
        const box = figma.createFrame(); boxes.push(box);
        box.name = "tmp-asset-capture"; box.fills = []; box.clipsContent = true; box.x = -30000; box.y = -30000 - k * 3000;
        const c = n.clone(); box.appendChild(c);         // keep rotation/flips: place by the clone's visible box
        if (vertical) box.resize(W, b - a); else box.resize(b - a, H);
        const ox = box.absoluteTransform[0][2], oy = box.absoluteTransform[1][2], bb = c.absoluteBoundingBox;
        c.x += (vertical ? 0 : -a) - (bb.x - ox); c.y += (vertical ? -a : 0) - (bb.y - oy);
        await box.screenshot({ scale: 2 });
      }
    } finally { for (const b of boxes) b.remove(); }
  }
  used += strips;
  out.shots.push({ id, name: n.name, w: r1(n.width), h: r1(n.height), strips, vertical: n.height >= n.width });
}
return out;
