# pulsar_scripts

Pulsar search pipeline for archival GBT globular cluster data. Takes raw PSRFITS observations, dedisperses across a DM grid, removes RFI and red noise, runs a Fast Folding Algorithm (FFA) search via RIPTIDE, and ranks candidates by profile quality metrics.

---

## Environment setup

<!-- TODO: fill in conda/pip environment, PRESTO installation path, RIPTIDE version, any required env vars (e.g. PRESTO, TEMPO, LD_LIBRARY_PATH), and how to activate the environment -->

---

## How to run the pipeline

<!-- TODO: fill in the canonical invocation of automated_search.py, required arguments (raw data path, birds file, coherent DM), and any flags typically used -->

Example skeleton:
```bash
python automated_search.py <raw_data.fits> --birdsfile <birds.birds> --dm_coherent <DM> [--dry_run]
```

---

## Project structure

```
pulsar_scripts/
├── automated_search.py        # Main pipeline entry point (current)
├── automated_runs.py          # Older experimental multi-run script
├── full_analysis.py           # Oldest script — FFT/accelsearch-based, not FFA
│
├── my_DDplan.py               # Computes dedispersion plan; writes dedisp_*.py scripts
├── dedisp_nsno.py             # Hard-coded dedisp script for a Terzan 1 obs (no 0-DM)
├── dedisp_zerodm_nsno.py      # Same, with -zerodm flag
│
├── smooth_glitches.py         # Detects and interpolates over glitches in .dat time series
├── medfilt_deredden.py        # Scipy-based red noise removal (alternative to PRESTO rednoise)
├── max_bin_dev.py             # Scores RIPTIDE candidate JSONs with 4 profile metrics
├── dm_curve.py                # Computes pulse amplitude loss vs DM offset
├── fake_pulsar.py             # Fake pulsar injection
├── emma-metrics.py            # Candidate metrics evaluation
│
├── search.yml                 # RIPTIDE config: 3 period ranges (0.1–10s), no built-in detrend
├── config_file.yml            # RIPTIDE config: 1 period range, built-in detrend enabled
└── skip_detrend_config_file.yml  # RIPTIDE config: 1 period range, detrend disabled
```

---

## Pipeline data flow

Each run of `automated_search.py` creates a timestamped `run_<timestamp>/` directory and executes two independent search arms:

```
Raw PSRFITS
    │
    ▼
rfifind                          → RFI mask (.mask, .stats)
    │
    ├── with_0DM arm ────────────────────────────────────────────────┐
    │   prepdata -zerodm          → topo_DM0.dat (DM=0 time series) │
    │   realfft + simple_zapbirds → zap known birdies in FFT        │
    │   my_DDplan.py              → writes dedisp_with0DM.py        │
    │   dedisp_with0DM.py         → prepsubband -zerodm             │
    │     → run_DM*.dat + .inf    (one file per DM trial)           │
    │   realfft + simple_zapbirds on all DM trials                  │
    │   rednoise                  → run_DM*_red.fft                 │
    │   realfft -inv              → cleaned_ts/*.dat                │
    │   rffa -c search.yml        → candidate_????.json             │  ← RIPTIDE
    │                                                               │
    └── skip_0DM arm ────────────────────────────────────────────────┘
        (same steps, prepsubband without -zerodm)

    ▼
max_bin_dev.py on each candidate JSON
    Adds: phase_stdev, chi2, summed, maxmed

    ▼
grep + sort → top_<metric>.txt files
Cross-list intersection → cands.txt  (ranked candidate shortlist)
```

---

## Key external tools

- **PRESTO** — `rfifind`, `prepdata`, `prepsubband`, `realfft`, `simple_zapbirds.py`, `rednoise`
- **RIPTIDE** — `rffa` (CLI) for FFA search; `import riptide` in `max_bin_dev.py` to load/save candidate JSON files
- RIPTIDE search is configured via `.yml` files; `search.yml` is the current default (no built-in detrending, since PRESTO `rednoise` is applied first)

---

## Candidate scoring metrics (max_bin_dev.py)

Four metrics are appended to each RIPTIDE candidate JSON:

| Metric | Better when | Description |
|---|---|---|
| `phase_stdev` | lower | Std of phases of the top-10 profile bins; measures pulse sharpness |
| `chi2` | higher | Variance of the profile; measures how peaked it is |
| `summed` | higher | Mean profile value |
| `maxmed` | higher | Max minus median of profile |

Candidates are shortlisted by counting how many of the four top-100 lists they appear in (4 → 3 → 2).

---

## Testing conventions

<!-- TODO: fill in how to verify pipeline correctness (e.g. fake pulsar injection with fake_pulsar.py, --dry_run smoke test, expected output files/directories, any known good candidate to check against) -->
