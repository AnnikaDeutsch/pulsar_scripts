"""
Calculate the sensitivity of incoherent harmonic summing to pulsed signals, relative to a
single-Fourier-bin search, as a function of pulse duty cycle. Reproduces Fig. 5 of
Ransom, Eikenberry & Middleditch (2002, AJ 124, 1788), with optional finite-sampling
effects for a specific period and sample time.

Created on Fri Sep 25 2026

@author: Annika Deutsch
@date: 9/25/2026
@title: harmonic_sensitivity.py
@CPU: MacBook Pro Apple M3
@Operating System: Sonoma 14.6.1
@Interpreter and version no.: python 3.12.2
"""

#%%
import numpy as np
import matplotlib.pyplot as plt
from scipy import special, stats, optimize
import argparse

KAPPA_MIN = 1e-6 # below this the MVMD is indistinguishable from a sinusoid

#%%
def mvmd_fwhm(kappa):
    """ Fractional FWHM of a modified von Mises distribution (MVMD) pulse.
        See Eqn 21 of Ransom et al. 2002.

    FWHM = arccos[ln(cosh k) / k] / pi

    Parameters
    ----------
    kappa : float
        MVMD shape parameter (0 -> sinusoid, inf -> Gaussian)

    Returns
    -------
    fwhm : float (fraction of the pulse period)
    """
    # ln(cosh k) written so it doesn't overflow at large k
    lncosh = kappa + np.log1p(np.exp(-2.0*kappa)) - np.log(2.0)
    return np.arccos(lncosh / kappa) / np.pi

def mvmd_kappa(ducy):
    """ Invert Eqn 21 numerically: the MVMD shape parameter for a given duty cycle (fractional FWHM).

    Parameters
    ----------
    ducy : float
        pulse duty cycle, 0 < ducy <= 0.5 (0.5 is a pure sinusoid)

    Returns
    -------
    kappa : float
    """
    if ducy >= mvmd_fwhm(KAPPA_MIN):
        return KAPPA_MIN
    return optimize.brentq(lambda k: mvmd_fwhm(k) - ducy, KAPPA_MIN, 1e8)

def harmonic_powers(ducy, nharm, period=None, dt=None):
    """ Fourier power in harmonics 1..nharm of an MVMD pulse, relative to the fundamental.
        The MVMD's h-th harmonic has amplitude proportional to I_h(kappa) (Ransom et al. 2002, Eqn 24).

    If period and dt are given, harmonics above the Nyquist frequency are dropped and the rest are
    attenuated by the sinc(h dt / P) response of binned samples (Ransom et al. 2002, Sec 3.4.1).

    Parameters
    ----------
    ducy : float
        pulse duty cycle (fractional FWHM)
    nharm : int
        number of harmonics to return
    period : float, optional
        pulse period (ms)
    dt : float, optional
        sample time (ms)

    Returns
    -------
    rel_power : array, length nharm (rel_power[0] = 1)
    """
    h = np.arange(1, nharm + 1)
    kappa = mvmd_kappa(ducy)
    if kappa <= KAPPA_MIN:
        amp = (h == 1).astype(float) # sinusoid: all power in the fundamental
    else:
        amp = special.ive(h, kappa) # exponentially scaled Bessel fn; the scaling cancels in the ratio
    if period is not None and dt is not None:
        amp = amp * np.abs(np.sinc(h * dt / period)) # np.sinc(x) = sin(pi x)/(pi x)
        amp[h / period > 1.0 / (2.0 * dt)] = 0.0
    return (amp / amp[0])**2

def required_power(nsum, fap, pdet):
    """ Signal power needed in a sum of nsum normalized powers to be detected.
        Noise-only: 2*P_m ~ chi^2 with 2m dof. With signal: 2*P_m ~ noncentral chi^2 with
        noncentrality 2*P_s (Groth 1975; Ransom et al. 2002, Sec 3.3).

    Parameters
    ----------
    nsum : int
        number of harmonics summed
    fap : float
        false-alarm probability per trial
    pdet : float
        detection probability

    Returns
    -------
    P_s : float (in units of the mean noise power per bin)
    """
    thresh = stats.chi2.isf(fap, 2*nsum)
    return optimize.brentq(lambda ps: stats.ncx2.sf(thresh, 2*nsum, 2*ps) - pdet, 1e-8, 1e6)

def relative_sensitivity(ducy, nsum, fap, pdet, period=None, dt=None):
    """ Minimum detectable amplitude when summing nsum harmonics, divided by the
        minimum detectable amplitude of a single-bin (fundamental only) search. Lower is better.

    Returns
    -------
    ratio : float
    """
    rel_power = harmonic_powers(ducy, nsum, period, dt)
    ps_m = required_power(nsum, fap, pdet)
    ps_1 = required_power(1, fap, pdet)
    # the fundamental power needed for the summed harmonics to reach ps_m, relative to ps_1
    return np.sqrt(ps_m / (ps_1 * rel_power.sum()))

