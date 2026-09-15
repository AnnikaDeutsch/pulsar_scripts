"""
Shared matplotlib style for pulsar_scripts paper figures.

Import set_style() once at the top of a figure-generating script, then use
save_figure() to write consistently-formatted output into figures/.
"""
from pathlib import Path

import matplotlib.pyplot as plt

# Okabe-Ito colorblind-safe categorical palette
COLORS = {
    "blue": "#0072B2",
    "orange": "#E69F00",
    "green": "#009E73",
    "vermillion": "#D55E00",
    "purple": "#CC79A7",
    "yellow": "#F0E442",
    "skyblue": "#56B4E9",
    "black": "#000000",
}
CATEGORICAL = [
    COLORS["blue"],
    COLORS["vermillion"],
    COLORS["green"],
    COLORS["orange"],
    COLORS["purple"],
    COLORS["skyblue"],
]

# For ordered/continuous sweeps (e.g. DM curves, spectral index sweeps)
SEQUENTIAL_CMAP = "viridis"

RC = {
    "figure.figsize": (6.0, 4.0),
    "figure.dpi": 120,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "font.size": 11,
    "axes.titlesize": 12,
    "axes.labelsize": 11,
    "legend.fontsize": 9,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.prop_cycle": plt.cycler(color=CATEGORICAL),
}

# pulsar_scripts/figures/, regardless of caller's cwd
FIGURES_DIR = Path(__file__).resolve().parent.parent / "figures"


def set_style():
    """Apply the shared rcParams. Call once near the top of a figure script."""
    plt.rcParams.update(RC)


def save_figure(fig, name, subdir=None, formats=("pdf", "png")):
    """Save a figure into pulsar_scripts/figures/[subdir]/, one file per format.

    PDF for the paper, PNG for quick-look review. Returns the list of paths written.
    """
    outdir = FIGURES_DIR / subdir if subdir else FIGURES_DIR
    outdir.mkdir(parents=True, exist_ok=True)
    paths = []
    for fmt in formats:
        path = outdir / f"{name}.{fmt}"
        fig.savefig(path, bbox_inches="tight")
        paths.append(path)
    return paths
