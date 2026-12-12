# Lavidge Display Ad Builder: a guide for designers and QA

Nov 19, 2026 · @Shaun Jensen

## What it is

The Display Ad Builder turns an approved 300x250 design in Figma into a full set of animated HTML5 banners, ready for the ad server. You talk to Claude in plain words; Claude does the production work and stops for your approval at every step.

A job runs in three phases, and they don't have to happen in one sitting:

1. **Design.** The approved 300x250 is replicated into the other sizes in Figma, and designers adjust and refine those frames until they're right.
2. **HTML build.** Claude animates every size, you art direct the motion, and Claude packages, checks and delivers the ads. This can follow the design in the same session or weeks later.
3. **Reuse.** For a campaign extension, client or Creative Director feedback, or a rebuild, the job's saved instructions are applied to a new or modified Figma file, so nobody rebuilds the motion from scratch.

**What comes out:** Figma pages with every size, a live preview page, upload-ready zips for each ad server, backup images, a QA report, a client approval page, MP4/GIF files for decks, and a handoff package. You never touch code unless you want to.

## You stay in control

Claude does the production work; you make the creative calls. Each phase ends at a stop point, and nothing moves on until you approve.

&#91;embedded content: job flow · 3 stop points where you decide\]

- **Phase 1, after the resize.** The new sizes are ordinary Figma frames built from your layers. Move, re-break, swap or redesign anything by hand. When you approve them, Claude reads the frames as you left them and builds from your version, not its own.
- **Phase 2, during motion.** The preview is a working draft. Direct it the way you would an animator: order, timing, holds, easing, what enters when, and size-by-size exceptions. Claude never decides the motion is final; you do.
- **Phase 2, before anything ships.** Export options sit in a panel you control. The client sees the ads only on an approval page you choose to share.
- **Phase 3, before reuse goes out.** Saved motion applied to a new or changed file comes back to the preview first, and you art direct it exactly as in Phase 2. Each round becomes the next revision (R01, R02...).

You can also stop at any point and take over. The Figma file is yours, and the job's instructions live in a readable file (`storyboard.json`) that you or a developer can edit directly. Claude rebuilds from whatever you change.

## Getting started (new to Claude)

If you just installed Claude, three things need to be in place: the desktop app, the Figma connection, and the Lavidge display-ads skill. Setup takes about 15 minutes, once.

**A few terms first**

- **Chat:** you talk to Claude in normal sentences. There are no commands to memorize.
- **Skill:** a saved set of instructions that teaches Claude a specific job. The `lavidge-display-ads` skill holds our house rules: sizes, ad server specs, weight targets, naming, QA. When you ask for display ads, Claude loads it automatically. You can also call it by name: type `/lavidge-display-ads`.
- **Connector:** a link between Claude and another app you use, such as Figma. It lets Claude read your frames and lay out new ones.
- **Artifact:** a private web page Claude makes for you (a preview, a panel, an approval page). It opens beside the chat, and you choose who to share it with.

**Setup steps**

1. **Install the Claude desktop app** and sign in with your Lavidge account. The desktop app matters because it lets Claude use a folder on your Mac.
2. **Connect Figma.** In Claude's settings, find Connectors and connect Figma with your Figma login. Claude can only see files your Figma account can see.
3. **Add the skill.** Shaun will share `lavidge-display-ads` with you. Once it is added, it shows in your list of skills.
4. **Get the toolkit folder.** This is the code the skill runs. Put it at `Documents/Claude/lavidge-display-ads` on your Mac (a GitHub link is coming; until then, ask Shaun for the folder).
5. **Give Claude the folder.** In a new chat in the desktop app, open the **+** menu, choose **Add folder**, and pick `Documents/Claude`. Claude asks permission before it reads or writes anything there.

**Check it works:** in a new chat, paste a link to a 300x250 frame in a scratch copy of any Figma file and type *"Using the display ads skill, lay out the standard sizes from this on a new page."* A new page with the other six sizes should appear in that file within a few minutes.

## How a job runs: three phases

Each phase can be its own session, days or weeks apart. Between phases the job lives in two places: your Figma file, and the job folder (assets plus `storyboard.json`), so anyone can pick it up. The *italic lines* are examples of what to type; your own words work just as well.

### Phase 1: Design (initial layout)

**Start the job.** Paste the Figma link to the approved 300x250 and give Claude the basics.

> *"New display job for Acme Spring Sale. The approved 300x250 is here: \[Figma link\]. CM360, click-through https://acme.com/spring. No CTA button."*

