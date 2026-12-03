#!/usr/bin/env python3
"""Generate /catalog/<iso[0]>/<iso>/books.json — per-language edition
metadata (vernacular book names, license/year, script direction, font
hints) merged across DBT, PKF, helloAO, and openbible. See internal-docs/
design conversation (2026-08-11) for the full format rationale.

Source: purely local, already-cached data — no live fetch happens here
(that's fetch_pkf_book_data.py / fetch_helloao_book_data.py, run first):
  - DBT:       internal-data/api-cache/bibles/bible_details/*.json
  - PKF:       internal-data/api-cache/pkf-books/<iso>/{app-config,info}.json
               + <collection>.json (from pkf-manifest.json's catalog field)
  - helloAO:   internal-data/api-cache/helloao/available_translations.json
               + internal-data/api-cache/helloao-books/<id>.json
  - openbible: internal-data/api-cache/openbible/{projects,text/*.json,
               text-book-coverage.json} + the persistent zip cache
               (internal-data/api-cache/openbible/text-zips/*.zip, added
               2026-09-16) — real per-book vernacular titles come straight
               out of each book's own USFM header markers (\\h/\\toc1/
               \\toc2), the same real data already fetched for book-
               coverage classification, not a new network round-trip.
  - inScript:  internal-data/api-cache/inscript/info/<ID>.json (fetch_inscript_cache.py,
               the Digital Bible Society's reader) + api-cache/dbs/bibles/<ID>.json for the
               copyright (added 2026-11-23)
  - helloAO's licence: eBible's copyright page per translation,
               internal-data/api-cache/ebible/copyright/<id>.htm (fetch_ebible_copyright.py)

Deliberately NOT a forced common shape across sources — each source's own licence fields
are passed through verbatim (DBT's free-text `mark`, PKF's block, helloAO's link,
openbible's list). One field is common to all (2026-12-03, asked by studio-bibel-wiki):
`license.spdx`, the licence as SPDX ids where the source names it outright (a CC URL or
name, public domain), None for a plain copyright or nothing stated (licence_spdx.py). It is
read from the source's own words, never guessed from the publisher. The one exception is
data/licence-overrides.toml: a publisher's own public statement where a source's record is
stale or silent (the BSB, dedicated to the public domain); `license.spdxSource` then names it. PKF's richer toc2/per-chapter
verse counts and helloAO's third name tier are kept even though the other
sources don't have an equivalent, rather than dropped for uniformity.
openbible follows the same discipline — its `licenses[]` array (often
more than one license tag per edition, e.g. dual CC BY-SA + CC BY-NC-ND)
is kept as a real list, not collapsed to one value.

Sharded by iso[0] (first letter) so the top-level /catalog/ directory
doesn't end up with ~2000 iso subdirectories.
"""
import io
import json
import re
import sys
import tomllib
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from paths import DATA, API_CACHE, PKF_BOOKS_CACHE, HELLOAO_BOOKS_CACHE, EXPORT, SORTED_DIR  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import licence_spdx  # noqa: E402
from fetch_ebible_copyright import CACHE as EBIBLE_COPYRIGHT, ebible_id  # noqa: E402

BOOKS_OUT_DIR = EXPORT / "catalog"
LICENCE_OVERRIDES = DATA / "licence-overrides.toml"

OT_CODES = {
    "GEN", "EXO", "LEV", "NUM", "DEU", "JOS", "JDG", "RUT", "1SA", "2SA",
    "1KI", "2KI", "1CH", "2CH", "EZR", "NEH", "EST", "JOB", "PSA", "PRO",
    "ECC", "SNG", "ISA", "JER", "LAM", "EZK", "DAN", "HOS", "JOL", "AMO",
    "OBA", "JON", "MIC", "NAM", "HAB", "ZEP", "HAG", "ZEC", "MAL",
}
NT_CODES = {
    "MAT", "MRK", "LUK", "JHN", "ACT", "ROM", "1CO", "2CO", "GAL", "EPH",
    "PHP", "COL", "1TH", "2TH", "1TI", "2TI", "TIT", "PHM", "HEB", "JAS",
    "1PE", "2PE", "1JN", "2JN", "3JN", "JUD", "REV",
}


def testament_of(code):
    if code in OT_CODES:
        return "ot"
    if code in NT_CODES:
        return "nt"
    return None  # deuterocanon / peripheral — omitted from "t", not guessed


# ---- DBT ----

