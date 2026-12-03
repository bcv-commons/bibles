# `books.json` (per-language)

`https://cdn.bibel.wiki/catalog/<iso[0]>/<iso>/books.json`

e.g. `https://cdn.bibel.wiki/catalog/a/aai/books.json`,
`https://cdn.bibel.wiki/catalog/e/eng/books.json`

Per-language **edition metadata** — vernacular book names, license/year
attribution, script direction, and font hints — merged across DBT, PKF,
helloAO, openbible (Biblica, added 2026-09-16) and the Digital Bible Society's inScript
(`s:`, added 2026-11-23). A different axis from
[`catalog-text.md`](catalog-text.md)/[`catalog-audio.md`](catalog-audio.md)
(fileset *routing*) and [`catalog-overlap.md`](catalog-overlap.md)
(cross-source text *identity*): this file answers "what is this edition
actually called, in its own language, and what does its book list look
like" — nothing here is about which fileset to fetch or whether two
sources have the same translation.

Published **per language**, not as one combined file — this data is
heavier than the flat catalog files (PKF's per-chapter verse-count arrays
alone can run 20-70 integers per book), so bundling every language into
one file the way `catalog-index.json` does would make it far bigger than
any catalog file published so far, for data most clients only need one
language of at a time. Sharded by the language's first letter
(`<iso[0]>/<iso>/books.json`) so `/catalog/` itself doesn't end up with
~2,000 iso-named subdirectories.

## Discoverability

Not indexed anywhere else — `catalog-index.json` already tells you which
sources (`d`/`p`/`h`/`o`/`s`) have *some* content for a language; if one of those
five is listed there, its `books.json` entry exists here too (same convention
`/dbt/<iso>/media.json` already uses: fetch the per-language file
directly rather than checking a central flag first). The editions we
republish from eBible, CrossWire and Door43 (`e`/`c`/`g`) are not in this
file: their book list is the `books` field of each edition's own `_meta.json`.

## Shape

```json
{"iso":"aai","entries":{
"d:AAIWBT":{
  "n":"Tur Gewasin O Baibasit Boubun",
  "license":{"mark":"© 2009 Wycliffe Bible Translators, Inc.","spdx":null},
  "year":2009,
  "dir":"ltr",
  "books":[
    {"code":"MAT","n":"Matthew","ns":"Matthew","t":"nt","c":28}
  ]
},
"p:AAIPKF":{
  "n":"Arifama-Miniafia",
  "collection":"aai_C01",
  "license":{"license":"CC-BY-NC-ND-4.0","holder":"2009, Wycliffe Bible Translators, Inc., Orlando, FL 35862-8200 USA (","source":"https://scriptureearth.org/data/aai/sab/aai","noticeUrl":"aai/license-notice.html","spdx":["CC-BY-NC-ND-4.0"]},
  "year":2009,
  "dir":"ltr",
  "font":[{"name":"CharisSILCompact-R.DN016Jc-.ttf","url":"https://scriptureearth.org/data/aai/sab/aai/_app/immutable/assets/CharisSILCompact-R.DN016Jc-.ttf"}],
  "books":[
    {"code":"MAT","n":"Matthew","ns":"Mat","toc2":"Matthew","t":"nt","c":28,"v":[25,23,17,25,48,34,29,34,38,42,30,50,58,36,39,28,27,35,30,34,46,46,39,51,46,75,66,20]}
  ]
},
"h:aai_wbt":{
  "n":"Minaifia NT",
  "license":{"licenseUrl":"https://ebible.org/Scriptures/details.php?id=aai","spdx":["CC-BY-NC-ND-4.0"]},
  "dir":"ltr",
  "books":[
    {"code":"MAT","n":"Matthew","ns":"Matthew","title":"Matthew Tur Gewasin Kikirum","t":"nt","c":28,"verses":1070}
  ]
}
}}
```
(Every value shown is real, from the live `aai` and `eng` entries — not
constructed. `aai` also has `s:AAIWBT`, left out here; `eng` alone has 93.)

## Row format

`entries["<d:|p:|h:|o:|s:><version_id>"] = { n, nv?, license, year, dir, font, books }`

- **`<source>:<version_id>`** — same `d:`/`p:`/`h:`/`o:` source-prefix
  convention as `catalog-index.json`/`catalog-overlap.json`. `d:` uses
  DBT's `abbr`; `p:` is `p:<ISO>PKF`, the language's own PKF collection, the same id as
  `overlap.json`, `text-route.json` and `index.json` (since 2026-12-03; it was the collection's
  abbreviation, `p:C01`, the same in every language). Its **`collection`** field is the
  collection's own name (`aai_C01`), as the `.pkf` file and the compact alignments name it.
  Another collection of the same language is `p:<collection>` (niy's French `p:fra_C02`).
  `h:` uses
  helloAO's translation id; `o:` uses our openbible abbreviation (since
  2026-10-28; `TAWobNT`, `PBV-POY`), the same id as the other catalog files.
  [`openbible-abbr.json`](catalog-openbible-abbr.md) maps it to Biblica's
  project id (`openbible-api-1.biblica.com/projects/{id}`). `s:` uses the Digital Bible
  Society's id (`s:SINNRV`), which is also its folder on `inscript.bible.cloud`.