Claude opens the frame, lists the layers it found (photos, logo, headline, legal), and confirms the details back to you. If anything is unclear, such as which layer is the logo, it asks.

**Replicate the sizes.**

> *"Lay out the standard sizes from the 300x250 on a new page."*

Claude builds 300x600, 160x600, 970x250, 728x90, 320x50 and 320x100 beside your master, using the real layers. With several concepts, each gets its own page. Claude tells you what to look at, such as copy that re-broke at a smaller size. **Nothing is animated yet.**

**Adjust and approve.** Refine anything directly in Figma, as much as you like. When the sizes are right, say *"Sizes are approved."*

**Additional sizes on request.** The standard set is seven sizes, but any size can be added at any phase: *"Add a 320x480 and a 300x1050."* Claude lays them out from the master, you adjust and approve them like the others, and in Phase 2 they get the same motion, QA and packaging. A size added after launch goes through Phase 3 like any other change.

### Phase 2: HTML build

Start it right after Phase 1, or weeks later in a new chat: *"Build the HTML for Acme Spring Sale from the approved sizes."* Claude reads the Figma frames as they stand now, so late design tweaks are picked up.

**Fonts.** Claude needs the font files to set type exactly as Figma does. Drag them (.woff2, .otf or .ttf) into the chat or drop them in the job folder, and say which weights are used. Claude cuts each font down to only the characters in your copy, which keeps the ads light. If the font isn't licensed for web or ads, say *"outline the text"*: the type is drawn as shapes and no font file ships (see Legal).

**Motion: preview and art direct.**

> *"Animate it: photos slide in, then the logo; the headline and offer box push the logo up. About 9 seconds, play twice."*

Claude builds every size and opens a **preview page** with all the ads playing side by side. Watch, then direct it the way you would an animator:

- *"I want to see the logo in the first 3 seconds."*
- *"Hold the end frame a beat longer."*
- *"The 728x90 feels crowded; drop the subhead on that size only."*

Each change is rebuilt and the preview refreshes. Repeat until it's right. Every decision is saved to the job's `storyboard.json`, which is what makes Phase 3 possible.

**Message variants from a spreadsheet.** When one design carries several messages (audiences, offers, languages or landing pages), put them in a spreadsheet, one row per message, and attach it: *"Build these message variants from the attached sheet."* Ask Claude for a starter sheet and it lists the element names for your job.

| Column | What it changes | Example cell |
| --- | --- | --- |
| `variant` | The version's name, used in file names (required) | `spanish` |
| `clickUrl` | Landing page for this version | `https://acme.com/es/primavera` |
| an element name, e.g. `headline` | New text for that element in every size, an image file name to swap a photo, or `_hide` / `_show` | `Spring savings start now` |
| size + element, e.g. `728x90.headline` | The same change, for one size only | a shorter headline for the leaderboard |
| element + `.css`, e.g. `headline.css` | A style tweak to make the new copy fit | `font-size: 20px;` |
| `notes` | Nothing; a place for your own notes | `Past customers` |

Empty cells keep the approved design. Each variant gets its own zips, backups, QA and tab on the approval page, and QA flags copy that runs too long or uses characters the font file lacks.

**Export settings (the options panel).** The panel opens when you say *"Show me the export settings"*, and Claude offers it before a job's first export. It's a page beside the chat with every packaging option as a toggle or menu: ad servers, border, preloader, loop count, backup image, retina, size targets, minify, outlined text, and custom CSS or JS. Make your picks and click **Save**; Claude reads them and rebuilds. Defaults follow house standards, so most jobs need no changes.

**QA, client review, delivery.** *"Export it and make the approval page."* Claude runs QA (see For QA), then publishes a **client approval page**: each ad with Replay, weight, run time, an Approve / Request changes button and a comment thread. Share it with the client. The first presentation is the initial layout; each round of changes becomes the next revision (R01, R02...) on the same link. Final zips, backups and the handoff package are saved to your folder.

### Phase 3: Reuse and revisions

Every job saves its instructions in `storyboard.json`: each size's layout, every animation beat and its timing, the export settings and the revision history. Apply them to a new or changed Figma file instead of starting over.

- **Campaign extension.** New photos or copy in a new or duplicated Figma file: *"Apply the Acme Spring Sale motion to this file: \[Figma link\]."*
- **Client or Creative Director feedback.** *"R01: headline in on the first frame, and slow the photos down."* Claude changes only what was asked, and QA can show exactly which sizes and moments changed.
- **Rebuild or handoff.** Someone else, months later, adds the job folder to a chat: *"Rebuild Acme Spring Sale and swap in the new logo."*