def load_dbt():
    """iso -> {"d:<abbr>": {...}}"""
    out = {}
    also_under = dbt_fileset_isos()
    details_dir = API_CACHE / "bibles" / "bible_details"
    if not details_dir.is_dir():
        print("[catalog-books] WARNING: no bible_details cache — DBT skipped", file=sys.stderr)
        return out

    for f in details_dir.glob("*.json"):
        try:
            d = json.loads(f.read_text())["data"]
        except Exception:
            continue
        iso = d.get("iso")
        abbr = d.get("abbr")
        if not iso or not abbr:
            continue

        # DBT's "name" field is consistently publisher/year attribution
        # text (near-duplicate of "mark"), NOT the version title — e.g.
        # AAIWBT's name is "2009 Wycliffe Bible Translators, Inc." while
        # its vname, "Tur Gewasin O Baibasit Boubun", is the real title.
        # Confirmed across multiple real records before relying on this;
        # "name" is only used as a fallback when vname is genuinely absent.
        entry = {"n": d.get("vname") or d.get("name") or abbr}
        if d.get("mark"):
            entry["license"] = {"mark": d["mark"]}
        date = d.get("date")
        if date:
            try:
                entry["year"] = int(str(date)[:4])
            except ValueError:
                pass

        alphabet = d.get("alphabet")
        if isinstance(alphabet, dict):
            if alphabet.get("direction"):
                entry["dir"] = alphabet["direction"]
            font = {}
            if "requires_font" in alphabet:
                font["requiresFont"] = bool(alphabet["requires_font"])
            if alphabet.get("primary_font"):
                font["primaryFont"] = alphabet["primary_font"]
            if font:
                entry["font"] = font

        books = []
        for b in d.get("books") or []:
            code = b.get("book_id")
            if not code:
                continue
            row = {"code": code, "n": b.get("name") or code, "ns": b.get("name_short") or b.get("name") or code}
            t = testament_of(code)
            if t:
                row["t"] = t
            chapters = b.get("chapters")
            if isinstance(chapters, list) and chapters:
                row["c"] = len(chapters)
                if chapters != list(range(1, len(chapters) + 1)):
                    row["ch"] = chapters  # a portion: not chapters 1..c (e.g. 18 selected psalms)
            books.append(row)
        if books:
            entry["books"] = books

        for i in {iso} | also_under.get(abbr, set()):
            out.setdefault(i, {})[f"d:{abbr}"] = entry
    return out


def dbt_fileset_isos():
    """abbr -> the isos media.json files its filesets under, where that isn't the bible's own iso
    (KINWFW: bible kin, fileset cgg). A client goes from media.json to books.json by iso, so the
    entry is written under both."""
    out = {}
    if not SORTED_DIR.is_dir():
        return out
    for meta in SORTED_DIR.glob("*/*/metadata.json"):
        try:
            abbr = json.loads(meta.read_text())["bible"]["abbr"]
        except Exception:
            continue
        out.setdefault(abbr, set()).add(meta.parent.parent.name)
    return out


# ---- PKF ----

