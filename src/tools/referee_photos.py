"""Find free-licence photos of the map's referees on Wikimedia Commons and make small round-ready thumbnails.

Run from the repo root (needs internet; Wikimedia rate-limits shared cloud IPs, so run it in the Codespace):
    python src/tools/referee_photos.py

What it does, per referee in data/reference/geo/referee_origins.csv:
  1. Looks for a Commons category "<Full Name> (referee)", then "<Full Name>".
  2. Takes the first photo in it whose licence is CC0, public domain, CC BY or CC BY-SA.
     A plain-name category (no "(referee)") is only used if the file name mentions football or refereeing,
     to avoid photos of someone else with the same name.
  3. Saves a 240x240 JPEG (square crop from the top-centre, where faces usually are) to dashboard/src/photos/.
  4. Writes the credit for every photo to data/reference/geo/referee_photos.csv and regenerates
     dashboard/src/components/photos.js (Observable needs a literal FileAttachment per file).

Every photo still needs a human check (right person, face visible); bad picks go in the overrides file.

Overrides: data/reference/geo/referee_photo_overrides.csv (referee,file,crop_top) lets us force a specific
Commons file or move the crop down (crop_top = fraction of the height to skip, e.g. 0.1). Use file "none" to skip.
"""
import csv, io, json, re, time, urllib.parse, urllib.request
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
ORIGINS = ROOT / "data/reference/geo/referee_origins.csv"
OVERRIDES = ROOT / "data/reference/geo/referee_photo_overrides.csv"
CREDITS = ROOT / "data/reference/geo/referee_photos.csv"
PHOTO_DIR = ROOT / "dashboard/src/photos"
PHOTOS_JS = ROOT / "dashboard/src/components/photos.js"
API = "https://commons.wikimedia.org/w/api.php"
FORCE = "--force" in __import__("sys").argv  # re-download photos that are already checked
UA = {"User-Agent": "referee-photo-lookup/1.0 (small research script)"}
OK_LICENCE = re.compile(r"^(CC0|Public domain|PD|CC BY(-SA)? \d)", re.I)
FOOTBALL = re.compile(r"referee|football|soccer|match|premier|fa cup|league|v\.? |vs", re.I)


def get(url, binary=False):
    for attempt in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                data = r.read()
            time.sleep(1.5)
            return data if binary else json.loads(data)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = 30 * (attempt + 1)
                print(f"  rate-limited, waiting {wait}s")
                time.sleep(wait)
                continue
            raise
    raise RuntimeError("Wikimedia kept rate-limiting; try again later")


def api(**params):
    params["format"] = "json"
    return get(API + "?" + urllib.parse.urlencode(params))


def category_files(cat):
    d = api(action="query", list="categorymembers", cmtitle=cat, cmtype="file", cmlimit=100)
    return [m["title"] for m in d.get("query", {}).get("categorymembers", [])
            if m["title"].lower().endswith((".jpg", ".jpeg", ".png"))]


def file_info(title):
    d = api(action="query", titles=title, prop="imageinfo", iiprop="url|extmetadata", iiurlwidth=480,
            iiextmetadatafilter="ImageDescription|Artist|LicenseShortName|LicenseUrl")
    page = next(iter(d["query"]["pages"].values()))
    if "imageinfo" not in page:
        return None
    ii = page["imageinfo"][0]
    meta = ii.get("extmetadata", {})
    strip = lambda s: re.sub(r"<[^>]+>", "", s or "").strip()
    return {"file": title, "thumb": ii.get("thumburl") or ii["url"], "page": ii["descriptionurl"],
            "licence": strip(meta.get("LicenseShortName", {}).get("value")),
            "licence_url": meta.get("LicenseUrl", {}).get("value", ""),
            "description": strip(meta.get("ImageDescription", {}).get("value")),
            "author": clean_author(strip(meta.get("Artist", {}).get("value")))}


def clean_author(a):
    """First line of the Commons 'Artist' field, without talk-page links and timestamps."""
    a = (a or "").splitlines()[0] if a else ""
    a = re.sub(r"\s*\(talk\).*$", "", a).strip()
    return a or "Unknown"


def square(img_bytes, crop_top):
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    w, h = im.size
    side = min(w, h)
    left = (w - side) // 2
    top = min(int(h * crop_top), h - side) if h > w else 0
    return im.crop((left, top, left + side, top + side)).resize((240, 240), Image.LANCZOS)


def main():
    refs = list(csv.DictReader(ORIGINS.open()))
    overrides = {r["referee"]: r for r in csv.DictReader(OVERRIDES.open())} if OVERRIDES.exists() else {}
    PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    previous = list(csv.DictReader(CREDITS.open())) if CREDITS.exists() else []
    credits = []
    for r in refs:
        name, code = r["full_name"], r["referee"]
        slug = re.sub(r"[^a-z]+", "_", name.lower()).strip("_")
        ov = overrides.get(code, {})
        if ov.get("file") and (PHOTO_DIR / f"{slug}.jpg").exists() and not FORCE:
            old = next((c for c in previous if c["referee"] == code), None)
            if old:
                credits.append(old)
                print(f"{name}: keeping checked photo")
                continue
        if ov.get("file") == "none":
            print(f"{name}: skipped by override")
            continue
        candidates = []
        if ov.get("file"):
            candidates = [("override", ov["file"])]
        else:
            for cat, need_football in [(f"Category:{name} (referee)", False), (f"Category:{name}", True)]:
                files = category_files(cat)
                candidates += [(cat, f) for f in files if not need_football or FOOTBALL.search(f)]
                if candidates:
                    break
        # Try close-ups first: files that are cropped and/or name the referee
        surname = name.split()[-1].lower()
        candidates.sort(key=lambda c: ("crop" not in c[1].lower(), surname not in c[1].lower()))
        chosen = None
        for source, f in candidates[:12]:
            info = file_info(f)
            # Only accept a photo that names the referee (file name or description), so we never show the wrong person
            named = surname in f.lower() or surname in info["description"].lower() if info else False
            if info and OK_LICENCE.search(info["licence"]) and (named or source == "override"):
                chosen = info
                break
        if not chosen:
            print(f"{name}: no free-licence photo found")
            continue
        crop_top = float(ov.get("crop_top") or 0.05)
        square(get(chosen["thumb"], binary=True), crop_top).save(PHOTO_DIR / f"{slug}.jpg", quality=85)
        credits.append({"referee": code, "full_name": name, "photo": f"{slug}.jpg", **{k: chosen[k] for k in
                        ["file", "author", "licence", "licence_url", "page"]}})
        print(f"{name}: {chosen['file']} ({chosen['licence']}, {chosen['author']})")

    with CREDITS.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["referee", "full_name", "photo", "file", "author", "licence", "licence_url", "page"])
        w.writeheader()
        w.writerows(credits)
    lines = ["// Referee photos (free-licence, from Wikimedia Commons). Generated by src/tools/referee_photos.py; do not edit.",
             'import {FileAttachment} from "observablehq:stdlib";', "export const PHOTOS = {"]
    for c in credits:
        credit = f"{c['author']}, {c['licence']}, via Wikimedia Commons".replace('"', "'")
        lines.append(f'  {json.dumps(c["referee"])}: {{src: await FileAttachment("../photos/{c["photo"]}").url(), credit: {json.dumps(credit)}}},')
    lines.append("};")
    PHOTOS_JS.write_text("\n".join(lines) + "\n")
    print(f"\n{len(credits)} of {len(refs)} referees have a photo. Credits: {CREDITS.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
