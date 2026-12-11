#!/usr/bin/env python3
"""adkit.py — package, render, validate and preview HTML5 display ads.

Usage:  python3 adkit.py new <dir> [client] [campaign] [version]   scaffold a job
        python3 adkit.py all <dir> [--gsap PATH] [--adjs PATH]      generate, package, render, validate, preview
        python3 adkit.py export <dir>                               all + docs + handoff (as the settings ask)
        python3 adkit.py apply <dir> <settings.json>                merge export settings into storyboard.json
        python3 adkit.py variants <dir>                             build every row of variants.csv/.xlsx as its own set
        python3 adkit.py video <dir> [--fps 30] [--scale 2]         MP4 + GIF of each size (after all)
        python3 adkit.py review <dir>                               add this round to the client approval page (dist/review.html)
        python3 adkit.py subset-font <dir> <font> [--wght 400:800]  subset a font to all job + variant copy
        python3 adkit.py figma-sync <dir> [snapshot] [--apply]      bring Figma frame changes (and new sizes) into storyboard.json
        python3 adkit.py figma-scenes <dir> [snapshot] [--apply]    motion from scene frames named "300x250 @ 1.5s"
        python3 adkit.py assets <dir>                               dist/ASSETS.md: images to export, 1x and 2x sizes
        python3 adkit.py generate|package|render|validate|preview|docs|handoff <dir>

If storyboard.json exists it is the single source of truth: `generate` writes sizes/<WxH>/index.html
from it (never hand-edit those), and `all` runs generate first. Otherwise campaign.json + hand-written
index.html files are used.

Campaign layout:
  campaign.json            {client, campaign, version, clickUrl, networks[], sizes[]}
  sizes/<WxH>/index.html   source page with <!--CLICKTAG--> in <head> and <!--ADJS--> before </body>
  sizes/<WxH>/*            images, svgs and font files that size uses (flat; no subfolders)
Output: dist/<network>/<name>.zip, dist/backups/<name>.jpg, dist/report.json, dist/preview.html
"""
import base64, io, json, math, mimetypes, os, re, shutil, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))

# Verified network rules (Nov 2026). Hard limits fail; everything else is a warning.
NETWORKS = {
    # kind "global": a `var clickTag = "..."` the ad server overwrites; query=True also reads ?clickTag= from the URL.
    "cm360":       {"var": "clickTag", "query": False, "hard_kb": 9.5 * 1024, "max_files": 100, "label": "Campaign Manager 360"},
    "dv360":       {"var": "clickTag", "query": False, "hard_kb": None,       "max_files": 100, "label": "Display & Video 360 (direct upload)"},
    "gam":         {"var": "clickTag", "query": False, "hard_kb": None,       "max_files": None, "label": "Google Ad Manager"},
    "google-ads":  {"var": "clickTag", "query": False, "hard_kb": 600,        "max_files": 40,  "label": "Google Ads"},
    "ttd":         {"var": "clickTAG", "query": True,  "hard_kb": None,       "max_files": None, "label": "The Trade Desk (hosted)"},
    "iab":         {"var": "clickTag", "query": True,  "hard_kb": None,       "max_files": None, "label": "Generic IAB / publisher direct"},
    "stackadapt":  {"var": "clickTag", "query": True,  "hard_kb": None,       "max_files": None, "label": "StackAdapt (IAB clickTag)",
                    "note": "StackAdapt publishes no HTML5 spec beyond the IAB clickTag; confirm size limits with the rep."},
    "amazon":      {"var": "clickTAG", "query": True,  "hard_kb": None,       "max_files": None, "label": "Amazon DSP (IAB clickTAG)",
                    "note": "Amazon DSP usually takes HTML5 as a third-party tag (CM360/Flashtalking). If Amazon hosts it, "
                            "confirm whether they need their own click API before delivery."},
    # vendor-API servers: no global click var; a manifest file sits beside index.html and their script handles exits.
    "adform":      {"kind": "adform", "var": "clickTAG", "hard_kb": None, "max_files": None, "label": "Adform",
                    "hosts": ["s1.adform.net"]},
    "flashtalking": {"kind": "flashtalking", "var": None, "hard_kb": None, "max_files": None, "label": "Flashtalking (Innovid)",
                     "hosts": ["cdn.flashtalking.com"]},
}
ADFORM_JS = "https://s1.adform.net/banners/scripts/rmb/Adform.DHTML.js"
FT_API = "https://cdn.flashtalking.com/frameworks/js/api/2/10/html5API.js"
# stand-ins used only when rendering locally, so QA never depends on a vendor CDN
VENDOR_STUBS = {
    "s1.adform.net": "window.dhtml={getVar:function(k,d){return d}};",
    "cdn.flashtalking.com": "window.FT=function(){return{applyClickTag:function(){},addEventListener:function(){}}};"
                            "FT.manifest=function(){};FT.query=function(s){return document.querySelector(s)};",
}
TARGET_KB = 200          # house target for every zip (Lavidge default since Dec 2026; mobile sizes keep 50)
MOBILE_TARGET_KB = 50    # common publisher spec for small mobile banners
MOBILE_SIZES = {"320x50", "300x50", "320x100"}
BACKUP_KB = 40           # common publisher backup-image ceiling
WARN_SECONDS, FAIL_SECONDS = 15, 30
JUNK = {".DS_Store", "Thumbs.db", "desktop.ini"}

# Export settings: storyboard.json "build" block (set by the app's Generate step). Anything missing uses these.
BUILD_DEFAULTS = {
    "border": {"enabled": True, "color": "#c8c8c8"},
    "preloader": {"enabled": False, "color": "#ffffff"},
    "loops": None,                      # None = use each sequence's own loop count; 1-3 overrides
    "backup": {"enabled": True, "kbTarget": 40, "inZip": False},
    "retina2x": False,                  # images at 2x, shown at 1x: packaging trims oversized files to exactly 2x, QA flags short ones
    "sizeTarget": {"enabled": True, "kb": 200, "mobileKb": 50},
    "webp": False,
    "engine": "gsap",
    "minify": False,
    "inject": {"enabled": False, "css": "", "js": ""},
    "handoffPackage": True,
    "outlineText": False,               # ship text as SVG outlines (no font file); for fonts not licensed for ads
    "preview": {"darkMode": False, "layout": "masonry", "labels": "dimensions", "republish": True,
                "header": {"enabled": False, "html": "", "css": ""}},
}


