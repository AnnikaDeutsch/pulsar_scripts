"""
Single-binary encounter rate gamma (Verbunt & Freire 2014, Eq. 2) and total encounter rate Gamma
(VF14 Eq. 1, Gamma ∝ rho_c^1.5 r_c^2) for every globular cluster in the Harris (1996, 2010 edition)
catalog, both normalized to M4, to help pick clusters worth searching. The table is ranked by gamma.

gamma ∝ rho_c / v ∝ sqrt(rho_c) / r_c (VF14 Eq. 2, from Verbunt 2003; v from the virial theorem),
with r_c (arcmin -> pc via R_sun) and log rho_c (L_sun/pc^3, taken as proportional to mass density)
from Harris. Dividing by M4's value cancels the unknown constant. This is the same calculation as
gamma_period_figure.py, which reproduces all 14 values in VF14 Table 1.

Each cluster is also tagged with its number of known pulsars (Paulo Freire's GC pulsar page) and
whether it is already in our search list (CLUSTERS in gamma_period_figure.py).

Outputs, in data/cluster_gamma/:
    harris_gamma.csv   machine-readable, one row per cluster (all 157; gamma blank where Harris
                       lacks r_c or rho_c)
    harris_gamma.txt   human-readable table sorted by gamma, with provenance header
    mwgc.dat, GCpsr.html   cached copies of the two sources, so reruns work offline and are
                       reproducible (Harris catalog source: https://physics.mcmaster.ca/~harris/mwgc.dat)

Usage:
    python harris_gamma_table.py              # use cached sources (download if missing)
    python harris_gamma_table.py --refresh    # re-download both sources first
    python harris_gamma_table.py --top 30     # also print the top 30 to the terminal

Created on Tue Oct 20 2026

@author: Annika Deutsch
@date: 10/20/2026
@title: harris_gamma_table.py
@CPU: MacBook Pro Apple M3
@Operating System: Sonoma 14.6.1
@Interpreter and version no.: python 3.12.2
"""

#%%
import argparse
import datetime
import re
from pathlib import Path

import numpy as np
import pandas as pd

from gamma_period_figure import (CLUSTERS, FREIRE_URL, HARRIS_URL, fetch, parse_harris,
                                 gamma_from_harris, parse_freire)

OUT_DIR = Path(__file__).resolve().parent / "data" / "cluster_gamma"
HARRIS_CACHE = OUT_DIR / "mwgc.dat"
FREIRE_CACHE = OUT_DIR / "GCpsr.html"
CSV_OUT = OUT_DIR / "harris_gamma.csv"
TXT_OUT = OUT_DIR / "harris_gamma.txt"

# Freire cluster names that don't reduce to a Harris ID by stripping spaces/hyphens or an "NGC nnnn"
FREIRE_ALIASES = {"glimpsec01": "GLIMPSE01"}

#%%
def load_source(url, cache, refresh):
    """ Return the text of url, from cache unless refresh is set or the cache doesn't exist yet. """
    if refresh or not cache.exists():
        text = fetch(url)
        cache.write_text(text)
        print(f"Downloaded {url} -> {cache.name}")
    return cache.read_text()

def freire_counts(html, harris_ids):
    """ Number of known pulsars per cluster on Freire's page, keyed by Harris ID.
        Freire headers look like "M28 (NGC 6626)", "47 Tucanae (NGC 104)", "Terzan 5", "Glimpse-C01".
    """
    from bs4 import BeautifulSoup

    norm = lambda s: re.sub(r"[\s\-_]", "", s).lower()
    by_norm = {norm(h): h for h in harris_ids}

    anchor_to_harris = {}
    for th in BeautifulSoup(html, "html.parser").find_all("th"):
        a = th.find("a", attrs={"name": True})
        if a is None or "Pulsars in" not in th.get_text():
            continue
        label = th.get_text(" ", strip=True).replace("Pulsars in", "").strip()
        ngc = re.search(r"NGC\s*(\d+)", label)
        key = f"NGC {ngc.group(1)}" if ngc else by_norm.get(norm(label)) or FREIRE_ALIASES.get(norm(label))
        if key not in harris_ids:
            raise KeyError(f"Can't match Freire cluster '{label}' to a Harris ID; add it to FREIRE_ALIASES")
        anchor_to_harris[a["name"]] = key

    psrs = parse_freire(html)
    return psrs["anchor"].map(anchor_to_harris).value_counts()

def build_table(harris_text, freire_html):
    t = gamma_from_harris(parse_harris(harris_text))
    t.index.name = "cluster"
    t["log_gamma"] = np.log10(t["gamma"])
    t["log_Gamma_tot"] = np.log10(t["Gamma_tot"])
    # Sanity check on Harris's rho_c: light inside a uniform-density core sphere vs the whole cluster's
    # light (M_V). Typical clusters give ~0.1-0.25; > 1 is impossible and means rho_c and/or r_c is off.
    L_core = (4.0 / 3.0) * np.pi * (10**t["log_rc_pc"])**3 * 10**t["log_rho_c"]
    L_tot = 10**(-0.4 * (t["M_V"] - 4.83))
    t["L_core_over_L_tot"] = L_core / L_tot
    t["structure_suspect"] = t["L_core_over_L_tot"] > 1
    t["n_psr_known"] = freire_counts(freire_html, t.index).reindex(t.index).fillna(0).astype(int)
    t["in_search_list"] = t.index.isin([h for _, h in CLUSTERS.values()])
    t = t.sort_values("gamma", ascending=False, na_position="last")
    t.insert(0, "rank", np.where(t["gamma"].notna(), np.arange(1, len(t) + 1), -1))
    cols = ["rank", "other_name", "ra", "dec", "l_deg", "b_deg", "R_sun_kpc", "rc_arcmin", "log_rc_pc",
            "log_rho_c", "M_V", "core_collapsed", "gamma", "log_gamma", "Gamma_tot", "log_Gamma_tot",
            "L_core_over_L_tot", "structure_suspect", "n_psr_known", "in_search_list"]
    return t[cols]

