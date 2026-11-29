#!/usr/bin/env python3
"""Shared fetch layer for the unified comparison pipeline (compare_all.py,
pipeline/research/diagnose_all.py). Replaces the fetch logic that used to
be duplicated across five separate leg scripts (batch_compare_pkf_dbt.py,
batch_compare_helloao_dbt.py, batch_compare_pkf_helloao.py,
batch_compare_dbt_dbt.py, batch_compare_helloao_helloao.py).

The single biggest inefficiency the old five-script design had: PKF
fetch+decode (the heaviest step — network transfer + a Proskomma decode
subprocess) happened TWICE per language (once each in the pkf-dbt and
pkf-helloao legs), and helloAO chapter fetches happened up to THREE times
per translation (helloao-dbt, pkf-helloao, helloao-helloao each did their
own live HTTP GET). compare_all.py calls each of these functions AT MOST
ONCE per (iso, canon, id) and reuses the result for every pairwise
comparison that id is involved in.

DBT: local sample cache first (data/text/BB/{nt,ot}/<iso>/<distinct_id>/),
falling back to a live API call via download_language_content.get_text_content()
for any (iso, distinct_id) not yet locally sampled. The old
batch_compare_helloao_dbt.py/batch_compare_pkf_dbt.py legs already used
this cache-first order; batch_compare_dbt_dbt.py was the one inconsistent
leg (always live-fetched, even for already-sampled ids) — a real,
previously-undiagnosed inefficiency this consolidation also fixes.

helloAO: a live HTTP GET (bible.helloao.org, unauthenticated, no documented
rate limit — still paced with a short sleep per call), persistently cached
to disk (api-cache/helloao/chapter-cache/, gitignored) keyed by
translation/book/chapter. Added 2026-10-07: the lexeme-aligner "orphan
editions" investigation found supposedly-broken ids (eko_wbt/lit_bbi/
tke_wbt) flipping between success and failure across consecutive runs —
real transient network failures, not a genuine content gap, but every
retry re-fetched EVERY id over the network, including ones that had
already succeeded, multiplying the exposure to that flakiness for no
reason. Caching a success permanently removes it from future risk — only
a still-failing id is ever retried. No license concern: helloAO content is
open and already used freely elsewhere in this pipeline.

PKF: rclone fetch + tools/pkf-decode/decode.mjs, the same mechanism every
prior PKF-touching script used. No PKF text is ever retained to disk beyond
the lifetime of one language's processing — callers are responsible for
deleting the tmpdir contents immediately after use, preserving the
license-driven verdict-only discipline established from the start of the
PKF/DBT pilot (PKF is NC-ND licensed; only comparison verdicts are ever
published, never the text itself). This text is deliberately NOT cached
the way helloAO's is — caching it on disk, even gitignored, would
reintroduce the retained-PKF-text question already settled against. The
fix for its own transient-failure flakiness (same investigation as above)
is a short in-process retry around the rclone+decode step instead, not a
cache.

openbible (Biblica's Open Bible catalog, added 2026-09-15): direct HTTPS
GET of the whole-edition USFM zip from openbible-api-1.biblica.com's
`artifactContent/<id>` (real, direct, no-auth, confirmed live) — no rclone
involved, this isn't in our own R2 bucket. The zip is real USFM (same
format family DBT/PKF use), so `extract_pkf_chapter` (generic USFM chapter
extraction, not actually PKF-specific despite the name) is reused
directly, no new parsing logic needed. The zip itself is now cached
persistently (openbible_zip_cache.py, added 2026-09-16, cache-first — a
real bandwidth saving, not a licensing workaround) — only the single
extracted chapter stays ephemeral (tmpdir, deleted after use), same as
before.
"""
import io
import json
import re
import subprocess
import sys
import time
import zipfile
from html.parser import HTMLParser
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "core"))
from openbible_zip_cache import get_zip_bytes  # noqa: E402
import download_language_content as dl  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_pkf_dbt import normalize_chars, extract_pkf_chapter  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from paths import API_CACHE, EXPORT, REPO_ROOT, TEXT_DIR  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "verse-text" / "python"))
from verse_text import extract_usj  # noqa: E402

