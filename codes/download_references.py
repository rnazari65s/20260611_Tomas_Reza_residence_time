"""Download open-access references for the FAI catalysis notebook into ./references/.

This script is independent from `plot_excel.py` — it deals only with fetching the
papers and patents cited in `FAI_decomposition_catalysis_by_construction_materials.ipynb`.

Strategy per reference:
- Patents: scrape Google Patents HTML for the patentimages.storage.googleapis.com
  PDF URL, then download that with curl.
- PMC articles: try the /pdf/ endpoint, scrape for the actual .pdf link if needed.
  Note: PMC currently uses a JavaScript proof-of-work captcha that curl cannot solve,
  so PMC downloads will typically fall through to the README as "fetch manually".
- Nature / Sci. Rep. / npj: scrape <meta name="citation_pdf_url"> on the article page.
  Note: Nature uses an IDP cookie dance that often blocks curl.
- RSC open-access: try the article HTML route, scrape for the PDF link.
- Others: attempt a best-effort fetch; if it's HTML save as .html, otherwise mark as paywalled.

Writes a README.md inventory in the references/ folder.

Usage:
    python download_references.py
"""
from __future__ import annotations

import re
import subprocess
import urllib.request
from pathlib import Path
from urllib.parse import urljoin

REFS_DIR = Path(__file__).parent.parent / "references"
REFS_DIR.mkdir(exist_ok=True)
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
TIMEOUT = 30


def http_get_text(url: str) -> str | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            data = r.read()
        try:
            return data.decode("utf-8", errors="replace")
        except Exception:
            return data.decode("latin-1", errors="replace")
    except Exception as e:
        print(f"  ! HTML fetch failed: {e}")
        return None


def curl_download(url: str, out: Path) -> tuple[bool, str]:
    try:
        r = subprocess.run(
            ["curl", "-sL", "-A", UA, "--max-time", str(TIMEOUT), "-o", str(out), url],
            capture_output=True, text=True,
        )
        if r.returncode != 0:
            return False, f"curl rc={r.returncode}: {r.stderr.strip()[:120]}"
        if not out.exists() or out.stat().st_size == 0:
            return False, "empty file"
        head = out.open("rb").read(8)
        if head.startswith(b"%PDF"):
            return True, f"PDF OK ({out.stat().st_size} B)"
        return False, f"not a PDF (head={head[:8]!r})"
    except Exception as e:
        return False, f"exception: {e}"


def google_patent(patent_id: str, outname: str) -> tuple[bool, str]:
    url = f"https://patents.google.com/patent/{patent_id}/en"
    html = http_get_text(url)
    if not html:
        return False, "page fetch failed"
    m = re.search(r"https://patentimages\.storage\.googleapis\.com/[^\"]+\.pdf", html)
    if not m:
        return False, "PDF URL not found in patent HTML"
    pdf_url = m.group(0)
    return curl_download(pdf_url, REFS_DIR / outname)


def pmc(pmc_id: str, outname: str) -> tuple[bool, str]:
    candidates = [f"https://pmc.ncbi.nlm.nih.gov/articles/{pmc_id}/pdf/"]
    page = http_get_text(f"https://pmc.ncbi.nlm.nih.gov/articles/{pmc_id}/")
    if page:
        for m in re.finditer(r'href="([^"]+\.pdf)"', page):
            link = m.group(1)
            if "/pdf/" in link:
                candidates.append(urljoin(f"https://pmc.ncbi.nlm.nih.gov/articles/{pmc_id}/", link))
    seen = set()
    for url in candidates:
        if url in seen:
            continue
        seen.add(url)
        ok, msg = curl_download(url, REFS_DIR / outname)
        if ok:
            return ok, msg + f" via {url}"
    return False, "no working PMC PDF URL"


def scrape_meta_pdf(article_url: str, outname: str) -> tuple[bool, str]:
    """Scrape <meta name='citation_pdf_url'> from article landing page (Nature, RSC, etc.)."""
    html = http_get_text(article_url)
    if not html:
        return False, "page fetch failed"
    m = re.search(
        r'<meta[^>]+name=["\']citation_pdf_url["\'][^>]+content=["\']([^"\']+)["\']',
        html, re.I,
    )
    if not m:
        m = re.search(
            r'<meta[^>]+content=["\']([^"\']+\.pdf)["\'][^>]+name=["\']citation_pdf_url["\']',
            html, re.I,
        )
    if not m:
        m2 = re.search(r'href=["\']([^"\']+\.pdf[^"\']*)["\']', html)
        if not m2:
            return False, "no citation_pdf_url or .pdf link in page"
        pdf_url = urljoin(article_url, m2.group(1))
    else:
        pdf_url = urljoin(article_url, m.group(1))
    return curl_download(pdf_url, REFS_DIR / outname)


