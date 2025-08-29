"""
Calculate the pulse amplitude loss due to imperfect dedispersion as one moves away from the true cluster DM

Created on Tue Aug 19 2025

@author: Annika Deutsch
@date: 8/19/2025
@title: dm_curve.py
@CPU: MacBook Pro Apple M3
@Operating System: Sonoma 14.6.1
@Interpreter and version no.: python 3.12.2
"""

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
    """ Dimensionless parameter that goes into I_max.
        See Eqn 21 of Cordes 2002 for details.
    
    Parameters
    ----------
    width : float
        intrinsic pulse width (ms)
    delta_DM : array
        DM step (pc cm^-3)
    freq : float
        observing frequency (GHz)
    delta_freq : float
        frequency step (bandwidth, GHz)

    Returns
    -------
    zeta : array (dimensionless)
    """
    return (6.91 / width)*(delta_DM / (freq**2))*(delta_freq / freq)

def I_max(zeta):
    """ Amplitude of a dedispersed pulse relative to perfect dedispersion, 
        assuming a Gaussian shaped pulse. See Eqn 21 of Cordes 2002 for details.

    I_max = (sqrt(pi)/2) * erf(z)/z, with a stable limit at z=0.
    
    Parameters
    ----------
    zeta : scalar or array

    Returns
    -------
    I_max : scalar or array
    """ 
    z = np.asarray(zeta, dtype=float)
    small = np.abs(z) < 1e-8

    # When zeta is small, use the series expansion of erf: 
    # erf(z) ≈ (2/√π)(z - z^3/3 + z^5/10 - ...)
    series = 1.0 - (z**2)/3.0 + (z**4)/10.0 # series expansion of erf(z), divided by z
    main = (np.sqrt(np.pi)/2.0) * special.erf(z) / z

    return np.where(small, series, main) # when small, use series, otherwise use main

#%%
def main():
    parser = argparse.ArgumentParser(description=r"Calculate the pulse amplitude loss from imperfect dedispersion in error $\delta$DM, for a range of pulse periods")

    parser.add_argument("-w", type=float, default=5.0, help="Intrinsic Pulse Width, in ms")
    parser.add_argument("-maxp", type=float, default=100.0, help="Maximum pulse period being searched, in ms")
    parser.add_argument("-minp", type=float, default=100.0, help="Minimum pulse period being searched, in ms")
    parser.add_argument("-num_p", type=int, default=10, help="Number of trial pulse periods to step through")
    parser.add_argument("-ducy", type=float, default=0.05, help="Pulsar Duty Cycle, Float between 0.00 and 1.00")
    parser.add_argument("-f", type=float, default=1.2, help="Observing frequency in GHz")
    parser.add_argument("-df", type=float, default=0.1, help="Frequency step in GHz (bandwidth)")
    parser.add_argument("-dm", type=float, default=33.0, help="Cluster DM, pc cm^-3")
    parser.add_argument("--cluster", required=True, help="Name of the Cluster")

    args = parser.parse_args()

    # Define central and trial dms, freqs
    DM_cluster = args.dm
    DM_trials = np.linspace(0, DM_cluster + 50, 1000) # arbitrary range of DMs to search, I chose 50 but modify as desired
    delta_DM = DM_trials - DM_cluster
    freq = args.f
    delta_freq = args.df

    # Define pulse period search range
    if args.maxp == args.minp:
        period = np.array([args.maxp])
    else:
        period = np.linspace(args.minp, args.maxp, args.num_p)

    # Define duty cycle and width(s)
    ducy = args.ducy
    W = ducy * period

    # Set up colors for different width curves
    plt.figure()
    cmap = plt.get_cmap("viridis")                   
    colors = cmap(np.linspace(0, 1, len(W)))       

    for width, color in zip(W, colors):
        Zeta = zeta(width, delta_DM, freq, delta_freq)
        Imax = I_max(Zeta)
        # Find fractional amplitude at DM=0
        Imax_0 = Imax[delta_DM == -DM_cluster]
        plt.plot(DM_cluster+delta_DM, Imax, label=f'P$_{{max}}$={(width/ducy):.1f} ms, Frac S/N$_{{DM=0}}$: {Imax_0[0]:.1f}', color = color)

    #plt.axvline(DM_cluster, ls = "--", color='r', label="Cluster DM")
    plt.xlabel('DM (pc cm$^{-3}$)')
    plt.ylabel('Pulse Peak / True Pulse Peak')
    cluster_name = args.cluster
    plt.title(f'{cluster_name}, DM = {DM_cluster} (pc cm$^{{-3}}$), Duty Cycle = {ducy}')
    plt.legend()
    plt.tight_layout()
    filename = f"{cluster_name}_{ducy}ducy.png"
    plt.savefig(filename, dpi=300, bbox_inches='tight')

if __name__ == "__main__":
    main()
# %%
