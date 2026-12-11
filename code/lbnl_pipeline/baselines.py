import numpy as np
import pandas as pd

def score_reactive_threshold(df):
    return df["pm_in"].values.astype(float), 35.0

def score_persistence(df):
    return df["pm_in"].values.astype(float), 35.0

def score_moving_average_extrapolation(df, horizon_min=45, ma_window=15):
    pm = df["pm_in"]
    ma = pm.rolling(ma_window, min_periods=1).mean()
    slope = (ma - ma.shift(ma_window)) / ma_window
    forecast = ma + slope * horizon_min
    return forecast.values.astype(float), 35.0

def _rolling_ols_slope_per_home(y, window):
    """Per-home vectorized trailing-OLS slope via fixed-weight convolution.
    y: 1D array for a SINGLE home's time series (no cross-home contamination)."""
    n = len(y)
    w = window
    idx = np.arange(w)
    weights = idx - (w - 1) / 2.0   # sum(weights) == 0
    denom = (weights ** 2).sum()
    y_filled = np.where(np.isnan(y), 0.0, y)
    valid = (~np.isnan(y)).astype(float)
    # weighted sum of y within trailing window ending at each position
    num = np.convolve(y_filled, weights[::-1], mode="full")[:n]
    # count/validity-weighted check: require full window of valid data, else NaN
    validcount = np.convolve(valid, np.ones(w), mode="full")[:n]
    slope = num / denom
    slope[validcount < w] = np.nan
    # positions before a full window has accumulated are also invalid
    slope[:w-1] = np.nan
    return slope

def score_linear_trend_per_home(pm_values, horizon_min=45, window=30):
    slope = _rolling_ols_slope_per_home(pm_values.astype(float), window)
    forecast = pm_values.astype(float) + slope * horizon_min
    return forecast, 35.0
