#!/usr/bin/env python3
"""Fetch eBible's copyright page (https://ebible.org/<id>/copyright.htm) for every helloAO
translation whose licence link is an eBible details page, into
internal-data/api-cache/ebible/copyright/<id>.htm (the cache generate_ebible_chapters.py also
uses). generate_catalog_books.py reads them for helloAO's `license.spdx` (licence_spdx.py).

helloAO states only a link per translation; eBible's page states the licence (2026-12-03,
asked by studio-bibel-wiki: helloAO copies of ND texts couldn't be told apart).

Resumable: pages already cached are kept (--force re-fetches them).

Usage: python3 fetch_ebible_copyright.py [--force]
"""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from paths import API_CACHE  # noqa: E402

CACHE = API_CACHE / "ebible" / "copyright"
HELLOAO_TRANSLATIONS = API_CACHE / "helloao" / "available_translations.json"
EBIBLE_ID = re.compile(r"ebible\.org/Scriptures/details\.php\?id=([A-Za-z0-9_-]+)")


def ebible_id(license_url: str | None) -> str | None:
    m = EBIBLE_ID.search(license_url or "")
    return m.group(1) if m else None


def get(tid: str) -> str:
    for attempt in range(3):
        try:
            r = requests.get(f"https://ebible.org/{tid}/copyright.htm", timeout=30,
                             headers={"User-Agent": "bcv-commons-bibles catalog"})
            if r.status_code == 200:
                (CACHE / f"{tid}.htm").write_bytes(r.content)
                return "ok"
            if r.status_code == 404:
                return "404"
        except requests.RequestException:
            pass
        time.sleep(2 * (attempt + 1))
    return "failed"


def main() -> None:
    force = "--force" in sys.argv[1:]
    translations = json.loads(HELLOAO_TRANSLATIONS.read_text(encoding="utf-8"))["translations"]
    ids = sorted({i for t in translations if (i := ebible_id(t.get("licenseUrl")))})
    CACHE.mkdir(parents=True, exist_ok=True)
    todo = [i for i in ids if force or not (CACHE / f"{i}.htm").exists()]
    print(f"[ebible-copyright] {len(ids)} eBible ids from helloAO, {len(todo)} to fetch")
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(get, todo))
    print(f"[ebible-copyright] {results.count('ok')} fetched, {results.count('404')} without a page, "
          f"{results.count('failed')} failed -> {CACHE}")


if __name__ == "__main__":
    main()
