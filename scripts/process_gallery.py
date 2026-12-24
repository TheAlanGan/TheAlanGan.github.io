"""Turn original iPhone photos and Live Photos into web copies for the gallery page.

    python scripts/process_gallery.py "C:/path/to/photos"           process new photos, then check
    python scripts/process_gallery.py "C:/path/to/photos" --check   only check what is there

Needs ffmpeg/ffprobe on PATH and `pip install pillow pillow-heif`.

The originals are only read, never changed. For each photo this writes to images/gallery/:
    NN.jpg      full photo, 1600 px longest side
    NN-th.jpg   thumbnail in the same shape, at most 800 x 600
    NN.mp4      the clip, with its sound, if it is a Live Photo (paired by Apple's Live Photo ID)
A longer video gets the same three files, with one of its frames as the photo.

scripts/gallery-map.json remembers which original became which number. It holds file names and
dates, so git ignores it: keep it on your computer. Files already in it keep their number, and
new ones get the next numbers in date order. You can edit these fields in it and run again:
    "date": "2019-10-20 21:59:00"   for photos that carry no date (set it before the first run)
    "poster": 5      for longer videos: which second to use as the photo (to use a frame of a
                     Live Photo, list its clip instead of the still and set this)
    "rotate": 90     for sideways screenshots: turn clockwise by this many degrees
    "skip": true     leave it out
"""
import io
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageCms, ImageOps
from pillow_heif import register_heif_opener

register_heif_opener()

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "images" / "gallery"
MAP = Path(__file__).resolve().parent / "gallery-map.json"
STILLS, CLIPS = {".heic", ".jpg", ".jpeg", ".png"}, {".mov", ".mp4"}
LIVE_ID = "com.apple.quicktime.content.identifier"
THUMB = [800, 600]
WORKERS = 4


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format",
                        "-show_streams", str(path)], capture_output=True, check=True)
    return json.loads(r.stdout.decode("utf-8"))


def date_of(path):
    """Capture time as text, or "" if the photo has none."""
    with Image.open(path) as im:
        exif = im.getexif()
        d = exif.get_ifd(0x8769).get(0x9003) or exif.get(0x0132) or ""
    return re.sub(r"^(\d{4}):(\d\d):(\d\d)", r"\1-\2-\3", str(d).strip("\0 "))


def recipe(item):
    """The settings a photo was made with. If they change, it is made again."""
    return [item["poster"], THUMB, item.get("rotate", 0)]


def save_photo(src, item):
    n = item["n"]
    if item["poster"] is not None:  # take one frame of the video
        video = next(s for s in probe(src)["streams"] if s["codec_type"] == "video")
        wide = video.get("color_primaries") == "smpte432"  # Display P3: convert to normal color
        vf = ["-vf", "zscale=p=bt709:t=bt709:m=gbr:r=pc,format=gbrp"] if wide else []
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(item["poster"]), "-i", str(src),
                            "-frames:v", "1", *vf, "-c:v", "png", "-f", "image2pipe", "-"],
                           capture_output=True, check=True)
        src = io.BytesIO(r.stdout)
    with Image.open(src) as im:
        icc = im.info.get("icc_profile")
        im = ImageOps.exif_transpose(im).convert("RGB")
    if item.get("rotate"):
        im = im.rotate(-item["rotate"], expand=True)
    if icc and b"mmod" in icc:  # made for one particular screen and names it: use sRGB instead
        im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                                       ImageCms.createProfile("sRGB"))
        icc = None

    def save(image, name, quality):
        # Rebuild from pixels only, so no EXIF, GPS or XMP can come along.
        clean = Image.frombytes("RGB", image.size, image.tobytes())
        clean.save(OUT / name, "JPEG", quality=quality, progressive=True, optimize=True,
                   icc_profile=icc)

    full = im.copy()
    full.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    save(full, f"{n}.jpg", 82)

    im.thumbnail(THUMB, Image.Resampling.LANCZOS)
    save(im, f"{n}-th.jpg", 80)
    item["made"] = recipe(item)


def ratio(n):
    with Image.open(OUT / f"{n}.jpg") as im:
        return round(im.width / im.height, 4)


