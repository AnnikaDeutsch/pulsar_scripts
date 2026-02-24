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
from pathlib import Path
import argparse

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
    parser = argparse.ArgumentParser(description="Search PSRFITS data with and without 0-DM dedispersion, using riptide.")
    parser.add_argument("raw_data", help="Path to the raw PSRFITS data file.")
    parser.add_argument("--rfifind_time", "-rt", type=float, default=0.1, help="Time interval (in seconds) for rfifind. Default is 0.1s.")
    parser.add_argument("--birdsfile", "-bf", type=str, help="Path to the birds file to use for both searches. If not provided, the script will prompt you to create separate birds files for each search.")
    parser.add_argument("--dm_coherent", "-dmc", float, default=33.7, help="DM of coherent dedispersion.")
    args = parser.parse_args()


    # Define dictionary of searches (with and without 0-DMing)
    searches = {
        "with_0DM": {"include": True, "birds_file": os.path.join(base_dir, "birdsfile_with0DM.birds"), "dedisp_file": "dedisp_with0DM.py", "dedisp_dir": 'dedispersed_ts_with0DM/'},
        "skip_0DM": {"include": False, "birds_file": os.path.join(base_dir, "birdsfile_skip0DM.birds"), "dedisp_file": "dedisp_skip0DM.py", "dedisp_dir": 'dedispersed_ts_skip0DM/'},
    }
    # Define params -- not 0-DM dependent
    raw_data_file = os.path.join(base_dir, args.raw_data)
    time_int = args.rfifind_time 
    rfi_out = "clean"  # Replace with actual RFI output name
    riptide_config_skip_dered = os.path.join(base_dir,"search.yml")  
    max_bin_dev_script = os.path.join(base_dir, "max_bin_dev.py")  

    # Run rfifind for both searches (same for both)
    myexecute(f'rfifind -noscales -nooffsets -time {time_int} -o {rfi_out} {raw_data_file}')

    # Define params -- 0-DM dependent
    for search_name, params in searches.items():
        zeroDM = params["include"]
        dedisp_file = params["dedisp_file"]
        dedisp_dir = params["dedisp_dir"]

        provided_birds_file = False
        if args.birdsfile:
            birds_file = args.birdsfile
            provided_birds_file = True
        else:
            birds_file = params["birds_file"]

        print(f"\nStarting search: {search_name} (with_0DM={zeroDM})\n")
        if zeroDM:
            print("Including 0-DM dedispersion step.")
            # ----- Deal with RFI and dedisperse -------
            myexecute(f'prepdata -mask {rfi_out}_rfifind.mask -zerodm -nobary -o topo_DM0 -dm 0.0 {raw_data_file}')
            myexecute('realfft topo_DM0.dat')
            if provided_birds_file:
                myexecute(f'simple_zapbirds.py {birds_file} topo_DM0.fft')
            else:
                input(f"Script paused. Inspect the topo fft file and make the birds file. Press Enter once the birds file is ready. Make sure it is named {birds_file} and is in the current directory: {getcwd()}")
                # check that the birds file has been created and is named/placed correctly
                try:
                    keyword = 'with0DM'
                    matches = []
                    for filename in os.listdir(base_dir):
                        if keyword in filename:
                            matches.append(filename)
                    if matches[0] != birds_file:
                        input(f"Warning: birds file, {matches[0]}, named incorrectly, please fix and then press Enter to continue.")
                    myexecute(f'simple_zapbirds.py {birds_file} topo_DM0.fft')
                except FileNotFoundError:
                    input(f"Error: {birds_file} not found or something otherwise went wrong. Please create or modify it and then press Enter to continue.")
                    myexecute(f'simple_zapbirds.py {birds_file} topo_DM0.fft')
            makedirs(dedisp_dir, exist_ok=True) # make a new directory to store the dedispersed files in
            myexecute(f'DDplan.py -c {args.dm_coherent} -r 0.39 -t 0.00007656 -s 128 -n 128 -f 1283.58 -b 642 -d 60 -w temp')
            input('Reduncdancy input. Press Enter to Skip')
            input(f"Script paused. Edit the dedispersion plan file as needed (change base (run) and raw (full file path) names, add noscales/nooffsets, turn off subbanding, add -zerodm flag, check name is {dedisp_file}, should currently be *temp*), then press Enter to continue.")
            # check that the dedisp file has the correct name/inputs
            try:
                with open(dedisp_file, 'r') as f:
                    for line in f:
                        if line.strip().startswith('rawfiles'):
                            rawfiles = line.split('=')[1].strip().strip("'\"")
                    if '../' not in rawfiles:
                        input(f"Warning: raw data file, {rawfiles}, incorrect, please fix and then press Enter to continue.")
                myexecute(f'python {dedisp_file}') # dedisperse the raw data file
            except FileNotFoundError:
                input(f"Error: {dedisp_file} not found or something otherwise went wrong. Please create or modify it and then press Enter to continue.")
                with open(dedisp_file, 'r') as f:
                    for line in f:
                        if line.strip().startswith('rawfiles'):
                            rawfiles = line.split('=')[1].strip().strip("'\"")
                    if '../' not in rawfiles:
                        input(f"Warning: raw data file, {rawfiles}, incorrect, please fix and then press Enter to continue.")                             
                myexecute(f'python {dedisp_file}') # dedisperse the raw data file
            except Exception as e:
                input(f"An error occurred: {e}. Please fix it and then press Enter to continue.")
                myexecute(f'python {dedisp_file}') # dedisperse the raw data file
            myexecute(f'mv run_DM*.* {dedisp_dir}') # move the dedispersed time series and associated info files to their directory
            chdir(dedisp_dir) # change to the dedispersed directory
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

            # Sort candidates by our 4 metrics
            chdir('candidates_NGC6752_828')
            myexecute('ls candidate_????.json | xargs -n 1 -I {} python '+max_bin_dev_script+' --file {}') # add each of the metrics as a param to each candidate json
            makedirs('backup_jsons', exist_ok=True)
            myexecute('mv candidate_????.json.bak backup_jsons')

            # Print the top 100 candidates by each metric to a text file
            myexecute('grep phase_stdev *.json | sort -k3,3n | head -100 > top_phasestdev.txt')
            myexecute('grep chi2 *.json | sort -k3,3n | tail -100 > top_chi2.txt')
            myexecute('grep summed *.json | sort -k3,3n | tail -100 > top_summed.txt')
            myexecute('grep maxmed *.json | sort -k3,3n | tail -100 > top_maxmed.txt')

            # Check for any candidates that appear in all 4 top 100 lists
            myexecute("cat top_*.txt | awk '{print $1}' | sort | uniq -c | awk '$1 == 4 {print $2}' > cands.txt")
            out = subprocess.check_output("wc -l < cands.txt", shell=True, text=True)
            len = int(out.strip())
            if len <= 100:
                myexecute("cat top_*.txt | awk '{print $1}' | sort | uniq -c | awk '$1 == 3 {print $2}' >> cands.txt")
                out_new = subprocess.check_output("wc -l < cands.txt", shell=True, text=True)
                len_new = int(out_new.strip())
                if len_new <= 100:
                    myexecute("cat top_*.txt | awk '{print $1}' | sort | uniq -c | awk '$1 == 2 {print $2}' >> cands.txt")
            out_final = subprocess.check_output("wc -l < cands.txt", shell=True, text=True)
            len_final = int(out_final.strip())
            print(f"The final candidates list has {len_final} candidates.")
        else:
            print("Skipping 0-DM dedispersion step.")
            # Make sure back in the correct directory
            chdir(output_dir)
            # Deal with RFI and dedisperse
            myexecute(f'prepdata -mask {rfi_out}_rfifind.mask -nobary -o topo_DM0 -dm 0.0 {raw_data_file}')
            myexecute('realfft topo_DM0.dat')
            input(f"Script paused. Inspect the topo fft file and make the birds file. Press Enter once the birds file is ready. Make sure it is named {birds_file} and is in the current directory: {getcwd()}")
            # Check that the birds file has been created and is named/placed correctly
            try:
                keyword = 'skip0DM'
                matches = []
                for filename in os.listdir(base_dir):
                    if keyword in filename:
                        matches.append(filename)
                if matches[0] != birds_file:
                    input(f"Warning: birds file, {matches[0]}, named incorrectly, please fix and then press Enter to continue.")
                myexecute(f'simple_zapbirds.py {birds_file} topo_DM0.fft')
            except FileNotFoundError:
                input(f"Error: {birds_file} not found or something otherwise went wrong. Please create or modify it and then press Enter to continue.")
                myexecute(f'simple_zapbirds.py {birds_file} topo_DM0.fft')
            makedirs(dedisp_dir, exist_ok=True) # make a new directory to store the dedispersed files in
            myexecute(f'DDplan.py -c 33.7 -r 0.39 -t 0.00007656 -s 128 -n 128 -f 1283.58 -b 642 -d 60 -w temp')
            input('Redundancy input. Press Enter to skip.')
            input(f"Script paused. Edit the dedispersion plan file as needed (change input and output names, add noscales/nooffsets, turn off subbanding, check for correct name {dedisp_file}, currently called *temp*), then press Enter to continue.")
            # Check that the dedisp file has the correct name/inputs
            try:
                with open(dedisp_file, 'r') as f:
                    for line in f:
                        if line.strip().startswith('rawfiles'):
                            rawfiles = line.split('=')[1].strip().strip("'\"")
                    if '../' not in rawfiles:
                        input(f"Warning: raw data file, {rawfiles}, incorrect, please fix and then press Enter to continue.")
                myexecute(f'python {dedisp_file}') # dedisperse the raw data file
            except FileNotFoundError:
                input(f"Error: {dedisp_file} not found or something otherwise went wrong. Please create or modify it and then press Enter to continue.")
                with open(dedisp_file, 'r') as f:
                    for line in f:
                        if line.strip().startswith('rawfiles'):
                            rawfiles = line.split('=')[1].strip().strip("'\"")
                    if '../' not in rawfiles:
                        input(f"Warning: raw data file, {rawfiles}, incorrect, please fix and then press Enter to continue.")                             
                myexecute(f'python {dedisp_file}') # dedisperse the raw data file
            except Exception as e:
                input(f"An error occurred: {e}. Please fix it and then press Enter to continue.")
                myexecute(f'python {dedisp_file}') # dedisperse the raw data file
            myexecute(f'python {dedisp_file}') # dedisperse the raw data file
            myexecute(f'mv run_DM*.* {dedisp_dir}') # move the dedispersed time series and associated info files to their directory
            chdir(dedisp_dir) # change to the dedispersed directory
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

            # Sort candidates by our 4 metrics
            chdir('candidates_NGC6752_828')
            myexecute('ls candidate_????.json | xargs -n 1 -I {} python '+max_bin_dev_script+' --file {}') # add each of the metrics as a param to each candidate json
            makedirs('backup_jsons', exist_ok=True)
            myexecute('mv candidate_????.json.bak backup_jsons')

            # Print the top 100 candidates by each metric to a text file
            myexecute('grep phase_stdev *.json | sort -k3,3n | head -100 > top_phasestdev.txt')
            myexecute('grep chi2 *.json | sort -k3,3n | tail -100 > top_chi2.txt')
            myexecute('grep summed *.json | sort -k3,3n | tail -100 > top_summed.txt')
            myexecute('grep maxmed *.json | sort -k3,3n | tail -100 > top_maxmed.txt')

            # Check for any candidates that appear in all 4 top 100 lists
            myexecute("cat top_*.txt | awk '{print $1}' | sort | uniq -c | awk '$1 == 4 {print $2}' > cands.txt")
            out = subprocess.check_output("wc -l < cands.txt", shell=True, text=True)
            len = int(out.strip())
            if len <= 100:
                myexecute("cat top_*.txt | awk '{print $1}' | sort | uniq -c | awk '$1 == 3 {print $2}' >> cands.txt")
                out_new = subprocess.check_output("wc -l < cands.txt", shell=True, text=True)
                len_new = int(out_new.strip())
                if len_new <= 100:
                    myexecute("cat top_*.txt | awk '{print $1}' | sort | uniq -c | awk '$1 == 2 {print $2}' >> cands.txt")
            out_final = subprocess.check_output("wc -l < cands.txt", shell=True, text=True)
            len_final = int(out_final.strip())
            print(f"The final candidates list has {len_final} candidates.")
        
        # Make sure we go back to the main output directory before starting the next search
        os.chdir(output_dir)

# Execute the search! (and ensure it only executes when called, not imported)
if __name__ == "__main__":
    main()

end_time = time.time()
print(f"Script ended at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print(f"Total runtime: {end_time - start_time:.2f} seconds")

log_file.close()
