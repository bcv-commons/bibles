# `dbt/_vrs/index.json` — per-edition versification fingerprint

`https://cdn.bibel.wiki/dbt/_vrs/index.json`

Per language (2026-10-26): `https://cdn.bibel.wiki/catalog/<iso[0]>/<iso>/versification.json`
(e.g. `catalog/e/eng/versification.json`, next to that language's
[`books.json`](catalog-books.md)). Same keys and shape (`l`, `nt`, `ot`, `assumed`, and the
same top-level fields such as `vrs_base`, `map_base`, `sentinels`), holding only that
language's editions; fetch it instead of the combined file (263 KB). helloAO, PKF and eBible
keys are filed under the edition's language. The combined file stays published until its
clients have moved.

Classifies every DBT (and helloAO/eBible) text edition into one of the
standard schemes (`eng`/`org`/`orgw`/`rso`/`lxx`/`vul`/`catm`), fingerprinted
from cheap structural + diagnostic-verse-count signals — not a download of
the whole text. See `pipeline/core/fingerprint_versification.py`'s
docstring for the exact method.

## Shape

```json
{
  "l": {"bul/BULCBV": "org", "eng/ENGKJV": "eng", "helloao:BSB": "eng"},
  "schemes": [...],
  "sentinels": {...},
  "map_base": "...",
  "maps": [...],
  "assumed": {"helloao:GHT": "nt_only", "helloao:aaz_ubb": "no_psalm_evidence"},
  "assumed_reasons": {"nt_only": "...", "no_psalm_evidence": "...", ...}
}
```

`l` maps `iso/abbr` (DBT), `helloao:<id>`/`ebible:<id>` or `pkf:<collection id>`
(e.g. `pkf:aai_C01`, the `.pkf` file name without its hash) to a scheme name.
Cross-reference against [`_vrs/map/<scheme>-to-eng.json`](vrs-maps.md) for
the actual verse-level crosswalk once you know an edition's scheme.

`assumed` (added 2026-10-09) lists the keys of `l` whose label is a default or rests
on partial evidence, each with a reason explained in `assumed_reasons`:

| Reason | Meaning |
|---|---|
| `nt_only` | New Testament only; labelled `eng`, Tanakh numbering unknown |
| `no_psalm_evidence` | no Psalm probe data; labelled `eng` by default |
| `ebible_direct` | eBible text not mirrored in helloAO; labelled `eng` by default |
| `tiebreaker_unconfirmed` | family known from the Psalms, deciding chapter (MAL 4, HAG 1) not confirmed |
| `book_order_only` | `rso` from Byzantine book order alone |
| `near_match` | PKF custom `.vrs` within 5 chapters of the scheme; the differing chapters are in `irregular.json` |

Every label not in `assumed` is backed by probe evidence. Treat an assumed label as
"not checked": prefer the text's own verse numbers, and say so. On 2026-10-28 there
were 2,717 assumed entries (2,576 `nt_only`, 98 `no_psalm_evidence`, 36 `near_match`,
7 `ebible_direct`), all labelled `eng` except one `near_match` (`pkf:dbq_C01`, `org`).

## New Testament: `nt` and `nt-variants.json` (added 2026-10-09)

`l` describes the Tanakh and, unless the key has an `nt` entry, the New Testament
too. New Testament numbering varies on its own, so an edition can have an `nt` entry:

```json
"nt": { "pkf:abx_C01": { "variants": ["3JN1-14", "REV12-17"], "profile": "kjv" },
        "pkf:xyz_C01": { "variants": ["2CO13-13"], "unexplained": ["1CO 5"] } },
"nt_variants": "nt-variants.json"
```

- `variants`: the New Testament numbering variants the edition follows, named
  `<BOOK><chapter>-<last verse>`. They're the renumbering tests TVTMS defines (e.g.
  Revelation 12 ending at 17 instead of 18), each mapped to `eng.vrs` in
  `map_base` + `nt_variants` (`_vrs/map/nt-variants.json`). A few TVTMS doesn't define
  are added by hand from [`data/nt-variants-extra.toml`](../data/nt-variants-extra.toml),
  with the evidence, and carry `source`. The first is `GAL4-32` (2026-11-29, asked by
  lexeme-aligner, found by bcv-query): the Salkinson-Ginsburg Hebrew NT (`helloao:heb_scg`)
  makes the inquit of GAL 4:27 ("for it is written") a verse of its own, so the quotation
  is its 4:28 and the chapter has 32 verses.

  A row maps the edition's verse `s` to the `eng.vrs` verse(s) `t`. Where two rows map to
  the same `eng.vrs` verse, the first is the main pairing, the one a one-to-one alignment
  keeps: in `GAL4-32`, edition 4:28 (the quotation) before 4:27 (the inquit), both to
  `eng` 4:27.