def save_clip(src, item):
    streams = probe(src)["streams"]
    video = next(s for s in streams if s["codec_type"] == "video")
    tracks = sum(s["codec_type"] == "audio" for s in streams)
    audio = ["-map", "0:a:0?"]
    if tracks > 1:  # FaceTime Live Photos can hold two sound tracks that play together: mix them
        audio = ["-filter_complex", "".join(f"[0:a:{i}]" for i in range(tracks)) +
                 f"amix=inputs={tracks}:duration=longest:normalize=0[a]", "-map", "[a]"]
    vf = ("scale='if(gt(iw,ih),1280,-2)':'if(gt(iw,ih),-2,1280)':out_range=tv,"
          "fps=30,format=yuv420p")
    if video.get("color_transfer") in ("arib-std-b67", "smpte2084"):  # HDR to normal range
        vf = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,"
              "zscale=t=bt709:m=bt709:r=tv," + vf)
    out = OUT / f"{item['n']}.mp4"
    part = out.with_suffix(".part.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-threads", "2", "-i", str(src), "-map", "0:v:0",
                    *audio, "-vf", vf, "-c:v", "libx264", "-crf", "25", "-preset", "medium", "-threads", "2",
                    "-c:a", "aac", "-b:a", "96k", "-map_metadata", "-1", "-map_chapters", "-1", "-movflags", "+faststart",
                    str(part)], check=True)
    part.replace(out)


def has_sound(info):
    return any(s["codec_type"] == "audio" for s in info["streams"])


