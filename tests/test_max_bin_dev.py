"""Unit tests for the profile-quality metrics in max_bin_dev.py.

These operate on plain numpy arrays standing in for a RIPTIDE candidate's
folded profile -- no riptide/PRESTO involvement, so they run anywhere.
"""
import numpy as np
import pytest

from max_bin_dev import get_chi2, get_maxmed, get_stdev, get_summed


def test_get_chi2_flat_profile_is_zero():
    # A profile with no variation has zero variance -> chi2 == 0
    profile = np.full(64, 5.0)
    assert get_chi2(profile) == pytest.approx(0.0)


def test_get_chi2_higher_for_more_peaked_profile():
    flat = np.full(64, 1.0)
    peaked = np.full(64, 1.0)
    peaked[0] = 50.0
    assert get_chi2(peaked) > get_chi2(flat)


def test_get_summed_is_mean_of_profile():
    profile = np.arange(10, dtype=float)
    assert get_summed(profile) == pytest.approx(np.mean(profile))


def test_get_maxmed_delta_spike():
    # Mostly zero profile with one spike: median is 0, so maxmed == spike height
    profile = np.zeros(21)
    profile[10] = 7.5
    assert get_maxmed(profile) == pytest.approx(7.5)


def test_get_maxmed_flat_profile_is_zero():
    profile = np.full(32, 3.0)
    assert get_maxmed(profile) == pytest.approx(0.0)


def test_get_stdev_lower_for_sharper_pulse():
    n = 200
    # Sharp pulse: top-10 values are 10 consecutive bins -> clustered phases
    sharp = np.zeros(n)
    sharp[95:105] = np.arange(1, 11)

    # Spread pulse: top-10 values are spread evenly across the whole profile
    spread = np.zeros(n)
    spread_idxs = np.linspace(0, n - 1, 10, dtype=int)
    spread[spread_idxs] = np.arange(1, 11)

    assert get_stdev(sharp) < get_stdev(spread)


def test_get_stdev_zero_when_top_values_adjacent():
    # 10 adjacent equal-valued bins centered in the array: after centering on
    # the max, they occupy a narrow contiguous phase window each time.
    n = 100
    profile = np.zeros(n)
    profile[45:55] = 1.0
    # stdev should be small relative to the full [0, 1) phase range
    assert get_stdev(profile) < 0.1
