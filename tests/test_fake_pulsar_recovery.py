"""Parametrized fake-pulsar recovery test over injected S/N.

Scope note: this exercises riptide's ffa_search()/find_peaks() directly via
riptide.generate_signal(), riptide's own test-signal generator, rather than
going through fake_pulsar.py + the rffa CLI + automated_search.py. Two
reasons for that:

  1. fake_pulsar.py writes PRESTO .inf files with the exact telescope string
     PRESTO's `makedata` uses ("None (Artificial Data Set)"), which
     riptide.reading.presto explicitly refuses to load: "Reading data
     generated with PRESTO's makedata is not supported". So the CLI path
     can't consume fake_pulsar.py's own output.
  2. automated_search.py's raw-data arm (rfifind/prepdata/prepsubband)
     operates on real PSRFITS observations; there's no fake-PSRFITS writer
     in this repo to drive it end-to-end.

This test therefore covers the FFA search + peak-recovery stage in
isolation, which is the part of the pipeline that actually determines
whether a pulsar gets found.
"""
import numpy as np
import pytest
import riptide

pytestmark = pytest.mark.slow

TSAMP = 0.001
PERIOD_SAMPLES = 1000  # -> 1.0 s true period, inside search.yml's 'medium' range
TRUE_PERIOD = PERIOD_SAMPLES * TSAMP
NSAMP = 20000  # 20 s -> 20 signal periods, comfortably above fpmin=8


def _search(amplitude, seed):
    np.random.seed(seed)
    data = riptide.generate_signal(
        NSAMP, PERIOD_SAMPLES, phi0=0.3, ducy=0.02, amplitude=amplitude, stdnoise=1.0
    )
    ts = riptide.TimeSeries(data, TSAMP)
    _, pgram = riptide.ffa_search(
        ts,
        period_min=0.8,
        period_max=1.2,
        fpmin=8,
        bins_min=256,
        bins_max=512,
        deredden=False,
        already_normalised=False,
    )
    peaks, _ = riptide.find_peaks(pgram, smin=6.0)
    return peaks


@pytest.mark.parametrize(
    "amplitude,expect_recovery",
    [(15.0, True), (8.0, True), (2.0, False)],
    ids=["high_snr", "marginal_snr", "below_threshold"],
)
def test_recovery_at_varying_injected_amplitude(amplitude, expect_recovery):
    peaks = _search(amplitude, seed=1)
    if expect_recovery:
        assert peaks, f"expected at least one peak at amplitude={amplitude}"
        best = max(peaks, key=lambda p: p.snr)
        assert best.period == pytest.approx(TRUE_PERIOD, rel=0.01)
    else:
        assert not peaks, f"unexpectedly recovered a peak at amplitude={amplitude}"


def test_recovery_snr_degrades_monotonically_with_injected_amplitude():
    amplitudes = [15.0, 8.0]  # both recoverable per the test above
    best_snrs = [max(p.snr for p in _search(amp, seed=1)) for amp in amplitudes]
    assert best_snrs == sorted(best_snrs, reverse=True)
