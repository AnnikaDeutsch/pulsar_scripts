"""
Make a fake pulsar

Created on Thur Apr 23 8:15 AM 2025

@author: Annika Deutsch
@date: 4/23/25
@title: fake_pulsar.py
@CPU: MacBook Pro Apple M3
@Operating System: Sonoma 14.6.1
@Interpreter and version no.: python 3.12.2
"""
# Imports
import argparse
import numpy as np
import matplotlib.pyplot as plt
from scipy.fft import rfft, irfft, rfftfreq
from presto import presto
from datetime import datetime
import time
import os
from scipy.special import erfinv

# Script Logging/Timing
# --------------------

start_time = time.time()
print(f"Script started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
outfile_name = f"test_{timestamp}" # name of ultimate output file
dir = os.getcwd() # working directory name, in case needed anywhere


# Generate a simple time series with a gaussian pulse on some period
def generate_pulse_timeseries(n_points, dt, f0, f1, f2, amplitude, sigma, phase, noise, null,  
                              nulling_prob, modulate_amp_log, modulate_amp_power, modulate_FWHM, alpha=2,
                              S1=1, S2=10000, log_norm_sig=0.7):
    # Make an array of length n_points, stepping by dt at each element
    t = np.arange(n_points, dtype=np.float32) * dt 

    # Calculate the phase of the pulse based on freq + rotational phase values: φ(t) = 2π(f0 t + ½ f1 t² + ⅙ f2 t³) + phase
    phase = np.deg2rad(phase) # convert input phase from degrees to radians
    phi = 2 * np.pi * (f0 * t + 0.5 * f1 * t**2 + (1/6) * f2 * t**3) + phase

    # Make sure phase of pulse properly wraps so the pulse shape doesn't intrinsically vary
    wrapped_phase = np.remainder(phi + np.pi, 2*np.pi) - np.pi # shift by pi, take modulo 2 pi, then shift back by pi

    if modulate_amp_log or modulate_amp_power or modulate_FWHM:
        # Find each pulse:
        near_peak = np.abs(wrapped_phase) < (3*sigma) # bool array True when near peak, False when not 
        peak_indices = np.where((near_peak[:-1] == False) & (near_peak[1:] == True))[0] + 1 # previous element was False and next element is True

        if modulate_amp_log:
            # Generate log-normal amplitude for each pulse, based on mean amplitude of pulses 
            mu_amp, sigma_amp = get_lognormal_params(amplitude, log_norm_sig)
            peak_amplitudes = draw_lognormal(mu_amp, sigma_amp, len(peak_indices)).astype(np.float32)
            # Check that log-normal dist getting applied -- remove once done testing code
            plt.figure(figsize=(6,4))
            plt.hist(peak_amplitudes, bins=100, density=True, histtype='step', label='Simulated Amplitude Distribution')
            plt.xscale('log')
            plt.yscale('log')
            plt.ylabel('Probability Density')
            plt.xlabel('S')
            plt.title(fr'Log Normal Pulse Amplitude Distribution')
            plt.legend()
            plt.tight_layout()
            plt.show()
        elif modulate_amp_power:
            # Assign alpha, S1, S2
            alpha = alpha
            S1 = S1
            S2 = S2
            # Generate peak amplitudes 
            peak_amplitudes = draw_power_law(alpha, S1, S2, len(peak_indices)).astype(np.float32)
            # Check that power law dist getting applied -- remove once done testing
            plt.figure(figsize=(6, 4))
            plt.hist(peak_amplitudes, bins=100, density=True, histtype='step', label='Simulated Amplitude Distribution')
            plt.xscale('log')
            plt.yscale('log')
            plt.xlabel('S')
            plt.ylabel('Probability Density')
            plt.title(fr'Pulse Amplitude Distribution $dN/dS \propto S^{{-{alpha}}}$')
            plt.legend()
            plt.tight_layout()
            plt.show()
        else:
            # If not modifying amps, just make an array of the same length, with every element = amplitude
            peak_amplitudes = np.full(len(peak_indices), amplitude, dtype=np.float32) 

        if modulate_FWHM: #note that this feature should in general not be used 
            print("Do you really want to do this?")
            # Generate log-normal amplitude for each pulse, based on mean amplitude of pulses 
            mu_FWHM, sigma_FWHM = get_lognormal_params(sigma, 0.2) # lognorm_sigma of 0.2 gives ~20% variation in pulse amplitude
            peak_sigmas = np.random.lognormal(mean=mu_FWHM, sigma=sigma_FWHM, size=len(peak_indices)).astype(np.float32)
            peak_sigmas = np.clip(peak_sigmas, 0.25 * sigma, 2.0 * sigma)
            # Check that log-normal dist getting applied -- remove once done testing code
            plt.hist(peak_sigmas, bins=50)
            plt.title("Width (Sigma) Modulation")
            plt.show()
        else:
            # If not modifying FWHM, just make an array of the same length, with every element = amplitude
            peak_sigmas = np.full(len(peak_indices), sigma, dtype=np.float32)

        # Now build pulses one by one
        pulse = np.zeros_like(t, dtype=np.float32)

        for amp, sig, idx in zip(peak_amplitudes, peak_sigmas, peak_indices):
            local_pulse = amp * np.exp(-0.5 * ((t - t[idx]) / sig)**2) # Make a Gaussian pulse w/ assigned amp + sig
            pulse += local_pulse
    else:
        # Default: all pulses same width and amplitude
        pulse = amplitude * np.exp(-0.5 * (wrapped_phase / sigma)**2)


    if null:
        # Find each pulse:
        near_peak = np.abs(wrapped_phase) < (3*sigma) # bool array True when near peak, False when not 
        peak_indices = np.where((near_peak[:-1] == False) & (near_peak[1:] == True))[0] + 1

        mask = np.empty(n_points, dtype=bool)
        mask[0] = True # always start true
        last = mask[0]
        for i in range(1, n_points):
            # if near a peak, give a chance of nulling:
            if i in peak_indices:
                if np.random.rand() < nulling_prob:
                    mask[i] = not last # make sure chain flips if called for
                    last = mask[i]
                else:
                    mask[i] = last # make sure chain continues if no flip
            else:
                mask[i] = True # make sure noise floor is maintained if not near a peak
        pulse *= mask

    # Add noise
    pulse += np.random.normal(0, noise, size=n_points).astype(np.float32)
    return t, pulse.astype(np.float32)

def save_to_presto_dat(timeseries, filename):
    timeseries.tofile(f"{filename}.dat")
    print(f"Saved PRESTO .dat file to: {filename}.dat")

def save_to_presto_fft(fft, filename):
    fft.tofile(f"{filename}.fft")
    print(f"Saved PRESTO .fft file to: {filename}.fft")

def save_inf_file(filename_base, num_bins, dt, notes=None):
    """
    Save a .inf file in PRESTO format.

    Parameters:
    - filename_base (str): Base filename without suffix (e.g., 'test').
    - num_bins (int): Number of bins in the time series.
    - dt (float): Width of each time series bin in seconds.
    - notes (str, optional): Additional notes to include.
    """
    T = num_bins * dt
    r = 1.0 / dt

    inf_content = f"""\
                Data file name without suffix          =  {filename_base}
                Telescope used                         =  None (Artificial Data Set)
                Number of bins in the time series      =  {num_bins}
                Width of each time series bin (sec)    =  {dt:.6f}
                Any breaks in the data? (1 yes, 0 no)  =  0
                Data analyzed by                       =  Unknown
                Any additional notes:
                    T = {T:.6f} and r = {r:.6f}
                """
    if notes:
        inf_content += f"       {notes.strip()}\n"

    with open(f"{filename_base}.inf", "w") as f:
        f.write(inf_content)

def inject_rednoise(ts, t, spect=-2.5, cross_freq=10.0):
    """
    Inject red noise into a timeseries using a power-law spectrum. Local version, does not use presto
    
    Parameters:
    - ts: input timeseries (1D NumPy array)
    - spect: spectral index (e.g., -2.5 for red noise)
    
    Returns:
    - ts_red: time series with red noise injected (real-valued)
    - fft_red: red noise-modulated FFT (complex-valued)
    """
    n_points = len(ts)
    dt = t[1]-t[0]
    total_duration = n_points * dt
    # The bin where the rednoise function will equal 1 (rednoise amplitude)
    crossbin = cross_freq * total_duration
    xs = np.arange(n_points//2+1, dtype=np.float32) / crossbin

    fft = rfft(ts)
    # Apply red noise power spectrum modulation
    mod = np.sqrt(xs**spect + 1.0)
    fft[1:] *= mod[1:]  # skip DC term at index 0
    
    # Inverse FFT to get back to time domain
    ts_red = irfft(fft, n=n_points)
    
    return ts_red

def draw_lognormal(mu, sigma, size):
    """
    Draw random samples from a log normal distribution using inverse transform sampling.

    Parameters 
    ----------
    mu : float
        Mean of underlying log normal distribution
    sigma : float
        Standard deviation of distribution
    size: int
        Number of samples to generate

    Returns
    -------
    samples : ndarray
        log-normal distributed samples
    """
    # Draw uniform samples from (0,1)
    u = np.random.uniform(0,1,size)

    # Use inverse CDF of the log-normal distribution (just exp of inverse CDF of normal distribution)
    z = np.sqrt(2) * sigma * erfinv(2 * u - 1) + mu
    samples = np.exp(z)

    return samples

def draw_power_law(alpha, S1, S2, size):
    """Draw random samples from a power-law distribution using inverse transform sampling. Based on McLaughlin and 
    Cordes (2003).
    
    Parameters:
        alpha (float): Power-law index (must be > 0)
        S1 (float): Lower cutoff
        S2 (float): Upper cutoff
        size (int): Number of samples to generate
        
    Returns:
        samples (ndarray): Power-law distributed samples
    """
    assert alpha > 0 and S1 > 0 and S2 > S1, "Ensure alpha > 0 and S2 > S1 > 0"
    
    # Uniform samples
    u = np.random.uniform(0, 1, size)
    
    if alpha == 1:
        # Special case where integral involves log
        samples = S1 * (S2 / S1) ** u
    else:
        exponent = 1 - alpha
        norm = S2**exponent - S1**exponent
        samples = (u * norm + S1**exponent) ** (1 / exponent)
    
    return samples

def get_lognormal_params(mean_linear, sigma):
    """
    Calculate (mu, sigma) for log-normal distribution
    given mean in linear space and sigma in log space.
    """
    mu = np.log(mean_linear) - 0.5 * sigma**2
    return mu, sigma

def add_glitches(pulse, time, glitch_period, glitch_size=5.0, glitch_window=10):
    # 1) Decide how many glitches to add
    n_points = len(time)
    ts_duration = int(time[-1])
    num_glitches = int(ts_duration / glitch_period)

    # 2) Choose random glitch locations
    glitch_location = np.random.choice(n_points, size=num_glitches, replace=False)
    glitch_location = np.sort(glitch_location)

    # 3) Apply local, upward-only glitches
    glitch_size = max(0.20 * np.mean(pulse), glitch_size) # pick the larger of 20% of average pulse value and the user input 
    window = max(int(0.05*n_points), glitch_window) # pick the larger of 5% of n_points and the user input

    for i in glitch_location:
        scale = np.random.uniform(0.0, 1.0)  # varies glitch size
        glitch = glitch_size * scale
        end = min(i + window, n_points)  # prevent overflow
        pulse[i:end] += glitch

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

def main():
    parser = argparse.ArgumentParser(description="Generate a synthetic time series with a Gaussian pulse train.")

    parser.add_argument("--n_points", type=int, default=1000000, help="Number of data points in the time series")
    parser.add_argument("--dt", type=float, default=0.001, help="Time step between points")
    parser.add_argument("--f0", type=float, default=10.0, help="Pulse frequency (Hz)")
    parser.add_argument("--f1", type=float, default=0.0, help="Frequency derivative (Hz/s)")
    parser.add_argument("--f2", type=float, default=0.0, help="Second frequency derivative (Hz/s²)")
    parser.add_argument("--amplitude", type=float, default=0.05, help="Pulse amplitude")
    parser.add_argument("--sigma", type=float, default=0.0085, help="Pulse stdev")
    parser.add_argument("--phase", type=float, default=0.0, help="Initial pulse phase (Note: input as degrees!!!)")
    parser.add_argument("--noise", type=float, default=1.0, help="Noise level (std dev)")
    parser.add_argument("--modulate_amp_log", action="store_true", help="Modulate pulse amplitude by log normal distribution")
    parser.add_argument("--log_norm_sigma", type=float, default=0.7, help="Standard deviation of log normal distribution")
    parser.add_argument("--modulate_amp_power", action="store_true", help="Modulate pulse amplitude by power law distribution")
    parser.add_argument("--alpha", type=float, default=2.0, help="Power-law amp distribution spectral index (1<alpha<3)")
    parser.add_argument("--S1", type=float, default=1.0, help="Lower cutoff of power-law distribution")
    parser.add_argument("--S2", type=float, default=10000.0, help="Upper cutoff of power-law distribution")
    parser.add_argument("--modulate_FWHM", action="store_true", help="Modulate pulse FWHM by log normal distribution")
    parser.add_argument("--null", action="store_true", help="Randomly null pulsar with some probability")
    parser.add_argument("--nulling_prob", type=float, default=0.03, help="Probability of pulsar nulling")
    parser.add_argument("--rednoise", action="store_true", help="Inject rednoise power spectrum")
    parser.add_argument("--rednoise_spectrum", type=float, default=-2.5, help="Rednoise power spectrum")
    parser.add_argument("--rednoise_cross_freq", type=float, default=1.0, help="Frequency where dominance crosses to WN")
    parser.add_argument("--glitch", action="store_true",help="Add timeseries telescope glitches")
    parser.add_argument("--glitch_period", type=int, default=100, help="One glitch happens every (this amount) seconds")
    parser.add_argument("--glitch_size", type=float, default=5.0, help="Amplitude of timeseries jump")
    parser.add_argument("--glitch_window", type=int, default=100, help="Duration of glitch (in n_points)")
    parser.add_argument("--outfile", help="Output .dat and .inf file")

    args = parser.parse_args()
    if args.outfile != None:
        outfile_name = args.outfile
    else:
        outfile_name = f"test_{timestamp}"

    # Enforce that only one amplitude modulation method is active
    if args.modulate_amp_log and args.modulate_amp_power:
        raise ValueError("Only one of --modulate_amp_log or --modulate_amp_power can be set. Choose one.")

    # Enforce valid range for alpha
    if args.modulate_amp_power:
        if not (1.0 <= args.alpha <= 3.0):
            raise ValueError("Power-law index alpha must be between 1 and 3 when using --modulate_amp_power.")
        
    # Generate pure gaussian white noise if amplitude --0.0
    if args.amplitude == 0.0:
        print("Amplitude set to 0.0 — generating pure white noise.")
        t = np.arange(args.n_points, dtype=np.float32) * args.dt
        pulse = np.random.normal(0, args.noise, size=args.n_points).astype(np.float32)
    else:
        t, pulse = generate_pulse_timeseries(
            args.n_points, args.dt, args.f0, args.f1, args.f2,
            args.amplitude, args.sigma, args.phase, args.noise, args.null,
            args.nulling_prob, args.modulate_amp_log, args.modulate_amp_power, args.modulate_FWHM,
            alpha=args.alpha, S1=args.S1, S2=args.S2, log_norm_sig=args.log_norm_sigma
        )

    # Inject a rednoise spectrum into the timeseries
    if args.rednoise:
        pulse = inject_rednoise(pulse, t, spect=args.rednoise_spectrum, cross_freq=args.rednoise_cross_freq)

    # Inject glitches into the timeseries ON TOP of every other effect
    if args.glitch:
        add_glitches(pulse, t, args.glitch_period, glitch_size=args.glitch_size, glitch_window=args.glitch_window)

    # FFT final timeseries!
    fft = rfft(pulse)

    # Save timeseries to presto .dat file, fft to presto .fft file, and make .inf file
    save_to_presto_dat(pulse, outfile_name)
    save_to_presto_fft(fft, outfile_name)
    save_inf_file(outfile_name, num_bins=args.n_points, dt=args.dt)

if __name__ == "__main__":
    main()

end_time = time.time()
print(f"Script ended at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print(f"Total runtime: {end_time - start_time:.2f} seconds")
