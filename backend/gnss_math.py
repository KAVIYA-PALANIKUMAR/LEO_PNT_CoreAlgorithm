# backend/gnss_math.py
import math
import numpy as np
from typing import Dict, Tuple, List, Optional
from backend.config import (
    ECEF_TO_LLA, LLA_TO_ECEF, P0, T0, R0, SPEED_OF_LIGHT, 
    TRUE_RX_CLOCK_BIAS_M, EARTH_RADIUS_M
)

# -------------------------------------------------------
# UTILITY AND COORDINATE CONVERSIONS
# -------------------------------------------------------
def lla_to_ecef_m(lat_deg, lon_deg, alt_m):
    """Converts LLA (deg, deg, m) to ECEF (m)."""
    # pyproj uses (lon, lat, alt) order
    x, y, z = LLA_TO_ECEF.transform(lon_deg, lat_deg, alt_m)
    return np.array([x, y, z], float)

def ecef_to_lla_m(x, y, z):
    """Converts ECEF (m) to LLA (lat_deg, lon_deg, alt_m)."""
    # pyproj returns (lon, lat, alt) -> We return (lat, lon, alt)
    lon, lat, alt = ECEF_TO_LLA.transform(x, y, z)
    
    if not all(math.isfinite(val) for val in [lat, lon, alt]):
        return 90.0, 0.0, float('nan')

    return float(lat), float(lon), float(alt)

def project_to_ellipsoid(ecef_m: np.ndarray) -> np.ndarray:
    """
    CRITICAL CONSTRAINT STEP: Projects an ECEF point to the closest point 
    on the WGS84 ellipsoid surface (Altitude = 0).
    """
    x, y, z = ecef_m
    
    # 1. Convert current ECEF (which has an altitude error) to LLA
    lon, lat, current_alt = ECEF_TO_LLA.transform(x, y, z)
    
    # 2. Convert LLA back to ECEF, but explicitly setting the altitude to 0.0
    x_proj, y_proj, z_proj = LLA_TO_ECEF.transform(lon, lat, 0.0)
    
    return np.array([x_proj, y_proj, z_proj])


# -------------------------------------------------------
# HIGH-PRECISION ERROR MODELING FUNCTIONS
# -------------------------------------------------------
SAT_BIASES: Dict[str, float] = {}

def get_sat_bias(sat_name: str) -> float:
    """Returns a persistent bias for a satellite to simulate ephemeris/clock error."""
    if sat_name not in SAT_BIASES:
        # Assign a random bias between -3m and +3m roughly (High Precision)
        SAT_BIASES[sat_name] = np.random.normal(0.0, 3.0) 
    return SAT_BIASES[sat_name]

def saastamoinen_troposphere_delay(rx_lla_deg: Tuple[float, float, float], elevation_rad: float) -> float:
    """Calculates the Tropospheric Slant Total Delay (STD)."""
    lat_rad = math.radians(rx_lla_deg[0])
    rx_alt_m = rx_lla_deg[2]
    H_corr = 1.0 - 0.0026 * math.cos(2 * lat_rad) - 0.00028 * rx_alt_m / 1000.0
    ZHD = (0.002277 * P0) / H_corr
    ZWD = 0.002277 * (1255.0 / T0 + 0.05) * (P0 * R0) / H_corr
    ZTD = ZHD + ZWD 
    min_el_rad = math.radians(5.0)  
    if elevation_rad < min_el_rad:
        mapping_factor = 1.0 / math.sin(min_el_rad)
    else:
        mapping_factor = 1.0 / math.sin(elevation_rad)
    slant_delay = ZTD * mapping_factor
    return slant_delay

def relativistic_clock_correction(sat_ecef_m: np.ndarray, sat_vel_m_s: np.ndarray) -> float:
    """Calculates the relativistic clock effect (range correction)."""
    dot_product = np.dot(sat_ecef_m, sat_vel_m_s)
    delta_rel_m = 2.0 * dot_product / SPEED_OF_LIGHT
    return float(delta_rel_m)


def simulate_pseudorange(
    sat_name: str, sat_ecef: np.ndarray, sat_vel: np.ndarray, rx_ecef_true: np.ndarray,
    rx_lla_true: Tuple[float, float, float], elevation_rad: float
) -> Tuple[float, float]:
    """Simulates a pseudorange with PERSISTENT BIAS + LOW NOISE."""
    geometric_range = np.linalg.norm(sat_ecef - rx_ecef_true)
    clock_bias_term = TRUE_RX_CLOCK_BIAS_M
    relativistic_delay_m = -relativistic_clock_correction(sat_ecef, sat_vel)
    tropospheric_delay_m = saastamoinen_troposphere_delay(rx_lla_true, elevation_rad)  
    ionospheric_delay_m = 0.0 

    # 1. Persistent Bias (Systematic Error - Emulating TLE/Ephemeris Error)
    bias = get_sat_bias(sat_name)

    # 2. Low Frequency Noise (Jitter)
    noise = np.random.normal(0.0, 1.0) 
    
    pseudorange_if = (
        geometric_range + clock_bias_term + relativistic_delay_m + tropospheric_delay_m + ionospheric_delay_m + bias + noise
    )
    return float(pseudorange_if), float(tropospheric_delay_m)