The result always comes back to the preview first, and you art direct it as in Phase 2. When the new file differs a lot from the old one, such as a new element or a very different composition, Claude tells you which moments need your decision rather than guessing.

## What you can ask for

You don't need to remember feature names. Describe what you want, and these are the things Claude can do.

| Feature | What it does | Try saying |
| --- | --- | --- |
| Resize in Figma | Lays out the standard sizes from one 300x250, on its own page per concept | "Make the other six sizes for each concept, one page each" |
| Motion preview | Builds every size and shows them playing side by side | "Show me the preview" |
| Art direction | Changes order, timing, easing, holds, loops, per size or for all | "Bring the logo in after the plates and center it" |
| Export settings panel | Toggles for packaging and QA options, saved per job | "Open the export settings" |
| Ad servers | CM360, DV360, Google Ad Manager, Google Ads, The Trade Desk, Adform, Flashtalking, StackAdapt, Amazon DSP, generic IAB | "Also build it for The Trade Desk" |
| Font subsetting | Keeps only the characters your copy uses | "Here's the font, subset it" |
| Outlined text | Draws type as shapes so no font file ships | "Outline the text" |
| Message variants | Builds one version per spreadsheet row: copy, image, landing page or language | "Build these variants from the attached sheet" |
| Video and GIF | MP4 and GIF of each ad for decks and client emails | "Make videos of the final ads" |
| Client approval page | Approve / Request changes and comments per ad, one link across revisions | "Make the approval page for R02" |
| Storyboard document | Written sequence with key-frame images, for the team or client | "Write up the storyboard" |
| Handoff package | Final zips, source, storyboard and a README so anyone can rebuild | "Package the handoff" |
| Additional sizes | Adds any size beyond the standard seven, laid out in Figma first, then animated and QA'd like the rest | "Add a 320x480 and a 300x1050" |
| Motion from Figma scenes | Frames named like "300x250 @ 1.5s" set when each element enters, where it slides in from, and later moves | "I laid out the scenes on the Motion page; use them" |
| Figma sync | Reads your adjusted Figma frames and carries only what you changed into the build; lists anything that needs a decision | "I updated the sizes in Figma, pick up my changes" |
| Retina images | Uses your 2x exports, trims oversized files, and lists every image to export with its exact pixel size | "Turn on retina and give me the export list" |

## The options panel

The options panel opens beside the chat when you say *"Show me the export settings"*, and Claude offers it before a job's first export. Your picks are saved with the job, so the next export, or a Phase 3 rebuild weeks later, uses the same settings. Use the checklist below to walk a job's settings before export.

&#91;image: The options panel: Review page, Banner options and Code output settings\]

**Review page**

- [ ] **Dark mode:** background of the client approval page.
- [ ] **Layout:** masonry (sizes wrap), even grid, or one size per row.
- [ ] **Banner labels:** frame dimensions, file name, or none.
- [ ] **Republish the review link:** keeps the same link for the client every revision.
- [ ] **Branded header:** your own HTML bar (for example, an agency logo) at the top of the page.

**Banner options**

