"""DBT edition ids as DBT knows them (2026-12-09).

MONO's `dbt/_catalog.json` (cached as internal-data/api-cache/dbt-catalog.json) cuts DBT's
bible ids to 6 characters: FIN38CB is FIN38C there, ENGNKJV is ENGNKJ, KDEDVRNT is KDEDVR.
DBT knows none of the cut ids, so a client that asks DBT for one gets nothing (bibel-wiki
found FIN38C). Our own sort did the same until today (sort_cache_data.normalize_bible_abbr).

Every reader of MONO's catalog goes through `mono_catalog()`, which gives each row DBT's id:
the DBT bible that owns the row's filesets, in DBT's own listing
(internal-data/api-cache/bibles/). A row's filesets written as a suffix of the cut id
(`t:N_ET`) are written out in full (`T:FIN38VN_ET`), so they don't depend on the id.

Rows DBT's listing doesn't have at all (about 40 on 2026-12-09: ARBAKI, TZMWYI, ...) keep
MONO's id. Our key can't see them; MONO's may (generate_dbt_catalog.py's docstring).

`ALIASES_FILE` (catalog/dbt-id-aliases.json) lists every cut id with the DBT id(s) it stood
for, so clients holding an old id can find the new one.

Usage: python3 dbt_ids.py [--aliases] [--check]   (make dbt-ids, make dbt-ids-check)
"""
import glob
import json
import re
import sys
from collections import defaultdict
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from paths import API_CACHE, CATALOG_DIR  # noqa: E402

MONO_CATALOG = API_CACHE / "dbt-catalog.json"
BIBLES_DIR = API_CACHE / "bibles"
ALIASES_FILE = CATALOG_DIR / "dbt-id-aliases.json"


@cache
def _listing() -> tuple[frozenset, dict]:
    """(DBT bible ids, fileset id -> owning bible ids), from DBT's own bible listing."""
    ids, owners = set(), defaultdict(set)
    for f in sorted(glob.glob(str(BIBLES_DIR / "bibles_page_*.json"))):
        for b in json.loads(Path(f).read_text())["data"]:
            ids.add(b["abbr"])
            for fss in (b.get("filesets") or {}).values():
                for x in fss:
                    owners[x["id"]].add(b["abbr"])
    return frozenset(ids), dict(owners)


def dbt_bible_ids() -> frozenset:
    return _listing()[0]


def _full_filesets(mono_id: str, fields: list) -> list[str]:
    out = []
    for f in fields:
        kind, _, rest = f.partition(":")
        if rest.startswith(("helloao:", "ebible:")):
            continue
        out.append(rest if kind.isupper() else mono_id + rest)
    return out


def _spell_out(mono_id: str, field: str) -> str:
    """`t:N_ET` under FIN38C -> `T:FIN38VN_ET`'s form: the full fileset id, upper-case kind."""
    kind, _, rest = field.partition(":")
    if kind.isupper() or rest.startswith(("helloao:", "ebible:")):
        return field
    return f"{kind.upper()}:{mono_id}{rest}"


def _owner(mono_id: str, filesets: list[str]) -> str | None:
    ids, owners = _listing()
    if mono_id in ids:
        return mono_id
    found = set()
    for f in filesets:
        found |= owners.get(f, set()) | owners.get(f.split("-")[0], set())
    return found.pop() if len(found) == 1 else None


@cache
def _resolved() -> dict:
    raw = json.loads(MONO_CATALOG.read_text())
    rows, alias, unknown = [], {}, set()
    for iso, mid, canon, *fields in raw["versions"]:
        did = _owner(mid, _full_filesets(mid, fields))
        if did is None:
            unknown.add(mid)
            did = mid
        if did != mid:
            alias[mid] = did
            fields = [_spell_out(mid, f) for f in fields]
        rows.append([iso, did, canon, *fields])
    return {"catalog": {**raw, "versions": rows}, "alias": alias, "unknown": sorted(unknown)}


def mono_catalog() -> dict:
    """MONO's catalog with DBT's ids (a copy: callers may change it)."""
    return json.loads(json.dumps(_resolved()["catalog"]))


def canonical(i: str) -> str:
    """DBT's id for an id from MONO's catalog (or from older results keyed by one)."""
    return _resolved()["alias"].get(i, i)


def unknown_ids() -> list[str]:
    """MONO ids DBT's listing (our key) doesn't have."""
    return _resolved()["unknown"]


def cut_aliases() -> dict[str, list[str]]:
    """Every 6-character id we or MONO published for a longer DBT id: old id -> DBT id(s).
    One cut id can stand for several DBT bibles (CMOBSC: CMOBSCK and CMOBSCM). Where the cut
    id is a DBT id itself (INDALA, whose OT was published under it; INDALAO is DBT's own id
    for that OT), it isn't an alias and isn't listed."""
    ids = dbt_bible_ids()
    out = defaultdict(set)
    for mid, did in _resolved()["alias"].items():
        out[mid].add(did)
    for did in ids:
        if len(did) > 6 and did[:6] not in ids:
            out[did[:6]].add(did)
    return {k: sorted(v) for k, v in sorted(out.items())}


def write_aliases() -> None:
    aliases = cut_aliases()
    ALIASES_FILE.write_text(json.dumps({
        "about": "DBT bible ids that were published cut to 6 characters (by MONO's dbt/_catalog.json and, "
                 "until 2026-12-09, by this catalog), with the DBT id(s) each stood for. DBT knows only the "
                 "full ids. Docs: doc/catalog-text.md#dbt-ids",
        "aliases": aliases,
    }, ensure_ascii=False, indent=1) + "\n")
    print(f"[dbt-ids] {len(aliases)} aliases -> {ALIASES_FILE}")


def check() -> int:
    """Fail when a published DBT id is one DBT doesn't know (other than the rows our key can't
    see), or is a cut id."""
    from paths import EXPORT  # noqa: E402
    known, unknown, cut = dbt_bible_ids(), set(unknown_ids()), cut_aliases()
    bad: dict[str, set] = defaultdict(set)
    for f in sorted(CATALOG_DIR.rglob("*.json")):
        if f.name not in ("text-route.json", "overlap.json", "edition-struct.json"):
            continue
        for i in set(re.findall(r'"d:([A-Za-z0-9_]+)"', f.read_text())):
            if i in cut or (i not in known and i not in unknown):
                bad[i].add(f.name)
    for f in ("text.json", "audio.json"):
        for versions in json.loads((CATALOG_DIR / f).read_text())["entries"].values():
            for i in versions:
                if i not in known:
                    bad[i].add(f)
    for m in sorted(EXPORT.glob("dbt/*/media.json")):
        for c in json.loads(m.read_text()).get("canons", {}).values():
            for e in c.get("filesets", []):
                if e.get("id") in cut:
                    bad[e["id"]].add(f"dbt/{m.parent.name}/media.json")
    for i, where in sorted(bad.items()):
        print(f"[dbt-ids] {i}: not a DBT id{' (cut: ' + ', '.join(cut[i]) + ')' if i in cut else ''} in {', '.join(sorted(where))}")
    print(f"[dbt-ids] {len(bad)} bad id(s); {len(unknown)} MONO ids our key can't see (not checked)")
    return 1 if bad else 0


if __name__ == "__main__":
    if "--aliases" in sys.argv:
        write_aliases()
    if "--check" in sys.argv:
        sys.exit(check())
