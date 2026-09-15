"""
Reusable plot functions for pulsar_scripts figures.

Every function takes raw arrays (not files) and an optional `ax` so panels can
be composed into multi-panel figures; each returns the ax it drew on. Call
plotting.style.set_style() once before using these, and plotting.style.save_figure()
to write the result.
"""
import numpy as np
import matplotlib.pyplot as plt

from .style import COLORS, SEQUENTIAL_CMAP


def plot_timeseries(t, pulse, ax=None, t_window=None, color=COLORS["blue"], label=None, lw=0.8):
    if ax is None:
        _, ax = plt.subplots()
    if t_window is not None:
        mask = (t >= t_window[0]) & (t <= t_window[1])
        t, pulse = t[mask], pulse[mask]
    ax.plot(t, pulse, color=color, lw=lw, label=label)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Amplitude")
    if label:
        ax.legend()
    return ax


def plot_power_spectrum(freqs, power, ax=None, color=COLORS["blue"], label=None, loglog=True):
    if ax is None:
        _, ax = plt.subplots()
    ax.plot(freqs, power, color=color, label=label)
    if loglog:
        ax.set_xscale("log")
        ax.set_yscale("log")
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("Power")
    if label:
        ax.legend()
    return ax


def plot_amplitude_distribution(amplitudes, ax=None, color=COLORS["blue"], label=None, bins=60):
    if ax is None:
        _, ax = plt.subplots()
    ax.hist(amplitudes, bins=bins, density=True, histtype="step", color=color, label=label)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Pulse Amplitude, S")
    ax.set_ylabel("Probability Density")
    if label:
        ax.legend()
    return ax


def plot_glitch_comparison(t, raw, cleaned, glitch_windows=None, ax=None):
    if ax is None:
        _, ax = plt.subplots()
    ax.plot(t, raw, color=COLORS["vermillion"], alpha=0.5, lw=0.8, label="Raw")
    ax.plot(t, cleaned, color=COLORS["blue"], lw=0.9, label="Cleaned")
    if glitch_windows is not None:
        for start, end in glitch_windows:
            ax.axvspan(t[start], t[end], color=COLORS["orange"], alpha=0.2)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Amplitude")
    ax.legend()
    return ax


def plot_recovery_curve(x, y, ax=None, xlabel="", ylabel="Recovered S/N", color=COLORS["blue"], label=None, yerr=None):
    if ax is None:
        _, ax = plt.subplots()
    if yerr is not None:
        ax.errorbar(x, y, yerr=yerr, marker="o", color=color, label=label, capsize=3)
    else:
        ax.plot(x, y, marker="o", color=color, label=label)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    if label:
        ax.legend()
    return ax


def plot_dm_sensitivity(dm_trials, imax_curves, labels, ax=None, dm_cluster=None):
    if ax is None:
        _, ax = plt.subplots()
    colors = plt.get_cmap(SEQUENTIAL_CMAP)(np.linspace(0, 1, len(imax_curves)))
    for imax, label, color in zip(imax_curves, labels, colors):
        ax.plot(dm_trials, imax, color=color, label=label)
    if dm_cluster is not None:
        ax.axvline(dm_cluster, ls="--", color=COLORS["black"], alpha=0.5, label="Cluster DM")
    ax.set_xlabel(r"DM (pc cm$^{-3}$)")
    ax.set_ylabel("Pulse Peak / True Pulse Peak")
    ax.legend()
    return ax
