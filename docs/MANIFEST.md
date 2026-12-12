# Manifest

Every file in this repo, with one line on what it does. The repo root is the toolkit and the Claude skill
(`SKILL.md` at the top); `app/` holds the published app page plus its build scripts. Last checked 11 Dec 2026:
`app/index.html`, `app/app.css` and `app/app.js` match the live artifact (version `1797022487-8950`) byte for byte.

| File | What it does |
|---|---|
| `.gitattributes` | Line endings (LF) and binary types for git. |
| `.gitignore` | Keeps job folders, previews, build output, zips, secrets files, installed packages, caches and editor clutter out of git. |
| `README.md` | Toolkit guide: files, setup, a job start to finish, storyboard.json, ad-server rules, restoring and sharing the app, source control. |
| `ROADMAP.md` | What's built, what's next, and known gaps (the "gaps doc"). |
| `SKILL.md` | Claude skill entry point: when to use the toolkit, the request loop, ground rules, build commands, delivery rules. |
| `ad.js` | Motion engine on GSAP that runs inside every ad (frames, beats, pushes, loops, key frame mode). |
| `adkit.py` | The pipeline: generate, package, render backups, validate, preview, docs, handoff, apply settings, variants, video, review, figma-sync. |
| `app/PLAYBOOK.md` | How the worker chat handles every app request: actions, job fields written, build and asset steps. |
| `app/app.css` | The app's styles. |
| `app/app.js` | The app's code: screens for each step, the request bridge to Claude, uploads and downloads. |
| `app/asset_capture.py` | Plans, stitches and checks the 2x photo captures from Figma (Done designing). |
| `app/build_from_figma.py` | Builds a concept from Figma parts and outlined text (template animations), then runs adkit.py all. |
| `app/build_keyframes.py` | Builds a concept from Figma key frames (frame 1, "@ 2", "@ 3"), then runs adkit.py all. |
| `app/capabilities.json` | The capabilities the published artifact declares; declare the same when publishing a new copy. |
| `app/config-app.example.json` | Template for the config/app database document (chatUrl = YOUR_WORKER_CHAT_URL). |
| `app/index.html` | The app's page shell (sidebar, main area); loads app.css, app.js and Open Sans. |
| `app/project_file.py` | Packs and unpacks the project file (storyboard.json) used to reopen a job. |
| `css-engine.js` | Small runtime for engine "css" builds (motion as CSS keyframes, no GSAP in the ad). |
| `docs/MANIFEST.md` | This file. |
| `docs/SETUP.md` | How to run this on another computer and account: connections, software, skill install, the worker chat link, database collections, Shaun-only parts, gaps. |
| `docs/help-guide-2026-11-19.md` | Export of the older "guide for designers and QA" Claude Doc that the app's Help guide link opens (19 Nov 2026; describes the pre-app workflow, so partly outdated; one image and one diagram were replaced by placeholders in the export). |
| `docs/start-here.md` | Export of the "Display Ad Builder: start here" Claude Doc for designers (11 Dec 2026). |
| `figma/collect-parts.js` | Figma script: renders backgrounds, logo and CTA for a build. |
| `figma/export-assets.js` | Figma script: lists image layers and captures them at 2x (in strips when large). |
| `figma/export-text.js` | Figma script: exports text as outlined SVG, one file per line. |
| `figma/fix-cta-size.js` | Figma script: raises CTA text to a minimum size in one frame (layout fix). |
| `figma/layout-check.js` | Figma script: read-only layout QA across a concept's sizes. |
| `figma/layout-sizes.js` | Figma script: lays out the selected sizes from the 300x250 master. |
| `figma/read-frames.js` | Figma script: read-only snapshot of size and scene frames for figma-sync / figma-scenes. |
| `package.json` | Node dependency list: GSAP 3.15.1 (npm install). |
| `requirements.txt` | Python dependencies: playwright, pillow, fonttools, brotli. |
| `review-template.html` | Client approval page template used by adkit.py review. |
| `tests/figma-sync/snapshot.json` | A real Figma snapshot used to test figma-sync (frame and layer data only, no images). |
| `tools/compare.py` | QA helper: pixel-compares two builds at 12 points in the timeline. |
| `tools/frames.py` | QA helper: key-frame contact sheet of one built ad, optionally beside a Figma reference. |

## Not included, and why

| Item | Why |
|---|---|
| `previews/` (387 files) and `downloads/` (96 files) in the artifact | Built ads, previews and client creative; kept out of the repo. |
| Job zips, backups and project files (artifact assets) | Exported ads and client creative; kept out of the repo. |
| The app's database (`jobs`, `requests`, `config`) | Live job data, not code; it stays in the artifact. Its structure is in docs/SETUP.md; `config/app` is reproduced as a template. |
| Per-job working folders (`/home/claude/jobs/…`) | Client creative and build output, plus one-off scripts written for single jobs (key frame layout, layer read, plate capture, trim). Not general enough to ship; listed as gaps in docs/SETUP.md. |
| `node_modules/` | Installed packages; recreate with `npm install`. |
| An older SKILL.md (19 Nov 2026) in the worker's workspace | Superseded by the current SKILL.md (it described 150 KB limits and a pre-app workflow). |
| A separate "setup notes" file and "gaps doc" | None exist as separate files: setup is in `README.md` and docs/SETUP.md; gaps are in `ROADMAP.md` (Known gaps) and docs/SETUP.md. |
| Credentials | None found. Figma is reached through Claude's Figma connector (OAuth), so no token is stored anywhere. |
| The Help guide and start-here docs themselves | Claude Docs live on claude.ai; Markdown exports are in `docs/`. |