- **`n`** — the edition's own title.
  - DBT: **`vname`** preferred over `name` — confirmed against real data
    that DBT's `name` field is consistently publisher/year attribution
    text (e.g. `"2009 Wycliffe Bible Translators, Inc."`), a near-
    duplicate of `mark`, not the version's actual title; `vname` (when
    present) is the real vernacular title. `name` is only used as a
    fallback when `vname` is genuinely absent from DBT's data.
  - PKF: the language's manifest name.
  - helloAO: the translation's English name.
  - openbible: the project's `titleEnglish` (falls back to `title`) —
    note this is the *edition's* title, in English; per-book titles
    (below) are the real vernacular ones.
  - inScript: `nameEnglish` (falls back to `name`); **`nv`** is the vernacular `name`
    where it differs.
- **`license`** — each source's own fields, kept as the source gives them, plus one field
  common to every source:
  - **`spdx`** (since 2026-12-03): the licence as a list of SPDX ids, or `null`.
    - A CC licence with its version: its SPDX id (`CC-BY-SA-4.0`). Without a stated version:
      `LicenseRef-CC-BY-ND` (SPDX's form for an id outside its list), so ND, NC and SA still
      show.
    - Public domain: `LicenseRef-PublicDomain` (SPDX has no id for it). CC0: `CC0-1.0`.
    - Several ids when the source states several licences: alternatives (openbible's dual
      licences), or an older and a newer notice on one page (many eBible pages state CC
      BY-NC-ND 3.0 and also a 4.0 licence, sometimes a different one). Any one of them may be
      used: a CC licence can't be withdrawn once given, and alternatives are a choice. So an
      edition is no-derivatives only if every one of its ids is (21 openbible and 3 helloAO
      editions list an ND id next to one without ND, e.g. `h:yal_pbt`: CC BY-NC-ND 3.0 and
      CC BY-SA 4.0).
    - `null`: a plain copyright, "all rights reserved", or no licence stated. Not a licence
      to reuse.
    - Read only from the source's own words (a CC URL or name, "public domain"), never
      guessed from the publisher: DBT from `mark`, helloAO from eBible's copyright page for
      the translation (`licenseUrl`; the four helloAO translations not from eBible are
      `null`), openbible from each licence's URL or type, inScript from `copyright`, PKF
      from `license`. `pipeline/core/licence_spdx.py`.
    - One exception: where the publisher states the licence publicly and a source's record
      is stale or silent, `data/licence-overrides.toml` sets `spdx`, and **`spdxSource`**
      names the publisher's page. So far only the Berean Standard Bible (`o:BSB`, `h:BSB`,
      `d:ENGBER`): dedicated to the public domain on 2023-04-30
      (https://berean.bible/terms.htm, "This notice replaces any copyright notices on those
      files"), while open.bible still states CC BY-NC-ND 4.0. The source's own fields
      (`licenses`, `licenseUrl`, `mark`) are kept as the source gives them.
    - A client that leaves out no-derivatives texts leaves out an edition only if `ND` is in
      every id.
  - DBT: `{"mark": "<raw text>"}`.
  - PKF: `{"license", "holder", "source", "noticeUrl"}` — PKF's own
    structured copyright block, field names kept close to source.
  - helloAO: `{"licenseUrl": "<url>"}`.
  - inScript: `{"copyright": "<raw text>"}`, the Digital Bible Society's own record of the
    edition (github.com/digitalbiblesociety/data), where it has one. inScript itself has no
    licence field.
  - openbible: `{"licenses": [{"type", "url"}, ...]}` — a real array, not
    a single value: some editions carry more than one license tag at once
    (e.g. dual CC BY-SA + CC BY-NC-ND) and both are kept, never collapsed
    to "the more permissive one" or similar.
  - Omitted entirely when the source has nothing.
- **`year`** — bare int. DBT's `date` (string) and PKF's `copyright.year`
  (already int) both normalize cleanly. openbible uses the project's
  `originalArchiveDate` (year only). helloAO has no year field at all in
  its data — omitted, not guessed.
- **`dir`** — `"ltr"`/`"rtl"`, from whichever source has it (DBT
  `alphabet.direction`, PKF `app-config.json`'s `collection.textDirection`,
  helloAO `textDirection`, openbible `scriptDirection` lowercased).
- **`font`** — source-shaped:
  - DBT: `{"requiresFont": bool, "primaryFont": "<name>"}` — a hint, not a
    real file. `primaryFont` omitted when null.
  - PKF: array of `{"name", "url"}` — **real, downloadable font files**
    (confirmed real: PKF's `info.json` lists actual `.ttf` assets with
    working URLs, not just a boolean flag).
  - helloAO, openbible: omitted — no font data fetched for either.
- **`books[]`** — one entry per book DBT/PKF/helloAO/openbible's own data
  lists (not cross-validated against this repo's versification schemes):
  - **`code`** — USFM/Paratext book code.
  - **`n`**/**`ns`** — full/short localized book name.
    DBT: `name`/`name_short`. PKF: `h`/`toc3`. helloAO: `name`/`commonName`.
    openbible: real, per-book USFM header markers read directly out of
    the (already locally cached) text zip — `\toc1` (falls back to
    `\mt1`, then `\h`) for `n`, `\h` (falls back to `\toc3`) for `ns`. Not
    derived from anything this repo fetched separately — the same zip
    already cached for book-coverage classification (see
    [`sources.md`](sources.md)) is read a second time, locally, for this.
  - **`toc2`** — PKF's third, distinct title tier (`documents[].toc2`),
    and now also openbible's own `\toc2` USFM marker when it differs from
    `n`/`ns` — kept rather than dropped just because DBT and helloAO only
    have two tiers; real extra richness one source has is never discarded
    for uniformity with the others.
  - **`title`** — **helloAO only**, same reasoning: its own third tier
    (`books[].title`), included only when it actually differs from `n`/`ns`.
  - **`t`** — `"nt"`/`"ot"`, derived from the book code against a fixed
    canonical list. **Omitted** for deuterocanon/peripheral books rather
    than guessed.
  - **`c`** — chapter count (bare int; DBT/PKF/helloAO have this;
    **openbible does not** — book-level coverage is confirmed real via
    `text-book-coverage.json`, but no chapter-count field is populated,
    since nothing here parses that deep into the USFM). For DBT it is the
    number of chapters present, not the last chapter number.
  - **`ch`** — **DBT only**, the chapter numbers present, only where they
    aren't simply 1..`c`: a portion such as `AYONTM`'s Psalms
    (`"c": 18, "ch": [1, 6, 8, 12, … 150]`), or a book that starts later.
    140 DBT versions have such books (2026-10-26). Absent means chapters
    1..`c`.
  - **`ic`** — **inScript only**, inScript's own code for the book (`GN`, `C1`, `JH`; a
    lower-case USFM code in 39 editions). Its chapter files are
    `https://inscript.bible.cloud/content/texts/<id>/<ic><chapter>.html`. inScript's
    non-book divisions (front matter, glossary) are left out. `c`/`ch` come from its
    chapter list, as for DBT.
  - **`v`** — **PKF only**, array of verse counts per chapter (`v[0]` =
    chapter 1's count, etc.) — PKF is the only source with real
    per-chapter granularity; not faked from a bare chapter count for the
    other two.
  - **`verses`** — **helloAO only**, a single aggregate verse count for
    the whole book (`totalNumberOfVerses`) — a third, different
    granularity from PKF's per-chapter array; kept as its own field
    rather than forced into `v`'s shape.

### DBT book coverage, from a fileset

This file replaces `/dbt/<iso>/coverage.json` (2026-10-26; that file is being
retired). To know which books and chapters a DBT fileset from
`/dbt/<iso>/media.json` has: take the version `id` the fileset is listed
under in `media.json`, read `entries["d:<id>"].books` here, and keep the
books of the fileset's testament (`t`). Each DBT version is filed under both
its own language and the language `media.json` files its filesets under,
where those differ (`KINWFW`: `kin` and `cgg`).

Coverage is per version: DBT reports books and chapters per version, not per
fileset, so an audio fileset can lack a chapter its version lists. A version
DBT gives no book list for has no `books` here.

## Source data, and its real limits

Purely a local merge of already-fetched, cached data — no live query
happens in the generator itself
(`pipeline/core/generate_catalog_books.py`); two separate fetch scripts
populate the caches it reads:

- `pipeline/core/fetch_pkf_book_data.py` → `internal-data/api-cache/pkf-books/<iso>/`
- `pipeline/core/fetch_helloao_book_data.py` → `internal-data/api-cache/helloao-books/<id>.json`
- DBT's `bible_details/` cache (`internal-data/api-cache/bibles/bible_details/`)
  is shared with the rest of the pipeline — no separate fetch step needed.
- inScript: `pipeline/core/fetch_inscript_cache.py` (`make fetch-inscript`) →
  `internal-data/api-cache/inscript/info/<ID>.json`.
- openbible: `pipeline/core/fetch_openbible_cache.py` (projects + per-project
  detail) and `pipeline/core/fetch_openbible_book_coverage.py` (real book
  coverage + the persistent zip cache this generator reads a second time
  for per-book titles) — both already run for `catalog-index.json`'s `o`
  rows, no separate fetch needed here either.

Coverage reflects whatever was actually fetched into those caches, not a
promise of full coverage — not every DBT/PKF/helloAO language is
guaranteed to have a `books.json` yet (the two fetch scripts are
resumable and get re-run periodically to pick up new languages as sources
add them). Rather than a snapshot count here (this file gets regenerated
independently of this doc and would go stale the next time it does),
derive current coverage from [`catalog-index.json`](catalog-index.md)
instead — it's published alongside `books.json` from the same pipeline
run and already lists every `(iso, canon, source)` combination, so
counting distinct isos per source letter (`d`/`p`/`h`/`o`) there gives you a
live answer instead of a fixed-in-time one.
