"""A timestamped XMLTV coverage trial. No changes to any television catalogue."""
from datetime import datetime
import os
import json
import re
from urllib.request import urlopen
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

REGION = ZoneInfo("Australia/Hobart")
GUIDE = "https://raw.githubusercontent.com/matthuisman/i.mjh.nz/master/au/Hobart/epg.xml"


def parse_time(value):
    return datetime.strptime(value.strip(), "%Y%m%d%H%M%S %z").astimezone(REGION)


def trial():
    now = datetime.now(REGION)
    print("Schedule sample at", now.isoformat(timespec="minutes"))
    stations = {}
    with open("manifest.json", encoding="utf8") as file:
        cats = json.load(file)["catalogs"]
    for cat in cats:
        with open("catalog/tv/" + cat["id"] + ".json", encoding="utf8") as file:
            for item in json.load(file)["metas"]:
                if item["id"].startswith("autv-mjh-"):
                    stations[item["id"].removeprefix("autv-")] = item["name"]
    table = {key: [] for key in stations}
    with urlopen(GUIDE, timeout=45) as stream:
        for _, item in ET.iterparse(stream):
            if item.tag != "programme":
                continue
            cid = item.get("channel")
            if cid in stations:
                try:
                    start, stop = map(parse_time, (item.get("start", ""), item.get("stop", "")))
                    title = re.sub(r"[^a-zA-Z0-9 .,!?():&'/-]", "", item.findtext("title", ""))[:95]
                    if title and "unknown" not in title.lower() and stop > now:
                        table[cid].append((start, stop, title))
                except ValueError:
                    pass
            item.clear()
    rows = []
    for cid, name in stations.items():
        slots = table[cid]
        slots.sort()
        if not slots or slots[0][0] > now:
            continue
        start, stop, title = slots[0]
        following = next((s for s in slots[1:] if s[0] == stop), None)
        if following:
            rows.append(f"| {name} | {start:%H:%M} {title} | {stop:%H:%M} {following[2]} |")
            print("Matched guide station", name)
    print("Verified adjacent slots for", len(rows), "channels")
    with open(os.getenv("GITHUB_STEP_SUMMARY", os.devnull), "a", encoding="utf8") as out:
        print(f"### Programme guide sample, {now:%a %d %b %Y at %H:%M %Z}\n", file=out)
        if rows:
            print("| Channel | On at sample time | Following |\n| --- | --- | --- |", file=out)
            print("\n".join(rows), file=out)
        else:
            print("No verified pairs of consecutive programmes in the sample.", file=out)
        print("\n[Regional listings](https://github.com/matthuisman/i.mjh.nz/tree/master/au/Hobart) via Matt Huisman, XMLTV.net and NZXMLTV.com. Times are local. Run Catalogue care again for a fresh sample.", file=out)


if __name__ == "__main__":
    try:
        trial()
    except Exception as error:
        print("Schedule sample unavailable.", str(error)[:120])
