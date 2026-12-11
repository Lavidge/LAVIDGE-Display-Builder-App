// Display Ad Builder: collect one concept page's parts for app/build_from_figma.py. Read-only apart from temporary
// render frames placed off-canvas and deleted in the same call. Fill %PAGE% (page id) and %SHOTS% (renders to take
// this call, at most 5: "<WxH>:bg" for a size's background, "logo" and "cta" from the master 300x250).
// Screenshots land in the tool-results folder in the order of `shots`.
// Per size it returns: texts [{id, chars, box, size}] (the type itself comes from export-text.js), and the boxes of
// the CTA (a rounded rectangle with a short label on it, or a layer named cta/button) and the logo (the largest
// other graphic). Backgrounds (rectangles filling most of the frame) are rendered with the foreground removed.
const SHOTS = %SHOTS%, BG_SCALE = %BG_SCALE%;
const page = await figma.getNodeByIdAsync("%PAGE%"); if (!page || page.type !== "PAGE") return { error: "page" };
await figma.setCurrentPageAsync(page);
const r1 = v => Math.round(v * 10) / 10;
const words = s => s.trim().split(/\s+/).length;
const out = { page: page.name, frames: {}, shots: [], notes: [] };
for (const f of page.children.filter(n => n.type === "FRAME" && /^\d+x\d+$/.test(n.name))) {
  const W = f.width, H = f.height;
  const isBg = n => n.type === "RECTANGLE" && (n.height >= 0.9 * H || (n.width >= 0.9 * W && n.height >= 0.6 * H));
  const fg = f.children.filter(c => c.visible && !isBg(c));
  const inside = (a, b) => a.x >= b.x - 1 && a.y >= b.y - 1 && a.x + a.width <= b.x + b.width + 1 && a.y + a.height <= b.y + b.height + 1;
  // CTA: a named layer, a group holding a short label and a rounded shape, or a short text on a rounded rectangle
  let cta = fg.find(n => /cta|button|btn/i.test(n.name) && n.type !== "TEXT");
  if (!cta) cta = fg.find(n => n.type !== "TEXT" && "findAll" in n && n.findAll(d => d.type === "TEXT" && words(d.characters) <= 3).length &&
                                n.findAll(d => "cornerRadius" in d && d.cornerRadius > 0).length);
  let ctaPair = null;
  if (!cta) for (const t of fg.filter(n => n.type === "TEXT" && words(n.characters) <= 3)) {
    const r = fg.find(n => n.type === "RECTANGLE" && inside(t, n)); if (r) { ctaPair = [r, t]; break; }
  }
  const used = new Set(cta ? [cta] : ctaPair || []);
  const texts = fg.filter(n => n.type === "TEXT" && !used.has(n)).map(t => ({ id: t.id, chars: t.characters,
    box: [r1(t.x), r1(t.y), r1(t.width), r1(t.height)], size: typeof t.fontSize === "number" ? t.fontSize : 16 }));
  const graphics = fg.filter(n => n.type !== "TEXT" && !used.has(n)).sort((a, b) => b.width * b.height - a.width * a.height);
  const logo = graphics[0];
  if (graphics.length > 1) out.notes.push(`${f.name}: ${graphics.length - 1} more graphic(s) not placed: ${graphics.slice(1).map(g => g.name).join(", ")}`);
  const rec = { texts };
  if (logo) rec.logo = { box: [r1(logo.x), r1(logo.y), r1(logo.width), r1(logo.height)], name: logo.name };
  let ctaNode = cta, ctaBox = cta && [r1(cta.x), r1(cta.y), r1(cta.width), r1(cta.height)];
  if (ctaPair) { const [r, t] = ctaPair; ctaBox = [r1(r.x), r1(r.y), r1(r.width), r1(r.height)]; }
  if (ctaBox) rec.cta = { box: ctaBox };
  if (SHOTS.includes(f.name + ":bg")) {
    const c = f.clone(); c.x = -20000; c.y = -20000;
    try { for (const k of c.children.slice()) if (!isBg(k)) k.remove(); await c.screenshot({ scale: BG_SCALE }); out.shots.push(f.name + ":bg"); }
    finally { c.remove(); }
  }
  if (f.name === "300x250") {
    if (SHOTS.includes("logo") && logo) { await logo.screenshot({ scale: 3 }); out.shots.push("logo"); }
    if (SHOTS.includes("cta") && (ctaNode || ctaPair)) {
      if (ctaNode) { await ctaNode.screenshot({ scale: 3 }); }
      else {
        const [r, t] = ctaPair, g = figma.createFrame();
        try { g.fills = []; g.clipsContent = false; g.x = -21000; g.y = -21000; g.resize(r.width, r.height);
              const a = r.clone(), b = t.clone(); g.appendChild(a); g.appendChild(b); a.x = 0; a.y = 0; b.x = t.x - r.x; b.y = t.y - r.y;
              await g.screenshot({ scale: 3 }); }
        finally { g.remove(); }
      }
      out.shots.push("cta");
    }
  }
  out.frames[f.name] = rec;
}
return out;