- [ ] **1px border:** on by default, color adjustable (#c8c8c8).
- [ ] **Preloader:** a spinner until images and fonts are ready, color adjustable.
- [ ] **Loops:** use the storyboard's count, or force 1, 2 or 3. Infinite looping isn't offered; ad servers cap it at 3.
- [ ] **Backup image:** an end-frame JPG per size, with a KB target (40 KB default), and optionally inside each zip.
- [ ] **Retina @2x images:** for sharper photos; needs 2x exports from Figma.
- [ ] **Max file size per banner:** warns over 150 KB, or 50 KB for 320x50, 300x50 and 320x100.
- [ ] **WebP images:** smaller files; confirm the ad server accepts .webp first.

**Code output**

- [ ] **Ad servers:** CM360, DV360, Google Ad Manager, Google Ads, The Trade Desk, generic IAB, Adform, Flashtalking, StackAdapt, Amazon DSP. Each one checked gets its own set of zips.
- [ ] **Click-through URL:** must start with https://.
- [ ] **Animation engine:** GSAP timeline (default), or CSS keyframes: the same motion with no GSAP in the ad, about 28 KB lighter per size.
- [ ] **Outline text:** type ships as vector shapes with no font file, for fonts not licensed for ads.
- [ ] **Minified code:** smaller, harder-to-read files.
- [ ] **Inject custom code:** your own CSS or JS added to every size.
- [ ] **Individual .zip per size:** always on; ad servers take one zip per creative.
- [ ] **Handoff package:** adds the source, storyboard and README so anyone can rebuild the job.

When you're done, click **Save settings** and ask Claude to export. **Copy JSON** gives you the same settings as text, to paste into another job.

## For QA

Every build runs automated checks on every zip. Each ad gets a status: **pass**, **pass with warnings**, or **fail**. A failed ad should not go out. The results are in the job's `dist/report.json`, on the preview page, and on the client approval page.

**What the automated checks cover**

| Area | Fails the ad | Warns |
| --- | --- | --- |
| Packaging | `index.html` not at the zip root; system junk files (`.DS_Store`, `__MACOSX`); too many files for the ad server | Folders inside the zip; WebP images; OTF/TTF fonts (Google Ads won't take them) |
| Weight | Over the ad server's hard limit (Google Ads 600 KB, CM360 9.5 MB) | Over the house target: 150 KB, or 50 KB for mobile sizes |
| Click-through | Missing or wrong `ad.size` tag; missing click tag; landing URL hard-coded instead of the click tag; for Adform and Flashtalking, a missing or mismatched manifest or platform script | Ad server with no published HTML5 spec (StackAdapt, Amazon) |
| Network | Calls to outside servers (except the ad server's own script); Google Fonts loaded live; `localStorage` (CM360 rejects it) |  |
| Timing | Runs over 30 seconds; more than 3 loops; animation never starts | Runs over 15 seconds (The Trade Desk and many publishers) |
| Layout | Text runs outside the ad on the end frame; text overlaps other text, the logo or the CTA; the font is missing characters the copy uses |  |
| Errors | Any browser console error |  |
| Backup image | Wrong dimensions | Heavier than its target |

**What still needs a person**

- **Click-through in the real ad server.** Upload to CM360 (or the platform) and click every size in its preview. Flashtalking and Adform zips should go through the platform's own validator before the first delivery.
- **Proofing.** Copy, legal lines, prices and dates against the approved comp. QA checks fit and overlap, not spelling.
- **Motion review.** Watch each size through every loop. Look for jumps between frames, an end frame that is hard to read, or motion that is too fast for the copy.
- **Backups.** Open each backup image. It is the end frame, so make sure that frame tells the whole story.
- **Devices.** Spot-check on a phone and in Safari, Chrome and Edge.

**Comparing rounds**

When a revision should change only one thing, ask Claude to *"compare R01 to the initial layout"*. It checks the two builds frame by frame and reports which sizes changed and at which moments, so you only re-review what moved.

## Legal, briefly

Nothing here blocks client work. These are our working notes, not legal advice.

- **Animation library (GSAP):** the free standard license covers commercial work, including client ads. It bars using GSAP inside a no-code visual animation product that competes with Webflow. Our tool is internal, so we are fine; revisit this if we ever sell or license it.
- **Fonts:** only ship fonts licensed for web or ad use. Open-license fonts such as Open Sans are fine. Brand fonts like Gotham or Proxima Nova need an ad or web license, or use outlined text. Outlining is usually allowed, but check the font's license.
- **Origin:** the tool was inspired by the open-source project banner-forge (Apache-2.0). No code was copied, so no attribution is owed.
- **Client assets:** photos, logos and copy keep their usual usage rights. The tool doesn't change who owns what.

## Quick reference and current limits

| Item | Value |
| --- | --- |
| Standard sizes | 300x250, 300x600, 160x600, 970x250, 728x90, 320x50, 320x100 |
| Default ad server | CM360 (one CM360 tag runs on every DSP in a buy) |
| Weight target | 150 KB per ad, 50 KB for mobile sizes |
| Run time | 15 s or less recommended, 30 s maximum, 3 loops maximum |
| Toolkit folder | `Documents/Claude/lavidge-display-ads` |
| Skill name | `lavidge-display-ads` |
| Owner | Shaun (design and digital strategy) |
| Version labels | Initial layout, then R01, R02... (R = revision) |

**Not built yet**

- Scenes set entrance times and up/down moves; sideways moves from scenes are next.
- 2x images still come from a designer export in Figma (Claude's workspace can't download Figma assets); Claude lists exactly which files and pixel sizes to export.
- The toolkit on GitHub, so updates reach everyone at once.
