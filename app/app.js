/* Display Ad Builder app, 5-stage flow: Setup, Layout, Animate, Generate, Download.
 * Each job lives in this artifact's database (jobs/<id>). A green handoff button or an action writes requests/<rid>
 * and wakes the Claude session through the comments bridge. Claude does the work (Figma, the adkit toolkit),
 * reports progress into job.busy, writes results into the job and a job.last summary, and clears job.busy.
 * While Claude has the job, a status panel replaces the stage's green button. The contract is in app/PLAYBOOK.md. */
{
  const STAGES = [["setup", "1 Setup"], ["layout", "2 Layout"], ["animate", "3 Animate"], ["generate", "4 Code"], ["download", "5 Download"]];
  const OLD_STAGE = { figma: "layout", preview: "animate", options: "generate", check: "download" };
  const REVISIONS = ["R00", "R01", "R02", "R03", "R04", "R05", "R06"];
  const SIZE_NAMES = { "300x250": "Medium rectangle", "300x600": "Half page", "160x600": "Wide skyscraper", "970x250": "Billboard",
    "728x90": "Leaderboard", "320x50": "Mobile banner", "320x100": "Large mobile banner", "300x50": "Mobile banner, small",
    "320x480": "Mobile interstitial", "300x1050": "Portrait", "970x90": "Large leaderboard", "468x60": "Banner",
    "120x600": "Skyscraper", "250x250": "Square", "336x280": "Large rectangle", "200x200": "Small square" };
  const STANDARD = ["300x250", "300x600", "160x600", "970x250", "728x90", "320x50", "320x100"];
  const SERVERS = [["cm360", "CM360"], ["dv360", "DV360"], ["gam", "Google Ad Manager"], ["google-ads", "Google Ads"], ["ttd", "The Trade Desk"],
    ["adform", "Adform"], ["flashtalking", "Flashtalking"], ["stackadapt", "StackAdapt"], ["amazon", "Amazon DSP"], ["iab", "Generic IAB"]];
  const TEMPLATES = ["Logo + photo at start, headline, copy, CTA (recommended)", "Headline first, then photo", "Key frame animations (2 to 3 frames from Figma)", "End frame only, gentle fade"];
  const OPTION_DEFAULTS = { networks: ["cm360"], clickMode: "clicktag", clickUrl: "", border: true, preloader: false, loops: "auto", backup: true, backupInZip: false,
    retina2x: true, kb: 200, mobileKb: 50, webp: false, engine: "gsap", minify: true, inject: "",
    deliver: { zips: true, backups: true, projectFile: true, mp4: false, storyboardDoc: false } };
  const PICKUP_MS = 120000;   // no word from Claude after this long: offer the chat link
  const DEFAULT_CHAT = "https://claude.ai/code/session_01NhehXoR7WgXPnZt2F6cpbA";

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;" }[c]));
  const blob = (id) => (typeof id === "string" && /^[A-Za-z0-9_-]{8,64}$/.test(id) ? "/_blob/" + id : "");
  const safePath = (p) => (typeof p === "string" && /^[A-Za-z0-9_./-]+$/.test(p) && !p.includes("..") && !p.startsWith("/") ? p : "");
  const httpsUrl = (u) => (typeof u === "string" && /^https:\/\//.test(u) ? u : "");
  const sizeWH = (s) => { const m = /^(\d{2,4})x(\d{2,4})$/.exec(s || ""); return m ? [+m[1], +m[2]] : null; };
  const ago = (ms) => { if (!ms) return ""; const s = Math.max(0, Math.round((Date.now() - ms) / 1000));
    return s < 10 ? "just now" : s < 60 ? s + " s ago" : s < 3600 ? Math.round(s / 60) + " min ago" : s < 86400 ? Math.round(s / 3600) + " h ago" : new Date(ms).toLocaleDateString(); };
  const clock = (ms) => (ms ? new Date(ms).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : "");
  const plural = (n, w) => n + " " + w + (n === 1 ? "" : "s");
  const LOCK = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="5" y="11" width="14" height="10" rx="2"></rect><path d="M8 11V7a4 4 0 018 0v4"></path></svg>';
  const TICK = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" aria-hidden="true"><path d="M5 12l5 5 9-10"></path></svg>';

  const ICON = {"restart": "<svg class=\"ic\" width=\"20\" height=\"20\" viewBox=\"0 0 20 20\" stroke=\"currentColor\" stroke-width=\"1.3\" stroke-linecap=\"round\" stroke-linejoin=\"round\" fill=\"none\" aria-hidden=\"true\"><circle cx=\"10\" cy=\"10\" r=\"7.5\"/><path d=\"M10 7v6M7 10h6\"/></svg>", "setup": "<svg class=\"ic\" width=\"20\" height=\"20\" viewBox=\"0 0 20 20\" stroke=\"currentColor\" stroke-width=\"1.3\" stroke-linecap=\"round\" stroke-linejoin=\"round\" fill=\"none\" aria-hidden=\"true\"><path d=\"M3.5 6h3M10 6h6.5M3.5 14h6.5M13.5 14h3\"/><circle cx=\"8.2\" cy=\"6\" r=\"1.7\"/><circle cx=\"11.8\" cy=\"14\" r=\"1.7\"/></svg>", "layout": "<svg class=\"ic\" width=\"20\" height=\"20\" viewBox=\"0 0 20 20\" stroke=\"currentColor\" stroke-width=\"1.3\" stroke-linecap=\"round\" stroke-linejoin=\"round\" fill=\"none\" aria-hidden=\"true\"><rect x=\"3.5\" y=\"3.5\" width=\"13\" height=\"13\" rx=\"2\"/><path d=\"M3.5 8h13M8.5 8v8.5\"/></svg>", "animate": "<svg class=\"ic\" width=\"20\" height=\"20\" viewBox=\"0 0 20 20\" stroke=\"currentColor\" stroke-width=\"1.3\" stroke-linecap=\"round\" stroke-linejoin=\"round\" fill=\"none\" aria-hidden=\"true\"><circle cx=\"10\" cy=\"10\" r=\"7.5\"/><path d=\"M8.5 7.2 13 10l-4.5 2.8z\"/></svg>", "generate": "<svg class=\"ic\" width=\"20\" height=\"20\" viewBox=\"0 0 20 20\" stroke=\"currentColor\" stroke-width=\"1.3\" stroke-linecap=\"round\" stroke-linejoin=\"round\" fill=\"none\" aria-hidden=\"true\"><path d=\"M7 6 3 10l4 4M13 6l4 4-4 4M11 5 9 15\"/></svg>", "download": "<svg class=\"ic\" width=\"20\" height=\"20\" viewBox=\"0 0 20 20\" stroke=\"currentColor\" stroke-width=\"1.3\" stroke-linecap=\"round\" stroke-linejoin=\"round\" fill=\"none\" aria-hidden=\"true\"><path d=\"M10 3.5v9M6.5 9l3.5 3.5L13.5 9M4 16.5h12\"/></svg>"};
  let db = null, comments = null, user = null, assets = null, downloads = null, uname = "", chatUrl = DEFAULT_CHAT;
  let job = null, jobId = null, unsubJob = null, concept = 0, replay = {}, projects = null, editLayout = false;

  let busyHidden = null;   // rid of the busy step whose overlay was docked with Keep working on this page
  function toast(t) { const el = $("#toast"); el.textContent = t; el.hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => (el.hidden = true), 5000); }

  // ---------- data
  function normalize(j) {
    j = Object.assign({}, j);
    if (OLD_STAGE[j.stage]) j.stage = OLD_STAGE[j.stage];
    if (OLD_STAGE[j.reached]) j.reached = OLD_STAGE[j.reached];
    if (!STAGES.some((s) => s[0] === j.stage)) j.stage = "setup";
    if (!j.revision || j.revision === "Initial layout") j.revision = "R00";   // R00 replaced the old first revision label
    return j;
  }
  const sameExcept = (a, b, keys) => { const strip = (o) => JSON.stringify(Object.assign({}, o, Object.fromEntries(keys.map((k) => [k, null])))); return strip(a) === strip(b); };
  // A change made on an earlier stage invalidates the later ones: pull `reached` back to this stage so the later stages
  // lock in the sidebar until they are redone. Navigation and bookkeeping fields don't count as changes.
  const NOT_A_CHANGE = new Set(["stage", "reached", "last", "busy", "queue", "thread", "revision", "wmj"]);
  function pullBack(fields, st) {
    if (!job || !job.reached) return fields;
    const here = st || job.stage;
    if (stageIdx(job.reached) <= stageIdx(here) || !Object.keys(fields).some((k) => !NOT_A_CHANGE.has(k))) return fields;
    // and clear what the later stages made: animations (before Animate), built code and downloads (before Download)
    const out = Object.assign({}, fields, { reached: here }), i = stageIdx(here);
    if (i < stageIdx("animate")) Object.assign(out, { previews: null, round: 0 });
    if (i < stageIdx("download")) Object.assign(out, { checks: null, checkRows: null, downloads: null, readyCount: null, adCount: null });
    return out;
  }
  async function saveJob(fields) {
    if (!jobId) return;
    fields = pullBack(fields);
    try { await db.doc("jobs/" + jobId).update(fields); }
    catch (e) { toast("Couldn't save (" + (e.code || "error") + ")."); }
  }
  function openJob(id) {
    if (unsubJob) unsubJob();
    jobId = id; job = null; concept = 0; editLayout = false; lastScreen = null;
    try { localStorage.setItem("adb-last-job", id); } catch (e) {}
    render();
    const timer = setTimeout(() => { if (!job) $("#app").innerHTML = '<p class="empty">Can\'t reach this project\'s data yet.</p>'; }, 10000);
    unsubJob = db.doc("jobs/" + id).onSnapshot((snap) => {
      clearTimeout(timer);
      if (!snap.exists) { if (!snap.metadata.fromCache) location.hash = ""; return; }
      const prev = job; job = normalize(snap.data());
      if (prev && prev.busy && !job.busy) { toast("Claude is done. Your turn."); }
      // a change that is only the feedback someone is typing doesn't redraw (it would eat the click on Apply)
      const pb = prev && (prev.brief || {}), jb = job.brief || {};
      if (prev && sameExcept(prev, job, ["fb", "brief"]) && pb.mode === jb.mode && pb.template === jb.template) { setTitle(); return; }
      render();
    }, (e) => { clearTimeout(timer); toast("This project stopped updating (" + e.code + ")."); });
  }
  async function createJob(fields) {
    const id = "j" + Date.now().toString(36);
    await db.doc("jobs/" + id).set(Object.assign({ createdMs: Date.now(), createdBy: uname, stage: "setup", reached: "setup", busy: null, revision: "R00",
      options: OPTION_DEFAULTS, fb: {}, uploads: { fonts: [], logos: [], photos: [] } }, fields));
    location.hash = "j-" + id;
    return id;
  }
  async function loadProjects() {
    try {
      const snap = await db.collection("jobs").orderBy("createdMs", "desc").limit(30).get();
      projects = snap.docs.map((d) => Object.assign({ id: d.id }, normalize(d.data()))).filter((p) => !p.archived);
    } catch (e) { projects = []; }
    if (!jobId) render();
  }

  // ---------- the bridge: queue a request and wake Claude
  const QUEUEABLE = new Set(["apply-feedback", "animate-size"]);   // may wait behind running work; Claude takes feedback before more rendering
  async function request(action, payload, label, stage, extra) {
    if (!jobId) return;
    if (request.inflight) return;
    const queued = !!(job && job.busy);
    if (queued && !QUEUEABLE.has(action)) { toast("Claude is still working on the last step."); return; }
    request.inflight = true; setTimeout(() => (request.inflight = false), 4000);   // stops a double-click sending twice
    const rid = "r" + Date.now().toString(36), now = Date.now();
    const st = stage || (job && job.stage) || "setup";
    try {
      await db.doc("requests/" + rid).set({ jobId, action, payload: payload || {}, status: "queued", by: uname, createdMs: now, priority: QUEUEABLE.has(action) ? 1 : 0 });
      if (queued) await db.doc("jobs/" + jobId).update({ queue: (job.queue || []).concat([{ rid, action, label: label || action, sinceMs: now }]) });
      else await db.doc("jobs/" + jobId).update(pullBack({ busy: Object.assign({ action, rid, stage: st, label: label || action, progress: "Waiting for Claude…", sinceMs: now }, extra || {}), last: null, request: action }, st));
    } catch (e) { toast("Couldn't save the request (" + (e.code || "error") + ")."); return; }
    const text = `Ad Builder request ${rid}: ${action} for job ${jobId}. Details: requests/${rid} and jobs/${jobId} in this app's database.`;
    try {
      let res = null;
      if (job && job.thread) { try { res = await comments.sendToClaude({ threadId: job.thread, text }); } catch (e) { res = null; } }
      if (!res) {
        res = await comments.sendToClaude({ anchor: await comments.anchorFor($("h1") || document.body), text });
        await db.doc("jobs/" + jobId).update({ thread: res.threadId });
      }
    } catch (e) {
      const why = e && e.code === "consent_required" ? "Allow this app to comment for you, then try again."
        : "Claude isn't reachable right now. The request is saved and runs when the Ad Builder chat is open.";
      if (!queued) await db.doc("jobs/" + jobId).update({ busy: Object.assign({ action, rid, stage: st, label: label || action, sinceMs: now }, extra || {}, { progress: why, unreachable: true }) });
    }
  }

  async function upload(file) {
    if (!assets) { toast("Uploads need editor access to this app."); return null; }
    const ext = (file.name.split(".").pop() || "").toLowerCase();
    const types = { woff2: "font/woff2", woff: "font/woff", ttf: "font/ttf", otf: "font/otf", json: "application/json", csv: "text/csv",
      xlsx: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
      png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", webp: "image/webp", gif: "image/gif", svg: "image/svg+xml", tif: "image/tiff", tiff: "image/tiff", zip: "application/zip" };
    try {
      const r = await assets.upload(file, types[ext] ? { type: types[ext] } : undefined);
      return { name: file.name, id: r.id, kb: Math.round(r.sizeBytes / 1024) };
    } catch (e) { toast(file.name + ": " + (e.code === "unsupported_type" ? "that file type can't be uploaded." : "upload failed (" + e.code + ").")); return null; }
  }

  // ---------- shared pieces
  const stageIdx = (s) => STAGES.findIndex((x) => x[0] === s);
  const busyHere = (st) => !!(job && job.busy && (job.busy.stage || job.stage) === st);
  const conceptsOf = () => (job.figma && job.figma.concepts) || [];
  const selectedSizes = () => (job.sizes && job.sizes.length ? job.sizes : STANDARD.map((s, i) => ({ size: s, selected: true, master: i === 0 }))).filter((s) => s.selected);

  function stepsNav(cur) {
    const i = stageIdx(cur);
    const reached = Math.max(i, job && job.reached ? stageIdx(job.reached) : -1);
    // left nav, modelled on the Claude desktop sidebar: a top action row, then the stages as rows
    const rows = STAGES.map((s, k) => {
      const lab = `${ICON[s[0]] || ""}<span class="lbl">${esc(s[1])}</span>`;
      if (!jobId) return `<span class="nav-row off" title="${esc(s[1])}">${lab}</span>`;
      return (k !== i && k <= reached)
        ? `<button type="button" class="nav-row ${k < i ? "done" : "ahead"}" data-act="stage" data-stage="${s[0]}" title="${esc(s[1])}">${lab}</button>`
        : `<span class="nav-row ${k === i ? "on" : k < i ? "done" : "off"}"${k === i ? ' aria-current="step"' : ""} title="${esc(s[1])}">${lab}</span>`;
    }).join("");
    $("#nav").innerHTML = (jobId
      ? `<button type="button" class="nav-row" data-restart title="Restart">${ICON.restart}<span class="lbl">Restart</span></button>`
      : `<span class="nav-row on" aria-current="page" title="New project">${ICON.restart}<span class="lbl">New project</span></span>`)
      + `<hr class="nav-sep"><div class="nav-h">Stages</div>` + rows + `<hr class="nav-sep">`;
    const pj = $("#project");
    if (!jobId || !job) { pj.innerHTML = ""; return; }
    pj.innerHTML = `<div class="nav-h">Project</div><div class="proj-name" title="${esc(job.wmj || "Untitled")}">${esc(job.wmj || "Untitled")}</div><label class="rev"><span>Revision</span><select data-job="revision" title="Revision. It only changes when you change it.">${REVISIONS.map((r) => `<option ${r === job.revision ? "selected" : ""}>${esc(r)}</option>`).join("")}</select></label><button type="button" class="small side-save" data-act="save-project">Save a project file</button>`;
  }

  // status panel: replaces a stage's green button while Claude has the job
  function statusPanel() {
    const b = job.busy;
    if (!b) return "";
    const q = (job.queue || []).length ? `<div class="soft">Up next: ${esc(job.queue.map((x) => x.label).join(", "))}</div>` : "";
    if (b.ask) {
      return `<div class="status ask" aria-live="polite"><div class="status-head"><span class="dot"></span><b>Needs you</b><span class="when" data-ago="${b.ask.ms || b.sinceMs}">Asked ${ago(b.ask.ms || b.sinceMs)}</span></div>
        <div>${esc(b.ask.q)}</div><div class="row">${(b.ask.choices || []).map((c, k) => `<button type="button" class="${k ? "small" : "dark small"}" data-act="answer" data-k="${k}">${esc(c)}</button>`).join("")}</div>${q}</div>`;
    }
    if (!b.startedMs) {
      const late = Date.now() - (b.sinceMs || 0) > PICKUP_MS || b.unreachable;
      return `<div class="status wait" aria-live="polite"><div class="status-head"><span class="spin"></span><b>${late ? "Claude hasn't picked this up yet" : "Waiting for Claude"}</b><span class="when" data-ago="${b.sinceMs}">Sent ${ago(b.sinceMs)}</span></div>
        <div>${esc(b.label)}. ${late ? "Your request is saved. Open the Ad Builder chat and Claude will start on it." : "Your request is saved; Claude usually starts within a minute."}</div>
        <div class="row">${late ? `<a class="btn small" href="${esc(httpsUrl(chatUrl) || DEFAULT_CHAT)}" target="_blank" rel="noopener">Open the Claude chat</a>` : ""}<button type="button" class="small" data-act="cancel-busy">Cancel request</button></div>${q}</div>`;
    }
    return `<div class="status work" aria-live="polite"><div class="status-head"><span class="spin"></span><b>Claude is working</b><span class="when"><span data-ago="${b.startedMs}">Started ${ago(b.startedMs)}</span>${b.updatedMs ? ` · <span data-ago="${b.updatedMs}">updated ${ago(b.updatedMs)}</span>` : ""}</span></div>
      <div><b>${esc(b.label)}.</b> ${esc(b.progress || "")}</div>${q}</div>`;
  }
  function lastPanel(st) {
    const l = job.last;
    if (!l || (l.stage && l.stage !== st) || job.busy) return "";
    if (l.ok === false) {
      return `<section class="status fail" aria-live="polite"><div class="status-head"><b>Didn't finish</b><span class="when" data-ago="${l.ms}">Stopped ${ago(l.ms)}</span></div>
        <div>${esc(l.text)}</div><div class="row">${l.retry ? `<button type="button" class="dark small" data-act="retry">Try again</button>` : ""}<button type="button" class="small" data-act="dismiss-last">Dismiss</button></div></section>`;
    }
    return `<section class="status done" aria-live="polite"><div class="status-head">${TICK}<b>Done</b><span class="when" data-ago="${l.ms}">Finished ${ago(l.ms)}</span><button type="button" class="link" data-act="dismiss-last" aria-label="Dismiss">Dismiss</button></div>
      <div>${esc(l.text)}</div></section>`;
  }
  // the sticky bar at the foot of each stage: summary on the left, the green handoff (or the status panel) on the right
  function handoff(st, summary, label, act, ready, why, extra) {
    if (busyHere(st) || (job.busy && st === job.stage)) {
      // while Claude has the step: a full overlay; "Keep working on this page" docks it back into the sticky bar
      if (busyHidden && busyHidden === (job.busy.rid || job.busy.sinceMs)) return `<div class="handoff working"><div class="grow">${statusPanel()}</div><button type="button" class="link busy-show" data-busy-show>Show full screen</button></div>`;
      return `<div class="busy-overlay" role="dialog" aria-modal="true" aria-label="Claude has this step"><div class="busy-modal"><div class="grow">${statusPanel()}</div></div></div>`;
    }
    return `<div class="handoff"><div class="soft-ink">${summary || ""}</div><div class="row">${extra || ""}${ready ? "" : `<span class="soft">${esc(why || "")}</span>`}
      <button type="button" class="go" data-act="${act}" ${ready ? "" : "disabled"}>${ready ? "" : LOCK}${esc(label)}</button></div></div>`;
  }
  function drop(kind, label, hint, accept, multiple = true, inner = "") {
    return `<label class="drop" data-drop="${kind}"><b>${esc(label)}</b><span class="soft">${esc(hint)}</span>${inner}
      <input type="file" data-upload="${kind}" accept="${accept}" ${multiple ? "multiple" : ""}></label>`;
  }
  const fileList = (arr) => (arr && arr.length ? `<div class="files">${arr.map((f) => `<span>✓ ${esc(f.name)}${f.kb ? " · " + f.kb + " KB" : ""}</span>`).join("")}</div>` : "");
  const figmaLink = () => httpsUrl(job.figmaUrl) && /^https:\/\/(www\.)?figma\.com\//.test(job.figmaUrl) ? job.figmaUrl : "";

  // ---------- assets list (Layout): one row per captured asset, a preferred export format, and Replace (click or drop a file)
  const ASSET_FORMATS = ["PNG", "JPG", "SVG", "PDF"];   // Figma's export formats
  function assetList(a) {
    const fmts = job.assetFormats || {}, reps = job.replacements || {};
    const pill = (x) => {
      const r = reps[x.id];
      if (r && !r.done) return '<span class="pill info">Replacing…</span>';
      if (x.missing) return '<span class="pill bad">Missing</span>';
      if (x.scale != null && x.scale < 2) return `<span class="pill warn" title="The source gives ${esc(x.scale)} pixels per layer pixel; 2 are needed">Low res · ${esc(x.scale)}x</span>`;
      return '<span class="pill ok">Ready</span>';
    };
    const low = a.list.some((x) => x.scale != null && x.scale < 2);
    return `<div class="row"><span class="pill ${a.total && a.ready >= a.total ? "ok" : "warn"}">${a.ready} of ${a.total} ready</span>${a.summary ? `<span class="soft">${esc(a.summary)}</span>` : ""}</div>
      <div class="alist" role="table" aria-label="Assets"><div class="arow ahead" role="row"><span role="columnheader">Asset</span><span role="columnheader">Size</span><span role="columnheader">Status</span><span role="columnheader">Format</span><span></span></div>
      ${a.list.map((x) => {
        const f = fmts[x.id] || x.format || (x.kind === "photo" ? "JPG" : x.kind === "logo" || x.kind === "cta" ? "SVG" : "PNG");
        return `<div class="arow" role="row" data-rdrop="${esc(x.id)}"><span class="aname"><b>${esc(x.name)}</b><span class="soft">${esc(x.kind || "image")} · ${esc(Math.round(x.w))}×${esc(Math.round(x.h))}${reps[x.id] ? " · " + esc(reps[x.id].name) : ""}</span></span>
          <span>${esc(x.frame || "")}</span><span>${pill(x)}</span>
          <select data-asset-fmt="${esc(x.id)}" aria-label="Format for ${esc(x.name)}">${ASSET_FORMATS.map((o) => `<option ${o === f ? "selected" : ""}>${o}</option>`).join("")}</select>
          <label class="btn small replace">Replace<input type="file" data-replace="${esc(x.id)}" accept=".png,.jpg,.jpeg,.svg,.pdf,.webp" hidden></label></div>`;
      }).join("")}</div>
      <p class="soft" style="margin:0">Drag a file onto a row, or click Replace, to swap that asset.${low ? " Low res: place a larger image in Figma and click Recheck Figma, or replace it with a file at least 2x the layer size." : ""}</p>`;
  }

  // ---------- screens
  const screens = {
    start() {
      const list = projects === null ? '<p class="soft" style="margin:0">Loading projects…</p>'
        : !projects.length ? '<p class="soft" style="margin:0">No saved projects yet.</p>'
        : `<div class="plist">${projects.map((p) => `<a href="#j-${esc(p.id)}" class="proj"><span class="grow"><b>${esc(p.wmj || "Untitled")}</b>
            <span class="soft">${esc(p.revision)} · ${esc((STAGES[stageIdx(p.stage)] || STAGES[0])[1].replace(/^\d /, ""))} · ${esc(((p.figma && p.figma.concepts) || []).length ? plural(p.figma.concepts.length, "concept") : "not connected")}${p.busy ? " · Claude working" : ""}</span></span>
            <span class="soft">${esc(new Date(p.createdMs || 0).toLocaleDateString())}</span></a>`).join("")}</div>`;
      return `<div><h1>Start a display ad project</h1><p class="muted" style="margin:6px 0 0">Two ways in. Both run the same five stages; a saved project skips whatever is still valid.</p></div>
      <div class="grid">
        <section class="card ${startFile.pick === 1 ? "accent" : ""}" data-pick="1"><div class="eyebrow">1 · NEW PROJECT</div><h2>Start from a 300x250 in Figma</h2>
          <p class="muted" style="margin:0;font-size:14px">Paste the link to the approved 300x250, or to a page holding several concepts.</p>
          <label class="field">Figma link<input type="url" id="new-figma" placeholder="https://www.figma.com/design/…"></label>
          <label class="field">WMJ Job<input type="text" id="new-wmj" placeholder="Job number and name from Workamajig"></label>
          <div><button class="go" data-act="start-new" type="button">Connect to Figma</button></div></section>
        <section class="card ${startFile.pick === 2 ? "accent" : ""}" data-pick="2"><div class="eyebrow">2 · RESUME OR EXTEND A PROJECT</div><h2>Open a saved storyboard</h2>
          <p class="muted" style="margin:0;font-size:14px">Pick up where a job left off, or point it at a duplicated Figma file for a campaign extension.</p>
          ${(() => { const typed = ($("#open-figma") || {}).value || "", saved = (startFile.meta && startFile.meta.figmaUrl) || "";
            return `<label class="field">Figma link <span class="soft" style="font-weight:400">${!typed && saved ? "Filled in from the storyboard. Paste a duplicate's link to extend the campaign." : "The Figma file to continue in. Left empty, the storyboard's own link is used."}</span>
              <input type="url" id="open-figma" value="${esc(typed || saved)}" placeholder="https://www.figma.com/design/…"></label>`; })()}
          ${startFile.f ? "" : drop("start-storyboard", "Drop storyboard.json", "or browse. A project file zip from Download works too.", ".json,.zip", false)}
          ${startFile.f ? `<div class="openbox"><div class="spread"><span style="font-weight:700">✓ ${esc(startFile.f.name)}</span><a href="#" class="soft" data-act="start-clear">Choose another file</a></div>
            <div class="grid" style="grid-template-columns:1.6fr 1fr;gap:12px"><label class="field">WMJ Job<input type="text" id="open-wmj" value="${esc((startFile.meta && startFile.meta.wmj) || "")}"></label>
              <label class="field">Revision<select id="open-rev">${REVISIONS.map((r) => `<option ${startFile.meta && startFile.meta.revision === r ? "selected" : ""}>${esc(r)}</option>`).join("")}</select></label></div>
            ${startFile.meta && startFile.meta.line ? `<p class="soft" style="margin:0">${esc(startFile.meta.line)} You set the revision; saving never changes it.</p>` : ""}</div>` : ""}
          <div><button class="go" data-act="start-open" type="button" id="start-open" ${startFile.f ? "" : "disabled"}>Re-link and continue</button></div>
          <details class="sub"><summary>What happens when you continue a saved project</summary>
            <ul style="margin:10px 0 0;padding-left:20px;font-size:14px;line-height:1.7"><li><b>Nothing changed in Figma:</b> opens on Generate with every option set.</li>
            <li><b>Some frames changed:</b> opens on Layout with a list of what changed. Only those sizes are re-checked and re-animated.</li>
            <li><b>New sizes in Figma:</b> laid out and animated from their closest sibling, then flagged for review.</li></ul></details>
          ${projects && projects.length ? `<details class="sub"><summary>Recent projects in this app (${projects.length})</summary><div style="margin-top:10px">${list}</div></details>` : ""}</section>
      </div>`;
    },

    setup() {
      const f = job.figma || {}, sizes = job.sizes && job.sizes.length ? job.sizes : STANDARD.map((s, i) => ({ size: s, selected: true, master: i === 0 }));
      const nC = (f.concepts || []).length || 1, nS = sizes.filter((s) => s.selected).length, busy = busyHere("setup");
      const fonts = (f.fonts || []).map((x) => x.family + " " + x.style);
      return `<div><h1>Set up the job</h1><p class="muted" style="margin:6px 0 0">Confirm the Figma connection, set the revision and choose sizes. Then hand it to Claude for layout.</p></div>
      ${lastPanel("setup")}
      ${f.connected && !f.error ? "" : `<section class="card"><div class="row" style="font-weight:600">${f.connected ? `<span class="pill ok">Connected to Figma</span> ${esc(f.fileName || "")}` : f.error ? '<span class="pill bad">Not connected</span>' : '<span class="pill info">Connecting…</span>'}</div>
        <p style="margin:0;font-size:14px" class="muted">${esc(f.error || f.summary || "Claude is reading the file.")}${fonts.length && !f.error ? " Fonts used: " + esc(fonts.join(", ")) + "." : ""}</p>
        ${(f.concepts || []).length ? `<div class="row">${f.concepts.map((c) => `<span class="chip">${esc(c.name)}</span>`).join("")}</div>` : ""}
        <div class="grid3">
          <label class="field">Figma link<input type="url" data-job="figmaUrl" value="${esc(job.figmaUrl || "")}"></label>
          <label class="field">WMJ Job<input type="text" data-job="wmj" value="${esc(job.wmj || "")}"></label>
          <label class="field">Revision<select data-job="revision">${REVISIONS.map((r) => `<option ${r === job.revision ? "selected" : ""}>${esc(r)}</option>`).join("")}</select></label></div>
        <p class="soft" style="margin:0">The revision only changes when you change it. Internal rounds keep the same number until the client sees it.</p>
        ${f.error || (job.figmaUrl && f.fileKey && !job.figmaUrl.includes(f.fileKey)) ? `<div><button class="small dark" data-act="connect" type="button" ${busy ? "disabled" : ""}>Connect to this link</button></div>` : ""}</section>`}
      <section class="card"><h2>Layout options and sizes</h2>
        <div class="${busy ? "locked" : ""}" ${busy ? 'aria-disabled="true"' : ""} style="display:flex;flex-direction:column;gap:14px">
        <label class="check"><input type="checkbox" data-field="separatePages" ${job.separatePages === true ? "checked" : ""}><span><b>Move each concept to its own page</b><br><span class="soft">"Option 1", "Option 2"… each with its full set of sizes.</span></span></label>
        <label class="check"><input type="checkbox" data-field="keyFrames" ${job.keyFrames ? "checked" : ""}><span><b>Key frame animations</b><br><span class="soft">The ad plays 2 or 3 key frames you design in Figma. Next to each size, duplicate it and name the copies "300x250 @ 2", "300x250 @ 3". Layers with the same name move between frames; new ones enter. Add a hold time if you like: "300x250 @ 2 · 2.5s".</span></span></label>
        <div class="spread"><h3>Sizes</h3><span class="soft">The standard 7 are selected</span></div>
        <div class="sizes">${sizes.map((s, i) => `<label class="size ${s.selected ? "on" : ""}"><input type="checkbox" data-size="${i}" ${s.selected ? "checked" : ""} ${s.master ? "disabled" : ""}>
          <b>${esc(s.size)}</b><span class="soft" style="flex:1">${esc(SIZE_NAMES[s.size] || "Custom")}</span>${s.master ? '<span class="pill info">Master</span>' : ""}</label>`).join("")}</div>
        <div class="row" style="align-items:flex-end"><label class="field" style="width:170px">Custom size<input type="text" id="custom-size" placeholder="e.g. 600x500"></label>
          <button class="small" type="button" data-act="add-size">Add size</button></div>
        ${job.laidOut ? `<div class="row" style="border-top:1px solid var(--line2);padding-top:14px"><button type="button" class="primary" data-act="layout" ${job.busy ? "disabled" : ""}>Lay out sizes again</button></div>` : ""}</div></section>
      <section class="card dim"><div class="spread"><h2>Versions from a sheet</h2><span class="pill">Coming soon</span></div>
        <p class="soft" style="margin:0">A/B testing: one row per version (headline, image, landing page, language). Each row gets a full set of sizes with the approved layout and motion.</p></section>
      ${job.laidOut
        ? handoff("setup", esc(job.laidOut) + " laid out in Figma", "Continue to Layout", "to-layout", true, "")
        : handoff("setup", `${nC} concept${nC > 1 ? "s" : ""} × ${nS} sizes = ${nC * nS} frames`, "Send to Figma", "layout", !!f.connected, "Connect to Figma first")}`;
    },

    layout() {
      const done = !!job.layoutDoneMs && !editLayout, busy = busyHere("layout");
      const allIssues = job.layoutIssues || [], open = allIssues.filter((i) => i.status === "open");
      const fixedNotes = allIssues.filter((i) => i.status === "fixed").map((i) => `${i.size}: ${i.fixNote || "Fixed by Claude. " + i.text}`);
      const notes = job.figmaNotes || [];
      const fl = figmaLink();
      const num = (n) => `<span class="num">${n}</span>`;
      const prompt = `<details class="yourturn" ${done ? "" : "open"}><summary>${done ? `${TICK}<span class="h">Clean up the layouts in Figma</span><span class="when">Done designing · ${esc(clock(job.layoutDoneMs))}</span>`
          : `<span class="tag">Your turn</span><span class="h big">Clean up the layouts in Figma</span><span class="when">Claude is finished in Figma${job.laidOut ? " · " + esc(job.laidOut) : ""}</span>`}</summary>
        <div class="body">${done ? `<p class="muted" style="margin:0">Changed something else in Figma? Click Done designing again to re-read the file and re-check.</p>`
          : `<p style="margin:0;font-size:15px">${esc(job.figmaSummary || "Claude laid out every size. Page 1 is untouched.")} Nothing else happens until you've cleaned them up and clicked <b>Done designing</b>.</p>`}
        <div class="stepline">${num(1)}<div><b>Open the file in Figma</b><div style="margin-top:8px">${fl ? `<a class="btn small" href="${esc(fl)}" target="_blank" rel="noopener">Open in Figma</a>` : '<span class="soft">No Figma link saved. Add it in Setup.</span>'}</div></div></div>
        <div class="stepline">${num(2)}<div><b>Clean up the layouts</b>${notes.length ? `<ul>${notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>` : '<p class="soft" style="margin:4px 0 0">Rebreak copy, check crops and contrast in every size.</p>'}</div></div>
        <div class="stepline">${num(3)}<div><b>Come back and click Done designing</b><div class="row" style="margin-top:8px"><button type="button" class="${done ? "dark small" : "go"}" data-act="done-designing" ${job.busy ? "disabled" : ""}>Done designing</button>
          <span class="soft">Claude re-reads Figma, exports the assets and checks every size</span></div></div></div></div></details>`;
      if (!done) {
        return `<div><h1>Layout</h1><p class="muted" style="margin:6px 0 0">Your turn in Figma. Clean up the sizes Claude laid out, then click Done designing.</p></div>
        ${lastPanel("layout")}${prompt}
        ${handoff("layout", busy ? "" : "Waiting for your cleanup in Figma", "Layout complete", "to-animate", false, "Unlocks after Done designing and the layout check")}`;
      }
      const a = job.assets || {}, ups = job.uploads || {};
      const attention = a.issues || [];
      const fails = open.filter((i) => i.severity === "fail").length, warns = open.length - fails;
      const left = []; if (fails) left.push(`fix ${fails} in Figma`); if (warns) left.push(`fix or accept ${plural(warns, "warning")}`);
      return `<div><h1>Layout</h1><p class="muted" style="margin:6px 0 0">Your cleanup is in. Check the assets and clear the layout issues to finish.</p></div>
      ${lastPanel("layout")}
      <section class="card ${busy ? "locked" : ""}"><h2>Layout check</h2>
        ${fixedNotes.length ? `<div class="worth"><b>Worth a look</b> (fixed by Claude)<ul>${fixedNotes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul></div>` : ""}
        ${open.length ? open.map((it) => issueRow(it, allIssues.indexOf(it), "issue")).join("") : '<p class="soft" style="margin:0">No open layout problems.</p>'}
        ${allIssues.filter((i) => i.status === "accepted").length ? `<details class="sub"><summary>${plural(allIssues.filter((i) => i.status === "accepted").length, "accepted warning")}</summary>${allIssues.filter((i) => i.status === "accepted").map((it) => issueRow(it, allIssues.indexOf(it), "issue")).join("")}</details>` : ""}
        <div style="display:flex;flex-direction:column;align-items:flex-start;gap:6px"><button type="button" class="primary" data-act="done-designing" ${job.busy ? "disabled" : ""}>Recheck Figma</button><span class="soft">Fixed something in Figma? Claude re-reads every size, re-exports the assets and checks again.</span></div></section>
      <section class="card ${busy ? "locked" : ""}"><div class="spread"><h2>Assets</h2><span class="soft">${a.ms ? "Exported from Figma " + esc(ago(a.ms)) : "Exported from Figma on Done designing"}</span></div>
        ${(a.list || []).length ? assetList(a) : drop("assets", "Vector and image assets", "Drop a file to add or replace one, e.g. an SVG logo, a hi-res photo or a Figma export zip.", ".svg,.png,.jpg,.jpeg,.webp,.zip", true,
          `<span class="pill ${a.total && a.ready >= a.total ? "ok" : "warn"}">${a.total ? `${a.ready} of ${a.total} ready` : "Not exported yet"}</span>${a.summary ? `<span class="soft">${esc(a.summary)}</span>` : ""}`)}
        <p class="soft" style="margin:0">Type: every text layer is exported from Figma as outlines, one SVG per line, so no font files are needed. The text stays editable in Figma.</p>
        ${(ups.assets || []).length ? `<div class="row"><span class="soft">${plural(ups.assets.length, "file")} dropped here</span><button class="small dark" type="button" data-act="use-assets">Use these files</button></div>` : ""}
        ${attention.length && !(a.list || []).length ? `<div class="tablebox"><div class="attn-h">Needs attention (${attention.length})</div>${attention.map((x) => `<div class="attn"><span class="pill ${x.kind === "missing" ? "bad" : "warn"}">${x.kind === "missing" ? "Missing" : x.kind === "low" ? "Low res" : "Check"}</span><span>${esc(x.text)}</span></div>`).join("")}</div>` : ""}
        <p class="soft" style="margin:0">Photos are captured exactly as they sit in Figma, crops and Photoshop work included. If one looks off, export it from Figma and replace it here.</p>
        <div style="display:flex;flex-direction:column;align-items:flex-start;gap:6px"><button type="button" class="primary" data-recheck-assets ${job.busy ? "disabled" : ""}>Recheck</button><span class="soft">Changed an image in Figma? Claude re-reads every image layer, recaptures it and checks it's 2x.</span></div></section>
      ${handoff("layout", left.length ? "To finish: " + esc(left.join(", ")) : "", "Layout complete", "to-animate", !left.length, "Unlocks when nothing is open")}`;
    },

    animate() {
      const pv = job.previews || {}, cs = pv.concepts || [], b = job.brief || {}, busy = busyHere("animate");
      const ci = Math.min(concept, Math.max(cs.length - 1, 0)), c = cs[ci] || { sizes: [] };
      const fb = ((job.fb || {})[c.name]) || { global: "", sizes: {} };
      const notes = (fb.global ? 1 : 0) + Object.values(fb.sizes || {}).filter((v) => v && v.trim()).length;
      const status = (x) => x.status || (x.sizes && x.sizes.length ? "ready" : "queued");
      const ready = cs.filter((x) => status(x) === "ready").length;
      const chip = (s) => s === "ready" ? '<span class="pill ok">Ready</span>' : s === "rendering" ? '<span class="pill info">Rendering</span>' : '<span class="pill">Queued</span>';
      const useTpl = b.mode !== "describe";
      const brief = `<section class="card ${busy && !cs.length ? "locked" : ""}"><h2>Motion brief</h2>
        <fieldset class="radios"><legend>How do you want to set the motion?</legend>
          <div class="rcard ${useTpl ? "on" : ""}"><label class="check"><input type="radio" name="bmode" data-brief="mode" value="template" ${useTpl ? "checked" : ""}><b>Use a template</b></label>
            <select data-brief="template" ${useTpl ? "" : "disabled"} aria-label="Template">${(() => { const cur = job.keyFrames ? TEMPLATES[2] : (/^Frame by frame/.test(b.template || "") ? TEMPLATES[2] : (b.template || TEMPLATES[0]));
              return TEMPLATES.map((t) => `<option ${t === cur ? "selected" : ""} ${job.keyFrames && t !== TEMPLATES[2] ? "disabled" : ""}>${esc(t)}</option>`).join(""); })()}</select>${job.keyFrames ? '<span class="soft" style="display:block;margin-top:6px">Key frame animations is on in Set up, so the other templates are off.</span>' : ""}</div>
          <div class="rcard ${useTpl ? "" : "on"}"><label class="check"><input type="radio" name="bmode" data-brief="mode" value="describe" ${useTpl ? "" : "checked"}><b>Describe what I want</b></label>
            <textarea rows="3" data-brief="text" aria-label="Describe the motion" ${useTpl ? "disabled" : ""} placeholder="e.g. Photo eases in, then the headline and body. Enroll now pops last with the logo. About 7 seconds.">${esc(b.text || "")}</textarea></div></fieldset>
        <div class="row"><button class="dark" type="button" data-act="animate" ${job.busy ? "disabled" : ""}>${cs.length ? "Re-animate every concept" : "Animate and preview"}</button>${cs.length ? '<span class="soft">Starts the motion over from this brief. Feedback rounds so far are kept in the project.</span>' : ""}</div></section>`;
      const panel = cs.length ? `<div class="tabwrap"><div class="tabbar"><div role="tablist" aria-label="Concepts" class="tabrow">${cs.map((x, i) => `<button type="button" role="tab" aria-selected="${i === ci}" data-act="concept" data-i="${i}">${esc(x.name)}${chip(status(x))}</button>`).join("")}</div>
          <a href="#" data-act="back-to-figma">Back to Figma (keeps your motion feedback)</a></div>
        <div role="tabpanel" class="tabpanel">
          ${job.last && job.last.ok === false ? lastPanel("animate") : ""}
          ${status(c) !== "ready" ? `<p class="empty">${esc(c.name)} is ${status(c) === "rendering" ? "rendering now" : "queued"}. Review the ready options meanwhile; it appears here when it's done.</p>` : `
          <label class="field" style="font-size:15px;font-weight:700">Feedback for every ${esc(c.name)} size
            <textarea rows="3" data-fb="global" placeholder="e.g. Bring the logo in within the first 3 seconds. Hold the end frame a beat longer.">${esc(fb.global || "")}</textarea></label>
          ${(job.changes || []).length ? `<details class="sub"><summary>What changed in the last round</summary><ul>${job.changes.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></details>` : ""}
          <div class="ads">${c.sizes.map((s) => adCard(s, fb)).join("")}</div>`}
        </div></div>` : (busy ? "" : lastPanel("animate"));
      return `<div><h1>Animate</h1><p class="muted" style="margin:6px 0 0">Write a brief, preview every size at actual size, and give feedback until it's right.</p></div>
      ${brief}${panel}
      ${handoff("animate", "", "Approve animations", "to-generate", cs.length > 0 && ready === cs.length, cs.length ? `Unlocks when all ${cs.length} concepts are ready` : "Animate first")}`;
    },

    generate() {
      const o = Object.assign({}, OPTION_DEFAULTS, job.options || {}), d = Object.assign({}, OPTION_DEFAULTS.deliver, o.deliver || {});
      const cb = (key, label, hint, on) => `<label class="check"><input type="checkbox" data-opt="${key}" ${on ? "checked" : ""}><span><b>${esc(label)}</b>${hint ? `<br><span class="soft">${esc(hint)}</span>` : ""}</span></label>`;
      const nC = conceptsOf().length || 1, nS = selectedSizes().length, busy = busyHere("generate");
      const nets = SERVERS.filter(([k]) => o.networks.includes(k)).map(([, n]) => n).join(", ") || "no ad server";
      return `<div><h1>Generate</h1><p class="muted" style="margin:6px 0 0">Production settings. House defaults are set, and a resumed project brings its own.</p></div>
      ${lastPanel("generate")}
      <div class="${busy ? "locked" : ""}" style="display:flex;flex-direction:column;gap:20px">
      <section class="card"><h2>Delivery</h2>
        <div style="font-size:13px;font-weight:600">Ad servers <span class="soft" style="font-weight:400">(one set of zips per server; a CM360 tag runs on every DSP in a buy)</span></div>
        <div class="sizes" style="grid-template-columns:repeat(auto-fill,minmax(170px,1fr))">${SERVERS.map(([k, n]) => `<label class="size"><input type="checkbox" data-net="${k}" ${o.networks.includes(k) ? "checked" : ""}>${esc(n)}</label>`).join("")}</div>
        <fieldset class="radios" style="max-width:640px"><legend>Click-through</legend>
          <div class="rcard ${o.clickMode !== "custom" ? "on" : ""}"><label class="check"><input type="radio" name="clickmode" data-opt="clickMode" value="clicktag" ${o.clickMode !== "custom" ? "checked" : ""}><span><b>Click tag</b> <span class="soft">(recommended)</span><br><span class="soft">The ad server puts in the landing page and tracks the click (IAB clickTag). Set the URL in CM360, DV360 or the DSP when you traffic the ads.</span></span></label>
            ${o.clickMode !== "custom" ? `<label class="field" style="margin-left:28px">Fallback URL <span class="soft" style="font-weight:400">optional, only used when the ad runs outside an ad server, e.g. a test page</span><input type="url" data-opt="clickUrl" value="${esc(o.clickUrl)}" placeholder="https://"></label>` : ""}</div>
          <div class="rcard ${o.clickMode === "custom" ? "on" : ""}"><label class="check"><input type="radio" name="clickmode" data-opt="clickMode" value="custom" ${o.clickMode === "custom" ? "checked" : ""}><span><b>Custom URL</b><br><span class="soft">The landing page is built into each ad. For publisher-direct buys with no ad server. An ad server can still override it.</span></span></label>
            ${o.clickMode === "custom" ? `<label class="field" style="margin-left:28px">Landing page URL<input type="url" data-opt="clickUrl" value="${esc(o.clickUrl)}" placeholder="https://"></label>` : ""}</div></fieldset></section>
      <div class="grid">
        <section class="card"><h2>Banner</h2>
          ${cb("border", "1 px border", "Color #c8c8c8", o.border)}${cb("preloader", "Preloader", "Spinner until images and fonts are ready", o.preloader)}
          <label class="field">Loops<select data-opt="loops">${[["auto", "As animated"], ["1", "1"], ["2", "2"], ["3", "3"]].map(([v, t]) => `<option value="${v}" ${String(o.loops) === v ? "selected" : ""}>${t}</option>`).join("")}</select></label>
          ${(() => { const ps = ((job.previews && job.previews.concepts) || []).flatMap((c) => c.sizes || []), t = ps.length ? Math.max(...ps.map((s) => +s.dur || 0)) : 0;
            const n = String(o.loops) === "auto" ? Math.max(1, ...ps.map((s) => +s.loops || 1)) : +o.loops || 1, tot = Math.round(t * n * 100) / 100;
            return t ? `<p class="soft" style="margin:-6px 0 0">${t} s × ${plural(n, "loop")} = ${tot} s total${tot > 15 ? " · over the 15 s most publishers allow" : ""}</p>` : '<p class="soft" style="margin:-6px 0 0">Run time shows here once the ads are animated.</p>'; })()}
          ${cb("retina2x", "Retina 2x images", "Uses the 2x exports from Layout", o.retina2x)}
          <div class="row" style="font-size:14px"><span style="font-size:13px;font-weight:600;width:100%">Size target per ad</span>
            <input type="text" data-opt="kb" value="${esc(o.kb)}" style="width:80px" aria-label="Size target in KB"> KB, mobile <input type="text" data-opt="mobileKb" value="${esc(o.mobileKb)}" style="width:80px" aria-label="Mobile size target in KB"> KB</div>
          ${cb("webp", "WebP images", "Confirm the ad server accepts .webp", o.webp)}</section>
        <section class="card"><h2>Code</h2>
          <fieldset style="border:0;margin:0;padding:0;display:flex;flex-direction:column;gap:8px"><legend style="font-size:13px;font-weight:600;margin-bottom:6px">Animation engine</legend>
            <label class="check"><input type="radio" name="eng" data-opt="engine" value="gsap" ${o.engine !== "css" ? "checked" : ""}><span><b>GSAP</b><br><span class="soft">House default</span></span></label>
            <label class="check"><input type="radio" name="eng" data-opt="engine" value="css" ${o.engine === "css" ? "checked" : ""}><span><b>CSS animation</b><br><span class="soft">Same motion, no GSAP in the ad, about 28 KB lighter</span></span></label></fieldset>
          ${cb("minify", "Minify code", "", o.minify)}
          <details class="sub"><summary>Custom CSS or JS</summary><textarea rows="3" data-opt="inject" class="mono" style="margin-top:8px" placeholder="Added to every size">${esc(o.inject)}</textarea></details></section>
      </div>
      <section class="card"><h2>Deliverables</h2><div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px">
        <label class="check"><input type="checkbox" checked disabled><span><b>Zips, one per size</b><br><span class="soft">Always included</span></span></label>
        <label class="check"><input type="checkbox" data-deliver="backups" ${d.backups ? "checked" : ""}><span><b>Backup images</b><br><span class="soft">End frame as a JPG, 40 KB target</span></span></label>
        <label class="check"><input type="checkbox" data-deliver="projectFile" ${d.projectFile !== false ? "checked" : ""}><span><b>Project file</b> <span class="soft">(storyboard.json)</span><br><span class="soft">Reopen the job later or extend the campaign from the start screen</span></span></label>
        ${d.backups ? `<label class="check"><input type="checkbox" data-opt="backupInZip" ${o.backupInZip ? "checked" : ""}><span><b>Put the backup inside each zip</b></span></label>` : ""}
        <label class="check dim"><input type="checkbox" disabled><span><b>MP4 video</b> <span class="pill">Coming soon</span><br><span class="soft">For decks and email</span></span></label>
        <label class="check dim"><input type="checkbox" disabled><span><b>Storyboard PDF</b> <span class="pill">Coming soon</span><br><span class="soft">Key frames and timing for client review</span></span></label></div></section>
      </div>
      ${handoff("generate", "", "Generate HTML", "generate", o.networks.length > 0, "Pick at least one ad server")}`;
    },

    download() {
      const cks = job.checks || [], open = cks.filter((c) => c.status === "open"), busy = busyHere("download");
      const fails = open.filter((c) => c.severity === "fail").length, warns = open.length - fails;
      const total = job.adCount || (cks.length ? 0 : 0), ready = job.readyCount != null ? job.readyCount : Math.max(0, (total || 0) - open.length);
      const left = []; if (fails) left.push(`fix ${plural(fails, "failure")}`); if (warns) left.push(`fix or accept ${plural(warns, "warning")}`);
      const rows = job.checkRows || [], dls = job.downloads || [];
      const acc = [...(job.layoutIssues || []), ...cks].filter((x) => x.status === "accepted");
      return `<div><h1>Download</h1><p class="muted" style="margin:6px 0 0">${dls.length ? "Every ad is built. Check delivery, then download." : "Files appear here when Claude finishes building and checking."}</p></div>
      ${lastPanel("download")}
      ${dls.length || cks.length ? `<div class="stats"><div class="stat ok"><b>${esc(ready)}</b>Ready</div><div class="stat warn"><b>${warns}</b>${warns === 1 ? "Warning" : "Warnings"} to fix or accept</div><div class="stat bad"><b>${fails}</b>${fails === 1 ? "Failure" : "Failures"} to fix</div></div>` : ""}
      <section class="card ${busy ? "locked" : ""}"><div class="spread"><h2>Delivery check</h2><button class="small" type="button" data-act="recheck" ${job.busy ? "disabled" : ""}>Recheck all</button></div>
        ${open.length ? open.map((c) => issueRow(c, cks.indexOf(c), "check")).join("") : `<p class="soft" style="margin:0">${cks.length || rows.length ? "No open problems." : "Runs after Generate."}</p>`}
        ${rows.length ? `<div class="tablebox"><table style="min-width:520px"><thead><tr><th>Size</th><th>Weight</th><th>Run time</th><th>Result</th></tr></thead><tbody>
          ${rows.map((r) => `<tr><td><b>${esc(r.size)}</b></td><td>${esc(r.kb)} KB</td><td>${esc(r.dur)} s</td><td>${r.status === "pass" ? '<span class="pill ok">Ready</span>' : r.status === "warn" ? '<span class="pill warn">Warning</span>' : '<span class="pill bad">Fail</span>'}</td></tr>`).join("")}</tbody></table></div>` : ""}
        <p class="soft" style="margin:0">Layout problems go back to Figma, motion problems to Animate, technical ones are fixed here or in Generate.</p></section>
      <section class="card"><h2>Download</h2>
        ${dls.length ? dls.map((d, k) => d.bundle ? "" : `<div class="dl"><span class="grow"><b>${esc(d.label)}</b><span class="soft">${esc(d.note || "")}${d.revision ? " · " + esc(d.revision) : ""}</span></span><span class="soft">${esc(d.size || "")}</span>
          <button class="small" type="button" data-act="download" data-k="${k}" ${left.length && !d.always ? "disabled" : ""}>Download</button></div>`).join("") : '<p class="soft" style="margin:0">Nothing to download yet.</p>'}</section>
      ${acc.length ? `<section class="card"><h2>Accepted warnings</h2><ul style="margin:0;padding-left:20px;font-size:14px;line-height:1.7">${acc.map((a) => `<li>${esc(a.size)}: ${esc(a.text)} Reason: "${esc(a.reason)}"</li>`).join("")}</ul></section>` : ""}
      ${handoff("download", left.length ? "To unlock: " + esc(left.join(" and ")) : "", "Download all", "download-all", !left.length && dls.length > 0, "Fix the failures and fix or accept the warnings")}`;
    },
  };

  function issueRow(it, k, kind) {
    const pill = it.status === "fixed" ? '<span class="pill ok">Fixed</span>' : it.status === "accepted" ? '<span class="pill acc">Accepted</span>'
      : it.severity === "fail" ? `<span class="pill bad">${kind === "issue" ? "Fix in Figma" : "Fail"}</span>` : '<span class="pill warn">Warning</span>';
    let actions = "";
    const fixing = job.busy && job.busy.issueId === it.id;
    if (fixing) actions = `<div class="inline-status"><span class="spin"></span>${esc(job.busy.startedMs ? job.busy.progress || "Claude is fixing this…" : "Waiting for Claude…")}</div>`;
    else if (it.status === "open") {
      const btns = [];
      if (it.fixable) btns.push(`<button class="dark small" type="button" data-act="fix" data-kind="${kind}" data-k="${k}" ${job.busy ? "disabled" : ""}>${esc(it.fixLabel || "Fix it for me")}</button>`);
      if (it.route === "animate" || it.route === "preview") btns.push(`<button class="small" type="button" data-act="stage" data-stage="animate">Fix in Animate</button>`);
      if (it.route === "figma" && kind !== "issue") btns.push(`<button class="small" type="button" data-act="stage" data-stage="layout">Fix in Figma</button>`);
      if (it.route === "figma" && kind === "issue") btns.push(`<span class="soft">or fix in Figma, then Done designing</span>`);
      if (it.severity !== "fail") btns.push(`<input type="text" data-reason="${kind}-${k}" placeholder="Reason for accepting (required)" aria-label="Reason for accepting" style="flex:1 1 220px"><button class="small" type="button" data-act="accept" data-kind="${kind}" data-k="${k}">Accept</button>`);
      actions = `<div class="row">${btns.join("")}</div>`;
    } else if (it.status === "accepted") actions = `<span class="soft">Accepted: "${esc(it.reason)}". Saved in the project.</span>`;
    else if (it.status === "fixed" && it.fixNote) actions = `<span class="soft">${esc(it.fixNote)}</span>`;
    return `<div class="issue ${it.status === "open" && it.severity === "fail" ? "open-fail" : ""}"><div class="row"><b>${esc(it.size)}</b>${pill}</div>
      <span style="font-size:14px;line-height:1.45">${esc(it.text)}</span>${actions}</div>`;
  }
  function adCard(s, fb) {
    const wh = sizeWH(s.size) || [300, 250], path = safePath(s.path), n = replay[s.size] || 0, dur = +s.dur || 0;
    const marks = (s.beats || []).filter((b) => dur && b.t <= dur).map((b) => `<span class="mark" title="${esc(b.label)} ${esc(b.t)} s" style="left:${(100 * b.t / dur).toFixed(1)}%"></span>`).join("");
    return `<article class="ad" style="flex:1 1 ${Math.max(wh[0] + 64, 340)}px">
      <div class="spread"><h3 class="row" style="gap:8px">${esc(s.size)}${s.changed ? '<span class="pill warn">Changed in Figma</span>' : ""}</h3>
        <span class="soft">${dur ? dur + " s" : ""}${s.loops > 1 ? " · " + esc(s.loops) + " loops" : ""}${s.kb ? " · " + esc(s.kb) + " KB" : ""}</span></div>
      <div class="tray">${path ? `<iframe title="${esc(s.size)} ad preview" data-ad="${esc(s.size)}" src="${esc(path)}?v=${n}" width="${wh[0]}" height="${wh[1]}" scrolling="no"></iframe>`
        : `<div class="ph" style="width:${wh[0]}px;height:${wh[1]}px">${esc(s.size)}</div>`}
        <button class="small" type="button" data-act="replay" data-size="${esc(s.size)}">↻ Run it again</button></div>
      ${dur ? `<div style="display:flex;flex-direction:column;gap:6px"><div class="tl"><span class="fill" data-fill="${esc(s.size)}" style="width:0"></span>${marks}<span class="head" data-headbar="${esc(s.size)}" style="left:0"></span>
        <input type="range" min="0" max="${dur}" step="0.05" value="0" data-scrub="${esc(s.size)}" aria-label="Scrub ${esc(s.size)}"></div>
        <div class="spread soft"><span>0 s</span><span data-time="${esc(s.size)}">drag to scrub</span><span>${dur} s</span></div>
        ${(s.beats || []).length ? `<div class="soft">${s.beats.map((b) => esc(b.label) + " " + esc(b.t) + " s").join(" · ")}</div>` : ""}</div>` : ""}
      <textarea rows="3" data-fb-size="${esc(s.size)}" placeholder="Feedback for ${esc(s.size)} only" aria-label="Feedback for ${esc(s.size)}">${esc((fb.sizes || {})[s.size] || "")}</textarea>
      <div><button class="small dark" type="button" data-reanimate="${esc(s.size)}" ${job.busy ? "disabled" : ""}>Re-animate this size</button></div></article>`;
  }

  // ---------- render + events
  let lastScreen = null;
  const stageScreen = () => (!jobId ? "start" : (job && job.stage) || "setup");
  function setTitle() {
    const base = "Display Ad Builder";
    document.title = job && job.busy ? (job.busy.ask ? "● Needs you · " : "… Claude working · ") + base : job && job.last && !job.busy ? "Your turn · " + base : base;
  }
  function render() {
    const scr = stageScreen();
    setTitle();
    const focused = document.activeElement;
    const typing = focused && focused.matches("textarea,input[type=text],input[type=url]") && $("#app").contains(focused);
    if (typing && scr === lastScreen) { refreshLive(); return; }   // don't redraw under someone's typing
    const y = scr === lastScreen ? window.scrollY : 0;
    lastScreen = scr;
    stepsNav(scr);
    $("#app").className = scr === "animate" ? "" : "narrow";
    $("#app").innerHTML = jobId && !job ? '<p class="empty">Loading the project…</p>' : screens[scr]();
    if (scr === "animate") hookAds();
    if (scr === "start") refreshStart();
    if (y) window.scrollTo(0, y);
  }
  // update only the live parts (status panel, relative times) while someone is typing
  function refreshLive() {
    const h = $(".handoff.working .grow, .busy-modal .grow");
    if (h && job && job.busy) h.innerHTML = statusPanel();
    tickTimes();
  }
  function tickTimes() {
    $$("[data-ago]").forEach((el) => { const ms = +el.dataset.ago; const pre = el.textContent.split(" ")[0]; if (ms) el.textContent = (/^(Sent|Started|Finished|Stopped|Asked|updated)$/.test(pre) ? pre + " " : "") + ago(ms); });
    // a request nobody has picked up: switch the panel to the chat link without waiting for a db change
    if (job && job.busy && !job.busy.startedMs && Date.now() - (job.busy.sinceMs || 0) > PICKUP_MS && !$(".status.wait .btn")) {
      const h = $(".handoff.working .grow, .busy-modal .grow"); if (h) h.innerHTML = statusPanel();
    }
  }

  const startFile = { f: null, meta: null, pick: 1 };
  // Start page: the solid border follows the box you click or tab into
  const pickBox = (e) => {
    const box = e.target && e.target.closest && e.target.closest("[data-pick]"); if (!box) return;
    startFile.pick = +box.dataset.pick;
    document.querySelectorAll("[data-pick]").forEach((b) => b.classList.toggle("accent", b === box));
  };
  document.addEventListener("pointerdown", pickBox, true);
  document.addEventListener("focusin", pickBox, true);
  function refreshStart() {}

  function hookAds() {
    $$("iframe[data-ad]").forEach((f) => f.addEventListener("load", () => {
      const size = f.dataset.ad, w = f.contentWindow;
      const tick = () => {
        if (!f.isConnected) return;
        try {
          const tl = w.__ad && w.__ad.timeline;
          if (tl && typeof tl.time === "function") {
            const t = tl.time(), d = (w.__ad.duration || 1), pct = Math.min(100, 100 * t / d);
            const fill = $(`[data-fill="${CSS.escape(size)}"]`), head = $(`[data-headbar="${CSS.escape(size)}"]`);
            if (fill) fill.style.width = pct + "%"; if (head) head.style.left = pct + "%";
          }
        } catch (e) {}
        requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    }));
  }

  function goStage(to) {
    const prev = job.reached ? stageIdx(job.reached) : 0;
    return saveJob({ stage: to, reached: STAGES[Math.max(prev, stageIdx(to))][0] });
  }

  async function onClick(ev) {
    const el = ev.target.closest("[data-act]"); if (!el) return;
    const act = el.dataset.act;
    if (el.tagName === "A" && !el.target) ev.preventDefault();
    if (act === "go-start") { location.hash = ""; return; }
    if (act === "cancel-busy") {
      const rid = job.busy && job.busy.rid;
      if (rid) { try { await db.doc("requests/" + rid).update({ status: "cancelled" }); } catch (e) {} }
      return saveJob({ busy: null });
    }
    if (act === "dismiss-last") return saveJob({ last: null });
    if (act === "retry" && job.last && job.last.retry) { const r = job.last.retry; return request(r.action, r.payload || {}, r.label || r.action); }
    if (act === "answer") {
      const a = job.busy.ask, choice = a.choices[+el.dataset.k];
      try { await db.doc("requests/" + job.busy.rid).update({ answer: choice }); } catch (e) {}
      await saveJob({ busy: Object.assign({}, job.busy, { ask: null, progress: "Got it: " + choice }) });
      const text = `Ad Builder answer for request ${job.busy.rid} (job ${jobId}): ${choice}`;
      try { await comments.sendToClaude({ threadId: job.thread, text }); } catch (e) {}
      return;
    }
    if (act === "stage") return goStage(el.dataset.stage);
    if (act === "to-layout") return goStage("layout");
    if (act === "to-animate") return goStage("animate");
    if (act === "to-generate") return goStage("generate");
    if (act === "back-to-figma") { editLayout = true; await saveJob({ layoutDoneMs: null }); return goStage("layout"); }
    if (act === "concept") { concept = +el.dataset.i; lastScreen = null; return render(); }
    if (act === "start-new") {
      const url = $("#new-figma").value.trim(), wmj = $("#new-wmj").value.trim();
      if (!/^https:\/\/(www\.)?figma\.com\/(design|file)\//.test(url)) return toast("Paste a Figma design link (figma.com/design/…).");
      if (!wmj) return toast("Add the WMJ job.");
      await createJob({ mode: "new", figmaUrl: url, wmj });
      return setTimeout(() => request("connect-figma", { figmaUrl: url }, "Connecting to Figma", "setup"), 400);
    }
    if (act === "save-project" && job) {
      const KEEP = ["wmj", "revision", "figmaUrl", "figma", "layoutFrames", "sizes", "separatePages", "scenePage", "keyFrames", "assetFormats", "brief", "fb", "fbHistory", "options", "layoutIssues", "round", "laidOut", "createdMs", "createdBy"];
      const project = {}; KEEP.forEach((k) => { if (job[k] !== undefined && job[k] !== null) project[k] = job[k]; });
      project.layoutIssues = (job.layoutIssues || []).filter((i) => i.status === "accepted" || i.status === "fixed");
      const doc = { kind: "lavidge-display-ad-project", version: 1, savedMs: Date.now(), project };
      if (!downloads) { toast("Downloads aren't available in this view."); return; }
      try {
        await downloads.save({ filename: (job.wmj || "project").replace(/[^A-Za-z0-9_-]+/g, "_") + "_" + (job.revision || "R00") + "_storyboard.json", data: new Blob([JSON.stringify(doc, null, 1)], { type: "application/json" }) });
        toast("Project file saved.");
      } catch (e) { if (e.code !== "declined") toast("Couldn't save (" + (e.code || "error") + ")."); }
      return;
    }
    if (act === "start-clear") { startFile.f = null; startFile.meta = null; lastScreen = null; return render(); }
    if (act === "start-open" && startFile.f) {
      const url = $("#open-figma").value.trim() || (startFile.meta && startFile.meta.figmaUrl) || "", wmj = $("#open-wmj").value.trim(), rev = $("#open-rev").value;
      if (url && !/^https:\/\/(www\.)?figma\.com\/(design|file)\//.test(url)) return toast("That isn't a Figma design link.");
      await createJob({ mode: "open", figmaUrl: url, wmj: wmj || startFile.f.name.replace(/(_storyboard)?\.(json|zip)$/i, ""), revision: rev, uploads: { fonts: [], logos: [], photos: [], project: startFile.f } });
      return setTimeout(() => request("open-project", { project: startFile.f, figmaUrl: url, wmj, revision: rev }, "Opening the saved project", "setup"), 400);
    }
    if (act === "connect") return request("connect-figma", { figmaUrl: job.figmaUrl }, "Connecting to Figma");
    if (act === "add-size") {
      const v = ($("#custom-size").value || "").trim().toLowerCase().replace(/\s/g, "").replace("×", "x");
      if (!sizeWH(v)) return toast("Use the form 600x500.");
      const sizes = (job.sizes && job.sizes.length ? job.sizes : STANDARD.map((s, i) => ({ size: s, selected: true, master: i === 0 }))).slice();
      if (!sizes.some((s) => s.size === v)) sizes.push({ size: v, selected: true });
      return saveJob({ sizes });
    }
    if (act === "layout") return request("layout-sizes", { sizes: selectedSizes().map((s) => s.size), separatePages: job.separatePages === true, keyFrames: !!job.keyFrames }, "Laying out sizes in Figma");
    if (act === "already-laid-out") return request("reload-figma", { firstRead: true }, "Reading the sizes in Figma");
    if (act === "done-designing") { editLayout = false; return request("done-designing", {}, "Reading Figma, exporting assets and checking every size", "layout"); }
    if (act === "use-assets") return request("load-assets", { files: job.uploads.assets }, "Matching your files to the assets", "layout");
    if (act === "animate") {
      const b = Object.assign({ mode: "template", template: TEMPLATES[0], text: "" }, job.brief || {});
      if (b.mode === "describe" && !String(b.text || "").trim() && !($('textarea[data-brief="text"]') || {}).value) return toast("Describe the motion first, or pick a template.");
      const t = $('textarea[data-brief="text"]'); if (t && b.mode === "describe") b.text = t.value;
      await saveJob({ brief: b });
      return request("animate", { brief: b }, "Animating every concept", "animate");
    }
    if (act === "replay") {
      const size = el.dataset.size, f = $(`iframe[data-ad="${CSS.escape(size)}"]`);
      replay[size] = (replay[size] || 0) + 1;
      if (f) f.src = f.src.replace(/\?v=\d+/, "?v=" + replay[size]);
      return;
    }
    if (act === "apply-feedback") {
      const cs = (job.previews && job.previews.concepts) || [], c = cs[Math.min(concept, cs.length - 1)];
      const fb = feedbackFromPage();
      if (!fb.global && !Object.keys(fb.sizes).length) return toast("Add a note first.");
      await saveJob({ fb: Object.assign({}, job.fb || {}, { [c.name]: fb }) });
      return request("apply-feedback", { concept: c.name, feedback: fb }, "Applying feedback to " + c.name, "animate");
    }
    if (act === "generate") return request("generate", { options: Object.assign({}, OPTION_DEFAULTS, job.options || {}) }, "Building, packaging and checking every ad", "generate");
    if (act === "recheck") return request("recheck", {}, "Re-checking every ad", "download");
    if (act === "fix") {
      const list = el.dataset.kind === "issue" ? job.layoutIssues : job.checks, it = list[+el.dataset.k];
      return request(el.dataset.kind === "issue" ? "fix-layout" : "fix-check", { id: it.id }, it.fixLabel || "Fixing " + it.size, null, { issueId: it.id });
    }
    if (act === "accept") {
      const key = el.dataset.kind === "issue" ? "layoutIssues" : "checks", k = +el.dataset.k;
      const reason = ($(`[data-reason="${el.dataset.kind}-${k}"]`).value || "").trim();
      if (!reason) return toast("Add a short reason first.");
      const list = job[key].map((x, i) => (i === k ? Object.assign({}, x, { status: "accepted", reason, acceptedBy: uname }) : x));
      return saveJob({ [key]: list });
    }
    if (act === "download") return downloadOne((job.downloads || [])[+el.dataset.k]);
    if (act === "download-all") { const all = (job.downloads || []).find((x) => x.bundle); if (all) return downloadOne(all); for (const d of job.downloads || []) { const ok = await downloadOne(d); if (ok === false) break; } }
  }
  // Build a zip in the browser from files this artifact serves (the artifact server can't host .zip files).
  const CRC = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
  const crc32 = (u) => { let c = 0xffffffff; for (let i = 0; i < u.length; i++) c = CRC[(c ^ u[i]) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
  async function deflateRaw(u) {
    if (typeof CompressionStream === "undefined") return null;
    try { return new Uint8Array(await new Response(new Blob([u]).stream().pipeThrough(new CompressionStream("deflate-raw"))).arrayBuffer()); } catch (e) { return null; }
  }
  async function makeZip(entries) {
    const enc = new TextEncoder(), parts = [], central = []; let off = 0;
    for (const e of entries) {
      const name = enc.encode(e.name), crc = crc32(e.data); let body = await deflateRaw(e.data), method = 8;
      if (!body || body.length >= e.data.length) { body = e.data; method = 0; }
      const h = new DataView(new ArrayBuffer(30));
      h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint16(6, 0x0800, true); h.setUint16(8, method, true); h.setUint16(12, 0x21, true);
      h.setUint32(14, crc, true); h.setUint32(18, body.length, true); h.setUint32(22, e.data.length, true); h.setUint16(26, name.length, true);
      parts.push(new Uint8Array(h.buffer), name, body);
      const c = new DataView(new ArrayBuffer(46));
      c.setUint32(0, 0x02014b50, true); c.setUint16(4, 20, true); c.setUint16(6, 20, true); c.setUint16(8, 0x0800, true); c.setUint16(10, method, true); c.setUint16(14, 0x21, true);
      c.setUint32(16, crc, true); c.setUint32(20, body.length, true); c.setUint32(24, e.data.length, true); c.setUint16(28, name.length, true); c.setUint32(42, off, true);
      central.push(new Uint8Array(c.buffer), name);
      off += 30 + name.length + body.length;
    }
    const size = central.reduce((a, b) => a + b.length, 0), end = new DataView(new ArrayBuffer(22));
    end.setUint32(0, 0x06054b50, true); end.setUint16(8, entries.length, true); end.setUint16(10, entries.length, true); end.setUint32(12, size, true); end.setUint32(16, off, true);
    return new Uint8Array(await new Blob([...parts, ...central, new Uint8Array(end.buffer)]).arrayBuffer());
  }
  async function fetchBytes(p) { const r = await fetch(p); if (!r.ok) throw { code: "missing" }; return new Uint8Array(await r.arrayBuffer()); }
  // bundle: { zips: [{ name, base, files: [..] }], files: [{ name, path }] } -> one zip, with a zip per size inside
  async function bundleZip(b) {
    const entries = [];
    for (const z of b.zips || []) {
      const inner = [];
      for (const f of z.files || []) { const p = safePath((z.base || "") + f); if (!p) throw { code: "bad_path" }; inner.push({ name: f, data: await fetchBytes(p) }); }
      entries.push({ name: z.name, data: await makeZip(inner) });
    }
    for (const f of b.files || []) { const p = safePath(f.path); if (!p) throw { code: "bad_path" }; entries.push({ name: f.name, data: await fetchBytes(p) }); }
    return makeZip(entries);
  }
  async function downloadOne(d) {
    const p = d && (blob(d.asset) || safePath(d.path));
    if ((!p && !(d && d.bundle)) || !downloads) { toast("Downloads aren't available in this view."); return false; }
    try {
      let data;
      if (!p) { toast("Packing " + (d.label || "the files") + "…"); data = new Blob([await bundleZip(d.bundle)], { type: "application/zip" }); }
      else { const r = await fetch(p); if (!r.ok) throw { code: "missing" }; data = await r.blob(); }
      await downloads.save({ filename: d.filename || (d.label || "download").replace(/[^A-Za-z0-9_-]+/g, "_") + ".zip", data });
      return true;
    } catch (e) { if (e.code !== "declined") toast("Couldn't download (" + (e.code || "error") + ")."); return false; }
  }

  function onChange(ev) {
    const el = ev.target;
    if ($("dialog.restart-dlg[open]")) return;   // the Restart dialog took focus: don't save what was being typed
    if (el.dataset.upload) return onFiles(el.dataset.upload, [...el.files]);
    if (!job) return;
    if (el.dataset.size !== undefined) {
      const sizes = (job.sizes && job.sizes.length ? job.sizes : STANDARD.map((s, i) => ({ size: s, selected: true, master: i === 0 }))).map((s, i) => (i === +el.dataset.size ? Object.assign({}, s, { selected: el.checked }) : s));
      return saveJob({ sizes });
    }
    if (el.dataset.field === "keyFrames") return saveJob({ keyFrames: el.checked, brief: Object.assign({ mode: "template", template: TEMPLATES[0], text: "" }, job.brief || {}, { template: el.checked ? TEMPLATES[2] : TEMPLATES[0] }) });
    if (el.dataset.field) return saveJob({ [el.dataset.field]: el.checked });
    if (el.dataset.brief) { lastScreen = el.dataset.brief === "mode" ? null : lastScreen; return saveJob({ brief: Object.assign({ mode: "template", template: TEMPLATES[0], text: "" }, job.brief || {}, { [el.dataset.brief]: el.value }) }); }
    if (el.dataset.fb || el.dataset.fbSize) {
      const cs = (job.previews && job.previews.concepts) || [], c = cs[Math.min(concept, cs.length - 1)]; if (!c) return;
      return saveJob({ fb: Object.assign({}, job.fb || {}, { [c.name]: feedbackFromPage() }) });
    }
    if (el.dataset.job) {
      if (el.dataset.job === "figmaUrl" && el.value && !/^https:\/\/(www\.)?figma\.com\//.test(el.value)) return toast("That isn't a Figma link.");
      if (el.dataset.job === "revision") toast("Revision set to " + el.value + ". Downloads from now on are labelled " + el.value + ".");
      return saveJob({ [el.dataset.job]: el.value });
    }
    const o = Object.assign({}, OPTION_DEFAULTS, job.options || {});
    if (el.dataset.net) { const s = new Set(o.networks); el.checked ? s.add(el.dataset.net) : s.delete(el.dataset.net); o.networks = [...s]; return saveJob({ options: o }); }
    if (el.dataset.deliver) { o.deliver = Object.assign({}, OPTION_DEFAULTS.deliver, o.deliver || {}, { [el.dataset.deliver]: el.checked }); return saveJob({ options: o }); }
    if (el.dataset.opt) { o[el.dataset.opt] = el.type === "checkbox" ? el.checked : el.type === "radio" ? el.value : (/kb$/i.test(el.dataset.opt) ? +el.value || 0 : el.value); return saveJob({ options: o }); }
  }
  // feedback typed but not yet saved still counts, so Apply works as soon as any note is written
  function feedbackFromPage() {
    const g = $('textarea[data-fb="global"]'), sizes = {};
    $$("textarea[data-fb-size]").forEach((t) => { if (t.value.trim()) sizes[t.dataset.fbSize] = t.value.trim(); });
    return { global: g ? g.value.trim() : "", sizes };
  }
  function refreshFeedbackBar() {
    const fb = feedbackFromPage(), n = (fb.global ? 1 : 0) + Object.keys(fb.sizes).length;
    const note = $(".applybar .note"), btn = $('[data-act="apply-feedback"]');
    if (note) note.textContent = n ? plural(n, "note") + " waiting" : "No feedback yet";
    if (btn) btn.disabled = !n;
  }
  function onInput(ev) {
    const el = ev.target;
    if (el.dataset.fb || el.dataset.fbSize) refreshFeedbackBar();
    if (el.dataset.scrub) {
      const f = $(`iframe[data-ad="${CSS.escape(el.dataset.scrub)}"]`), t = +el.value, lab = $(`[data-time="${CSS.escape(el.dataset.scrub)}"]`);
      if (lab) lab.textContent = t.toFixed(2) + " s";
      try { const tl = f.contentWindow.__ad.timeline; tl.pause(); tl.seek(t); } catch (e) {}
    }
  }
  async function onFiles(kind, files) {
    if (!files.length) return;
    if (kind === "start-storyboard") {
      const up = await upload(files[0]); if (!up) return;
      startFile.f = up; startFile.meta = null; startFile.pick = 2;
      if (/\.json$/i.test(files[0].name)) {
        try {
          const doc = JSON.parse(await files[0].text()), p = doc.project || {}, sb = doc.storyboard || doc;
          const n = ((p.figma && p.figma.concepts) || []).length, sz = (p.sizes || []).filter((x) => x.selected).length;
          const acc = (p.layoutIssues || []).filter((i) => i.status === "accepted").length;
          const bits = [doc.savedMs ? "Saved " + new Date(doc.savedMs).toLocaleDateString() + (p.createdBy ? " by " + p.createdBy : "") : "",
            n && sz ? `${n} concepts × ${sz} sizes` : "", ((p.options && p.options.networks) || []).map((k) => (SERVERS.find((x) => x[0] === k) || [k, k])[1]).join(", "),
            acc ? plural(acc, "accepted warning") : "", p.round ? plural(p.round, "round") + " of motion feedback" : ""].filter(Boolean);
          startFile.meta = { figmaUrl: httpsUrl(p.figmaUrl || (sb.figma && sb.figma.url)) || "", wmj: p.wmj || sb.job || "", revision: p.revision || "", line: bits.length ? bits.join(" · ") + "." : "" };
        } catch (e) { toast("That file isn't a readable storyboard."); }
      }
      lastScreen = null; render(); return;
    }
    toast("Uploading " + plural(files.length, "file") + "…");
    const done = [];
    for (const f of files) { const u = await upload(f); if (u) done.push(u); }
    if (!done.length) return;
    const ups = Object.assign({ fonts: [], logos: [], photos: [], assets: [] }, job.uploads || {});
    const keep = (ups[kind] || []).filter((x) => !done.some((d) => d.name === x.name));
    ups[kind] = keep.concat(done);
    await saveJob({ uploads: ups });
    toast(done.length + " uploaded." + (kind === "assets" ? " Click Use these files to match them." : ""));
  }

  function wireDrops() {
    document.addEventListener("dragover", (e) => { const d = e.target.closest("[data-drop]"); if (d) { e.preventDefault(); d.classList.add("over"); } });
    document.addEventListener("dragleave", (e) => { const d = e.target.closest("[data-drop]"); if (d) d.classList.remove("over"); });
    document.addEventListener("drop", (e) => { const d = e.target.closest("[data-drop]"); if (!d) return; e.preventDefault(); d.classList.remove("over"); onFiles(d.dataset.drop, [...e.dataTransfer.files]); });
  }

  // Restart: confirm, then go back to the start screen without saving anything on the current screen
  function wireRestart() {
    const dlg = document.createElement("dialog");
    dlg.className = "restart-dlg";
    dlg.setAttribute("aria-labelledby", "restart-h");
    dlg.innerHTML = `<h2 id="restart-h">Start over?</h2>
      <p>Changes you haven't saved on this screen will be lost, and you'll go back to the start screen. This project stays in Recent projects.</p>
      <div class="row"><button type="button" class="small" data-restart-cancel>Cancel</button><button type="button" class="go small" data-restart-go>Start over</button></div>`;
    document.body.appendChild(dlg);
    // keep focus where it is so a half-typed field isn't saved by its change event on the way to the dialog
    document.addEventListener("mousedown", (e) => { if (e.target.closest("[data-restart]")) e.preventDefault(); });
    document.addEventListener("click", (e) => {
      if (e.target.closest("[data-restart]")) { e.preventDefault(); e.stopPropagation(); dlg.showModal(); $("[data-restart-cancel]", dlg).focus(); return; }
      if (e.target.closest("[data-restart-cancel]") || e.target === dlg) { dlg.close(); return; }
      if (e.target.closest("[data-restart-go]")) {
        dlg.close();
        if (typeof startFile === "object" && startFile) { startFile.f = null; startFile.meta = null; }
        if (location.hash) location.hash = ""; else route();
        window.scrollTo(0, 0);
      }
    }, true);
  }

  // sidebar: collapse to icons like the Claude desktop nav; remembered per browser
  function wireSide() {
    const side = $("#side"), btn = $("#side-toggle"); if (!side || !btn) return;
    const set = (c) => { side.classList.toggle("collapsed", c); const l = c ? "Expand sidebar" : "Collapse sidebar"; btn.setAttribute("aria-expanded", String(!c)); btn.setAttribute("aria-label", l); btn.title = l; };
    let c = false; try { c = localStorage.getItem("adb-side") === "1"; } catch (e) {}
    if (window.innerWidth < 760) c = true;
    set(c);
    btn.addEventListener("click", () => { const n = !side.classList.contains("collapsed"); set(n); try { localStorage.setItem("adb-side", n ? "1" : "0"); } catch (e) {} });
    if (uname) { $("#who-n").textContent = uname; $("#who-i").textContent = uname.trim().charAt(0).toUpperCase(); $("#who").hidden = false; }
  }

  // the busy overlay: dock it (Keep working / Esc) or bring it back
  function wireBusy() {
    const dock = () => { if (!job || !job.busy) return; busyHidden = job.busy.rid || job.busy.sinceMs; render(); };
    document.addEventListener("click", (e) => {
      if (e.target.closest("[data-busy-hide]")) { e.preventDefault(); e.stopPropagation(); dock(); }
      else if (e.target.closest("[data-busy-show]")) { e.preventDefault(); e.stopPropagation(); busyHidden = null; render(); }
    }, true);
  }

  // assets list: format choice and Replace (file picker or drop on the row) -> upload, then ask Claude to swap it in
  // Re-animate this size: rebuilds one size's motion only, using that size's feedback box (and the concept's) if filled in
  function wireReanimate() {
    document.addEventListener("click", (e) => {
      if (e.target.closest && e.target.closest("[data-recheck-assets]")) { e.preventDefault(); e.stopPropagation(); request("recheck-assets", {}, "Rechecking the assets in Figma", "layout"); return; }
      const b = e.target.closest && e.target.closest("[data-reanimate]"); if (!b || !job) return;
      e.preventDefault(); e.stopPropagation();
      const cs = (job.previews && job.previews.concepts) || [], c = cs[Math.min(concept, cs.length - 1)]; if (!c) return;
      const size = b.dataset.reanimate, fb = feedbackFromPage();
      request("animate-size", { concept: c.name, size, feedback: fb.sizes[size] || "", global: fb.global || "", brief: job.brief || {} }, "Re-animating " + c.name + " " + size, "animate", { size });
    }, true);
  }

  function wireAssets() {
    const replace = async (id, file) => {
      if (!job || !file) return;
      const x = ((job.assets && job.assets.list) || []).find((y) => y.id === id); if (!x) return;
      if (job.busy) return toast("Claude is still working on the last step.");
      toast("Uploading " + file.name + "…");
      const up = await upload(file); if (!up) return;
      await saveJob({ replacements: Object.assign({}, job.replacements || {}, { [id]: { name: up.name, file: up.id, kb: up.kb, ms: Date.now(), done: false } }) });
      request("load-assets", { files: [{ assetId: id, layer: x.name, frame: x.frame, file: up.id, name: up.name }] }, "Replacing " + x.name, "layout");
    };
    document.addEventListener("change", (e) => {
      const el = e.target;
      if (el.dataset && el.dataset.assetFmt) { e.stopImmediatePropagation(); saveJob({ assetFormats: Object.assign({}, job.assetFormats || {}, { [el.dataset.assetFmt]: el.value }) }); }
      else if (el.dataset && el.dataset.replace) { e.stopImmediatePropagation(); replace(el.dataset.replace, el.files[0]); el.value = ""; }
    }, true);
    document.addEventListener("dragover", (e) => { const r = e.target.closest && e.target.closest("[data-rdrop]"); if (r) { e.preventDefault(); r.classList.add("over"); } });
    document.addEventListener("dragleave", (e) => { const r = e.target.closest && e.target.closest("[data-rdrop]"); if (r && !r.contains(e.relatedTarget)) r.classList.remove("over"); });
    document.addEventListener("drop", (e) => { const r = e.target.closest && e.target.closest("[data-rdrop]"); if (!r) return; e.preventDefault(); r.classList.remove("over"); replace(r.dataset.rdrop, e.dataTransfer.files[0]); });
  }

  function route() {
    const m = /^#j-([a-z0-9]+)$/.exec(location.hash);
    if (m) { if (m[1] !== jobId) openJob(m[1]); }
    else { if (unsubJob) unsubJob(); unsubJob = null; jobId = null; job = null; lastScreen = null; projects = null; render(); loadProjects(); }
  }

  (async () => {
    [db, comments, user, assets, downloads] = await Promise.all(["db", "comments", "user", "assets", "downloads"].map((n) => claude.use(n)));
    if (!db) { $("#app").innerHTML = '<p class="empty">This app needs its database, which isn\'t available in this view. Open it on claude.ai while signed in.</p>'; return; }
    try { const p = user && (await user.profile()); uname = (p && p.name) || ""; } catch (e) {}
    try { const c = await db.doc("config/app").get(); const u = c.exists && c.data().chatUrl; if (httpsUrl(u)) chatUrl = u; } catch (e) {}
    document.addEventListener("click", onClick);
    document.addEventListener("change", onChange);
    document.addEventListener("input", onInput);
    wireDrops();
    wireRestart();
    wireSide();
    wireBusy();
    wireAssets();
    wireReanimate();
    setInterval(tickTimes, 5000);
    window.addEventListener("hashchange", route);
    route();
  })();
}
