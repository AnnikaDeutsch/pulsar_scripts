import numpy as np
from presto import presto

basename = "test"
my_ts = np.fromfile(f"{basename}.dat", dtype=np.float32)
N = 1000000
dt = 0.001

# Spectral index of the rednoise
spect = -2.5


"""
inf = Data file name without suffix          =  %s
 Telescope used                         =  None (Artificial Data Set)
 Number of bins in the time series      =  %d
 Width of each time series bin (sec)    =  %.12g
 Any breaks in the data? (1 yes, 0 no)  =  0
 Data analyzed by                       =  Unknown
 Any additional notes:
       Pure gaussian noise plus rednoise with spectral index = %.5g
       % (basename, N, dt, spect)
outf = open("%s.inf"%basename, "w")
outf.write(inf)
outf.close()
"""

# The bin where the rednoise function will equal 1
# This is effectively a rednoise amplitude
crossbin = 10000.0
xs = np.arange(N/2, dtype=np.float32) / crossbin

fft = presto.rfft(my_ts)
# The +1 is necessary so that the high freq amplitudes aren't
# suppressed to zero by the rednoise powerlaw
fft[1:] *= np.sqrt(xs[1:]**spect+1.0)
fft.tofile(f"{basename}_rednoise.fft")

my_ts = presto.rfft(fft, 1)
my_ts.tofile(f"{basename}_rednoise.dat")
