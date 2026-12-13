"""Check the two public metadata catalogues. No account or playback requests."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import json
import re
import sys
import time

BASE = "https://raw.githubusercontent.com/cjv-design/nuvio-live-guide/main"
LIVE = "tv.au.livefavourites.catalog"
PICKS = "tv.au.weeklypicks.catalog"
ART_SITES = {"static.tvmaze.com", "wsrv.nl", "images.metahub.space", "image.tmdb.org",
             "m.media-amazon.com", "images-na.ssl-images-amazon.com"}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def check_image(url):
    host = urlsplit(url)
    require(host.scheme == "https" and host.netloc in ART_SITES, "Unexpected artwork provider")
    for attempt in range(3):
        try:
            request = Request(url, headers={"Accept": "image/jpeg,image/png,image/webp,*/*",
                                            "User-Agent": "Nuvio-catalogue-check/1.0"})
            with urlopen(request, timeout=12) as response:
                raw = response.read(20_000_001)
                require(response.status == 200 and 900 < len(raw) <= 20_000_000,
                        "Image size or response code")
                require((raw.startswith(b"\xff\xd8\xff") and b"\xff\xd9" in raw[-256:]) or
                        (raw.startswith(b"\x89PNG\r\n\x1a\n") and b"IEND" in raw[-32:]) or
                        (raw.startswith(b"RIFF") and raw[8:12] == b"WEBP"), "Invalid image data")
            return ""
        except Exception as ex:
            if attempt == 2:
                return str(ex)[:100]
            time.sleep(2 + 4 * attempt)


def audit_images(links):
    by_url = defaultdict(list)
    for name, link in links:
        by_url[link].append(name)
    failures = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for url, error in zip(by_url, pool.map(check_image, by_url)):
            if error:
                failures.append(f"{', '.join(by_url[url])} ({urlsplit(url).hostname}) {error}")
    print(f"Tested {len(by_url)} images for {len(links)} tiles. Failures: {len(failures)}")
    for issue in failures:
        print("Image check failed for", issue)
    require(not failures, "Artwork failed three checks. See the names above.")


def validate_rows(manifest, collections, rows, live=True):
    expected = read("live-index.json") if live else None
    prefix = BASE if live else BASE + "/weekly"
    addon = LIVE if live else PICKS
    require(manifest["id"] == addon and manifest["resources"] == ["catalog"], "Wrong manifest")
    cats = {c["id"]: c for c in manifest["catalogs"]}
    require(cats and len(cats) == len(manifest["catalogs"]), "Missing or duplicate catalogues")
    require(set(cats) == set(rows), "Missing or extra catalogue files")
    if live:
        require(set(cats) == set(expected), "Unexpected live categories")
    seen, used, images = set(), set(), []
    for collection in collections:
        require(collection["folders"], "Empty collection")
        for folder in collection["folders"]:
            cover = folder["coverImageUrl"]
            require(cover.startswith(BASE + "/art/"), "Missing local cover")
            path = Path("art") / cover.rsplit("/", 1)[1]
            require(path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n") and path.stat().st_size > 2000,
                    f"Bad cover {path}")
            require(folder["sources"], "No source for " + folder["title"])
            for source in folder["sources"]:
                key = source["catalogId"]
                require(key in cats and key not in used and source["type"] == cats[key]["type"]
                        and source["addonBaseUrl"] == prefix and source["addonId"] == addon,
                        "Unmatched or duplicate folder " + key)
                used.add(key)
    require(used == set(rows), "Missing folder")
    for key, row in rows.items():
        cat = cats[key]
        require(row["metas"], "Empty list " + key)
        ids = []
        for tile in row["metas"]:
            title, uid, kind = tile["name"], tile["id"], tile["type"]
            require(title.strip() and uid and kind == cat["type"], "Invalid name, ID or type in " + key)
            require(uid not in seen, "Duplicate ID " + uid)
            require(set(tile) <= {"id","name","type","poster","posterShape","genres","releaseInfo","year"},
                    "Unexpected metadata in " + key)
            require(kind == "tv" if live else kind in ("movie", "series") and re.fullmatch(r"tt\d{7,9}", uid),
                    "Unexpected content type or ID")
            require(urlsplit(tile["poster"]).netloc in ART_SITES, "Invalid artwork in " + key)
            seen.add(uid)
            ids.append(uid)
            images.append((title, tile["poster"]))
        if live:
            require(sorted(ids) == sorted(expected[key]), "Missing or changed channel in " + key)
    print(f"{manifest['name']}: {len(rows)} lists, {len(seen)} unique IDs, all cover files and folders present")
    return images


def inspect_catalog(root, live):
    manifest = read(root / "manifest.json")
    cats = manifest["catalogs"]
    rows = {c["id"]: read(root / "catalog" / c["type"] / (c["id"] + ".json")) for c in cats}
    collections = read(root / ("Live_Favourites.json" if live else "Collections.json"))
    if not live:
        require([c["id"] for c in cats] == [s["id"] for s in read("picks.json")], "Incomplete weekly manifest")
        for spec in read("picks.json"):
            require(len(rows[spec["id"]]["metas"]) == spec["size"], "Incomplete " + spec["title"])
    return validate_rows(manifest, collections, rows, live)


if __name__ == "__main__":
    flags = set(sys.argv[1:])
    items = inspect_catalog(Path("."), True)
    if Path("weekly").exists():
        items += inspect_catalog(Path("weekly"), False)
    if "--offline" not in flags:
        audit_images(items)
