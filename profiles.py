"""Synthetic hourly wind and PV profiles (fixed seeds, reproducible)."""
import numpy as np

WIND_MW, PV_MWP = 15.0, 10.0


def power_curve(v):
    """Generic 3 MW-class turbine curve, normalised: cut-in 3, rated 12, cut-out 25 m/s."""
    p = np.clip((v ** 3 - 3 ** 3) / (12 ** 3 - 3 ** 3), 0, 1)
    p[(v < 3) | (v > 25)] = 0.0
    return p


def make_profiles(seed=7, days=365, wind_mean=7.5):
    rng = np.random.default_rng(seed)
    H = days * 24
    t = np.arange(H); d = t // 24; h = t % 24
    # wind: AR(1) Gaussian process mapped to a Weibull(k=2) marginal, seasonal and diurnal modulation
    z = np.zeros(H); e = rng.normal(0, np.sqrt(1 - 0.95 ** 2), H)
    for i in range(1, H):
        z[i] = 0.95 * z[i - 1] + e[i]
    from scipy.stats import norm
    u = norm.cdf(z)
    k = 2.0
    season = 1 + 0.18 * np.cos(2 * np.pi * (d - 15) / 365)
    diurnal = 1 + 0.06 * np.cos(2 * np.pi * (h - 15) / 24)
    lam = wind_mean / 0.8862 * season * diurnal          # Weibull scale; mean = lam*Gamma(1.5)
    v = lam * (-np.log(1 - np.clip(u, 1e-9, 1 - 1e-9))) ** (1 / k)
    wind = WIND_MW * 1000 * power_curve(v) * 0.97        # kW, 3 % electrical losses
    # PV
    daylen = 12 + 3.5 * np.cos(2 * np.pi * (d - 172) / 365)
    x = (h + 0.5 - (12 - daylen / 2)) / daylen
    bell = np.where((x > 0) & (x < 1), np.sin(np.pi * np.clip(x, 0, 1)) ** 1.5, 0.0)
    peak = 0.75 + 0.25 * np.cos(2 * np.pi * (d - 172) / 365)
    cloud = np.clip(1 - 0.55 * rng.beta(1.2, 1.8, days), 0.1, 1.0)
    pv = PV_MWP * 1000 * bell * peak * cloud[d] * 0.85   # kW, 15 % system losses
    return dict(wind=wind, pv=pv, ren=wind + pv, v=v, hour=h, day=d, H=H)
