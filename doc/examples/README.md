# Examples

Small, runnable scripts showing how to actually pull content from each
source — pick Python or JavaScript, whichever you're more comfortable
with. None of them need any packages installed: Python uses only the
standard library, JavaScript uses the built-in `fetch()` (works in Node
18+ and in any browser).

```bash
python3 fetch_catalog_index.py spa       # or: node fetch_catalog_index.js spa
```

## What's here

| Script | What it does | Needs a key? |
|---|---|---|
| `fetch_catalog_index` | Look up what's available for a language | No |
| `fetch_catalog_overlap` | See the distinct options for a language, and the recommended default | No |
| `fetch_helloao` | Fetch a chapter of readable text from helloAO | No |
| `fetch_dbt` | Fetch a chapter of readable text from DBT | **Yes** — your own [Bible Brain API key](https://www.faithcomesbyhearing.com/bible-brain) |
| `fetch_pkf` | Fetch a chapter of a PKF collection's text (Sofria) | No |
| `fetch_obs` | Fetch an OBS story (Open Bible Stories), either `contentLayout` | No |

Try them against `spa` (Spanish) or `aai` (Arifama-Miniafia) — both used
as examples throughout the rest of `doc/`. For `fetch_obs`, try `ahr`
(standard layout, has audio) or `amh` (standard layout, text-only) —
`node fetch_obs.js ahr` / `python3 fetch_obs.py ahr`.

## PKF: read the Sofria, not the `.pkf`

se-regional-pwa publishes every PKF collection decoded, one Sofria file
per chapter (`pkf/<iso>/sofria/<BOOK>/<chapter>.sofria.json`).
`fetch_pkf` reads one with `tools/verse-text`'s Sofria reader, the same as
for every other source:

```bash
node fetch_pkf.js aai MRK 1          # or: python3 fetch_pkf.py aai MRK 1
```

The `.pkf` file next to it (a compressed Proskomma "succinct docSet")
holds the whole collection; decode it only if you want everything at
once, with [`tools/pkf-decode/`](../../tools/pkf-decode/) (Node) or
[`tools/pkf-decode-py/`](../../tools/pkf-decode-py/) (standard library only).

## Want more detail than these examples show?

These scripts are deliberately minimal — just enough to see real output
quickly. For the full picture:

- **[`../sources.md`](../sources.md)** — what each source is, their
  full API shapes, and the priority rule these examples' catalog lookups
  are built on.
- **[`../catalog-index.md`](../catalog-index.md)** — the full row format
  `fetch_catalog_index` is reading.
- **[`../catalog-overlap.md`](../catalog-overlap.md)** — the full cluster
  format `fetch_catalog_overlap` is reading, including what `likely` /
  `closest` mean and how the taxonomy is derived.

## Annotations on these texts

[bcv-commons/gilyon's code examples](https://github.com/bcv-commons/gilyon/tree/main/examples/code)
carry on from these: they read Gilyon collections (annotations that point
at Hebrew or Greek words) and show them in a chapter of a Bible
translation. Python and JavaScript, nothing to install, like the scripts
here.
