"""T2.1: download NYC TLC yellow-taxi trip files and taxi-zone reference data.

Idempotent: files that already exist are skipped unless --force is given.

Usage:  python -m src.data.download_data [--force]
"""
from __future__ import annotations

import argparse
import shutil
import urllib.request
import zipfile
from pathlib import Path

from src.config import RAW_TRIPS, RAW_ZONES, load_config

USER_AGENT = "robotaxi-research-pipeline/1.0"


def download(url: str, dest: Path, force: bool = False) -> Path:
    if dest.exists() and dest.stat().st_size > 0 and not force:
        print(f"skip   {dest.name} (exists)")
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"fetch  {url}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, "wb") as out:
        shutil.copyfileobj(resp, out)
    tmp.replace(dest)
    print(f"saved  {dest} ({dest.stat().st_size / 1e6:.1f} MB)")
    return dest


def extract_zone_shapes(zip_path: Path, out_dir: Path, force: bool = False) -> None:
    """Extract the zone shapefile into its own directory, refusing unsafe member paths."""
    if out_dir.exists() and any(out_dir.glob("*.shp")) and not force:
        print(f"skip   {out_dir.name}/ (extracted)")
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.infolist():
            name = Path(member.filename)
            if member.is_dir() or name.is_absolute() or ".." in name.parts:
                continue
            # flatten: the archive may nest files in a sub-folder
            target = out_dir / name.name
            with zf.open(member) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)
    print(f"extracted {zip_path.name} -> {out_dir}")


def main(force: bool = False) -> None:
    cfg = load_config()["data"]
    for ym in cfg["years_months"]:
        url = cfg["trip_data_url"].format(ym=ym)
        download(url, RAW_TRIPS / f"yellow_tripdata_{ym}.parquet", force)

    download(cfg["zone_lookup_url"], RAW_ZONES / "taxi_zone_lookup.csv", force)
    zip_path = download(cfg["zone_shapes_url"], RAW_ZONES / "taxi_zones.zip", force)
    extract_zone_shapes(zip_path, RAW_ZONES / "taxi_zones_shp", force)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="re-download existing files")
    main(ap.parse_args().force)
