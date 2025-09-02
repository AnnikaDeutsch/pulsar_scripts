"""
Check the phase deviation of the highest 10 values in a candidate profile. Smaller is better.

Created on Mon Aug 11 2:30 PM 2025

@author: Annika Deutsch
@date: 8/11/25
@title: max_bin_dev.py
@CPU: MacBook Pro Apple M3
@Operating System: Sonoma 14.6.1
@Interpreter and version no.: python 3.12.2
"""

import riptide
import numpy as np
import matplotlib.pyplot as plt
import argparse
import json
import collections.abc
import shutil

def get_stdev(file):
    # 1) Rotate max value to be in the center of the array
    ind_max = np.argmax(file) # Index of max value
    center = len(file) // 2 # Center index 
    rotate = center - ind_max
    profile_centered = np.roll(file, rotate)

    # 2) Normalize bins to go from 0 to 1 -- why?
    norm_phase_bins = np.linspace(0, 1, len(profile_centered))

    # 3) Arrange the array values in descending order, using argsort
    descending_order = np.argsort(profile_centered)[::-1]
    norm_phase_bins_sorted = norm_phase_bins[descending_order]

    # 4) Measure phase standard deviation of top 10 values (first 10 elements of sorted array)
    stdev_phases = np.std(norm_phase_bins_sorted[:10])
    return stdev_phases

def get_chi2(profile):
    mean_profile = np.mean(profile)
    num_phase_bins = len(profile)
    chi2 = ((profile - mean_profile)**2.0).sum() / (num_phase_bins -1)
    return chi2

def get_summed(profile):
    sum_profile = np.sum(profile)
    num_phase_bins = len(profile)
    summed = sum_profile / num_phase_bins
    return summed

def get_maxmed(profile):
    median_profile = np.median(profile)
    max_profile = np.max(profile)
    maxmed = max_profile - median_profile
    return maxmed

def main():
    parser = argparse.ArgumentParser(description="Measure the deviation of the phases of the max 10 values in a candidate profile")

    parser.add_argument("--file",required=True, help="must be in the form candidate_xxxx.json")

    args = parser.parse_args()

    # Get numpy array from Candidate object
    cand_file = args.file
    cand = riptide.load_json(cand_file)
    profile = cand.profile

    # Get stdev of top 10 value phases
    stdev = get_stdev(profile)

    # Get chi^2 of profile
    chi2 = get_chi2(profile)

    # Get summed profile value
    summed = get_summed(profile)

    # Get maxmed value
    maxmed = get_maxmed(profile)

    # ---- Make a backup ----
    backup_file = cand_file + ".bak"
    shutil.copyfile(cand_file, backup_file)
    print(f"Backup created at {backup_file}")

    # Add new parameters to params dict:
    cand.params["phase_stdev"] = stdev
    cand.params["chi2"] = chi2
    cand.params["summed"] = summed
    cand.params["maxmed"] = maxmed
    
    # Save back to JSON
    riptide.save_json(cand_file, cand, indent=4)

    print(cand.params)




if __name__ == "__main__":
    main()