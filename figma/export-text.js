// Display Ad Builder: export text layers as outlined SVG, one SVG per line. Read-only: the layers stay live,
// editable text in Figma; only the export is outlined (svgOutlineText). Fill %FRAMES% (frame ids) and %SKIP%
// (text ids already done, [] at first). Coordinates are rounded to 0.1 px, which keeps a line at about 2 KB.
// Returns as many layers as fit under ~40 KB; run again with the returned ids added to SKIP until `left` is 0.
// Each entry: frame (size), id, name, characters, group (parent name when inside a group, e.g. the CTA button),
// lines [{text, box: [x, y, w, h] relative to the frame, svg}], top to bottom.
// Lines are found by cutting the outline path into its subpaths and assigning each to the nearest of N line
// centres (N = hard line breaks, or more if the layer's height says it soft-wraps), refined three times.
const FRAMES = %FRAMES%, SKIP = new Set(%SKIP%), BUDGET = 40000;
const NUM = /-?\d*\.?\d+(?:[eE][-+]?\d+)?/g, CMD = /[MLHVCSQTAZmlhvcsqtaz][^MLHVCSQTAZmlhvcsqtaz]*/g;
const rd = v => Math.round(v * 10) / 10;
function subs(d) {   // Figma writes absolute commands
  const out = []; let cur = null, x = 0, y = 0;
  for (const seg of d.match(CMD)) {
    const c = seg[0], n = (seg.slice(1).match(NUM) || []).map(Number);
    if (c === "M" || !cur) { if (cur) out.push(cur); cur = { d: "", ys: [], xs: [] }; }
    const pts = [];
    if ("MLT".includes(c)) for (let i = 0; i + 1 < n.length; i += 2) { x = n[i]; y = n[i + 1]; pts.push([x, y]); }
    else if (c === "H") for (const v of n) { x = v; pts.push([x, y]); }
    else if (c === "V") for (const v of n) { y = v; pts.push([x, y]); }
    else if (c === "C") for (let i = 0; i + 5 < n.length; i += 6) { pts.push([n[i], n[i+1]], [n[i+2], n[i+3]], [n[i+4], n[i+5]]); x = n[i+4]; y = n[i+5]; }
    else if (c === "Q" || c === "S") for (let i = 0; i + 3 < n.length; i += 4) { pts.push([n[i], n[i+1]], [n[i+2], n[i+3]]); x = n[i+2]; y = n[i+3]; }
    cur.d += c + n.map(rd).join(" ");
    for (const [px, py] of pts) { cur.xs.push(px); cur.ys.push(py); }
  }
  if (cur) out.push(cur);
  for (const s of out) { s.b = [Math.min(...s.xs), Math.min(...s.ys), Math.max(...s.xs), Math.max(...s.ys)]; s.cy = (s.b[1] + s.b[3]) / 2; }
  return out;
}
function split(svg, L) {
  const S = [];
  for (const [, d, fill] of svg.matchAll(/<path\b[^>]*\bd="([^"]+)"[^>]*?fill="([^"]*)"/g)) for (const s of subs(d)) { s.fill = fill; S.push(s); }
  if (!S.length) return [];
  const lo = Math.min(...S.map(s => s.b[1])), hi = Math.max(...S.map(s => s.b[3]));
  let C = Array.from({ length: L }, (_, k) => lo + (hi - lo) * (k + .5) / L), G;
  for (let it = 0; it < 3; it++) {
    G = C.map(() => []);
    for (const s of S) { let k = 0; C.forEach((c, i) => { if (Math.abs(s.cy - c) < Math.abs(s.cy - C[k])) k = i; }); G[k].push(s); }
    G = G.filter(g => g.length);
    C = G.map(g => { const t = g.slice().sort((a, b) => (b.b[3] - b.b[1]) - (a.b[3] - a.b[1])).slice(0, Math.max(1, g.length >> 1)); return t.reduce((a, s) => a + s.cy, 0) / t.length; });
  }
  return G.sort((a, b) => Math.min(...a.map(s => s.b[1])) - Math.min(...b.map(s => s.b[1]))).map(g => {
    const b = [Math.min(...g.map(s => s.b[0])) - 1, Math.min(...g.map(s => s.b[1])) - 1, Math.max(...g.map(s => s.b[2])) + 1, Math.max(...g.map(s => s.b[3])) + 1].map(rd);
    const byFill = {}; for (const s of g) (byFill[s.fill] = byFill[s.fill] || []).push(s.d);
    const w = rd(b[2] - b[0]), h = rd(b[3] - b[1]);
    return { b, svg: `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="${b[0]} ${b[1]} ${w} ${h}">` +
      Object.entries(byFill).map(([f, ds]) => `<path fill="${f}" d="${ds.join("")}"/>`).join("") + "</svg>" };
  });
}
const out = { texts: [], left: [] }; let used = 0;
for (const fid of FRAMES) {
  const f = await figma.getNodeByIdAsync(fid); if (!f) continue;
  let pg = f; while (pg.type !== "PAGE") pg = pg.parent; if (figma.currentPage !== pg) await figma.setCurrentPageAsync(pg);
  const fb = f.absoluteBoundingBox;
  const texts = f.findAllWithCriteria({ types: ["TEXT"] }).filter(t => { for (let p = t; p && p !== f; p = p.parent) if (p.visible === false) return false; return true; });
  for (const t of texts) {
    if (SKIP.has(t.id)) continue;
    if (used > BUDGET) { out.left.push(t.id); continue; }
    const bytes = await t.exportAsync({ format: "SVG", svgOutlineText: true });
    let svg = ""; for (let i = 0; i < bytes.length; i += 8192) svg += String.fromCharCode(...bytes.subarray(i, i + 8192));
    const bb = t.absoluteRenderBounds || t.absoluteBoundingBox;
    const fs = typeof t.fontSize === "number" ? t.fontSize : 16;
    const lh = t.lineHeight && t.lineHeight !== figma.mixed && t.lineHeight.unit === "PIXELS" ? t.lineHeight.value
      : t.lineHeight && t.lineHeight !== figma.mixed && t.lineHeight.unit === "PERCENT" ? fs * t.lineHeight.value / 100 : fs * 1.2;
    const rows = t.characters.split("\n").filter(s => s.trim());
    const L = Math.max(rows.length, Math.round(t.absoluteBoundingBox.height / lh), 1);
    const lines = split(svg, L).map((ln, i) => ({ text: rows.length === L ? rows[i] : "", box: [rd(bb.x - fb.x + ln.b[0]), rd(bb.y - fb.y + ln.b[1]), rd(ln.b[2] - ln.b[0]), rd(ln.b[3] - ln.b[1])], svg: ln.svg }));
    used += lines.reduce((a, l) => a + l.svg.length, 0);
    out.texts.push({ frame: f.name, id: t.id, name: t.name, characters: t.characters, group: t.parent !== f ? t.parent.name : null, lines });
  }
}
return out;
