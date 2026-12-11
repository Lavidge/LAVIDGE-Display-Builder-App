/* ad.js — shared frame timeline for HTML5 display ads. Requires gsap.min.js loaded first.
 *
 * Markup contract (same in every size; only CSS changes between sizes):
 *   <body data-loops="2" data-loop-gap="0.6">
 *     <div id="ad"> ...
 *       <div class="frame" data-hold="2.4"> <el data-anim="up"> ... </div>   (one or more frames, in order)
 *       <el class="persist" data-anim="fade" data-at="0.2">                     (logo, CTA: enter once per loop, never exit)
 *       <el class="persist" data-anim="scale" data-at="end">                   ("end" = when the last frame enters)
 *
 * data-anim: fade | up | down | left | right | scale | pop | land | wipe | none
 * data-delay (optional, seconds): extra offset inside the frame's stagger.
 * data-dist (optional, px): travel distance for up/down/left/right (default 14).
 * land = drops in from slightly larger and settles (a plate landing on a table).
 * data-start-y (optional, px): persist element enters offset from its CSS position by this much.
 * data-move (optional): later glides, "time:y, time:y" in seconds and px offsets from the CSS position,
 *   e.g. data-start-y="-90" data-move="2.7:-42, 4.6:0" enters 90px higher, then is pushed down in two steps.
 * Last frame never exits; it is the end frame and the backup image.
 * URL ?static=1 or prefers-reduced-motion jumps straight to the end frame.
 */
