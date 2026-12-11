/* read-frames.js: read approved ad frames out of Figma, for `adkit.py figma-sync`.
 *
 * Run through the Figma connector's use_figma tool (Plugin API). READ-ONLY: it changes nothing.
 * Save the returned JSON as <job>/figma-frames.json, then run
 *     python3 adkit.py figma-sync <job>            # report only
 *     python3 adkit.py figma-sync <job> --apply    # write the changes into storyboard.json
 *
 * Which frames: every FRAME on PAGE (at any depth, e.g. inside an "R01" board frame) whose name
 * contains a size like "300x250" and starts with PREFIX when given (e.g. "Option 2"), skipping frames
 * nested inside another size frame; or the explicit ids in FRAMES.
 * The size comes from the frame name, falling back to the frame's own width x height.
 *
 * For each frame it returns every visible layer: id, name, type, box relative to the frame
 * [x, y, w, h], and for text the characters plus per-run weight, size, line height and
 * letter spacing; for images the image hash (a changed hash means the asset needs re-exporting).
 * Groups with no text or image inside (logos, icons) are one "graphic" layer; their vectors aren't listed.
 *
 * SCENES (optional): a frame whose name adds a time after the size, like "300x250 @ 1.5s", is a scene: a
 * still of that moment in the animation. Scenes are returned under `scenes` (not `frames`) and read by
 * `adkit.py figma-scenes`, which turns them into entrance times, directions and push moves.
 * Layers named like a storyboard element id (logo, headline, box, plate-1...) are matched
 * by name; everything else falls back to the figmaNode ids already in storyboard.json.
 * One call per page (the Plugin API reloads the file on every page switch).
 */
const PAGE = "PAGE_ID";       // page holding the size frames, e.g. "0:1"
const PREFIX = "";            // optional frame-name prefix, e.g. "Option 2"
const FRAMES = [];            // optional explicit frame ids; overrides PAGE scan when non-empty

const page = await figma.getNodeByIdAsync(PAGE);
await figma.setCurrentPageAsync(page);
const SIZE_RE = /(\d{2,4})\s*[x×]\s*(\d{2,4})/;
let frames = FRAMES.length
  ? (await Promise.all(FRAMES.map(id => figma.getNodeByIdAsync(id)))).filter(Boolean)
  : page.findAllWithCriteria({ types: ["FRAME", "COMPONENT"] })
      .filter(n => SIZE_RE.test(n.name) && n.name.startsWith(PREFIX));
const isSize = n => n && (n.type === "FRAME" || n.type === "COMPONENT") && SIZE_RE.test(n.name);
frames = frames.filter(f => { for (let a = f.parent; a && a.type !== "PAGE"; a = a.parent) if (isSize(a)) return false; return true; });

const r1 = v => Math.round(v * 10) / 10;
const color = p => p && p.type === "SOLID"
  ? "#" + [p.color.r, p.color.g, p.color.b].map(c => Math.round(c * 255).toString(16).padStart(2, "0")).join("") : null;

function textInfo(t) {
  const segs = t.getStyledTextSegments(["fontName", "fontWeight", "fontSize", "lineHeight", "letterSpacing", "fills", "textDecoration"]);
  return {
    characters: t.characters,
    align: t.textAlignHorizontal,
    autoResize: t.textAutoResize,
    runs: segs.map(s => ({
      text: s.characters, family: s.fontName.family, style: s.fontName.style, weight: s.fontWeight,
      size: s.fontSize,
      lineHeight: s.lineHeight.unit === "AUTO" ? null : (s.lineHeight.unit === "PIXELS" ? { px: s.lineHeight.value } : { pct: s.lineHeight.value }),
      letterSpacing: s.letterSpacing.unit === "PIXELS" ? { px: s.letterSpacing.value } : { pct: s.letterSpacing.value },
      color: color((s.fills || [])[0]),
    })),
  };
}

const out = { page: PAGE, frames: {}, scenes: {} };
const SCENE_RE = /@\s*(\d+(?:\.\d+)?)\s*s?\b/;
for (const f of frames) {
  const m = f.name.match(SIZE_RE);
  const size = m ? `${m[1]}x${m[2]}` : `${Math.round(f.width)}x${Math.round(f.height)}`;
  const fb = f.absoluteBoundingBox;
  const layers = [];
  const walk = (n, depth) => {
    for (const c of n.children || []) {
      if (!c.visible) continue;
      const b = c.absoluteBoundingBox || { x: 0, y: 0, width: 0, height: 0 };
      const L = { id: c.id, name: c.name, type: c.type, depth, parent: n === f ? null : n.id,
                  box: [r1(b.x - fb.x), r1(b.y - fb.y), r1(b.width), r1(b.height)] };
      if (c.type === "TEXT") L.text = textInfo(c);
      const fills = "fills" in c && Array.isArray(c.fills) ? c.fills.filter(p => p.visible !== false) : [];
      const img = fills.find(p => p.type === "IMAGE");
      if (img) L.image = { hash: img.imageHash, scaleMode: img.scaleMode };
      else if (fills[0] && fills[0].type === "SOLID" && c.type !== "TEXT") L.fill = color(fills[0]);
      if ("cornerRadius" in c && typeof c.cornerRadius === "number" && c.cornerRadius) L.radius = c.cornerRadius;
      // a group with no text or image inside (a logo, an icon) is one graphic: don't list its vectors
      const rich = "findAll" in c && c.findAll(d => d.type === "TEXT" || ("fills" in d && Array.isArray(d.fills) && d.fills.some(p => p.type === "IMAGE"))).length > 0;
      if ("children" in c && !rich) L.graphic = true;
      layers.push(L);
      if ("children" in c && c.type !== "INSTANCE" && rich) walk(c, depth + 1);
    }
  };
  walk(f, 0);
  const rec = { id: f.id, name: f.name, w: Math.round(f.width), h: Math.round(f.height),
                background: color((f.fills || []).find(p => p.visible !== false)), layers };
  const sc = f.name.match(SCENE_RE);
  if (sc) (out.scenes[size] = out.scenes[size] || []).push(Object.assign({ t: parseFloat(sc[1]) }, rec));
  else out.frames[size] = rec;
}
for (const k in out.scenes) out.scenes[k].sort((a, b) => a.t - b.t);
return out;
