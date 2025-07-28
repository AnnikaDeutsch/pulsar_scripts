"""
Deredden a time series by subtracting a running median with scipy.medfilt
Created on Wed May 14 9:01 AM 2025
@author: Annika Deutsch
@date: 5/14/25
@title: medfilt_deredden.py
@CPU: MacBook Pro Apple M3
@Operating System: Sonoma 14.6.1
@Interpreter and version no.: python 3.12.2
"""

# Imports
# -------
from scipy.signal import medfilt
import argparse
import numpy as np
from scipy.fft import rfft, rfftfreq
from datetime import datetime
import time
import os
import sys
import subprocess
from scipy.ndimage import gaussian_filter1d

# Script Logging/Timing
# ---------------------
start_time = time.time()
print(f"Script started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')

# Functions 
# ---------
def my_execute(cmd):
    print(f"\nRunning: '{cmd}'\n")
    process = subprocess.Popen(
            cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    for line in process.stdout:
        print(line, end='') # make sure everything printed to the terminal goes thru Tee and gets saved in log file
        sys.stdout.flush()
    process.wait()

def my_deredden(t, pulse, width, inplace=False):
    """Deredden function based on scipy.signal, but following the structure of riptide deredden

    Parameters
    ----------
    ts : ndarray
        time array corresponding to input pulse timeseries
    pulse : ndarray
        time-domain pulse signal to be dereddened
    width : float
        Width of the running median window in seconds.
    inplace : bool, optional
        If set to True, perform the operation in-place, otherwise, a new
        TimeSeries object is returned
    
    Returns
    -------
    out : TimeSeries or None
        The de-reddened TimeSeries, if 'inplace' was set to False
    """
    dt = t[1]-t[0]
    width_samples = int(round(width / dt))

    if width_samples % 2 == 0:
        width_samples += 1  # medfilt requires an odd kernel size

    # First run through each window, fit a line, smooth it across the whole array, and subtract it out
    # ------------------------------------------------------------------------------------------------

    # Pad array so windows line up with array length
    pad_len = (width_samples - (len(pulse) % width_samples)) % width_samples

    # Create empty smoothed linear trend array
    smoothed_trend = np.zeros_like(pulse)

    # Track how many times each index gets filled (avg overlaps)
    counts = np.zeros_like(pulse)

    for k in range(0, len(pulse), width_samples):
        # Determine the start and end index of that window
        start_idx = k
        end_idx = min(k + width_samples, len(pulse))

        # Make the temp pulse and t arrays to fit
        temp_pulse = pulse[start_idx:end_idx]
        temp_t = t[start_idx:end_idx]

        # Fit a linear trend to the data in that window
        slope, intercept = np.polyfit(temp_t, temp_pulse, 1)
        trend = slope * (temp_t - temp_t[0]) # make sure just subtracting slope, not offset

        smoothed_trend[start_idx:end_idx] += trend
        counts[start_idx:end_idx] += 1
    
    # Normalize overlapping regions
    counts[counts == 0] = 1 # avoid divide by 0
    smoothed_trend /= counts

    # Smooth across window edges to reduce jumps/noise at freq of window width
    smoothed_trend = gaussian_filter1d(smoothed_trend, sigma=width_samples // 2)

    # Subtract the linear, smoothed trend from the original pulse array
    if inplace: 
        pulse -= smoothed_trend
    else:
        filtered = pulse.copy()
        filtered -= smoothed_trend
    
    # Second subtract the running median from each element
    # ----------------------------------------------------
    if inplace:
        rmed = medfilt(pulse, kernel_size=width_samples)
        pulse -= rmed
    else: 
        rmed = medfilt(filtered, kernel_size=width_samples)
        filtered -= rmed
        return filtered 

def read_inf_file(file):
    """Read in the input file to get n_points and dt"""
    with open(file, 'r') as f:
        for line in f:
            if "Number of bins in the time series" in line:
                n_points = int(line.split('=')[1].strip())
            elif "Width of each time series bin (sec)" in line:
                dt = float(line.split('=')[1].strip())
    return n_points, dt

def compute_binned_power_spectrum(signal, t, n_bins=30):
    """
    Compute a binned power spectrum of a time-domain signal using its FFT.

    This function computes the real FFT of the input signal, excludes the DC (0 Hz) component,
    and bins the resulting amplitude spectrum (or power spectrum) into logarithmically spaced
    frequency bins. It then sums the power (or amplitude) within each bin and returns the
    binned values along with the corresponding geometric mean frequencies.

    Parameters
    ----------
    signal : array_like
        The time-domain signal to be analyzed.
    t : array_like
        The time array corresponding to the signal. Used to determine sampling interval.
    n_bins : int, optional
        The number of logarithmic frequency bins to compute (default is 30).

    Returns
    -------
    binned_freqs : ndarray
        Geometric mean frequency of each bin (logarithmic spacing).
    binned_power : ndarray
        Total amplitude (or power, if squared) within each frequency bin.

    Notes
    -----
    - The power currently returned is the amplitude (i.e., not squared). To compute true power,
      you may want to square the amplitudes by replacing `power = amplitudes` with `power = amplitudes**2`.
    - The 0 Hz (DC) component is excluded from both the frequency and power arrays.
    - Frequency bins are spaced logarithmically to capture detail at both low and high frequencies.
    """
    n_points = len(signal)
    dt = t[1] - t[0]
    freqs = rfftfreq(n_points, d=dt)[1:]  # exclude DC
    amplitudes = np.abs(rfft(signal))[1:]  # exclude DC

    power = amplitudes**2
    log_freq_bins = np.logspace(np.log10(freqs.min()), np.log10(freqs.max()), n_bins + 1)
    bin_indices = np.digitize(freqs, log_freq_bins)

    binned_power = np.zeros(n_bins)
    binned_freqs = np.zeros(n_bins)

    for i in range(1, n_bins + 1):
        in_bin = bin_indices == i
        if np.any(in_bin):
            bin_width = log_freq_bins[i] - log_freq_bins[i - 1]
            binned_power[i-1] = power[in_bin].sum() / bin_width
            binned_freqs[i-1] = np.exp(np.mean(np.log(freqs[in_bin])))  # geometric mean

    return binned_freqs, binned_power

def find_crossover_frequency(f, P, min_segment_length=5):
    """
    Estimate the crossover frequency between red noise and white noise 
    in a power spectrum by fitting piecewise linear models in log-log space.

    Parameters
    ----------
    f : array_like
        Array of frequency values (must be positive).
    P : array_like
        Power (or amplitude) values corresponding to each frequency.
    min_segment_length : int, optional
        Minimum number of points to include in each segment of the fit.
        Default is 5.

    Returns
    -------
    f_crossover : float
        Estimated crossover frequency where white noise begins to dominate
        over red noise.
    """
    # make sure f and P are positive, throw an error if not
    if np.any(f <= 0):
        raise ValueError("All frequency values must be positive")
    if np.any(P <= 0):
        raise ValueError("All power values must be positive")
    
    # Filter f and P for 0 or negative values:
    mask_non_positive = (f>0) & (P>0)
    f = f[mask_non_positive]
    P = P[mask_non_positive]

    log_f = np.log10(f)
    log_P = np.log10(P)
    N = len(f)

    best_rss = np.inf
    best_break = None # index of break in frequency array

    mask_again = (np.isfinite(log_f)) & (np.isfinite(log_P))
    log_f = log_f[mask_again]
    log_P = log_P[mask_again]

    # Make sure log_f and log_P same length, throw error if not
    if len(log_f) != len(log_P):
        raise TypeError("expected log_f and log_P to have same length")

    # Try every possible break point within bounds
    for i in range(min_segment_length, N - min_segment_length):
        # Fit red-noise segment
        coeffs1 = np.polyfit(log_f[:i], log_P[:i], 1)
        pred1 = np.polyval(coeffs1, log_f[:i])
        rss1 = np.sum((log_P[:i] - pred1) ** 2)

        # Fit white-noise segment
        coeffs2 = np.polyfit(log_f[i:], log_P[i:], 1)
        pred2 = np.polyval(coeffs2, log_f[i:])
        rss2 = np.sum((log_P[i:] - pred2) ** 2)

        total_rss = rss1 + rss2
        if total_rss < best_rss:
            best_rss = total_rss
            best_break = i

    f_crossover = f[best_break]
    return f_crossover

def calc_max_timescale(t, ts, n_bins, min_segment_length):
    """
    Estimate the maximum characteristic timescale allowed for running median window.

    Parameters
    ----------
    t : array_like
        Array of time values. (in seconds)
    ts : array_like
        Time series data corresponding to each time value.
    n_bins : int
        Number of frequency bins to use when computing the binned power spectrum.
    min_segment_length : int
        Minimum number of points in each segment when fitting red and white noise regions.

    Returns
    -------
    timescale : float (in seconds)
        Estimated maximum characteristic timescale.
        Defined as the inverse of the crossover frequency between red and white noise.
    """
    freqs, power = compute_binned_power_spectrum(ts, t, n_bins=n_bins)
    f_cross = find_crossover_frequency(freqs, power, min_segment_length=min_segment_length)
    timescale = 1.0 / f_cross
    return timescale

def main():
    parser = argparse.ArgumentParser(description="Deredden a timeseries with scipy medfilt.")

    parser.add_argument("--n_bins", type=int, default=30, help="Number of bins used in power spectrum")
    parser.add_argument("--min_segment_length", type=int, default=5, help="Minimum length of rednoise segment when searching for crossover frequency")
    parser.add_argument("--max_pulsar_period", type=float, default=1.0, help="Maximum pulse period in seconds")
    parser.add_argument("--inplace", action="store_true", help="If True, overwrite existing timeseries. Otherwise generate a new timeseries")
    parser.add_argument("--file", required=True, help="name of PRESTO .dat and .inf file to be dereddened")

    args = parser.parse_args()

    # Read in filename properly
    file = args.file
    if file.endswith(".dat"):
        file = file[:-4]

    # Convert the presto .dat file to a numpy file
    dat = np.fromfile(f"{file}.dat", dtype=np.float32)

    # Make t array from inf file
    n_points, dt = read_inf_file(f"{file}.inf")
    t = np.arange(0, dt*n_points, dt) # time array assocated with dat

    # Determine minimum acceptable width
    min_width = 10.0 * args.max_pulsar_period

    # Determine maximum acceptable width
    max_width = calc_max_timescale(t, dat, args.n_bins, args.min_segment_length)

    # Pick width to use
    if min_width < max_width:
        width = (min_width + max_width) / 2
    else:
        width = max_width

    # Deredden the input .dat file
    dat_dereddened = my_deredden(t, dat, width, inplace=args.inplace)

    # Convert the dereddened timeseries back to a presto .dat file
    base_filename = file
    dat_dereddened.tofile(f"{base_filename}_dered.dat")
    print(f"Saved dereddened timeseries to {base_filename}_dered.dat")

    # Also make associated inf file
    my_execute(f"cp {base_filename}.inf {base_filename}_dered.inf")

if __name__ == "__main__":
    main()

end_time = time.time()
print(f"Script ended at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print(f"Total runtime: {end_time - start_time:.2f} seconds")
