"""Retry script for references that download_references.py couldn't fetch.

For each missing reference, looks up its DOI on Unpaywall (which indexes
open-access copies of paywalled DOIs across arXiv, institutional repositories,
publisher OA versions, etc.). DOIs are resolved via CrossRef title search when
only a publisher URL is known.

Unpaywall returns an OA URL only when the DOI has a known free copy somewhere —
no risk of getting the wrong paper, unlike a generic arXiv title search.
"""
from __future__ import annotations

import json
import subprocess
import urllib.parse
from pathlib import Path

REFS_DIR = Path(__file__).parent.parent / "references"
REFS_DIR.mkdir(exist_ok=True)
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
UNPAYWALL_EMAIL = "unpaywall@impactstory.org"
TIMEOUT = 30


def curl_text(url: str) -> str | None:
    r = subprocess.run(
        ["curl", "-sL", "-A", UA, "--max-time", str(TIMEOUT), url],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        return None
    return r.stdout


def curl_download(url: str, out: Path) -> tuple[bool, str]:
    r = subprocess.run(
        ["curl", "-sL", "-A", UA, "--max-time", str(TIMEOUT), "-o", str(out), url],
        capture_output=True, text=True,
    )
    if r.returncode != 0 or not out.exists() or out.stat().st_size == 0:
        return False, f"curl rc={r.returncode}"
    head = out.open("rb").read(8)
    if head.startswith(b"%PDF"):
        return True, f"PDF OK ({out.stat().st_size} B)"
    out.unlink(missing_ok=True)
    return False, f"not a PDF (head={head[:8]!r})"


def crossref_doi(title: str) -> str | None:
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
            # crude title overlap check (token-intersection > 50% of query tokens)
            qtok = {t.lower() for t in title.split() if len(t) > 3}
            ttok = {t.lower().strip(".,;:") for t in item_title.split() if len(t) > 3}
            if qtok and len(qtok & ttok) / len(qtok) >= 0.5:
                return item.get("DOI")
    except Exception:
        return None
    return None


def unpaywall(doi: str) -> str | None:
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


# (ref_id, label, outname, doi or None, fallback CrossRef title)
MISSING = [
    (2,  "Latini 2021 JPCC FAPbI3",                       "ref02_Latini2021_JPCC_FAPbI3.pdf",                    "10.1021/acs.jpcc.1c06729",      None),
    (5,  "Diercks 2026 FAI crucible geometry",            "ref05_Diercks2026_AdvMatTech_FAI_crucible.pdf",       "10.1002/admt.202501549",        None),
    (10, "Petit Bandosz 2007 NH3 on graphite oxides",     "ref10_Petit2007_JPCC_NH3_graphite_ox.pdf",            "10.1021/jp0735785",             None),
    (13, "Diaz 2012 ALD Al2O3/TiO2 on 316",               "ref13_Diaz2012_TSF_ALD_Al2O3_TiO2_316.pdf",           None,                            "Multilayer Al2O3 TiO2 Atomic Layer Deposition coatings corrosion protection stainless steel"),
    (14, "ALD Al2O3 on SUS 310S 2025",                    "ref14_ALD_Al2O3_SUS310S_2025.pdf",                    None,                            "Atomic layer deposited Al2O3 coatings SUS 310S stainless steel"),
    (20, "SiC on AISI 321 1997",                          "ref20_SiC_AISI321_1997.pdf",                          "10.1016/S0257-8972(97)00622-1", None),
    (21, "Si/SiC/ta-C 2022 Sci Rep",                      "ref21_SiSiCtaC_2022_SciRep.pdf",                      "10.1038/s41598-022-07514-8",    None),
    (22, "C/C-SiC chloride 700C 2019 npj",                "ref22_CCSiC_chloride_700C_2019_npj.pdf",              "10.1038/s41529-019-0104-3",     None),
    (23, "Cui 2013 ACS AMI h-BN on SS",                   "ref23_Cui2013_ACSAMI_hBN_SS.pdf",                     "10.1021/am400016y",             None),
    (24, "Al2O3 tritium-barrier cracking 2021",           "ref24_Al2O3_tritium_barrier_2021.pdf",                None,                            "Simulation surface cracking behavior Al2O3 coating tritium penetration barrier extended finite element"),
    (25, "thick alpha/gamma Al2O3 PVD 2024",              "ref25_thick_AlphaGamma_Al2O3_PVD_2024.pdf",           None,                            "Thermal stability thick alpha gamma Al2O3 coatings high-speed PVD"),
    (27, "Liu 2016 SiC ceramic foam sintering aids",      "ref27_Liu2016_SiC_foam_sintering.pdf",                None,                            "Sintering aids silicon carbide alumina composite ceramics foam filters"),
    (29, "Ledoux SiC catalysis review 2022",              "ref29_Ledoux2022_CatalRev_SiC.pdf",                   "10.1080/01614940.2022.2025670", None),
    (30, "Garcia-Bordeje 1998 high-area SiC support",     "ref30_GarciaBordeje1998_SiC_support.pdf",             "10.1016/S0926-860X(97)00326-8", None),
    (31, "Pantaleone 2022 MNRAS siloxyl HCN",             "ref31_Pantaleone2022_MNRAS_HCN.pdf",                  "10.1093/mnras/stac574",         None),
    (32, "Forsterite HCN polymerization 2025 PMC",        "ref32_Forsterite_HCN_polymerization_PMC11849040.pdf", "10.3390/life15020207",          None),
    (33, "SiAlON/SiC composite foam 2024",                "ref33_SiAlON_SiC_foam_2024.pdf",                      None,                            "SiAlON SiC composite ceramic foam filters oxidation resistance"),
]


def try_ref(outname, doi, fallback_title):
    out = REFS_DIR / outname
    if out.exists() and out.open("rb").read(4) == b"%PDF":
        return True, "already present"
    if not doi and fallback_title:
        print(f"    CrossRef title lookup...")
        doi = crossref_doi(fallback_title)
        if doi:
            print(f"      -> DOI: {doi}")
        else:
            print(f"      -> no DOI match")
    if not doi:
        return False, "no DOI available"
    print(f"    Unpaywall {doi}...")
    pdf_url = unpaywall(doi)
    if not pdf_url:
        return False, f"no OA copy known for {doi}"
    print(f"      -> {pdf_url[:100]}")
    return curl_download(pdf_url, out)


def main():
    results = []
    for ref_id, label, outname, doi, fallback_title in MISSING:
        print(f"\n[{ref_id:02d}] {label}")
        ok, msg = try_ref(outname, doi, fallback_title)
        results.append((ref_id, label, ok, msg))
        print(f"    => {'OK' if ok else 'MISS'}: {msg}")

    n_ok = sum(1 for r in results if r[2])
    print(f"\n=== Retry: {n_ok} / {len(results)} additional refs downloaded ===")
    for r in results:
        mark = "OK  " if r[2] else "MISS"
        print(f"  {mark} [{r[0]:02d}] {r[1]} -- {r[3]}")


if __name__ == "__main__":
    main()
