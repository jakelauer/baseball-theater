"""BT's batted-ball model (the 3D replay prototype's flyBall, ported): gravity, drag and backspin lift with
Alan Nathan's coefficients, with backspin fitted so the ball's ground-level range is MLB's distance.
Sidespin is fitted too when a measured catch direction is given. Everything here is MODELLED.
"""
import numpy as np

MPH = 5280 / 3600; G = 32.174; BALL_R_FT = (9.125 / (2 * np.pi)) / 12


def k_per_ft(rho):
    area = np.pi * (BALL_R_FT * 0.3048) ** 2; mass = 5.125 * 0.0283495
    return rho * area / (2 * mass) * 0.3048


def fly(start, speed_mph, launch_deg, spray_deg, spin_rpm, rho=1.19, side_rpm=0.0, t_max=12.0, dt=0.002):
    K = k_per_ft(rho); la, sp = np.radians(launch_deg), np.radians(spray_deg); v0 = speed_mph * MPH
    p = np.array(start, float); v = v0 * np.array([np.cos(la) * np.sin(sp), np.cos(la) * np.cos(sp), np.sin(la)])
    tot = np.hypot(spin_rpm, side_rpm); cd = 0.3008 + 0.0292 * tot / 1000; tau = 25 * 146.7 / v0
    pts = [(0.0, *p)]; t = 0.0
    while p[2] > 0 and t < t_max:
        sv = np.linalg.norm(v); vh = np.hypot(v[0], v[1])
        decay = np.exp(-t / tau)
        Sb = BALL_R_FT * abs(spin_rpm) * 2 * np.pi / 60 * decay / sv; clb = np.sign(spin_rpm) * 1.12 * Sb / (0.583 + 2.333 * Sb)
        Ss = BALL_R_FT * abs(side_rpm) * 2 * np.pi / 60 * decay / sv; cls = np.sign(side_rpm) * 1.12 * Ss / (0.583 + 2.333 * Ss)
        lift = np.array([-v[2] * v[0] / vh, -v[2] * v[1] / vh, vh])          # up, at right angles to the velocity
        side = np.array([v[1] / vh, -v[0] / vh, 0.0]) * sv                    # horizontal, to the right of the velocity
        a = -K * cd * sv * v + K * clb * sv * lift + K * cls * sv * side + np.array([0, 0, -G])
        v = v + a * dt; p = p + v * dt; t += dt
        pts.append((t, *p))
    return np.array(pts)


def fit_backspin(start, speed_mph, launch_deg, spray_deg, target_ft, rho=1.19):
    lo, hi = 0.0, 5000.0
    rng = lambda s: np.hypot(*fly(start, speed_mph, launch_deg, spray_deg, s, rho)[-1, 1:3])
    for _ in range(40):
        mid = (lo + hi) / 2
        if rng(mid) < target_ft: lo = mid
        else: hi = mid
    return (lo + hi) / 2
