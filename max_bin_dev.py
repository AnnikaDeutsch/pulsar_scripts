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

def main():
    parser = argparse.ArgumentParser(description="Measure the deviation of the phases of the max 10 values in a candidate profile")

    parser.add_argument("--file",required=True, help="must be in the form candidate_xxxx.json")

    args = parser.parse_args()

    # Get numpy array from Candidate object
    cand_file = args.file
    cand = riptide.load_json(cand_file)
    profile = cand.profile
    print(cand.params)

    # Get stdev of top 10 value phases
    stdev = get_stdev(profile)
    print(stdev)

    # ---- Make a backup ----
    backup_file = cand_file + ".bak"
    shutil.copyfile(cand_file, backup_file)
    print(f"Backup created at {backup_file}")

    # Add new parameter to params dict:
    cand.params["phase_stdev"] = stdev
    
    # Save back to JSON
    riptide.save_json(cand_file, cand, indent=4)

    print(f"Added phase_stdev to params in {cand_file}")
    print(cand.params)


if __name__ == "__main__":
    main()