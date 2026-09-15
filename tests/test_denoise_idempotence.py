"""smooth_glitches.py / medfilt_deredden.py should leave a clean (glitch-free,
trend-free) time series essentially unchanged. Neither script is invoked by
automated_search.py, so nothing else in the suite exercises them -- these
guard against them silently corrupting good data if ever wired in or run
by hand.
"""
import numpy as np
import pytest

from medfilt_deredden import my_deredden
from smooth_glitches import detect_glitches, interpolate_cleaned_pulse


@pytest.fixture
def clean_timeseries():
    rng = np.random.default_rng(42)
    dt = 0.001
    n_points = 5000
    t = np.arange(n_points, dtype=np.float64) * dt
    # Pure white noise, no glitches, no red-noise trend.
    ts = rng.normal(0, 1.0, size=n_points)
    return t, ts


def test_detect_glitches_finds_none_in_clean_timeseries(clean_timeseries):
    t, ts = clean_timeseries
    glitch_windows, no_glitches = detect_glitches(t, ts, sigma_thresh=5.0)
    assert no_glitches is True


def test_interpolate_is_noop_when_no_glitches_detected(clean_timeseries):
    t, ts = clean_timeseries
    glitch_windows, no_glitches = detect_glitches(t, ts, sigma_thresh=5.0)
    cleaned = interpolate_cleaned_pulse(ts, t, glitch_windows, no_glitches)
    np.testing.assert_array_equal(cleaned, ts)


def test_deredden_clean_timeseries_stays_close_to_original(clean_timeseries):
    t, ts = clean_timeseries
    # A running-median width much larger than any noise timescale should
    # subtract ~0 trend from pure white noise.
    dereddened = my_deredden(t, ts, width=0.5, inplace=False)
    residual = dereddened - ts
    assert np.std(residual) < 0.5 * np.std(ts)


def test_deredden_does_not_mutate_input_when_not_inplace(clean_timeseries):
    t, ts = clean_timeseries
    original = ts.copy()
    my_deredden(t, ts, width=0.5, inplace=False)
    np.testing.assert_array_equal(ts, original)


@pytest.fixture
def plateau_glitch_timeseries():
    """White noise with one sustained (not instantaneous) baseline-offset glitch: a
    flat plateau, well above the noise floor, held for many samples -- the shape
    fake_pulsar.py's add_glitches() injects. Its interior has normal local derivative
    and locally-adaptive-envelope statistics, so only a detector using a baseline
    that stays anchored outside the glitch (not one that adapts to it) can flag the
    whole window instead of just its two edges.
    """
    rng = np.random.default_rng(42)
    dt = 0.001
    n_points = 5000
    t = np.arange(n_points, dtype=np.float64) * dt
    ts = rng.normal(0, 1.0, size=n_points)
    start, end = 2000, 2500
    glitch_amplitude = 8.0
    ts[start:end] += glitch_amplitude
    return t, ts, start, end


def test_detect_glitches_flags_whole_plateau_not_just_edges(plateau_glitch_timeseries):
    t, ts, start, end = plateau_glitch_timeseries
    glitch_windows, no_glitches = detect_glitches(t, ts, sigma_thresh=5.0)
    assert no_glitches is False

    # some detected window must span (approximately) the full injected plateau,
    # not just its onset/offset samples
    spans = [(w[0], w[1]) for w in glitch_windows]
    assert any(w_start <= start + 10 and w_end >= end - 10 for w_start, w_end in spans)


def test_interpolate_removes_plateau_glitch(plateau_glitch_timeseries):
    t, ts, start, end = plateau_glitch_timeseries
    glitch_windows, no_glitches = detect_glitches(t, ts, sigma_thresh=5.0)
    cleaned = interpolate_cleaned_pulse(ts, t, glitch_windows, no_glitches)

    # cleaning should bring the plateau region back near the noise floor, not
    # leave it sitting near the injected +8 offset
    assert np.median(cleaned[start:end]) < 2.0
