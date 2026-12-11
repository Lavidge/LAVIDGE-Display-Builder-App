/* css-engine.js: runtime for ads built with engine "css" (no GSAP in the ad).
 * The motion itself is CSS @keyframes written by adkit.py from the GSAP timeline. This file only:
 * waits for images and the font, shows the ad, starts the animations, honours ?static=1 and
 * prefers-reduced-motion (jumps to the end frame), and exposes window.__ad for QA tools
 * (duration, loops, timeline.pause/seek/progress/play) using the Web Animations API.
 * TOTAL and LOOPS are filled in by the build.
 */
(function () {
  var TOTAL = __TOTAL__, LOOPS = __LOOPS__;
  var ad = document.getElementById('ad');
  function anims() { return document.getAnimations ? document.getAnimations() : []; }
  function seek(t) { anims().forEach(function (a) { a.pause(); a.currentTime = t * 1000; }); }
  // At the end, hand each element's final values to its inline style and drop the animations, so the end
  // frame (and the backup image) render exactly like a page with no animation at all.
  function settle() {
    var list = anims(), done = list.map(function (a) {
      var el = a.effect && a.effect.target, cs = el && getComputedStyle(el);
      return el ? [el, cs.opacity, cs.transform, cs.clipPath] : null;
    });
    list.forEach(function (a) { a.cancel(); });
    done.forEach(function (d) {
      if (!d) return;
      d[0].style.animation = 'none'; d[0].style.opacity = d[1]; d[0].style.transform = d[2];
      if (d[3] && d[3] !== 'none') d[0].style.clipPath = d[3];
    });
  }
  var forceStatic = /[?&]static=1/.test(location.search) ||
    (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  function start() {
    if (window.__ad) return;
    window.__ad = { duration: TOTAL, loops: LOOPS, engine: 'css', timeline: {
      pause: function () { anims().forEach(function (a) { a.pause(); }); },
      play: function () { anims().forEach(function (a) { a.play(); }); },
      seek: seek, progress: function (p) { seek(p * TOTAL); } } };
    var pre = document.getElementById('preloader');
    if (pre) pre.parentNode.removeChild(pre);
    ad.style.visibility = 'visible';
    ad.classList.add('go');
    if (forceStatic) { seek(TOTAL); settle(); return; }
    Promise.all(anims().map(function (a) { return a.finished; })).then(settle, function () {});
  }
  function whenLoaded() {
    var fonts = document.fonts && document.fonts.ready;
    if (fonts) fonts.then(start, start); else start();
    setTimeout(start, 3000);
  }
  if (document.readyState === 'complete') whenLoaded(); else window.addEventListener('load', whenLoaded);
})();
