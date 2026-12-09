#!/usr/bin/env python3
"""One-off (2026-12-09): rewrite results cached under MONO's cut DBT ids (FIN38C) to DBT's
ids (FIN38CB), so the comparisons, samples and probes don't have to be run again.
See dbt_ids.py for why. Safe to run twice: a second run finds nothing.

- internal-data/comparison-results/*.json: every key and string value, matched as a whole
  id (FIN38C, dbt:FIN38C, fin:nt:FIN38C|FINELC; never inside FIN38CB). Where the new key
  is already there (an edition listed under both ids), the entry under DBT's id wins and
  keys only the other has are added to it (listed in the output).
- internal-data/{text,timing}/BB/<canon>/<iso>/<id>/: folders renamed. Where both exist
  (samples fetched under each id), files only the old one has are moved over; a file in both
  keeps the new one's copy (differences listed).
- data/version-crossref.json: "dbt" values.

Usage: python3 migrate_dbt_ids.py [--dry-run]
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from paths import COMPARISON_RESULTS_DIR, DATA, INTERNAL_DATA  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dbt_ids import _resolved  # noqa: E402

ALIAS = _resolved()["alias"]
RX = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(map(re.escape, sorted(ALIAS, key=len, reverse=True))) + r")(?![A-Za-z0-9_])")


def sub(s: str) -> str:
    return RX.sub(lambda m: ALIAS[m.group(1)], s)


DROPPED: list[str] = []


def rewrite(o, where: str):
    if isinstance(o, dict):
        out, renamed = {}, {}
        for k, v in o.items():
            nk = sub(k) if isinstance(k, str) else k
            if nk != k:
                renamed[nk] = (k, rewrite(v, where))
            else:
                out[k] = rewrite(v, where)
        for nk, (k, v) in renamed.items():
            if nk in out:  # the entry under DBT's own id wins; keys only the old one has are added
                if isinstance(v, dict) and isinstance(out[nk], dict):
                    added = sorted(v.keys() - out[nk].keys())
                    out[nk] = {**v, **out[nk]}
                    DROPPED.append(f"{where}: {k} merged into {nk} (added {added})")
                else:
                    DROPPED.append(f"{where}: {k} (kept {nk}; {'same' if out[nk] == v else 'different'} value)")
            else:
                out[nk] = v
        return out
    if isinstance(o, list):
        return [rewrite(v, where) for v in o]
    return sub(o) if isinstance(o, str) else o


def main() -> None:
    dry = "--dry-run" in sys.argv
    plan = []
    for p in sorted(COMPARISON_RESULTS_DIR.glob("*.json")):
        text = p.read_text()
        n = len(RX.findall(text))
        if n:
            new = json.dumps(rewrite(json.loads(text), p.name), ensure_ascii=False,
                             indent=2 if text.lstrip().startswith("{\n") else None)
            plan.append((f"{p.relative_to(INTERNAL_DATA)}: {n}", lambda p=p, new=new: p.write_text(new + "\n")))
    for kind in ("text", "timing"):
        for d in sorted((INTERNAL_DATA / kind / "BB").glob("*/*/*")):
            if d.is_dir() and d.name in ALIAS:
                target = d.with_name(ALIAS[d.name])
                if not target.exists():
                    plan.append((f"{d.relative_to(INTERNAL_DATA)} -> {target.name}", lambda d=d, t=target: d.rename(t)))
                    continue
                # both there (samples fetched under each id): move over what only the old one has
                moves, same, differ = [], 0, []
                for f in sorted(p for p in d.rglob("*") if p.is_file()):
                    t = target / f.relative_to(d)
                    if not t.exists():
                        moves.append((f, t))
                    elif t.read_bytes() == f.read_bytes():
                        same += 1
                    else:
                        differ.append(str(f.relative_to(d)))
                if differ:
                    DROPPED.append(f"{d.relative_to(INTERNAL_DATA)}: kept {target.name}'s copy of {len(differ)} file(s) that differ: {differ[:3]}")

                def merge(d=d, moves=moves):
                    for f, t in moves:
                        t.parent.mkdir(parents=True, exist_ok=True)
                        f.rename(t)
                    for p in sorted(d.rglob("*"), reverse=True):
                        p.unlink() if p.is_file() else p.rmdir()
                    d.rmdir()
                plan.append((f"{d.relative_to(INTERNAL_DATA)} -> {target.name} (merged: {len(moves)} moved, "
                             f"{same} identical, {len(differ)} kept from {target.name})", merge))
    cross = DATA / "version-crossref.json"
    text = cross.read_text()
    new = re.sub(r'("dbt": ")([A-Z0-9]+)(")', lambda m: m.group(1) + ALIAS.get(m.group(2), m.group(2)) + m.group(3), text)
    if new != text:
        plan.append((f"data/{cross.name}", lambda: cross.write_text(new)))
    for label, _ in plan:
        print(f"[migrate] {label}")
    for d in DROPPED:
        print(f"[migrate]   dropped {d}")
    if not dry:
        for _, do in plan:
            do()
    print(f"[migrate] {len(plan)} change(s){' (dry run)' if dry else ''}")


if __name__ == "__main__":
    main()