def solve_pnt_ils(
    sat_positions: np.ndarray, sat_velocities: np.ndarray, sat_elevations_rad: np.ndarray, 
    pseudoranges: np.ndarray, init_ecef: np.ndarray, max_iterations: int = 50, tol: float = 1e-6
) -> dict:
    """
    MODIFIED: Solves PNT using Constrained Weighted Least Squares (cWILS).
    
    Uses only 4 selected satellites.
    """
    num_sats = sat_positions.shape[0]
    
    # State vector X = [x, y, z, c*dt_rx]
    if num_sats != 4:
        # This function MUST only be called with 4 satellites
        return {"status": "error", "message": f"ILS solver received {num_sats} satellites, but requires exactly 4 for this logic."}

    # 1. Constrain the initial guess to the ellipsoid surface (Altitude = 0)
    initial_pos_proj = project_to_ellipsoid(init_ecef)
    X = np.concatenate((initial_pos_proj, [0.0]))  # X = [x, y, z, c*dt_rx]
    
    convergence_error = float('inf')
    pdop_value = float('inf')
    history = []
    
    # Add initial guess (already constrained)
    init_lla = ecef_to_lla_m(*X[:3])
    history.append({"iteration": 0, "lla": {"lat": init_lla[0], "lon": init_lla[1], "alt_m": init_lla[2]}})

    iteration = 0 # Initialize loop variable
    for iteration in range(max_iterations):
        rx_ecef_est = X[:3]
        b_rx_est = X[3] 
        
        # Convert estimated ECEF to LLA for Troposphere model input
        est_rx_lla_deg = ecef_to_lla_m(*rx_ecef_est)  
        
        if not all(math.isfinite(val) for val in est_rx_lla_deg):
            return {"status": "error", "message": "Numerical instability detected (Invalid LLA).", "iterations": iteration, "history": history}
        
        # Add to history
        history.append({
            "iteration": iteration + 1,
            "lla": {"lat": est_rx_lla_deg[0], "lon": est_rx_lla_deg[1], "alt_m": est_rx_lla_deg[2]},
            "clock_bias_m": b_rx_est
        })
        
        H = np.zeros((num_sats, 4))
        dL = np.zeros(num_sats)
        
        # --- 1. Compute Residuals and H Matrix ---
        for i in range(num_sats):
            sat_pos = sat_positions[i, :]
            sat_vel = sat_velocities[i, :]
            sat_el_rad = sat_elevations_rad[i]
            
            range_est_m = np.linalg.norm(sat_pos - rx_ecef_est)
            
            # Compensation Models (Tropospheric and Relativistic)
            T_i_corr = saastamoinen_troposphere_delay(est_rx_lla_deg, sat_el_rad)  
            delta_rel_corr = -relativistic_clock_correction(sat_pos, sat_vel)
            
            expected_range_comp = range_est_m + b_rx_est + T_i_corr + delta_rel_corr
            
            dL[i] = pseudoranges[i] - expected_range_comp
            
            # H matrix
            H[i, :3] = (rx_ecef_est - sat_pos) / range_est_m
            H[i, 3] = 1.0 
            
        # 2. WEIGHTING (W): Implement Elevation-Based Weighting for Stability
        # W = 1 / sigma^2. We use 1/sin(elevation)^2 as a heuristic for noise dependence.
        min_sin_el = np.sin(math.radians(5.0))
        W_diag = 1.0 / np.square(np.maximum(np.sin(sat_elevations_rad), min_sin_el))
        W = np.diag(W_diag)
            
        # 3. Solve for correction vector dX (WILS)
        try:
            H_T_W_H = H.T @ W @ H
            H_T_W_dL = H.T @ W @ dL
            
            # Solve using the robust approach
            dX = np.linalg.lstsq(H_T_W_H, H_T_W_dL, rcond=None)[0]
        except np.linalg.LinAlgError:
            return {"status": "error", "message": "Matrix singularity detected (bad geometry).", "iterations": iteration, "history": history}

        # 4. Update state
        X += dX
        
        # 5. CRITICAL STEP: CONSTRAINED PROJECTION
        # Project the newly estimated position (X[0:3]) back onto the Earth's surface.
        X_pos_projected = project_to_ellipsoid(X[:3])
        X[:3] = X_pos_projected # Update state with the constrained position
        
        # Check for convergence
        convergence_error = np.linalg.norm(dX[:3])
        
        if convergence_error < tol:
            break
            
    # Final PDOP calculation
    try:
        if 'H_T_W_H' in locals():
            Q_x = np.linalg.inv(H_T_W_H) 
            pdop_value = np.sqrt(np.trace(Q_x[:3,:3]))
        else:
            pdop_value = float('inf') # Should not happen if loop ran
    except np.linalg.LinAlgError:
        pdop_value = float('inf')

    est_ecef = X[:3]
    lat, lon, alt = ecef_to_lla_m(*est_ecef)
    
    return {
        "status": "converged" if convergence_error < tol else "max_iters",
        "iterations": iteration + 1,
        "ecef_est_m": est_ecef.tolist(),
        "lla_est": {"lat": lat, "lon": lon, "alt_m": alt},
        "clock_bias_est_m": X[3],
        "convergence_error_m": convergence_error,
        "pdop": pdop_value if math.isfinite(pdop_value) else None,
        "history": history
    }
