"""Snapshot test for automated_search.py --dry_run.

Runs the real script (in dry-run mode, so no PRESTO/RIPTIDE binaries are
actually invoked) with a fixed set of CLI args and diffs the resulting
command sequence against a checked-in reference. Meant to catch accidental
regressions in the command strings themselves -- a flag typo, a wrong glob,
a swapped variable -- exactly the kind of bug that unit tests on individual
functions won't see because everything here is composed inline in main().

If you deliberately change the pipeline's shape, regenerate the reference
with the same command used to build it (see comment at bottom of file).
"""
import subprocess
import sys
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixtures" / "dry_run_commands_default.txt"


def _run_dry_run(pipeline_scratch, extra_args=()):
    cmd = [
        sys.executable,
        "automated_search.py",
        "fake.fits",
        "--birdsfile",
        "fake.birds",
        "--dry_run",
        *extra_args,
    ]
    result = subprocess.run(cmd, cwd=pipeline_scratch, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return result.stdout


def _extract_commands(stdout, base_dir):
    lines = [line for line in stdout.splitlines() if line.startswith("Running:")]
    return [line.replace(str(base_dir), "<BASE>") for line in lines]


def test_dry_run_command_sequence_matches_reference(pipeline_scratch):
    stdout = _run_dry_run(pipeline_scratch)
    commands = _extract_commands(stdout, pipeline_scratch)

    expected = FIXTURE.read_text().splitlines()
    assert commands == expected


def test_dry_run_exclude_skip_0dm_only_runs_with_0dm_arm(pipeline_scratch):
    stdout = _run_dry_run(pipeline_scratch, extra_args=["--exclude_skip_0dm"])
    commands = _extract_commands(stdout, pipeline_scratch)

    expected_with_0dm_only = FIXTURE.read_text().splitlines()[: len(commands)]
    assert commands == expected_with_0dm_only
    assert "Skipping search: skip_0DM (excluded via --exclude_skip_0dm)" in stdout


# To regenerate tests/fixtures/dry_run_commands_default.txt after an
# intentional pipeline change:
#
#   cd <scratch dir with automated_search.py, search.yml, max_bin_dev.py,
#       my_DDplan.py, and empty fake.fits/fake.birds>
#   python automated_search.py fake.fits --birdsfile fake.birds --dry_run \
#       | grep "^Running:" | sed "s|$(pwd)|<BASE>|g" > dry_run_commands_default.txt
