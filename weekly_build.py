"""Generate a catalogue-only add-on. All inputs are public title references."""
from datetime import date, datetime, timedelta
import hashlib
import json
import os
from pathlib import Path
import re
import time
import unicodedata
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from care import BASE, PICKS, ART_SITES, check_image, read, require, validate_rows

HOME = Path("weekly")
LAYOUT = {"weekly-picks": "Pick Something For Me", "rewind-tv": "Saturday Morning TV"}
TVMAZE = "https://api.tvmaze.com/search/shows?q="
CINEMETA = "https://v3-cinemeta.strem.io/meta/movie/"
last_tv = 0.0


def friday(day):
    return day - timedelta(days=(day.weekday() - 4) % 7)


def canonical(value):
    text = unicodedata.normalize("NFKD", value.lower()).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]", "", text.replace("&", "and").removeprefix("the "))


def load_public(url):
    global last_tv
    for n in range(3):
        if url.startswith(TVMAZE):
            time.sleep(max(0.0, last_tv + 0.65 - time.monotonic()))
            last_tv = time.monotonic()
        try:
            req = Request(url, headers={"Accept": "application/json", "User-Agent": "WeeklyPicks/1.0"})
            with urlopen(req, timeout=9) as r:
                return json.loads(r.read(2_000_000))
        except HTTPError as error:
            if error.code not in (429, 502, 503, 504) or n == 2:
                raise
            time.sleep(5 if error.code == 429 else 1 + n)


def match(entry, kind):
    if kind == "movie":
        uid, title = entry.split(" ", 1)
        require(re.fullmatch(r"tt\d{7,9}", uid), "Bad film ID")
        item = load_public(CINEMETA + uid + ".json")["meta"]
        require(item["id"] == uid and item["type"] == "movie", "Different ID or media type")
        require(canonical(title) == canonical(item["name"]), "Title mismatch")
        year = str(item.get("year") or item.get("releaseInfo") or "")[:4]
        name, poster, source = item["name"], item["poster"], None
    else:
        title, year = entry.rsplit("|", 1)
        results = load_public(TVMAZE + quote(title))
        matches = [r["show"] for r in results if canonical(r["show"]["name"]) == canonical(title)
                   and str(r["show"].get("premiered") or "")[:4] == year
                   and (r["show"].get("externals") or {}).get("imdb") and r["show"].get("image")]
        require(len(matches) == 1, "No unambiguous match for title and year")
        item = matches[0]
        name, uid = item["name"], item["externals"]["imdb"]
        poster, source = item["image"]["original"], item["url"]
        require(re.fullmatch(r"https://www\.tvmaze\.com/shows/\d+/[a-z0-9-]+",source), "Unexpected source URL")
    require(re.fullmatch(r"tt\d{7,9}", uid) and re.fullmatch(r"\d{4}", year), "Missing ID or year")
    require(urlsplit(poster).netloc in ART_SITES and urlsplit(poster).scheme == "https"
            and not urlsplit(poster).query, "Unsupported poster host")
    require(name and len(name) <= 140 and "://" not in name, "Invalid title")
    return {"type": kind, "id": uid, "name": name, "poster": poster,
            "posterShape": "poster", "releaseInfo": year}, source