def load_pkf():
    """iso -> {"p:<ISO>PKF": {...}}: the language's own collection, under the same id as
    overlap.json, text-route.json and index.json (2026-12-03; was p:<abbr>, e.g. p:C01).
    `collection` is the collection's own name (aau_C01), as the .pkf file and the compact
    alignments name it. Another collection of the language (niy's French fra_C02) is
    p:<collection name>."""
    out = {}
    manifest_path = API_CACHE / "pkf-manifest.json"
    if not manifest_path.exists():
        print("[catalog-books] WARNING: no pkf-manifest.json — PKF skipped", file=sys.stderr)
        return out
    manifest = json.loads(manifest_path.read_text())["languages"]

    for iso, lang in manifest.items():
        lang_dir = PKF_BOOKS_CACHE / iso
        if not lang_dir.is_dir():
            continue

        app_config = {}
        app_config_path = lang_dir / "app-config.json"
        if app_config_path.exists():
            try:
                app_config = json.loads(app_config_path.read_text())
            except Exception:
                app_config = {}

        font_assets = []
        info_path = lang_dir / "info.json"
        if info_path.exists():
            try:
                info = json.loads(info_path.read_text())
                for asset in info.get("assets", []):
                    if asset.get("kind") == "font":
                        font_assets.append({"name": asset.get("name"), "url": asset.get("url")})
            except Exception:
                pass

        for collection in lang.get("collections", []):
            catalog_name = collection.get("catalog")
            if not catalog_name:
                continue
            catalog_path = lang_dir / catalog_name
            if not catalog_path.exists():
                continue
            try:
                catalog = json.loads(catalog_path.read_text())
            except Exception:
                continue

            entry = {"n": lang.get("nm") or iso}

            copyright_block = app_config.get("copyright") or {}
            lic = {}
            if copyright_block.get("license"):
                lic["license"] = copyright_block["license"]
            if copyright_block.get("holder"):
                lic["holder"] = copyright_block["holder"]
            if copyright_block.get("source"):
                lic["source"] = copyright_block["source"]
            if copyright_block.get("notice_url"):
                lic["noticeUrl"] = copyright_block["notice_url"]
            if lic:
                entry["license"] = lic
            if isinstance(copyright_block.get("year"), int):
                entry["year"] = copyright_block["year"]

            text_dir = app_config.get("collection", {}).get("textDirection")
            if text_dir:
                entry["dir"] = text_dir
            if font_assets:
                entry["font"] = font_assets

            books = []
            for doc in catalog.get("documents", []):
                code = doc.get("bookCode")
                if not code:
                    continue
                row = {"code": code, "n": doc.get("h") or code, "ns": doc.get("toc3") or doc.get("h") or code}
                if doc.get("toc2"):
                    row["toc2"] = doc["toc2"]
                t = testament_of(code)
                if t:
                    row["t"] = t
                vbc = doc.get("versesByChapters") or {}
                if vbc:
                    try:
                        chapter_nums = sorted((int(c) for c in vbc.keys()))
                        row["c"] = len(chapter_nums)
                        row["v"] = [len(vbc[str(c)]) for c in chapter_nums]
                    except (ValueError, TypeError):
                        pass
                books.append(row)
            if books:
                entry["books"] = books

            base = collection["pkf"].split(".")[0]
            entry["collection"] = base
            key = f"p:{iso.upper()}PKF" if base.startswith(f"{iso}_") else f"p:{base}"
            out.setdefault(iso, {})[key] = entry
    return out


# ---- helloAO ----

def load_helloao():
    """iso -> {"h:<translationId>": {...}}"""
    out = {}
    translations_path = API_CACHE / "helloao" / "available_translations.json"
    if not translations_path.exists():
        print("[catalog-books] WARNING: no helloAO available_translations.json — helloAO skipped", file=sys.stderr)
        return out
    translations = json.loads(translations_path.read_text())["translations"]

    for t in translations:
        tid = t.get("id")
        iso = t.get("language")
        if not tid or not iso:
            continue
        books_path = HELLOAO_BOOKS_CACHE / f"{tid}.json"
        if not books_path.exists():
            continue
        try:
            data = json.loads(books_path.read_text())
        except Exception:
            continue

        entry = {"n": t.get("englishName") or t.get("name") or tid}
        if t.get("licenseUrl"):
            entry["license"] = {"licenseUrl": t["licenseUrl"]}
        if t.get("textDirection"):
            entry["dir"] = t["textDirection"]

        books = []
        for b in data.get("books", []):
            code = b.get("id")
            if not code:
                continue
            row = {"code": code, "n": b.get("name") or code, "ns": b.get("commonName") or b.get("name") or code}
            if b.get("title") and b.get("title") not in (row["n"], row["ns"]):
                row["title"] = b["title"]
            tst = testament_of(code)
            if tst:
                row["t"] = tst
            if isinstance(b.get("numberOfChapters"), int):
                row["c"] = b["numberOfChapters"]
            if isinstance(b.get("totalNumberOfVerses"), int):
                row["verses"] = b["totalNumberOfVerses"]
            books.append(row)
        if books:
            entry["books"] = books

        out.setdefault(iso, {})[f"h:{tid}"] = entry
    return out


# ---- openbible ----

_USFM_MARKER_RE = re.compile(r"^\\(h|toc1|toc2|toc3|mt1)\s+(.+)$")


