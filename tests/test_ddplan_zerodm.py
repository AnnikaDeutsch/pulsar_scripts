"""Regression test for the my_DDplan.py -z/--zerodm wiring.

automated_search.py previously passed -z to my_DDplan.py for the WRONG arm
(the skip_0DM arm got -zerodm in its generated prepsubband calls, and the
with_0DM arm didn't) -- this locks in the correct mapping: -z on the CLI
must produce a generated dedisp script whose prepsubband call includes
-zerodm, and omitting -z must not.
"""
import subprocess
import sys

import pytest

pytest.importorskip(
    "presto.psrfits",
    reason="my_DDplan.py requires the PRESTO python bindings (run inside the `pulsar` conda env)",
)


def _generate_dedisp_script(repo_root, tmp_path, zerodm, outname):
    # A raw-data path that doesn't exist / isn't a real PSRFITS file is fine:
    # my_DDplan.py falls back to its default header values (dt, fctr, BW,
    # numchan) when it can't parse -R, it doesn't require a real observation.
    fake_raw = tmp_path / "fake_obs.fits"
    out_path = tmp_path / outname

    # -o with a file device avoids the default /XWIN device, which would
    # otherwise block waiting for an X11 display in a headless environment.
    cmd = [sys.executable, str(repo_root / "my_DDplan.py"), "-c", "33.7", "-o", "dmplan"]
    if zerodm:
        cmd.append("-z")
    cmd += ["-w", "-W", str(out_path), "-R", str(fake_raw)]

    result = subprocess.run(cmd, cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    assert out_path.exists()
    return out_path.read_text()


def test_zerodm_flag_produces_zerodm_prepsubband(repo_root, tmp_path):
    content = _generate_dedisp_script(repo_root, tmp_path, zerodm=True, outname="dedisp_with0DM.py")
    assert "-zerodm" in content


def test_no_zerodm_flag_omits_zerodm_prepsubband(repo_root, tmp_path):
    content = _generate_dedisp_script(repo_root, tmp_path, zerodm=False, outname="dedisp_skip0DM.py")
    assert "-zerodm" not in content


def test_automated_search_zerodm_flag_matches_each_arm(repo_root):
    """automated_search.py's with_0DM arm (which uses -zerodm in prepdata)
    must invoke my_DDplan.py with -z, and its skip_0DM arm (no -zerodm in
    prepdata) must invoke my_DDplan.py without -z."""
    source = (repo_root / "automated_search.py").read_text()

    with_0dm_block, skip_0dm_block = source.split("print(\"Skipping 0-DM dedispersion step.\")")

    with_0dm_ddplan_line = next(
        line for line in with_0dm_block.splitlines() if "my_DDplan" in line and "myexecute" in line
    )
    skip_0dm_ddplan_line = next(
        line for line in skip_0dm_block.splitlines() if "my_DDplan" in line and "myexecute" in line
    )

    assert " -z " in with_0dm_ddplan_line
    assert " -z " not in skip_0dm_ddplan_line
