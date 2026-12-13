"""A timestamped XMLTV coverage trial. No changes to any television catalogue."""
from datetime import datetime
import os
import re
from urllib.request import urlopen
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

REGION = ZoneInfo("Australia/Hobart")
GUIDE = "https://xmltv.net/xml_files/TAS_Regional.xml"
NAMES = {"abcentertains": "ABC Entertains", "abckids": "ABC Kids",
         "abckidsabcfamily": "ABC Kids / ABC Family", "abcnews": "ABC NEWS"}


def parse_time(value):
    return datetime.strptime(value.strip(), "%Y%m%d%H%M%S %z").astimezone(REGION)


def trial():
    now = datetime.now(REGION)
    print("Schedule sample at", now.isoformat(timespec="minutes"))
    with urlopen(GUIDE, timeout=25) as f:
        xml = f.read(18_000_000)
    guide = ET.fromstring(xml)
    stations = {}
    for ch in guide.findall("channel"):
        name = ch.findtext("display-name", "")
        slug = re.sub(r"[^a-z0-9]", "", name.lower())
        if slug.startswith("abc"):
            print("ABC listing", name[:45])
        if slug in NAMES:
            stations.setdefault(NAMES[slug], ch.get("id"))
    rows = []
    for name, cid in sorted(stations.items()):
        slots = []
        for item in guide.findall("programme"):
            if item.get("channel") != cid:
                continue
            try:
                start, stop = map(parse_time, (item.get("start", ""), item.get("stop", "")))
            except ValueError:
                continue
            title = re.sub(r"[^a-zA-Z0-9 .,!?():&'/-]", "", item.findtext("title", ""))[:95]
            if title and "unknown" not in title.lower() and stop > now:
                slots.append((start, stop, title))
        slots.sort()
        if not slots or slots[0][0] > now:
            continue
        start, stop, title = slots[0]
        following = next((s for s in slots[1:] if s[0] == stop), None)
        if following:
            rows.append(f"| {name} | {start:%H:%M} {title} | {stop:%H:%M} {following[2]} |")
    print("Verified adjacent slots for", len(rows), "channels")
    with open(os.getenv("GITHUB_STEP_SUMMARY", os.devnull), "a", encoding="utf8") as out:
        print(f"### Programme guide sample, {now:%a %d %b %Y at %H:%M %Z}\n", file=out)
        if rows:
            print("| Channel | On at sample time | Following |\n| --- | --- | --- |", file=out)
            print("\n".join(rows), file=out)
        else:
            print("No verified pairs of consecutive programmes in the sample.", file=out)
        print("\n[Regional listings from XMLTV.net](https://www.xmltv.net/). Times are local. This snapshot does not update on screen.", file=out)


if __name__ == "__main__":
    try:
        trial()
    except Exception as error:
        print("Schedule sample unavailable.", str(error)[:120])
