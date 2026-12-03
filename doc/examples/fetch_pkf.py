#!/usr/bin/env python3
"""Fetch a chapter of a PKF collection's text - no API key needed.
No dependencies beyond the Python standard library.

se-regional-pwa publishes every PKF collection decoded, one Sofria file per
chapter, next to the .pkf file:

    https://cdn.bibel.wiki/pkf/<iso>/sofria/<BOOK>/<chapter>.sofria.json

The verse text comes out with tools/verse-text's extract_sofria, the same
reader as for every other Sofria source, so it's the same text in every client.

Usage:
    python3 fetch_pkf.py <iso> <BOOK> <chapter>
    python3 fetch_pkf.py aai MRK 1
"""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "tools" / "verse-text" / "python"))
from verse_text import extract_sofria  # noqa: E402

BASE = "https://cdn.bibel.wiki/pkf"
HEADERS = {"User-Agent": "bibles-examples/1.0"}  # Cloudflare 403s urllib's default UA


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req) as r:
        return r.read()


def main():
    if len(sys.argv) < 4:
        sys.exit("usage: fetch_pkf.py <iso> <BOOK> <chapter>")
    iso, book, chapter = sys.argv[1], sys.argv[2], sys.argv[3]

    entry = json.loads(fetch(f"{BASE}/manifest.json"))["languages"].get(iso)
    if not entry or not entry.get("collections"):
        print(f"No PKF collection for '{iso}'.")
        return

    url = f"{BASE}/{iso}/sofria/{book}/{chapter}.sofria.json"
    try:
        doc = json.loads(fetch(url))
    except urllib.error.HTTPError as e:
        sys.exit(f"{url}: {e.code} (the collection may not have this chapter)")
    for v in extract_sofria(doc):
        print(f"{v['verse']}. {v['text']}")
    print()
    print(f"Licence: {BASE}/{iso}/license-notice.html")


if __name__ == "__main__":
    main()