def check(sound):
    """List every problem found in the finished files. sound: {"NN.mp4": should it have sound}"""
    problems = []
    private = re.compile(rb"iPhone|iPad|http://ns\.adobe\.com/xap|com\.apple\.|"
                         rb"[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}|"
                         rb"(?:19|20)\d\d[:-][01]\d[:-][0-3]\d")
    for p in sorted(OUT.glob("*.jpg")):
        data, i = p.read_bytes(), 2
        while data[i + 1] != 0xDA:  # walk the header blocks up to the image data
            marker, size = data[i + 1], int.from_bytes(data[i + 2:i + 4], "big")
            body = data[i + 4:i + 2 + size]
            is_icc = marker == 0xE2 and body.startswith(b"ICC_PROFILE\0")
            if (0xE1 <= marker <= 0xEF and not is_icc) or marker == 0xFE:
                problems.append(f"{p.name}: metadata block {marker:#x}")
            if private.search(body) or b"GPS" in body or b"mmod" in body:
                problems.append(f"{p.name}: private text in the header")
            i += 2 + size
        with Image.open(io.BytesIO(data)) as im:
            im.load()
            if max(im.size) > 1600:
                problems.append(f"{p.name}: size {im.size}")
            if p.stem.endswith("-th") and (im.width > THUMB[0] or im.height > THUMB[1] or
                                           abs(im.width / im.height / ratio(p.stem[:-3]) - 1) > 0.01):
                problems.append(f"{p.name}: size {im.size} does not fit the photo")
    allowed = {"major_brand", "minor_version", "compatible_brands", "encoder", "handler_name",
               "vendor_id", "language"}
    clips = sorted(OUT.glob("*.mp4"))
    with ThreadPoolExecutor(WORKERS) as ex:
        for p, j in zip(clips, ex.map(probe, clips)):
            if [s["codec_type"] for s in j["streams"]] not in (["video"], ["video", "audio"]):
                problems.append(f"{p.name}: unexpected tracks")
            if p.name in sound and has_sound(j) != sound[p.name]:
                problems.append(f"{p.name}: sound does not match the original")
            tags = set(j["format"].get("tags", {})).union(*(s.get("tags", {}) for s in j["streams"]))
            if tags - allowed:
                problems.append(f"{p.name}: tags {tags - allowed}")
            data = p.read_bytes()
            # "GPS" is short enough to turn up by chance in the video data, so only the header counts
            if private.search(data) or b"GPS" in data[:data.index(b"mdat")]:
                problems.append(f"{p.name}: private text")
    return problems


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        sys.exit(__doc__)
    src = Path(args[0])
    if not src.is_dir() or REPO == src.resolve() or REPO in src.resolve().parents:
        sys.exit("Give the folder with the originals. It must be outside this repository.")

    items = json.loads(MAP.read_text("utf-8")) if MAP.exists() else {}
    files = sorted(p for p in src.iterdir() if p.is_file())
    clips = [p for p in files if p.suffix.lower() in CLIPS]
    with ThreadPoolExecutor(WORKERS) as ex:
        info = dict(zip([p.name for p in clips], ex.map(probe, clips)))

    if "--check" not in sys.argv:
        OUT.mkdir(parents=True, exist_ok=True)
        ids = {}
        for name, j in info.items():
            tags = j["format"].get("tags", {})
            if LIVE_ID in tags:
                ids[tags[LIVE_ID].encode()] = name
            elif name not in items:  # a longer video
                date = tags.get("com.apple.quicktime.creationdate") or tags.get("creation_time", "")
                items[name] = {"n": None, "date": date[:19].replace("T", " "), "clip": name,
                               "skip": False, "poster": round(float(j["format"]["duration"]) * 0.35, 1)}
        for p in files:
            if p.suffix.lower() not in STILLS or p.name in items:
                continue
            data = p.read_bytes()
            clip = next((name for live_id, name in ids.items() if live_id in data), None)
            items[p.name] = {"n": None, "date": date_of(p), "clip": clip,
                             "skip": False, "poster": None}
        used = [int(i["n"]) for i in items.values() if i["n"]]
        todo = [(k, i) for k, i in items.items() if not i["n"] and not i["skip"]]
        for n, (_, i) in enumerate(sorted(todo, key=lambda t: (t[1]["date"] or "9999", t[0])),
                                   max(used, default=0) + 1):
            i["n"] = f"{n:02}"
        MAP.write_text(json.dumps(items, indent=1), "utf-8")

        active = {k: i for k, i in items.items() if not i["skip"] and (src / k).exists()}
        with ThreadPoolExecutor(WORKERS) as ex:
            jobs = [ex.submit(save_photo, src / k, i) for k, i in active.items()
                    if i.get("made") != recipe(i)
                    or not (OUT / f"{i['n']}-th.jpg").exists()]
            jobs += [ex.submit(save_clip, src / i["clip"], i) for i in active.values()
                     if i["clip"] and not (OUT / f"{i['n']}.mp4").exists()]
            for j in jobs:
                j.result()
        MAP.write_text(json.dumps(items, indent=1), "utf-8")

        page = REPO / "_pages" / "gallery.md"
        text = page.read_text("utf-8") if page.exists() else ""
        missing = [i for i in active.values() if f"gallery/{i['n']}.jpg" not in text]
        if missing:
            print("Entries to add to _pages/gallery.md:")
        for i in sorted(missing, key=lambda i: int(i["n"])):
            print(f"  - url: gallery/{i['n']}.jpg\n    image_path: gallery/{i['n']}-th.jpg")
            print(f"    ratio: {ratio(i['n'])}")
            if i["clip"]:
                print(f"    {'live' if i['poster'] is None else 'video'}: gallery/{i['n']}.mp4")
            print('    alt: "TODO: describe the photo"')

    done = [p for p in OUT.iterdir() if p.is_file()]
    total = sum(p.stat().st_size for p in done) / 1e6
    print(f"{len(done)} files, {total:.1f} MB" + ("  WARNING: over 200 MB" if total > 200 else ""))
    sound = {f"{i['n']}.mp4": has_sound(info[i["clip"]]) for i in items.values()
             if i["clip"] in info and i["n"]}
    problems = check(sound)
    page = (REPO / "_pages" / "gallery.md").read_text("utf-8")
    for entry in page.split("- url: gallery/")[1:]:
        n, r = entry.split(".jpg")[0], re.search(r"^    ratio: ([\d.]+)$", entry, re.M)
        if not r or abs(float(r[1]) / ratio(n) - 1) > 0.01:
            problems.append(f"gallery.md: entry {n} needs ratio: {ratio(n)}")
    print("\n".join(problems) if problems else "Check passed: no metadata, sound kept, sizes correct.")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
