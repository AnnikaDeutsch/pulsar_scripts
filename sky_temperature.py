"""
Command-line utility to look up the diffuse Galactic background sky temperature
at a given observing frequency for a list of sources, using pyGDSM.

Reads a source list from a CSV or Excel file (columns for either equatorial
RA/Dec or Galactic l/b), converts each source to Galactic coordinates, samples
the requested pyGDSM sky model's HEALPix map at that frequency, and writes the
input table back out with an added T_sky_K column.

Created on Tue Jul 21 2026

@author: Annika Deutsch
@title: sky_temperature.py
@Interpreter and version no.: python 3.11
"""

import argparse
import sys
from pathlib import Path

import astropy.units as u
import healpy as hp
import numpy as np
import pandas as pd
from astropy.coordinates import SkyCoord

from pygdsm import GlobalSkyModel, GlobalSkyModel16, HaslamSkyModel, LowFrequencySkyModel

# (constructor, valid MHz range or None if pyGDSM doesn't enforce one)
MODELS = {
    "gsm2016": (GlobalSkyModel16, (10.0, 5_000_000.0)),
    "gsm2008": (GlobalSkyModel, (10.0, 94_000.0)),
    "lfsm": (LowFrequencySkyModel, (10.0, 408.0)),
    "haslam": (HaslamSkyModel, None),
}


def build_model(name, data_unit):
    """Instantiate the requested pyGDSM model.

    Only GlobalSkyModel16 exposes a data_unit option (default 'TCMB', the CMB
    thermodynamic scale) -- the others natively output antenna/brightness
    temperature in Kelvin, which is what data_unit='TRJ' means for GSM2016.
    """
    cls, _ = MODELS[name]
    if name == "gsm2016":
        return cls(freq_unit="MHz", data_unit=data_unit)
    return cls(freq_unit="MHz")


def check_freq_range(name, freq_mhz):
    _, valid_range = MODELS[name]
    if valid_range is None:
        return
    lo, hi = valid_range
    if not (lo <= freq_mhz <= hi):
        print(
            f"Warning: {freq_mhz} MHz is outside {name}'s documented valid range "
            f"({lo}-{hi} MHz). pyGDSM may raise an error or extrapolate.",
            file=sys.stderr,
        )


def load_sources(path):
    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xls"):
        return pd.read_excel(path)
    if suffix == ".csv":
        return pd.read_csv(path)
    raise ValueError(f"Unsupported source list format '{suffix}' (expected .csv, .xlsx, or .xls)")


def save_sources(df, path):
    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xls"):
        df.to_excel(path, index=False)
    else:
        df.to_csv(path, index=False)


def _find_column(df, name):
    for col in df.columns:
        if col.lower() == name.lower():
            return col
    return None


def _parse_equatorial(ra_val, dec_val, frame):
    """Parse one (RA, Dec) pair, trying plain degrees first, then sexagesimal."""
    try:
        return SkyCoord(ra=float(ra_val) * u.deg, dec=float(dec_val) * u.deg, frame=frame)
    except (TypeError, ValueError):
        pass
    try:
        return SkyCoord(ra=str(ra_val), dec=str(dec_val), unit=(u.hourangle, u.deg), frame=frame)
    except Exception:
        return None


def _parse_galactic(l_val, b_val):
    try:
        return SkyCoord(l=float(l_val) * u.deg, b=float(b_val) * u.deg, frame="galactic")
    except (TypeError, ValueError):
        return None


def get_galactic_coords(df, args):
    """Return (l_deg, b_deg) arrays, with NaN for rows that fail to parse."""
    ra_col = _find_column(df, args.ra_col)
    dec_col = _find_column(df, args.dec_col)
    l_col = _find_column(df, args.l_col)
    b_col = _find_column(df, args.b_col)

    if ra_col and dec_col:
        parse_row = lambda row: _parse_equatorial(row[ra_col], row[dec_col], args.frame)
    elif l_col and b_col:
        parse_row = lambda row: _parse_galactic(row[l_col], row[b_col])
    else:
        raise ValueError(
            f"Source table must have either ('{args.ra_col}', '{args.dec_col}') or "
            f"('{args.l_col}', '{args.b_col}') columns; found columns: {list(df.columns)}"
        )

    l_deg = np.full(len(df), np.nan)
    b_deg = np.full(len(df), np.nan)
    for i, row in df.iterrows():
        coord = parse_row(row)
        if coord is None:
            print(f"Warning: could not parse coordinates for row {i} ({dict(row)}); skipping.", file=sys.stderr)
            continue
        gal = coord.galactic
        l_deg[i] = gal.l.deg
        b_deg[i] = gal.b.deg

    return l_deg, b_deg


def get_sky_temperature(sky_map, l_deg, b_deg):
    nside = hp.npix2nside(len(sky_map))
    tsky = np.full(len(l_deg), np.nan)
    valid = ~(np.isnan(l_deg) | np.isnan(b_deg))
    pix = hp.ang2pix(nside, l_deg[valid], b_deg[valid], lonlat=True)
    tsky[valid] = sky_map[pix]
    return tsky


def parse_args():
    parser = argparse.ArgumentParser(
        description="Look up pyGDSM background sky temperature at a given frequency for a list of sources."
    )
    parser.add_argument("--freq", "-f", required=True, type=float, help="Observing frequency in MHz.")
    parser.add_argument("--sources", "-s", required=True, type=Path, help="Path to source list (.csv or .xlsx).")
    parser.add_argument("--output", "-o", type=Path, default=None, help="Output path. Defaults to '<sources>_tsky<ext>'.")
    parser.add_argument(
        "--model", "-m", choices=sorted(MODELS), default="gsm2016", help="pyGDSM sky model to use. Default: gsm2016."
    )
    parser.add_argument(
        "--data-unit",
        choices=["TRJ", "TCMB", "MJysr"],
        default="TRJ",
        help="Output unit for gsm2016 only (ignored by other models, which are natively antenna temperature in K). Default: TRJ.",
    )
    parser.add_argument("--ra-col", default="ra", help="RA column name (degrees or sexagesimal). Default: 'ra'.")
    parser.add_argument("--dec-col", default="dec", help="Dec column name (degrees or sexagesimal). Default: 'dec'.")
    parser.add_argument("--l-col", default="l", help="Galactic longitude column name (degrees). Default: 'l'.")
    parser.add_argument("--b-col", default="b", help="Galactic latitude column name (degrees). Default: 'b'.")
    parser.add_argument("--frame", default="icrs", help="Astropy frame for RA/Dec columns. Default: 'icrs'.")
    return parser.parse_args()


def main():
    args = parse_args()

    try:
        df = load_sources(args.sources)
        l_deg, b_deg = get_galactic_coords(df, args)
    except ValueError as exc:
        sys.exit(f"Error: {exc}")

    check_freq_range(args.model, args.freq)
    model = build_model(args.model, args.data_unit)
    try:
        sky_map = model.generate(args.freq)
    except RuntimeError as exc:
        sys.exit(f"Error: {exc}")

    df["T_sky_K"] = get_sky_temperature(sky_map, l_deg, b_deg)
    df["freq_MHz"] = args.freq
    df["model"] = args.model

    output_path = args.output or args.sources.with_name(f"{args.sources.stem}_tsky{args.sources.suffix}")
    save_sources(df, output_path)

    print(df.to_string(index=False))
    print(f"\nWrote {output_path}")


if __name__ == "__main__":
    main()
