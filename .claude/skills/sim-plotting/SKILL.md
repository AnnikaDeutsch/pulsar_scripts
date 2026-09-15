---
name: sim-plotting
description: Use whenever creating, updating, or regenerating a matplotlib figure in pulsar_scripts for the paper's pipeline-testing section — any figure built from fake_pulsar.py simulation output (amplitude distributions, nulling, rednoise, glitches, DM sensitivity, recovery curves, etc). Ensures every figure shares the same style, lives in the same reusable driver, and the SOP stays up to date. Triggers on "make a figure", "plot the simulation", "paper figure", "add a figure for X feature", or similar.
version: 0.1.0
---

# Sim Plotting

Keeps every paper figure built from `fake_pulsar.py` (and the other simulation/cleaning
scripts) visually consistent and reusable, instead of one-off ad hoc matplotlib code per
figure. Three files carry this:

- `plotting/style.py` — shared rcParams, the Okabe-Ito colorblind-safe categorical
  palette (`COLORS`, `CATEGORICAL`), `SEQUENTIAL_CMAP` (`"viridis"`, for ordered
  sweeps), `set_style()`, and `save_figure(fig, name, subdir=None, formats=("pdf","png"))`
  which writes to `pulsar_scripts/figures/` (gitignored — regenerable build output).
- `plotting/figures.py` — reusable `plot_*()` functions (`plot_timeseries`,
  `plot_power_spectrum`, `plot_amplitude_distribution`, `plot_glitch_comparison`,
  `plot_dm_sensitivity`, ...). Each takes raw arrays plus an optional `ax` and returns
  the `ax` it drew on, so panels compose into multi-panel figures.
- `make_paper_figures.py` — the driver. Each figure is a `fig_<name>()` function
  registered in the `FIGS` dict, calling `fake_pulsar.py`'s (or `smooth_glitches.py`'s,
  `dm_curve.py`'s, ...) actual functions directly — not shelling out to their CLIs — so
  parameters can be swept precisely. Run via `python make_paper_figures.py --figs <name>`
  or `--figs all`.

**`CLAUDE_sim_plotting_SOP.md`** (repo root) is the living record of this work: current
figure set, decisions made, bugs found/fixed, open items, and a dated session log.
Read it first when picking this up; append to it when you're done (see Workflow below).

## When to use this skill

Any time you're about to write matplotlib code for this repo's simulation/pipeline-testing
figures — whether adding a brand new figure, tweaking an existing one, or investigating why
a figure looks wrong. Also applies if the user asks to visualize a new `fake_pulsar.py`
knob (e.g. a feature not yet in the table below) or a new cleaning/scoring step.

## Workflow

1. **Read `CLAUDE_sim_plotting_SOP.md`** for current state — what figures exist, what's a
   known placeholder/open item, what's already been tried. Don't re-litigate a decision
   already recorded there without new information.
2. **Never write standalone matplotlib formatting.** Call `plotting.style.set_style()`
   once, use `plotting.style.COLORS` / `CATEGORICAL` / `SEQUENTIAL_CMAP` for all color
   choices, and reuse an existing `plotting.figures.plot_*()` function if one fits.
3. **New reusable plot shape → `plotting/figures.py`**, not inlined in
   `make_paper_figures.py`. If a figure needs a genuinely new kind of panel (not just a
   new parameter sweep of an existing one), add a `plot_*()` function there, following
   the existing signature convention (`(*data, ax=None, ...) -> ax`).
4. **New figure → a `fig_<name>()` function in `make_paper_figures.py`**, registered in
   `FIGS`. Seed randomness (`RNG_SEED = 42`, already defined at module top) for
   reproducibility. Save via `plotting.style.save_figure()`.
5. **Run it** with the `pulsar` conda env active — `fake_pulsar.py` imports `presto`:
   ```bash
   source /opt/anaconda3/etc/profile.d/conda.sh && conda activate pulsar
   python make_paper_figures.py --figs <name>
   ```
   `make_paper_figures.py` already sets `matplotlib.use("Agg")` before importing
   `fake_pulsar` — required because `generate_pulse_timeseries()` calls `plt.show()`
   internally when `--modulate_amp_log`/`--modulate_amp_power`/`--modulate_FWHM` are
   used (leftover diagnostic plots); Agg makes those no-ops instead of popping windows.
6. **Look at the actual PNG** (Read tool) before calling a figure done — don't just check
   the script exited without error. Sanity-check axes, legend, whether the effect being
   demonstrated is actually visible at the chosen parameters.
7. **If a figure exposes a real bug** in the underlying script (as happened with
   `smooth_glitches.py`'s `detect_glitches()` missing sustained plateau glitches — see
   the SOP's session log for 2026-09-15), don't just tune around it silently. Flag it,
   and prefer fixing the underlying script (with a regression test in `tests/`) over
   cherry-picking parameters that dodge the bug, unless the user says otherwise.
8. **After finishing**, append a dated entry to `CLAUDE_sim_plotting_SOP.md`'s Session
   Log, and update its Current State / Open items sections if they changed. This is what
   keeps the SOP a living document instead of going stale.
9. **Don't commit** unless explicitly asked — this repo currently has fix/figure work
   sitting uncommitted by the user's own instruction; check before assuming it's fine to
   commit new work either.

## Current figure targets

| Target | What it shows |
|---|---|
| `amplitude_distributions` | Log-normal vs. power-law (α=2) vs. fixed pulse-amplitude distributions |
| `nulling` | Timeseries with pulsar nulling off vs. on |
| `rednoise` | Binned power spectra across injected red-noise spectral indices |
| `glitches` | Raw vs. `smooth_glitches.py`-cleaned timeseries around an injected glitch, detected window shaded |
| `dm_sensitivity` | Amplitude-loss-vs-ΔDM curve (Cordes 2002 Eq. 21), several trial periods |

(This table can drift — `CLAUDE_sim_plotting_SOP.md` is the authoritative, current list;
update both when they diverge.)
