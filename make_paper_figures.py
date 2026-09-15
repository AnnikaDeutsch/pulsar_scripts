"""
Generate pipeline-testing figures for the paper, showing off the fake_pulsar.py
simulation features (amplitude distributions, nulling, rednoise, glitches, DM
sensitivity, ...).

Draws directly on fake_pulsar.py's generator functions rather than shelling out
to its CLI, so each figure can sweep one knob at a time. Uses the Agg backend so
fake_pulsar.py's internal diagnostic plt.show() calls (triggered by
--modulate_amp_log/--modulate_amp_power) are no-ops instead of popping windows.

Usage:
    pulsar  # activate conda env first -- fake_pulsar.py imports presto
    python make_paper_figures.py --figs all
    python make_paper_figures.py --figs amplitude_distributions
"""
import matplotlib
matplotlib.use("Agg")

import argparse

import numpy as np
import matplotlib.pyplot as plt

import fake_pulsar as fp
import smooth_glitches as sg
import dm_curve as dmc
from plotting.style import set_style, save_figure, COLORS, SEQUENTIAL_CMAP
from plotting.figures import (
    plot_amplitude_distribution,
    plot_timeseries,
    plot_power_spectrum,
    plot_glitch_comparison,
    plot_dm_sensitivity,
)

RNG_SEED = 42


def fig_amplitude_distributions():
    """Compare fixed, log-normal, and power-law pulse amplitude distributions."""
    np.random.seed(RNG_SEED)
    n = 20000
    mean_amp = 0.05

    mu, sigma = fp.get_lognormal_params(mean_amp, 0.7)
    lognorm = fp.draw_lognormal(mu, sigma, n)

    power = fp.draw_power_law(alpha=2.0, S1=1.0, S2=10000.0, size=n)
    power_scaled = power * (mean_amp / np.median(power))  # rescale so both curves overlay meaningfully

    fig, ax = plt.subplots()
    plot_amplitude_distribution(lognorm, ax=ax, color=COLORS["blue"], label="Log-normal")
    plot_amplitude_distribution(power_scaled, ax=ax, color=COLORS["vermillion"], label=r"Power law, $\alpha=2$")
    ax.axvline(mean_amp, color=COLORS["black"], ls="--", lw=1, label="Fixed amplitude")
    ax.set_title("Injected Pulse Amplitude Distributions")
    paths = save_figure(fig, "amplitude_distributions")
    plt.close(fig)
    return paths


def fig_nulling():
    """Compare a timeseries with pulsar nulling off vs. on."""
    common = dict(n_points=20000, dt=0.001, f0=2.0, f1=0.0, f2=0.0,
                  amplitude=6.0, sigma=0.01, phase=0.0, noise=1.0,
                  modulate_amp_log=False, modulate_amp_power=False, modulate_FWHM=False)

    np.random.seed(RNG_SEED)
    t, on = fp.generate_pulse_timeseries(**common, null=False, nulling_prob=0.0)
    np.random.seed(RNG_SEED)
    t, nulled = fp.generate_pulse_timeseries(**common, null=True, nulling_prob=0.3)

    fig, axes = plt.subplots(2, 1, sharex=True, sharey=True, figsize=(7, 5))
    t_window = (0, 10)
    plot_timeseries(t, on, ax=axes[0], t_window=t_window, color=COLORS["blue"])
    axes[0].set_title("No Nulling")
    axes[0].set_xlabel("")
    plot_timeseries(t, nulled, ax=axes[1], t_window=t_window, color=COLORS["vermillion"])
    axes[1].set_title(r"Nulling, $p_{\mathrm{null}}=0.3$ per pulse")
    fig.tight_layout()
    paths = save_figure(fig, "nulling_comparison")
    plt.close(fig)
    return paths


