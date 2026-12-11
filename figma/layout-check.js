// Display Ad Builder: read-only layout check of one concept page. Fill %PAGE% (page id).
const page = await figma.getNodeByIdAsync("%PAGE%"); if (!page || page.type !== "PAGE") return { error: "page" };
await figma.setCurrentPageAsync(page);
const out = { page: page.name, frames: {} };
const ov = (a, b) => a.x < b.x + b.width - 1 && b.x < a.x + a.width - 1 && a.y < b.y + b.height - 1 && b.y < a.y + a.height - 1;
for (const f of page.children.filter(n => n.type === "FRAME" && /^\d+x\d+$/.test(n.name))) {
  const W = f.width, H = f.height;
  const texts = f.findAllWithCriteria({ types: ["TEXT"] });
  const vis = texts.filter(t => t.visible && (!t.parent || t.parent.visible !== false));
  const fs = (t) => (typeof t.fontSize === "number" ? Math.round(t.fontSize * 10) / 10 : null);
  const cta = vis.find(t => /enroll/i.test(t.characters));
  const fg = f.children.filter(c => c.visible && !(c.type === "RECTANGLE" && (c.height >= 0.9 * H || c.width >= 0.9 * W)));
  const tops = fg.map(c => c.absoluteBoundingBox ? { n: c.name, x: c.absoluteBoundingBox.x, y: c.absoluteBoundingBox.y, width: c.absoluteBoundingBox.width, height: c.absoluteBoundingBox.height } : null).filter(Boolean);
  const overlaps = [];
  for (let i = 0; i < tops.length; i++) for (let j = i + 1; j < tops.length; j++) if (ov(tops[i], tops[j])) overlaps.push(tops[i].n.slice(0, 20) + " / " + tops[j].n.slice(0, 20));
  const fb = f.absoluteBoundingBox; const outside = tops.filter(t => t.x < fb.x - 1 || t.y < fb.y - 1 || t.x + t.width > fb.x + W + 1 || t.y + t.height > fb.y + H + 1).map(t => t.n.slice(0, 24));
  out.frames[f.name] = { cta: cta ? fs(cta) : null, texts: vis.filter(t => t !== cta).map(t => fs(t)), hidden: texts.filter(t => !t.visible).map(t => t.characters.slice(0, 30)),
    overlaps: overlaps.filter(o => !/enroll/i.test(o) || !/rectangle/i.test(o)), outside,
    images: f.findAll(n => "fills" in n && Array.isArray(n.fills) && n.fills.some(p => p.type === "IMAGE")).map(n => n.fills.find(p => p.type === "IMAGE").imageHash.slice(0, 8)) };
}
return out;
