# Display Ad Builder: setup

How to get the Display Ad Builder running for someone other than Shaun. Written 11 Dec 2026, from the state of the
live app (artifact version `1797022487-8950`) and the toolkit on Shaun's Mac.

## How the pieces fit

There are three parts, and all three are needed:

1. **The app** (`app/`): a web page published as a claude.ai artifact. Designers use it. It never does the work
   itself: it writes a request to its own database and sends Claude a comment.
2. **The worker chat**: a Claude chat that receives those comments and does the work (Figma reads and writes,
   builds, packaging, QA), then writes the results back into the app's database.
3. **The toolkit and skill** (this repo's root): the scripts and instructions the worker chat uses:
   `adkit.py`, `ad.js`, the `figma/` scripts, the build scripts in `app/`, and `app/PLAYBOOK.md`.

No passwords, API tokens or keys are stored in any file. Figma is reached through Claude's Figma connector (signed
in with OAuth inside claude.ai), not a token, so there was nothing to replace with a placeholder.

## 1. Accounts and connections

- **Claude:** a claude.ai account in the Lavidge organization, with artifacts and the Claude desktop app.
- **Figma connector:** connect Figma in claude.ai's connectors, signed in as someone who can **edit** the job
  files. The worker reads frames, lays out sizes and captures images through it. Figma's asset-download URLs are
  blocked from Claude's cloud workspace, so photos are captured as 2x screenshots instead; no extra setup.
- **Computer connection (optional but used today):** the Claude desktop app with a folder on the person's computer
  added to the chat, so the worker can keep the toolkit in sync with a local copy.
- **No other connectors are needed.** The worker must not send email, Teams or ClickUp messages from a request.

## 2. Software for the worker

The worker runs in Claude's cloud workspace, which has Python and Node. To run the toolkit on a computer instead:

| Need | Version | Install |
|---|---|---|
| Python | 3.9+ | `pip install -r requirements.txt` (playwright, pillow, fonttools, brotli) |
| Chromium for Playwright | current | `python3 -m playwright install chromium` |
| Node + GSAP | Node 18+, GSAP 3.15.1 | `npm install` in the toolkit folder |
| numpy | any | `pip install numpy` (used by `tools/compare.py`; not in requirements.txt) |
| openpyxl | any | only for `.xlsx` variant sheets |
| ffmpeg | any | only for `adkit.py video` (MP4/GIF) |
| cairosvg | any | used by hand on SMFB to make the mobile PNGs (see "Known gaps") |

## 3. Where the toolkit and the skill live

- **Toolkit:** this repo (on Shaun's Mac, the same files are in the folder
  `~/Documents/Claude/lavidge-display-ads`). The worker copies it into its workspace at
  `/home/claude/lavidge-display-ads` and keeps job folders in `/home/claude/jobs/<jobId>/` (paths in
  `app/PLAYBOOK.md` and `app/build_from_figma.py` assume these; change them if your worker uses other paths).
- **Skill:** the repo itself is the skill: `SKILL.md` is at its top. To install it as a Claude skill, zip the repo
  folder (with `SKILL.md` at the top level or inside the one folder) and upload
  it as a custom skill in claude.ai. Uploading skills may need to be allowed by the organization's admin; see
  https://support.claude.com for the current steps. The skill is **not installed on Shaun's account today**: the
  worker chat has been reading the toolkit folder directly.

## 4. How the app reaches the worker chat

When a designer clicks a step's button, `app.js` (`request()`):

1. writes `requests/<rid>` and sets `jobs/<jobId>.busy` in the app's database;
2. sends a comment to Claude through the artifact's comments capability (`comments.sendToClaude`), on the job's
   comment thread (`jobs/<jobId>.thread`), with the text
   `Ad Builder request <rid>: <action> for job <jobId>. Details: requests/<rid> and jobs/<jobId> in this app's database.`

The comment is delivered to Claude as a comment sent from the artifact; today these arrive in Shaun's worker chat,
which then follows `app/PLAYBOOK.md`. Test which chat receives them when someone else clicks, before relying on a
second worker.

If nobody picks a request up within 2 minutes (`PICKUP_MS`), the page shows **Open the Claude chat**. That link is:

- `config/app.chatUrl` in the app's database, if set (read once when the page loads); otherwise
- `DEFAULT_CHAT` in `app/app.js` (line 22), today `https://claude.ai/code/session_01NhehXoR7WgXPnZt2F6cpbA`,
  Shaun's worker chat. Both currently hold the same link.