def _book_titles_from_zip(zip_path: Path, book_codes: set) -> dict:
    """{code: {"n":.., "ns":.., "toc2":..}} — real per-book titles read
    straight from each book's own USFM header markers. \\toc1 (long) ->
    n, \\h (short running header) -> ns, \\toc2 kept as a third tier when
    it differs (same "don't discard real extra richness" principle
    PKF/helloAO's own third tiers already follow)."""
    out = {}
    try:
        with zipfile.ZipFile(zip_path) as z:
            for name in z.namelist():
                if not name.endswith(".usfm"):
                    continue
                code = name.split("/")[-1].replace(".usfm", "")
                if code not in book_codes:
                    continue
                marks = {}
                with z.open(name) as f:
                    for raw in io.TextIOWrapper(f, encoding="utf-8"):
                        m = _USFM_MARKER_RE.match(raw.strip())
                        if m and m.group(1) not in marks:
                            marks[m.group(1)] = m.group(2).strip()
                        if raw.startswith("\\c "):
                            break  # header markers are always before chapter 1
                if marks:
                    out[code] = marks
    except zipfile.BadZipFile:
        return {}
    return out


def load_openbible():
    """iso -> {"o:<abbr>": {...}}: our abbreviation from data/openbible-abbr.toml
    (generate_openbible_abbr_table.py), the same o: id as the other catalog files."""
    from generate_openbible_abbr_table import abbr_by_project
    abbrs = abbr_by_project()
    out = {}
    projects_path = API_CACHE / "openbible" / "projects.json"
    coverage_path = API_CACHE / "openbible" / "text-book-coverage.json"
    zip_dir = API_CACHE / "openbible" / "text-zips"
    if not projects_path.exists():
        print("[catalog-books] WARNING: no openbible projects.json — openbible skipped", file=sys.stderr)
        return out
    projects = json.loads(projects_path.read_text())
    coverage = json.loads(coverage_path.read_text()) if coverage_path.exists() else {}

    for p in projects:
        if p.get("type") != "text" or p.get("disabled"):
            continue
        iso = p.get("languageCode")
        pid = p.get("id")
        if not iso or not pid:
            continue

        entry = {"n": p.get("titleEnglish") or p.get("title") or pid}
        archive_date = p.get("originalArchiveDate")
        if archive_date:
            try:
                entry["year"] = int(str(archive_date)[:4])
            except ValueError:
                pass
        script_dir = p.get("scriptDirection")
        if script_dir:
            entry["dir"] = script_dir.lower()

        detail_path = API_CACHE / "openbible" / "text" / f"{pid}.json"
        licenses = []
        current_version = None
        if detail_path.exists():
            detail = json.loads(detail_path.read_text())
            for v in detail.get("versions", []):
                if v.get("current"):
                    current_version = v
                    for lic in v.get("licenses") or []:
                        row = {}
                        if lic.get("licenseType"):
                            row["type"] = lic["licenseType"].strip("[]")
                        if lic.get("licenseUrl"):
                            row["url"] = lic["licenseUrl"]
                        if row:
                            licenses.append(row)
        if licenses:
            entry["license"] = {"licenses": licenses}

        book_codes = set(coverage.get(pid) or [])
        if not book_codes:
            continue

        zip_path = zip_dir / f"{pid}.zip"
        titles = _book_titles_from_zip(zip_path, book_codes) if zip_path.exists() else {}

        books = []
        for code in sorted(book_codes):
            marks = titles.get(code, {})
            row = {
                "code": code,
                "n": marks.get("toc1") or marks.get("mt1") or marks.get("h") or code,
                "ns": marks.get("h") or marks.get("toc3") or code,
            }
            if marks.get("toc2") and marks["toc2"] not in (row["n"], row["ns"]):
                row["toc2"] = marks["toc2"]
            t = testament_of(code)
            if t:
                row["t"] = t
            books.append(row)
        if books:
            entry["books"] = books

        if pid not in abbrs:
            print(f"[catalog-books] WARNING: openbible {pid} has no abbreviation; run make openbible-abbr",
                  file=sys.stderr)
            continue
        out.setdefault(iso, {})[f"o:{abbrs[pid]}"] = entry
    return out


# ---- inScript (Digital Bible Society) ----

