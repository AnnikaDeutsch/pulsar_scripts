# Current and Future Work

Last updated: 2026-12-01

## To-do (priority order)

### High priority

1. **Determine GCs with low single-binary encounter rate (γ).**
   - Starting point: `harris_gamma_table.py` writes γ and the total encounter rate Γ (VF14 Eqs. 2
     and 1, both normalized to M4) for all 157 Harris (2010) clusters to
     `data/cluster_gamma/harris_gamma.{csv,txt}`. It also gives known-pulsar counts and a `!`
     flag for internally inconsistent Harris structure (e.g. Terzan 10).
   - The emptiest, lowest-γ clusters (Pal 14, Pal 5, ...) are poor targets: too sparse and
     distant to have made many pulsars. The useful set is low γ *and* reasonably high Γ.
     Candidates from a first pass (γ < 3, ranked by Γ, no known pulsars, GBT-visible): Pal 2,
     M19 (NGC 6273), NGC 6356, M9 (NGC 6333), NGC 6638, NGC 6553.
   - Still to decide: the γ threshold for "low" (VF14 use γ < 3), a Γ floor, the declination
     cut, and whether to replace the simple core-only Γ with published profile-integrated values
     (e.g. Bahramian et al. 2013).
2. **Table of all archival GCs to be searched.**
   - Likely starting list: the 13 clusters in `CLUSTERS` in `gamma_period_figure.py` (Ter 1,
     NGC 6522, Ter 9, Ter 6, NGC 6440, Ter 5, Liller 1, NGC 7099, NGC 6712, NGC 6544, NGC 6624,
     NGC 6441, NGC 6752). Confirm this is the complete archival set.
   - Candidate columns:
     - per-observation search parameters (cluster DM, central frequency, nchan, bandwidth,
       sample time, observation length, raw data file);
     - γ, Γ and known-pulsar count (pull from `data/cluster_gamma/harris_gamma.csv` rather
       than retyping);
     - search status.
3. **Separate table of the new clusters to be searched under program 27A-426.**
   - Needs the 27A-426 cluster list from the proposal; it isn't in the repo yet.
   - Use the same columns and format as the archival table so the two can be combined or
     compared directly.

### Later

- **Add frequency dependence to the fake-pulsar simulations.** Still at the thinking stage.
  - `fake_pulsar.py` currently writes a single dedispersed time series (`.dat`/`.inf`) with no
    observing-frequency axis. Any frequency dependence means either simulating multi-channel
    (filterbank) data, or applying per-frequency effects analytically to the single series.
  - Effects to consider: pulsar spectral index (flux ∝ ν^α), scattering broadening (∝ ν^−4.4,
    important at high DM), dispersion smearing within a channel, scintillation, and
    frequency-dependent profile width/evolution.
  - Would also let the DM-curve sensitivity (`dm_curve.py`) be tested end to end, rather than
    only computed analytically.
- The three future-work plans below: CoherentSearch.jl integration, `rfifind` reuse, and
  post-ranking candidate folding.

## Current state