**To run your own worker chat:**

1. Start a Claude chat with the artifact tools, the Figma connector and the toolkit (or the installed skill).
2. Write its link into the database: document `config/app`, field `chatUrl` (template in
   `app/config-app.example.json`, value `YOUR_WORKER_CHAT_URL`). Claude can do this with `db_write`.
3. Optionally change `DEFAULT_CHAT` in `app/app.js` to the same link and republish, so a fresh database still
   points somewhere sensible.

## 5. Publishing the app

`app/index.html`, `app/app.css` and `app/app.js` are the page, exactly as published. In a Claude chat with the
artifact tools, ask Claude to publish these three files as an artifact (or republish over the existing one) and to
declare the capabilities in `app/capabilities.json`: assets, comments, database (read: view, write: interact),
downloads and user profile. The page also loads Open Sans from Google Fonts.

The sidebar's **Help guide** links to `https://claude.ai/artifact/7agBU4Kb8bxt2mjciSxj2n`, a Claude Doc that is
private to Shaun (other people get an error) and dates from 19 Nov, before the app. A copy is in
`docs/help-guide-2026-11-19.md`. Point the link at `docs/start-here.md` (published as a doc and shared) or update it.

## 6. The app's database

| Collection | One document per | What it holds |
|---|---|---|
| `jobs` | job (id like `jmxj8x06t`) | The live project: WMJ job, revision, Figma link and connection, concepts and fonts, sizes, key frame layout (`layoutFrames`), layout issues, assets, brief, feedback (`fb`, `fbHistory`), previews, options, checks, downloads (asset ids), `stage`/`reached`, `busy` (the running request), `queue`, `last` (result of the last request), `thread` (its comment thread) |
| `requests` | request (id like `rmxjgkulz`) | `jobId`, `action`, `payload`, `status` (queued, working, done, failed, cancelled), `by`, `createdMs`, `priority`, and `answer` when the worker asked a question |
| `config` | one document, `app` | `chatUrl`: the worker chat link behind **Open the Claude chat** |

Field-by-field contracts for every action are in `app/PLAYBOOK.md` ("Actions"). Previews are artifact files under
`previews/<jobId>/…`; zips and project files are artifact **assets** referenced by id from `jobs/<id>.downloads`.
A newly published artifact starts with an empty database; old jobs come back by reopening their project files
(`storyboard.json`) from the Start screen.

## 7. What only works on Shaun's machine or account today

- **The worker chat** is Shaun's (`DEFAULT_CHAT` and `config/app.chatUrl`). Requests are sent as comments from the
  person clicking, so a designer other than Shaun currently depends on that chat being reachable.
- **The artifact** (slug `788e016d-5c90-4a85-a126-865d3e8d66aa`) is owned by Shaun and shared with named users. Its
  database, previews and downloads live there and are not in this repo.
- **The Figma connector** is signed in as Shaun; the worker can only open files his Figma account can edit.
- **Toolkit sync** goes to `~/Documents/Claude/lavidge-display-ads` on Shaun's Mac through the desktop app.
- **The Help guide** link opens only for Shaun.
- **Hard-coded paths:** `/home/claude/...` in `app/PLAYBOOK.md` and the `build_from_figma.py` docstring, and the
  artifact URL and slug in `app/PLAYBOOK.md`.

## 8. Known gaps (also in ROADMAP.md)

- **Key frame layout and capture are partly by hand.** `figma/layout-sizes.js` lays out ordinary sizes; the key
  frame rows ("300x250 @ 2", "@ 3"), the per-frame layer read, the outlined SVG export and the strip captures used
  for SMFB were written per job in the worker's workspace and are not saved as toolkit scripts. `build_keyframes.py`
  expects their output (a states + assets spec). This should be the next thing turned into scripts.
- **Mobile PNG step:** rasterizing logo, offer box and headline to 2x PNG for 320x50 and 320x100 (to stay under
  50 KB) was done by hand with cairosvg; it is not in a script yet.
- **"Trim to 15 s"** was done by changing the last frame's hold in the job spec and rebuilding; no script.
- `requirements.txt` lacks numpy (and the optional openpyxl and cairosvg).
- Only CM360 has been trafficked for real; the other nine ad servers pass the build checks only.
- The artifact holds at most 512 files, so old jobs' preview folders need clearing from time to time.