def candidates(spec, period):
    pool = spec["pool"][:]
    fixed = spec["id"] == "pick-animation"
    if fixed:
        yield pool.pop(0)
    span = spec["size"] - int(fixed)
    start = ((period - date(2026, 12, 11)).days // 7 * span) % len(pool)
    yield from pool[start:] + pool[:start]


def build_folder(spec, used, previous, period, credits):
    entries, deferred = [], []
    anchor = spec["id"] == "pick-animation"
    for entry in candidates(spec, period):
        if len(entries) == spec["size"]:
            break
        try:
            tile, source = match(entry, spec["type"])
            if tile["id"] in used:
                continue
            if tile["id"] in previous and not (anchor and entry == spec["pool"][0]):
                deferred.append((tile, source))
                continue
            error = check_image(tile["poster"])
            require(not error, error)
        except Exception as exc:
            print("Skipped", entry, str(exc)[:100], flush=True)
            continue
        used.add(tile["id"])
        entries.append(tile)
        if source:
            credits[source] = tile["name"]
    for tile, source in deferred:
        if len(entries) == spec["size"]:
            break
        if tile["id"] not in used and not check_image(tile["poster"]):
            entries.append(tile)
            used.add(tile["id"])
            if source:
                credits[source] = tile["name"]
    print(f"{spec['title']}: {len(entries)}/{spec['size']} verified", flush=True)
    return {"metas": entries}


def build_layout(specs):
    manifest = {"id": PICKS, "version": "1.0.0", "name": "Weekly Picks",
                "description": "Film and series picks refreshed on Fridays. Title data and artwork via Cinemeta and TVmaze (tvmaze.com).",
                "types": ["movie","series"], "resources": ["catalog"], "catalogs": [],
                "behaviorHints":{"configurable":False,"configurationRequired":False}}
    collections = {key:{"id":key,"title":title,"pinToTop":key=="weekly-picks",
                        "viewMode":"TABBED_GRID","showAllTab":False,
                        "focusGlowEnabled":False,"folders":[]} for key,title in LAYOUT.items()}
    for spec in specs:
        key, kind, title = spec["id"], spec["type"], spec["title"]
        require(re.fullmatch(r"pick-[a-z-]+", key) and kind in ("movie", "series"), "Invalid file key")
        manifest["catalogs"].append({"type":kind, "id":key, "name":title, "showInHome":False})
        ref = {"type":kind, "addonId":PICKS, "catalogId":key}
        src = {**ref, "genre":"", "title":title, "provider":"addon", "addonName":"Weekly Picks",
               "catalogName":title, "addonBaseUrl":BASE + "/weekly"}
        collections[spec["collection"]]["folders"].append({
            "id":"weekly-" + key, "title":title, "hideTitle":False, "tileShape":"LANDSCAPE",
            "coverImageUrl":BASE + "/art/" + key + ".png", "focusGifEnabled":False,
            "sources":[src], "catalogSources":[ref]})
    return manifest, list(collections.values())


def save_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def publish():
    today = datetime.now(ZoneInfo("Australia/Hobart")).date()
    period = friday(today)
    specs = read("picks.json")
    signature = hashlib.sha256(Path("picks.json").read_bytes()).hexdigest()
    state = {"friday":period.isoformat(), "selection":signature}
    stamp = HOME / "week.json"
    rehearsal = stamp.exists() and read(stamp) == state
    if rehearsal:
        if today.weekday() != 3 and os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch":
            print("The current week is already published.")
            return
        period += timedelta(days=7)
        print("Testing the next Friday without changing any files:", period, flush=True)
    previous = {m["id"] for p in HOME.glob("catalog/*/*.json") for m in read(p)["metas"]}
    manifest, collections = build_layout(specs)
    used, credits, rows = set(), {}, {}
    for spec in specs:
        rows[spec["id"]] = build_folder(spec, used, previous, period, credits)
    gaps = [s["title"] for s in specs if len(rows[s["id"]]["metas"]) != s["size"]]
    require(not gaps, "Incomplete selections. Keeping the previous version. " + ", ".join(gaps))
    validate_rows(manifest, collections, rows, live=False)
    if rehearsal:
        print(f"Next week verified. {len(used - previous)} different titles. No files published.")
        return
    save_json(HOME / "manifest.json", manifest)
    save_json(HOME / "Collections.json", collections)
    for spec in specs:
        save_json(HOME / "catalog" / spec["type"] / (spec["id"] + ".json"), rows[spec["id"]])
    heading = ("# Weekly Picks\n\nFilms use [Cinemeta](https://v3-cinemeta.strem.io/manifest.json) metadata. "
               "Series data adapted from [TVmaze](https://www.tvmaze.com/api) under "
               "[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). "
               "Artwork belongs to the respective rights holders.\n\n")
    (HOME / "README.md").write_text(heading + "".join(f"* [{credits[u]}]({u})\n"
                                   for u in sorted(credits,key=credits.get)), encoding="utf8")
    save_json(stamp, state)


if __name__ == "__main__":
    publish()