The pipeline (`automated_search.py`) runs two RIPTIDE FFA search arms (with/without
0-DM dedispersion, the latter now skippable via `--exclude_skip_0dm`) and ranks
candidates with `max_bin_dev.py`'s four profile metrics. A pytest suite under
`tests/` covers the profile metrics, the DDplan zerodm wiring, the dry-run command
sequence, the cands.txt shortlist cascade, denoising idempotence, and fake-pulsar
recovery vs. injected S/N (see CLAUDE.md's Testing conventions section for how to
run it). `search.yml` and `skip_detrend_config_file.yml` rely on a patch to the
local `~/riptide` clone (blank `dereddening.rmed_width`/`rmed_minpts` skips
riptide's own dereddening) since PRESTO's `rednoise` already handles that upstream.

## Future work: CoherentSearch.jl integration + a comparative study

### Goal

Add an optional coherent-search arm using
[CoherentSearch.jl](https://github.com/scottransom/CoherentSearch.jl) alongside the
existing RIPTIDE FFA search, then run a comparative study of the two methods
(recovery sensitivity, wall-clock time, behavior across period/duty-cycle) on both
injected fake pulsars and real GC data.

### What CoherentSearch.jl actually does

(Corrects an earlier assumption that it works on `.dat` time-domain files.)

- It's a Julia port of coherent harmonic summing of PRESTO-style Fourier transforms
  (Ransom, Eikenberry & Middleditch 2002) -- the same algorithm family as PRESTO's
  `accelsearch`, not a time-domain method like RIPTIDE's FFA.
- **Input:** a `.fft` file (+ matching `.inf`), read via mmap.
- **Search:** harmonic summing over a frequency range (`--lofreq`/`--hifreq`),
  with `--nharms` harmonics and optional `--maxdecim k` harmonic decimation for
  finding fast pulsars by folding trial fundamentals at 2x, 3x, ... k times their
  frequency.
- **Output:** a candidate list (barycentric spin frequency, period, S/N, harmonic
  count) as a `.txt` file, plus optional PNG profile plots via a separate
  `plot_candidates.jl` re-fold step. Not JSON, and not obviously a per-bin folded
  profile array the way RIPTIDE's candidate JSONs are -- needs checking (see open
  question below).
- **No built-in dereddening.** It expects the input FFT to already be clean, which
  matches how this pipeline already operates (PRESTO's `rednoise` runs upstream of
  everything).
- It's invoked as a CLI (`julia --project=. -t auto bin/coherent_search.jl FILE.fft
  --lofreq ... --nharms ... --threshold ... -o cands.txt`) or as a Julia library
  (`search(ft, SearchParams(nharms=32); lofreq=0.1, hifreq=100, threshold=8)`).
- No benchmarks against PRESTO or other search codes are documented -- a real
  comparative study here would be novel, not a replication.

### Why it slots in naturally

The pipeline already produces exactly the file CoherentSearch.jl wants, as an
intermediate product:

```
rednoise               -> run_DM*_red.fft        <- CoherentSearch.jl's native input
realfft -inv           -> cleaned_ts/*.dat        <- only needed for RIPTIDE's FFA
rffa -c search.yml     -> candidate_????.json     <- RIPTIDE
```

So a coherent-search arm can branch directly off `run_DM*_red.fft`, in parallel
with (not instead of) the existing `realfft -inv` step, with no new dereddening or
format-conversion work required.

### Phased implementation plan

1. **Standalone validation.** Install Julia + CoherentSearch.jl, run it by hand on
   one `run_DM*_red.fft` from a real (non-synthetic) pipeline run, confirm it
   accepts the `.inf` files this pipeline already produces. (Real PRESTO `.inf`
   files should be fine here -- the telescope-string rejection issue we hit with
   RIPTIDE only bit `fake_pulsar.py`'s synthetic `.inf`, which deliberately mimics
   PRESTO's `makedata` convention.)
2. **Pipeline integration.** Add an optional third arm/flag to `automated_search.py`
   (e.g. `--coherent_search`), invoked via the same `myexecute` subprocess pattern
   as the existing PRESTO/RIPTIDE calls, running `coherent_search.jl` on each
   `run_DM*_red.fft` right after the `rednoise` step and writing to its own
   candidates directory. Should support `--dry_run` like everything else.
3. **Candidate comparability.** Determine what metrics both search methods can
   actually be scored on. S/N is reported natively by both and is the safe common
   currency to start with. Profile-shape metrics (`max_bin_dev.py`'s four metrics)
   only transfer if CoherentSearch.jl can produce an equivalent folded profile
   array (check whether `plot_candidates.jl`'s re-fold step exposes one
   programmatically, not just as a plot). Write a small comparison/normalization
   layer once this is settled.
4. **Testing.** Extend the `test_fake_pulsar_recovery.py` pattern: inject the same
   signal into both search paths (riptide's `generate_signal()` output, fed through
   both `ffa_search()` and a Julia-side equivalent) and compare recovery/S/N across
   the same amplitude grid. Doubles as a regression test and a miniature version of
   the real study.
5. **The comparative study.** Wall-clock time per DM trial/observation, recovery
   sensitivity vs. injected S/N across a period x duty-cycle grid (FFA should have
   an edge for very slow/long-period pulsars; harmonic summing should have an edge
   for fast pulsars with many harmonics), and -- if any known slow pulsars fall
   in-beam in the GC data already on hand -- recovery comparison on real data, not
   just injections.

### Open questions / decisions needed before or during implementation

- **Julia invocation:** plain subprocess (matches the rest of the pipeline's style)
  vs. a Python-Julia bridge (PyJulia/juliacall). Leaning subprocess for consistency
  and to avoid a new kind of dependency in the Python environment.
- **Where CoherentSearch.jl lives:** vendored as a local clone (gitignored, like
  `~/riptide`) vs. a system-wide Julia install. Needs a decision on machine setup
  before Phase 1.
- **Candidate profile access:** does CoherentSearch.jl expose a programmatic folded
  profile (not just a plot), and if not, is it worth a small patch to add one (same
  playbook as the riptide dereddening patch) so `max_bin_dev.py`-style metrics can
  be computed on its candidates too?
- **Which DM trials to run the comparative study on:** every DM trial (expensive,
  most faithful) vs. a representative subset (cheaper, needs justification for
  which DMs are representative).
- **Study success criteria:** what counts as "better" -- recovery at fixed S/N
  threshold, wall-clock time, false-positive rate, or some combination -- should be
  pinned down before running the study so it isn't decided post-hoc from whichever
  method happens to look better.

## Future work: reuse `rfifind` output across runs on the same raw data

### Goal

`rfifind` (line 96 of `automated_search.py`) runs unconditionally at the start of
every invocation, even when a prior `run_<timestamp>/` directory already zapped the
exact same raw data file with the exact same settings. `rfifind` is slow, so a
matching prior run's mask/stats/etc. should be copied over instead of re-run.

### Approach

1. **Fingerprint each real `rfifind` run.** Immediately after a (non-cached)
   `rfifind` call succeeds, write `rfifind_meta.json` into that run's `output_dir`
   recording: absolute path of `raw_data_file`, its size + mtime (cheap proxy for
   "file hasn't changed" -- hashing a multi-GB PSRFITS file every run would be too
   slow), `rfifind_time`, `rfi_out`, and the `-noscales -nooffsets` flags (included
   in case those become configurable later, so a settings change doesn't silently
   reuse a stale mask).
2. **Look for a reusable prior run before calling `rfifind`.** Glob sibling
   `run_*` dirs in `base_dir` (excluding the one just created for this invocation),
   newest-first. For each, load `rfifind_meta.json` if present and compare all
   fingerprint fields above. On the first full match, also verify the actual output
   files exist (glob `{rfi_out}_rfifind.*` in that dir) -- guards against matching a
   run that was interrupted mid-`rfifind` and never finished.
3. **On match: copy, don't symlink.** Copy the matched `{rfi_out}_rfifind.*` files
   into the new `output_dir` via `shutil.copy2` and skip the
   `myexecute('rfifind ...')` call entirely. Copying (not symlinking) keeps each run
   directory self-contained even if an old run dir is later deleted -- rfifind
   outputs are small (mask/stats/inf/ps), so the disk cost next to the time saved is
   negligible.
4. **On no match: run `rfifind` as today, then write the metadata file** so this
   run becomes a valid cache source for future runs.
5. **New CLI flag `--force_rfifind`.** Skips the lookup step entirely and always
   falls through to the "no match" path (step 4) -- reruns `rfifind` fresh and
   writes new `rfifind_meta.json`, so a forced run naturally becomes the new cache
   candidate for anything after it. For when a prior mask is suspected bad, or the
   user deliberately wants to try a different `rfifind_time`.
6. **Respect `--dry_run`.** Don't actually copy files or write metadata in dry-run
   mode -- just print what would happen ("would reuse rfifind output from run_X" vs.
   "would run rfifind"), so the existing dry-run command-diff test (see CLAUDE.md
   Testing conventions, test 5) stays deterministic.

### Notes / decisions already made

- `rfifind_meta.json` lives directly in `output_dir`, alongside `log.txt`.
- Match key includes `-noscales -nooffsets` even though they're hardcoded constants
  today, precisely so a future change to those flags doesn't get missed by the
  cache check.

## Future work: post-ranking candidate folding (timeseries fold -> manual review -> raw-data fold)

### Goal

Right now the pipeline stops at `cands.txt`, the ranked shortlist from
`max_bin_dev.py`'s metrics. The next step, not yet automated, is folding: first a
cheap fold of each shortlisted candidate's cleaned time series so they can be
visually triaged, then -- only for the subset a human judges worth pursuing -- a
much more expensive fold against the raw data, using `prepfold_multi` (a newer
version of PRESTO's `prepfold` that accepts a text file listing many candidates and
folds them all in one command).

### Three stages

1. **Fold the cleaned time series for the top N shortlisted candidates.** A new
   script (e.g. `fold_top_candidates.py`) that:
   - Takes `cands.txt` (or the ranked candidate list feeding it) plus a
     `--top_n` argument (default ~100, user-adjustable).
   - For each of the top N, loads the candidate JSON via `riptide.load_json()` and
     pulls `period`/`dm` from `.params` and the source time-series filename from
     `.tsmeta["fname"]` (per riptide's `Candidate`/`Metadata` classes -- both are
     already saved on every candidate, so no extra bookkeeping is needed upstream).
   - Runs PRESTO's `prepfold` on the corresponding `cleaned_ts/*.dat` file (not raw
     data) with `-dm <dm> -p <period> -noxwin` plus a light local search (e.g.
     `-nodmsearch`, since the DM trial is already fixed) to produce a `.pfd`/`.ps`
     diagnostic per candidate. This is fast since it's a single already-dedispersed
     time series, so doing this for ~100 candidates is cheap.
   - Add a `--slow` option that passes PRESTO's own `-slow` flag through to
     `prepfold` ("sets useful flags for slow pulsars" -- confirmed present in the
     `prepfold` installed in the `pulsar` env). Off by default; the user opts in
     when searching for long-period pulsars, where the default fold settings are
     tuned for.
   - Writes output into its own directory (e.g. `folds_timeseries/`), one
     plot per candidate, named so they're easy to browse
     (e.g. `candidate_0001_P1.234_DM56.7.pfd`).
   - Should support `--dry_run` like the rest of the pipeline. Best implemented as
     a standalone script rather than a stage wired into `automated_search.py`,
     since there's a human-review pause afterward and the user may want to re-run
     with a different `--top_n` without re-running the whole search.

2. **Manual review (no code).** The user inspects the Stage 1 plots and picks the
   subset actually worth folding on raw data. Worth a small convenience script
   later: given whichever `.pfd`/`.ps` files remain after manual pruning (or a
   plain list of candidate IDs the user typed up), auto-generate the candidate list
   text file `prepfold_multi` expects, so periods/DMs don't need to be re-typed by
   hand.

3. **Fold the curated subset against raw data with `prepfold_multi`.** A script
   (e.g. `fold_raw_multi.py`) taking the raw PSRFITS file plus the Stage 2 curated
   candidate list, and invoking `prepfold_multi` once so it batches all the
   requested (period, DM) folds against the same raw data in a single pass --
   avoiding the cost of N separate full raw-data reads, which is what makes folding
   raw data expensive in the first place. This step should only ever run on a
   small, human-curated subset (per the user's own framing: only for candidates
   "we think might actually be something"). Should also expose a `--slow` option
   analogous to Stage 1's, assuming `prepfold_multi` carries over `prepfold`'s
   `-slow` flag (needs confirming once the tool is available -- see open questions).

### Open questions / decisions needed

- **`prepfold_multi` isn't installed in the `pulsar` conda env yet** (`which
  prepfold_multi` currently finds nothing) -- its exact CLI, including the
  candidate-list file format it expects and whether it exposes an equivalent to
  `prepfold`'s `-slow` flag, needs to be checked once it's available; the plan
  above assumes its interface based on the description given, not verified usage.
- **Ranking rule for "top N":** pull directly from `cands.txt`'s existing 4/3/2-way
  shortlist order, or re-rank by a specific metric (or combination) from
  `max_bin_dev.py`? Needs a decision before Stage 1 can define "top" precisely.
- **Fold parameters for Stage 1:** how much local period/DM search `prepfold`
  should do around the FFA-derived estimate (`-npfact`, `-pstep`, whether to keep
  `-nodmsearch`) -- affects both plot usefulness and how long folding 100
  candidates actually takes.
- **Hard cap on Stage 3 raw-data folds:** given how expensive raw folding is,
  should there be an enforced ceiling (e.g. never more than ~10-20 candidates),
  independent of how many the user manually selects in Stage 2?
