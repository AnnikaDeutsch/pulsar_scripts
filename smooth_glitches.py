"""
Identify, remove, and smooth glitches before detrending a timeseries
Created on Fri May 16 8:45 AM 2025
@author: Annika Deutsch
@date: 5/16/25
@title: smooth_glitches.py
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
import sys
import subprocess
import matplotlib.pyplot as plt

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

def compute_derivative(ts):
    return np.diff(ts, prepend=ts[0])

def detect_glitches(t, pulse, sigma_thresh=5.0, plot=False):
    no_glitches = False
    # 1) estimate typical amplitude using median filter
    kernel_size = min(50, int(len(t) / 10))  # ~0.5 sec if 10 sec total duration
    if kernel_size % 2 == 0:
        kernel_size += 1
    envelope = medfilt(np.abs(pulse), kernel_size=kernel_size)

    # 2) compute the residuals from the envelope
    resid = np.abs(pulse) - envelope
    std_resid = np.std(resid[resid < np.percentile(resid, 75)]) # avoid glitch inflated stdev

    # 3) compute derivative of envelope
    derivative = compute_derivative(pulse)
    mean = np.mean(derivative)
    std = np.std(derivative)

    # 4a) derivative test: catches abrupt single-sample jumps (a glitch's onset/offset)
    deriv_mask = np.abs(derivative - mean) > sigma_thresh * std

    # 4b) robust global-outlier test: catches sustained baseline-offset glitches (plateaus).
    # A local median-filtered envelope adapts to a plateau within ~kernel_size/2 samples, so
    # its interior looks normal by local standards -- only a baseline computed independently
    # of position (global median/MAD, robust as long as glitches are a minority of the data)
    # stays anchored and flags the whole glitch, not just its edges. Uses the signed pulse
    # (not abs(pulse), which is half-normal and breaks the MAD->sigma conversion below).
    med = np.median(pulse)
    mad = np.median(np.abs(pulse - med))
    robust_std = 1.4826 * mad if mad > 0 else std_resid  # 1.4826 * MAD ~= std, for normally-distributed data
    plateau_mask = np.abs(pulse - med) > sigma_thresh * robust_std

    # 4) identify where either test flags a glitch
    glitch_mask = deriv_mask | plateau_mask
    all_glitch_idxs = np.where(glitch_mask)[0]
    all_glitch_times = t[all_glitch_idxs]

    # 5) Identify the glitches based on clustering of flags
    # Step 1: Sort (just in case)
    all_glitch_idxs = np.sort(all_glitch_idxs)

    # 6) Compute gaps
    diffs = np.diff(all_glitch_idxs)

    # 7) Set a gap threshold to split clusters (e.g., 50)
    n_points = len(t)
    threshold = (n_points) / 20
    split_indices = np.where(diffs > threshold)[0] + 1

    # 8) Split into clusters
    clusters = np.split(all_glitch_idxs, split_indices)

    # 9) Extract start and end of each cluster as tuples
    if (len(clusters) == 1
        and isinstance(clusters[0], np.ndarray)
        and clusters[0].dtype == np.int64
        and clusters[0].size == 0):
        no_glitches = True
        glitch_idx_bounds = [(0,1)]
    else:
        glitch_idx_bounds = np.empty((0,2), dtype=int)
        for cluster in clusters:
            tup = (cluster[0], cluster[-1])
            glitch_idx_bounds = np.vstack([glitch_idx_bounds, tup])

    # optional plot timeseries
    if plot:
        plt.figure(figsize=(12, 4))
        plt.plot(t, pulse, label="Time Series")
        plt.plot(t, envelope, label="Median Envelope", color='orange')
        plt.plot(t[all_glitch_idxs], pulse[all_glitch_idxs], 'rx', label="Detected Glitch")
        for start, end in glitch_idx_bounds:
            plt.axvspan(t[start], t[end], color='red', alpha=0.3)
        plt.xlabel("Time (s)")
        plt.ylabel("Amplitude")
        plt.title("Glitch Detection via Envelope Derivative Changes")
        plt.legend()
        plt.grid(True)
        plt.tight_layout()
        plt.show()

    # plot residuls: 
    if plot:
        plt.figure(figsize=(12, 4))
        plt.plot(t, resid, label="Residuals")
        plt.axhline(sigma_thresh * std_resid, linestyle='--', color='r')
        plt.xlabel("Time (s)")
        plt.ylabel("Amplitude")
        plt.title("Residuals")
        plt.legend()
        plt.grid(True)
        plt.tight_layout()
        plt.show()
    
    return glitch_idx_bounds, no_glitches

def interpolate_cleaned_pulse(pulse, t, glitch_windows, no_glitches, plot=False):
    if no_glitches:
        return pulse
    else:
        # Copy original
        cleaned_pulse = pulse.copy()

        # Step 1: Create a mask of glitch regions 
        mask = np.zeros_like(pulse, dtype=bool)
        for start, end in glitch_windows:
            mask[start:end] = True

        # Step 2: Interpolate over non-glitch regions
        interp_func = np.interp(
            x=t,
            xp=t[~mask],
            fp=cleaned_pulse[~mask]
        )

        # Step 3: Replace glitch regions
        cleaned_pulse[mask] = interp_func[mask]

        # Step 4: Calculate a new envelope without the glitch regions
        kernel_size = min(50, int(len(t) / 10))  # ~0.5 sec if 10 sec total duration
        if kernel_size % 2 == 0:
            kernel_size += 1
        envelope = medfilt(np.abs(cleaned_pulse), kernel_size=kernel_size)

        # Step 5: Use the ENVELOPE in the glitch regions as the interpolation (seems smoother)
        final_pulse = pulse.copy()
        final_pulse[mask] = envelope[mask]

        # Step 6: Optional Plot
        if plot:
            plt.figure(figsize=(12, 4))
            plt.plot(t, pulse, label='Original Pulse', alpha=0.5)
            plt.plot(t, cleaned_pulse, label='Interpolated Pulse', color='green', linewidth=1.5)
            plt.plot(t, final_pulse - 15.0, label="Envelope Pulse (offset)", color='orange')
            # Highlight glitch regions
            for start, end in glitch_windows:
                plt.axvspan(t[start], t[end], color='red', alpha=0.2, label='Glitch Region')
            # Prevent duplicate legend entries
            handles, labels = plt.gca().get_legend_handles_labels()
            unique = dict(zip(labels, handles))
            plt.legend(unique.values(), unique.keys())
            plt.xlabel("Time (s)")
            plt.ylabel("Amplitude")
            plt.title("Glitch Interpolation Visualization")
            plt.grid(True)
            plt.tight_layout()
            plt.show()

        return cleaned_pulse

def read_inf_file(file):
    """Read in the input file to get n_points and dt"""
    with open(file, 'r') as f:
        for line in f:
            if "Number of bins in the time series" in line:
                n_points = int(line.split('=')[1].strip())
            elif "Width of each time series bin (sec)" in line:
                dt = float(line.split('=')[1].strip())
    return n_points, dt

def main():
    parser = argparse.ArgumentParser(description="Pre-process a time series to prepare for detrending")

    parser.add_argument("--sigma_thresh", type=float, default=4.0, help="Threshold for how much the derivative can deviate from the rest of the ts")
    parser.add_argument("--inspect", action="store_true", help="Visually inspect glitch flags before smoothing")
    parser.add_argument("--file", required=True, help="name of PRESTO .dat file to be smoothed")

    args = parser.parse_args()

    # Read in filename properly
    file = args.file
    if file.endswith(".dat"):
        file = file[:-4]

    # Convert the presto .dat file to a numpy file
    pulse = np.fromfile(f"{file}.dat", dtype=np.float32)

    # Make t array from inf file
    n_points, dt = read_inf_file(f"{file}.inf")
    t = np.arange(0, dt*n_points, dt) # time array assocated with dat

    # Detect glitches:
    if args.inspect:
        accept = False
        sigma = args.sigma_thresh
        while accept != True:
            glitch_windows, no_glitches = detect_glitches(t, pulse, 
                                            sigma_thresh=sigma, plot=True)
            # Ask user if they are happy with the flagged glitches
            ask = bool(input("Are these bounds acceptable? Enter True if yes, leave blank if no: "))
            if ask:
                accept = True
            else:
                sigma = float(input("Enter a new sigma_thresh (float): "))
    else:
        glitch_windows, no_glitches = detect_glitches(t, pulse, 
                                        sigma_thresh=args.sigma_thresh)
    
    # Smooth pulse:
    cleaned_pulse = interpolate_cleaned_pulse(pulse, t, glitch_windows, no_glitches) 

    # Convert the dereddened timeseries back to a presto .dat file
    base_filename = file
    cleaned_pulse.tofile(f"{base_filename}_smoothed.dat")
    print(f"Saved smoothed timeseries to {base_filename}_smoothed.dat")

    # Also make associated inf file
    my_execute(f"cp {base_filename}.inf {base_filename}_smoothed.inf")

if __name__ == "__main__":
    main()

end_time = time.time()
print(f"Script ended at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print(f"Total runtime: {end_time - start_time:.2f} seconds")
