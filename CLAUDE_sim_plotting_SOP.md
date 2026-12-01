# Simulation & Plotting SOP

Living document tracking work on: (1) understanding `fake_pulsar.py`'s simulation
capabilities, (2) the shared plotting infrastructure for this repo, and (3) the
paper figures built with it (pipeline-testing section). Append a dated entry to
the Session Log for each work session; keep Current State current as things change.

This started as a plain Python package + driver script. As of 2026-09-15 it's also
wrapped by a Claude Code skill, `.claude/skills/sim-plotting/SKILL.md` (invoke via
`/sim-plotting` or let it auto-trigger on figure-related requests), which enforces the
workflow below (read SOP → use shared style/reusable plotters → run in `pulsar` env →
inspect the PNG → update this SOP) whenever a new or updated figure is requested. The
underlying `plotting/` package and `make_paper_figures.py` are still plain importable
Python — the skill just makes sure they're used consistently instead of writing ad hoc
matplotlib per figure.

---

## Current State (as of 2026-09-15)

### Plotting infrastructure

```
plotting/
├── __init__.py
├── style.py     # shared rcParams, Okabe-Ito colorblind-safe palette, save_figure()
└── figures.py   # reusable plot_*() functions, each takes raw arrays + optional ax
make_paper_figures.py   # driver: sweeps fake_pulsar.py knobs, calls plotting/, saves to figures/
```

- `plotting/style.py`: `set_style()` applies shared rcParams (font sizes, figure size,
  no top/right spines, light grid). `save_figure(fig, name, subdir=None, formats=("pdf","png"))`
  writes to `pulsar_scripts/figures/` (gitignored — treated as regenerable build output,
  per decision below).
- `plotting/figures.py`: `plot_timeseries`, `plot_power_spectrum`, `plot_amplitude_distribution`,
  `plot_glitch_comparison`, `plot_dm_sensitivity`. Each returns the `ax` it drew on, so panels
  compose into multi-panel figures.
- `make_paper_figures.py`: sets `matplotlib.use("Agg")` before importing `fake_pulsar` —
  required because `fake_pulsar.generate_pulse_timeseries()` calls `plt.show()` internally
  when `--modulate_amp_log`/`--modulate_amp_power`/`--modulate_FWHM` are used (diagnostic
  plots left in from development); Agg makes those calls no-ops instead of popping windows
  or blocking. Imports `fake_pulsar`'s generator functions directly rather than shelling out
  to its CLI, so each figure can sweep one knob at a time.

