# backend/tle_manager.py
import requests
from typing import List, Tuple
from skyfield.api import EarthSatellite
from backend.config import TLE_SOURCES, ts

# TLE Cache
TLE_CACHE: List[Tuple[str, EarthSatellite]] = []

def fetch_tle_data(url: str) -> str:
    """Fetches TLE data from a URL."""
    try:
        r = requests.get(url, timeout=10)
        r.raise_for_status()
        return r.text
    except Exception as e:
        print(f"Error fetching TLE from {url}: {e}")
        return ""

def load_all_tle_data():
    """Loads and caches TLE data from all sources."""
    # Note: We do NOT use global TLE_CACHE = [] here because that breaks
    # imports in other modules (they would keep pointing to the old list).
    # Instead, we clear the existing list content.
    print("Starting TLE load...")
    TLE_CACHE.clear()
    
    for cname, url in TLE_SOURCES.items():
        txt = fetch_tle_data(url)
        lines = txt.strip().splitlines()
        for i in range(0, len(lines), 3):
            try:
                name_line = lines[i].strip()
                l1 = lines[i+1].strip()
                l2 = lines[i+2].strip()
                sat = EarthSatellite(l1, l2, name_line, ts)
                TLE_CACHE.append((cname, sat))
            except IndexError:
                continue
            except Exception as e:
                continue
    print(f"TLE load complete. Total satellites loaded: {len(TLE_CACHE)}")
