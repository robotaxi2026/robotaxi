"""T2.4: Manhattan taxi-zone polygons as GeoJSON (EPSG:4326).

The TLC shapefile can contain several rows per LocationID (multi-part zones), so the
geometries are dissolved by LocationID.

Usage:  python -m src.data.zones [--force]
"""
from __future__ import annotations

import argparse

import geopandas as gpd

from src.config import PROCESSED, RAW_ZONES, load_config
from src.data.clean_data import manhattan_zones

OUT_PATH = PROCESSED / "taxi_zones.geojson"


def load_zones() -> gpd.GeoDataFrame:
    """Read the processed zone GeoJSON (EPSG:4326), indexed by LocationID."""
    return gpd.read_file(OUT_PATH).set_index("LocationID")


def main(force: bool = False) -> None:
    if OUT_PATH.exists() and not force:
        print(f"skip   {OUT_PATH.name} (exists)")
        return
    cfg = load_config()
    zones = manhattan_zones(cfg)
    shp = next((RAW_ZONES / "taxi_zones_shp").glob("*.shp"))
    gdf = gpd.read_file(shp)
    gdf = gdf[gdf["LocationID"].isin(zones)]
    gdf = gdf.dissolve(by="LocationID", aggfunc={"zone": "first", "borough": "first"}).reset_index()
    gdf["LocationID"] = gdf["LocationID"].astype(int)
    gdf = gdf.to_crs(epsg=4326)

    missing = zones - set(gdf["LocationID"])
    if missing:
        raise RuntimeError(f"zones missing from shapefile: {sorted(missing)}")
    gdf.to_file(OUT_PATH, driver="GeoJSON")
    print(f"saved  {OUT_PATH} ({len(gdf)} zones)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    main(ap.parse_args().force)
