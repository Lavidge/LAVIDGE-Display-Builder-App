# Roadmap

Status as of 2026-12-11.

## Built

### Display Ad Builder app (`app/`, Dec 2026)
- **Steps:** Start (new job, Figma link, or reopen a project file) → Set up → Layout → Animate → Generate → Download.
  Each step sends Claude a request; `app/PLAYBOOK.md` defines every action and the job fields it writes.
- **Set up:** Figma connection, WMJ job and revision (R00, R01…), size picker (standard 7 plus custom), one page per
  concept, **Key frame animations**. "Lay out sizes again" re-runs the layout.
- **Layout:** Claude lays out every size in Figma (`figma/layout-sizes.js`); the designer cleans up and clicks
  Done designing; Claude re-reads Figma, captures 2x assets, and runs the layout check, with fix-it-for-me and accept-with-reason.
- **Animate:** templates or "describe what I want"; previews of every size at actual size with scrubbable timelines;
  per-size and per-concept feedback rounds.
- **Key frames:** 2 or 3 designed frames per size; layers with the same name glide and scale between frames, new ones
  fade in, missing ones fade out; optional hold time in the frame name. First used on SMFB NSGH.
- **Generate:** ad servers, click-through (clickTag or custom URL), border, preloader, loops, size targets, retina,
  WebP, engine, minify, custom code, deliverables.
- **Download:** delivery check per size with one-click fixes (such as trim to 15 s), one bundle zip (ad zips, backups,
  project file), ad zips named `<client>_<campaign>_<rev>_<WxH>.zip`.
- **Project file:** `storyboard.json` with the Figma link, every choice and the build; reopening re-links Figma and
  compares frames, so an unchanged job comes back at Generate.
- **Mobile weight:** 320x50 and 320x100 rasterize logo, offer box and headline to 2x PNG to stay under 50 KB.

### Pipeline (`adkit.py`, Nov 2026)
- `new`, `generate`, `package`, `render`, `validate`, `preview`, `docs`, `handoff`, `apply`, `export`, `variants`,
  `video`, `review`, `subset-font`, `figma-sync`, `figma-scenes`, `assets`.
- **Single source:** `storyboard.json`. Rebuilds verified pixel-identical, including from a handoff zip in a clean folder.
- **Motion** (`ad.js`): fade, slides, scale, pop, land, wipe; frames, persistent beats, pushes, loops 1–3; key frame
  mode; waits for images and fonts; preloader, end-frame and reduced-motion mode.
- **Ad servers:** CM360 (default), DV360, GAM, Google Ads, The Trade Desk, IAB, StackAdapt, Amazon DSP, Adform,
  Flashtalking.
- **QA:** validator (fails and warns, see README), backup rendering, measured run time, network and console checks,
  text checks (missing glyphs, overflow, collisions).
- **Outlined text:** type exported from Figma as outlined SVG, so no font ships.
- **CSS engine** (`engine: "css"`): GSAP-free ads from the same timeline.
- **Video and GIF** (`adkit.py video`), **spreadsheet variants** (`variants.csv`/`.xlsx`), **client approval page**
  (`adkit.py review`), **Figma sync and scenes**, **retina 2x** checks and `ASSETS.md`.

## Next

1. **Versions from a sheet in the app** (A/B copy, image, landing page, language per row). `adkit.py variants` exists;
   the app's Set up shows it as Coming soon.
2. **MP4 video and storyboard PDF** as Download deliverables (both Coming soon in Generate).
3. **"Apply to every size"** for feedback and fixes, so one note can change all sizes at once.
4. **More than one non-text graphic per key frame** (today only the largest is placed; the rest are noted).
5. **Source control:** this folder into a shared repo so updates reach everyone.

## Known gaps

- **Figma asset downloads** are blocked from Claude's workspace, so photos are captured as 2x screenshots in strips
  (`app/asset_capture.py`); designers can drop better exports on the Assets box.
- **Brand fonts** missing from the Figma plugin runtime (Gotham) block copy edits and re-breaks in generated frames.
- **The artifact holds at most 512 files**, so old jobs' preview folders have to be cleared from time to time.
