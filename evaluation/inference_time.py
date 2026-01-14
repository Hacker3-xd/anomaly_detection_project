"""Inference-time measurement utilities.

This module provides a helper to measure average per-sample
prediction latency for trained estimators in a reproducible way.
"""
import time
from typing import Union

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator


def measure_inference_time(
    model: BaseEstimator,
    x_data: Union[pd.DataFrame, np.ndarray],
    max_samples: int = 256,
) -> float:
    """Return average inference time per sample (seconds).

    Parameters
    - model: Trained estimator supporting `.predict`.
    - x_data: Evaluation features (DataFrame or ndarray).
    - max_samples: Cap the number of samples to stabilize measurement.
    """
    if isinstance(x_data, pd.DataFrame):
        x_slice = x_data.head(max_samples)
    else:
        x_slice = x_data[:max_samples]

    n_samples = len(x_slice)
    if n_samples == 0:
        return float("nan")

    start = time.perf_counter()
    _ = model.predict(x_slice)
    elapsed = time.perf_counter() - start
    return elapsed / n_samples
