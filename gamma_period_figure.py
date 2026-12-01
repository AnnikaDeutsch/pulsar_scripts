"""
Spin period of globular cluster pulsars vs. the cluster's single-binary encounter rate gamma
(Verbunt & Freire 2014), with pulsars from our own search overplotted in a different style.

Data live in data/gc_pulsars/ as plain CSVs so the figure can be regenerated offline:
    clusters.csv        one row per cluster: gamma (in units of gamma_M4) and the Harris (2010)
                        structural parameters it was computed from
    known_pulsars.csv   every known pulsar in those clusters, from Paulo Freire's GC pulsar page
    new_pulsars.csv     pulsars discovered in our search -- edit by hand, one row per pulsar

gamma is computed from VF14 Eq. 2, gamma ∝ rho_c^0.5 / r_c, scaled to M4, using r_c (arcmin),
R_sun and log rho_c from the Harris (1996, 2010 edition) catalog -- the same inputs VF14 used.
This reproduces all 14 values in VF14 Table 1 to the quoted precision, and extends to the
clusters Table 1 omits (it only lists clusters with >= 3 pulsars as of 2012).

Two figures are written: a scatter plot (gamma_vs_period) and a 2D-histogram density plot of the
known pulsars (gamma_vs_period_density), both with new discoveries overplotted as stars.

Usage:
    python gamma_period_figure.py              # plot from the CSVs
    python gamma_period_figure.py --refresh    # re-download Freire's page + Harris catalog,
                                               # rewrite clusters.csv and known_pulsars.csv, then plot

To add a cluster: add it to CLUSTERS below and run with --refresh.
To add a new discovery: append a row to data/gc_pulsars/new_pulsars.csv (cluster must match a
name in CLUSTERS) and rerun.

Created on Wed Sep 30 2026

@author: Annika Deutsch
@date: 9/30/2026
@title: gamma_period_figure.py
@CPU: MacBook Pro Apple M3
@Operating System: Sonoma 14.6.1
@Interpreter and version no.: python 3.12.2
"""

#%%
import argparse
import datetime
import re
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm

from plotting.style import set_style, save_figure, COLORS

DATA_DIR = Path(__file__).resolve().parent / "data" / "gc_pulsars"
CLUSTERS_CSV = DATA_DIR / "clusters.csv"
KNOWN_CSV = DATA_DIR / "known_pulsars.csv"
NEW_CSV = DATA_DIR / "new_pulsars.csv"

FREIRE_URL = "https://www3.mpifr-bonn.mpg.de/staff/pfreire/GCpsr.html"
HARRIS_URL = "https://physics.mcmaster.ca/~harris/mwgc.dat"

# Display name -> (anchor name on Freire's page, ID in the Harris catalog).
# An anchor of None means the cluster has no known pulsars (no table on Freire's page).
CLUSTERS = {
    "Terzan 1": ("Terzan1", "Terzan 1"),
    "NGC 6522": ("NGC6522", "NGC 6522"),
    "Terzan 9": (None, "Terzan 9"),
    "Terzan 6": ("Terzan6", "Terzan 6"),
    "NGC 6440": ("NGC6440", "NGC 6440"),
    "Terzan 5": ("Terzan5", "Terzan 5"),
    "Liller 1": (None, "Liller 1"),
    "NGC 7099": ("M30", "NGC 7099"),
    "NGC 6712": ("NGC6712", "NGC 6712"),
    "NGC 6544": ("NGC6544", "NGC 6544"),
    "NGC 6624": ("NGC6624", "NGC 6624"),
    "NGC 6441": ("NGC6441", "NGC 6441"),
    "NGC 6752": ("NGC6752", "NGC 6752"),
}

GAMMA_REF_CLUSTER = "NGC 6121" # M4; VF14 quote gamma in units of gamma_M4