#%%
def main():
    parser = argparse.ArgumentParser(description="Sensitivity of incoherent harmonic summing vs pulse duty cycle (Ransom et al. 2002, Fig. 5)")

    parser.add_argument("-harms", type=int, nargs="+", default=[1, 2, 4, 8, 16, 32], help="Numbers of harmonics summed, one curve each")
    parser.add_argument("-mind", type=float, default=0.01, help="Minimum duty cycle (fractional FWHM) plotted")
    parser.add_argument("-maxd", type=float, default=0.5, help="Maximum duty cycle plotted (0.5 = sinusoid)")
    parser.add_argument("-num_d", type=int, default=200, help="Number of duty cycles to step through")
    parser.add_argument("-fap", type=float, default=1e-3, help="False-alarm probability for the whole search")
    parser.add_argument("-ntrials", type=float, default=1.0, help="Number of independent trials; per-trial false-alarm probability is fap/ntrials")
    parser.add_argument("-pdet", type=float, default=0.5, help="Detection probability")
    parser.add_argument("-p", type=float, default=None, help="Pulse period in ms (with -dt, applies Nyquist cutoff and sampling loss)")
    parser.add_argument("-dt", type=float, default=None, help="Sample time in ms (with -p)")
    parser.add_argument("-w", type=float, default=None, help="Pulse FWHM in ms (with -p, marks the duty cycle w/p on the plot)")
    parser.add_argument("-ducy", type=float, default=None, help="Pulse duty cycle to mark on the plot (alternative to -w)")
    parser.add_argument("-o", default=None, help="Output filename")

    args = parser.parse_args()

    if (args.p is None) != (args.dt is None):
        parser.error("-p and -dt must be given together")
    if args.w is not None and args.p is None:
        parser.error("-w needs -p to compute a duty cycle")

    fap_trial = args.fap / args.ntrials
    ducys = np.geomspace(args.mind, args.maxd, args.num_d)
    harms = sorted(args.harms)

    sens = np.array([[relative_sensitivity(d, m, fap_trial, args.pdet, args.p, args.dt) for d in ducys]
                     for m in harms])
    optimal = sens.min(axis=0)

    # Duty cycle to mark, if any
    mark = args.w / args.p if args.w is not None else args.ducy

    # One hue, light -> dark with increasing number of harmonics
    plt.figure()
    cmap = plt.get_cmap("Blues")
    colors = cmap(np.linspace(0.4, 0.95, len(harms)))

    for m, s, color in zip(harms, sens, colors):
        plt.plot(ducys, s, color=color, lw=1.2, label=f'{m} harmonic' + ('s' if m > 1 else ''))
        plt.annotate(f'{m}', xy=(ducys[-1], s[-1]), xytext=(4, 0), textcoords='offset points',
                     va='center', fontsize=8)
    plt.plot(ducys, optimal, color='k', lw=2.5, label='Optimal summing')

    if mark is not None:
        plt.axvline(mark, ls='--', color='0.4', lw=1)
        print(f"\nRelative sensitivity at duty cycle {mark:.4f}:")
        for m in harms:
            print(f"  {m:3d} harmonic{'s' if m > 1 else ' '}: {relative_sensitivity(mark, m, fap_trial, args.pdet, args.p, args.dt):.3f}")

    plt.xscale('log')
    ticks = [t for t in [0.01, 0.02, 0.05, 0.1, 0.2, 0.5] if args.mind <= t <= args.maxd]
    plt.xticks(ticks, [f'{t:g}' for t in ticks])
    plt.xlim(args.mind, args.maxd)
    plt.xlabel('Pulse Duty Cycle (fractional FWHM)')
    plt.ylabel('Summed Harmonic Sensitivity / Single Bin Sensitivity')
    title = f'FAP = {args.fap:g}' + (f' / {args.ntrials:g} trials' if args.ntrials != 1 else '') + f', P$_{{det}}$ = {args.pdet}'
    if args.p is not None:
        title += f'\nP = {args.p:g} ms, dt = {args.dt:g} ms'
    plt.title(title)
    plt.legend(fontsize=8, frameon=False)
    plt.tight_layout()

    if args.o is not None:
        filename = args.o
    elif args.p is not None:
        filename = f"harmonic_sensitivity_P{args.p:g}ms_dt{args.dt:g}ms.png"
    else:
        filename = "harmonic_sensitivity.png"
    plt.savefig(filename, dpi=300, bbox_inches='tight')
    print(f"\nSaved {filename}")

if __name__ == "__main__":
    main()
# %%
