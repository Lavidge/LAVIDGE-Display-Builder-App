# LAVIDGE display ads toolkit

Animated HTML5 display ads from Figma comps: one `storyboard.json` per job drives every size, the build packages
upload-ready zips per ad server, renders backups, runs QA, and writes a review page, a storyboard document and a
handoff package anyone can rebuild from.

Built with Claude for LAVIDGE, Nov–Dec 2026. First job: St. Mary's Food Bank NSGH retargeting (CM360).

Day to day, designers use the **Display Ad Builder** app (`app/`), a claude.ai artifact that walks a job from a Figma
link to delivered zips (Start → Set up → Layout → Animate → Generate → Download). Each step sends Claude a request;
Claude does the work with the scripts in this folder, following `app/PLAYBOOK.md`.

## What's in here

| Path | What it is |
|---|---|
| `adkit.py` | The pipeline: scaffold, generate, package, render, validate, preview, docs, handoff, apply settings, export |
| `ad.js` | Motion engine on GSAP: frames, persistent elements, entrances, pushes, loops, preloader, end-frame mode |
| `css-engine.js` | Small runtime for `engine: "css"` builds: the motion ships as CSS keyframes and the ad carries no GSAP |
| `app/index.html`, `app/app.js`, `app/app.css` | The Display Ad Builder app (published as a claude.ai artifact; job data lives in the artifact's database) |
| `app/PLAYBOOK.md` | How Claude handles each app request (actions, job fields written, build steps). Start here |
| `app/build_from_figma.py` | Builds a concept from Figma parts and text (template animations) and runs `adkit.py all` |
| `app/build_keyframes.py` | Builds a concept from Figma key frames ("300x250", "300x250 @ 2", "300x250 @ 3") |
| `app/asset_capture.py` | Plans, stitches and checks the 2x photo captures from Figma (Done designing) |
| `app/project_file.py` | Packs and unpacks the project file (`storyboard.json`) used to reopen a job |
| `figma/layout-sizes.js` | Lays out the selected sizes (or key frame rows) from a 300x250 master |
| `figma/read-frames.js` | Reads the size frames (and scene frames) for `figma-sync` / `figma-scenes` |
| `figma/collect-parts.js`, `figma/export-text.js` | Capture backgrounds, logo and CTA, and export outlined text, for a build |
| `figma/export-assets.js` | Lists and captures image layers for the Assets step |
| `figma/layout-check.js` | Layout QA across sizes (hidden copy, collisions, small type) |
| `figma/fix-cta-size.js` | Layout fix: raise CTA text to a minimum size in one frame |
| `tests/figma-sync/` | A real Figma snapshot used to test the sync |
| `tools/frames.py`, `tools/compare.py` | QA helpers: key-frame contact sheets, pixel comparison of two builds |
| `review-template.html` | Client approval page used by `adkit.py review` |
| `SKILL.md` | Claude skill entry point: when to use the toolkit, the request loop, ground rules |
| `ROADMAP.md` | What's built, what's next |

## Restoring and sharing the app

**Restore from source control.** The app is `app/index.html`, `app/app.js` and `app/app.css`. In a Claude chat with
this folder (or the repo) connected, ask Claude to publish the Display Ad Builder from `app/` as an artifact, either
over the existing artifact or as a new one. A new artifact also needs its capabilities declared (database, comments,
assets, downloads, user profile); Claude does this when it publishes.

**What source control does not hold:**
- **Live job data.** Jobs, requests, uploads, previews and generated zips live in the artifact on claude.ai.
  Republishing over the same artifact keeps them; a new artifact starts empty.
- **Old jobs.** Reopen them from their project files (`storyboard.json`) on Start; Claude re-links Figma and compares
  frames. Keep each job's project file in Lavidge's file storage.
- **The worker.** The app only queues requests; a Claude session does the work with `adkit.py`, `figma/` and
  `app/PLAYBOOK.md`. Any chat with this folder connected can take requests: point it at `app/PLAYBOOK.md`.

**Share outside Lavidge.**
- *Using our copy:* **Share** on the artifact can add outside people only if the claude.ai organization allows it.
  Their requests would run in our Claude session, against our Figma access and job data, so this rarely fits.
- *Their own copy (preferred):* send the repo or a zip of this folder. They publish the app on their own claude.ai
  account and connect their own Claude to the toolkit, so their jobs stay separate. Before sending, check that no
  client files are in the folder, and keep the licensing notes below (GSAP terms, banner-forge credit).

## Setup (once per machine)

Needs Python 3.9+ and Node 18+.

```bash
cd lavidge-display-ads
npm install                                  # GSAP, pinned
pip install -r requirements.txt              # playwright, pillow, fonttools, brotli
python3 -m playwright install chromium
```

## A job, start to finish

```bash
python3 adkit.py new jobs/acme-spring Acme SpringSale R01   # scaffolds storyboard.json + sizes/ folders
# put each size's assets in jobs/acme-spring/sizes/<WxH>/ and edit storyboard.json (positions from Figma)
python3 adkit.py all jobs/acme-spring                        # generate → package → render → validate → preview
python3 adkit.py export jobs/acme-spring                     # all + STORYBOARD.md + handoff zip
```

Everything lands in `<job>/dist/`: zips per ad server, `backups/`, `report.json`, `preview.html`,
`STORYBOARD.md` with key frames, and `handoff/<Name>_HTML5.zip`.

## Client approval page

```bash
python3 adkit.py review jobs/x      # adds this round to review/rounds/<version>.json, writes dist/review.html
```

- **What's on it:** one page per job, with a tab per round (R01, R02...) and a tab per variant when variants are built. Each ad has Replay, weight, run time and QA status, **Approve** / **Request changes**, and a comment thread. A progress line ("4 of 18 approved") and the round's changelog and timing tables sit alongside.
- **Publishing:** publish `dist/review.html` as a claude.ai artifact, then declare `{"db": {}, "user": {"scopes": ["profile"]}}` on it. Store the slug in `storyboard.json` → `review.slug` and republish the same slug every round, so the link never changes.
- **Reading decisions:** `db_list` on `rounds/<R>/status` (doc id `<set>~<size>`, `{state: approved|changes|pending, by, at}`) and `rounds/<R>/comments` (`{key, text, by, at}`).
- **Who can approve:** Contributor access or above. Share with the client as Contributors, or invite them as Editors by email. Viewers can watch and read but not decide.
- **The `review/` folder** is the round history. Keep it with the job.

## Outlined text (fonts not licensed for ads)

Set `build.outlineText: true`. (Builds from the app export type from Figma as outlined SVG, one file per line, so no font ships.)
- **How it works:** after generating, Chromium lays out every text block with the real font. Each glyph's outline is then drawn from the font file at the exact spot the browser placed it, and the font is dropped from the ads.
- **Result:** identical layout, with no font in any zip (NSGH: 4 KB lighter per size).
- **Font must cover the copy:** run `subset-font` if QA reports missing characters.
- **Handoff:** the source never includes the font, and its README tells the next person to supply their licensed copy.

## Video and GIF

```bash
python3 adkit.py video jobs/x                     # after `all`: dist/video/<name>.mp4 and .gif per size
python3 adkit.py video jobs/x --sizes 300x250 --scale 3 --fps 60
```

The timeline is stepped frame by frame, so the output is exact regardless of machine speed.
- **MP4:** H.264 at 2× by default, with a 0.5 s hold on the end frame.
- **GIF:** 15 fps at 1×, optimized palette, loops forever.
- **Use:** social, CTV, email and decks. Rendered media has no click-through.
- **Speed:** about 30 s per size; NSGH's six sizes took 3 min.
- **Handoff:** if a `video/` folder exists, the handoff includes it.

## Variants (one row per audience, offer or language)

Put `variants.csv` (or `variants.xlsx`) in the job folder. (Not in the app yet: "Versions from a sheet" is marked Coming soon in Set up.)

| Column | Effect |
|---|---|
| `variant` | id, used in file names (`Client_Campaign-<variant>_R01_WxH.zip`); required |
| `clickUrl` | landing page for this variant |
| `<element>` | new text (HTML ok) or image filename for that element in every size; `_hide` / `_show` |
| `<WxH>.<element>` | the same, for one size only |
| `<element>.css` / `<WxH>.<element>.css` | extra CSS, e.g. `font-size: 20px; width: 150px;`, to fit longer copy |
| `notes` | shown on the review page |

Empty cells change nothing. Swapped images are looked up in `variants/<variant>/`, then `variants/`, then the size folder.

```bash
python3 adkit.py subset-font jobs/x path/to/Font.woff2 --wght 400:800   # re-subset for all job + variant copy
python3 adkit.py variants jobs/x     # → dist/variants/<variant>/<network>/*.zip, backups, report.json, preview.html
```

QA catches the usual variant failures: characters missing from the font subset, text running outside the ad, and
text colliding with other text, the logo or the CTA. Fix them in the sheet with `.css` columns.

**Rule:** `storyboard.json` is the source of truth. Never hand-edit `sizes/*/index.html`; they're regenerated on every build.

## storyboard.json in one screen

- **Job info:** `client`, `campaign`, `version` (R01, R02...), `clickUrl` (https), `networks`, `figma` (file and frame ids).
- **style:** font family and file (WOFF2 in each size folder), text color, background color and image, border.
- **sequences:** shared timing, defined once.
  - `beats`: persistent elements entering at a time. `{el, anim, at}`, plus `pushes: [t, ...]` for elements that get pushed later.
  - `frames`: elements that enter, hold `hold` seconds, then exit. The last frame is the end frame and the backup image.
- **sizes:** per size, `sequence` plus `elements`.
  - Images: `src` and `box [x, y, w, h]`.
  - Text: `tag`, `text` (inline HTML), `css`, `bold`.
  - Size-specific motion: `crop` (slide in from that edge), `anim`, `dist`, `startY`, `pushY` (offsets aligned with the beat's `pushes`; `null` skips one).
- **build:** export settings (border, preloader, loops, backup KB, size targets, WebP, minify, injected code, preview page options). The app's Generate step sets these; `python3 adkit.py apply <job> settings.json` merges them.
- **changelog:** one entry per round.

**Motion names:** `fade`, `up`, `down`, `left`, `right`, `scale`, `pop`, `land`, `wipe`, `none`, plus `slide-from-crop`.
Entrances last 0.55 s, frame exits 0.35 s, pushes 0.55 s.

## Ad-server rules the validator enforces

- Fails:
  - **Text:** characters missing from the font subset, text running outside the ad, text colliding with other text, the logo or the CTA (all checked at the end frame).
  - **Click tag:** missing or wrong `ad.size` meta, a missing click tag (`clickTag`, `clickTAG` for TTD and Amazon) or, for Adform and Flashtalking, a missing or mismatched manifest and platform script, hard-coded exits.
  - **Self-contained:** external requests, Google Fonts, localStorage/sessionStorage, console errors.
  - **Limits:** run time over 30 s, more than 3 loops, the Google Ads 600 KB / 40-file and CM360 100-file limits.
- Warns:
  - **Weight:** over 200 KB, the Lavidge house target since Dec 2026 (50 KB for 320x50, 300x50, 320x100). Set per job in Generate.
  - **Run time:** over 15 s (TTD and many publishers).
  - **Backups:** over 40 KB, or inside a CM360 zip.
  - **Formats:** WebP, OTF/TTF.

CM360 is the default: a CM360 zip served as a CM360 tag runs on every DSP in the buy. Build other networks only for direct uploads.

| `networks` value | Click handling | Extra file in the zip |
|---|---|---|
| `cm360`, `dv360`, `gam`, `google-ads` | global `var clickTag` | none |
| `ttd` | `clickTAG`, also read from `?clickTAG=` | none |
| `iab`, `stackadapt` | `clickTag`, also read from `?clickTag=` | none |
| `amazon` | `clickTAG`, also read from `?clickTAG=` | none (QA warns: confirm with Amazon whether they need their own click API) |
| `adform` | loads `Adform.DHTML.js`, exits through `dhtml.getVar('clickTAG')` | `manifest.json` (size, clickTAG, source `index.html`) |
| `flashtalking` | loads Flashtalking `html5API.js` (v2.10), exits through `myFT.applyClickTag` | `manifest.js` (`FT.manifest`: filename, size, clickTagCount) |

Adform and Flashtalking load their platform script at run time, so QA allows those two hosts only. Local renders swap in a stub for them, so QA never depends on the vendor CDN.

## Figma

- **Reading comps:** use the Figma connector (`get_design_context`, `get_metadata`). In Claude's cloud workspace, Figma's asset downloads are blocked, so elements are pulled with `get_screenshot` (`contentsOnly`, base64) at 1×. Ask for 2× exports (logo as SVG, uncropped photos) for finals.
- **Laying out sizes:** `figma/layout-sizes.js` (the app's Set up step). With key frames on, each size gets a row: frame 1, "@ 2", "@ 3".
  - Brand fonts the plugin can't load (Gotham) can still be scaled, but copy and line breaks can't change.
  - Review screenshots and fix collisions by finding layers by name and type, not by child order.
- **Key frame animations:** the designer edits each size's "@ 2" and "@ 3" frames; layers with the same name glide between frames, new ones fade in, missing ones fade out. Optional hold per frame in the name ("300x250 @ 2 · 2.5s"). See `app/PLAYBOOK.md`.

### Bringing Figma changes into the storyboard (`figma-sync`)

1. Run `figma/read-frames.js` through `use_figma` (set `PAGE`, optionally `PREFIX` like "Option 2"). Save what it returns as `<job>/figma-frames.json`.
2. `python3 adkit.py figma-sync <job>` prints what changed; `--apply` writes it into `storyboard.json` (the old file is kept in `figma/storyboard.before-sync.json`) and adds a changelog line.

- **What it compares:** the new snapshot against the last synced one (`figma/baseline.json`), not against the storyboard. Hand-tuned storyboard values stay put; only what a designer moved, resized, retyped or re-sized in Figma is carried over. The first run just records the baseline.
- **What it carries:** element moves and resizes, text width, copy (bold runs become `<b>`), type size and line height. Swapped images, layers deleted in Figma, new layers the ad doesn't use yet, and moved elements with push moves come back as notes.
- **New sizes:** a frame for a size the storyboard doesn't have (e.g. "300x1050") becomes a new size: elements are matched to its layers by name, text and image, placed from Figma, and given the motion of the closest-shaped existing size. Its images are copied from that size as stand-ins; `ASSETS.md` lists what to export.
- **Shared layers:** elements cut from one Figma layer (like the three plates) move together and are flagged if the crop changed.

### Motion from scenes (`figma-scenes`)

Designers can lay out moments of the animation as frames named with a time: `300x250 @ 1.75s`, `300x250 @ 2.65s`. Keep the finished frame named just `300x250`. `read-frames.js` returns them under `scenes`; then `python3 adkit.py figma-scenes <job> [--apply]`.

- An element that first appears in a scene starts entering at that scene's time.
- Parked fully outside the frame in an earlier scene, it slides in from that side, by that distance (fade/up/down/left/right entrances only; pop, land and wipe are kept).
- A change in vertical position between scenes becomes a push: a 0.55 s glide starting at that scene's time, ending where the finished frame has it.
- Entrance times live in the sequence, so they apply to every size that shares it; the report says which.
- Not yet: sideways moves, and frame-by-frame elements (those are timed by holds).

### Retina images (`build.retina2x`)

Export images from Figma at 2x and put them in `sizes/<size>/`. With retina on, packaging trims anything over 2x down to exactly 2x, QA warns about images short of 2x with the pixel size to export, and `python3 adkit.py assets <job>` (also part of `export`) writes `dist/ASSETS.md`: every image per size with its Figma layer, its 1x and 2x size, and what's there now. Figma's asset downloads are blocked from Claude's workspace, so the exports are a designer step.

## Animation engines

- **`gsap`** (default): `ad.js` + GSAP 3.15.1 inlined, about 28 KB zipped.
- **`css`**: the same timeline, delivered as CSS `@keyframes` with a 1 KB runtime (`css-engine.js`) and no GSAP in the ad. The build runs the GSAP version in Chromium, reads every tween, and writes keyframes: GSAP's power1/power2 eases are reproduced exactly as cubic-beziers (inOut split at the midpoint), back eases are sampled at 60 fps. Verified on the NSGH job: motion positions match frame for frame, the end frame and backups are pixel-identical, and zips are about 28 KB lighter. While an element is mid-hold its text can antialias slightly differently (the browser draws animated layers on the GPU); the runtime hands everything back to plain styles at the end, so the end frame is exact. `window.__ad` works the same, so render, QA, video and compare tools don't change.

## Licensing notes

- **GSAP:** Webflow's standard no-charge license covers commercial work, including ads. With `engine: "css"` the delivered ads contain no GSAP code at all (it's only used at build time). It prohibits use in no-code visual animation tools that compete with Webflow, so check before productizing a visual timeline editor. AI-generated code is not a prohibited use.
- **Fonts:** embed only fonts licensed for ads (OFL fonts like Open Sans are fine). Licensed brand fonts (Gotham, Proxima Nova) need an ad/web license or outlined text.
- **Origin:** inspired by banner-forge (Apache-2.0, joeldkelly/banner-forge). No code was copied.

## Source control

This repo (`Lavidge/LAVIDGE-Display-Builder-App`) is the backup and change history. The live artifact on claude.ai is
what designers use, so changes flow one way for now: make them in the Claude chat that runs the Builder, then commit
and push here at the end of each working session. Editing files here does not change the live app until it is
republished from `app/`.

**Known limit:** every request goes to one Claude chat (`DEFAULT_CHAT` in `app/app.js`, overridable by `config/app` →
`chatUrl` in the artifact's database). That chat does all the work for everyone, one job at a time, using its owner's
Figma access. Letting each person run their own worker chat needs a change to how the app picks the chat.