#%%
def format_text_table(t, freire_date):
    """ Fixed-width table sorted by gamma, with a provenance header and the no-gamma clusters listed last. """
    has = t[t["gamma"].notna()]
    lacks = t[t["gamma"].isna()]

    header = f"""Single-binary encounter rate gamma for Milky Way globular clusters
Generated {datetime.date.today().isoformat()} by harris_gamma_table.py

gamma     = sqrt(rho_c) / r_c,    normalized to M4 (NGC 6121) -- Verbunt & Freire 2014, Eq. 2
            single-binary encounter rate: how often a given binary is disrupted (what kind of pulsars)
Gamma_tot = rho_c^1.5 * r_c^2,     normalized to M4 (NGC 6121) -- Verbunt & Freire 2014, Eq. 1
            total encounter rate: how many binaries/pulsars the cluster makes (how many pulsars)
Structural parameters: Harris (1996, 2010 edition), {HARRIS_URL}
Known pulsars: P. Freire's GC pulsar page ({FREIRE_URL}), cached copy dated {freire_date}

Columns: r_c in arcmin and log pc; log rho_c in L_sun/pc^3; CC = core-collapsed ('c' in Harris; r_c is
then poorly defined and gamma correspondingly uncertain); N_psr = known pulsars; * = in our search list;
! = Harris structure internally inconsistent: a uniform core of radius r_c and density rho_c would hold
more light than the whole cluster (M_V), so rho_c and/or r_c -- and hence gamma, Gamma_tot -- are unreliable.
{len(has)} of {len(t)} clusters have the r_c and rho_c needed for gamma.
"""
    fmt = "{:>4} {:<11} {:<12} {:<12} {:<12} {:>6} {:>6} {:>7} {:>6} {:>2} {:>8} {:>9} {:>5} {:>1} {:>1}"
    colnames = fmt.format("Rank", "Cluster", "Alt name", "RA (J2000)", "Dec (J2000)", "R_sun", "r_c",
                          "log r_c", "log ρc", "CC", "gamma", "Gamma_tot", "N_psr", "*", "!")
    units = fmt.format("", "", "", "", "", "(kpc)", "(')", "(pc)", "", "", "(γ_M4)", "(Γ_M4)", "", "", "")
    rule = "-" * len(colnames)

    def row(r, rank):
        return fmt.format(rank, r.Index, r.other_name, r.ra, r.dec, f"{r.R_sun_kpc:.1f}",
                          f"{r.rc_arcmin:.2f}" if not np.isnan(r.rc_arcmin) else "--",
                          f"{r.log_rc_pc:.2f}" if not np.isnan(r.log_rc_pc) else "--",
                          f"{r.log_rho_c:.2f}" if not np.isnan(r.log_rho_c) else "--",
                          "c" if r.core_collapsed else "",
                          f"{r.gamma:.2f}" if not np.isnan(r.gamma) else "--",
                          f"{r.Gamma_tot:.3g}" if not np.isnan(r.Gamma_tot) else "--",
                          r.n_psr_known or "", "*" if r.in_search_list else "",
                          "!" if r.structure_suspect else "")

    lines = [header, colnames, units, rule]
    lines += [row(r, r.rank) for r in has.itertuples()]
    lines += ["", f"No gamma (Harris lacks r_c and/or rho_c): {len(lacks)} clusters", rule]
    lines += [row(r, "") for r in lacks.itertuples()]
    return "\n".join(lines) + "\n"

#%%
def main():
    parser = argparse.ArgumentParser(description="Compute VF14 single-binary encounter rate gamma for all Harris (2010) globular clusters")
    parser.add_argument("--refresh", action="store_true", help="Re-download the Harris catalog and Freire's page instead of using the cached copies")
    parser.add_argument("--top", type=int, default=0, help="Also print the top N clusters by gamma to the terminal")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    harris_text = load_source(HARRIS_URL, HARRIS_CACHE, args.refresh)
    freire_html = load_source(FREIRE_URL, FREIRE_CACHE, args.refresh)
    freire_date = datetime.date.fromtimestamp(FREIRE_CACHE.stat().st_mtime).isoformat()

    t = build_table(harris_text, freire_html)
    t.to_csv(CSV_OUT, float_format="%.4g")
    text = format_text_table(t, freire_date)
    TXT_OUT.write_text(text)
    print(f"Wrote {CSV_OUT} and {TXT_OUT} ({t['gamma'].notna().sum()} clusters with gamma)")

    if args.top:
        lines = text.splitlines()
        start = next(i for i, l in enumerate(lines) if l.startswith("Rank"))
        print("\n".join(lines[start:start + 3 + args.top]))

if __name__ == "__main__":
    main()
# %%
