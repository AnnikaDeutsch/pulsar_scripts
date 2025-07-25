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

    # Define the dictionary with the runs to perform
    runs = {
        "run1": {"clean1": False, "clean2": False, "presto_red": False, "scipy_red": False, "riptide_red": True},
        "run2": {"clean1": True, "clean2": False, "presto_red": False, "scipy_red": False, "riptide_red": True},
        "run3": {"clean1": False, "clean2": True, "presto_red": False, "scipy_red": False, "riptide_red": True},
        "run4": {"clean1": True, "clean2": False, "presto_red": True, "scipy_red": False, "riptide_red": False},
        "run5": {"clean1": False, "clean2": True, "presto_red": True, "scipy_red": False, "riptide_red": False},
        "run6": {"clean1": True, "clean2": False, "presto_red": False, "scipy_red": True, "riptide_red": False},
        "run7": {"clean1": False, "clean2": True, "presto_red": False, "scipy_red": True, "riptide_red": False}
            }

    # Get the raw data files -- from the base directory! not the working directory!
    raw_data_file = os.path.join(base_dir, 'guppi_58611_Terzan1_0008_subs_0001.fits')

    # Get the birds file
    birds_file = os.path.join(base_dir, 'birds_file.birds')

    # Get the zaplist
    zaplist = os.path.join(base_dir, 'birds_file.zaplist')

    # Get smooth_glitches.py
    smooth_glitches = os.path.join(base_dir, 'smooth_glitches.py')

    # Get medfilt_deredden.py
    medfilt_deredden = os.path.join(base_dir, 'medfilt_deredden.py')

    # Get the dedispersion file
    dedisp_file = os.path.join(base_dir, 'dedisp_nsno.py')
    dedisp_zerodm_file = os.path.join(base_dir, 'dedisp_zerodm_nsno.py')

    # Get the name of the inf file associated with the birds file
    birds_inf_file1 = os.path.join(base_dir, 'birds_file1.inf')
    birds_inf_file2 = os.path.join(base_dir, 'birds_file2.inf')

    # clean1: Perform zapping and save files in parent directory of this run of the script
    myexecute('rfifind -time 2.0 -o clean1 '+raw_data_file)
    myexecute('prepdata -nobary -o clean1_topo_DM0.00 -dm 0.0 -mask clean1_rfifind.mask '+raw_data_file)
    myexecute('realfft clean1_topo_DM0.00.dat')
    myexecute(f'cp clean1_rfifind.inf {birds_inf_file1}')
    myexecute('zapbirds -zap -zapfile '+zaplist+' clean1_topo_DM0.00.fft')
    # Perform dedispersion and save dedispersed timeseries in a directory
    myexecute(f'cp {raw_data_file} .')
    makedirs('dedispersed_ts/', exist_ok=True) # make a new directory to store the dedispersed files in
    myexecute('python '+dedisp_file) # dedisperse the raw data file
    myexecute('mv run_DM*.* dedispersed_ts') # move the dedispersed time series and associated info files to their directory
    print(os.getcwd()) # Debug statement to make sure we are still in the base directory
    myexecute('ls') # Debug statement to make sure all the dedispersed files actually got moved 

    # clean2: Perform zapping with zero-DMing 
    myexecute('cp clean1_rfifind.mask clean2_rfifind.mask') # use the rfifind mask already generated for zero-DMing
    myexecute('cp clean1_rfifind.stats clean2_rfifind.stats') # use the stats already generated 
    myexecute('prepdata -mask clean2_rfifind.mask -zerodm -nobary -o clean2_topo_DM0.00 -dm 0.0 -mask clean2_rfifind.mask '+raw_data_file)
    myexecute('realfft clean2_topo_DM0.00.dat')
    myexecute(f'cp clean1_rfifind.inf {birds_inf_file2}')
    myexecute('zapbirds -zap -zapfile '+zaplist+' clean2_topo_DM0.00.fft')
    # Perform dedispersion and save dedispersed timeseries in a directory
    makedirs('dedispersed_zerodm_ts/', exist_ok=True) # make a new directory to store the dedispersed files in
    myexecute('python '+dedisp_zerodm_file) # dedisperse the raw data file
    myexecute('mv run_DM*.* dedispersed_zerodm_ts') # move the dedispersed time series and associated info files to their directory
    print(os.getcwd()) # Debug statement to make sure we are still in the base directory
    myexecute('ls') # Debug statement to make sure all the dedispersed files actually got moved 

    # Loop through the runs and perform them each
    for run, conditions in runs.items():
        # Unpack conditions into variables
        clean1, clean2, presto_red, scipy_red, riptide_red = conditions["clean1"], conditions["clean2"], conditions["presto_red"], conditions["scipy_red"], conditions["riptide_red"]

        # Get the correct config file
        if riptide_red:
            riptide_config_file = os.path.join(base_dir, 'config_file.yml')
        else:
            riptide_config_file = os.path.join(base_dir, 'skip_detrend_config_file.yml')

        # Get the name of the run
        run_name = run

        # Make a new directory for the run
        makedirs(run_name, exist_ok=True)

        # Copy the correct dedispersed time series to the run directory, based on clean1 vs clean2
        if clean2:
            myexecute('cp dedispersed_zerodm_ts/* '+run_name+'/')
        else:
            myexecute('cp dedispersed_ts/* '+run_name+'/')

        # Change to the directory for that run
        chdir(run_name)

        # Process the data, based on the conditions
        if clean1 or clean2:
            if clean1: 
                print(f"{run_name}: Performing zapping...") # debug statement
                # I believe I don't need to do this step, since it is already able to zap just fine, which is the only point of the birds
                #get_birds = os.path.join(base_dir, 'birds_file1.inf')
                #myexecute(f'cp {get_birds} birds_file.inf')
                myexecute('realfft run_DM*.dat')
                myexecute(f'simple_zapbirds.py {birds_file} run_DM*.fft')
                # Perform glitch preprocessing, with manual inspection (after dedispersion)
                myexecute(f'realfft -inv run_DM*.fft')
                myexecute('ls run_DM*.dat | xargs -n 1 -I{} python '+smooth_glitches+' --sigma_thresh 6.0 --file {}')
                myexecute(f'realfft run_DM*.dat')
                myexecute('ls -lh run_DM*.fft') # check whether file timestamps or sizes changed
                print("Check: simple_zapbirds.py completed") # debug statement       
            if clean2: 
                print(f"{run_name}: Performing zapping...") # debug statement
                #myexecute('cp birds_file2.inf birds_file.inf')
                myexecute('realfft run_DM*.dat')
                myexecute(f'simple_zapbirds.py {birds_file} run_DM*.fft')
                myexecute('ls -lh run_DM*.fft') # check whether file timestamps or sizes changed
                print("Check: simple_zapbirds.py completed") # debug statement
            if presto_red or scipy_red or riptide_red:
                if presto_red: # just presto, no riptide detrend
                    myexecute('ls run_DM*.fft | xargs -n 1 rednoise')
                    myexecute('mkdir cleaned_ts')
                    myexecute('mv run_DM*_red.inf cleaned_ts')
                    myexecute('realfft -inv -outdir cleaned_ts run_DM*_red.fft')
                elif scipy_red: # just medfilt, no riptide detrend
                    myexecute('realfft -inv run_DM*.fft')
                    myexecute('ls run_DM*.dat | xargs -n 1 -I{} python '+medfilt_deredden+'  --file {}')
                    myexecute('mkdir cleaned_ts')
                    myexecute('mv run_DM*_dered.inf cleaned_ts')
                    myexecute('mv run_DM*_dered.dat cleaned_ts')
                else: # only riptide detrend
                    myexecute('mkdir cleaned_ts')
                    myexecute('mv run_DM*.inf cleaned_ts')
                    myexecute('realfft -inv -outdir cleaned_ts run_DM*.fft')
                myexecute(f'rffa -c {riptide_config_file} cleaned_ts/*.inf') # since the correct yaml file was set earlier
        else:
            print(f"{run_name}: Skipping zapping.")
            myexecute(f'rffa -c {riptide_config_file} run*.inf')

        # Once everything is done, move back up to the base directory to be prepared for the next run
        chdir("..")
        print(f"Back to parent directory: {getcwd()}\n")

# Execute the automated runs! (and ensure it only executes when called, not imported)
if __name__ == "__main__":
    main()

end_time = time.time()
print(f"Script ended at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print(f"Total runtime: {end_time - start_time:.2f} seconds")

log_file.close()
