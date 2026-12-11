// Display Ad Builder fix: make the CTA text at least MIN px in one frame, keeping the logo in place
// and shrinking the copy to make room if needed. Fill %FRAME% and %MIN%.
const f = await figma.getNodeByIdAsync("%FRAME%"); if (!f || f.type !== "FRAME") return { error: "frame missing" };
let pg = f.parent; while (pg && pg.type !== "PAGE") pg = pg.parent; await figma.setCurrentPageAsync(pg);
const W = f.width, H = f.height, MIN = %MIN%;
const isBg = (n) => n.type === "RECTANGLE" && (n.height >= 0.9 * H || n.width >= 0.9 * W);
const ov = (a, b) => a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height;
const cta = f.findAllWithCriteria({ types: ["TEXT"] }).find(t => t.visible && /enroll/i.test(t.characters));
if (!cta) return { error: "no CTA text" };
let top = cta; while (top.parent !== f) top = top.parent;
const mem = [top].concat(f.children.filter(c => c !== top && c.visible && !isBg(c) && c.type === "RECTANGLE" && ov(c, top)));
const fs = cta.fontSize; if (typeof fs !== "number" || fs >= MIN) return { frame: f.name, already: fs };
const k = MIN / fs;
const bx = Math.min(...mem.map(n => n.x)), by = Math.min(...mem.map(n => n.y));
const bw = Math.max(...mem.map(n => n.x + n.width)) - bx, bh = Math.max(...mem.map(n => n.y + n.height)) - by;
const right = f.children.filter(c => c.visible && !isBg(c) && !mem.includes(c) && c.x >= bx + bw - 1);
const edge = right.length ? Math.min(...right.map(c => c.x)) - 10 : W - 12;
const nx = edge - bw * k, ny = (H - bh * k) / 2;
for (const n of mem) { const dx = n.x - bx, dy = n.y - by; n.rescale(k); n.x = nx + dx * k; n.y = ny + dy * k; }
const copy = f.children.filter(c => c.visible && !isBg(c) && !mem.includes(c) && !right.includes(c) && c.x < nx);
let copyScale = 1;
if (copy.length) { const cx = Math.min(...copy.map(n => n.x)), cy = Math.min(...copy.map(n => n.y));
  const cw = Math.max(...copy.map(n => n.x + n.width)) - cx, ch = Math.max(...copy.map(n => n.y + n.height)) - cy;
  if (cx + cw > nx - 8) { copyScale = (nx - 8 - cx) / cw; const ny2 = (H - ch * copyScale) / 2;
    for (const n of copy) { const dx = n.x - cx, dy = n.y - cy; n.rescale(copyScale); n.x = cx + dx * copyScale; n.y = ny2 + dy * copyScale; } } }
const head = f.findAllWithCriteria({ types: ["TEXT"] }).filter(t => t.visible && t !== cta).map(t => t.fontSize).filter(x => typeof x === "number");
return { frame: f.name, page: pg.name, cta: cta.fontSize, copyScale: Math.round(copyScale * 100) / 100, headline: head.length ? Math.max(...head) : null };
