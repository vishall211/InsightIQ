"""Shared UTC conversion for uploaded calendar dates."""

from datetime import date

import numpy as np
import pandas as pd


def parse_dates(series: pd.Series) -> pd.Series:
    """Accept date objects and text without guessing a unit for raw numbers."""
    if pd.api.types.is_datetime64_any_dtype(series.dtype):
        return pd.to_datetime(series, errors="coerce", utc=True)
    if pd.api.types.infer_dtype(series, skipna=True) != "string":
        valid = series.map(lambda value: isinstance(value, (str, date, np.datetime64)))
        series = series.astype(object).where(valid, None)
    return pd.to_datetime(series, errors="coerce", format="mixed", utc=True)
