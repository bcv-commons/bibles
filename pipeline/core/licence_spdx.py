"""A licence as SPDX ids, from what a source states: a Creative Commons URL, a CC name in text
("Creative Commons Attribution-ShareAlike 4.0", "CC BY-NC-ND", "CC-BY-SA-4.0") or public domain.
books.json's `license.spdx` (2026-12-03, asked by studio-bibel-wiki).

- A CC licence with its version: its SPDX id (CC-BY-SA-4.0). Without a version:
  LicenseRef-CC-BY-ND (SPDX's form for an id outside its list), so ND, NC and SA still show.
- Public domain: LicenseRef-PublicDomain (SPDX has no id for it). CC0: CC0-1.0.
- Anything else (a plain ©, "all rights reserved", "Creative Commons" without terms): None.
Several licences stated at once come back as several ids, in the order found: alternatives
(openbible's dual licences), or an older and a newer notice on one page (many eBible pages state
CC BY-NC-ND 3.0 and a 4.0 licence). Either way any one may be used (a CC licence can't be
withdrawn), so an edition has a term (ND) only if every id has it.
"""
import re

CC_URL = re.compile(r"creativecommons\.org/(licenses|publicdomain)/([a-z-]+)(?:/([0-9.]+))?", re.I)
CC_SHORT = re.compile(r"\bCC[- ]?(BY(?:[- ](?:NC|ND|SA))*)(?:[- ]v?(\d\.\d))?\b", re.I)
CC_LONG = re.compile(r"creative\s+commons\s+(attributions?(?:[\s,-]+(?:non-?\s?commercial|no-?\s?deriv\w*|share-?\s?alike))*)"
                     r"(?:[\s,-]*(?:international|unported|public|license|licence)\b)*[\s,-]*(?:v(?:ersion)?\s*)?(\d\.\d)?", re.I)
PD = re.compile(r"\bpublic\s+domain\b", re.I)
RESERVED = re.compile(r"all rights reserved", re.I)


def _id(terms: list[str], version: str | None) -> str:
    version = f"{version}.0" if version and "." not in version else version  # .../by-sa/4/
    order = [t for t in ("BY", "NC", "ND", "SA") if t in terms]
    return f"CC-{'-'.join(order)}-{version}" if version else f"LicenseRef-CC-{'-'.join(order)}"


def _long_terms(name: str) -> list[str]:
    n = name.lower()
    t = ["BY"]
    if re.search(r"non-?\s?commercial", n):
        t.append("NC")
    if re.search(r"no-?\s?deriv", n):
        t.append("ND")
    if re.search(r"share-?\s?alike", n):
        t.append("SA")
    return t


def from_url(url: str | None) -> list[str]:
    out = []
    for kind, name, version in ((m.group(1).lower(), m.group(2).lower(), m.group(3)) for m in CC_URL.finditer(url or "")):
        if kind == "publicdomain":
            i = "CC0-1.0" if name == "zero" else "LicenseRef-PublicDomain"
        else:
            i = _id(name.upper().split("-"), version.rstrip(".") if version else None)
        if i not in out:
            out.append(i)
    return out


def from_text(text: str | None) -> list[str] | None:
    """SPDX ids for a free-text licence statement (a DBT mark, a copyright page), or None."""
    text = text or ""
    out = from_url(text)
    for m in CC_LONG.finditer(text):
        i = _id(_long_terms(m.group(1)), m.group(2))
        if i not in out:
            out.append(i)
    for m in CC_SHORT.finditer(text):
        i = _id(re.split(r"[- ]", m.group(1).upper()), m.group(2))
        if i not in out:
            out.append(i)
    if re.search(r"\bCC0\b", text) and "CC0-1.0" not in out:
        out.append("CC0-1.0")
    # an id without a version where the same terms are also stated with one is the same licence
    out = [i for i in out if not (i.startswith("LicenseRef-CC-") and any(j.startswith(i[11:] + "-") for j in out))]
    if not out and PD.search(text) and not RESERVED.search(text):
        out.append("LicenseRef-PublicDomain")
    return out or None