def _merge(base, over):
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = _merge(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out
SKIP_EXT = {".psd", ".ai", ".fig", ".sketch", ".aep", ".md", ".txt"}


def load(campaign_dir):
    sb = os.path.join(campaign_dir, "storyboard.json")
    if os.path.exists(sb):
        with open(sb) as f:
            s = json.load(f)
        c = {"client": s["client"], "campaign": s["campaign"], "version": s["version"], "clickUrl": s["clickUrl"],
             "networks": s.get("networks", ["cm360"]), "sizes": list(s["sizes"]), "storyboard": s}
    else:
        with open(os.path.join(campaign_dir, "campaign.json")) as f:
            c = json.load(f)
    for k in ("client", "campaign", "version", "networks", "sizes"):
        if not c.get(k):
            sys.exit(f"campaign.json is missing '{k}'")
    c["clickUrl"] = c.get("clickUrl") or ""      # empty = the ad server supplies the landing page (clickTag stays "")
    if c["clickUrl"] and not c["clickUrl"].startswith("https://"):
        sys.exit("clickUrl must be empty or start with https://")
    c["build"] = _merge(BUILD_DEFAULTS, (c.get("storyboard") or {}).get("build") or c.get("build"))
    bad = [n for n in c["networks"] if n not in NETWORKS]
    if bad:
        sys.exit(f"Unknown network(s) {bad}. Valid: {', '.join(NETWORKS)}")
    return c


def name_for(c, size):
    clean = lambda s: re.sub(r"[^A-Za-z0-9-]+", "", s)
    return f"{clean(c['client'])}_{clean(c['campaign'])}_{clean(c['version'])}_{size}"


def find_file(campaign_dir, explicit, candidates):
    if explicit:
        return explicit
    for p in candidates:
        if os.path.exists(p):
            return p
    sys.exit(f"Could not find any of {candidates}")


def click_snippets(net, url):
    n = NETWORKS[net]
    kind = n.get("kind", "global")
    if kind == "adform":
        head = ("<script>document.write('<script src=\"'+(window.API_URL||'" + ADFORM_JS +
                "?bv='+Math.random())+'\"><\\/script>');</script>")
        handler = ("var clickTAGvalue=dhtml.getVar('clickTAG','" + url + "'),"
                   "landingPageTarget=dhtml.getVar('landingPageTarget','_blank');"
                   "document.getElementById('ad').addEventListener('click',function(){"
                   "if(clickTAGvalue)window.open(clickTAGvalue,landingPageTarget);});")
        return head, handler
    if kind == "flashtalking":
        head = f'<script src="{FT_API}"></script>'
        handler = "var myFT=new FT();myFT.applyClickTag(document.getElementById('ad'),1);"
        return head, handler
    v = n["var"]
    head = f'<script type="text/javascript">var {v} = "{url}";</script>'
    if n["query"]:
        handler = ("document.getElementById('ad').addEventListener('click',function(){"
                   f"var m=/[?&]{v}=([^&]+)/i.exec(location.search);"
                   f"var u=m?decodeURIComponent(m[1]):window.{v};if(u)window.open(u,'_blank');}});")
    else:
        handler = ("document.getElementById('ad').addEventListener('click',function(){"
                   f"if(window.{v})window.open(window.{v},'_blank');}});")
    return head, handler


def vendor_manifest(c, net, size):
    """(filename, text) for servers that need a manifest beside index.html, else None."""
    kind = NETWORKS[net].get("kind", "global")
    w, h = map(int, size.split("x"))
    if kind == "adform":
        return "manifest.json", json.dumps({
            "version": "1.0", "title": name_for(c, size), "description": f"{c['client']} {c['campaign']} {size}",
            "width": str(w), "height": str(h), "events": {"enabled": 0, "list": {}},
            "clicktags": {"clickTAG": c["clickUrl"]}, "source": "index.html"}, indent=2)
    if kind == "flashtalking":
        return "manifest.js", "FT.manifest(" + json.dumps(
            {"filename": "index.html", "width": w, "height": h, "clickTagCount": 1}) + ");\n"
    return None


def package(campaign_dir, gsap_path=None, adjs_path=None):
    c = load(campaign_dir)
    gsap = open(find_file(campaign_dir, gsap_path, [
        os.path.join(campaign_dir, "node_modules/gsap/dist/gsap.min.js"),
        os.path.join(HERE, "node_modules/gsap/dist/gsap.min.js")])).read()

    adjs = open(find_file(campaign_dir, adjs_path, [
        os.path.join(campaign_dir, "ad.js"), os.path.join(HERE, "ad.js")])).read()
    dist = os.path.join(campaign_dir, "dist")
    shutil.rmtree(dist, ignore_errors=True)
    retina_short = {}
    css_runtime = {}
    if c["build"]["engine"] == "css":   # read each size's GSAP timeline once and write it as CSS keyframes
        rt = open(find_file(campaign_dir, None, [os.path.join(campaign_dir, "css-engine.js"), os.path.join(HERE, "css-engine.js")])).read()
        for size in c["sizes"]:
            kcss, total, loops, _ = css_motion(os.path.join(campaign_dir, "sizes", size), gsap, adjs)
            css_runtime[size] = (kcss, rt.replace("__TOTAL__", _num(round(total, 4))).replace("__LOOPS__", str(loops)))
    for net in c["networks"]:
        for size in c["sizes"]:
            src_dir = os.path.join(campaign_dir, "sizes", size)
            html = open(os.path.join(src_dir, "index.html")).read()
            if "<!--CLICKTAG-->" not in html or "<!--ADJS-->" not in html:
                sys.exit(f"{size}/index.html needs <!--CLICKTAG--> and <!--ADJS--> placeholders")
            b = c["build"]
            head, handler = click_snippets(net, c["clickUrl"])
            js = adjs
            if b["inject"]["enabled"] and b["inject"]["css"].strip():
                html = html.replace("</style>", "</style>\n<style>/* injected */\n" + b["inject"]["css"] + "\n</style>", 1)
            extra = ("\n<script>/* injected */\n" + b["inject"]["js"] + "\n</script>") if b["inject"]["enabled"] and b["inject"]["js"].strip() else ""
            if b["minify"]:
                html, js = minify_html(html), minify_js(js)
            html = html.replace("<!--CLICKTAG-->", head)
            if size in css_runtime:
                kcss, rjs = css_runtime[size]
                if b["minify"]:
                    rjs = minify_js(rjs)
                html = html.replace("</style>", "</style>\n<style>/* motion: CSS keyframes from the storyboard timeline */\n" + kcss + "\n</style>", 1)
                html = html.replace("<!--ADJS-->", f"<script>{rjs}</script>\n<script>{handler}</script>{extra}")
            else:
                html = html.replace("<!--ADJS-->",
                                    f"<script>{gsap}</script>\n<script>{js}</script>\n<script>{handler}</script>{extra}")
            name = name_for(c, size)
            out = os.path.join(dist, net, name)
            os.makedirs(out)
            with open(os.path.join(out, "index.html"), "w") as f:
                f.write(html)
            for fn in sorted(os.listdir(src_dir)):
                p = os.path.join(src_dir, fn)
                if fn == "index.html" or fn in JUNK or fn.startswith(".") or os.path.isdir(p) \
                        or os.path.splitext(fn)[1].lower() in SKIP_EXT:
                    continue
                if c["build"]["outlineText"] and fn == ((c.get("storyboard") or {}).get("style", {}).get("fontFile")):
                    continue   # outlined: the font never ships
                shutil.copy2(p, out)
            if c["build"]["retina2x"] and c.get("storyboard") and size in c["storyboard"]["sizes"]:
                short = retina_fit(out, c["storyboard"], size)
                retina_short.setdefault(size, short)
            if c["build"]["webp"]:
                html = to_webp(out, html)
                with open(os.path.join(out, "index.html"), "w") as f:
                    f.write(html)
            man = vendor_manifest(c, net, size)
            if man:
                with open(os.path.join(out, man[0]), "w") as f:
                    f.write(man[1])
            with zipfile.ZipFile(out + ".zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
                for fn in sorted(os.listdir(out)):          # files at zip root, no folder wrapper
                    z.write(os.path.join(out, fn), fn)
    if c["build"]["retina2x"]:
        with open(os.path.join(dist, "retina.json"), "w") as f:
            json.dump(retina_short, f, indent=2)
    print(f"packaged {len(c['sizes'])} sizes x {len(c['networks'])} networks -> {dist}")


def image_needs(sb, size):
    """{filename: (w, h) in CSS px it is displayed at} for one size; the largest box wins when a file is reused."""
    need = {}
    spec = sb["sizes"][size]
    for e in spec["elements"].values():
        if "src" in e and not e["src"].lower().endswith(".svg"):   # vectors need no 2x export
            w, h = e["box"][2], e["box"][3]
            pw, ph = need.get(e["src"], (0, 0))
            need[e["src"]] = (max(pw, w), max(ph, h))
    bg = sb.get("style", {}).get("backgroundImage")
    if bg:
        W, H = map(int, size.split("x"))
        need[bg] = (W, H)
    return need


def retina_fit(folder, sb, size):
    """Trim images over 2x their display size to exactly 2x (lighter files, same sharpness); list those under 2x.
    Returns [(file, have_w, have_h, need_w, need_h)] for images that are short of 2x."""
    from PIL import Image
    import math
    short = []
    for fn, (w, h) in image_needs(sb, size).items():
        p = os.path.join(folder, fn)
        if not os.path.exists(p) or os.path.splitext(fn)[1].lower() not in (".png", ".jpg", ".jpeg", ".webp"):
            continue
        im = Image.open(p)
        nw, nh = math.ceil(w * 2), math.ceil(h * 2)
        if im.width < nw * 0.98 or im.height < nh * 0.98:
            short.append((fn, im.width, im.height, nw, nh))
        elif im.width > nw * 1.05 and im.height > nh * 1.05:
            pal = im.mode == "P"
            im2 = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB").resize((nw, nh), Image.LANCZOS)
            if fn.lower().endswith((".jpg", ".jpeg")):
                im2.convert("RGB").save(p, "JPEG", quality=85, optimize=True, progressive=True)
            elif pal:
                im2.quantize(256, method=Image.FASTOCTREE).save(p, optimize=True)
            else:
                im2.save(p, optimize=True)
    return short


def asset_list(campaign_dir):
    """dist/ASSETS.md: every image each size needs, at 1x and 2x, for exporting from Figma."""
    c = load(campaign_dir)
    sb = c.get("storyboard")
    if not sb:
        return
    from PIL import Image
    import math
    L = [f"# Image exports: {sb['client']} {sb['campaign']} {sb['version']}", "",
         "Export each image from Figma at **2x** and save it in `sizes/<size>/` under the file name below.",
         "The build shows it at the 1x size; anything larger than 2x is trimmed when packaging.", "",
         "| Size | File | Figma layer | Shown at (1x) | Export at (2x) | Now |", "|---|---|---|---|---|---|"]
    for size, spec in sb["sizes"].items():
        nodes = {e["src"]: e.get("figmaNode", "") for e in spec["elements"].values() if "src" in e}
        for fn, (w, h) in image_needs(sb, size).items():
            p = os.path.join(campaign_dir, "sizes", size, fn)
            have = ""
            if os.path.exists(p):
                im = Image.open(p)
                ratio = min(im.width / w, im.height / h)
                have = f"{im.width} x {im.height} ({ratio:.1f}x)"
            L.append(f"| {size} | {fn} | {nodes.get(fn, '(background)')} | {_num(w)} x {_num(h)} | "
                     f"{math.ceil(w * 2)} x {math.ceil(h * 2)} | {have or 'missing'} |")
    os.makedirs(os.path.join(campaign_dir, "dist"), exist_ok=True)
    with open(os.path.join(campaign_dir, "dist", "ASSETS.md"), "w") as f:
        f.write("\n".join(L) + "\n")
    print(f"asset list -> {os.path.join(campaign_dir, 'dist', 'ASSETS.md')}")


def minify_html(html):
    """Light, safe minification of our own markup and CSS (GSAP is already minified)."""
    keep = ("<!--CLICKTAG-->", "<!--ADJS-->")
    html = re.sub(r"<!--(?!CLICKTAG-->|ADJS-->)[\s\S]*?-->", "", html)
    def css(m):
        body = re.sub(r"/\*[\s\S]*?\*/", "", m.group(2))
        body = re.sub(r"\s+", " ", body)
        body = re.sub(r"\s*([{};:,>])\s*", r"\1", body).replace(";}", "}")
        return m.group(1) + body.strip() + m.group(3)
    html = re.sub(r"(<style[^>]*>)([\s\S]*?)(</style>)", css, html)
    html = re.sub(r">\s+<", "><", html)
    return "\n".join(line.strip() for line in html.splitlines() if line.strip())


def minify_js(js):
    """Minify with terser when Node has it (npx), else strip comments and indentation."""
    import subprocess, tempfile
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
            f.write(js)
        r = subprocess.run(["npx", "--yes", "terser", f.name, "-c", "-m"], capture_output=True, text=True, timeout=120)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except Exception:
        pass
    js = re.sub(r"/\*[\s\S]*?\*/", "", js)
    js = re.sub(r"^\s*//.*$", "", js, flags=re.M)
    return "\n".join(l.strip() for l in js.splitlines() if l.strip())


def to_webp(folder, html):
    """Convert PNG/JPG assets in a packaged folder to WebP and point the HTML at them."""
    from PIL import Image
    for fn in os.listdir(folder):
        base, ext = os.path.splitext(fn)
        if ext.lower() not in (".png", ".jpg", ".jpeg"):
            continue
        src = os.path.join(folder, fn)
        im = Image.open(src)
        im = im.convert("RGBA") if ext.lower() == ".png" else im.convert("RGB")
        im.save(os.path.join(folder, base + ".webp"), "WEBP", quality=82, method=6)
        os.remove(src)
        html = re.sub(rf'(["\'(]){re.escape(fn)}(["\')])', rf"\g<1>{base}.webp\g<2>", html)
    return html


# ---------------------------------------------------------------- CSS @keyframes engine (no GSAP in the ad)
_EXTRACT_JS = r"""() => {
  const tl = window.__ad.timeline, out = [], els = new Map(); let order = 0;
  const key = el => { if (!els.has(el)) { if (!el.id) el.id = 'k' + els.size; els.set(el, el.id); } return els.get(el); };
  const walk = (t, off) => t.getChildren(false, true, true).forEach(c => {
    const st = off + c.startTime();
    if (c instanceof gsap.core.Timeline) { walk(c, st); return; }
    const v = Object.assign({}, c.vars), from = v.startAt ? Object.assign({}, v.startAt) : null;
    const ease = typeof v.ease === 'string' ? v.ease : (c.duration() ? 'power1.out' : 'none');
    ['duration', 'ease', 'startAt', 'immediateRender', 'overwrite', 'delay', 'data', 'id'].forEach(k => delete v[k]);
    if (from) ['immediateRender', 'overwrite'].forEach(k => delete from[k]);
    c.targets().forEach(el => { if (el && el.nodeType === 1) out.push({ el: key(el), t0: st, dur: c.duration(), to: v, from, ease, order: order++ }); });
  });
  walk(tl, 0);
  const ids = {};
  els.forEach((id, el) => { ids[id] = { tag: el.tagName.toLowerCase(), cls: el.className || '' }; });
  return { tweens: out, total: tl.duration(), loops: window.__ad.loops, ids };
}"""

_DEFAULTS = {"opacity": 1.0, "x": 0.0, "y": 0.0, "scale": 1.0, "clipPath": None}


def _ease_fn(name):
    import math
    name = (name or "none").replace(" ", "")
    m = re.match(r"(power(\d)|quad|cubic|quart|quint|sine|back|expo|circ)(?:\.(in|out|inOut))?(?:\(([\d.]+)\))?$", name)
    if name in ("none", "linear") or not m:
        return lambda t: t
    fam, n, kind, arg = m.group(1), m.group(2), m.group(3) or "out", m.group(4)
    if fam.startswith("power") or fam in ("quad", "cubic", "quart", "quint"):
        p = (int(n) + 1) if n else {"quad": 2, "cubic": 3, "quart": 4, "quint": 5}[fam]
        base_in = lambda t: t ** p
    elif fam == "back":
        s = float(arg or 1.70158)
        base_in = lambda t: t * t * ((s + 1) * t - s)
    elif fam == "sine":
        base_in = lambda t: 1 - math.cos(t * math.pi / 2)
    elif fam == "expo":
        base_in = lambda t: 0 if t == 0 else 2 ** (10 * (t - 1))
    else:
        base_in = lambda t: 1 - math.sqrt(max(0.0, 1 - t * t))
    if kind == "in":
        return base_in
    if kind == "out":
        return lambda t: 1 - base_in(1 - t)
    return lambda t: base_in(2 * t) / 2 if t < 0.5 else 1 - base_in(2 * (1 - t)) / 2


# GSAP eases that a CSS cubic-bezier reproduces exactly (x linear, y the same polynomial). The inOut versions are
# split at their midpoint into an "in" half and an "out" half, which is also exact.
_BEZIER = {"power1.in": "0.3333,0,0.6667,0.3333", "power1.out": "0.3333,0.6667,0.6667,1",
           "power2.in": "0.3333,0,0.6667,0", "power2.out": "0.3333,1,0.6667,1",
           "none": "0,0,1,1", "linear": "0,0,1,1"}
_SPLIT = {"power1.inOut": ("power1.in", "power1.out"), "power2.inOut": ("power2.in", "power2.out")}


def _css_props(v):
    """GSAP vars -> our property names; autoAlpha is opacity."""
    out = {}
    for k, val in (v or {}).items():
        k2 = {"autoAlpha": "opacity", "alpha": "opacity"}.get(k, k)
        if k2 in ("opacity", "x", "y", "scale"):
            try:
                out[k2] = float(str(val).replace("px", ""))
            except ValueError:
                pass
        elif k2 == "clipPath":
            out[k2] = str(val)
    return out


def _lerp(a, b, f):
    if isinstance(a, float) or isinstance(b, float):
        return a + (b - a) * f
    na, nb = re.findall(r"-?[\d.]+", a or ""), re.findall(r"-?[\d.]+", b or "")
    if not na or len(na) != len(nb):
        return b if f >= 1 else a
    vals = iter(_num(round(float(x) + (float(y) - float(x)) * f, 3)) for x, y in zip(na, nb))
    return re.sub(r"-?[\d.]+", lambda m: next(vals), b)


def _tracks(tweens):
    """Per element, per property: segments (t0, t1, v0 or None, v1, ease, order)."""
    tr = {}
    for tw in sorted(tweens, key=lambda x: (x["t0"], x["order"])):
        to, frm = _css_props(tw["to"]), _css_props(tw["from"]) if tw["from"] else {}
        for p, v1 in to.items():
            tr.setdefault(tw["el"], {}).setdefault(p, []).append((tw["t0"], tw["t0"] + tw["dur"], frm.get(p), v1, tw["ease"], tw["order"]))
    return tr


def _value_at(segs, prop, t):
    """Value of one property at time t: the latest-started segment that has begun wins (GSAP renders in order)."""
    val = _DEFAULTS[prop]
    for t0, t1, v0, v1, ease, _ in segs:
        if t0 > t + 1e-9:
            break
        start = v0 if v0 is not None else val
        if t >= t1 - 1e-9 or t1 <= t0:
            val = v1
        else:
            f = _ease_fn(ease)((t - t0) / (t1 - t0))
            val = _lerp(start, v1, f) if start is not None else v1
    return val


def _keyframes_for(el, props, total):
    """One @keyframes block for an element: keyframes at every tween edge; eased stretches use a cubic-bezier
    when one tween drives them start to end, otherwise they are sampled every 1/30 s."""
    edges = {0.0, total}
    for segs in props.values():
        for t0, t1, *_ in segs:
            edges.update((round(t0, 4), round(t1, 4)))
    edges = sorted(e for e in edges if 0 <= e <= total + 1e-6)
    times, fns = [], {}
    for a, b in zip(edges, edges[1:]):
        if b - a < 1e-6:
            continue
        driving = [s for segs in props.values() for s in segs if s[0] < b - 1e-6 and s[1] > a + 1e-6 and s[1] > s[0]]
        eases = {s[4] for s in driving}
        exact = all(abs(s[0] - a) < 1e-4 and abs(s[1] - b) < 1e-4 for s in driving)
        times.append(a)
        one = next(iter(eases)) if len(eases) == 1 else None
        if driving and exact and one in _BEZIER:
            fns[a] = f"cubic-bezier({_BEZIER[one]})"
        elif driving and exact and one in _SPLIT:
            m = (a + b) / 2
            times.append(m)
            fns[a], fns[m] = (f"cubic-bezier({_BEZIER[k]})" for k in _SPLIT[one])
        elif driving:
            n = max(1, int(math.ceil((b - a) * 60)))
            for i in range(1, n):
                times.append(a + (b - a) * i / n)
            for i in range(n):
                fns[a + (b - a) * i / n] = "linear"
        else:
            fns[a] = "step-end"   # nothing moves: hold the value
    times.append(edges[-1])
    out = []
    prev = None
    for t in times:
        st = {p: _value_at(segs, p, t) for p, segs in props.items()}
        decl = []
        if "opacity" in st:
            decl.append(f"opacity:{_num(round(st['opacity'], 4))}")
        if any(p in st for p in ("x", "y", "scale")) and (abs(st.get("x", 0.0)) < 1e-4 and abs(st.get("y", 0.0)) < 1e-4
                                                            and abs(st.get("scale", 1.0) - 1) < 1e-6):
            decl.append("transform:none")
        elif any(p in st for p in ("x", "y", "scale")):
            decl.append(f"transform:translate({_num(round(st.get('x', 0.0), 3))}px,{_num(round(st.get('y', 0.0), 3))}px) scale({_num(round(st.get('scale', 1.0), 4))})")
        if st.get("clipPath"):
            decl.append(f"clip-path:{st['clipPath']}")
        fn = next((v for k, v in fns.items() if abs(k - t) < 1e-6), None)
        if fn and t < total - 1e-6:
            decl.append(f"animation-timing-function:{fn}")
        pct = _num(round(100 * t / total, 4)) if total else "0"
        line = f"{pct}%{{{';'.join(decl)}}}"
        if line != prev:
            out.append(line)
        prev = line
    return f"@keyframes k-{el}{{{''.join(out)}}}\n#{el}{{animation:k-{el} {_num(round(total, 4))}s linear both}}"


def css_motion(size_dir, gsap_js, adjs):
    """Run the GSAP build of one size in Chromium, read its timeline, and return (css, total, loops, html_ids)."""
    from playwright.sync_api import sync_playwright
    import tempfile
    html = open(os.path.join(size_dir, "index.html")).read()
    probe = html.replace("<!--CLICKTAG-->", "").replace("<!--ADJS-->", f"<script>{gsap_js}</script>\n<script>{adjs}</script>")
    with tempfile.NamedTemporaryFile("w", suffix=".html", dir=size_dir, delete=False) as f:
        f.write(probe)
        tmp = f.name
    try:
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch()
            except Exception:
                browser = p.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"))
            page = browser.new_page()
            page.goto("file://" + tmp)
            page.wait_for_function("window.__ad", timeout=8000)
            page.evaluate("window.__ad.timeline.pause(); 0")
            data = page.evaluate(_EXTRACT_JS)
            browser.close()
    finally:
        os.remove(tmp)
    total = data["total"]
    tr = _tracks(data["tweens"])
    css = "\n".join(_keyframes_for(el, props, total) for el, props in tr.items())
    css += "\n#ad:not(.go) *{animation-play-state:paused}"
    return css, total, data["loops"], data["ids"]


def render(campaign_dir):
    from playwright.sync_api import sync_playwright
    from PIL import Image
    c = load(campaign_dir)
    dist = os.path.join(campaign_dir, "dist")
    net = c["networks"][0]
    os.makedirs(os.path.join(dist, "backups"), exist_ok=True)
    results = {}
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:
            browser = p.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"))
        for size in c["sizes"]:
            w, h = map(int, size.split("x"))
            name = name_for(c, size)
            url = "file://" + os.path.abspath(os.path.join(dist, net, name, "index.html"))
            page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
            for host, stub in VENDOR_STUBS.items():
                if host in NETWORKS[net].get("hosts", []):
                    page.route(f"https://{host}/**", (lambda b: lambda r: r.fulfill(body=b, content_type="application/javascript"))(stub))
            errors, external = [], []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            vhosts = tuple("https://" + h + "/" for h in NETWORKS[net].get("hosts", []))
            page.on("request", lambda r: external.append(r.url) if not r.url.startswith(("file:", "data:") + vhosts) else None)
            page.goto(url)
            try:
                page.wait_for_function("window.__ad", timeout=5000)
            except Exception:
                pass
            info = page.evaluate("window.__ad ? {duration: window.__ad.duration, loops: window.__ad.loops} : null")
            page.goto(url + "?static=1")
            try:
                page.wait_for_function("window.__ad", timeout=5000)
            except Exception:
                pass
            page.wait_for_timeout(150)
            overflow = page.evaluate("""() => {
              const ad = document.getElementById('ad').getBoundingClientRect(), out = [];
              document.querySelectorAll('#ad .txt').forEach(el => {
                if (getComputedStyle(el).display === 'none') return;
                const r = document.createRange(); r.selectNodeContents(el);
                const uses = [...el.querySelectorAll('svg.outlined use')];
                let worst = 0;
                for (const q of (uses.length ? uses.map(u => u.getBoundingClientRect()) : r.getClientRects())) {
                  if (q.width < 1) continue;
                  worst = Math.max(worst, ad.left - q.left, q.right - ad.right, ad.top - q.top, q.bottom - ad.bottom);
                }
                if (worst > 0.5) out.push({ id: el.id, px: Math.round(worst) });
              });
              return out; }""")
            collisions = page.evaluate("""() => {
              const ad = document.getElementById('ad').getBoundingClientRect(), adArea = ad.width * ad.height;
              const vis = el => { const cs = getComputedStyle(el); return cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity) > 0.05; };
              const boxes = [...document.querySelectorAll('#ad [id]')].filter(el => el.parentElement && el.parentElement.closest('#ad') && vis(el))
                .map(el => ({ el, id: el.id, r: el.getBoundingClientRect(), txt: el.classList.contains('txt') }))
                .filter(b => b.r.width * b.r.height < adArea * 0.5);
              const inter = (a, b) => Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
              const out = [];
              for (const t of boxes.filter(b => b.txt)) {
                const rg = document.createRange(); rg.selectNodeContents(t.el);
                const uses = [...t.el.querySelectorAll('svg.outlined use')];
                const ink = (uses.length ? uses.map(u => u.getBoundingClientRect()) : [...rg.getClientRects()]).filter(q => q.width > 1);
                for (const o of boxes) {
                  if (o === t || o.el.contains(t.el) || t.el.contains(o.el)) continue;
                  const area = ink.reduce((s, q) => s + inter(q, o.r), 0);
                  if (area > 12) out.push({ text: t.id, other: o.id, px2: Math.round(area),
                    hard: o.txt || /logo|cta|button/i.test(o.id) });
                }
              }
              return out; }""")
            png = page.locator("#ad").screenshot()
            page.close()
            img = Image.open(io.BytesIO(png)).convert("RGB")
            jpg_path = os.path.join(dist, "backups", name + ".jpg")
            for q in (90, 85, 80, 75, 70, 65, 60, 55, 50):
                img.save(jpg_path, "JPEG", quality=q, optimize=True, progressive=True)
                if os.path.getsize(jpg_path) <= c["build"]["backup"]["kbTarget"] * 1024:
                    break
            results[size] = {"timeline": info, "errors": errors, "overflow": overflow, "collisions": collisions, "external_requests": sorted(set(external)),
                             "backup": os.path.relpath(jpg_path, dist), "backup_kb": round(os.path.getsize(jpg_path) / 1024, 1),
                             "backup_dims": list(img.size)}
        browser.close()
    if c["build"]["backup"]["inZip"]:
        for n in c["networks"]:
            for size in c["sizes"]:
                name = name_for(c, size)
                with zipfile.ZipFile(os.path.join(dist, n, name + ".zip"), "a", zipfile.ZIP_DEFLATED) as z:
                    if "backup.jpg" not in z.namelist():
                        z.write(os.path.join(dist, "backups", name + ".jpg"), "backup.jpg")
    with open(os.path.join(dist, "render.json"), "w") as f:
        json.dump(results, f, indent=2)
    print(f"rendered {len(results)} backups -> {os.path.join(dist, 'backups')}")


URL_LOAD = re.compile(r"""(?:src|href)\s*=\s*["']\s*(https?:)?//|url\(\s*["']?\s*(https?:)?//|@import|fetch\(|XMLHttpRequest""", re.I)
HARDCODED_EXIT = re.compile(r"""(?:window\.open|location\.href\s*=|location\.assign)\s*\(?\s*["']https?://""", re.I)


def vendor_checks(kind, z, names, html, w, h):
    """Packaging and click checks for ad servers with their own API (Adform, Flashtalking)."""
    f = []
    if kind == "adform":
        if "manifest.json" not in names:
            return ["manifest.json missing from the zip root (Adform rejects the upload)"]
        try:
            m = json.loads(z.read("manifest.json"))
        except ValueError:
            return ["manifest.json is not valid JSON"]
        if m.get("source") != "index.html":
            f.append(f"manifest.json source is {m.get('source')!r}; must name the main HTML file (index.html)")
        if str(m.get("width")) != str(w) or str(m.get("height")) != str(h):
            f.append(f"manifest.json size {m.get('width')}x{m.get('height')} does not match {w}x{h}")
        ct = (m.get("clicktags") or {}).get("clickTAG", "")
        if ct and not ct.startswith("https://"):
            f.append("manifest.json clicktags.clickTAG must be empty or an https:// URL")
        if "Adform.DHTML.js" not in html:
            f.append("index.html does not load Adform.DHTML.js")
        if "dhtml.getVar('clickTAG'" not in html:
            f.append("click handler does not read dhtml.getVar('clickTAG')")
    elif kind == "flashtalking":
        if "manifest.js" not in names:
            return ["manifest.js missing from the zip root (Flashtalking rejects the upload)"]
        mt = z.read("manifest.js").decode("utf-8", "replace")
        mm = re.search(r"FT\.manifest\(\s*(\{[\s\S]*\})\s*\)", mt)
        try:
            m = json.loads(mm.group(1)) if mm else None
        except ValueError:
            m = None
        if not m:
            return ["manifest.js has no readable FT.manifest({...}) call"]
        if m.get("filename") != "index.html":
            f.append(f"manifest.js filename is {m.get('filename')!r}; must be index.html")
        if m.get("width") != w or m.get("height") != h:
            f.append(f"manifest.js size {m.get('width')}x{m.get('height')} does not match {w}x{h}")
        if not m.get("clickTagCount"):
            f.append("manifest.js clickTagCount must be at least 1")
        api = re.search(r"cdn\.flashtalking\.com/frameworks/js/api/(\d+)/(\d+)/html5API\.js", html)
        if not api:
            f.append("index.html does not load Flashtalking html5API.js")
        if "applyClickTag(" not in html:
            f.append("no myFT.applyClickTag(...) exit; Flashtalking clicks will not track")
    return f


def validate(campaign_dir):
    c = load(campaign_dir)
    dist = os.path.join(campaign_dir, "dist")
    rj = os.path.join(dist, "render.json")
    rendered = json.load(open(rj)) if os.path.exists(rj) else {}
    report, any_fail = [], False
    for net in c["networks"]:
        rules = NETWORKS[net]
        for size in c["sizes"]:
            name = name_for(c, size)
            zpath = os.path.join(dist, net, name + ".zip")
            fails, warns = [], []
            z = zipfile.ZipFile(zpath)
            names = z.namelist()
            kb = os.path.getsize(zpath) / 1024
            if "index.html" not in names:
                fails.append("index.html is not at the zip root")
            if any("/" in n for n in names):
                warns.append("zip contains folders; keep assets flat at the root")
            if any(os.path.basename(n) in JUNK or n.startswith("__MACOSX") for n in names):
                fails.append("zip contains system junk files")
            if rules["max_files"] and len(names) > rules["max_files"]:
                fails.append(f"{len(names)} files; {rules['label']} allows {rules['max_files']}")
            if rules["hard_kb"] and kb > rules["hard_kb"]:
                fails.append(f"{kb:.0f} KB exceeds {rules['label']} limit of {rules['hard_kb']:.0f} KB")
            st = c["build"]["sizeTarget"]
            target = st["mobileKb"] if size in MOBILE_SIZES else st["kb"]
            if st["enabled"] and kb > target:
                warns.append(f"{kb:.0f} KB is over the {target} KB house target (some publishers will reject)")
            if "backup.jpg" in names and net == "cm360":
                warns.append("backup.jpg is inside the zip; CM360 wants backups uploaded separately")
            if any(n.lower().endswith(".webp") for n in names):
                warns.append("uses WebP images; confirm the ad server accepts .webp in HTML5 zips")
            if any(n.lower().endswith((".otf", ".ttf")) for n in names):
                warns.append("OTF/TTF fonts are not supported by Google Ads; use WOFF2 or outline text")
            html = z.read("index.html").decode("utf-8", "replace") if "index.html" in names else ""
            w, h = size.split("x")
            if not re.search(rf'<meta\s+name="ad\.size"\s+content="width={w},\s*height={h}"', html):
                fails.append(f'missing or wrong <meta name="ad.size" content="width={w},height={h}">')
            kind = rules.get("kind", "global")
            if kind == "global":
                v = rules["var"]
                m = re.search(rf'\bvar\s+{v}\s*=\s*"([^"]*)"', html)
                if not m:
                    fails.append(f'no global `var {v} = "..."` in index.html')
                elif m.group(1) and not m.group(1).startswith("https://"):   # empty is fine: the ad server fills it
                    fails.append(f"{v} value must be empty or an https:// URL")
                if f"window.{v}" not in html:
                    fails.append(f"click handler does not use window.{v}")
            else:
                fails += vendor_checks(kind, z, names, html, int(w), int(h))
            if rules.get("note"):
                warns.append(rules["note"])
            body = re.sub(r"/\*!?[\s\S]*?\*/", "", html)  # ignore license comments
            if HARDCODED_EXIT.search(body):
                fails.append("hard-coded landing URL in a click handler; use the click tag")
            for mm in URL_LOAD.finditer(body):
                frag = body[mm.start():mm.start() + 80]
                if "s0.2mdn.net" not in frag and not any(hh in frag for hh in rules.get("hosts", [])):
                    fails.append(f"external request: {frag.strip()[:60]}…")
                    break
            if "fonts.googleapis" in html:
                fails.append("loads Google Fonts at runtime; self-host the font instead")
            if re.search(r"\b(localStorage|sessionStorage)\b", body):
                fails.append("uses localStorage/sessionStorage (CM360 rejects these)")
            rp = os.path.join(dist, "retina.json")
            if c["build"]["retina2x"] and os.path.exists(rp):
                for fn, hw, hh, nw, nh in json.load(open(rp)).get(size, []):
                    warns.append(f"retina: {fn} is {hw} x {hh}; export it at {nw} x {nh} (2x) or it will look soft on high-density screens")
            sbk = c.get("storyboard")
            if sbk and size in sbk["sizes"]:
                missing = missing_glyphs(campaign_dir, sbk, size)
                if missing:
                    fails.append("font subset lacks characters " + "".join(sorted(missing)) +
                                 " (text falls back to another font); run `adkit.py subset-font`")
            r = rendered.get(size)
            if r:
                if r["errors"]:
                    fails.append("console errors: " + "; ".join(r["errors"])[:200])
                seen = set()
                for o in r.get("collisions", []):
                    key = tuple(sorted((o["text"], o["other"])))
                    if key in seen:
                        continue
                    seen.add(key)
                    if o["hard"]:   # text over photos/illustrations is usually intended; transparent image corners make those noisy
                        fails.append(f"text '{o['text']}' collides with '{o['other']}' at the end frame ({o['px2']} px²)")
                for o in r.get("overflow", []):
                    fails.append(f"text '{o['id']}' runs {o['px']}px outside the ad at the end frame; shorten, shrink or re-wrap it")
                if r["external_requests"]:
                    fails.append("network requests at runtime: " + ", ".join(r["external_requests"])[:200])
                t = r["timeline"]
                if not t:
                    fails.append("timeline did not start (window.__ad missing)")
                else:
                    if t["duration"] > FAIL_SECONDS:
                        fails.append(f"animation runs {t['duration']:.1f}s; limit is {FAIL_SECONDS}s")
                    elif t["duration"] > WARN_SECONDS:
                        warns.append(f"animation runs {t['duration']:.1f}s; The Trade Desk and many publishers cap at {WARN_SECONDS}s")
                    if t["loops"] > 3:
                        fails.append("more than 3 loops")
                bk = c["build"]["backup"]["kbTarget"]
                if r["backup_kb"] > bk:
                    warns.append(f"backup image is {r['backup_kb']} KB (target {bk} KB)")
                if r["backup_dims"] != [int(w), int(h)]:
                    fails.append(f"backup image is {r['backup_dims']}, expected {size}")
            else:
                warns.append("not rendered; run `adkit.py render` for timing and backup checks")
            status = "fail" if fails else ("pass-with-warnings" if warns else "pass")
            any_fail |= bool(fails)
            report.append({"network": net, "size": size, "zip": os.path.relpath(zpath, dist), "kb": round(kb, 1),
                           "files": len(names), "seconds": (r or {}).get("timeline", {}) and r["timeline"]["duration"],
                           "status": status, "fails": fails, "warnings": warns})
    with open(os.path.join(dist, "report.json"), "w") as f:
        json.dump(report, f, indent=2)
    for row in report:
        secs = f"{row['seconds']:.1f}s" if row["seconds"] else "  ? "
        print(f"{row['status']:<19} {row['network']:<10} {row['size']:<9} {row['kb']:>6} KB  {secs}")
        for msg in row["fails"]:
            print("    FAIL", msg)
        for msg in row["warnings"]:
            print("    warn", msg)
    return not any_fail


def preview(campaign_dir):
    c = load(campaign_dir)
    dist = os.path.join(campaign_dir, "dist")
    net = c["networks"][0]
    rp = os.path.join(dist, "report.json")
    report = json.load(open(rp)) if os.path.exists(rp) else []
    cards = []
    for size in c["sizes"]:
        w, h = map(int, size.split("x"))
        folder = os.path.join(dist, net, name_for(c, size))
        html = open(os.path.join(folder, "index.html")).read()
        for fn in os.listdir(folder):
            if fn == "index.html":
                continue
            mime = mimetypes.guess_type(fn)[0] or "application/octet-stream"
            data = base64.b64encode(open(os.path.join(folder, fn), "rb").read()).decode()
            html = re.sub(rf'(["\'(]){re.escape(fn)}(["\')])', rf"\g<1>data:{mime};base64,{data}\g<2>", html)
        rows = [r for r in report if r["size"] == size]
        badges = "".join(f'<span class="b {r["status"]}">{r["network"]}: {r["status"]} · {r["kb"]} KB</span>' for r in rows)
        lbl = {"dimensions": size, "filename": name_for(c, size), "none": ""}.get(c["build"]["preview"]["labels"], size)
        cards.append(f'''<figure><figcaption><strong>{lbl}</strong>
<button onclick="var f=this.closest('figure').querySelector('iframe');f.srcdoc=f.srcdoc">Replay</button></figcaption>
<iframe width="{w}" height="{h}" scrolling="no" sandbox="allow-scripts allow-popups" srcdoc="{html.replace('&', '&amp;').replace('"', '&quot;')}"></iframe>
<div>{badges}</div></figure>''')
    title = f"{c['client']} {c['campaign']} {c['version']} — display ads"
    pv = c["build"]["preview"]
    layout_css = {"masonry": "main{display:flex;flex-wrap:wrap;gap:28px;align-items:flex-start}",
                  "rows": "main{display:flex;flex-direction:column;gap:28px;align-items:flex-start}",
                  "grid": "main{display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:28px;align-items:start}"}.get(pv["layout"], "")
    dark = ("body{background:#141414;color:#eee} p{color:#aaa} figure{background:#222;box-shadow:none}"
            " button{background:#333;color:#eee;border:1px solid #555}") if pv["darkMode"] else ""
    header = (pv["header"]["html"] if pv["header"]["enabled"] else "")
    header_css = (pv["header"]["css"] if pv["header"]["enabled"] else "")
    page = f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{title}</title>
<style>body{{font:14px/1.4 system-ui,sans-serif;margin:32px;color:#1d1d1f;background:#f5f5f4}}
h1{{font-size:20px;margin:0 0 4px}} p{{margin:0 0 24px;color:#555}}
main{{display:flex;flex-wrap:wrap;gap:28px;align-items:flex-start}}
figure{{margin:0;background:#fff;padding:14px;border-radius:8px;box-shadow:0 1px 3px #0002}}
figcaption{{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;gap:16px}}
iframe{{border:0;display:block}} button{{font:inherit;padding:3px 10px;cursor:pointer}}
.b{{display:inline-block;margin:8px 6px 0 0;padding:2px 8px;border-radius:10px;font-size:12px;background:#e7f5ea}}
.b.pass-with-warnings{{background:#fff4d6}} .b.fail{{background:#fde2e1}}
{layout_css} {dark} {header_css}</style></head>
<body>{header}<h1>{title}</h1><p>Click-through: {c['clickUrl'] or 'set by the ad server (clickTag)'} · Built for: {", ".join(NETWORKS[n]["label"] for n in c["networks"])}</p>
<main>{"".join(cards)}</main></body></html>'''
    out = os.path.join(dist, "preview.html")
    open(out, "w").write(page)
    print(f"preview -> {out}")


# ---------------------------------------------------------------- storyboard -> HTML
CROP_TO_ANIM = {"top": "down", "bottom": "up", "left": "right", "right": "left"}


def _num(v):
    return ("%g" % v) if isinstance(v, (int, float)) else str(v)


def generate(campaign_dir):
    c = load(campaign_dir)
    sb = c.get("storyboard")
    if not sb:
        print("no storyboard.json; skipping generate")
        return
    st = sb["style"]
    for size, spec in sb["sizes"].items():
        w, h = size.split("x")
        seq = sb["sequences"][spec["sequence"]]
        els = spec["elements"]
        css, body = [], []

        def attrs(eid, beat=None):
            e = els[eid]
            anim = e.get("anim") or (beat or {}).get("anim") or "fade"
            dist = e.get("dist")
            if anim == "slide-from-crop":
                if e.get("crop"):
                    anim, dist = CROP_TO_ANIM[e["crop"]], dist if dist is not None else 70
                else:
                    anim = "fade"
            a = f' data-anim="{anim}"'
            if dist is not None:
                a += f' data-dist="{_num(dist)}"'
            if beat is not None:
                a += f' data-at="{_num(beat["at"])}"'
                if e.get("startY"):
                    a += f' data-start-y="{_num(e["startY"])}"'
                moves = [f"{_num(t)}:{_num(y)}" for t, y in zip(beat.get("pushes", []), e.get("pushY", [])) if y is not None]
                if moves:
                    a += f' data-move="{", ".join(moves)}"'
            return a

        def element(eid, beat=None, indent="  "):
            e = els[eid]
            cls = ' class="persist"' if beat is not None else ""
            if "src" in e:
                x, y, bw, bh = e["box"]
                css.append(f"  #{eid} {{ left: {_num(x)}px; top: {_num(y)}px; width: {_num(bw)}px; height: {_num(bh)}px; }}")
                if e.get("extraCss"):
                    css.append(f"  #{eid} {{ {e['extraCss']} }}")
                return f'{indent}<img id="{eid}"{cls} src="{e["src"]}" alt=""{attrs(eid, beat)}>'
            css.append(f"  #{eid} {{ {e['css']} }}")
            if e.get("bold"):
                css.append(f"  #{eid} b {{ font-weight: {e['bold']}; }}")
            if e.get("extraCss"):
                css.append(f"  #{eid} {{ {e['extraCss']} }}")
            tag = e.get("tag", "p")
            return f'{indent}<{tag} id="{eid}" class="{'txt persist' if beat is not None else 'txt'}"{attrs(eid, beat)}>{e["text"]}</{tag}>'

        for beat in seq.get("beats", []):
            body.append(element(beat["el"], beat))
        for fi_, fr in enumerate(seq.get("frames", []), 1):
            inner = [element(eid, None, "    ") for eid in fr.get("elements", [])]
            body.append(f'  <div class="frame" id="f{fi_}" data-hold="{_num(fr["hold"])}">' + ("\n" + "\n".join(inner) + "\n  " if inner else "") + "</div>")
        kf = spec.get("keyframes")          # key frame mode: one state per Figma key frame, layers matched by name
        holds_attr = ""
        if kf:
            holds_attr = f' data-holds="{",".join(_num(h) for h in kf["holds"])}"'
            for lay in kf["layers"]:
                first = next(st for st in lay["frames"] if st)
                x, y, bw, bh = first[:4]
                css.append(f"  #{lay['id']} {{ left: {_num(x)}px; top: {_num(y)}px; width: {_num(bw)}px; height: {_num(bh)}px; }}")
                states = json.dumps([[round(v, 1) for v in st[:4]] + ([st[4]] if len(st) > 4 and st[4] != 1 else []) if st else None for st in lay["frames"]], separators=(",", ":"))
                body.append(f'  <img id="{lay["id"]}" class="kf" src="{lay["src"]}" alt="" data-kf=\'{states}\'>')

        b = c["build"]
        border_css = (f'  #ad::after {{ content: ""; position: absolute; inset: 0; border: 1px solid {b["border"]["color"]}; pointer-events: none; z-index: 10; }}'
                      if b["border"]["enabled"] else "")
        loops = b["loops"] or seq.get("loops", 1)
        pre_css, pre_html = "", ""
        if b["preloader"]["enabled"]:
            pre_css = ("  #preloader { position: absolute; left: 50%; top: 50%; width: 22px; height: 22px; margin: -11px 0 0 -11px; z-index: 20;"
                       f" border-radius: 50%; border: 3px solid {b['preloader']['color']}33; border-top-color: {b['preloader']['color']};"
                       " animation: adspin .8s linear infinite; }\n  @keyframes adspin { to { transform: rotate(360deg); } }")
            pre_html = '<div id="preloader" aria-hidden="true"></div>\n'
        size_dir = os.path.join(campaign_dir, "sizes", size)
        has = lambda fn: bool(fn) and os.path.exists(os.path.join(size_dir, fn))
        font_css = (f'  @font-face {{ font-family: "OS"; src: url("{st["fontFile"]}") format("woff2"); font-weight: {st["fontWeights"]}; font-display: block; }}\n'
                    if has(st.get("fontFile")) else "")
        bg_img = (f' url("{st["backgroundImage"]}") 0 0 / {w}px {h}px no-repeat' if has(st.get("backgroundImage")) else "")
        aria = sb.get("ariaLabel", {})
        aria = aria.get(spec["sequence"], "") if isinstance(aria, dict) else aria
        html = f"""<!DOCTYPE html>
<!-- GENERATED from storyboard.json by adkit.py. Do not edit by hand: change storyboard.json and run `python3 adkit.py all .` -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="ad.size" content="width={w},height={h}">
<title>{sb['client']}_{sb['campaign']}_{sb['version']}_{size}</title>
<!--CLICKTAG-->
<style>
{font_css}  html, body {{ margin: 0; padding: 0; }}
  #ad {{ position: relative; width: {w}px; height: {h}px; overflow: hidden; cursor: pointer; visibility: hidden;
        background: {st['backgroundColor']}{bg_img}; color: {st['color']}; font-family: {st['fontFamily']}; }}
{border_css}
  .frame {{ position: absolute; inset: 0; }}
  #ad img {{ position: absolute; display: block; }}
  .txt {{ position: absolute; margin: 0; }}
{pre_css}
{chr(10).join(css)}
</style>
</head>
<body data-loops="{loops}">
{pre_html}<div id="ad" role="link" aria-label="{aria}"{holds_attr}>
{chr(10).join(body)}
</div>
<!--ADJS-->
</body>
</html>
"""
        out = os.path.join(campaign_dir, "sizes", size)
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, "index.html"), "w") as f:
            f.write(html)
    print(f"generated {len(sb['sizes'])} sizes from storyboard.json")


# ---------------------------------------------------------------- docs + handoff
MOTION_WORDS = {"down": "slides down from above", "up": "slides up from below", "left": "slides in from the right",
                "right": "slides in from the left", "fade": "fades in", "land": "lands (scales down and settles)",
                "pop": "pops in", "scale": "scales up", "wipe": "wipes in", "none": "appears"}


def docs(campaign_dir):
    """Write dist/STORYBOARD.md and key-frame strips (dist/storyboard/*.png) from storyboard.json."""
    from playwright.sync_api import sync_playwright
    from PIL import Image
    c = load(campaign_dir)
    sb = c.get("storyboard")
    if not sb:
        print("no storyboard.json; skipping docs")
        return
    dist = os.path.join(campaign_dir, "dist")
    img_dir = os.path.join(dist, "storyboard")
    shutil.rmtree(img_dir, ignore_errors=True)
    os.makedirs(img_dir, exist_ok=True)
    rp = os.path.join(dist, "report.json")
    report = {r["size"]: r for r in json.load(open(rp))} if os.path.exists(rp) else {}
    net = c["networks"][0]

    def beat_times(seq):
        ts = [b["at"] + 0.6 for b in seq.get("beats", [])]
        t = 0
        for fr in seq.get("frames", []):
            if fr.get("elements"):
                ts.append(t + 0.6)
            t += 0.55 + fr["hold"] + 0.35
        out = []
        for x in sorted(round(v, 2) for v in ts):   # keep the later of two moments closer than 0.3s
            if out and x - out[-1] < 0.3:
                out[-1] = x
            else:
                out.append(x)
        return out

    L = []
    L.append(f"# {sb.get('clientName', sb['client'])}: {sb.get('campaignName', sb['campaign'])} ({sb['version']})\n")
    L.append("Generated from `storyboard.json`. That file is the single source of truth: edit it, then run `python3 adkit.py all .` "
             "in `source/` to rebuild every size.\n")
    L.append("| | |\n|---|---|")
    L.append(f"| Job | {sb.get('job', '')} |")
    L.append(f"| Figma | [{sb['figma']['file'].rsplit('/', 1)[-1]}]({sb['figma']['file']}) |")
    L.append(f"| Click-through | {sb['clickUrl'] or 'set by the ad server (clickTag)'} |")
    L.append(f"| Ad server | {', '.join(NETWORKS[n]['label'] for n in c['networks'])} |")
    L.append(f"| Sizes | {', '.join(sb['sizes'])} |")
    L.append(f"| Motion engine | {sb['engine']['motion']}, GSAP {sb['engine']['gsap']}"
             + (" (delivered as CSS keyframes: no GSAP in the ads)" if c["build"]["engine"] == "css" else "") + " |\n")

    for name, seq in sb["sequences"].items():
        sizes = [s for s, v in sb["sizes"].items() if v["sequence"] == name]
        L.append(f"## Sequence: {name} ({', '.join(sizes)})\n")
        L.append(seq.get("description", "") + "\n")
        L.append(f"Plays {seq.get('loops', 1)}x. Every entrance takes 0.55 s.\n")
        L.append("| Time | Element | Motion | Notes |\n|---:|---|---|---|")
        rows = []
        for b in seq.get("beats", []):
            mv = b["anim"].replace("slide-from-crop", "slides in from its cropped edge")
            note = b.get("note", "")
            if b.get("pushes"):
                note = (note + "; " if note else "") + "pushed at " + ", ".join(f"{p:g}s" for p in b["pushes"])
            rows.append((b["at"], b["el"], MOTION_WORDS.get(mv, mv), note))
        t = 0
        for i, fr in enumerate(seq.get("frames", [])):
            for el in fr.get("elements", []):
                rows.append((t, el, "slides up from below", f"frame {i + 1}; holds {fr['hold']:g}s" + ("" if i == len(seq["frames"]) - 1 else ", then fades out")))
            t += 0.55 + fr["hold"] + (0 if i == len(seq["frames"]) - 1 else 0.35)
        rows.append((t, "(end)", "stops on the end frame", f"total {t:.1f}s"))
        for r in sorted(rows, key=lambda r: r[0]):
            L.append(f"| {r[0]:.2f}s | {r[1]} | {r[2]} | {r[3]} |")
        L.append("")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        for size, spec in sb["sizes"].items():
            seq = sb["sequences"][spec["sequence"]]
            w, h = map(int, size.split("x"))
            html = os.path.abspath(os.path.join(dist, net, name_for(c, size), "index.html"))
            page = browser.new_page(viewport={"width": w, "height": h})
            page.goto("file://" + html)
            page.wait_for_timeout(300)
            dur = page.evaluate("window.__ad.duration")
            times = [t for t in beat_times(seq) if t < dur] + [dur]
            shots = []
            for t in times:
                page.evaluate(f"window.__ad.timeline.pause(); window.__ad.timeline.seek({t}); 0")
                page.wait_for_timeout(30)
                shots.append(Image.open(io.BytesIO(page.locator("#ad").screenshot())).convert("RGB"))
            page.close()
            gap, horiz = 10, w <= h * 2
            if horiz:
                sheet = Image.new("RGB", (len(shots) * (w + gap) - gap, h), "white")
                for i, im in enumerate(shots): sheet.paste(im, (i * (w + gap), 0))
            else:
                sheet = Image.new("RGB", (w, len(shots) * (h + gap) - gap), "white")
                for i, im in enumerate(shots): sheet.paste(im, (0, i * (h + gap)))
            sheet.save(os.path.join(img_dir, f"{size}.jpg"), quality=82, optimize=True, progressive=True)
            r = report.get(size, {})
            L.append(f"## {size}\n")
            L.append(f"Figma frame `{spec.get('figmaNode', '')}` · sequence **{spec['sequence']}** · "
                     f"{r.get('kb', '?')} KB zipped · {dur:.1f} s\n")
            L.append(f"![{size} key frames at {', '.join(f'{t:g}s' for t in times)}](storyboard/{size}.jpg)\n")
            L.append(f"Key frames at {', '.join(f'{t:g}s' for t in times)}.\n")
            L.append("| Element | Content | Position (x, y, w, h) | Size-specific motion |\n|---|---|---|---|")
            for eid, e in spec["elements"].items():
                content = e.get("src") or re.sub(r"<[^>]+>", " ", e.get("text", "")).replace("&nbsp;", " ")
                content = re.sub(r"\s+", " ", content).strip()
                pos = ", ".join(_num(v) for v in e["box"]) if "box" in e else re.sub(r"\s+", " ", " ".join(
                    m for m in re.findall(r"(?<![-\w])(?:left|top|width|height): [^;]+", e.get("css", ""))))
                motion = []
                if e.get("crop"): motion.append(f"cropped {e['crop']}, enters from there")
                if e.get("anim"): motion.append(f"anim {e['anim']}")
                if e.get("dist") is not None: motion.append(f"{_num(e['dist'])}px travel")
                if e.get("startY"): motion.append(f"starts {_num(-e['startY'])}px higher")
                if e.get("pushY"): motion.append("push offsets " + ", ".join("skip" if v is None else f"{_num(v)}px" for v in e["pushY"]))
                if e.get("note"): motion.append(e["note"])
                L.append(f"| {eid} | {content} | {pos} | {'; '.join(motion)} |")
            L.append("")
        browser.close()

    L.append("## Changelog\n")
    for ch in sb.get("changelog", []):
        L.append(f"**{ch['version']}** ({ch['date']})\n")
        for line in ch["changes"]:
            L.append(f"- {line}")
        L.append("")
    if sb.get("assets"):
        L.append("## Assets\n")
        for k, v in sb["assets"].items():
            L.append(f"- **{k}**: {v}")
        L.append("")
    with open(os.path.join(dist, "STORYBOARD.md"), "w") as f:
        f.write("\n".join(L))
    print(f"docs -> {os.path.join(dist, 'STORYBOARD.md')}")


README = """# {title}

Animated HTML5 display ads, built with the LAVIDGE display-ads pipeline.

## What's here

- `final/`: upload-ready zips for {networks}, one per size, plus `backups/` (static end-frame JPGs; upload them separately, never inside the zip) and `report.json` (QA results).
- `STORYBOARD.md` + `storyboard/`: the animation sequence written out, with timing tables, positions and key frames for every size. Share this with the client with each round.
- `source/`: everything needed to rebuild these ads exactly.

## Making an edit

1. Open `source/storyboard.json`. Timing lives in `sequences` (shared by every size that uses it); positions, copy and size-specific motion live in `sizes`. Assets sit in `source/sizes/<WxH>/`.
2. Change what you need and add a line to `changelog`. For a new round, bump `version` (R02, R03, ...) so new files never mix with old ones.
3. Rebuild (below). Never hand-edit `source/sizes/*/index.html`: it is generated from storyboard.json and is overwritten on every build.

## Rebuilding

Needs Python 3.9+ and Node 18+.

```bash
cd source
npm install                       # installs the pinned GSAP ({gsap})
pip install playwright pillow     # first time only
python3 -m playwright install chromium
python3 adkit.py all .            # generate, package, render backups, validate, preview
python3 adkit.py docs .           # refresh STORYBOARD.md
python3 adkit.py handoff .        # assemble a new handoff folder and zip in dist/
```

Results land in `source/dist/`. Every FAIL in the validation output must be fixed; warnings are explained inline.

Built {date}. Motion engine: `ad.js` + GSAP {gsap}, both included and pinned so the rebuild matches this delivery exactly.
"""


def handoff(campaign_dir):
    """Assemble dist/<Name>_HTML5/ with final/, source/, STORYBOARD.md, README.md and zip it."""
    import datetime
    c = load(campaign_dir)
    sb = c.get("storyboard") or {}
    dist = os.path.join(campaign_dir, "dist")
    clean = lambda s: re.sub(r"[^A-Za-z0-9-]+", "", s)
    name = f"{clean(c['client'])}_{clean(c['campaign'])}_{clean(c['version'])}_HTML5"
    root = os.path.join(dist, "handoff", name)
    shutil.rmtree(os.path.join(dist, "handoff"), ignore_errors=True)
    final = os.path.join(root, "final")
    for net in c["networks"]:
        os.makedirs(os.path.join(final, net) if len(c["networks"]) > 1 else final, exist_ok=True)
        for size in c["sizes"]:
            shutil.copy2(os.path.join(dist, net, name_for(c, size) + ".zip"),
                         os.path.join(final, net) if len(c["networks"]) > 1 else final)
    shutil.copytree(os.path.join(dist, "backups"), os.path.join(final, "backups"))
    if os.path.isdir(os.path.join(dist, "video")):
        shutil.copytree(os.path.join(dist, "video"), os.path.join(final, "video"))
    shutil.copy2(os.path.join(dist, "report.json"), final)
    if os.path.exists(os.path.join(dist, "STORYBOARD.md")):
        shutil.copy2(os.path.join(dist, "STORYBOARD.md"), root)
        shutil.copytree(os.path.join(dist, "storyboard"), os.path.join(root, "storyboard"))
    src = os.path.join(root, "source")
    os.makedirs(src)
    for fn in ("storyboard.json", "campaign.json", "ad.js", "css-engine.js", "adkit.py"):
        for d in (campaign_dir, HERE) if fn in ("ad.js", "css-engine.js", "adkit.py") else (campaign_dir,):
            if os.path.exists(os.path.join(d, fn)):
                shutil.copy2(os.path.join(d, fn), src)
                break
    gsap_pkg = find_file(campaign_dir, None, [os.path.join(campaign_dir, "node_modules/gsap/package.json"),
                                               os.path.join(HERE, "node_modules/gsap/package.json")])
    gsap_v = json.load(open(gsap_pkg))["version"]
    with open(os.path.join(src, "package.json"), "w") as f:
        json.dump({"name": clean(c["campaign"]).lower() + "-ads", "private": True,
                   "dependencies": {"gsap": gsap_v}}, f, indent=2)
    skip = [".DS_Store", "Thumbs.db"]
    font_note = ""
    if c["build"]["outlineText"] and sb.get("style", {}).get("fontFile"):
        skip.append(sb["style"]["fontFile"])   # outlined jobs never redistribute the (possibly licensed) font
        font_note = (f"\n\nText in these ads is outlined, so the font is not included. To rebuild, put your licensed copy of the job font "
                     f"in each `source/sizes/<WxH>/` folder as `{sb['style']['fontFile']}`.")
    shutil.copytree(os.path.join(campaign_dir, "sizes"), os.path.join(src, "sizes"),
                    ignore=shutil.ignore_patterns(*skip))
    with open(os.path.join(root, "README.md"), "w") as f:
        f.write(README.format(title=f"{sb.get('clientName', c['client'])}: {sb.get('campaignName', c['campaign'])} ({c['version']})",
                              networks=", ".join(NETWORKS[n]["label"] for n in c["networks"]),
                              gsap=gsap_v, date=datetime.date.today().isoformat()) + font_note)
    zpath = os.path.join(dist, "handoff", name + ".zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for dp, _, files in os.walk(root):
            for fn in sorted(files):
                full = os.path.join(dp, fn)
                z.write(full, os.path.relpath(full, os.path.dirname(root)))
    print(f"handoff -> {zpath}")


def apply_settings(campaign_dir, settings_path):
    """Merge export settings from the app's Generate step (networks, clickUrl, build) into storyboard.json."""
    with open(settings_path) as f:
        new = json.load(f)
    sb_path = os.path.join(campaign_dir, "storyboard.json")
    with open(sb_path) as f:
        sb = json.load(f)
    nets = new.get("networks", sb.get("networks"))
    bad = [n for n in nets if n not in NETWORKS]
    if bad or not nets:
        sys.exit(f"settings name unknown or no ad servers: {bad or nets}")
    url = new.get("clickUrl", sb["clickUrl"])
    url = url or ""
    if url and not str(url).startswith("https://"):
        sys.exit("settings clickUrl must be empty or start with https://")
    build = _merge(BUILD_DEFAULTS, new.get("build"))
    if build["engine"] not in ("gsap", "css"):
        sys.exit(f"engine must be 'gsap' or 'css', not '{build['engine']}'")
    if build["loops"] not in (None, 1, 2, 3):
        sys.exit("loops must be empty (storyboard) or 1-3")
    changed = [k for k, v in (("networks", nets), ("clickUrl", url), ("build", build)) if sb.get(k) != v]
    sb["networks"], sb["clickUrl"], sb["build"] = nets, url, build
    with open(sb_path, "w") as f:
        json.dump(sb, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("applied settings: " + (", ".join(changed) if changed else "no changes"))


STANDARD_SIZES = ["300x250", "300x600", "160x600", "970x250", "728x90", "320x50"]


def new_job(campaign_dir, client="Client", campaign="Campaign", version="R01", sizes=None):
    """Scaffold a job folder: storyboard.json with a two-beat text sequence for every size, ready to build."""
    if os.path.exists(os.path.join(campaign_dir, "storyboard.json")):
        sys.exit("storyboard.json already exists here; refusing to overwrite")
    sizes = sizes or STANDARD_SIZES
    def layout(w, h):
        small = h <= 100
        hs = max(14, min(int(h * 0.11), 34)) if not small else max(13, int(h * 0.3))
        return {
            "headline": {"tag": "h1", "text": "Headline goes here", "anim": "up",
                         "css": f"left: {12 if small else 18}px; top: {6 if small else 20}px; width: {int(w * (0.5 if small else 0.85))}px; font-size: {hs}px; line-height: 1.1; font-weight: 700;"},
            "copy": {"tag": "p", "text": "Supporting line with the <b>key offer</b>.", "anim": "up", "bold": 700,
                     "css": f"left: {12 if small else 18}px; top: {6 if small else 20}px; width: {int(w * (0.5 if small else 0.85))}px; font-size: {max(11, int(hs * 0.62))}px; line-height: 1.2; font-weight: 400;"},
            "cta": {"tag": "p", "text": "Learn more",
                    "css": f"right: {10 if small else 18}px; bottom: {int((h - 26) / 2) if small else 18}px; padding: 5px 12px; background: #ffb81c; color: #111; border-radius: 3px; font-size: {11 if small else 14}px; font-weight: 700;"},
        }
    sb = {
        "_readme": "Single source of truth for this job. Edit this file, then run `python3 adkit.py all .` to regenerate every size. Never hand-edit sizes/*/index.html.",
        "schema": "lavidge-display-ads/storyboard@1",
        "job": "", "client": client, "clientName": client, "campaign": campaign, "campaignName": campaign,
        "version": version, "clickUrl": "https://www.lavidge.com", "networks": ["cm360"],
        "figma": {"file": "", "page": "", "frame": ""},
        "engine": {"motion": "ad.js (in this folder)", "gsap": "", "build": "adkit.py (in this folder)"},
        "style": {"fontFamily": "Arial, Helvetica, sans-serif", "fontFile": "", "fontWeights": "400 700",
                  "color": "#fff", "backgroundColor": "#1f3b63", "backgroundImage": "", "border": "1px solid #c8c8c8"},
        "ariaLabel": {"main": "Headline goes here. Supporting line with the key offer. Learn more."},
        "sequences": {"main": {"description": "Headline, then the offer line; CTA from the start.", "loops": 1,
                               "beats": [{"el": "cta", "anim": "pop", "at": 0.4}],
                               "frames": [{"hold": 2.5, "elements": ["headline"]}, {"hold": 4.0, "elements": ["copy"]}]}},
        "sizes": {s: {"sequence": "main", "figmaNode": "", "elements": layout(*map(int, s.split("x")))} for s in sizes},
        "build": {},
        "changelog": [{"version": version, "date": __import__("datetime").date.today().isoformat(), "changes": ["Scaffolded."]}],
    }
    os.makedirs(campaign_dir, exist_ok=True)
    with open(os.path.join(campaign_dir, "storyboard.json"), "w") as f:
        json.dump(sb, f, indent=2)
        f.write("\n")
    for s in sizes:
        os.makedirs(os.path.join(campaign_dir, "sizes", s), exist_ok=True)
    print(f"scaffolded {campaign_dir}: {len(sizes)} sizes. Put each size's assets in sizes/<WxH>/, then edit storyboard.json.")


# ---------------------------------------------------------------- fonts
def _plain_text(html):
    import html as _h
    return _h.unescape(re.sub(r"<[^>]+>", "", html or ""))


def job_text(sb, size=None):
    """Every character a size (or the whole job) displays."""
    out = []
    for s, spec in sb["sizes"].items():
        if size and s != size:
            continue
        for e in spec["elements"].values():
            out.append(_plain_text(e.get("text", "")))
    return "".join(out)


def missing_glyphs(campaign_dir, sb, size):
    fn = sb.get("style", {}).get("fontFile")
    path = os.path.join(campaign_dir, "sizes", size, fn or "")
    if not fn or not os.path.exists(path):
        return set()
    from fontTools.ttLib import TTFont
    cmap = TTFont(path).getBestCmap() or {}
    return {ch for ch in set(job_text(sb, size)) if not ch.isspace() and ord(ch) not in cmap}


def subset_font(campaign_dir, source, wght=None, extra=""):
    """Subset a source font (TTF/OTF/WOFF2, variable or static) to everything the job and its variants display,
    and write it to every size folder as the storyboard's fontFile."""
    import io as _io
    from fontTools.ttLib import TTFont
    from fontTools import subset
    c = load(campaign_dir)
    sb = c["storyboard"]
    text = job_text(sb) + extra + "0123456789.,'’-–$%&!? "
    vp = os.path.join(campaign_dir, "variants.csv")
    if os.path.exists(vp):
        for row in read_variants(campaign_dir):
            text += "".join(_plain_text(v) for k, v in row.items() if k not in ("variant", "clickUrl", "notes"))
    f = TTFont(source)
    if "fvar" in f and wght:
        from fontTools.varLib import instancer
        lo, hi = (float(x) for x in wght.split(":"))
        f = instancer.instantiateVariableFont(f, {"wght": (lo, hi)})
        b = _io.BytesIO(); f.flavor = None; f.save(b); b.seek(0); f = TTFont(b)
    opts = subset.Options(); opts.flavor = "woff2"; opts.layout_features = ["kern", "liga"]
    sub = subset.Subsetter(opts); sub.populate(text=text); sub.subset(f)
    f.flavor = "woff2"
    name = sb["style"].get("fontFile") or "font.woff2"
    for size in c["sizes"]:
        f.save(os.path.join(campaign_dir, "sizes", size, name))
    print(f"subset {os.path.basename(source)} to {len(set(text))} characters -> sizes/*/{name}")


# ---------------------------------------------------------------- variants
def read_variants(campaign_dir):
    """variants.csv (or variants.xlsx): one row per variant. Columns:
       variant            id used in file names (required)
       clickUrl           per-variant landing page (optional)
       <element>          override for every size: new text/HTML, an image filename, or _hide / _show
       <WxH>.<element>    override for one size only
       <element>.css      extra CSS for that element (e.g. "font-size: 22px;")
       notes              ignored
       Empty cells change nothing."""
    import csv
    xp, cp = os.path.join(campaign_dir, "variants.xlsx"), os.path.join(campaign_dir, "variants.csv")
    if os.path.exists(xp):
        import openpyxl
        ws = openpyxl.load_workbook(xp, read_only=True, data_only=True).active
        rows = list(ws.iter_rows(values_only=True))
        head = [str(h).strip() if h is not None else "" for h in rows[0]]
        data = [{head[i]: ("" if v is None else str(v)) for i, v in enumerate(r) if i < len(head) and head[i]} for r in rows[1:]]
    else:
        with open(cp, newline="", encoding="utf-8-sig") as f:
            data = [{(k or "").strip(): (v or "") for k, v in r.items()} for r in csv.DictReader(f)]
    data = [r for r in data if r.get("variant", "").strip()]
    if not data:
        sys.exit("variants file has no rows with a 'variant' value")
    return data


def apply_variant(sb, row, campaign_dir):
    import copy
    v = copy.deepcopy(sb)
    vid = re.sub(r"[^A-Za-z0-9-]+", "-", row["variant"].strip()).strip("-")
    v["campaign"] = f"{sb['campaign']}-{vid}"
    v.setdefault("changelog", [])
    images = {}
    for col, val in row.items():
        val = val.strip() if isinstance(val, str) else val
        if col in ("variant", "notes") or val in ("", None):
            continue
        if col == "clickUrl":
            if not val.startswith("https://"):
                sys.exit(f"variant {vid}: clickUrl must start with https://")
            v["clickUrl"] = val
            continue
        m = re.match(r"^(?:(\d+x\d+)\.)?([A-Za-z0-9_-]+)(?:\.(css))?$", col)
        if not m:
            sys.exit(f"variants: can't read column '{col}'")
        only, eid, attr = m.groups()
        targets = [only] if only else list(v["sizes"])
        hit = False
        for size in targets:
            els = v["sizes"].get(size, {}).get("elements", {})
            if eid not in els:
                continue
            hit = True
            e = els[eid]
            if attr == "css":
                e["extraCss"] = (e.get("extraCss", "") + " " + val).strip()
            elif val == "_hide":
                e["extraCss"] = (e.get("extraCss", "") + " display: none !important;").strip()
            elif val == "_show":
                e["extraCss"] = re.sub(r"\s*display: none !important;", "", e.get("extraCss", ""))
            elif "src" in e:
                e["src"] = val
                images[size] = images.get(size, []) + [val]
            else:
                orig = e.get("text", "")
                if re.fullmatch(r"<span>[\s\S]*</span>", orig) and not re.fullmatch(r"<span>[\s\S]*</span>", val):
                    val = f"<span>{val}</span>"   # flex-centered boxes need one wrapper so text flows as a paragraph
                e["text"] = val
        if not hit:
            sys.exit(f"variant {vid}: no element '{eid}'" + (f" in {only}" if only else ""))
    return vid, v, images


def build_variants(campaign_dir):
    """Build every row of variants.csv as its own complete set, then a combined report and review page."""
    import copy
    c = load(campaign_dir)
    sb = c.get("storyboard")
    if not sb:
        sys.exit("variants need a storyboard.json job")
    rows = read_variants(campaign_dir)
    work = os.path.join(campaign_dir, ".variants")
    out = os.path.join(campaign_dir, "dist", "variants")
    shutil.rmtree(work, ignore_errors=True); shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    report, sections, ok_all = [], [], True
    for row in rows:
        vid, v, images = apply_variant(sb, row, campaign_dir)
        vdir = os.path.join(work, vid)
        shutil.copytree(os.path.join(campaign_dir, "sizes"), os.path.join(vdir, "sizes"),
                        ignore=shutil.ignore_patterns("index.html", ".DS_Store"))
        for size, files in images.items():
            for fn in files:
                src = next((p for p in (os.path.join(campaign_dir, "variants", vid, fn), os.path.join(campaign_dir, "variants", fn),
                                        os.path.join(campaign_dir, "sizes", size, fn)) if os.path.exists(p)), None)
                if not src:
                    sys.exit(f"variant {vid}: image {fn} not found in variants/{vid}/, variants/ or sizes/{size}/")
                shutil.copy2(src, os.path.join(vdir, "sizes", size, fn))
        with open(os.path.join(vdir, "storyboard.json"), "w") as f:
            json.dump(v, f, indent=2, ensure_ascii=False)
        print(f"--- variant {vid}")
        generate(vdir)
        if c["build"]["outlineText"]:
            outline_text(vdir)
        package(vdir); render(vdir)
        ok_all &= validate(vdir)
        preview(vdir)
        vdist = os.path.join(vdir, "dist")
        for net in c["networks"]:
            os.makedirs(os.path.join(out, vid, net), exist_ok=True)
            for fn in os.listdir(os.path.join(vdist, net)):
                if fn.endswith(".zip"):
                    shutil.copy2(os.path.join(vdist, net, fn), os.path.join(out, vid, net, fn))
        shutil.copytree(os.path.join(vdist, "backups"), os.path.join(out, vid, "backups"))
        for r in json.load(open(os.path.join(vdist, "report.json"))):
            r["variant"] = vid
            report.append(r)
        page = open(os.path.join(vdist, "preview.html")).read()
        main = re.search(r"<main>([\s\S]*)</main>", page).group(1)
        sections.append((vid, row, v["clickUrl"], main))
    with open(os.path.join(out, "report.json"), "w") as f:
        json.dump(report, f, indent=2)
    style = re.search(r"<style>([\s\S]*?)</style>", page).group(1)
    title = f"{c['client']} {c['campaign']} {c['version']} — {len(rows)} variants"
    body = "".join(f'<section><h2>{vid}</h2><p>Click-through: {url}' + (f" · {row.get('notes')}" if row.get("notes") else "") +
                   f'</p><main>{main}</main></section>' for vid, row, url, main in sections)
    with open(os.path.join(out, "preview.html"), "w") as f:
        f.write(f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{title}</title><style>{style}'
                f' section{{margin-bottom:40px}} h2{{font-size:17px;margin:0 0 2px}}</style></head>'
                f'<body><h1>{title}</h1>{body}</body></html>')
    print(f"variants -> {out} ({len(rows)} variants, {len(report)} ads)" + ("" if ok_all else "  SOME FAIL"))
    return ok_all


# ---------------------------------------------------------------- video / GIF
def video(campaign_dir, fps=30, scale=2, gif_fps=15, tail=0.5, gif_width=None, sizes=None):
    """Record each size frame by frame (deterministic: the timeline is seeked, not played) and encode
    dist/video/<name>.mp4 (H.264) and <name>.gif (optimized palette). Rendered media has no click-through."""
    import subprocess, tempfile
    from playwright.sync_api import sync_playwright
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is required for video export")
    c = load(campaign_dir)
    dist = os.path.join(campaign_dir, "dist")
    net = c["networks"][0]
    outdir = os.path.join(dist, "video")
    os.makedirs(outdir, exist_ok=True)
    made = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for size in (sizes or c["sizes"]):
            w, h = map(int, size.split("x"))
            name = name_for(c, size)
            html = os.path.abspath(os.path.join(dist, net, name, "index.html"))
            if not os.path.exists(html):
                sys.exit(f"{size}: build first (adkit.py all)")
            page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=scale)
            page.goto("file://" + html)
            page.wait_for_function("window.__ad", timeout=8000)
            page.evaluate("window.__ad.timeline.pause(); 0")
            dur = page.evaluate("window.__ad.duration")
            n = int(round((dur + tail) * fps))
            with tempfile.TemporaryDirectory() as tmp:
                for i in range(n + 1):
                    t = min(i / fps, dur)
                    page.evaluate(f"window.__ad.timeline.seek({t}, false); 0")
                    page.locator("#ad").screenshot(path=os.path.join(tmp, f"f{i:05d}.png"))
                page.close()
                mp4 = os.path.join(outdir, name + ".mp4")
                gif = os.path.join(outdir, name + ".gif")
                ev = lambda v: v - (v % 2)
                vw, vh = ev(w * scale), ev(h * scale)
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(tmp, "f%05d.png"),
                                "-vf", f"scale={vw}:{vh}:flags=lanczos,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
                                "-crf", "18", "-movflags", "+faststart", mp4], check=True)
                gw = gif_width or w
                pal = os.path.join(tmp, "pal.png")
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(tmp, "f%05d.png"),
                                "-vf", f"fps={gif_fps},scale={gw}:-1:flags=lanczos,palettegen=stats_mode=diff", pal], check=True)
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(tmp, "f%05d.png"), "-i", pal,
                                "-lavfi", f"fps={gif_fps},scale={gw}:-1:flags=lanczos[x];[x][1:v]paletteuse=dither=sierra2_4a:diff_mode=rectangle",
                                "-loop", "0", gif], check=True)
            made.append((size, round(dur, 2), round(os.path.getsize(mp4) / 1024), round(os.path.getsize(gif) / 1024)))
        browser.close()
    for size, dur, mk, gk in made:
        print(f"video  {size:9} {dur:>5}s  mp4 {mk:>5} KB  gif {gk:>5} KB")
    print(f"video -> {outdir}")


# ---------------------------------------------------------------- approval page
def inline_ad(folder):
    """An ad's index.html with every local asset inlined as a data: URI (for srcdoc previews)."""
    html = open(os.path.join(folder, "index.html")).read()
    for fn in os.listdir(folder):
        if fn == "index.html":
            continue
        mime = mimetypes.guess_type(fn)[0] or ("font/woff2" if fn.endswith(".woff2") else "application/octet-stream")
        data = base64.b64encode(open(os.path.join(folder, fn), "rb").read()).decode()
        html = re.sub(rf'(["\'(]){re.escape(fn)}(["\')])', rf"\g<1>data:{mime};base64,{data}\g<2>", html)
    return html


def _timing_rows(sb, seq_name):
    seq = sb["sequences"][seq_name]
    rows = []
    for b in seq.get("beats", []):
        rows.append([round(b["at"], 2), b["el"], b["anim"], b.get("note", "")])
    t = 0
    for i, fr in enumerate(seq.get("frames", [])):
        for el in fr.get("elements", []):
            rows.append([round(t, 2), el, "frame " + str(i + 1), f"holds {fr['hold']:g}s"])
        t += 0.55 + fr["hold"] + (0 if i == len(seq["frames"]) - 1 else 0.35)
    rows.append([round(t, 2), "(end)", "", "stops on the end frame"])
    return sorted(rows, key=lambda r: r[0])


def review(campaign_dir):
    """Add the current round to review/rounds/<version>.json and write dist/review.html: every round, every set
    (the main build, plus each variant if built), per-size approve / request changes and comment threads
    stored in the published page's db (rounds/<R>/status, rounds/<R>/comments)."""
    import datetime
    c = load(campaign_dir)
    sb = c.get("storyboard") or {}
    dist = os.path.join(campaign_dir, "dist")
    net = c["networks"][0]
    sets = {}
    def add_set(label, cc, d):
        rep = {r["size"]: r for r in json.load(open(os.path.join(d, "report.json")))} if os.path.exists(os.path.join(d, "report.json")) else {}
        items = []
        for size in cc["sizes"]:
            folder = os.path.join(d, net, name_for(cc, size))
            w, h = map(int, size.split("x"))
            r = rep.get(size, {})
            items.append({"size": size, "w": w, "h": h, "html": inline_ad(folder), "kb": r.get("kb"), "seconds": r.get("seconds"),
                          "qa": r.get("status", "unknown"), "file": name_for(cc, size)})
        sets[label] = {"clickUrl": cc["clickUrl"], "items": items}
    vroot = os.path.join(campaign_dir, ".variants")
    if os.path.isdir(os.path.join(dist, "variants")) and os.path.isdir(vroot):
        for vid in sorted(os.listdir(vroot)):
            vd = os.path.join(vroot, vid)
            add_set(vid, load(vd), os.path.join(vd, "dist"))
    else:
        add_set("main", c, dist)
    ch = next((x for x in sb.get("changelog", []) if x.get("version") == c["version"]), {})
    rnd = {"version": c["version"], "date": ch.get("date") or datetime.date.today().isoformat(), "changes": ch.get("changes", []),
           "networks": [NETWORKS[n]["label"] for n in c["networks"]], "sets": sets,
           "timing": {name: {"description": seq.get("description", ""), "sizes": [s for s, v in sb.get("sizes", {}).items() if v["sequence"] == name],
                             "rows": _timing_rows(sb, name)} for name, seq in sb.get("sequences", {}).items()}}
    rdir = os.path.join(campaign_dir, "review", "rounds")
    os.makedirs(rdir, exist_ok=True)
    with open(os.path.join(rdir, c["version"] + ".json"), "w") as f:
        json.dump(rnd, f)
    rounds = [json.load(open(os.path.join(rdir, fn))) for fn in sorted(os.listdir(rdir)) if fn.endswith(".json")]
    meta = {"title": f"{sb.get('clientName', c['client'])} · {sb.get('campaignName', c['campaign'])}", "job": sb.get("job", "")}
    data = json.dumps({"meta": meta, "rounds": rounds}).replace("</", "<\\/")
    with open(os.path.join(HERE, "review-template.html")) as f:
        page = f.read()
    page = page.replace("__TITLE__", meta["title"] + " review").replace("/*__DATA__*/null", data)
    out = os.path.join(dist, "review.html")
    os.makedirs(dist, exist_ok=True)
    with open(out, "w") as f:
        f.write(page)
    print(f"review -> {out} ({len(rounds)} round(s), {sum(len(s['items']) for s in sets.values())} ads this round, "
          f"{round(os.path.getsize(out) / 1024)} KB)")


# ---------------------------------------------------------------- outlined text
_MEASURE_JS = """() => {
  const ad = document.getElementById('ad'); ad.style.visibility = 'visible';
  const out = [];
  document.querySelectorAll('#ad .txt').forEach(el => {
    const cs = getComputedStyle(el), r = el.getBoundingClientRect();
    const pl = parseFloat(cs.paddingLeft) + parseFloat(cs.borderLeftWidth), pt = parseFloat(cs.paddingTop) + parseFloat(cs.borderTopWidth);
    const box = { x: r.left + pl, y: r.top + pt, w: el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight),
                  h: el.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom) };
    const glyphs = [], tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = tw.nextNode())) {
      const pcs = getComputedStyle(n.parentElement);
      for (let i = 0; i < n.data.length; i++) {
        const ch = n.data[i]; if (/\\s/.test(ch)) continue;
        const rg = document.createRange(); rg.setStart(n, i); rg.setEnd(n, i + 1);
        const q = [...rg.getClientRects()].find(q => q.width > 0); if (!q) continue;
        glyphs.push({ ch, x: q.left - box.x, top: q.top - box.y, size: parseFloat(pcs.fontSize),
                      weight: parseFloat(pcs.fontWeight), color: pcs.color });
      }
    }
    out.push({ id: el.id, box, glyphs });
  });
  return out; }"""


def outline_text(campaign_dir):
    """Replace every .txt element's live text with SVG outlines drawn from the job font, placed exactly where the
    browser laid the text out, and drop the @font-face. Runs after generate when build.outlineText is true."""
    from playwright.sync_api import sync_playwright
    from fontTools.ttLib import TTFont
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.varLib import instancer
    import io as _io
    c = load(campaign_dir)
    sb = c["storyboard"]
    fn = sb["style"].get("fontFile")
    instances = {}
    def font_at(path, weight):
        key = (path, weight)
        if key not in instances:
            f = TTFont(path)
            if "fvar" in f:
                ax = next(a for a in f["fvar"].axes if a.axisTag == "wght")
                f = instancer.instantiateVariableFont(f, {"wght": max(ax.minValue, min(ax.maxValue, weight))})
            os2, hhea = f["OS/2"], f["hhea"]
            asc = os2.sTypoAscender if os2.fsSelection & 128 else hhea.ascent
            instances[key] = (f, f.getGlyphSet(), f.getBestCmap(), f["head"].unitsPerEm, asc)
        return instances[key]
    done = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for size in c["sizes"]:
            sdir = os.path.join(campaign_dir, "sizes", size)
            fpath = os.path.join(sdir, fn or "")
            if not fn or not os.path.exists(fpath):
                sys.exit(f"{size}: outlining needs the job font file ({fn}) in the size folder")
            html_path = os.path.join(sdir, "index.html")
            w, h = map(int, size.split("x"))
            page = browser.new_page(viewport={"width": w, "height": h})
            page.goto("file://" + os.path.abspath(html_path))
            page.evaluate("document.fonts.ready.then(() => 0)")
            page.wait_for_timeout(150)
            items = page.evaluate(_MEASURE_JS)
            page.close()
            html = open(html_path).read()
            for it in items:
                defs, uses = {}, []
                for g in it["glyphs"]:
                    f, gs, cmap, upm, asc = font_at(fpath, int(g["weight"]))
                    gname = cmap.get(ord(g["ch"]))
                    if gname is None:
                        sys.exit(f"{size}/{it['id']}: '{g['ch']}' is not in {fn}; run subset-font first")
                    gid = f"g{int(g['weight'])}-{gname}".replace(".", "_")
                    if gid not in defs:
                        pen = SVGPathPen(gs)
                        gs[gname].draw(pen)
                        defs[gid] = pen.getCommands()
                    sc = g["size"] / upm
                    base = g["top"] + asc * sc
                    uses.append(f'<use href="#{it["id"]}-{gid}" transform="translate({g["x"]:.2f} {base:.2f}) scale({sc:.6f} {-sc:.6f})" fill="{g["color"]}"/>')
                b = it["box"]
                svg = (f'<svg class="outlined" aria-hidden="true" width="{b["w"]:.2f}" height="{b["h"]:.2f}" viewBox="0 0 {b["w"]:.2f} {b["h"]:.2f}" '
                       f'style="display:block;overflow:visible"><defs>' +
                       "".join(f'<path id="{it["id"]}-{k}" d="{d}"/>' for k, d in defs.items()) + "</defs>" + "".join(uses) + "</svg>")
                m = re.search(rf'(<(h1|p|div)\b[^>]*\bid="{re.escape(it["id"])}"[^>]*>)([\s\S]*?)(</\2>)', html)
                if not m:
                    sys.exit(f"{size}: couldn't find element {it['id']} to outline")
                html = html[:m.start()] + m.group(1) + svg + m.group(4) + html[m.end():]
            html = re.sub(r'\s*@font-face \{[^}]*\}', "", html)
            with open(html_path, "w") as f2:
                f2.write(html)
            done += len(items)
    print(f"outlined {done} text blocks in {len(c['sizes'])} sizes")


# ---------------------------------------------------------------- Figma sync (read approved frames into the storyboard)
def _css_get(css, prop):
    m = re.search(rf"(?:^|;)\s*{re.escape(prop)}\s*:\s*([^;]+)", css or "")
    return m.group(1).strip() if m else None


def _css_set(css, prop, val):
    css = css or ""
    pat = rf"((?:^|;)\s*){re.escape(prop)}\s*:\s*[^;]+"
    if re.search(pat, css):
        return re.sub(pat, lambda m: f"{m.group(1)}{prop}: {val}", css, count=1)
    return (css.rstrip().rstrip(";") + "; " if css.strip() else "") + f"{prop}: {val};"


def _px(v):
    try:
        return float(str(v).replace("px", "").strip())
    except (TypeError, ValueError):
        return None


def _r(v):
    return round(v * 2) / 2   # Figma reports tenths; half-pixel steps are plenty


def _layer_index(frame):
    return {L["id"]: L for L in frame.get("layers", [])}


def _text_layer(frame, L):
    """The TEXT layer for an element: the layer itself, or the first text inside a wrapper frame/group."""
    if not L:
        return None
    if L["type"] == "TEXT":
        return L
    kids = {L["id"]}
    for x in frame.get("layers", []):
        if x.get("parent") in kids:
            if x["type"] == "TEXT":
                return x
            kids.add(x["id"])
    return None


def _runs_to_html(text_layer, base_weight):
    out = []
    for run in text_layer["text"]["runs"]:
        t = re.sub(r"[ \t]+", " ", run["text"]).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        t = t.replace(" ", "\n").replace("\n", "<br>")
        if (run.get("weight") or 400) >= base_weight + 150 and t.strip():
            lead, core, trail = re.match(r"^(\s*)(.*?)(\s*)$", t, re.S).groups()
            t = f"{lead}<b>{core}</b>{trail}"
        out.append(t)
    html = re.sub(r"</b>(\s*)<b>", r"\1", "".join(out))
    return re.sub(r"\s*<br>\s*", "<br>", html).strip()


def _plain(html):
    t = re.sub(r"<br\s*/?>", "\n", html or "")
    t = re.sub(r"<[^>]+>", "", t).replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return re.sub(r"[ \t]+", " ", t).strip()


def _same_copy(a, b):
    return re.sub(r"\s+", " ", a).strip() == re.sub(r"\s+", " ", b).strip()


def _figma_plain(text_layer):
    return re.sub(r"[ \t]+", " ", text_layer["text"]["characters"].replace(" ", "\n")).strip()


def _place_text(e, frame, L, T):
    """Set a text element's position, width and type from its Figma layer (absolute; used for new sizes)."""
    x, y, w, _ = L["box"]
    css = e.get("css", "")
    css = _css_set(css, "left", f"{_num(_r(x))}px")
    css = _css_set(css, "top", f"{_num(_r(y))}px")
    css = _css_set(css, "width", f"{_num(_r(w))}px")
    if T:
        run = T["text"]["runs"][0]
        css = _css_set(css, "font-size", f"{_num(round(run['size'], 2))}px")
        if run.get("lineHeight") and "pct" in run["lineHeight"]:
            css = _css_set(css, "line-height", _num(round(run["lineHeight"]["pct"] / 100, 3)))
        if not _same_copy(_plain(e.get("text", "")), _figma_plain(T)):   # same words: keep the hand-set breaks
            e["text"] = _runs_to_html(T, int(_px(_css_get(css, "font-weight")) or 400))
    e["css"] = css


def figma_sync(campaign_dir, snapshot_path=None, apply=False):
    """Bring designers' Figma changes into storyboard.json.

    The snapshot comes from figma/read-frames.js. Changes are worked out against the last synced snapshot
    (figma/baseline.json), not against the storyboard, so hand-tuned storyboard values stay put and only what a
    designer actually moved, resized or retyped in Figma is carried over. Frames for sizes the storyboard doesn't
    have yet become new sizes, laid out from Figma, with the motion of the closest existing size.
    """
    import copy, datetime
    sb_path = os.path.join(campaign_dir, "storyboard.json")
    sb = json.load(open(sb_path))
    snap_path = snapshot_path or os.path.join(campaign_dir, "figma-frames.json")
    if not os.path.exists(snap_path):
        sys.exit(f"no Figma snapshot at {snap_path}: run figma/read-frames.js through use_figma and save its result there")
    snap = json.load(open(snap_path))
    base_path = os.path.join(campaign_dir, "figma", "baseline.json")
    base = json.load(open(base_path)) if os.path.exists(base_path) else None
    new_sb = copy.deepcopy(sb)
    report, changes, warns = [], [], []
    frames = snap.get("frames", {})

    def line(size, msg, kind="change"):
        (changes if kind == "change" else warns).append(f"{size} {msg}")

    # 1. sizes that exist in both: apply what moved in Figma since the baseline
    for size, spec in new_sb["sizes"].items():
        cur = frames.get(size)
        if not cur:
            line(size, "has no frame in the Figma snapshot; left as is", "warn")
            continue
        old = (base or {}).get("frames", {}).get(size)
        if not old:
            continue
        ci, oi = _layer_index(cur), _layer_index(old)
        shared = {}
        for eid, e in spec["elements"].items():
            shared.setdefault(e.get("figmaNode"), []).append(eid)
        seen_layers = set()
        for eid, e in spec["elements"].items():
            lid = e.get("figmaNode")
            if not lid:
                continue
            Lc, Lo = ci.get(lid), oi.get(lid)
            seen_layers.add(lid)
            if Lo and not Lc:
                line(size, f"'{eid}': its Figma layer was deleted or hidden; the element is still in the ad. Remove it?", "warn")
                continue
            if not (Lc and Lo):
                continue
            dx, dy = _r(Lc["box"][0] - Lo["box"][0]), _r(Lc["box"][1] - Lo["box"][1])
            dw, dh = _r(Lc["box"][2] - Lo["box"][2]), _r(Lc["box"][3] - Lo["box"][3])
            many = len(shared[lid]) > 1
            if "src" in e:
                if dx or dy:
                    e["box"][0], e["box"][1] = _r(e["box"][0] + dx), _r(e["box"][1] + dy)
                    line(size, f"'{eid}' moved {_num(dx)}, {_num(dy)} px")
                if (dw or dh) and not many:
                    sx, sy = Lc["box"][2] / Lo["box"][2], Lc["box"][3] / Lo["box"][3]
                    e["box"][2], e["box"][3] = _r(e["box"][2] * sx), _r(e["box"][3] * sy)
                    line(size, f"'{eid}' resized to {_num(e['box'][2])} x {_num(e['box'][3])} px")
                    if max(sx, sy) > 1.02:
                        line(size, f"'{eid}' is now larger than its exported image ({e['src']}); re-export it from Figma at the new size", "warn")
                elif dw or dh:
                    line(size, f"'{eid}' comes from one Figma layer shared with {', '.join(x for x in shared[lid] if x != eid)}; "
                               "it was moved but not resized. Re-export the split images if the crop changed", "warn")
                ho, hc = (Lo.get("image") or {}).get("hash"), (Lc.get("image") or {}).get("hash")
                if ho and hc and ho != hc:
                    line(size, f"'{eid}': the image was swapped in Figma; re-export {e['src']} for this size", "warn")
            else:
                css = e.get("css", "")
                if dx or dy:
                    for prop, d in (("left", dx), ("top", dy)):
                        v = _px(_css_get(css, prop))
                        if d and v is not None:
                            css = _css_set(css, prop, f"{_num(_r(v + d))}px")
                    line(size, f"'{eid}' moved {_num(dx)}, {_num(dy)} px")
                if dw and _px(_css_get(css, "width")) is not None:
                    css = _css_set(css, "width", f"{_num(_r(_px(_css_get(css, 'width')) + dw))}px")
                    line(size, f"'{eid}' width changed by {_num(dw)} px")
                To, Tc = _text_layer(old, Lo), _text_layer(cur, Lc)
                if To and Tc:
                    fo, fc = To["text"]["runs"][0]["size"], Tc["text"]["runs"][0]["size"]
                    if abs(fo - fc) > 0.05:
                        cur_fs = _px(_css_get(css, "font-size")) or fc
                        css = _css_set(css, "font-size", f"{_num(round(cur_fs * fc / fo, 2))}px")
                        line(size, f"'{eid}' type size {_num(round(fo, 2))} -> {_num(round(fc, 2))} px")
                    lo, lc = To["text"]["runs"][0].get("lineHeight"), Tc["text"]["runs"][0].get("lineHeight")
                    if lc and "pct" in lc and lo != lc:
                        css = _css_set(css, "line-height", _num(round(lc["pct"] / 100, 3)))
                        line(size, f"'{eid}' line height -> {_num(round(lc['pct'] / 100, 3))}")
                    if not _same_copy(_figma_plain(To), _figma_plain(Tc)):
                        old_txt = _plain(e["text"])
                        e["text"] = _runs_to_html(Tc, int(_px(_css_get(css, "font-weight")) or 400))
                        line(size, f"'{eid}' copy changed: \"{old_txt}\" -> \"{_plain(e['text'])}\"")
                        warns.append(f"{size} '{eid}': new copy; QA checks fit and overflow, and run subset-font if it adds characters")
                e["css"] = css
            if (dx or dy) and (e.get("startY") or e.get("pushY")):
                warns.append(f"{size} '{eid}' moved and has push moves; the motion follows the new position, but check it in the preview")
        # layers with text or images that no element uses: probably something new the designer added
        for L in cur["layers"]:
            if L["id"] in oi or L["id"] in seen_layers:
                continue
            if L["type"] == "TEXT" or L.get("image") or L.get("graphic"):
                inside = any(L.get("parent") == x for x in seen_layers)
                if not inside:
                    line(size, f"new layer in Figma: '{L['name']}' ({L['type'].lower()}) at {L['box'][0]}, {L['box'][1]}; "
                               "not in the ad yet. Ask Claude to add it and give it a beat.", "warn")

    # 2. frames for sizes the storyboard doesn't have: new sizes
    import math
    templates = {}
    for size, cur in frames.items():
        if size in new_sb["sizes"]:
            continue
        W, H = map(int, size.split("x"))
        pool = [s_ for s_ in new_sb["sizes"] if s_ in frames and s_ in sb["sizes"]] or list(sb["sizes"])
        tpl = min(pool, key=lambda s: abs(math.log((W / H) / (int(s.split("x")[0]) / int(s.split("x")[1])))))
        tW, tH = map(int, tpl.split("x"))
        spec = copy.deepcopy(new_sb["sizes"][tpl])
        spec["figmaNode"] = cur["id"]
        tframe = frames.get(tpl) or {}
        ti = _layer_index(tframe)
        placed, guessed, split = [], [], []
        used = set()
        tcount = {}
        for e in spec["elements"].values():
            tcount[e.get("figmaNode")] = tcount.get(e.get("figmaNode"), 0) + 1
        for eid, e in spec["elements"].items():
            Lt = ti.get(e.get("figmaNode"))
            cand = []
            if Lt:
                Tt = _text_layer(tframe, Lt)
                for L in cur["layers"]:
                    if L["id"] in used or L["type"] != Lt["type"]:
                        continue
                    score = (L["name"] == Lt["name"]) * 2
                    if Tt:
                        T = _text_layer(cur, L)
                        score += 3 if T and _figma_plain(T) == _figma_plain(Tt) else 0
                    if Lt.get("image") and (L.get("image") or {}).get("hash") == Lt["image"]["hash"]:
                        score += 3
                    if Lt.get("graphic") and L.get("graphic"):
                        score += 1
                    if score >= 2:
                        cand.append((score, L))
            if cand and tcount.get(e.get("figmaNode"), 0) == 1:
                L = max(cand, key=lambda c: c[0])[1]
                used.add(L["id"])
                e["figmaNode"] = L["id"]
                if "src" in e:
                    e["box"] = [_r(v) for v in L["box"]]
                else:
                    _place_text(e, cur, L, _text_layer(cur, L))
                placed.append(eid)
            else:
                sx, sy = W / tW, H / tH
                if "src" in e:
                    x, y, w, h = e["box"]
                    s = min(sx, sy)
                    e["box"] = [_r(x * sx), _r(y * sy), _r(w * s), _r(h * s)]
                else:
                    css = e.get("css", "")
                    for prop, k in (("left", sx), ("top", sy), ("width", sx)):
                        v = _px(_css_get(css, prop))
                        if v is not None:
                            css = _css_set(css, prop, f"{_num(_r(v * k))}px")
                    e["css"] = css
                (split if tcount.get(e.get("figmaNode"), 0) > 1 else guessed).append(eid)
                e.pop("figmaNode", None)
        for eid, e in spec["elements"].items():   # push/start offsets are distances: scale them with the height
            if e.get("pushY"):
                e["pushY"] = [None if v is None else _r(v * H / tH) for v in e["pushY"]]
            if e.get("startY"):
                e["startY"] = _r(e["startY"] * H / tH)
        templates[size] = tpl
        new_sb["sizes"][size] = spec
        line(size, f"new size, laid out from Figma with the motion of {tpl}: placed {', '.join(placed) or 'nothing'}")
        if split:
            line(size, f"{', '.join(split)} were cut from one Figma layer in {tpl}, so they were scaled from {tpl}; "
                       "check their placement in the preview and export the new crops", "warn")
        if guessed:
            line(size, f"no matching Figma layer for {', '.join(guessed)}; scaled from {tpl}. Name or place these in Figma, or fix in the preview", "warn")
        warns.append(f"{size}: images were copied from {tpl} as stand-ins; export this size's crops from Figma, and check the motion in the preview")

    # report
    today = datetime.date.today().isoformat()
    head = f"Figma sync {today}: {len(changes)} change(s), {len(warns)} note(s)"
    if not base:
        head += " (first sync: no baseline yet, so existing sizes were not compared)"
    print(head)
    for c_ in changes:
        print("  change  " + c_)
    for w_ in warns:
        print("  note    " + w_)
    md = [f"# {head}", ""] + [f"- {c_}" for c_ in changes] + ([""] + ["**Check:**", ""] + [f"- {w_}" for w_ in warns] if warns else [])
    os.makedirs(os.path.join(campaign_dir, "figma"), exist_ok=True)
    with open(os.path.join(campaign_dir, "figma", "sync-report.md"), "w") as f:
        f.write("\n".join(md) + "\n")
    if not apply:
        print("report only; run again with --apply to write storyboard.json" + ("" if base else " and record this snapshot as the baseline"))
        return new_sb
    if changes:
        shutil.copy2(sb_path, os.path.join(campaign_dir, "figma", "storyboard.before-sync.json"))
        cl = new_sb.setdefault("changelog", [])
        entry = next((x for x in cl if x.get("version") == new_sb["version"]), None)
        if not entry:
            entry = {"version": new_sb["version"], "date": today, "changes": []}
            cl.append(entry)
        entry["changes"].append(f"Figma sync {today}: " + "; ".join(changes[:12]) + (" ..." if len(changes) > 12 else ""))
        with open(sb_path, "w") as f:
            json.dump(new_sb, f, indent=2, ensure_ascii=False)
            f.write("\n")
        for size, tpl in templates.items():   # new size: start its folder with the template's assets
            src_dir, dst_dir = os.path.join(campaign_dir, "sizes", tpl), os.path.join(campaign_dir, "sizes", size)
            os.makedirs(dst_dir, exist_ok=True)
            for fn in os.listdir(src_dir) if os.path.isdir(src_dir) else []:
                if fn != "index.html" and not os.path.exists(os.path.join(dst_dir, fn)):
                    shutil.copy2(os.path.join(src_dir, fn), dst_dir)
    shutil.copy2(snap_path, base_path)
    print(f"wrote storyboard.json; baseline -> {os.path.relpath(base_path, campaign_dir)}")
    return new_sb


def _find_like(src_frame, L, frame, used=()):
    """The layer in `frame` that is the same thing as layer L in `src_frame` (a duplicated frame has new ids)."""
    T = _text_layer(src_frame, L)
    best, best_score = None, 1
    for X in frame.get("layers", []):
        if X["id"] in used or X["type"] != L["type"]:
            continue
        score = 2 if X["name"] == L["name"] else 0
        if T:
            TX = _text_layer(frame, X)
            score += 3 if TX and _same_copy(_figma_plain(TX), _figma_plain(T)) else 0
        if L.get("image") and (X.get("image") or {}).get("hash") == L["image"]["hash"]:
            score += 3
        if L.get("graphic") and X.get("graphic"):
            score += 1
        if X["id"] == L["id"]:
            score += 5
        if score > best_score:
            best, best_score = X, score
    return best


def figma_scenes(campaign_dir, snapshot_path=None, apply=False):
    """Turn scene frames ("300x250 @ 1.5s") into motion: when each element enters, where from, and later pushes.

    Convention: a scene is a still of the ad at that moment. An element that first shows up in a scene starts
    entering at that scene's time. If it sits fully outside the frame in an earlier scene, it slides in from
    that side, by that distance. If its vertical position changes from scene to scene, it glides there
    (0.55 s, starting at the scene's time) and ends where the main frame has it.
    """
    import copy, datetime
    sb_path = os.path.join(campaign_dir, "storyboard.json")
    sb = json.load(open(sb_path))
    snap = json.load(open(snapshot_path or os.path.join(campaign_dir, "figma-frames.json")))
    scenes_by_size = snap.get("scenes") or {}
    if not scenes_by_size:
        sys.exit("no scene frames in the snapshot: name them like '300x250 @ 1.5s' and read the page again")
    new_sb = copy.deepcopy(sb)
    changes, warns = [], []
    for size, scenes in scenes_by_size.items():
        if size not in new_sb["sizes"]:
            warns.append(f"{size}: scenes found but the size isn't in the storyboard (run figma-sync first)")
            continue
        final = (snap.get("frames") or {}).get(size)
        if not final:
            warns.append(f"{size}: scenes need the finished frame too (named just '{size}')")
            continue
        spec = new_sb["sizes"][size]
        seq_name = spec["sequence"]
        seq = new_sb["sequences"][seq_name]
        W, H = final["w"], final["h"]
        fi = _layer_index(final)
        sharing = [s for s, v in new_sb["sizes"].items() if v["sequence"] == seq_name and s != size]
        nodes = {}
        for e in spec["elements"].values():
            nodes[e.get("figmaNode")] = nodes.get(e.get("figmaNode"), 0) + 1
        beats = {b["el"]: b for b in seq.get("beats", [])}
        framed = {eid for fr in seq.get("frames", []) for eid in fr.get("elements", [])}
        for eid, e in spec["elements"].items():
            Lf = fi.get(e.get("figmaNode"))
            if eid in framed:
                continue
            if not Lf:
                warns.append(f"{size} '{eid}': no Figma layer on record, so scenes can't place it")
                continue
            if nodes[e.get("figmaNode")] > 1:
                warns.append(f"{size} '{eid}': cut from one Figma layer with other elements; its motion was left as is")
                continue
            fx, fy, fw, fh = Lf["box"]
            track = []   # (t, dx, dy, inside)
            for sc in scenes:
                X = _find_like(final, Lf, sc)
                if not X:
                    continue
                x, y, w, h = X["box"]
                inside = x < W and y < H and x + w > 0 and y + h > 0
                track.append((sc["t"], _r(x - fx), _r(y - fy), inside))
            if not track:
                continue
            b = beats.get(eid)
            if not b:
                warns.append(f"{size} '{eid}' appears in scenes but has no beat in sequence '{seq_name}'; ask Claude to add one")
                continue
            parked = [p for p in track if not p[3]]
            shown = [p for p in track if p[3]]
            if not shown:
                warns.append(f"{size} '{eid}' is outside the frame in every scene")
                continue
            t0 = shown[0][0]
            if abs(b.get("at", 0) - t0) > 0.01:
                changes.append(f"'{eid}' enters at {_num(t0)}s (was {_num(b.get('at', 0))}s)")
                b["at"] = t0
            if parked and parked[-1][0] < t0:
                _, px_, py_, _ = parked[-1]
                if abs(px_) > abs(py_):
                    anim, dist = ("left" if px_ > 0 else "right"), abs(px_)
                else:
                    anim, dist = ("up" if py_ > 0 else "down"), abs(py_)
                if e.get("anim", b.get("anim")) in (None, "fade", "up", "down", "left", "right"):
                    e["anim"], e["dist"] = anim, _r(dist)
                    changes.append(f"{size} '{eid}' slides in ({anim}, {_num(_r(dist))} px)")
                else:
                    warns.append(f"{size} '{eid}' is parked outside the frame, but its entrance is '{e.get('anim', b.get('anim'))}'; kept that")
            if any(abs(p[1]) >= 1 for p in shown):
                warns.append(f"{size} '{eid}' moves sideways between scenes; only vertical moves are animated, so check it in the preview")
            ys = [(t, dy) for t, _, dy, _ in shown]
            start = ys[0][1]
            pushes, cur = [], start
            for t, dy in ys[1:]:
                if abs(dy - cur) >= 1:
                    pushes.append((t, dy))
                    cur = dy
            if abs(cur) >= 1:   # never reached its final spot in a scene: settle after the last scene
                pushes.append((_r(ys[-1][0] + 1.0), 0))
                warns.append(f"{size} '{eid}' isn't at its final position in the last scene; it settles at {_num(pushes[-1][0])}s")
            old = (e.get("startY"), list(b.get("pushes", [])), list(e.get("pushY", [])))
            if abs(start) >= 1:
                e["startY"] = start
            else:
                e.pop("startY", None)
            if pushes:
                b["pushes"] = [p[0] for p in pushes]
                e["pushY"] = [p[1] for p in pushes]
            else:
                b.pop("pushes", None)
                e.pop("pushY", None)
            new = (e.get("startY"), list(b.get("pushes", [])), list(e.get("pushY", [])))
            if new != old:
                changes.append(f"{size} '{eid}' starts {_num(start)} px from its spot" + (", then moves at " + ", ".join(f"{_num(t)}s to {_num(y)}" for t, y in pushes) if pushes else ""))
                if old[1] != new[1] and sharing:
                    others = [s for s in sharing if new_sb["sizes"][s]["elements"].get(eid, {}).get("pushY")]
                    if others:
                        warns.append(f"'{eid}' push timing is shared with {', '.join(others)}; their push distances were kept, so check those sizes")
        if sharing:
            warns.append(f"{size}: entrance times are shared by {', '.join(sharing)} (same sequence '{seq_name}')")
        if seq.get("frames") and any(fr.get("elements") for fr in seq["frames"]):
            warns.append(f"{size}: frame-by-frame elements are timed by their holds; scenes don't change those yet")
    today = datetime.date.today().isoformat()
    head = f"Figma scenes {today}: {len(changes)} change(s), {len(warns)} note(s)"
    print(head)
    for c_ in changes:
        print("  change  " + c_)
    for w_ in warns:
        print("  note    " + w_)
    os.makedirs(os.path.join(campaign_dir, "figma"), exist_ok=True)
    with open(os.path.join(campaign_dir, "figma", "scenes-report.md"), "w") as f:
        f.write("\n".join([f"# {head}", ""] + [f"- {x}" for x in changes] + ([""] + ["**Check:**", ""] + [f"- {x}" for x in warns] if warns else [])) + "\n")
    if not apply:
        print("report only; run again with --apply to write storyboard.json")
        return new_sb
    if changes:
        shutil.copy2(sb_path, os.path.join(campaign_dir, "figma", "storyboard.before-scenes.json"))
        cl = new_sb.setdefault("changelog", [])
        entry = next((x for x in cl if x.get("version") == new_sb["version"]), None)
        if not entry:
            entry = {"version": new_sb["version"], "date": today, "changes": []}
            cl.append(entry)
        entry["changes"].append(f"Motion from Figma scenes {today}: " + "; ".join(changes[:10]))
        with open(sb_path, "w") as f:
            json.dump(new_sb, f, indent=2, ensure_ascii=False)
            f.write("\n")
        print("wrote storyboard.json")
    return new_sb


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) < 2:
        sys.exit(__doc__)
    cmd, cdir = args[0], args[1]
    opt = lambda k: args[args.index(k) + 1] if k in args else None
    if cmd == "new":       # python3 adkit.py new <dir> [client] [campaign] [version]
        new_job(cdir, *(args[2:5]))
        sys.exit(0)
    if cmd == "video":     # python3 adkit.py video <dir> [--fps 30] [--scale 2] [--gif-fps 15] [--sizes 300x250,728x90]
        video(cdir, int(opt("--fps") or 30), float(opt("--scale") or 2), int(opt("--gif-fps") or 15),
              sizes=(opt("--sizes").split(",") if opt("--sizes") else None))
        sys.exit(0)
    if cmd == "variants":  # python3 adkit.py variants <dir>   (reads variants.csv / variants.xlsx)
        sys.exit(0 if build_variants(cdir) else 1)
    if cmd == "subset-font":  # python3 adkit.py subset-font <dir> <source font> [--wght 400:800] [--extra "chars"]
        subset_font(cdir, args[2], opt("--wght"), opt("--extra") or "")
        sys.exit(0)
    if cmd == "figma-sync":  # python3 adkit.py figma-sync <dir> [snapshot.json] [--apply]
        snap = next((a for a in args[2:] if not a.startswith("--")), None)
        figma_sync(cdir, snap, "--apply" in args)
        sys.exit(0)
    if cmd == "figma-scenes":  # python3 adkit.py figma-scenes <dir> [snapshot.json] [--apply]
        snap = next((a for a in args[2:] if not a.startswith("--")), None)
        figma_scenes(cdir, snap, "--apply" in args)
        sys.exit(0)
    if cmd == "apply":     # python3 adkit.py apply <campaign_dir> <settings.json>
        apply_settings(cdir, args[2])
        sys.exit(0)
    if cmd in ("generate", "all"):
        generate(cdir)
        if load(cdir)["build"]["outlineText"]:
            outline_text(cdir)
    if cmd in ("package", "all"):
        package(cdir, opt("--gsap"), opt("--adjs"))
    if cmd in ("render", "all"):
        render(cdir)
    ok = True
    if cmd in ("validate", "all"):
        ok = validate(cdir)
    if cmd in ("preview", "all"):
        preview(cdir)
    if cmd == "export":   # everything the settings ask for: all + docs + handoff
        generate(cdir)
        if load(cdir)["build"]["outlineText"]:
            outline_text(cdir)
        for f in (package, render):
            f(cdir)
        ok = validate(cdir)
        preview(cdir)
        docs(cdir)
        asset_list(cdir)
        if load(cdir)["build"]["handoffPackage"]:
            handoff(cdir)
    if cmd == "assets":   # python3 adkit.py assets <dir>   -> dist/ASSETS.md export list (1x and 2x pixel sizes)
        asset_list(cdir)
    if cmd == "review":
        review(cdir)
    if cmd == "docs":
        docs(cdir)
    if cmd == "handoff":
        handoff(cdir)
    sys.exit(0 if ok else 1)
