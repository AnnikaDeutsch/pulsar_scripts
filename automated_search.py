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

def myexecute(cmd, run=True):
    print(f"\nRunning: '{cmd}'\n")
    if not run:
        return 0  # pretend success
    process = subprocess.Popen(
            cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    for line in process.stdout:
        print(line, end='') # make sure everything printed to the terminal goes thru Tee and gets saved in log file
        sys.stdout.flush()
    rc = process.wait()
    if rc != 0:
        raise RuntimeError(f"Command failed with exit code {rc}: {cmd}")
    return rc

def main():
    parser = argparse.ArgumentParser(description="Search PSRFITS data with and without 0-DM dedispersion, using riptide.")
    parser.add_argument("raw_data", help="Path to the raw PSRFITS data file.")
    parser.add_argument("--rfifind_time", "-t", type=float, default=0.1, help="Time interval (in seconds) for rfifind. Default is 0.1s.")
    parser.add_argument("--birdsfile", "-b", required=True, type=str, help="Path to the birds file to use for both searches. If not provided, the script will prompt you to create separate birds files for each search.")
    parser.add_argument("--dm_coherent", "-c", type=float, default=33.7, help="DM of coherent dedispersion.")
    parser.add_argument("--dry_run", action="store_true", help="Print commands without executing them.")
    parser.add_argument("--exclude_skip_0dm", action="store_true", help="Exclude the skip_0DM search arm and only run the with_0DM arm. Set this if dm_curve.py shows negligible power at DM=0.")
    args = parser.parse_args()


    # Define dictionary of searches (with and without 0-DMing)
    searches = {
        "with_0DM": {"include": True, "enabled": True, "dedisp_file": "dedisp_with0DM.py", "dedisp_dir": 'dedispersed_ts_with0DM/'},
        "skip_0DM": {"include": False, "enabled": not args.exclude_skip_0dm, "dedisp_file": "dedisp_skip0DM.py", "dedisp_dir": 'dedispersed_ts_skip0DM/'},
    }
    # Define params -- not 0-DM dependent
    raw_data_file = os.path.join(base_dir, args.raw_data)
    time_int = args.rfifind_time 
    rfi_out = "clean"  # Replace with actual RFI output name
    riptide_config_skip_dered = os.path.join(base_dir,"search.yml")  
    max_bin_dev_script = os.path.join(base_dir, "max_bin_dev.py") 
    my_DDplan = os.path.join(base_dir, "my_DDplan.py")

    # Run rfifind for both searches (same for both)
    myexecute(f'rfifind -noscales -nooffsets -time {time_int} -o {rfi_out} {raw_data_file}', run=not args.dry_run)

    # Define params -- 0-DM dependent
    for search_name, params in searches.items():
        if not params["enabled"]:
            print(f"\nSkipping search: {search_name} (excluded via --exclude_skip_0dm)\n")
            continue
        zeroDM = params["include"]
        dedisp_file = params["dedisp_file"]
        dedisp_dir = params["dedisp_dir"]
        birds_file = os.path.join(base_dir, args.birdsfile)

        print(f"\nStarting search: {search_name} (with_0DM={zeroDM})\n")
        if zeroDM:
            print("Including 0-DM dedispersion step.")
            # ----- Deal with RFI and dedisperse -------
            myexecute(f'prepdata -mask {rfi_out}_rfifind.mask -zerodm -nobary -o topo_DM0 -dm 0.0 {raw_data_file}', run=not args.dry_run)
            myexecute('realfft topo_DM0.dat', run=not args.dry_run)
            myexecute(f'simple_zapbirds.py {birds_file} topo_DM0.fft', run=not args.dry_run)
            makedirs(dedisp_dir, exist_ok=True) # make a new directory to store the dedispersed files in
            myexecute(f'python {my_DDplan} -c {args.dm_coherent} -z -w -W {dedisp_file} -R {raw_data_file}', run=not args.dry_run)
            myexecute(f'python {dedisp_file}', run=not args.dry_run) # dedisperse the raw data file
            myexecute(f'mv run_DM*.* {dedisp_dir}', run=not args.dry_run) # move the dedispersed time series and associated info files to their directory
            chdir(dedisp_dir) # change to the dedispersed directory
            myexecute('realfft run_DM*.dat', run=not args.dry_run)
            myexecute(f'simple_zapbirds.py {birds_file} run_DM*.fft', run=not args.dry_run)

            # Remove red noise
            myexecute('ls run_DM*.fft | xargs -n 1 rednoise', run=not args.dry_run)
            makedirs('cleaned_ts', exist_ok=True) # make a new directory to store the cleaned files in
            myexecute('mv run_DM*_red.inf cleaned_ts', run=not args.dry_run)
            myexecute('realfft -inv -outdir cleaned_ts run_DM*_red.fft', run=not args.dry_run)

            # Run riptide
            makedirs('candidates_NGC6752_828', exist_ok=True) # make a new directory to store the candidates in
            myexecute(f'rffa -c {riptide_config_skip_dered} -o candidates_NGC6752_828 -f log_NGC6752_828 cleaned_ts/*.inf', run=not args.dry_run)

            # Sort candidates by our 4 metrics
            chdir('candidates_NGC6752_828')
            myexecute('ls candidate_????.json | xargs -n 1 -I {} python '+max_bin_dev_script+' --file {}', run=not args.dry_run) # add each of the metrics as a param to each candidate json
            makedirs('backup_jsons', exist_ok=True)
            myexecute('mv candidate_????.json.bak backup_jsons', run=not args.dry_run)

            # Print the top 100 candidates by each metric to a text file
            myexecute('grep phase_stdev *.json | sort -k3,3n | head -100 > top_phasestdev.txt', run=not args.dry_run)
            myexecute('grep chi2 *.json | sort -k3,3n | tail -100 > top_chi2.txt', run=not args.dry_run)
            myexecute('grep summed *.json | sort -k3,3n | tail -100 > top_summed.txt', run=not args.dry_run)
            myexecute('grep maxmed *.json | sort -k3,3n | tail -100 > top_maxmed.txt', run=not args.dry_run)

            # Check for any candidates that appear in all 4 top 100 lists
            myexecute("cat top_*.txt | awk '{print $1}' | sort | uniq -c | awk '$1 == 4 {print $2}' > cands.txt", run=not args.dry_run)
            if args.dry_run:
                print("\nRunning: 'wc -l < cands.txt'")
                print("[dry-run] Command not executed.\n")
                out = "0\n"  # pretend zero lines
            else:
                out = subprocess.check_output("wc -l < cands.txt", shell=True, text=True)
            len = int(out.strip())
            if len <= 100:
                myexecute("cat top_*.txt | awk '{print $1}' | sort | uniq -c | awk '$1 == 3 {print $2}' >> cands.txt", run=not args.dry_run)
                if args.dry_run:
                    print("\nRunning: 'wc -l < cands.txt'")
                    print("[dry-run] Command not executed.\n")
                    out_new = "0\n"  # pretend zero lines
                else:
                    out_new = subprocess.check_output("wc -l < cands.txt", shell=True, text=True)
                len_new = int(out_new.strip())
                if len_new <= 100:
                    myexecute("cat top_*.txt | awk '{print $1}' | sort | uniq -c | awk '$1 == 2 {print $2}' >> cands.txt", run=not args.dry_run)
            if args.dry_run:
                print("\nRunning: 'wc -l < cands.txt'")
                print("[dry-run] Command not executed.\n")
                out_final = "0\n"  # pretend zero lines
            else:
                out_final = subprocess.check_output("wc -l < cands.txt", shell=True, text=True)
            len_final = int(out_final.strip())
            print(f"The final candidates list has {len_final} candidates.")
        else:
            print("Skipping 0-DM dedispersion step.")
            # Make sure back in the correct directory
            chdir(output_dir)
            # Deal with RFI and dedisperse
            myexecute(f'prepdata -mask {rfi_out}_rfifind.mask -nobary -o topo_DM0 -dm 0.0 {raw_data_file}', run=not args.dry_run)
            myexecute('realfft topo_DM0.dat', run=not args.dry_run)

            myexecute(f'simple_zapbirds.py {birds_file} topo_DM0.fft', run=not args.dry_run)

            makedirs(dedisp_dir, exist_ok=True) # make a new directory to store the dedispersed files in
            myexecute(f'python {my_DDplan} -c {args.dm_coherent} -w -W {dedisp_file} -R {raw_data_file}', run=not args.dry_run)
            myexecute(f'python {dedisp_file}', run=not args.dry_run) # dedisperse the raw data file
            myexecute(f'mv run_DM*.* {dedisp_dir}', run=not args.dry_run) # move the dedispersed time series and associated info files to their directory
            chdir(dedisp_dir) # change to the dedispersed directory
            myexecute('realfft run_DM*.dat', run=not args.dry_run)
            myexecute(f'simple_zapbirds.py {birds_file} run_DM*.fft', run=not args.dry_run)

            # Remove red noise 
            myexecute('ls run_DM*.fft | xargs -n 1 rednoise', run=not args.dry_run)
            makedirs('cleaned_ts', exist_ok=True) # make a new directory to store the cleaned files in
            myexecute('mv run_DM*_red.inf cleaned_ts', run=not args.dry_run)
            myexecute('realfft -inv -outdir cleaned_ts run_DM*_red.fft', run=not args.dry_run)

            # Run riptide
            makedirs('candidates_NGC6752_828', exist_ok=True) # make a new directory to store the candidates in
            myexecute(f'rffa -c {riptide_config_skip_dered} -o candidates_NGC6752_828 -f log_NGC6752_828 cleaned_ts/*.inf', run=not args.dry_run)

            # Sort candidates by our 4 metrics
            chdir('candidates_NGC6752_828')
            myexecute('ls candidate_????.json | xargs -n 1 -I {} python '+max_bin_dev_script+' --file {}', run=not args.dry_run) # add each of the metrics as a param to each candidate json
            makedirs('backup_jsons', exist_ok=True)
            myexecute('mv candidate_????.json.bak backup_jsons', run=not args.dry_run)

            # Print the top 100 candidates by each metric to a text file
            myexecute('grep phase_stdev *.json | sort -k3,3n | head -100 > top_phasestdev.txt', run=not args.dry_run)
            myexecute('grep chi2 *.json | sort -k3,3n | tail -100 > top_chi2.txt', run=not args.dry_run)
            myexecute('grep summed *.json | sort -k3,3n | tail -100 > top_summed.txt', run=not args.dry_run)
            myexecute('grep maxmed *.json | sort -k3,3n | tail -100 > top_maxmed.txt', run=not args.dry_run)

            # Check for any candidates that appear in all 4 top 100 lists
            myexecute("cat top_*.txt | awk '{print $1}' | sort | uniq -c | awk '$1 == 4 {print $2}' > cands.txt", run=not args.dry_run)

            if args.dry_run:
                print("\nRunning: 'wc -l < cands.txt'")
                print("[dry-run] Command not executed.\n")
                out = "0\n"  # pretend zero lines
            else:
                out = subprocess.check_output("wc -l < cands.txt", shell=True, text=True)
            len = int(out.strip())
            if len <= 100:
                myexecute("cat top_*.txt | awk '{print $1}' | sort | uniq -c | awk '$1 == 3 {print $2}' >> cands.txt", run=not args.dry_run)

                if args.dry_run:
                    print("\nRunning: 'wc -l < cands.txt'")
                    print("[dry-run] Command not executed.\n")
                    out_new = "0\n"  # pretend zero lines
                else:
                    out_new = subprocess.check_output("wc -l < cands.txt", shell=True, text=True)
                len_new = int(out_new.strip())
                if len_new <= 100:
                    myexecute("cat top_*.txt | awk '{print $1}' | sort | uniq -c | awk '$1 == 2 {print $2}' >> cands.txt", run=not args.dry_run)
            if args.dry_run:
                print("\nRunning: 'wc -l < cands.txt'")
                print("[dry-run] Command not executed.\n")
                out_final = "0\n"  # pretend zero lines
            else:
                out_final = subprocess.check_output("wc -l < cands.txt", shell=True, text=True)
            len_final = int(out_final.strip())
            print(f"The final candidates list has {len_final} candidates.")
        
        # Make sure we go back to the main output directory before starting the next search
        os.chdir(output_dir)

# Execute the search! (and ensure it only executes when called, not imported)
if __name__ == "__main__":
    try:
        main()
        end_time = time.time()
        print(f"Script ended at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Total runtime: {end_time - start_time:.2f} seconds")
    finally:
        # Restore the original streams before closing log_file: sys.stdout/stderr
        # are still the Tee objects wrapping it, and leaving them pointed at a
        # closed file makes Python's shutdown-time stream flush fail (exit 120).
        sys.stdout = sys.__stdout__
        sys.stderr = sys.__stderr__
        log_file.close()