SAMPLE_DIR = TEXT_DIR / "BB"
HELLOAO_API = "https://bible.helloao.org/api"
OPENBIBLE_TEXT_CACHE = API_CACHE / "openbible" / "text"
HELLOAO_CHAPTER_CACHE = API_CACHE / "helloao" / "chapter-cache"
PKF_FETCH_RETRIES = 3


def dbt_text(iso: str, canon: str, distinct_id: str, fileset_id: str, book: str, chapter: int) -> str | None:
    """Local sample cache first, live DBT API fallback. canon is the plain
    "nt"/"ot" directory name (not the ntp/otp catalog tag).

    One sample file only: a version can have samples of several filesets for the same chapter
    (MPXPNG and MPXPNG_ET), and joining them compared the text twice over. fileset_id's own
    sample is preferred; otherwise the first by name."""
    base = SAMPLE_DIR / canon / iso / distinct_id
    probe = f"{book}_{chapter:03d}_"
    local_files = sorted(base.rglob(f"{probe}*.txt")) if base.is_dir() else []
    if local_files:
        own = [f for f in local_files if f.stem[len(probe):] == fileset_id]
        return normalize_chars((own or local_files)[0].read_text(encoding="utf-8")) or None

    result = dl.get_text_content(fileset_id, book, chapter)
    time.sleep(0.1)
    if not result or result.get("type") != "verses":
        return None
    text = " ".join(item.get("verse_text", "") for item in result["data"])
    return normalize_chars(text) or None


def extract_helloao_chapter(chapter_json: dict) -> str:
    parts = []
    for block in chapter_json.get("content", []):
        if block.get("type") != "verse":
            continue
        for item in block.get("content", []):
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(item["text"])
    return normalize_chars(" ".join(parts))


