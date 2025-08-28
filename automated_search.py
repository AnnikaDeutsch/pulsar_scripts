"""
Final search pipeline for GC archival data. Modify by cluster and observation as needed.

Created on Tue Aug 26 2025

@author: Annika Deutsch
@date: 8/26/2025
@title: automated_search.py
@CPU: MacBook Pro Apple M3
@Operating System: Sonoma 14.6.1
@Interpreter and version no.: python 3.12.2
"""

#!/usr/bin/python
from os import system, chdir, makedirs, getcwd
from sys import stdout
from glob import glob
import time
from datetime import datetime
import sys
import os
import subprocess

class Tee:
    def __init__(self, *streams):
        self.streams = streams

    def write(self, data):
        for s in self.streams:
            s.write(data)
            s.flush()

    def flush(self):
        for s in self.streams:
            s.flush()

start_time = time.time()
print(f"Script started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

# Each time this script is run, create a new directory and store all outputs in it
timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
base_dir = os.getcwd() # the location of this script
output_dir = os.path.join(base_dir, f"run_{timestamp}")
os.makedirs(output_dir, exist_ok=True)
os.chdir(output_dir) # work from inside this directory

log_path = os.path.join(output_dir, "log.txt")
log_file = open(log_path, "w")

# Redirect stdout and stderr to both console and file
sys.stdout = Tee(sys.__stdout__, log_file)
sys.stderr = Tee(sys.__stderr__, log_file)

def myexecute(cmd):
    print(f"\nRunning: '{cmd}'\n")
    process = subprocess.Popen(
            cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    for line in process.stdout:
        print(line, end='') # make sure everything printed to the terminal goes thru Tee and gets saved in log file
        sys.stdout.flush()
    process.wait()

def main():
    # Define params
    raw_data_file = os.path.join(base_dir, "/path/to/your/datafile.fil")  # Replace with your actual data file path
    time_int = 0.1 # seconds -- adjust as needed
    rfi_out = "clean"  # Replace with actual RFI output name
    birds_file = os.path.join(base_dir, "birdsfile.birds")  # Replace with your actual birds file path
    dedisp_file = os.path.join(base_dir,"dedisp.py")  # Replace with your actual dedispersion script name
    riptide_config_skip_dered = os.path.join(base_dir,"search.yml")  # Replace with your actual config file path

    # Deal with RFI and dedisperse
    myexecute(f'rfifind -noscales -nooffsets -time {time_int} -o {rfi_out} {raw_data_file}')
    myexecute(f'prepdata -mask {rfi_out}.mask -zerodm -nobary -o topo_DM0.00 -dm 0.0 {raw_data_file}')
    myexecute('realfft topo_DM0.dat')
    input(f"Script paused. Inspect the topo fft file and make the birds file. Press Enter once the birds file is ready. Make sure it is named {birds_file} and is in the current directory: {getcwd()}")
    myexecute(f'simple_zapbirds.py {birds_file} topo_DM0.00.fft')
    makedirs('dedispersed_ts/', exist_ok=True) # make a new directory to store the dedispersed files in
    myexecute(f'DDplan.py -c 33.7 -r 0.39 -w {raw_data_file}')
    input(f"Script paused. Edit the dedispersion plan file {dedisp_file} as needed (change input and output names, add noscales/nooffsets, turn off subbanding), then press Enter to continue.")
    myexecute(f'python {dedisp_file}') # dedisperse the raw data file
    myexecute('mv run_DM*.* dedispersed_ts') # move the dedispersed time series and associated info files to their directory
    chdir('dedispersed_ts') # change to the dedispersed directory
    myexecute('realfft run_DM*.dat')
    myexecute(f'simple_zapbirds.py {birds_file} run_DM*.fft')

    # Remove red noise 
    myexecute('ls run_DM*.fft | xargs -n 1 rednoise')
    makedirs('cleaned_ts', exist_ok=True) # make a new directory to store the cleaned files in
    myexecute('mv run_DM*_red.inf cleaned_ts')
    myexecute('realfft -inv -outdir cleaned_ts run_DM*_red.fft')

    # Run riptide
    makedirs('candidates_NGC6752_828', exist_ok=True) # make a new directory to store the candidates in
    myexecute(f'rffa -c {riptide_config_skip_dered} -o candidates_NGC6752_828 -f log_NGC6752_828 cleaned_ts/*.inf')

# Execute the search! (and ensure it only executes when called, not imported)
if __name__ == "__main__":
    main()

end_time = time.time()
print(f"Script ended at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print(f"Total runtime: {end_time - start_time:.2f} seconds")

log_file.close()