# backend/routes.py
from flask import Blueprint, jsonify, request, send_file
import numpy as np
import math
from datetime import datetime, timedelta
from skyfield.api import wgs84, utc 
from skyfield.framelib import itrs

from backend.config import (
    ts, OBSERVER_LAT, OBSERVER_LON, OBSERVER_ALT, EARTH_RADIUS_M
)
from backend.tle_manager import TLE_CACHE
from itertools import combinations # Import combinations for potential PDOP calculation, though not strictly used in the final selection
from backend.gnss_math import (
    lla_to_ecef_m, simulate_pseudorange, relativistic_clock_correction, 
    solve_pnt_ils
)

bp = Blueprint('routes', __name__)

# -------------------------------------------------------
# FRONTEND ROUTES
# -------------------------------------------------------
@bp.route("/")
def index():
    # Placeholder index page; send the file if it exists
    # Note: Flask will look in the root folder if we run from root.
    try:
        return send_file("../index.html")
    except FileNotFoundError:
        return "Frontend file not found. Ensure index.html is in the project root.", 404

@bp.route("/map")
def map_view():
    try:
        return send_file("../cesium_app.html")
    except FileNotFoundError:
        return "Cesium app file not found. Ensure cesium_app.html is in the project root.", 404


# -------------------------------------------------------
# ENDPOINT: /api/pnt (CORE LEO PNT COMPUTATION)
# -------------------------------------------------------
@bp.route("/api/pnt", methods=["POST"])
def api_pnt():
    data = request.get_json(silent=True) or {}
    
    # 1. True Receiver Location (Input for Simulation)
    true_lat = data.get("lat", OBSERVER_LAT)
    true_lon = data.get("lon", OBSERVER_LON)
    true_alt = data.get("alt_m", OBSERVER_ALT)
    min_el = data.get("min_elevation_deg", 10.0)

    rx_lla_true = (true_lat, true_lon, true_alt)
    rx_ecef_true = lla_to_ecef_m(true_lat, true_lon, true_alt)
    
    # 2. Time and Observer setup
    now = datetime.now(utc)
    t = ts.from_datetime(now)
    obs_topos = wgs84.latlon(true_lat, true_lon, elevation_m=true_alt)
    
    candidates = []
    
    for const_name, sat in TLE_CACHE:
        # Check Visibility
        pos_topo = (sat - obs_topos).at(t)
        alt, az, _ = pos_topo.altaz()
        
        if alt.degrees > min_el:
            # Get Satellite ECEF Position/Velocity
            pos_geocentric = sat.at(t)
            ecef_pos = pos_geocentric.frame_xyz(itrs).m
            sat_ecef = np.array(ecef_pos)
            
            dt_sec = 0.1
            try:
                t_after = ts.from_datetime(now + timedelta(seconds=dt_sec))
            except NameError:
                t_after = ts.from_datetime(now + datetime.timedelta(seconds=dt_sec))

            ecef_pos_after = sat.at(t_after).frame_xyz(itrs).m
            sat_vel_approx = (np.array(ecef_pos_after) - sat_ecef) / dt_sec
            sat_vel = sat_vel_approx

            # SIMULATION (Step D)
            pr, tropo_delay_m = simulate_pseudorange(sat.name, sat_ecef, sat_vel, rx_ecef_true, rx_lla_true, alt.radians)
            
            # Store candidate
            candidates.append({
                "sat": sat,
                "constellation": const_name,
                "sat_ecef": sat_ecef,
                "sat_vel": sat_vel,
                "alt_rad": alt.radians,
                "az_deg": az.degrees,
                "el_deg": alt.degrees,
                "pr": pr,
                "tropo": tropo_delay_m,
                "rel_corr": relativistic_clock_correction(sat_ecef, sat_vel)
            })

    # --- COGNITIVE SELECTION STEP (Highest Elevation) ---
    
    # 1. Sort all visible satellites by Elevation (Highest first)
    candidates.sort(key=lambda x: x["el_deg"], reverse=True)
    
    # 2. Select exactly the Top 4 for the PNT Solution
    solver_sats = candidates[:4] 
    
    # 3. Separate arrays for solver input
    sat_positions = []; sat_velocities = []; sat_elevations_rad = []
    pseudoranges = []; visible_sats_out = []
    
    # Mark which ones are used
    solver_ids = set(id(c) for c in solver_sats)

    # 4. Populate final lists for solver and frontend output
    for c in candidates:
        is_used = id(c) in solver_ids
        
        if is_used:
            sat_positions.append(c["sat_ecef"])
            sat_velocities.append(c["sat_vel"])
            sat_elevations_rad.append(c["alt_rad"])
            pseudoranges.append(c["pr"])
        
        visible_sats_out.append({
            "name": c["sat"].name, 
            "constellation": c["constellation"], 
            "sat_ecef_m": c["sat_ecef"].tolist(), 
            "sim_pr_m": c["pr"], 
            "az_deg": c["az_deg"], 
            "el_deg": c["el_deg"], 
            "sim_tropo_delay_m": c["tropo"], 
            "sim_rel_corr_m": c["rel_corr"],
            "used_for_solution": is_used  # Flag for Frontend
        })

    # Convert lists to NumPy arrays for the solver
    sat_positions_arr = np.array(sat_positions); sat_velocities_arr = np.array(sat_velocities)
    sat_elevations_arr = np.array(sat_elevations_rad); pseudoranges_arr = np.array(pseudoranges)

    # 5. PNT Solution (Step E)
    if sat_positions_arr.shape[0] != 4:
        # Check failed because we need exactly 4 sats for the solver input
        pnt_result = {"status": "error", "message": f"Cognitive selection failed, only {sat_positions_arr.shape[0]} usable satellites found (4 required)."}
    else:
        # --- MULTI SATELLITE MODE (cWILS) ---
        # Initial Guess: Use the centroid of visible satellites projected to Earth surface
        mean_pos = np.mean(sat_positions_arr, axis=0)
        norm = np.linalg.norm(mean_pos)
        init_ecef = mean_pos * (EARTH_RADIUS_M / norm) if norm > 0 else np.array([EARTH_RADIUS_M, 0.0, 0.0])
        
        pnt_result = solve_pnt_ils(sat_positions_arr, sat_velocities_arr, sat_elevations_arr, pseudoranges_arr, init_ecef)
        pnt_result["mode"] = "cognitive_highest_el"
        
    # Calculate Error if converged
    if pnt_result.get("status") in ["converged", "max_iters"]:
        est_lla = pnt_result["lla_est"]
        est_ecef = lla_to_ecef_m(est_lla["lat"], est_lla["lon"], est_lla["alt_m"])
        pos_error_m = np.linalg.norm(est_ecef - rx_ecef_true)
        pnt_result["pos_error_m"] = float(pos_error_m)
        
        # Sanitize NaN/Inf
        if not math.isfinite(pnt_result["pos_error_m"]): pnt_result["pos_error_m"] = None
    
    # Final Output
    return jsonify({
        "timestamp": now.strftime("%Y-%m-%d %H:%M:%S UTC"),
        "rx_true_lla": {"lat": true_lat, "lon": true_lon, "alt_m": true_alt},
        "rx_true_ecef": rx_ecef_true.tolist(),
        "available_sats": len(visible_sats_out), # Total visible candidates
        "used_sats": sat_positions_arr.shape[0], # The 4 used for the solution
        "visible_satellites": visible_sats_out,
        "pnt_result": pnt_result
    })
