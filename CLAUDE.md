# pulsar_scripts

Pulsar search pipeline for archival GBT globular cluster data. Takes raw PSRFITS observations, dedisperses across a DM grid, removes RFI and red noise, runs a Fast Folding Algorithm (FFA) search via RIPTIDE, and ranks candidates by profile quality metrics.

---

## Environment setup

<!-- TODO: fill in conda/pip environment, PRESTO installation path, RIPTIDE version, any required env vars (e.g. PRESTO, TEMPO, LD_LIBRARY_PATH), and how to activate the environment -->

conda environment: pulsar
the environment can be activated by simply typing 'pulsar' into the command line

---

## How to run the pipeline

First check and update (manually) the parameters for the specific cluster and observation being searched:
    DM used for channel dedispersion
    Central observing frequency
    Number of channels
    Total bandwidth
    Sample time

Then, use dm_curve.py to calculate the DM curve for the cluster being searched. If there is negligible power at DM=0, then only perform the search WITH zero-DMing, don't bother to do the search skipping the zero-DMing step.

We are almost ready to begin the search. Before any given search begins, make sure the following things are in place:
    The base directory has:
        Correct raw data file
        Correct birds file
        search.yml with appropriate DM, search space parameters (i.e. period and phase bins min and max), and the top-level dereddening.rmed_width / rmed_minpts left blank so riptide's own dereddening is skipped entirely (PRESTO's rednoise already handles it upstream). This requires the local riptide install to allow blank/null rmed_width -- see the dereddening section of config_validation.py.
        The most updated versions of the scripts: max_bin_dev.py, automated_search.py my_DDplan.py
    Choose the appropriate time for the rfifind command when zapping (usually 2 is acceptable)

There are a few things which are hard coded into automated_search.py. So for each new search, and new instance of automated_searc.py must be created, and those lines must be updated. The lines are:
    line 130, 198: update the string to reflect the name of the cluster and frequency of observation for the candidates directory (candidates_CLUSTERNAME_CTRFREQ)
    line 131, 199: update the string of the rffa command to point to the correct outdir and log file: '-o candidates_CLUSTERNAME_CTRFREQ -f log_CLUSTERNAME_CTRFREQ'
    line 134, 202: update the chdir() command to change to the correct directory, i.e. chdir('candidates_CLUSTERNAME_CTRFREQ)

Finally, we are ready to execute the search command, as below:

Example skeleton:
```bash
python automated_search.py <raw_data.fits> --birdsfile <birds.birds> --dm_coherent <DM> --rfifind_time <time> [--dry_run]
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

How to verify pipeline correctness:
1. Perform a --dry_run smoke test to make sure all the expected output files/directories are made
2. Generate a simulated pulsar timeseries with injected rednoise, glitches, and some pulse amplitude distribution, and run automated_search.py to see if that fake pulsar can be recovered and with what significance
3. Unit tests for the max_bin_dev.py metrics — feed known synthetic profiles (delta-function spike, flat profile, two-peak profile) into get_stdev, get_chi2, get_summed, get_maxmed and assert expected values/orderings
4. Regression test for the DDplan zerodm wiring — generate dedisp_with0DM.py/dedisp_skip0DM.py via my_DDplan.py and grep the generated prepsubband calls to assert with_0DM's script contains -zerodm and skip_0DM's doesn't
5. --dry_run command-diff test — snapshot the sequence of commands printed by myexecute in dry-run mode for a fixed set of CLI args, and diff against a saved reference to catch command-string regressions (flag typos, wrong file globs)
6. Cross-list intersection logic test (cands.txt generation) — feed fabricated top_*.txt files with known overlaps and verify the awk/grep pipeline produces the expected 4→3→2 shortlist, including the boundary case where the running total after the 3-way tier already exceeds 100 (2-way tier must then be skipped)
7. Fake-pulsar recovery at varying injected S/N — parametrize over a few amplitude levels via riptide's own generate_signal() and assert recovery/best-S/N degrades monotonically, to catch subtler regressions a single high-SNR run would miss
8. smooth_glitches.py / medfilt_deredden.py idempotence checks — confirm these don't corrupt a clean (glitch-free) time series, since they aren't wired into automated_search.py and so aren't exercised by the main pipeline test

Tests 3-8 are implemented under `tests/` (pytest). Run them with:
```bash
pulsar   # activate the conda env -- pytest and the PRESTO/RIPTIDE bindings live there
pytest tests/                # everything except the slow marker
pytest tests/ -m slow        # just the fake-pulsar recovery test (test 7)
pytest tests/ -m "not slow"  # skip it
```
Tests 4 and 7 need the local riptide install at `~/riptide` (a separate git repo, gitignored here) importable, but neither goes through the search.yml/rffa-CLI path, so neither depends on the dereddening patch above: test 4 only needs the PRESTO python bindings (`presto.psrfits`, auto-skipped if missing), and test 7 drives `riptide.ffa_search()`/`riptide.generate_signal()` directly rather than via `rffa -c search.yml` -- `fake_pulsar.py`'s .inf output can't be loaded through that path anyway, since riptide's PRESTO reader explicitly rejects the telescope string PRESTO's `makedata` (and fake_pulsar.py) writes.
