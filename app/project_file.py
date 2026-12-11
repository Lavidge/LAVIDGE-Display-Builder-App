#!/usr/bin/env python3
"""Display Ad Builder project file: pack and unpack.

  python3 project_file.py pack <job.json> <job folder> <out.zip>
      job.json is the app's job document (db_get jobs/<id>, saved as JSON). Writes a zip holding
      storyboard.json (the project: every choice the designer made, plus the adkit storyboard if the job
      folder has one), assets/ (captured Figma assets) and fonts/ (if the folder has them).
  python3 project_file.py unpack <project.zip | storyboard.json> <job folder>
      Restores the folder and prints the job fields to merge into a new job document.

The revision is copied as set; packing never changes it.
"""
import json, os, sys, zipfile, time

KEEP = ["wmj", "revision", "figmaUrl", "figma", "layoutFrames", "sizes", "separatePages", "scenePage", "keyFrames", "brief", "fb", "fbHistory",
        "assetFormats", "options", "layoutIssues", "round", "laidOut", "createdMs", "createdBy"]


def pack(job_json, folder, out):
    job = json.load(open(job_json))
    job = job.get("data", job)
    project = {k: job[k] for k in KEEP if k in job}
    project["layoutIssues"] = [i for i in project.get("layoutIssues", []) if i.get("status") in ("accepted", "fixed")]
    doc = {"kind": "lavidge-display-ad-project", "version": 1, "savedMs": int(time.time() * 1000), "project": project}
    sb = os.path.join(folder, "job", "storyboard.json")
    if os.path.exists(sb):
        doc["storyboard"] = json.load(open(sb))
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("storyboard.json", json.dumps(doc, indent=1))
        for sub in ("assets", "fonts"):
            d = os.path.join(folder, sub)
            if os.path.isdir(d):
                for fn in sorted(os.listdir(d)):
                    p = os.path.join(d, fn)
                    if os.path.isfile(p) and not fn.startswith("list-"):
                        z.write(p, f"{sub}/{fn}")
    print(json.dumps({"zip": out, "kb": round(os.path.getsize(out) / 1024)}))


def unpack(src, folder):
    os.makedirs(folder, exist_ok=True)
    if src.lower().endswith(".zip"):
        with zipfile.ZipFile(src) as z:
            for n in z.namelist():
                if n.startswith("/") or ".." in n:
                    continue
                z.extract(n, folder)
        doc = json.load(open(os.path.join(folder, "storyboard.json")))
    else:
        doc = json.load(open(src))
    if doc.get("kind") != "lavidge-display-ad-project":     # a bare adkit storyboard from before project files
        doc = {"project": {}, "storyboard": doc}
    if "storyboard" in doc:
        os.makedirs(os.path.join(folder, "job"), exist_ok=True)
        json.dump(doc["storyboard"], open(os.path.join(folder, "job", "storyboard.json"), "w"), indent=1)
    print(json.dumps(doc.get("project", {}), indent=1))


if __name__ == "__main__":
    if len(sys.argv) >= 5 and sys.argv[1] == "pack":
        pack(*sys.argv[2:5])
    elif len(sys.argv) >= 4 and sys.argv[1] == "unpack":
        unpack(*sys.argv[2:4])
    else:
        sys.exit(__doc__)