Run with the `pulsar` conda env active (needed for `fake_pulsar.py`'s `from presto import presto`):
```bash
source /opt/anaconda3/etc/profile.d/conda.sh && conda activate pulsar
python make_paper_figures.py --figs all
python make_paper_figures.py --figs amplitude_distributions   # or any single target
```

Current figure targets, all producing `figures/<name>.{pdf,png}`:

| Target | What it shows |
|---|---|
| `amplitude_distributions` | Log-normal vs. power-law (α=2) vs. fixed pulse-amplitude distributions, via `fake_pulsar.draw_lognormal`/`draw_power_law` |
| `nulling` | Timeseries panels with pulsar nulling off vs. on (`p_null=0.3`) |
| `rednoise` | Binned power spectra for injected red-noise spectral indices [-1.5, -2.5, -3.5] vs. white noise |
| `glitches` | Raw vs. `smooth_glitches.py`-cleaned timeseries around one injected baseline-offset glitch, with the detected window shaded |
| `dm_sensitivity` | Refactor of `dm_curve.py`'s amplitude-loss-vs-ΔDM curve (Cordes 2002 Eq. 21) through the shared style, for a few trial periods at a placeholder cluster DM=33 pc cm⁻³ |

**Open/placeholder:** `dm_sensitivity` still uses generic placeholder cluster parameters
(DM=33, freq=1.2 GHz, bandwidth=0.1 GHz, ducy=0.05) rather than a specific real cluster
from the actual survey data — swap in real values before this goes in the paper.

### Bug found & fixed: `smooth_glitches.py` `detect_glitches()`

**Symptom:** building the `glitches` figure showed the "cleaned" trace still sitting at
the injected glitch's elevated plateau instead of being flattened back to baseline.

**Root cause:** `detect_glitches()` computed a median-filtered envelope and residual
(`resid`, `std_resid`) but never used them for detection — `glitch_mask` was driven
purely by `np.abs(derivative - mean) > sigma_thresh * std`, a single-sample
derivative-jump test. `fake_pulsar.add_glitches()` injects a **flat, constant offset**
across a window (a step up, then a step down later) — so only the two edge samples have
anomalous derivative; the plateau interior has normal local derivative statistics by
construction and was invisible to the detector except at its edges.

A naive fix (just OR-ing in the already-computed `resid`/`std_resid`) would not have
worked either: the median-filter envelope (fixed kernel = 50 samples regardless of
series length) *adapts* to a sustained plateau within about half a kernel width, so a
locally-adaptive baseline can't flag a sustained offset as anomalous almost by
definition — only a baseline that stays anchored *outside* the glitch (i.e. a **global**
robust statistic, valid as long as glitches are a minority of the data) can.

**Fix implemented** (`smooth_glitches.py::detect_glitches`, added block after the
existing derivative test): a second mask using the **signed** pulse's global median and
MAD (`robust_std = 1.4826 * MAD`), OR'd into `glitch_mask`. Using the signed pulse
(not `abs(pulse)`, which is half-normal) matters — the 1.4826 MAD→σ conversion factor
is only valid for normally-distributed data; an earlier attempt using `abs(pulse)`
underestimated σ and caused false positives on clean white noise (caught by the
existing `test_detect_glitches_finds_none_in_clean_timeseries` regression test).

**Verified:**
- All 3 glitches in a synthetic multi-glitch series are now fully bounded (widths
  ~1000 samples, matching the injected window) when their random per-glitch scale
  factor puts them meaningfully above the noise floor; a glitch scaled below the noise
  floor is correctly *not* recovered (physically expected — you can't detect signal
  below noise).
- `tests/test_denoise_idempotence.py::test_detect_glitches_finds_none_in_clean_timeseries`
  still passes (no false positives introduced on clean data).
- Two new regression tests added to `tests/test_denoise_idempotence.py`:
  - `test_detect_glitches_flags_whole_plateau_not_just_edges`
  - `test_interpolate_removes_plateau_glitch`
- Full fast suite: `pytest tests/ -m "not slow"` → **21 passed** (19 pre-existing + 2 new).

**Status:** Fix + tests are in the working tree, **not committed** (holding per
explicit instruction — don't commit until told to).

### Decisions made this session

- Plotting infra scope: consistent visual style + reusable pipeline-stage plotters +
  sweep driver script + save/output conventions (all four, not a subset).
- Location: a Python module in `pulsar_scripts` (`plotting/` + `make_paper_figures.py`),
  not a `.claude/skills/` Claude Code skill.
- `figures/` added to `.gitignore` — generated output, not tracked.
- Glitch-detection bug: fix it now rather than working around it in the demo or just
  documenting the limitation.

---

## Open items / next steps

1. Swap placeholder cluster parameters in `fig_dm_sensitivity` for a real cluster's
   actual DM/frequency/bandwidth/duty-cycle.
2. Build a fake-pulsar-recovery-vs-injected-S/N figure (mirrors `tests/test_fake_pulsar_recovery.py`'s
   slow test) — not yet started.
3. Decide commit strategy: likely split into (a) `smooth_glitches.py` fix + its tests,
   (b) new `plotting/`/`make_paper_figures.py` infra, kept as separate commits.
4. ~~Consider whether a real Claude Code skill wrapping this workflow is wanted~~ — done
   2026-09-15, see `.claude/skills/sim-plotting/SKILL.md`.
5. Add frequency dependence to `fake_pulsar.py` (spectral index, scattering, intra-channel
   smearing, scintillation). Still at the thinking stage; tracked with details in
   `CurrentAndFutureWork.md` under To-do → Later.

---

## Session Log

### 2026-09-15

- Summarized `fake_pulsar.py`'s simulation features (timing model, amplitude modulation
  via log-normal/power-law, FWHM modulation, nulling, red-noise injection, glitches,
  binned power spectrum helper) and surveyed related scripts (`simple_rednoise_sim.py`,
  `smooth_glitches.py`, `medfilt_deredden.py`, `max_bin_dev.py`, `dm_curve.py`) for a
  paper section on pipeline testing.
- Scoped and built the `plotting/` module + `make_paper_figures.py` driver (see Current
  State above).
- Generated 5 demo figures: `amplitude_distributions`, `nulling`, `rednoise`, `glitches`,
  `dm_sensitivity`.
- Found and fixed the `detect_glitches()` plateau-detection bug in `smooth_glitches.py`
  (see above); added 2 regression tests; full fast suite passes (21/21).
- Regenerated the `glitches` figure post-fix with realistic parameters (faint pulsar
  signal relative to noise floor, single strong glitch) — now shows a full, clean
  detect → interpolate → recover cycle.
- Created this SOP document.
- Wrapped the workflow in a Claude Code skill, `.claude/skills/sim-plotting/SKILL.md`,
  so future figure requests consistently: read this SOP first, use `plotting/style.py` +
  `plotting/figures.py` rather than ad hoc matplotlib, register new figures as
  `fig_<name>()` in `make_paper_figures.py`, run in the `pulsar` conda env, inspect the
  actual PNG before calling it done, prefer fixing a real underlying bug over dodging it
  with parameter choices, and append back to this SOP when finished.
- Nothing committed yet, per instruction.

### 2026-09-30

- Added `gamma_period_figure.py` (standalone, not part of `make_paper_figures.py` since it
  isn't simulation output; still uses `plotting/style.py` and writes `figures/gamma_vs_period.{pdf,png}`).
  Spin period of known GC pulsars vs cluster single-binary encounter rate γ (Verbunt & Freire 2014),
  with our discoveries overplotted as vermillion stars (known pulsars: blue circles).
- Data in `data/gc_pulsars/`: `clusters.csv` (γ + Harris 2010 inputs), `known_pulsars.csv`
  (Freire GCpsr page, retrieved 2026-09-30, 113 pulsars), `new_pulsars.csv` (hand-edited, empty for now).
  `--refresh` re-downloads both sources and rewrites the first two for the `CLUSTERS` dict.
- VF14 Table 1 only lists clusters with ≥3 pulsars in 2012, so 7 of the 13 requested clusters
  (Ter 1, Ter 9, Ter 6, Liller 1, NGC 7099, NGC 6712, NGC 6544) aren't in it. γ is instead
  computed for all clusters from VF14 Eq. 2 (γ ∝ √ρ_c / r_c, scaled to M4) with Harris (2010)
  r_c, R_sun, log ρ_c — reproduces all 14 Table 1 values exactly to 0.1.
- Ter 9 and Liller 1 have no known pulsars (no table on Freire's page); they appear only as
  labelled guide lines.

### 2026-10-01

- `gamma_period_figure.py` now also writes `figures/gamma_vs_period_density.{pdf,png}`: 2D histogram
  of known pulsars in log γ – log P (default 0.2 dex bins, `--xbin`/`--ybin`), viridis with LogNorm
  colorbar (most occupied bins hold 1 pulsar, max ~25 in Ter 5), empty bins blank, cluster γ marked
  by top/bottom ticks + labels, new discoveries overplotted as stars (not counted). Scatter figure
  unchanged; legend there is framed and reads "Previously known pulsars". Shared axis/label code
  lives in `label_clusters()`.
- Caveat: γ takes only 13 discrete values, so x-bins merge clusters with similar γ (NGC 6441,
  Ter 1, Ter 5, NGC 6440 all fall in one 0.2-dex bin).