def fig_rednoise():
    """Binned power spectra for a few injected red-noise spectral indices."""
    n_points, dt = 200000, 0.001
    spectral_indices = [-1.5, -2.5, -3.5]
    colors = plt.get_cmap(SEQUENTIAL_CMAP)(np.linspace(0.15, 0.85, len(spectral_indices)))

    np.random.seed(RNG_SEED)
    t = np.arange(n_points, dtype=np.float32) * dt
    white = np.random.normal(0, 1.0, size=n_points).astype(np.float32)

    fig, ax = plt.subplots()
    freqs, power = fp.compute_binned_power_spectrum(white, t)
    plot_power_spectrum(freqs, power, ax=ax, color=COLORS["black"], label="White noise")
    for spect, color in zip(spectral_indices, colors):
        red = fp.inject_rednoise(white.copy(), t, spect=spect, cross_freq=5.0)
        freqs, power = fp.compute_binned_power_spectrum(red, t)
        plot_power_spectrum(freqs, power, ax=ax, color=color, label=f"Rednoise, index={spect}")
    ax.set_title("Injected Red-Noise Power Spectra")
    paths = save_figure(fig, "rednoise_spectra")
    plt.close(fig)
    return paths


def fig_glitches():
    """Raw vs. smooth_glitches.py-cleaned timeseries, with detected glitch windows shaded.

    Pulse amplitude is kept faint relative to the noise floor (as in a realistic search
    target), and glitch_size large, so the injected glitches are unambiguously above the
    5-sigma detection threshold -- add_glitches() applies a random 0-1x scale per glitch,
    and a glitch weaker than the noise floor is not recoverable by design (nor should it be).
    """
    np.random.seed(RNG_SEED)
    t, pulse = fp.generate_pulse_timeseries(
        n_points=20000, dt=0.001, f0=3.0, f1=0.0, f2=0.0,
        amplitude=0.3, sigma=0.01, phase=0.0, noise=1.0, null=False,
        nulling_prob=0.0, modulate_amp_log=False, modulate_amp_power=False, modulate_FWHM=False,
    )
    # glitch_period=15 (> series duration/2) keeps this to a single glitch, drawn with
    # add_glitches' own random 0-1x scale -- avoids cherry-picking multiple glitches that
    # might land at very different strengths purely by chance.
    fp.add_glitches(pulse, t, glitch_period=15, glitch_size=100.0, glitch_window=150)

    glitch_windows, no_glitches = sg.detect_glitches(t, pulse, sigma_thresh=5.0)
    cleaned = sg.interpolate_cleaned_pulse(pulse, t, glitch_windows, no_glitches)

    fig, ax = plt.subplots(figsize=(7, 4))
    plot_glitch_comparison(t, pulse, cleaned, glitch_windows=None if no_glitches else glitch_windows, ax=ax)
    ax.set_xlim(0, 5)
    ax.set_title("Glitch Detection and Cleaning")
    paths = save_figure(fig, "glitch_cleaning")
    plt.close(fig)
    return paths


def fig_dm_sensitivity():
    """Refactor of dm_curve.py's amplitude-loss-vs-DM-offset curve through the shared style."""
    dm_cluster = 33.0
    freq, delta_freq = 1.2, 0.1
    ducy = 0.05

    dm_trials = np.linspace(0, dm_cluster + 50, 1000)
    delta_dm = dm_trials - dm_cluster
    periods = np.linspace(20, 200, 5)  # ms
    widths = ducy * periods

    imax_curves, labels = [], []
    for period, width in zip(periods, widths):
        z = dmc.zeta(width, delta_dm, freq, delta_freq)
        imax = dmc.I_max(z)
        imax_curves.append(imax)
        labels.append(f"P={period:.0f} ms")

    fig, ax = plt.subplots()
    plot_dm_sensitivity(dm_trials, imax_curves, labels, ax=ax, dm_cluster=dm_cluster)
    ax.set_title(f"DM Sensitivity, Duty Cycle={ducy}")
    paths = save_figure(fig, "dm_sensitivity")
    plt.close(fig)
    return paths


FIGS = {
    "amplitude_distributions": fig_amplitude_distributions,
    "nulling": fig_nulling,
    "rednoise": fig_rednoise,
    "glitches": fig_glitches,
    "dm_sensitivity": fig_dm_sensitivity,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--figs", nargs="+", default=["all"], choices=["all"] + list(FIGS.keys()),
                         help="Which figures to generate")
    args = parser.parse_args()

    set_style()
    targets = FIGS.keys() if "all" in args.figs else args.figs
    for name in targets:
        paths = FIGS[name]()
        for p in paths:
            print(f"Wrote {p}")


if __name__ == "__main__":
    main()
