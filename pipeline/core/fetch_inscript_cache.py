#!/usr/bin/env python3
"""Fetch the Digital Bible Society's inScript text index into internal-data/api-cache/inscript/:
texts.json (every edition) and info/<ID>.json per edition (books, chapters, names).

inScript is DBS's Bible reader (inscript.org). Its content folder,
https://inscript.bible.cloud/content/texts/, serves one HTML file per chapter
(<ID>/<code><chapter>.html, verses as <span class="v" data-id="JN1_1">), with no key and
`Access-Control-Allow-Origin: *`. dbs.org itself answers 403 to anything but a browser; this
folder doesn't. Clients read the chapters there directly: we list the editions (`s:` in the
catalog) and never republish their text.

Book codes: most editions use inScript's own two-letter codes (GN, C1, H1, JH = Jonah, NM =
Nahum, R1 = 1 Chronicles; checked against the English editions' book names 2026-11-23); 39 use
lower-case USFM codes (mat, 1co). INSCRIPT_BOOKS maps both to USFM. Front matter, glossaries
and other non-book divisions (FRT, GLO, INT, BAK, XXA...) have no USFM book and are left out.

Resumable: info files already cached are kept (--force re-fetches them).

Usage: python3 fetch_inscript_cache.py [--force]
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from paths import API_CACHE  # noqa: E402

BASE = "https://inscript.bible.cloud/content/texts"
CACHE = API_CACHE / "inscript"
INFO_DIR = CACHE / "info"

INSCRIPT_BOOKS = {
    "GN": "GEN", "EX": "EXO", "LV": "LEV", "NU": "NUM", "DT": "DEU", "JS": "JOS", "JG": "JDG", "RT": "RUT",
    "S1": "1SA", "S2": "2SA", "K1": "1KI", "K2": "2KI", "R1": "1CH", "R2": "2CH", "ER": "EZR", "NH": "NEH",
    "ET": "EST", "JB": "JOB", "PS": "PSA", "PR": "PRO", "EC": "ECC", "SS": "SNG", "IS": "ISA", "JR": "JER",
    "LM": "LAM", "EK": "EZK", "DN": "DAN", "HS": "HOS", "JL": "JOL", "AM": "AMO", "OB": "OBA", "JH": "JON",
    "MC": "MIC", "NM": "NAM", "HK": "HAB", "ZP": "ZEP", "HG": "HAG", "ZC": "ZEC", "ML": "MAL",
    "MT": "MAT", "MK": "MRK", "LK": "LUK", "JN": "JHN", "AC": "ACT", "RM": "ROM", "C1": "1CO", "C2": "2CO",
    "GL": "GAL", "EP": "EPH", "PP": "PHP", "CL": "COL", "H1": "1TH", "H2": "2TH", "T1": "1TI", "T2": "2TI",
    "TT": "TIT", "PM": "PHM", "HB": "HEB", "JM": "JAS", "P1": "1PE", "P2": "2PE", "J1": "1JN", "J2": "2JN",
    "J3": "3JN", "JD": "JUD", "RV": "REV",
    # Deuterocanon
    "TB": "TOB", "JT": "JDT", "EG": "ESG", "WS": "WIS", "SR": "SIR", "BR": "BAR", "M1": "1MA", "M2": "2MA",
    "M3": "3MA", "M4": "4MA", "E1": "1ES", "E2": "2ES", "PN": "MAN", "PX": "PS2", "DG": "DAG",
    "PA": "S3Y", "SN": "SUS", "BL": "BEL", "ADE": "ADE", "LO": "LAO",
    # Variant spellings of 1-3 John (one edition)
    "1JO": "1JN", "2JO": "2JN", "3JO": "3JN",
}
USFM_BOOKS = set(INSCRIPT_BOOKS.values())
DBS_BIBLES = API_CACHE / "dbs" / "bibles"
# 46 editions give a language name ("Czech", "Carrier") as `lang`, not an ISO code. DBS's data
# repo has the code for all but one (2026-11-23):
ISO_OVERRIDES = {"NEPERV": "npi"}  # Nepali, as NPIULV


def iso(info: dict) -> str | None:
    """The edition's ISO 639-3 code: `lang` where it is one, else DBS's data repo (`iso`)."""
    lang = info.get("lang") or ""
    if len(lang) == 3 and lang.isascii() and lang.islower():
        return lang
    if info.get("id") in ISO_OVERRIDES:
        return ISO_OVERRIDES[info["id"]]
    f = DBS_BIBLES / f"{info.get('id')}.json"
    recs = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    for r in recs if isinstance(recs, list) else [recs]:
        if isinstance(r, dict) and r.get("iso"):
            return r["iso"]
    return None


def usfm_book(code: str) -> str | None:
    """The USFM book code for an inScript division code, or None for a non-book division."""
    if code in INSCRIPT_BOOKS:
        return INSCRIPT_BOOKS[code]
    return code.upper() if code.upper() in USFM_BOOKS and code.islower() else None


def books(info: dict) -> dict:
    """{USFM code: {"ic": inScript code, "n": name, "ch": [chapter numbers]}} from an info.json,
    in the edition's own order. Chapters come from `sections` (<code><n>)."""
    out = {}
    for i, code in enumerate(info.get("divisions") or []):
        usfm = usfm_book(code)
        if not usfm or usfm in out:
            continue
        names = info.get("divisionNames") or []
        out[usfm] = {"ic": code, "n": names[i] if i < len(names) else usfm, "ch": []}
    by_code = {b["ic"]: b for b in out.values()}
    for s in info.get("sections") or []:
        code = s.rstrip("0123456789")
        n = s[len(code):]
        if code in by_code and n.isdigit():
            by_code[code]["ch"].append(int(n))
    return out


def get(url: str):
    for attempt in range(3):
        try:
            r = requests.get(url, timeout=30, headers={"User-Agent": "bcv-commons-bibles catalog"})
            if r.status_code == 200:
                return r.json()
        except (requests.RequestException, ValueError):
            pass
        time.sleep(2 * (attempt + 1))
    return None


def main():
    force = "--force" in sys.argv
    INFO_DIR.mkdir(parents=True, exist_ok=True)
    index = get(f"{BASE}/texts.json")
    if not index:
        sys.exit("[inscript] could not fetch texts.json")
    (CACHE / "texts.json").write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    ids = index["textIds"]

    def one(tid):
        dest = INFO_DIR / f"{tid}.json"
        if dest.exists() and not force:
            return "kept"
        info = get(f"{BASE}/{tid}/info.json")
        if info is None:
            return "failed"
        dest.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
        return "fetched"

    with ThreadPoolExecutor(6) as ex:
        results = list(ex.map(one, ids))
    from collections import Counter
    c = Counter(results)
    print(f"[inscript] {len(ids)} editions: {dict(c)} -> {INFO_DIR}")
    unknown = Counter(code for f in INFO_DIR.glob("*.json")
                      for code in json.loads(f.read_text(encoding="utf-8")).get("divisions") or []
                      if not usfm_book(code))
    if unknown:
        print(f"[inscript] non-book divisions left out: {dict(unknown.most_common())}")


if __name__ == "__main__":
    main()
