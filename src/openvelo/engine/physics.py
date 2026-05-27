"""Cycling physics — virtual speed calculation from power and gradient.

Standard cycling power equation:
  P_total = P_gravity + P_rolling + P_aero

  P_gravity = m * g * sin(θ) * v
  P_rolling = Crr * m * g * cos(θ) * v
  P_aero    = 0.5 * ρ * CdA * v³

Where θ = arctan(grade_pct / 100), v = speed in m/s.

Given power and gradient, solve for speed via Newton-Raphson iteration.
"""

import math
from dataclasses import dataclass


@dataclass
class RiderParams:
    """Rider and environmental parameters."""

    weight_kg: float = 75.0  # rider + bike weight
    ftp: int = 200  # for reference
    crr: float = 0.004  # rolling resistance coefficient (road tire ~0.004)
    cda: float = 0.35  # drag coefficient * frontal area (m²)
    rho: float = 1.225  # air density (kg/m³, sea level)
    drivetrain_efficiency: float = 0.97  # 97% efficient drivetrain


# Constants
G = 9.80665  # gravity (m/s²)


def grade_to_angle(grade_pct: float) -> float:
    """Convert grade percentage to radians."""
    return math.atan(grade_pct / 100.0)


def required_power(speed_ms: float, grade_pct: float, params: RiderParams) -> float:
    """Calculate power required to maintain speed_ms at given grade.

    Returns power in watts (at the wheel — before drivetrain loss).
    """
    theta = grade_to_angle(grade_pct)
    cos_t = math.cos(theta)
    sin_t = math.sin(theta)
    mass = params.weight_kg
    v = speed_ms

    # Gravity
    p_gravity = mass * G * sin_t * v

    # Rolling resistance
    p_rolling = params.crr * mass * G * cos_t * v

    # Aerodynamic drag
    p_aero = 0.5 * params.cda * params.rho * v * v * v

    return p_gravity + p_rolling + p_aero


def speed_from_power(power_watts: float, grade_pct: float, params: RiderParams) -> float:
    """Calculate speed (m/s) given power output at a given grade.

    Uses Newton-Raphson method to solve the cubic speed-power equation.
    Converges in ~4 iterations.
    Returns 0.0 if grade is steep enough that terminal speed is near zero.
    """
    if power_watts <= 0:
        return 0.0

    # Effective power at wheel
    p_wheel = power_watts * params.drivetrain_efficiency

    # Initial guess — assume flat ground, solve cubic: P = 0.5 * CdA * rho * v³
    # v0 = (2P / (CdA * rho))^(1/3)
    try:
        v = math.pow((2.0 * p_wheel) / (params.cda * params.rho), 1.0 / 3.0)
    except (ValueError, ZeroDivisionError):
        v = 5.0  # fallback guess

    # Clamp to reasonable speeds
    v = max(0.5, min(v, 25.0))  # 1.8–90 km/h

    theta = grade_to_angle(grade_pct)
    cos_t = math.cos(theta)
    sin_t = math.sin(theta)
    mass = params.weight_kg

    # Newton-Raphson: v_{n+1} = v_n - f(v_n) / f'(v_n)
    # f(v) = P_required(v) - P_target
    # f'(v) = mg*sin(θ) + Crr*mg*cos(θ) + 1.5*CdA*ρ*v²
    for _ in range(10):
        # Required power at current speed guess
        p_grav = mass * G * sin_t * v
        p_roll = params.crr * mass * G * cos_t * v
        p_aero = 0.5 * params.cda * params.rho * v * v * v
        p_req = p_grav + p_roll + p_aero

        error = p_req - p_wheel

        # Derivative of power wrt speed
        dp_dv = (
            mass * G * sin_t
            + params.crr * mass * G * cos_t
            + 1.5 * params.cda * params.rho * v * v
        )

        if abs(dp_dv) < 1e-10:
            break

        v_new = v - error / dp_dv

        # Dampen large steps (don't jump more than 50%)
        if v_new < 0.5 * v:
            v_new = 0.5 * v
        elif v_new > 1.5 * v:
            v_new = 1.5 * v

        if abs(v_new - v) < 0.01:  # converged to 0.01 m/s
            v = v_new
            break

        v = max(0.0, v_new)

    return max(0.0, v)


def speed_to_kmh(speed_ms: float) -> float:
    """Convert m/s to km/h."""
    return speed_ms * 3.6


def kmh_to_speed(kmh: float) -> float:
    """Convert km/h to m/s."""
    return kmh / 3.6
