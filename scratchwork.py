# %%
print("Hello from a cell")

#%%
for run, conditions in runs.items():
    # Unpack conditions into variables
    clean1, clean2, presto_red, scipy_red, riptide_red = conditions["clean1"], conditions["clean2"],
    conditions["presto_red"], conditions["scipy_red"], conditions["riptide_red"]

    # Get the name of the run
    run_name = run

    # Make a new directory for the run
    makedirs(run_name, exist_ok=True)

    # Copy the dedispersed time series to the run directory
    myexecute('cp dedispersed_ts/* '+run_name+'/')

    # Change to the directory for that run
    chdir(run_name)

    # Process the data, based on the conditions
    if clean1 or clean2:
        if clean1: # have to update this a bit
            print(f"{run_name}: Performing zapping...") # debug statement
            myexecute('realfft run_DM*.dat')
            myexecute(f'simple_zapbirds.py {birds_file} run_DM*.fft')
            myexecute('ls -lh run_DM*.fft') # check whether file timestamps or sizes changed
            print("Check: simple_zapbirds.py completed") # debug statement       
        if clean2: # have to update this a bit
            print(f"{run_name}: Performing zapping...") # debug statement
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
                myexecute('ls run_DM*.fft | xargs -n 1 rednoise')
                myexecute('mkdir cleaned_ts')
                myexecute('mv run_DM*_red.inf cleaned_ts')
                myexecute('realfft -inv -outdir cleaned_ts run_DM*_red.fft')
            else: # only riptide detrend
                myexecute('ls run_DM*.fft | xargs -n 1 rednoise')
                myexecute('mkdir cleaned_ts')
                myexecute('mv run_DM*_red.inf cleaned_ts')
                myexecute('realfft -inv -outdir cleaned_ts run_DM*_red.fft')
    else:
        print(f"{run_name}: Skipping zapping.")
        myexecute(f'rffa -c {riptide_config_file} run*.inf')


    # Clean the zapped files and remove rednoise, if specified
    if zapped:
        print(f"{run_name}: Performing zapping...") # debug statement
        myexecute('realfft run_DM*.dat')
        myexecute(f'simple_zapbirds.py {birds_file} run_DM*.fft')
        myexecute('ls -lh run_DM*.fft') # check whether file timestamps or sizes changed
        print("Check: simple_zapbirds.py completed") # debug statement
        if rednoise:
            myexecute('ls run_DM*.fft | xargs -n 1 rednoise')
            myexecute('mkdir cleaned_ts')
            myexecute('mv run_DM*_red.inf cleaned_ts')
            myexecute('realfft -inv -outdir cleaned_ts run_DM*_red.fft')
        else:
            myexecute('mkdir cleaned_ts')
            myexecute('mv run_DM*.inf cleaned_ts')
            myexecute('realfft -inv -outdir cleaned_ts run_DM*.fft')
        myexecute(f'rffa -c {riptide_config_file} cleaned_ts/*.inf')
    else:
        print(f"{run_name}: Skipping zapping.")
        myexecute(f'rffa -c {riptide_config_file} run*.inf')

    # Once everything is done, move back up to the base directory to be prepared for the next run
    chdir("..")
    print(f"Back to parent directory: {getcwd()}\n")