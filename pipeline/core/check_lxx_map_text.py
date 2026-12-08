#!/usr/bin/env python3
"""Check lxx-to-eng.json on the words: does each Greek verse say what its English verse says?

lxx.vrs is Brenton's Greek text (helloAO grc_bre). TVTMS describes other Greek editions too, and
a chapter read from the wrong column is shifted while every reference in it stays valid, so shape
checks don't see it (bcv-query found 22 such chapters, 2026-12-08). This learns which English
words go with which Greek words from the mapped verses themselves (IBM model 1, word beginnings,
BSB as the English text), then looks for verses whose words fit another English verse of the same
book clearly better than the mapped one. One such verse is usually a formula ("the LORD spoke to
Moses"); several in a chapter are a wrong map.

Exits 1 when a chapter has MIN_VERSES such verses, and MIN_SHARE of its verses, outside KNOWN.
Not covered: the deuterocanon and Greek Esther (BSB has no text for them).

Usage: python3 check_lxx_map_text.py [--map FILE]   (texts are cached in internal-data/downloads/)
"""
import argparse
import collections
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from paths import DOWNLOADS, EXPORT  # noqa: E402

GREEK, ENGLISH = "grc_bre", "BSB"
CACHE = DOWNLOADS / "helloao-complete"
MIN_VERSES, MIN_SHARE = 2, 0.08
# Looked at and left: passages the Greek orders differently, not expressed verse by verse.
KNOWN = {"EXO 37", "EXO 38"}


def load(tid: str) -> dict[str, set[str]]:
    """{"GEN 1:1": word beginnings} of a helloAO translation."""
    path = CACHE / f"{tid}.json"
    if not path.exists():
        r = requests.get(f"https://bible.helloao.org/api/{tid}/complete.json", timeout=120)
        r.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.content)
    out: dict[str, set[str]] = {}
    for book in json.loads(path.read_text(encoding="utf-8"))["books"]:
        for c in book["chapters"]:
            for x in c["chapter"]["content"]:
                if x["type"] != "verse":
                    continue
                text = " ".join(p if isinstance(p, str) else p.get("text", "") for p in x["content"])
                text = "".join(k for k in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(k))
                ref = f"{book['id']} {c['chapter']['number']}:{x['number']}"
                out[ref] = {w[:6] for w in re.findall(r"[^\W\d_]+", text)}
    return out


def english_ref(ref: str, rows: dict[str, str]) -> str:
    """The mapped English verse; without a row, the same number under English's book code."""
    if ref in rows:
        return rows[ref]
    book, cv = ref.split()
    c, v = cv.split(":")
    if book == "DAG":
        return f"DAN {cv}"
    if book == "EZR" and int(c) > 10:
        return f"NEH {int(c) - 10}:{v}"
    return ref


def learn(pairs: list[tuple[set[str], set[str]]], rounds: int = 4) -> dict[tuple[str, str], float]:
    t: dict[tuple[str, str], float] = collections.defaultdict(lambda: 1e-3)
    for _ in range(rounds):
        count, total = collections.defaultdict(float), collections.defaultdict(float)
        for greek, english in pairs:
            for w in english:
                z = sum(t[(g, w)] for g in greek)
                for g in greek if z else ():
                    p = t[(g, w)] / z
                    count[(g, w)] += p
                    total[g] += p
        t = collections.defaultdict(float, {k: v / total[k[0]] for k, v in count.items() if v / total[k[0]] > 1e-4})
    return dict(t)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--map", type=Path, default=EXPORT / "_vrs" / "map" / "lxx-to-eng.json")
    args = ap.parse_args()
    rows = {r["s"]: r["t"] for r in json.loads(args.map.read_text(encoding="utf-8"))["map"]}
    greek, english = load(GREEK), load(ENGLISH)
    target = {g: english_ref(g, rows) for g in greek}
    t = learn([(greek[g], english[e]) for g, e in target.items() if greek[g] and english.get(e)])
    df = collections.Counter(w for words in english.values() for w in words)
    idf = {w: math.log(len(english) / n) for w, n in df.items()}

    def score(g: str, e: str) -> float:
        words = english.get(e)
        if not words:
            return 0.0
        return (sum(idf[w] * min(1, 3 * max((t.get((x, w), 0) for x in greek[g]), default=0)) for w in words)
                / sum(idf[w] for w in words))

    by_book = collections.defaultdict(list)
    for e in english:
        if len(english[e]) > 7:
            by_book[e.split()[0]].append(e)
    books = {"DAG": ["DAN"], "EZR": ["EZR", "NEH"]}
    bad, verses = collections.defaultdict(list), collections.Counter()
    for g, e in target.items():
        candidates = [x for b in books.get(g.split()[0], [g.split()[0]]) for x in by_book[b]]
        if not greek[g] or not candidates:
            continue
        chapter = g.split(":")[0]
        verses[chapter] += 1
        own = score(g, e)
        if own >= 0.3:
            continue
        best = max(candidates, key=lambda x: score(g, x))
        if (s := score(g, best)) > 0.4 and s > own + 0.25:
            bad[chapter].append(f"{g} -> {e} ({own:.2f}), fits {best} ({s:.2f})")
    failed = [c for c, v in bad.items() if len(v) >= MIN_VERSES and len(v) >= MIN_SHARE * verses[c]]
    for c in sorted(failed, key=lambda c: -len(bad[c])):
        print(f"[lxx-text] {c}{' (known)' if c in KNOWN else ''}: {len(bad[c])} of {verses[c]} verses fit another verse; {bad[c][0]}")
    failed = [c for c in failed if c not in KNOWN]
    print(f"[lxx-text] {sum(verses.values())} verses in {len(verses)} chapters; {len(failed)} chapters look wrong")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