def load_inscript():
    """iso -> {"s:<DBS id>": {...}} from fetch_inscript_cache.py's info/<ID>.json. Each book
    row also carries `ic`, inScript's own code for the book (its chapter files are
    <ID>/<ic><chapter>.html). The copyright is DBS's own record of the edition
    (api-cache/dbs/bibles/<ID>.json, fetch_dbs_cache.py), where it has one."""
    from fetch_inscript_cache import INFO_DIR, books as inscript_books, iso as inscript_iso
    out = {}
    if not INFO_DIR.is_dir():
        print("[catalog-books] WARNING: no inScript cache — run make fetch-inscript", file=sys.stderr)
        return out
    for f in sorted(INFO_DIR.glob("*.json")):
        info = json.loads(f.read_text(encoding="utf-8"))
        tid, iso = info.get("id"), inscript_iso(info)
        if not tid or not iso:
            continue
        entry = {"n": info.get("nameEnglish") or info.get("name") or tid}
        if info.get("name") and info["name"] != entry["n"]:
            entry["nv"] = info["name"]
        dbs_path = API_CACHE / "dbs" / "bibles" / f"{tid}.json"
        dbs = json.loads(dbs_path.read_text(encoding="utf-8")) if dbs_path.exists() else {}
        if isinstance(dbs, dict) and dbs.get("copyright"):
            entry["license"] = {"copyright": dbs["copyright"]}
        if isinstance(dbs, dict) and isinstance(dbs.get("year"), int):
            entry["year"] = dbs["year"]
        if info.get("dir"):
            entry["dir"] = info["dir"]
        rows = []
        for code, b in inscript_books(info).items():
            row = {"code": code, "n": b["n"], "ns": b["n"], "ic": b["ic"]}
            t = testament_of(code)
            if t:
                row["t"] = t
            if b["ch"]:
                row["c"] = len(b["ch"])
                if b["ch"] != list(range(1, len(b["ch"]) + 1)):
                    row["ch"] = b["ch"]
            rows.append(row)
        if rows:
            entry["books"] = rows
            out.setdefault(iso, {})[f"s:{tid}"] = entry
    return out


def merge(*sources):
    merged = {}
    for source in sources:
        for iso, entries in source.items():
            merged.setdefault(iso, {}).update(entries)
    return merged


def spdx(key: str, lic: dict) -> list[str] | None:
    """`license.spdx` for any source (licence_spdx.py): the licence as SPDX ids, None where
    the source states only a copyright or nothing we can read."""
    src = key[0]
    if src == "d":
        return licence_spdx.from_text(lic.get("mark"))
    if src == "p":
        v = lic.get("license") or ""
        return [v] if v.startswith("CC") else licence_spdx.from_text(v)
    if src == "o":
        out = []
        for x in lic.get("licenses") or []:
            for i in licence_spdx.from_url(x.get("url")) or licence_spdx.from_text(x.get("type")) or []:
                if i not in out:
                    out.append(i)
        return out or None
    if src == "s":
        return licence_spdx.from_text(lic.get("copyright"))
    if src == "h":
        tid = ebible_id(lic.get("licenseUrl"))
        page = EBIBLE_COPYRIGHT / f"{tid}.htm" if tid else None
        if not page or not page.exists():
            return None
        raw = page.read_text(encoding="utf-8", errors="replace")
        return licence_spdx.from_url(raw) or licence_spdx.from_text(re.sub(r"<[^>]+>", " ", raw))
    return None


def load_overrides() -> dict[str, dict]:
    """data/licence-overrides.toml by edition key: {"spdx", "source"}."""
    out = {}
    for name, o in tomllib.loads(LICENCE_OVERRIDES.read_text(encoding="utf-8")).items():
        for key in o["keys"]:
            if key in out:
                sys.exit(f"[catalog-books] {key} in two licence overrides ({name})")
            out[key] = {"spdx": o["spdx"], "source": o["source"]}
    return out


def main():
    dbt = load_dbt()
    pkf = load_pkf()
    helloao = load_helloao()
    openbible = load_openbible()
    inscript = load_inscript()
    merged = merge(dbt, pkf, helloao, openbible, inscript)
    overrides = load_overrides()
    for entries in merged.values():
        for key, entry in entries.items():
            lic = entry.setdefault("license", {})
            if key in overrides:
                o = overrides.pop(key)
                lic["spdx"], lic["spdxSource"] = o["spdx"], o["source"]
            else:
                lic["spdx"] = spdx(key, lic)
    if overrides:
        print(f"[catalog-books] licence overrides for editions not in the catalog: {sorted(overrides)}")

    written = 0
    for iso, entries in sorted(merged.items()):
        if not iso:
            continue
        out_path = BOOKS_OUT_DIR / iso[0] / iso / "books.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"iso": iso, "entries": entries}
        out_path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
        written += 1

    print(f"[catalog-books] {len(dbt)} iso with DBT, {len(pkf)} with PKF, {len(helloao)} with helloAO, "
          f"{len(openbible)} with openbible, {len(inscript)} with inScript -> {written} books.json files under {BOOKS_OUT_DIR}")


if __name__ == "__main__":
    main()
