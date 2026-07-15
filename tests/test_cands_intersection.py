"""Test the cands.txt shortlist logic (the cat/awk/sort/uniq/awk cascade in
automated_search.py that intersects the four top_<metric>.txt lists).

The three shell one-liners are extracted from automated_search.py's source
so the test stays coupled to the real commands rather than a hand-copied
duplicate that could silently drift. The >100/<=100 early-exit branching
around them is Python-level control flow in automated_search.py's main(),
reproduced here to drive those same three commands.
"""
import re
import subprocess

import pytest


@pytest.fixture
def cascade_commands(repo_root):
    source = (repo_root / "automated_search.py").read_text()

    def extract(needle):
        pattern = re.compile(r"myexecute\(\s*(['\"])(.*?)\1\s*,\s*run=", re.DOTALL)
        for m in pattern.finditer(source):
            if needle in m.group(2):
                return m.group(2)
        raise AssertionError(f"no myexecute command containing {needle!r} found in automated_search.py")

    return {
        4: extract("$1 == 4"),
        3: extract("$1 == 3"),
        2: extract("$1 == 2"),
    }


def _write_top_file(tmp_path, name, candidate_names):
    # Mimics real `grep <metric> *.json` output: "candidate_0001.json:    \"phase_stdev\": 0.5,"
    # -- note the space after the colon, since awk '{print $1}' splits on whitespace.
    lines = [f'{c}.json: "metric": 0.5,\n' for c in candidate_names]
    (tmp_path / name).write_text("".join(lines))


def _line_count(tmp_path, filename="cands.txt"):
    path = tmp_path / filename
    if not path.exists():
        return 0
    return len(path.read_text().splitlines())


def _build_cands(tmp_path, cascade_commands):
    """Mirror automated_search.py's cands.txt-building control flow."""
    subprocess.run(["bash", "-c", cascade_commands[4]], cwd=tmp_path, check=True)
    if _line_count(tmp_path) <= 100:
        subprocess.run(["bash", "-c", cascade_commands[3]], cwd=tmp_path, check=True)
        if _line_count(tmp_path) <= 100:
            subprocess.run(["bash", "-c", cascade_commands[2]], cwd=tmp_path, check=True)
    return (tmp_path / "cands.txt").read_text().splitlines()


def test_four_way_three_way_shortlist_ordered_by_tier(tmp_path, cascade_commands):
    four_way = [f"candidate_{i:04d}" for i in range(2)]     # in all 4 lists
    three_way = [f"candidate_1{i:03d}" for i in range(3)]   # in exactly 3 lists (phasestdev, chi2, summed)
    one_way = [f"candidate_3{i:03d}" for i in range(4)]     # in exactly 1 list, one per metric

    _write_top_file(tmp_path, "top_phasestdev.txt", four_way + three_way + [one_way[0]])
    _write_top_file(tmp_path, "top_chi2.txt", four_way + three_way + [one_way[1]])
    _write_top_file(tmp_path, "top_summed.txt", four_way + three_way + [one_way[2]])
    _write_top_file(tmp_path, "top_maxmed.txt", four_way + [one_way[3]])

    cands = _build_cands(tmp_path, cascade_commands)

    # Each tier is written by its own awk pass (count==4 first with `>`, then
    # count==3 appended with `>>`), and within a tier candidates come out
    # alphabetically (from the `sort` upstream of `uniq -c`) -- so the
    # ordering here is fully deterministic, not just a set membership check.
    expected = [f"{c}.json:" for c in sorted(four_way)] + [f"{c}.json:" for c in sorted(three_way)]
    assert cands == expected
    # nothing that only appears in 1 list made the cut
    for c in one_way:
        assert f"{c}.json:" not in cands


def test_two_way_tier_included_when_room_remains(tmp_path, cascade_commands):
    # No 4-way overlap at all, a handful of 3-way, and some 2-way -- both
    # the 3-way and 2-way tiers should get appended since neither the
    # 4-way count nor the running total exceeds 100.
    three_way = [f"candidate_{i:04d}" for i in range(3)]
    two_way = [f"candidate_9{i:03d}" for i in range(2)]

    _write_top_file(tmp_path, "top_phasestdev.txt", three_way + two_way)
    _write_top_file(tmp_path, "top_chi2.txt", three_way + two_way)
    _write_top_file(tmp_path, "top_summed.txt", three_way)
    _write_top_file(tmp_path, "top_maxmed.txt", [])

    cands = _build_cands(tmp_path, cascade_commands)

    assert set(cands) == {f"{c}.json:" for c in three_way + two_way}


def test_two_way_tier_skipped_when_three_way_tier_already_over_100(tmp_path, cascade_commands):
    # Zero 4-way candidates, but 101 distinct 3-way candidates: after the
    # 3-way tier is appended, cands.txt already has >100 lines, so the
    # 2-way tier must be skipped even though a qualifying 2-way candidate
    # exists.
    three_way = [f"candidate_{i:04d}" for i in range(101)]
    two_way_only = "candidate_9999"

    _write_top_file(tmp_path, "top_phasestdev.txt", three_way + [two_way_only])
    _write_top_file(tmp_path, "top_chi2.txt", three_way + [two_way_only])
    _write_top_file(tmp_path, "top_summed.txt", three_way)
    _write_top_file(tmp_path, "top_maxmed.txt", [])

    cands = _build_cands(tmp_path, cascade_commands)

    assert len(cands) == 101
    assert f"{two_way_only}.json:" not in cands
