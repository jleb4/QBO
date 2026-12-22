"""Download the nflverse files the rating needs into ./data (about 240 MB). Files already there are kept."""
import os
import shutil
import urllib.request

BASE = "https://github.com/nflverse/nflverse-data/releases/download"
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

FILES = ([f"pbp/play_by_play_{s}.parquet" for s in range(2015, 2026)]
         + [f"rosters/roster_{s}.parquet" for s in range(2015, 2026)]
         + [f"ftn_charting/ftn_charting_{s}.parquet" for s in range(2022, 2026)]
         + ["espn_data/qbr_season_level.parquet", "espn_data/qbr_week_level.parquet"])

if __name__ == "__main__":
    os.makedirs(DATA, exist_ok=True)
    for f in FILES:
        path = os.path.join(DATA, os.path.basename(f))
        if os.path.exists(path):
            continue
        print("downloading", f)
        with urllib.request.urlopen(f"{BASE}/{f}") as r, open(path + ".part", "wb") as out:
            shutil.copyfileobj(r, out)
        os.replace(path + ".part", path)