def save_html(url: str, outname: str) -> tuple[bool, str]:
    out = REFS_DIR / outname
    r = subprocess.run(
        ["curl", "-sL", "-A", UA, "--max-time", str(TIMEOUT), "-o", str(out), url],
        capture_output=True, text=True,
    )
    if r.returncode != 0 or not out.exists() or out.stat().st_size == 0:
        return False, f"curl rc={r.returncode}"
    return True, f"HTML OK ({out.stat().st_size} B)"


# (ref_id, label, kind, key, outname)
# kind in {patent, pmc, meta, html, paywall}
REFS = [
    (1,  "Min 2020 Materials Advances FAI+NiO/TiO2",         "meta",    "https://pubs.rsc.org/en/content/articlehtml/2020/ma/d0ma00624f",          "ref01_Min2020_MaterAdv_FAI_NiO.pdf"),
    (2,  "Latini 2021 JPCC FAPbI3 decomposition",            "pmc",     "PMC8521522",                                                              "ref02_Latini2021_JPCC_FAPbI3.pdf"),
    (3,  "Ferdani 2019 JMatChemA sym-triazine HCN",          "paywall", "https://pubs.rsc.org/en/content/articlelanding/2019/ta/c9ta06058h",       "ref03_Ferdani2019_JMatChemA_HCN_triazine.pdf"),
    (4,  "Borchert 2022 SusEnFuels FAI evaporation",         "paywall", "https://pubs.rsc.org/en/content/articlelanding/2022/se/d2se00373b",       "ref04_Borchert2022_SusEnFuels_FAI_evap.pdf"),
    (5,  "Diercks 2026 AdvMatTech FAI crucible geometry",    "paywall", "https://advanced.onlinelibrary.wiley.com/doi/10.1002/admt.202501549",     "ref05_Diercks2026_AdvMatTech_FAI_crucible.pdf"),
    (6,  "BASF US20110033363A1 formamide to HCN",            "patent",  "US20110033363A1",                                                         "ref06_US20110033363A1_BASF_formamide_HCN.pdf"),
    (7,  "US20160052793A1 formamide to HCN catalyst",        "patent",  "US20160052793A1",                                                         "ref07_US20160052793A1_formamide_HCN.pdf"),
    (8,  "US4693877 cleavage formamide HCN",                 "patent",  "US4693877A",                                                              "ref08_US4693877_formamide_HCN.pdf"),
    (9,  "US2042451 dehydration formamide HCN (DuPont)",     "patent",  "US2042451",                                                               "ref09_US2042451_DuPont_formamide.pdf"),
    (10, "Petit Bandosz 2007 JPCC NH3 on graphite oxides",   "paywall", "https://pubs.acs.org/doi/abs/10.1021/jp0735785",                          "ref10_Petit2007_JPCC_NH3_graphite_ox.pdf"),
    (11, "Wikipedia Andrussow process",                      "html",    "https://en.wikipedia.org/wiki/Andrussow_process",                          "ref11_Wikipedia_Andrussow_process.html"),
    (12, "TOKAI Carbon G330 datasheet",                      "html",    "https://www.tokaicarbon.co.jp/en/products/fine_carbon/specialty_graphite.html", "ref12_TOKAI_G330_datasheet.html"),
    (13, "Diaz 2012 TSF ALD Al2O3/TiO2 on 316",              "paywall", "https://www.sciencedirect.com/science/article/abs/pii/S0040609012010383", "ref13_Diaz2012_TSF_ALD_Al2O3_TiO2_316.pdf"),
    (14, "ALD Al2O3 on SUS 310S 2025 SCT",                   "paywall", "https://www.sciencedirect.com/science/article/abs/pii/S0257897225004232", "ref14_ALD_Al2O3_SUS310S_2025.pdf"),
    (15, "US6475647 protective coating high-T stainless",    "patent",  "US6475647",                                                               "ref15_US6475647_high_T_SS_coating.pdf"),
    (16, "US3993454 alumina forming Hf high-T",              "patent",  "US3993454",                                                               "ref16_US3993454_alumide_Hf_high_T.pdf"),
    (17, "US6776873B1 Y2O3 semiconductor chambers",          "patent",  "US6776873B1",                                                             "ref17_US6776873B1_Y2O3_semi_chambers.pdf"),
    (18, "Tokita CVD Y2O3 coating service",                  "html",    "https://www.cvd.co.jp/en/y2o3coat/",                                       "ref18_Tokita_CVD_Y2O3.html"),
    (19, "Picosun ALD yttria press release",                 "html",    "https://news.cision.com/picosun-oy/r/picosun-s-ald-yttria-eliminates-corrosion-in-demanding-applications,c2747451", "ref19_Picosun_ALD_yttria.html"),
    (20, "SiC on AISI 321 1997 SCT",                         "paywall", "https://www.sciencedirect.com/science/article/abs/pii/S0257897297006221", "ref20_SiC_AISI321_1997.pdf"),
    (21, "Si/SiC/ta-C 2022 Sci Rep thermal stability",       "meta",    "https://www.nature.com/articles/s41598-022-07514-8",                       "ref21_SiSiCtaC_2022_SciRep.pdf"),
    (22, "C/C-SiC molten chloride 700C 2019 npj",            "meta",    "https://www.nature.com/articles/s41529-019-0104-3",                        "ref22_CCSiC_chloride_700C_2019_npj.pdf"),
    (23, "Cui 2013 ACS AMI h-BN on SS",                      "paywall", "https://pubs.acs.org/doi/10.1021/am400016y",                              "ref23_Cui2013_ACSAMI_hBN_SS.pdf"),
    (24, "Al2O3 tritium-barrier cracking 2021 FED",          "paywall", "https://www.sciencedirect.com/science/article/abs/pii/S0920379621006773", "ref24_Al2O3_tritium_barrier_2021.pdf"),
    (25, "thick alpha/gamma Al2O3 PVD 2024 SCT",             "paywall", "https://www.sciencedirect.com/science/article/pii/S0257897224000410",      "ref25_thick_AlphaGamma_Al2O3_PVD_2024.pdf"),
    (26, "Veteksemicon glassy carbon crucible",              "html",    "https://www.veteksemicon.com/glassy-carbon-crucible.html",                 "ref26_Veteksemicon_glassy_carbon.html"),
    (27, "Liu 2016 SiC ceramic foam sintering aids",         "paywall", "https://www.researchgate.net/publication/293399518_Sintering_aids_for_silicon_carbide_and_alumina_composite_ceramics_used_as_ceramic_foam_filters", "ref27_Liu2016_SiC_foam_sintering.pdf"),
    (28, "US5190897 ceramic foam filters",                   "patent",  "US5190897",                                                               "ref28_US5190897_ceramic_foam_filters.pdf"),
    (29, "Ledoux SiC catalysis review 2022 Catal Rev",       "paywall", "https://www.tandfonline.com/doi/full/10.1080/01614940.2022.2025670",       "ref29_Ledoux2022_CatalRev_SiC.pdf"),
    (30, "Garcia-Bordeje 1998 ACA high-area SiC support",    "paywall", "https://www.sciencedirect.com/science/article/abs/pii/S0926860X97003268", "ref30_GarciaBordeje1998_SiC_support.pdf"),
    (31, "Pantaleone 2022 MNRAS siloxyl HCN polymerization", "meta",    "https://academic.oup.com/mnras/article/512/2/1629/6522188",                "ref31_Pantaleone2022_MNRAS_HCN.pdf"),
    (32, "Forsterite HCN polymerization 2025 PMC",           "pmc",     "PMC11849040",                                                             "ref32_Forsterite_HCN_polymerization_PMC11849040.pdf"),
    (33, "SiAlON/SiC composite foam 2024 Ceram Int",         "paywall", "https://www.sciencedirect.com/science/article/abs/pii/S0272884224030633", "ref33_SiAlON_SiC_foam_2024.pdf"),
]


def main() -> None:
    results = []
    for ref_id, label, kind, key, outname in REFS:
        print(f"[{ref_id:02d}] {label}")
        if kind == "patent":
            ok, msg = google_patent(key, outname)
        elif kind == "pmc":
            ok, msg = pmc(key, outname)
        elif kind == "meta":
            ok, msg = scrape_meta_pdf(key, outname)
        elif kind == "html":
            ok, msg = save_html(key, outname)
        elif kind == "paywall":
            ok, msg = scrape_meta_pdf(key, outname)
            if not ok:
                msg = f"PAYWALLED ({msg})"
        else:
            ok, msg = False, f"unknown kind {kind}"
        print(f"    -> {'OK' if ok else 'MISS'}: {msg}")
        results.append((ref_id, label, kind, key, outname, ok, msg))

    n_ok = sum(1 for r in results if r[5])
    print(f"\n=== {n_ok} / {len(results)} downloaded ===")


if __name__ == "__main__":
    main()
