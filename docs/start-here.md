# Display Ad Builder: start here

Dec 11, 2026 · @Shaun Jensen

The Display Ad Builder turns one approved 300x250 in Figma into a full set of animated HTML5 ads, ready for the ad server. You design and decide; Claude does the busywork of laying out sizes, exporting, building, packaging and checking.

It runs as an app on claude.ai. Each step has a button that hands work to Claude, and a status area that shows when Claude is working and when it's your turn.

## Ground rules

The tool was built around a few decisions made at the start. They're why it works the way it does.

- **Figma is the single source of the layouts.** Every size lives in your Figma file, not in the app. To change a layout, change it in Figma; the app re-reads it.
- **You keep creative control.** Claude lays out the sizes as a first pass, then hands them back to you. You refine crops, rebreak copy, retouch and extend photos (in Photoshop if needed), and nothing moves forward until you click **Done designing**.
- **Claude never re-crops your photos.** Images are exported from Figma exactly as you framed them, at 2x. If a capture isn't good enough, drop your own export on the Assets box and it replaces it.
- **Type stays editable in Figma and ships as outlines.** Text is exported from Figma as outlined SVG, one file per line, so no font files go into the ads and licensing isn't an issue.
- **One project file holds the whole job.** It stores the Figma link, sizes, timing, feedback and settings, so anyone can reopen a job weeks later, re-link Figma and rebuild.
- **Revisions are yours to name.** The revision (R00, R01…) only changes when you change it. Internal rounds keep the same number until the client sees it.
- **Client approval happens where it does today.** The app doesn't replace your review tool; it produces the files and previews you share.

## The six steps

The sidebar walks a job through six steps in order. Change something in an earlier step and the later ones reopen, so nothing goes out stale.

| Step | What you do | What Claude does |
| --- | --- | --- |
| 1. Start | Paste the Figma link to your approved 300x250, or open a saved project file | Reads the file and finds each concept (one per 300x250) |
| 2. Set up | Enter the WMJ job and revision, pick sizes, choose key frame animations if you want them | Lays out every size in Figma, next to your master |
| 3. Layout | Clean up each size in Figma, then click **Done designing** | Re-reads Figma, captures the photos at 2x, exports logo and offer as SVG, and flags layout problems (hidden copy, small type, collisions) |
| 4. Animate | Pick a motion template or describe what you want; leave feedback per size or for the whole concept | Builds every size, shows them at actual size with a timeline you can scrub, and rebuilds on your feedback |
| 5. Generate | Confirm production settings: ad server (CM360 by default), click-through, loops, size targets | Builds, packages and checks every ad |
| 6. Download | Fix or accept any warnings, then **Download all** | Lists each ad's weight and run time, offers one-click fixes (such as trim to 15 s), and bundles everything into one zip |

You can fix any warning yourself or accept it with a reason; accepted warnings are saved in the project.

## Key frame animations

With **Key frame animations** ticked in Set up, you design the animation's moments in Figma and Claude animates between them. Claude lays out each size as a row: the size itself, then "300x250 @ 2" and "300x250 @ 3" beside it.

1. Edit the "@ 2" and "@ 3" frames into the next moments of the story.
2. Keep a layer's name the same across frames and it glides (and scales) from one position to the next.
3. Add a layer to a later frame and it fades in; delete it and it fades out.
4. Want only 2 frames for a size? Delete its "@ 3" frame. (SMFB's mobile sizes do this.)
5. Set how long a frame holds by adding it to the name: "300x600 @ 2 · 2.5s". The default is 2 s, or 3 s for the last frame.

Timing can also be adjusted per size in Animate with plain feedback, such as "shorten the first frame to 1 second".

## Delivery and reopening a job

**Download all** saves one zip for the media team:

- `cm360/`: one HTML5 zip per size, named with the size last, such as `SMFB_nsgh_R00_300x250.zip`
- `backups/`: a backup JPG of each ad's end frame (40 KB target)
- `project/`: the project file (`storyboard.json`)

Every ad is checked against the ad servers' rules before you can download: weight (200 KB, or 50 KB for mobile sizes), run time (15 s), click tag, and no outside requests.

To pick up a job later, extend a campaign or make a revision, choose **open a saved project** on Start and drop in the project file. Claude re-links the Figma file and compares the frames. If nothing changed, you land at Generate; if frames changed, you go back to Layout with a list of what moved. For an extension, duplicate the Figma file and paste the new link before you continue.

## Tips and what's next

- **Name layers clearly in Figma.** Claude finds the logo, headline, photo and offer by layer name, and key frames match layers by name.
- **Wait for the status area.** When it says Claude is working, the step's buttons lock until Claude is finished.
- **Use comments for anything the buttons don't cover.** Comment on any part of the app and Claude picks it up.
- **Coming soon:** versions from a spreadsheet (A/B copy, images, landing pages, languages), MP4 video and a storyboard PDF for client review.
