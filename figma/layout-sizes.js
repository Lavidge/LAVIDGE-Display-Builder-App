// Display Ad Builder: lay out one concept's sizes on a new page from its 300x250 master.
// Fill %MASTER% (frame id), %PAGE% (page name), %SIZES% (JSON array), %TAG% (e.g. opt1). The original frame is never changed.
// %PAGE% empty = "Move each concept to its own page" was unchecked: the sizes go on the master's own page, in a row to
// the right of everything already there, and the master itself serves as the 300x250 (no duplicate).
// Text is moved and scaled (rescale) only, so it works even when the file's fonts aren't installed for the plugin.
const MASTER_ID = "%MASTER%", PAGE_NAME = "%PAGE%", SIZES = %SIZES%;
const master = await figma.getNodeByIdAsync(MASTER_ID);
if (!master || master.type !== "FRAME") return { error: "master not found", MASTER_ID };
const SAME = PAGE_NAME === "";
let page;
if (SAME) { page = master; while (page && page.type !== "PAGE") page = page.parent; }
else {
  if (figma.root.children.some(p => p.name === PAGE_NAME)) return { error: "page exists", PAGE_NAME };
  page = figma.createPage(); page.name = PAGE_NAME;
}
await figma.setCurrentPageAsync(page);
const W0 = master.width, H0 = master.height;
const isBg = (n) => n.type === "RECTANGLE" && (n.height >= 0.9 * H0 || (n.width >= 0.9 * W0 && n.height >= 0.6 * H0));
const box = (n) => ({ x: n.x, y: n.y, w: n.width, h: n.height });
const fontsOf = (n) => (n.type === "TEXT" ? [typeof n.fontSize === "number" ? n.fontSize : 12] : ("findAllWithCriteria" in n ? n.findAllWithCriteria({ types: ["TEXT"] }).map(t => typeof t.fontSize === "number" ? t.fontSize : 12) : []));
function units(fg) {
  const U = fg.map(n => ({ nodes: [n], ...box(n) }));
  let merged = true;
  while (merged) { merged = false;
    for (let i = 0; i < U.length && !merged; i++) for (let j = i + 1; j < U.length && !merged; j++) {
      const a = U[i], b = U[j];
      if (a.x < b.x + b.w + 2 && b.x < a.x + a.w + 2 && a.y < b.y + b.h + 2 && b.y < a.y + a.h + 2) {
        const x = Math.min(a.x, b.x), y = Math.min(a.y, b.y);
        U[i] = { nodes: a.nodes.concat(b.nodes), x, y, w: Math.max(a.x + a.w, b.x + b.w) - x, h: Math.max(a.y + a.h, b.y + b.h) - y };
        U.splice(j, 1); merged = true; } } }
  for (const u of U) { u.fonts = u.nodes.flatMap(fontsOf); u.maxFont = u.fonts.length ? Math.max(...u.fonts) : 0; u.role = (u.y + u.h / 2) < H0 * 0.6 ? "copy" : "base"; }
  return U;
}
const ext = (us) => { const x = Math.min(...us.map(u => u.x)), y = Math.min(...us.map(u => u.y)); return { x, y, w: Math.max(...us.map(u => u.x + u.w)) - x, h: Math.max(...us.map(u => u.y + u.h)) - y }; };
function place(u, s, nx, ny) { for (const n of u.nodes) { const dx = n.x - u.x, dy = n.y - u.y; if (s !== 1) n.rescale(s); n.x = nx + dx * s; n.y = ny + dy * s; } }
function placeGroup(us, s, ox, oy) { const e = ext(us); for (const u of us) place(u, s, ox + (u.x - e.x) * s, oy + (u.y - e.y) * s); }
const out = { page: page.id, frames: [] };
let X = SAME ? Math.max(...page.children.map(n => n.x + n.width)) + 200 : 0;
const Y = SAME ? master.y : 0;
for (const size of SIZES) {
  const [W, H] = size.split("x").map(Number);
  if (SAME && W === W0 && H === H0) { out.frames.push({ size, id: master.id }); continue; }
  const f = master.clone(); page.appendChild(f); f.name = size; f.x = X; f.y = Y; X += W + 80;
  if (W === W0 && H === H0) { out.frames.push({ size, id: f.id }); continue; }
  const bgs = f.children.filter(isBg), fg = f.children.filter(n => n.visible && !isBg(n));
  const U = units(fg); let copy = U.filter(u => u.role === "copy"), base = U.filter(u => u.role === "base");
  f.resizeWithoutConstraints(W, H);
  const sx = W / W0, sy = H / H0;
  for (const n of bgs) {
    if (Array.isArray(n.fills)) n.fills = n.fills.map(p => { if (p.type === "IMAGE" && p.scaleMode === "CROP") { const q = Object.assign({}, p, { scaleMode: "FILL" }); delete q.imageTransform; return q; } return p; });
    const b = box(n); n.resizeWithoutConstraints(Math.max(1, b.w * sx), Math.max(1, b.h * sy)); n.x = b.x * sx; n.y = b.y * sy;
  }
  const hidden = [], small = [];
  if (H / W >= 1.5) {
    const m = W < 250 ? 12 : Math.max(12, ext(U).x);
    const s = copy.length ? Math.min(1, (W - 2 * m) / ext(copy).w) : 1;
    const top = Math.max(copy.length ? ext(copy).y * s : 0, Math.round(0.06 * H));
    if (W >= 250) { if (base.length) { const e = ext(base); placeGroup(base, 1, e.x * sx, H - (H0 - e.y)); } }
    else { let y = H - (base.length ? H0 - ext(base).y - ext(base).h : 15);
      for (const u of base.slice().sort((a, b) => b.y - a.y || a.x - b.x)) { const sb = Math.min(1, (W - 2 * m) / u.w); y -= u.h * sb; place(u, sb, (W - u.w * sb) / 2, y); y -= 14; u.s = sb; } }
    if (copy.length) placeGroup(copy, s, m, top);
    copy.forEach(u => (u.s = s)); base.forEach(u => (u.s = u.s || 1));
  } else {
    const m = Math.max(4, Math.min(20, Math.round(H * 0.1))), Hc = H - 2 * m, gap = H < 120 ? 10 : 14;
    for (const u of base) u.s = Math.min(1, Hc / u.h);
    const bw = base.reduce((a, u) => a + u.w * u.s, 0) + gap * Math.max(0, base.length - 1), cap = 0.45 * W;
    if (bw > cap) { const k = (cap - gap * Math.max(0, base.length - 1)) / (bw - gap * Math.max(0, base.length - 1)); base.forEach(u => (u.s *= k)); }
    let right = W - Math.max(m, 12);
    for (const u of base.slice().sort((a, b) => b.x - a.x)) { right -= u.w * u.s; place(u, u.s, right, (H - u.h * u.s) / 2); right -= gap; }
    const avail = right - 6 - Math.max(m, 12);
    let s = copy.length ? Math.min(1, Hc / ext(copy).h, avail / ext(copy).w) : 1;
    if (copy.length > 1 && s * Math.min(...copy.flatMap(u => u.fonts)) < 10) {
      const keep = copy.reduce((a, b) => (b.maxFont > a.maxFont ? b : a));
      for (const u of copy) if (u !== keep) { u.nodes.forEach(n => (n.visible = false)); hidden.push(u.nodes.map(n => n.name).join(", ")); }
      copy = [keep]; s = Math.min(1, Hc / keep.h, avail / keep.w);
    }
    if (copy.length) { const e = ext(copy); placeGroup(copy, s, Math.max(m, 12), (H - e.h * s) / 2); }
    copy.forEach(u => (u.s = s));
  }
  for (const u of copy.concat(base)) for (const fs of u.fonts) if (fs * (u.s || 1) < 10) small.push(Math.round(fs * u.s * 10) / 10);
  out.frames.push({ size, id: f.id, hidden, minText: small.length ? Math.min(...small) : null });
}
// one-click photo export: name every image layer by concept and size, export as JPG at 2x
const TAG = "%TAG%";
const made = new Set(out.frames.map(r => r.id).filter(id => id !== master.id));
for (const fr of page.children.filter(n => n.type === "FRAME" && made.has(n.id))) {
  const imgs = fr.findAll(n => "fills" in n && Array.isArray(n.fills) && n.fills.some(p => p.type === "IMAGE"));
  imgs.forEach((n, i) => { n.name = `${TAG}_${fr.name}_photo${imgs.length > 1 ? "-" + "abc"[i] : ""}`;
    n.exportSettings = [{ format: "JPG", suffix: "", constraint: { type: "SCALE", value: 2 }, contentsOnly: true }]; });
}
return out;
