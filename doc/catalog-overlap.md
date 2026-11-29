# `catalog-overlap.json`

`https://cdn.bibel.wiki/catalog/overlap.json`

Per language (2026-10-26): `https://cdn.bibel.wiki/catalog/<iso[0]>/<iso>/overlap.json`
(e.g. `catalog/e/eng/overlap.json`, next to that language's [`books.json`](catalog-books.md)). Same
keys and shape, holding only that language's entries (and the same `priority`, `audio_source`, `probes`); most clients need one to a few
languages, so fetch these instead of the combined file (205 KB). The combined file stays
published until its clients have moved.

The verified relationship data between sources, wherever more than one has
content for a language. Every comparison here is a **real text
comparison**, not a guess or a naming-convention inference — see
[`sources.md`](sources.md) for what's actually being compared.

Only covers `(iso, canon)` pairs where at least one id was actually
fetched and checked. If `catalog-index.json` lists a source for a
language but this file has nothing for that `(iso, canon)` at all, it
means that language had only one known candidate anywhere — nothing
existed to compare it against, so no fetch was even attempted; check
[`catalog-index.json`](catalog-index.md) for coarse per-source existence
instead (this is a deliberate exclusion, not a gap — see "What's excluded"
below). As of 2026-07-28, `catalog-index.json`'s "d" (DBT) source is
guaranteed to mean independently fetchable text of its own — DBT catalog
rows that are just pointers to another source's text no longer count — so
"catalog-index.json lists 2 sources but catalog-overlap.json has nothing"
should no longer happen; if it does, that's a real bug, not this by-design
exclusion (see `catalog-index.md`).

Published as **clusters of genuinely distinct options**, not a raw
comparison matrix. A language with 7 DBT versions and 8 helloAO
translations doesn't mean 15 confusing, overlapping entries — items
verified identical (score == 1.0, real text comparison, never guessed) are
grouped into one cluster; everything else gets its own entry with a single
"closest relative" and a taxonomy category explaining *why* it's separate,
instead of a wall of raw scores against every other version.

Built from **five** comparison legs, not just cross-source ones: PKF-vs-DBT,
helloAO-vs-DBT, PKF-vs-helloAO, and two same-source legs — DBT's own
multiple native versions against each other, and helloAO's own multiple
translations against each other. The same-source legs matter because a
single source can independently publish more than one edition of the same
underlying translation (e.g. DBT's `ENGWEB`/`ENGWWH`, which are an exact
duplicate of each other) — without comparing a source against itself, a
bare singleton from that source got no "closest relative" reference at all,
even when one existed (e.g. `spa`'s `SPAERV`, whose closest relative is
DBT's own `SPAWTC`; see the example below).

## Shape

```json
{
  "schema_version": 2,
  "generated_at": "...",
  "probes": {"nt": ["REV15"], "ot": ["PSA117", "PSA51"]},
  "priority": ["pkf", "helloao", "dbt", "openbible", "ebible", "crosswire", "door43", "inscript"],
  "audio_source": "dbt",
  "pending_openbible_coverage": 246,
  "entries": {
    "aai:nt": [
      {"ids": ["d:AAIWBT", "h:aai_wbt", "p:AAIPKF"], "pkf_ref": "aai_C01.Dv3gvNPV.pkf"}
    ],
    "spa:nt": [
      {"ids": ["d:SPNR02", "h:spa_r09"]},
      {"ids": ["d:SPAERV"], "likely": "orthography_convention", "closest": "d:SPAWTC", "score": 0.9966},
      {"ids": ["d:SPARVC"], "likely": "dialect_variant", "closest": "h:spa_v2p", "score": 0.9457},
      {"ids": ["h:spa_onbv"], "likely": "distinct_translation", "closest": "d:SPANTV", "score": 0.7234}
    ]
  }
}
```

`pending_openbible_coverage` (added 2026-09-19) — same field, same real
count, as [`catalog-index.json`](catalog-index.md)'s — how many more
Biblica text projects exist but have no cluster here yet, purely because
they lack a resolved yaapi.bible abbreviation to publish an `o:` id
under.

`d:SPAERV`'s `closest` (`d:SPAWTC`) comes from the DBT-vs-DBT same-source
leg, with no other source involved at all. The two were one cluster until
2026-10-16, when the extra-chapter check (see "Identical means identical on
more than one chapter" below) found they differ. `d:SPARVC` ("Reina Valera
1909") is the case a client originally flagged: it now shows a
`dialect_variant` relationship to another Reina-Valera edition.

## Row format (revised 2026-07-28 for compactness)

`entries["<iso>:<canon>"] = [cluster, cluster, ...]` — grouped by language
and testament so a language with many clusters (e.g. `eng`/`nt` has 60+)
doesn't repeat the same two strings on every row.

- **`iso`** — ISO 639-3 language code, same as `catalog-index.json`.
- **`canon`** — always plain `nt`/`ot`, **never** `ntp`/`otp` — this is
  different from `catalog-index.json`, which does distinguish Portions
  (`ntp`/`otp`) from full coverage. The Portions/full distinction doesn't
  matter for TEXT COMPARISON purposes (the same probe chapter is used
  either way), so it's deliberately collapsed here. If you're
  cross-referencing both files for the same language, don't expect the
  canon label to match exactly — check both `nt` and `ntp` (or `ot`/`otp`)
  in the index against this file's plain `nt`/`ot` key.
- **`cluster.ids`** — every id in this cluster, always source-prefixed with
  a single letter — `d:` (DBT), `h:` (helloAO), `p:` (PKF), `o:`
  (openbible/Biblica, added 2026-09-16), `e:` (eBible.org editions we republish,
  the eBible translation id, e.g. `e:engoebus`; added 2026-10-15), `c:` (CrossWire modules we republish, the
  module name, e.g. `c:GreVamvas`; added 2026-10-21), `g:` (Door43 repos we republish, the repo
  name, e.g. `g:hi_glt`; added 2026-10-22), `s:` (the Digital Bible Society's inScript
editions, the DBS id, e.g. `s:SINNRV`; added 2026-11-23) — matching `catalog-index.json`'s
  own source-code convention, never a bare id. **`o:` is the yaapi.bible
  edition abbreviation (e.g. `o:MGJ`), not Biblica's own raw project id**
  (changed 2026-09-19 — publishing the hex project id directly was judged
  a bad long-term precedent, since a client depending on it makes
  migrating away later costly). Only clusters for Biblica projects with a
  resolved abbreviation exist here at all — see `catalog-index.json`'s
  `pending_openbible_coverage` field for how many more exist but aren't
  published under a client-facing id yet. Checked directly: there's no
  collision across DBT/PKF-minted/helloAO/openbible id spaces today, but
  nothing structurally guarantees that stays true forever, so a bare id
  is never published as unambiguous on its own. Each id here is the
  source's own **real, queryable identifier** — never a borrowed display
  label — with one deliberate
  exception: `p:<ISO>PKF` is always a *minted* label (PKF has no natural
  per-language id of its own), so the real fetchable reference for it is
  `pkf_ref` (the `.pkf` collection's file name under `pkf/<iso>/`), present on any
  cluster containing a `p:`
  member.
- **No `default` field.** A multi-id cluster used to carry a computed
  `default` (the highest-priority source present, per `priority` below) —
  removed 2026-07-28. Any client that wants a single preferred id can
  derive it in one line from `priority` + `ids` themselves; publishing a
  field for something every client can trivially compute added a field to
  every multi-id cluster for no real benefit. `priority` is unchanged and
  is the authoritative place this convention lives — **apply it yourself**:
  sort `ids` by each id's source position in `priority` and take the first.
- **`cluster.likely` / `closest` / `score`** — only present for
  non-identical single-member clusters. `closest` is the single most
  informative relationship this item has (highest score among whatever
  was actually compared — not always vs. DBT; e.g. a PKF item's closest
  relative could be a helloAO translation instead, or a DBT item's closest
  relative could be another DBT version, via the same-source leg). `likely`
  is either the fine-grained taxonomy (`orthography_convention` /
  `phonemic_distinction` / `dialect_variant` / `source_duplication` /
  `distinct_translation` / `single_pair_dominant_ambiguous` (one repeated
  substitution pair explains the difference, but it isn't known whether it's
  an encoding artifact or a real distinction) — computed per language/pair by a diagnosis pass,
  see `pipeline/research/`) or, where no diagnosis has run for that
  specific relationship, the coarser score-bucket tier (`near_identical`
  ≥0.98 / `uncertain` ≥0.5 / `distinct` <0.5). A singleton with none of
  these three fields means: confirmed fetched with real content, but no
  comparison partner existed to score it against (see `wlo`'s
  `h:wlo_wbt` below) — distinct from `r: false` (next).
- **`cluster.r`** — only present, and only ever `false`, on a singleton
  where the id's text could not be fetched — never present when the id
  *was* successfully fetched (whether compared or left an isolated
  singleton for lack of a partner). Added 2026-07-28 after a client caught
  a real ambiguity: without this field, a bare `{"ids": [...]}` row didn't
  say whether that edition was actually fine (just nothing to compare
  against) or currently broken. See `pipeline/comparison/verify_samples.py`
  and the worked example below.
- **`cluster.confirmed_removed`** — only present alongside `r: false`, for
  an id `verify_samples.py` positively re-verified as gone (previously had
  real, locally-sampled content; now confirmed dead via a live re-check) —
  as opposed to a plain `r: false` with no `confirmed_removed`, which just
  means "failed this run" and may be transient (`compare_all.py` retries
  these automatically next run). Rare: no row carries it in the
  2026-10-26 file (`BENBIB`, the case below, now has a plain `r: false`) —
  deliberately NOT abbreviated further, unlike `r`: at
  this frequency, shortening it saves under 30 bytes total while making an
  already-rare, important flag needlessly cryptic. `ids`/`likely`/`closest`/
  `score` are the same way — their own *values* average 12-20 characters,
  so shrinking a 6-7 character key barely moves the needle, and a bare
  single letter (`l`/`c`) would read ambiguously next to a field like
  `confirmed_removed`.

## What's excluded: never-attempted single-candidate ids

If an `(iso, canon)` had exactly one known candidate anywhere (across
DBT+PKF+helloAO combined) — nothing to compare it against — `compare_all.py`
skips fetching it at all, and it gets **no row in this file whatsoever**.
This is not a gap: `catalog-index.json` already tells you a source has
*something* for that language, and checking reachability for an id with
zero possible comparison partners produces no information beyond "yes,
one edition exists" — which the index already gives you. Before 2026-07-28
these were published as bare `{"ids": [...]}` placeholder rows anyway; they
made up 1775 of 4222 rows (42%) for zero benefit and were removed.

A closely related, previously real gap (fixed 2026-07-28): some DBT
catalog rows are external-source *pointers* (their text tag references
helloAO's or eBible's text rather than hosting DBT's own) — these used to
make `catalog-index.json` overcount, showing e.g. "2 sources" for a
language where DBT's own listing contributed nothing independently
comparable, so this file correctly excluded it entirely while the index
looked like it should have something. `catalog-index.json`'s `dbt_rows()`
now applies the same `resolve_fileset()` check this pipeline uses, so a
"d" in the index is a genuine guarantee of independently fetchable text —
see `catalog-index.md`.

This is a genuinely different case from a bare row that IS still published
— see the worked example below.

## Worked example: a confirmed-broken edition next to a confirmed-fine one

A client (2026-07-28) flagged `wlo` (Wolio): both its only two known
editions, `dbt:WLOWTG` and `helloao:wlo_wbt`, showed as bare `{"ids": [...]}`
rows with no way to tell which one (if either) was actually usable. The
real cause: `dbt:WLOWTG`'s live fetch fails (a persistent 404, confirmed by
hand), so `helloao:wlo_wbt` — otherwise its only possible comparison
partner — has nothing to compare against either. Now:

```json
"wlo:nt": [
  {"ids": ["d:WLOWTG"], "r": false},
  {"ids": ["h:wlo_wbt"]}
]
```

`d:WLOWTG`'s `r: false` says plainly "this one doesn't work right now."
`h:wlo_wbt` carrying no such field says the opposite — it fetched fine,
there's just no sibling to compare it against. Both rows are still
published (unlike the never-attempted case above) precisely because both
carry real, positively-confirmed information: one edition is broken, the
other is confirmed real and fetchable.

## Why the NT and the Tanakh can disagree about the same-looking editions

A client flagged what looked like a bug: `BSB`/`AAB`/`eng_msb` cluster
together in the NT but not in the Tanakh (this specific case is now fixed — see below),
and asked why other same-named-looking groups (WEB, Wycliffe Modern) don't
always merge consistently across both canons either. Two of the three
patterns behind that report are permanent, by-design behavior, not bugs —
worth knowing before assuming a mismatch is an error:

- **The NT and the Tanakh are separately probed and separately clustered.** Every
  relationship in this file comes from comparing one specific chapter
  (`probes` above) — a real match in the NT says nothing about the Tanakh, and vice
  versa. Two ids can be an exact NT duplicate and a genuinely different Tanakh
  edition at the same time (e.g. `arb`: DBT's `ARBVDV` and helloAO's
  `arb_vdv` are one cluster in the NT but score 0.9995 in the Tanakh — a real
  difference in the underlying editions, not a comparison error). Don't
  assume a merge (or a `likely`/`closest` value) in one canon implies
  anything about the other.
- **The 1.0 merge threshold is exact, never inferred.** A score of 0.997 is
  not "close enough" — it stays a separate entry with a `near_identical`
  relationship instead of being folded into the matching cluster. This is
  deliberate: identity here means *verified byte-for-byte equal after
  normalization*, not "a human would call these the same edition." Expect
  to see near-duplicate pairs sitting just outside a cluster they look like
  they should be in.
- **`closest` is the single highest-scoring relationship actually found, not
  the best same-named-family match.** If an edition doesn't score highly
  against anything, `closest` can point to a completely differently-named
  edition that simply scored higher than the "obvious" sibling (e.g. DBT's
  `ENGNLV`'s NT `closest` is helloAO's `AAB`, at only 0.60 — `ENGNLV` isn't
  a strong match for anything in this dataset). A low or
  unexpected-looking `closest` usually means genuinely low similarity was
  found everywhere, not a data error.

The `BSB`/`AAB`/`eng_msb` case itself *was* a real, now-fixed gap: the
helloAO-vs-helloAO same-source leg had never been run for the Tanakh at all, so Tanakh
singletons fell back to weaker cross-source signals instead of the direct
same-source comparison. All helloAO-vs-helloAO and DBT-vs-DBT comparisons
now cover both canons.

## Two shades of `r: false`

A catalog-known DBT id that's never been positively confirmed reachable
(e.g. `AUSWBT` in the Tanakh, which 404s every time it's tried) gets a bare placeholder
row with `r: false` and no `confirmed_removed` — "we know the catalog
lists this, but we've never gotten real content from it, and this run
failed too." A different case, caught by a client (2026-07-23): `BENBIB`
(Bengali) had been verified byte-identical to `BNGDIP` from a real,
locally-sampled fetch — then went offline on DBT's side sometime after
that sample was taken, while comparisons kept trusting the (now-stale)
cached sample and continued reporting it as a live, verified duplicate.
`pipeline/comparison/verify_samples.py` re-checks a previously-sampled id
against DBT's live API; if confirmed dead, it prunes the stale sample and
marks the id `r: false, confirmed_removed: true` — a stronger, positive
statement than a plain `ids_failed` entry ("this specific edition was
verified real, and has since been verified gone," not just "didn't work
this run, might be transient"). An earlier version of this pipeline fully
excluded confirmed-removed ids instead of showing them — changed after the
same 2026-07-28 `wlo` feedback that added `r` in the first place: silently
vanishing a once-real id is just as uninformative as an unmarked bare row,
for the same reason. Run `verify_samples.py --id <ID>` to (re-)check
whether a specific id has gone offline.

## Why a Tanakh comparison might use PSA 51 instead of PSA 117

A client (2026-07-28) reported `cpy_wbt` (helloAO) as a false-positive
unreachable id for the Tanakh — checked directly, its PSA 117 endpoint returns a
real 200 response with `"content": [], "numberOfVerses": 0`: this specific
translation genuinely has an empty PSA 117 chapter, not a broken endpoint.
PKF's own manifest for `cpy` independently confirms the same pattern — its
Tanakh coverage lists PSA verses "5,22,40,51,89,91,103,119,148" (no 117, but
51 is there). PSA 117 (2 verses) has always been documented as having weak
discriminating power; `compare_all.py` now automatically retries an entire
Tanakh `(iso, canon)` group with PSA 51 whenever the primary PSA 117 probe
leaves any id unfetched, and adopts the PSA 51 result only if it fetches
strictly more ids than PSA 117 did — always for the WHOLE group at once,
never per-id, since comparing one id's PSA 117 text against another id's
PSA 51 text would be meaningless. This generalizes what was previously a
narrow, 4-language-only refinement (`pkf-dbt-comparison-ot-psa51.json`,
still separately preserved — see `generate_catalog_overlap.py`'s
`apply_psa51_refinement()`) to the whole pipeline.

**Changed 2026-10-22:** a group now keeps its own probe (REV 15 / PSA 117) whenever at
least two of its ids have that chapter, and moves to a fallback only when fewer do. An id
that still has no text is compared on the first fallback chapter it has (then TIT 1 for the
NT), against every id that has that chapter too; both sides of a pair are always compared on
the same chapter. Before, any fallback that fetched more ids won, so adding one partial
edition (most of Door43's `g:` editions have no Revelation) moved a whole group to MRK 1 and
re-scored every pair in it. Groups already compared keep their recorded probe until they are
compared again.

## Top-level fields

- **`schema_version`** (added 2026-08-26) — an integer, bumped only on a
  breaking change to `entries`'/cluster shape, never on data changes (new
  languages, new clusters, score changes never bump it). Currently `2`:
  the 2026-07-28 migration to this object-keyed-by-`"iso:canon"` shape
  (see "Row format" above) predates this field and counts as the version-2
  break — a consumer built against the pre-2026-07-28 array-of-triples
  shape hit a silent `TypeError` destructuring `entries` with no way to
  detect the change short of diffing this doc. Check this field before
  parsing if you want to fail loudly on a future shape change instead.
- **`probes`** — which chapter(s) each comparison was actually based on.
  The Tanakh has two: `PSA117` (short, 2 verses, the default) and `PSA51` (longer,
  used automatically whenever PSA117 leaves any id in a group unfetched —
  see above; a 2-verse chapter has weak discriminating power and, as
  discovered 2026-07-28, sometimes genuinely has zero verses in a specific
  translation).
- **`priority`** — see [`sources.md`](sources.md). The convention a client
  should apply themselves to pick one preferred id from a multi-id
  cluster (no `default` field is published — see "Row format" above);
  every id is still listed in `ids` regardless of priority.
- **`audio_source`** — currently always `"dbt"` (see
  [`sources.md`](sources.md)).

## Identical means identical on more than one chapter (added 2026-10-16)

A cluster (score 1.0) used to rest on one probe chapter per testament. One chapter isn't
enough: the Open English Bible's US and Commonwealth spelling editions are identical on
Jonah 1 but differ in 180 Tanakh verses (savor/savour, plow/plough); the KJV
printings ENGKJV / eng_kjv / eng_cpb were identical on Revelation 15 but differ on Mark 1.
So every pair scoring 1.0 is now compared on further chapters both editions have
(`pipeline/comparison/confirm_identical.py`: GEN 1, PSA 51, RUT 1 / MRK 1, JHN 3, REV 15)
and stays a cluster only if all are identical too; otherwise it gets the lowest score and is
diagnosed on the chapter where it differs. In the 2026-10-16 run: 1,527 pairs confirmed,
269 not identical after all (177 published clusters split), 94 with no further chapter in
common (kept, since nothing contradicts them).

Known mislabel: the Open English Bible's two editions in the Tanakh are labelled
`phonemic_distinction`. Their probe chapter (Jonah 1) differs only in quote style ("…"
vs ‘…’), and a single quote can't be told from an apostrophe letter. They are correctly
separate entries; the label should read `orthography_convention`, as in the New Testament.

## Format notes

The published file is minified (no whitespace) — pretty-print it yourself
if reading by hand. Source prefixes in `ids`/`closest` are single letters
(`d`/`h`/`p`/`o`/`e`/`c`/`g`), not the full source name — see "Row format" above.