- `profile`: a name for a common set of variants, listed in that file's `profiles`. The
  same thing as the variants, for grouping:

  | Profile | Variants | Editions (2026-10-28) |
  |---|---|---|
  | `nrsv` | `2CO13-13` | 603 |
  | `niv` | `REV12-17` (12:18 starts 13:1) | 513 |
  | `kjv` | `3JN1-14`, `REV12-17` | 172 |
  | `greek` | `2CO13-13`, `ACT19-40` (NA/UBS) | 128 |
  | `esv` | `REV12-17esv` (12:18's text ends 12:17) | 72 |

  The other 456 entries have a variant list without a profile, most often with
  `JHN7-52` (John 7:53 absent or merged into 8:1), which is a missing passage rather
  than a numbering tradition.
- `unexplained`: chapters whose length matches no scheme and no variant, usually text
  missing from that edition. Information only: number them as `eng` does.

Client rule: for a key with an `nt` entry, take New Testament rows from its variants
(identity elsewhere) and ignore the New Testament rows of the `l` scheme's map. A key
without one has an `eng` New Testament, or none we could test (a Tanakh-only text
or an edition we couldn't probe).

Since 2026-10-12 every edition whose New Testament differs from `eng` has an entry, even
when its scheme's map already covers the difference (an `orgw` edition with the Greek
numbering of 2CO 13 and ACT 19, e.g. `helloao:fra_lsg`, now has `"profile": "greek"`).
Before, those editions had no entry and relied on the scheme map's New Testament rows,
which was wrong for `vul` (its map has no New Testament rows) and incomplete for `rso`
(no `ROM16-24`). So `nt` alone now gives an edition's New Testament numbering.

How it's found: for PKF collections, from their `.vrs` files (every chapter); for DBT and
helloAO editions, by probing the last verse of each chapter a variant tests: the 15 TVTMS
tests, and GAL 4 since 2026-11-29 (`pipeline/core/nt_probes.py`; a rerun probes only the
chapters an edition's cache entry lacks). Revelation 12 with 17 verses is told apart (KJV/NIV vs
ESV) by the lengths of 12:17 and 13:1. As of 2026-10-28, 1,944 editions have an `nt`
entry: 930 DBT, 760 helloAO, 254 PKF. An edition with fewer than 8 of the tested
chapters (a partial New Testament) gets none; 53 DBT editions couldn't be probed
(44 refused with 403, 9 failing on a chapter). Chapters outside the tested ones aren't probed
for DBT and helloAO, so their `unexplained` lists are from those chapters only.

## Tanakh: `ot` and `ot-variants.json` (added 2026-10-16)

A scheme's map holds one layout per chapter, but in a few blocks the editions sharing a
scheme disagree, so any single choice is wrong for some of them. Probing all 35 `orgw`
editions found five layouts of Job 38-41, two of Ecclesiastes 11-12 and two of Hosea
13-14. These are variants in `_vrs/map/ot-variants.json` (`map_base` + `ot_variants`), the
way `nt-variants.json` works for the New Testament:

```json
"ot": { "helloao:ces_bkr": { "variants": ["HOS-eng", "JOB-ces"] },
        "ace/ACEIBS": { "variants": ["JOB-eng"] },
        "helloao:fra_lsg": { "variants": ["ECC-lsg", "HOS-eng"] } },
"ot_variants": "ot-variants.json"
```

| Variant | Block | Layout (last verses) | Editions (examples, text-checked) |
|---|---|---|---|
| `JOB-lsg` | JOB 38-41 | 38/38/28/25 (Louis Segond) | fra_lsg, swe_fol, nld_nbg, dan_det, ... (orgw base) |
| `JOB-eng` | JOB 38-41 | 41/30/24/34 (English) | ACEIBS, DTPBSM, GORLAI, MADIBS, MINLAI, TIHBSM, ZLMTMV |
| `JOB-heb` | JOB 38-41 | 41/30/32/26 (Hebrew) | org |
| `JOB-ces` | JOB 38-41 | 41/35/28/25 | ces_bkr, CESK13 |
| `JOB-bel` | JOB 38-41 | 41/35/27/26 | bel_jfc, RMLNEW, RMLNVC |
| `JOB-hun` | JOB 38-41 | 38/38/19/34 | HUNK90 |
| `ECC-eng` / `ECC-lsg` | ECC 11-12 | 10/14 / 8/16 | most orgw / fra_lsg, FRNTLS, BAMLSB, SAGBIV, HUNK90 |
| `HOS-heb` / `HOS-eng` | HOS 13-14 | 15/10 / 16/9 | most orgw / fra_lsg, FRNTLS, BAMLSB, SAGBIV, ces_bkr, CESK13 |

Each variant lists its block's chapter lengths (`chapters`, used to detect it), and rows for
the whole block: `s` the edition's verse, `t` the eng verse(s), `o` the org (Hebrew) verse;
a verse with no row keeps its number in both.

Unlike `nt`, an `ot` entry lists a variant only where the edition **differs from its own
`l` scheme's shape** (the scheme maps already cover the rest). A block that differs but
matches no variant is listed under `unexplained`, e.g. `"JOB 38-41: 41/33/24/34"`.

Client rule: for a key with an `ot` entry, take each listed variant's block from the variant
(rows to eng, or to org); everywhere else use the `l` scheme's map. For a key without one,
the scheme map is right as far as we know.

How it's found: DBT and helloAO editions by probing the last verse of each block chapter
(`pipeline/core/ot_probes.py`); PKF collections from their `.vrs` files. `orgw`'s own map
and `orgw.vrs` follow the majority layout in each block (Job: Segond; Ecclesiastes:
English; Hosea: Hebrew).

## DBT New-Testament-only editions (added 2026-10-09)

DBT editions without Psalms used to be left out of `l`. The 1,480 with a New Testament
text fileset are now in, labelled `eng` and listed in `assumed` as `nt_only` (their Old
Testament numbering is unknown), with an `nt` entry where their New Testament differs.
Audio-only editions (no text to probe) are still left out.

## PKF collections (added 2026-10-09)

A PKF collection is labelled from its manifest's declared `vrs`: a scheme name (`eng`,
`org`, `rso`) as is, or a custom Paratext `.vrs` file (`pkf/_vrs/<hash>.vrs`) matched
against our schemes, testament by testament. These files record what the translation
contains, so a partly translated chapter is shorter; that alone doesn't count against a
scheme (it's listed as unexplained in `irregular.json`). A file without an Old
Testament is labelled from its New Testament and listed in `assumed` as `nt_only`.

## Coverage is partial, and that's stated honestly, not hidden

Only editions where classification succeeded appear in `l` — an edition
missing from this file hasn't necessarily been checked, it may just be
unclassified yet (as of 2026-10-28: 231 of 441 DBT text filesets with
Psalms are classified; the other 210 still need Psalm probes, fetched with
`make versification ARGS="--fetch"`).

## Known-fixed bug (2026-09-04): don't trust Byzantine NT book order alone

Earlier builds of this index short-circuited on Byzantine NT book order,
returning `rso` without checking real Psalm-numbering evidence — wrong
for any edition with Byzantine ordering but genuinely Masoretic-numbered
Psalms (confirmed real case: `bul/BULCBV`, corrected `rso` → `org`,
verified directly against live DBT content). Fixed — `rso` is now only
returned when Byzantine order is *also* corroborated by real LXX-numbered
Psalm evidence. If you cached a scheme value from before this date for a
Byzantine-order edition, re-fetch it.

## helloAO editions: `undetermined` vs `eng` (2026-10-06)

A helloAO edition is labelled from its Psalm-numbering probes (PS117, PS51)
and tiebreakers (1SA 17, 1KI 4, HAG 1, MAL 4). Where helloAO doesn't have
those chapters, the probe can't decide, and the label is one of two cases:

- **No Psalm evidence at all** (the 98 editions with no PS117 data): the
  index labels these `eng`. This is a default, not a finding. Treat `eng`
  as "not checked" for these editions; they're listed in `assumed` as
  `no_psalm_evidence`.
- **Psalm evidence exists but a tiebreaker is missing** (`ukr_npu`, the only
  such edition): the label is `undetermined`. The index used to write `eng`
  here, which contradicted the Psalm evidence. Fixed 2026-10-06.

If the index says `undetermined`, a client should use the verse numbers the
text gives and state that no scheme was determined. Don't assume a scheme.

## Rebuilds are reproducible without `--fetch` (fixed 2026-10-09)

A probe that DBT answers with "no such chapter" (404, or no verse text) is now cached
as a `.absent` marker next to the probe files, not just left uncached. Before this, a
rebuild without `--fetch` lost 7 correct `org` labels (`bul/BULCBV` and six others):
their catalog lists a 4th Malachi chapter, DBT confirmed it doesn't exist (so `org`,
not `orgw`), but only positive results were cached. A network error or a 403 is never
recorded as absent.
