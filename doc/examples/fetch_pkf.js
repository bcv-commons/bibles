#!/usr/bin/env node
// Fetch a chapter of a PKF collection's text - no API key needed.
// No dependencies - uses the built-in fetch() (Node 18+).
//
// se-regional-pwa publishes every PKF collection decoded, one Sofria file per
// chapter, next to the .pkf file:
//
//     https://cdn.bibel.wiki/pkf/<iso>/sofria/<BOOK>/<chapter>.sofria.json
//
// The verse text comes out with tools/verse-text's extractSofria, the same
// reader as for every other Sofria source, so it's the same text in every client.
//
// Usage: node fetch_pkf.js <iso> <BOOK> <chapter>
//        node fetch_pkf.js aai MRK 1

import { extractSofria } from "../../tools/verse-text/js/extract_sofria.js";

const BASE = "https://cdn.bibel.wiki/pkf";

async function main() {
  const [iso, book, chapter] = process.argv.slice(2);
  if (!chapter) {
    console.error("usage: node fetch_pkf.js <iso> <BOOK> <chapter>");
    process.exit(1);
  }

  const manifest = await (await fetch(`${BASE}/manifest.json`)).json();
  const entry = manifest.languages[iso];
  if (!entry || !entry.collections || !entry.collections.length) {
    console.log(`No PKF collection for '${iso}'.`);
    return;
  }

  const url = `${BASE}/${iso}/sofria/${book}/${chapter}.sofria.json`;
  const res = await fetch(url);
  if (!res.ok) {
    console.error(`${url}: ${res.status} (the collection may not have this chapter)`);
    process.exit(1);
  }
  for (const v of extractSofria(await res.json())) console.log(`${v.verse}. ${v.text}`);
  console.log();
  console.log(`Licence: ${BASE}/${iso}/license-notice.html`);
}

main();
