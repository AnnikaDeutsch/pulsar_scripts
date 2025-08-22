#%%
import numpy as np
import matplotlib.pyplot as plt
from scipy import special
import subprocess
import sys
import argparse

#%%
def myexecute(cmd):
    print(f"\nRunning: '{cmd}'\n")
    process = subprocess.Popen(
            cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    for line in process.stdout:
        print(line, end='') # make sure everything printed to the terminal goes thru Tee and gets saved in log file
        sys.stdout.flush()
    process.wait()

def zeta(width, delta_DM, freq, delta_freq):
    """ Function used to calculate I_max
    
    Parameters
    ----------
    width : float
        intrinsic pulse width in ms
    delta_DM : array
        DM step in pc cm^-3
    freq : float
        observing frequency (GHz)
    delta_freq : float
        frequency step (bandwidth, GHz)

    Returns
    -------
    zeta : float (dimensionless)
    """
    return (6.91 / width)*(delta_DM / (freq**2))*(delta_freq / freq)

def I_max(zeta):
    """ Amplitude of a dedispersed pulse relative to perfect dedispersion, assuming a Gaussian shaped pulse.

    I_max = (sqrt(pi)/2) * erf(z)/z, with a stable limit at z=0.
    
    Parameters
    ----------
    zeta : scalar or array

    Returns
    -------
    I_max : scalar or array ()
    """ 
    z = np.asarray(zeta, dtype=float)
    small = np.abs(z) < 1e-7

    # When zeta is small, use the series expansion of erf: erf(z) ≈ (2/√π)(z - z^3/3 + z^5/10 - ...)
    series = 1.0 - (z**2)/3.0 + (z**4)/10.0 # erf(z)/z
    main = (np.sqrt(np.pi)/2.0) * special.erf(z) / z

    return np.where(small, series, main) # when small, use series, otherwise use main

#%%
def main():
    parser = argparse.ArgumentParser(description=r"Calculate the pulse amplitude loss from imperfect dedispersion in error $\delta$DM")

    parser.add_argument("-w", type=float, default=10.0, help="Intrinsic Pulse Width in ms")
    parser.add_argument("-f", type=float, default=1.2, help="Observing frequency in GHz")
    parser.add_argument("-df", type=float, default=0.1, help="Frequency step in GHz")
    parser.add_argument("-dm", type=float, default=33.0, help="Cluster DM, pc cm^-3")
    parser.add_argument("--cluster", required=True, help="Name of the Cluster")

    args = parser.parse_args()

    DM_cluster = args.dm
    DM_trials = np.linspace(0, DM_cluster + 50, 1000)
    delta_DM = DM_trials - DM_cluster
    W = args.w
    freq = args.f
    delta_freq = args.df

    Zeta = zeta(W, delta_DM, freq, delta_freq)
    Imax = I_max(Zeta)

    plt.plot(DM_cluster+delta_DM, Imax)
    plt.xlabel('DM (pc cm$^{-3}$)')
    plt.ylabel('Pulse Peak / True Pulse Peak')
    cluster_name = args.cluster
    plt.title(f'Amplitude vs. DM for {cluster_name} with Pulse Width {W} ms')
    filename = f"{cluster_name}_{W}ms.png"
    plt.savefig(filename, dpi=300, bbox_inches='tight')

if __name__ == "__main__":
    main()
# %%
