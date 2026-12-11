# LAVIDGE Display Ad Builder

An internal tool that turns an approved 300x250 in Figma into a full set of HTML5 display ads: it lays out every size in Figma, lets a designer clean them up, animates them from a brief, then builds, packages and checks the ads for delivery.

Built by Shaun Jensen with Claude. Repository set up by Moe Tripp.

## How it works

The tool has two halves:

1. **The app (front end).** A Claude artifact, "Display Ad Builder", with five stages: Setup, Layout, Animate, Generate, Download. Each project is saved as a record in the artifact's own database (`jobs/<id>`).
2. **The worker (Claude).** The app does no Figma or build work itself. Each green button writes a request (`requests/<id>`) and sends a message through the artifact's comments bridge to a Claude chat. That chat uses the Figma connection, the skill and the toolkit to do the work, writes progress into the job and hands control back to the user.

`toolkit/PLAYBOOK.md` is the contract between the two halves.

## Repository layout

| Folder | What's in it |
|---|---|
| `app/` | The artifact's code: `index.html`, `app.css`, `app.js` |
| `skill/` | The Claude skill that does the work (`SKILL.md` and its files) |
| `toolkit/` | The adkit toolkit, including `PLAYBOOK.md` |
| `docs/` | Setup and usage notes |

Left out on purpose: sample builds (`previews/`), exported ads and zips, and anything holding a password, token or key.

## Known limits (as of December 2026)

- **One worker chat.** The app sends every request to a single Claude chat, set as `DEFAULT_CHAT` in `app/app.js` (it can be overridden by `config/app` → `chatUrl` in the app's database). That chat is currently Shaun's, so it has to be running for anything to happen, and it works on one job at a time for everyone.
- **One Figma account.** Figma files have to be reachable by the Figma connection in that worker chat.
- **Editor access for uploads.** People shared on the artifact as commenters may not be able to upload fonts or assets.
- **Coming soon in the app:** MP4 export, storyboard PDF, versions from a spreadsheet.

Before anyone else runs their own worker, the app needs a way to send requests to that person's chat (or to a shared worker) instead of the one hard-coded link.

## Setting it up on a new machine

_To be filled in from Shaun's setup notes:_ Figma connection, where the toolkit lives, how the skill is installed, and how to point the app at a worker chat.

## Keeping this repo current

At the end of every working session: copy any changed app, skill or toolkit files here, then commit and push with a short note on what changed.
