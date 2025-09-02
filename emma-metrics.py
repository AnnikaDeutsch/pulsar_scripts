
import riptide
import matplotlib.pyplot as plt
import numpy as np
#basename = "candidate_"
#suffix = ".json"
class metrics():
    pass
ndarray = []
metrics_list = []
for x in range(0,1325):
    #formatted_number = f"{x:04d}"
    #filename = basename + formatted_number + suffix
    filename = f"candidate_{x:04d}.json"
    print(filename)  
    cand=riptide.load_json(filename)
    profile = cand.profile
    ##cand.plot()
    ##savefile = formatted_number + "_riptide_plot.png"
    ##cand.savefig(savefile)
    mean_profile = np.mean(profile)
    median_profile = np.median(profile)
    max_profile = np.max(profile)
    sum_profile = np.sum(profile)
    num_phase_bins = len(profile)
    var = np.var(profile)
    current = metrics()
    # var includes the signal, but we only want noise variance
    # but, riptlide has set stdev of profiles to 1, so var of background is ~1
    current.chi = ((profile - mean_profile)**2.0).sum() / (num_phase_bins -1)
    current.sum = sum_profile / num_phase_bins
    current.maxmed = max_profile - median_profile
    current.number = x
    metrics_list.append(current)
    cand.params["sum"] = current.sum
    cand.params["chi"] = current.chi
    cand.params["maxmed"] = current.maxmed
    riptide.save_json(filename, cand, indent=4)
    plt.figure()
    plt.plot(profile)
    plt.xlabel("Phase Bin")
    plt.ylabel("Normalized Amplitude")
    plt.title(f"{x:04d}")
    savefile = f"{x:04d}_plotting_profile.png"
    plt.savefig(savefile)
#%% 