#%%
def fetch(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read().decode("utf-8", errors="replace")

def parse_harris(text):
    """ Parse every cluster in the Harris catalog: names, position and R_sun (Part I), and r_c,
        log rho_c, core-collapse flag (Part III). The file is fixed-width with blank fields, so
        columns are sliced by position; missing values come back as NaN.

    Returns
    -------
    DataFrame indexed by Harris ID with columns other_name, ra, dec, l_deg, b_deg, R_sun_kpc,
    M_V (integrated absolute V magnitude, Part II), rc_arcmin, log_rho_c, core_collapsed
    """
    lines = text.splitlines()
    part1 = next(i for i, l in enumerate(lines) if "Part I:" in l)
    part2 = next(i for i, l in enumerate(lines) if "Part II:" in l)
    part3 = next(i for i, l in enumerate(lines) if "Part III:" in l)

    def num(s):
        try:
            return float(s)
        except ValueError:
            return np.nan

    pos = {}
    for l in lines[part1:part2]:
        name = l[:12].strip()
        if name and not np.isnan(num(l[66:74])):
            pos[name] = dict(other_name=l[12:25].strip(), ra=l[25:37].strip(), dec=l[37:50].strip(),
                             l_deg=num(l[50:59]), b_deg=num(l[59:67]), R_sun_kpc=num(l[66:74]))

    mag = {}
    for l in lines[part2:part3]:
        name = l[:12].strip()
        if name in pos:
            mag[name] = num(l[46:54])

    struct = {}
    for l in lines[part3:]:
        name = l[:12].strip()
        if name in pos:
            struct[name] = dict(rc_arcmin=num(l[58:64]), log_rho_c=num(l[78:86]),
                                core_collapsed=l[56:58].strip().startswith("c"))

    df = pd.DataFrame.from_dict(pos, orient="index")
    df["M_V"] = pd.Series(mag)
    return df.join(pd.DataFrame.from_dict(struct, orient="index"))

def gamma_from_harris(harris):
    """ Encounter rates from Harris structural parameters, both in units of M4's value (VF14):
        gamma     single-binary encounter rate, VF14 Eq. 2: gamma ∝ sqrt(rho_c) / r_c
        Gamma_tot total cluster encounter rate,  VF14 Eq. 1: Gamma ∝ rho_c^1.5 r_c^2
    """
    rc_pc = harris["R_sun_kpc"] * 1e3 * np.radians(harris["rc_arcmin"] / 60.0)
    log_gamma = 0.5 * harris["log_rho_c"] - np.log10(rc_pc)
    log_Gamma = 1.5 * harris["log_rho_c"] + 2.0 * np.log10(rc_pc)
    out = harris.copy()
    out["log_rc_pc"] = np.log10(rc_pc)
    out["gamma"] = 10**(log_gamma - log_gamma[GAMMA_REF_CLUSTER])
    out["Gamma_tot"] = 10**(log_Gamma - log_Gamma[GAMMA_REF_CLUSTER])
    return out

def parse_freire(html):
    """ Every pulsar row on Freire's GC pulsar page, tagged with its cluster's anchor name.

    Returns
    -------
    DataFrame with columns anchor, psr, period_ms, dm, pb_days (NaN for isolated pulsars)
    """
    from bs4 import BeautifulSoup # only needed for --refresh

    def num(s):
        m = re.match(r"-?[\d.]+", s.replace("−", "-"))
        return float(m.group()) if m else np.nan

    soup = BeautifulSoup(html, "html.parser")
    anchor, rows = None, []
    for tr in soup.find_all("tr"):
        a = tr.find("a", attrs={"name": True})
        if tr.find("th") and a is not None and "Pulsars in" in tr.get_text():
            anchor = a["name"]
            continue
        tds = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        if anchor is None or len(tds) < 6:
            continue
        # columns: name, offset, P0, Pdot, DM, Pb, x, e, mc, notes, refs
        rows.append(dict(anchor=anchor, psr=tds[0].replace("−", "-"),
                         period_ms=num(tds[2]), dm=num(tds[4]), pb_days=num(tds[5])))
    return pd.DataFrame(rows)

def refresh():
    """ Re-download both sources and rewrite clusters.csv and known_pulsars.csv for CLUSTERS. """
    today = datetime.date.today().isoformat()
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    harris = gamma_from_harris(parse_harris(fetch(HARRIS_URL)))
    missing = [h for _, h in CLUSTERS.values() if h not in harris.index or np.isnan(harris.loc[h, "gamma"])]
    if missing:
        raise KeyError(f"Not in Harris catalog, or missing r_c / rho_c needed for gamma: {missing}")
    clusters = pd.DataFrame([dict(cluster=name, harris_id=h, freire_anchor=a or "",
                                  **harris.loc[h, ["R_sun_kpc", "rc_arcmin", "log_rc_pc", "log_rho_c",
                                                   "core_collapsed", "gamma"]].to_dict())
                             for name, (a, h) in CLUSTERS.items()])
    clusters["gamma"] = clusters["gamma"].round(2)
    clusters["log_rc_pc"] = clusters["log_rc_pc"].round(3)
    clusters["gamma_source"] = "VF14 Eq. 2 with Harris (2010) r_c, R_sun, rho_c; scaled to M4"
    clusters.to_csv(CLUSTERS_CSV, index=False)

    psrs = parse_freire(fetch(FREIRE_URL))
    anchor_to_name = {a: name for name, (a, _) in CLUSTERS.items() if a}
    absent = set(anchor_to_name) - set(psrs["anchor"])
    if absent:
        raise KeyError(f"No table on Freire's page for anchors: {sorted(absent)}")
    known = psrs[psrs["anchor"].isin(anchor_to_name)].copy()
    known.insert(0, "cluster", known.pop("anchor").map(anchor_to_name))
    bad = known["period_ms"].isna()
    if bad.any():
        print(f"WARNING: dropping pulsars with unparseable periods:\n{known[bad]}")
        known = known[~bad]
    known["source"] = f"Freire GC pulsar page, retrieved {today}"
    known.to_csv(KNOWN_CSV, index=False)

    print(f"Wrote {CLUSTERS_CSV.name} ({len(clusters)} clusters) and {KNOWN_CSV.name} ({len(known)} pulsars)")
    print(known.groupby("cluster").size().to_string())

#%%
def spread_labels(x, min_sep):
    """ Nudge sorted positions apart so neighbours are at least min_sep apart, keeping the group centred. """
    order = np.argsort(x)
    xs = np.asarray(x, dtype=float)[order]
    out = xs.copy()
    for _ in range(200):
        moved = False
        for i in range(1, len(out)):
            gap = out[i] - out[i-1]
            if gap < min_sep:
                shift = (min_sep - gap) / 2
                out[i-1] -= shift
                out[i] += shift
                moved = True
        if not moved:
            break
    result = np.empty_like(out)
    result[order] = out
    return result

def label_clusters(ax, gamma, ticks=False):
    """ Set log axes and x-limits from the cluster gammas, and label each cluster along the top.
        Labels are spread apart where clusters have near-identical gamma, with a leader line to the true value.
        ticks=True also draws a short dark tick at each cluster's gamma (for plots without guide lines).
    """
    ax.set_xscale("log")
    ax.set_yscale("log")
    xmin, xmax = gamma.min() / 2, gamma.max() * 2
    ax.set_xlim(xmin, xmax)
    logx = np.log10(gamma.values)
    label_x = 10**spread_labels(logx, min_sep=0.022 * np.log10(xmax / xmin))
    for name, gx, lx in zip(gamma.index, gamma.values, label_x):
        ax.annotate(name, xy=(gx, 1.0), xycoords=("data", "axes fraction"),
                    xytext=(lx, 1.03), textcoords=("data", "axes fraction"),
                    rotation=90, ha="center", va="bottom", fontsize=7, color="0.3",
                    arrowprops=dict(arrowstyle="-", color="0.7", lw=0.5, shrinkA=0, shrinkB=0))
        if ticks:
            for y0, y1 in [(0.0, 0.025), (0.975, 1.0)]:
                ax.plot([gx, gx], [y0, y1], transform=ax.get_xaxis_transform(),
                        color="0.25", lw=0.9, clip_on=False, zorder=4)
    ax.set_xlabel(r"Single-binary encounter rate $\gamma$ ($\gamma_{\mathrm{M4}}$)")
    ax.set_ylabel("Spin period (ms)")
    ax.grid(False)

def plot_gamma_period(clusters, known, new, ax=None):
    """ P vs gamma: known pulsars as small circles, new discoveries as stars, faint guide line per cluster. """
    if ax is None:
        _, ax = plt.subplots(figsize=(7.0, 4.8))

    gamma = clusters.set_index("cluster")["gamma"]
    for g in gamma:
        ax.axvline(g, color="0.85", lw=0.8, zorder=0)

    ax.scatter(known["cluster"].map(gamma), known["period_ms"], s=18, marker="o",
               facecolor=COLORS["blue"], edgecolor="white", linewidth=0.5, alpha=0.8,
               label=f"Previously known pulsars (N = {len(known)})", zorder=2)
    if len(new):
        ax.scatter(new["cluster"].map(gamma), new["period_ms"], s=110, marker="*",
                   facecolor=COLORS["vermillion"], edgecolor="black", linewidth=0.6,
                   label=f"This work (N = {len(new)})", zorder=3)

    label_clusters(ax, gamma)
    ax.legend(loc="upper left", frameon=True, fancybox=False, framealpha=1.0,
              edgecolor="0.6", facecolor="white", borderpad=0.6)
    return ax

def plot_gamma_period_density(clusters, known, new, ax=None, xbin_dex=0.2, ybin_dex=0.2):
    """ 2D histogram of known pulsars in log(gamma)-log(P) space, with a log-scaled viridis colorbar
        of counts per bin (empty bins left blank). New discoveries are overplotted as stars, not counted.

    Parameters
    ----------
    xbin_dex, ybin_dex : float
        bin widths in dex of gamma and of period
    """
    if ax is None:
        _, ax = plt.subplots(figsize=(7.6, 4.8))

    gamma = clusters.set_index("cluster")["gamma"]
    label_clusters(ax, gamma, ticks=True)
    xmin, xmax = ax.get_xlim()

    logx = np.log10(known["cluster"].map(gamma))
    logy = np.log10(known["period_ms"])
    xedges = np.arange(np.floor(np.log10(xmin) / xbin_dex), np.ceil(np.log10(xmax) / xbin_dex) + 1) * xbin_dex
    yedges = np.arange(np.floor(logy.min() / ybin_dex) - 1, np.ceil(logy.max() / ybin_dex) + 2) * ybin_dex
    counts, _, _ = np.histogram2d(logx, logy, bins=[xedges, yedges])
    counts = np.ma.masked_equal(counts, 0)

    mesh = ax.pcolormesh(10**xedges, 10**yedges, counts.T, cmap="viridis",
                         norm=LogNorm(vmin=1, vmax=counts.max()), shading="flat", zorder=1)
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(10**yedges[0], 10**yedges[-1])

    cbar = ax.figure.colorbar(mesh, ax=ax, pad=0.02)
    cbar.set_label(f"Previously known pulsars per bin\n({xbin_dex:g} dex in $\\gamma$ $\\times$ {ybin_dex:g} dex in P)")
    cticks = [t for t in [1, 2, 5, 10, 20, 50, 100] if t <= counts.max()]
    cbar.set_ticks(cticks)
    cbar.set_ticklabels([str(t) for t in cticks])
    cbar.minorticks_off()

    if len(new):
        ax.scatter(new["cluster"].map(gamma), new["period_ms"], s=110, marker="*",
                   facecolor=COLORS["vermillion"], edgecolor="black", linewidth=0.6,
                   label=f"This work (N = {len(new)})", zorder=3)
        ax.legend(loc="upper left", frameon=True, fancybox=False, framealpha=1.0,
                  edgecolor="0.6", facecolor="white", borderpad=0.6)
    return ax

def load_data():
    clusters = pd.read_csv(CLUSTERS_CSV)
    known = pd.read_csv(KNOWN_CSV)
    new = pd.read_csv(NEW_CSV, comment="#")
    for label, df in [("known_pulsars.csv", known), ("new_pulsars.csv", new)]:
        unknown = set(df["cluster"]) - set(clusters["cluster"])
        if unknown:
            raise KeyError(f"{label} has clusters not in clusters.csv: {sorted(unknown)} "
                           "(add them to CLUSTERS and run --refresh)")
    return clusters, known, new

#%%
def main():
    parser = argparse.ArgumentParser(description="Plot GC pulsar spin period vs cluster single-binary encounter rate gamma")
    parser.add_argument("--refresh", action="store_true", help="Re-download Freire's page and the Harris catalog and rewrite the CSVs first")
    parser.add_argument("-o", default="gamma_vs_period", help="Output figure name (written to figures/ as .pdf and .png); the density plot gets a _density suffix")
    parser.add_argument("--xbin", type=float, default=0.2, help="Density plot bin width in log10(gamma), dex")
    parser.add_argument("--ybin", type=float, default=0.2, help="Density plot bin width in log10(period), dex")
    args = parser.parse_args()

    if args.refresh:
        refresh()

    set_style()
    clusters, known, new = load_data()
    fig, ax = plt.subplots(figsize=(7.0, 4.8))
    plot_gamma_period(clusters, known, new, ax=ax)
    for p in save_figure(fig, args.o):
        print(f"Saved {p}")

    fig, ax = plt.subplots(figsize=(7.6, 4.8))
    plot_gamma_period_density(clusters, known, new, ax=ax, xbin_dex=args.xbin, ybin_dex=args.ybin)
    for p in save_figure(fig, f"{args.o}_density"):
        print(f"Saved {p}")

if __name__ == "__main__":
    main()
# %%