def helloao_text(translation_id: str, book: str, chapter: int) -> str | None:
    cache_path = HELLOAO_CHAPTER_CACHE / f"{translation_id}.json"
    key = f"{book}_{chapter}"
    cache = {}
    if cache_path.is_file():
        try:
            cache = json.loads(cache_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            cache = {}
    if key in cache:
        return cache[key]

    try:
        r = requests.get(f"{HELLOAO_API}/{translation_id}/{book}/{chapter}.json", timeout=15)
    except requests.RequestException:
        return None
    time.sleep(0.1)
    if r.status_code != 200:
        return None
    try:
        payload = r.json()
    except ValueError:
        return None
    text = extract_helloao_chapter(payload.get("chapter", {})) or None

    # Only a real success is cached. A miss here (network error, non-200,
    # bad JSON, or genuinely empty content) is always retried live next
    # time rather than remembered as "absent" — cheap to re-check, and
    # conflating "failed this attempt" with "confirmed not there" is
    # exactly the bug this cache exists to avoid (see module docstring).
    if text is not None:
        cache[key] = text
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return text


def pkf_text(iso: str, pkf_file: str, book: str, chapter: int, env: dict, bucket: str, tmpdir: Path) -> str | None:
    """Retries the whole rclone-copy + decode round trip up to
    PKF_FETCH_RETRIES times before giving up — added 2026-10-07 after the
    lexeme-aligner investigation caught this failing transiently (same
    network flakiness as helloao_text, confirmed by hand-retrying the
    identical call outside the pipeline and getting a different result).
    No text is cached across calls here, by design — see module docstring
    for why PKF text stays ephemeral."""
    safe_tag = pkf_file.replace("/", "_")
    pkf_path = tmpdir / f"{iso}_{safe_tag}.pkf"
    out_dir = tmpdir / f"{iso}_{safe_tag}_out"
    for attempt in range(PKF_FETCH_RETRIES):
        if attempt:
            time.sleep(1.0)
        result = subprocess.run(
            ["rclone", "copyto", f"R2:{bucket}/pkf/{iso}/{pkf_file}", str(pkf_path)],
            capture_output=True, text=True, env=env,
        )
        if result.returncode != 0 or not pkf_path.exists():
            continue
        subprocess.run(
            # Anchored to the repo root (fixed 2026-10-16): a relative path made every PKF
            # fetch fail silently unless the caller ran from the repo root, as
            # compare_all.py / diagnose_all.py usually do from their own directories.
            ["node", str(REPO_ROOT / "tools" / "pkf-decode" / "decode.mjs"), str(pkf_path), "--out", str(out_dir), "--book", book],
            capture_output=True, text=True,
        )
        matches = list(out_dir.glob(f"*-{book}.usfm")) if out_dir.is_dir() else []
        if matches:
            return extract_pkf_chapter(matches[0], chapter)
    return None


def openbible_current_usfm_artifact(project_id: str) -> str | None:
    """The real USFM artifact id for a Biblica text project's CURRENT
    version, or None if no such version/artifact exists. Reads the
    already-cached project detail (fetch_openbible_cache.py phase 3) —
    no live API call here."""
    cache_path = OPENBIBLE_TEXT_CACHE / f"{project_id}.json"
    if not cache_path.is_file():
        return None
    detail = __import__("json").loads(cache_path.read_text(encoding="utf-8"))
    for v in detail.get("versions", []):
        if not v.get("current"):
            continue
        for a in v.get("artifacts", []):
            if a.get("format") == "USFM":
                return a.get("id")
    return None


def openbible_text(iso: str, project_id: str, book: str, chapter: int, tmpdir: Path) -> str | None:
    """A Biblica text project's current-version USFM zip (persistent cache —
    see openbible_zip_cache.py — cache-first, real fetch only on a miss),
    one chapter extracted. Whole-edition zip (66 books), not per-book —
    same extract_pkf_chapter() logic works directly since it's real USFM,
    not a PKF-specific format. Only the extracted per-chapter USFM stays
    ephemeral (tmpdir, deleted after use) — the zip itself is cached
    persistently now (2026-09-16), not re-fetched every run."""
    artifact_id = openbible_current_usfm_artifact(project_id)
    if not artifact_id:
        return None

    try:
        data = get_zip_bytes(project_id, artifact_id)
        if data is None:
            return None

        out_dir = tmpdir / f"ob_{project_id}_out"
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            matches = [n for n in z.namelist() if n.endswith(f"/{book}.usfm") or n.endswith(f"{book}.usfm")]
            if not matches:
                return None
            out_dir.mkdir(exist_ok=True)
            z.extract(matches[0], out_dir)
            usfm_path = out_dir / matches[0]
        return extract_pkf_chapter(usfm_path, chapter)
    except zipfile.BadZipFile:
        return None
    finally:
        # Only the extracted single-chapter USFM is ephemeral now — the
        # zip itself lives in the persistent cache (openbible_zip_cache.py),
        # never written under tmpdir at all, so there's nothing zip-shaped
        # to clean up here anymore.
        out_dir = tmpdir / f"ob_{project_id}_out"
        if out_dir.is_dir():
            import shutil
            shutil.rmtree(out_dir, ignore_errors=True)


EBIBLE_USJ = EXPORT / "ebible-usj"
# Sources we republish from our own book USJ: eBible (generate_ebible_chapters.py) and
# CrossWire (generate_crosswire_usj.py, added 2026-10-21) and Door43 (generate_door43_usj.py,
# added 2026-10-22). Read the same way.
OWN_USJ_SOURCES = {"ebible": EBIBLE_USJ, "crosswire": EXPORT / "crosswire-usj", "door43": EXPORT / "door43-usj"}


def own_usj_text(source: str, iso: str, edition: str, book: str, chapter: int) -> str | None:
    """One chapter of an edition we republish from book USJ (OWN_USJ_SOURCES), as verse text
    by the shared rule, then normalize_chars(). See ebible_text."""
    f = OWN_USJ_SOURCES[source] / iso / edition / f"{book}.json"
    if not f.exists():
        return None
    verses = extract_usj(json.loads(f.read_text(encoding="utf-8"))).get(str(chapter))
    if not verses:
        return None
    return normalize_chars(" ".join(v["text"] for v in verses)) or None


def ebible_text(iso: str, translation_id: str, book: str, chapter: int) -> str | None:
    """One chapter of an eBible.org edition we republish, from its published book USJ
    (export/ebible-usj, generate_ebible_chapters.py), as verse text by the shared verse-text
    rule (tools/verse-text: headings and notes excluded, as in the other extractors), then
    normalize_chars() like every other source. Read from the USJ rather than the USFM: eBible
    editions carry \\w attributes (strong="G1234") that a plain USFM tag strip leaves in the
    text, and the USJ already has them as separate fields."""
    f = EBIBLE_USJ / iso / translation_id / f"{book}.json"
    if not f.exists():
        return None
    verses = extract_usj(json.loads(f.read_text(encoding="utf-8"))).get(str(chapter))
    if not verses:
        return None
    return normalize_chars(" ".join(v["text"] for v in verses)) or None


INSCRIPT_TEXTS = "https://inscript.bible.cloud/content/texts"
# Headings, the chapter number and notes are not verse text (the verse-text rule's HEADING
# markers, as class names); verse numbers are <sup class="v-num">.
INSCRIPT_SKIP = re.compile(r"(c|v-num|note|s[0-9]*|ms[0-9]*|mr|r|sr|sp|cl|qa|mt[0-9]*|d)")


class _InscriptChapter(HTMLParser):
    """Text of an inScript chapter's verses. Text after a verse's span (a poetry line that
    goes on in the next block, as in ENGWEB REV 15:3) belongs to that verse until the next
    one starts; text before the first verse is dropped."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = []          # stack: True for an element whose text is dropped
        self.in_verse = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("br", "img", "hr", "meta", "link"):
            return
        a = dict(attrs)
        classes = (a.get("class") or "").split()
        if "v" in classes and a.get("data-id"):
            self.in_verse = True
        self.skip.append(bool(self.skip and self.skip[-1]) or tag in ("script", "style", "head")
                         or any(INSCRIPT_SKIP.fullmatch(c) for c in classes))

    def handle_endtag(self, tag):
        if tag not in ("br", "img", "hr", "meta", "link") and self.skip:
            self.skip.pop()

    def handle_data(self, data):
        if self.in_verse and not (self.skip and self.skip[-1]):
            self.parts.append(data)


def inscript_text(text_id: str, code: str, chapter: int) -> str | None:
    """One chapter of a Digital Bible Society inScript edition (`code`: the book's inScript
    code, fetch_inscript_cache.books), live from inscript.bible.cloud, then normalize_chars().
    Nothing is kept on disk: the text is the publisher's, we only compare it."""
    raw = inscript_raw(text_id, code, chapter)
    return normalize_chars(raw) or None if raw else None


def inscript_raw(text_id: str, code: str, chapter: int) -> str | None:
    """The chapter's verse text as published (no normalization), or None."""
    try:
        r = requests.get(f"{INSCRIPT_TEXTS}/{text_id}/{code}{chapter}.html", timeout=20,
                         headers={"User-Agent": "bcv-commons-bibles catalog"})
    except requests.RequestException:
        return None
    time.sleep(0.1)
    if r.status_code != 200 or "<html" not in r.text[:500].lower() or "section chapter" not in r.text:
        return None
    p = _InscriptChapter()
    p.feed(r.content.decode("utf-8", errors="replace"))
    return re.sub(r"\s+", " ", "".join(p.parts)).strip() or None


def rclone_env():
    """Same R2/Cloudflare credential resolution as every other script that
    talks to R2 (scripts/publish-dbt.sh, pull_align_manifests.py, the old
    batch_compare_pkf_*.py scripts)."""
    import os
    from dotenv import load_dotenv
    load_dotenv()
    access = os.getenv("R2_ACCESS_KEY_ID") or os.getenv("CLOUDFLARE_ACCESS_KEY_ID", "")
    secret = os.getenv("R2_SECRET_ACCESS_KEY") or os.getenv("CLOUDFLARE_SECRET_ACCESS_KEY", "")
    account = os.getenv("R2_ACCOUNT_ID") or os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
    bucket = os.getenv("R2_BUCKET") or os.getenv("CLOUDFLARE_BUCKET", "")
    env = os.environ.copy()
    env.update({
        "RCLONE_CONFIG_R2_TYPE": "s3",
        "RCLONE_CONFIG_R2_PROVIDER": "Cloudflare",
        "RCLONE_CONFIG_R2_ACCESS_KEY_ID": access,
        "RCLONE_CONFIG_R2_SECRET_ACCESS_KEY": secret,
        "RCLONE_CONFIG_R2_ENDPOINT": f"https://{account}.r2.cloudflarestorage.com",
        "RCLONE_CONFIG_R2_ACL": "private",
        "RCLONE_CONFIG_R2_NO_CHECK_BUCKET": "true",
    })
    return env, bucket
