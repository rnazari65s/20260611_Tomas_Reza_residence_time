"""Attempt to fetch the new references introduced in
FAI_kinetics_extended_analysis.ipynb (§9, refs 6–17) via Unpaywall + CrossRef.

Strategy: same as retry_missing_refs.py — resolve DOI via CrossRef title
lookup (or use the DOI if known), then ask Unpaywall for an OA copy.
"""
from __future__ import annotations

import json
import subprocess
import urllib.parse
from pathlib import Path

REFS_DIR = Path(__file__).parent.parent / "references"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
UNPAYWALL_EMAIL = "unpaywall@impactstory.org"
TIMEOUT = 30


def curl_text(url):
    r = subprocess.run(["curl", "-sL", "-A", UA, "--max-time", str(TIMEOUT), url],
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def curl_download(url, out):
    r = subprocess.run(["curl", "-sL", "-A", UA, "--max-time", str(TIMEOUT), "-o", str(out), url],
                       capture_output=True, text=True)
    if r.returncode != 0 or not out.exists() or out.stat().st_size == 0:
        return False, f"curl rc={r.returncode}"
    head = out.open("rb").read(8)
    if head.startswith(b"%PDF"):
        return True, f"PDF OK ({out.stat().st_size} B)"
    out.unlink(missing_ok=True)
    return False, f"not a PDF"


def crossref_doi(title):
    url = f"https://api.crossref.org/works?rows=3&query.title={urllib.parse.quote(title)}"
    txt = curl_text(url)
    if not txt:
        return None
    try:
        j = json.loads(txt)
        for item in j.get("message", {}).get("items", []):
            item_title = " ".join(item.get("title", []))
            if not item_title:
                continue
            qtok = {t.lower() for t in title.split() if len(t) > 3}
            ttok = {t.lower().strip(".,;:") for t in item_title.split() if len(t) > 3}
            if qtok and len(qtok & ttok) / len(qtok) >= 0.5:
                return item.get("DOI")
    except Exception:
        return None
    return None


def unpaywall(doi):
    url = f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi, safe='/')}?email={UNPAYWALL_EMAIL}"
    txt = curl_text(url)
    if not txt:
        return None
    try:
        j = json.loads(txt)
    except Exception:
        return None
    if not j.get("is_oa"):
        return None
    best = j.get("best_oa_location") or {}
    return best.get("url_for_pdf") or best.get("url")


# New refs introduced in the extended notebook (refs 6-17 in §9)
NEW_REFS = [
    ("Knudsen1915_MaxVerdampfung",         "Knudsen 1915 — Maximale Verdampfungsgeschwindigkeit des Quecksilbers", None, None),  # historical, no DOI in CrossRef
    ("Persad2016_ChemRev_HK_alpha",        "Persad Ward 2016 Expressions Evaporation Condensation Coefficients Hertz Knudsen Relation",
     "10.1021/acs.chemrev.5b00511", None),
    ("Eames1997_water_alpha_review",       "Eames Marr Sabir 1997 evaporation coefficient water review", None, None),
    ("Sazhin2006_droplet_heating_evap",    "Sazhin advanced models fuel droplet heating evaporation",
     "10.1016/j.pecs.2005.11.001", None),
    ("Wen2006_aluminum_emissivity",        "Wen Mudawar modeling effects surface roughness emissivity aluminum alloys",
     None, None),
    ("Hapke1981_bidirectional_reflectance","Hapke bidirectional reflectance spectroscopy theory",
     "10.1029/JB086iB04p03039", None),
    ("ResearchSquare_FAI_MACl_sublimation","Stabilising Dry Vacuum Sublimation Wide Bandgap Perovskite Solar Cells Tailored Formamidinium Iodide",
     None, "https://www.researchsquare.com/article/rs-8300234/v1"),
]


def main():
    results = []
    for shortname, fallback_title, doi, fallback_url in NEW_REFS:
        out = REFS_DIR / f"new_{shortname}.pdf"
        if out.exists() and out.open("rb").read(4) == b"%PDF":
            results.append((shortname, True, "already present"))
            continue
        print(f"[{shortname}]")
        if not doi and fallback_title:
            doi = crossref_doi(fallback_title)
            if doi:
                print(f"  CrossRef DOI: {doi}")
        if doi:
            url = unpaywall(doi)
            if url:
                print(f"  Unpaywall: {url[:80]}")
                ok, msg = curl_download(url, out)
                if ok:
                    results.append((shortname, True, "via Unpaywall"))
                    print(f"  => OK ({msg})")
                    continue
                else:
                    print(f"  => fail ({msg})")
        # Try fallback URL
        if fallback_url:
            ok, msg = curl_download(fallback_url, out)
            if ok:
                results.append((shortname, True, "via fallback URL"))
                print(f"  => OK ({msg}) via fallback")
                continue
        results.append((shortname, False, doi or "no DOI"))
        print(f"  => MISS")
    print(f"\n=== {sum(1 for r in results if r[1])} / {len(results)} new refs fetched ===")
    for r in results:
        print(f"  {'OK  ' if r[1] else 'MISS'} {r[0]}: {r[2]}")


if __name__ == "__main__":
    main()
