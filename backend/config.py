# backend/config.py
from typing import Dict
from skyfield.api import load
from pyproj import Transformer

# -------------------------------------------------------
# CONFIGURATION & CONSTANTS
# -------------------------------------------------------
TLE_SOURCES: Dict[str, str] = {
    "Iridium": "https://celestrak.org/NORAD/elements/gp.php?GROUP=iridium&FORMAT=tle",
    "Orbcomm": "https://celestrak.org/NORAD/elements/gp.php?GROUP=orbcomm&FORMAT=tle",
    "Starlink": "https://celestrak.org/NORAD/elements/gp.php?GROUP=starlink&FORMAT=tle",
    "NOAA": "https://celestrak.org/NORAD/elements/gp.php?GROUP=noaa&FORMAT=tle",
    "OneWeb": "https://celestrak.org/NORAD/elements/gp.php?GROUP=oneweb&FORMAT=tle"
}

# Default Receiver (RX) Location: College Location
OBSERVER_LAT = 12.971836
OBSERVER_LON = 80.044117
OBSERVER_ALT = 0.0

# Constants
SPEED_OF_LIGHT = 299792458.0  # m/s
MU_EARTH = 398600.4418e9  # m^3/s^2 
EARTH_RADIUS_M = 6378137.0

# WGS84 Ellipsoid Constants (Required for Earth Constraint)
R_POLAR_M = 6356752.3142 

# PNT ERROR MODEL (The "Truth" that the solver must recover/compensate)
TRUE_RX_CLOCK_BIAS_M = 125000.0          # Receiver Clock Bias (meters)
# ACTION: Tuned for reasonable noise/error compromise
MEASUREMENT_NOISE_STD_DEV_M = 1.5     # Stochastic Noise (meters) 

# Troposphere Parameters (Standard Atmosphere for Saastamoinen)
P0 = 1013.25 # mbar (Pressure)
T0 = 291.15  # K (Temperature: 18 deg C)
R0 = 0.5     # Humidity (50%)

# Skyfield and Projection Setup
ts = load.timescale()
# ECEF_TO_LLA: EPSG:4978 (ECEF) -> EPSG:4979 (LLA, H=0)
ECEF_TO_LLA = Transformer.from_crs(4978, 4979, always_xy=True) 
# LLA_TO_ECEF: EPSG:4979 (LLA, H=0) -> EPSG:4978 (ECEF)
LLA_TO_ECEF = Transformer.from_crs(4979, 4978, always_xy=True) 