(function () {
  var body = document.body;
  var LOOPS = Math.max(1, Math.min(3, parseInt(body.getAttribute('data-loops') || '1', 10)));
  var LOOP_GAP = parseFloat(body.getAttribute('data-loop-gap') || '0.6');
  var ENTER = 0.55, STAGGER = 0.14, EXIT = 0.35;

  var FROM = {
    fade:  { autoAlpha: 0 },
    up:    { autoAlpha: 0, y: 14 },
    down:  { autoAlpha: 0, y: -14 },
    left:  { autoAlpha: 0, x: 18 },
    right: { autoAlpha: 0, x: -18 },
    scale: { autoAlpha: 0, scale: 0.9 },
    pop:   { autoAlpha: 0, scale: 0.6 },
    land:  { autoAlpha: 0, scale: 1.18 },
    wipe:  { autoAlpha: 1, clipPath: 'inset(0 100% 0 0)' }
  };
  var TO = { autoAlpha: 1, x: 0, y: 0, scale: 1, clipPath: 'inset(0 0% 0 0)' };
  var EASE = { land: 'back.out(1.8)', pop: 'back.out(2)', scale: 'back.out(1.4)', wipe: 'power2.inOut' };

  function kind(el) { return el.getAttribute('data-anim') || 'fade'; }
  function enter(tl, el, at) {
    var k = kind(el);
    if (k === 'none') { tl.set(el, { autoAlpha: 1 }, at); return; }
    var from = {}, to = {};
    for (var p in FROM[k]) { from[p] = FROM[k][p]; to[p] = TO[p]; }
    var dist = el.getAttribute('data-dist');
    if (dist !== null) {
      if ('x' in from) from.x = from.x < 0 ? -parseFloat(dist) : parseFloat(dist);
      if ('y' in from) from.y = from.y < 0 ? -parseFloat(dist) : parseFloat(dist);
    }
    to.duration = ENTER; to.ease = EASE[k] || 'power2.out';
    tl.fromTo(el, from, to, at + parseFloat(el.getAttribute('data-delay') || '0'));
  }

  var frames = [].slice.call(document.querySelectorAll('.frame'));
  var persist = [].slice.call(document.querySelectorAll('.persist'));
  var animated = [].slice.call(document.querySelectorAll('.frame [data-anim], .persist'));

  /* Key frame mode: <img class="kf" data-kf='[[x,y,w,h,opacity] or null, ...]'> per layer, one state per Figma
   * key frame (layers matched by name). The CSS box is the layer's first state. #ad data-holds="2,2,3".
   * A layer in two frames in a row glides and scales between them; one that appears fades up in; one that
   * leaves fades out. The last frame holds and is the end frame. */
  var kfs = [].slice.call(document.querySelectorAll('.kf'));
  var KF_MOVE = 0.7, KF_IN = 0.5, KF_OUT = 0.35;
  function kfLoop(isLast) {
    var tl = gsap.timeline();
    var holds = (document.getElementById('ad').getAttribute('data-holds') || '2,2,3').split(',').map(parseFloat);
    var data = kfs.map(function (el) { return JSON.parse(el.getAttribute('data-kf')); });
    var base = data.map(function (st) { for (var i = 0; i < st.length; i++) if (st[i]) return st[i]; });
    function pose(i, s) {
      var b = base[i];
      return { x: s[0] - b[0], y: s[1] - b[1], scaleX: s[2] / b[2], scaleY: s[3] / b[3], transformOrigin: '0 0' };
    }
    var n = holds.length, t = 0;
    kfs.forEach(function (el, i) {
      var s = data[i][0];
      if (s) { var p = pose(i, s); p.autoAlpha = 0; tl.set(el, p, 0); p = pose(i, s); p.autoAlpha = s[4] == null ? 1 : s[4];
        p.duration = i === 0 ? 0.01 : KF_IN; p.ease = 'power2.out'; tl.to(el, p, i === 0 ? 0 : 0.08 * i); }
      else tl.set(el, { autoAlpha: 0 }, 0);
    });
    t = KF_IN;
    for (var f = 1; f < n; f++) {
      t += holds[f - 1];
      kfs.forEach(function (el, i) {
        var a = data[i][f - 1], b = data[i][f];
        if (a && b) { var p = pose(i, b); p.autoAlpha = b[4] == null ? 1 : b[4]; p.duration = KF_MOVE; p.ease = 'power2.inOut'; tl.to(el, p, t); }
        else if (a && !b) tl.to(el, { autoAlpha: 0, duration: KF_OUT, ease: 'power1.in' }, t);
        else if (!a && b) { var q = pose(i, b); q.y += 10; q.autoAlpha = 0; tl.set(el, q, t);
          var r = pose(i, b); r.autoAlpha = b[4] == null ? 1 : b[4]; r.duration = KF_IN; r.ease = 'power2.out'; tl.to(el, r, t + KF_MOVE * 0.5); }
      });
      t += KF_MOVE;
    }
    t += holds[n - 1];
    tl.set({}, {}, t);
    if (!isLast) { tl.to(kfs, { autoAlpha: 0, duration: LOOP_GAP * 0.6 }, t); tl.set({}, {}, t + LOOP_GAP); }
    return tl;
  }

  function oneLoop(isLast) {
    if (kfs.length) return kfLoop(isLast);
    var tl = gsap.timeline();
    var t = 0, lastStart = 0;
    tl.set(frames, { autoAlpha: 1 }, 0);
    tl.set(animated, { autoAlpha: 0 }, 0);
    frames.forEach(function (f, i) {
      var kids = [].slice.call(f.querySelectorAll('[data-anim]'));
      kids.forEach(function (el, j) { enter(tl, el, t + j * STAGGER); });
      var inDur = ENTER + Math.max(0, kids.length - 1) * STAGGER;
      var hold = parseFloat(f.getAttribute('data-hold') || '2.2');
      if (i === frames.length - 1) { lastStart = t; t += inDur + hold; }
      else { tl.to(f, { autoAlpha: 0, duration: EXIT, ease: 'power1.in' }, t + inDur + hold); t += inDur + hold + EXIT; }
    });
    persist.forEach(function (el) {
      var at = el.getAttribute('data-at') || '0';
      var startY = parseFloat(el.getAttribute('data-start-y') || '0');
      if (startY) tl.set(el, { y: startY }, 0);
      enter(tl, el, at === 'end' ? lastStart : parseFloat(at));
      if (startY) tl.set(el, { y: startY }, (at === 'end' ? lastStart : parseFloat(at)) + 0.001);
      (el.getAttribute('data-move') || '').split(',').forEach(function (step) {
        var m = step.split(':');
        if (m.length === 2) tl.to(el, { y: parseFloat(m[1]), duration: 0.55, ease: 'power2.inOut' }, parseFloat(m[0]));
      });
    });
    tl.set({}, {}, t); // pin the loop length so the final hold is counted
    if (!isLast) {
      tl.to('#ad .fadeable', { autoAlpha: 0, duration: LOOP_GAP * 0.6 }, t);
      tl.set({}, {}, t + LOOP_GAP);
    }
    return tl;
  }

  // Everything that should fade before a loop restarts.
  frames.concat(persist).forEach(function (el) { el.classList.add('fadeable'); });

  var master = gsap.timeline({ paused: true });
  for (var i = 0; i < LOOPS; i++) master.add(oneLoop(i === LOOPS - 1));

  var forceStatic = /[?&]static=1/.test(location.search) ||
    (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);

  // Start only once images and the font are ready, so nothing animates half-loaded.
  // An optional #preloader (added by the build's preloader setting) shows until then.
  function start() {
    if (window.__ad) return;
    window.__ad = { timeline: master, duration: master.duration(), loops: LOOPS };
    var pre = document.getElementById('preloader');
    if (pre) pre.parentNode.removeChild(pre);
    document.getElementById('ad').style.visibility = 'visible';
    if (forceStatic) master.progress(1); else master.play();
  }
  function whenLoaded() {
    var fonts = document.fonts && document.fonts.ready;
    if (fonts) fonts.then(start, start); else start();
    setTimeout(start, 3000); // never hang on a slow font
  }
  if (document.readyState === 'complete') whenLoaded(); else window.addEventListener('load', whenLoaded);
})();
