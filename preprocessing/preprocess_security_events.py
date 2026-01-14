"""Preprocessing for security event/session logs.

Cleans records, encodes categorical features, scales numerics, extracts
inter-arrival times, performs time-aware train/test split, and computes
class weights for imbalance handling.
"""
from pathlib import Path
from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.utils.class_weight import compute_class_weight

RANDOM_STATE = 42
TARGET_COLUMN = "attack_detected"


@dataclass
class PreprocessedData:
    """Container for preprocessed splits and artifacts for modeling."""
    x_train: pd.DataFrame
    x_test: pd.DataFrame
    y_train: pd.Series
    y_test: pd.Series
    preprocessor: ColumnTransformer
    class_weights: dict
    feature_names: List[str]


def _coerce_binary_target(series: pd.Series) -> pd.Series:  # pylint: disable=pointless-string-statement
    """Map heterogeneous labels to {0, 1} and drop invalid/unmapped rows."""
    mapping = {
        "yes": 1,
        "attack": 1,
        "attacked": 1,
        "malicious": 1,
        "true": 1,
        "1": 1,
        "no": 0,
        "benign": 0,
        "normal": 0,
        "false": 0,
        "0": 0,
    }
    lowered = series.astype(str).str.lower().str.strip()
    mapped = lowered.map(mapping)
    numeric_mask = series.apply(lambda v: v in (0, 1, True, False))
    if numeric_mask.any():
        mapped.loc[numeric_mask] = series[numeric_mask].astype(int)
    return mapped.dropna().astype(int)


def _find_time_column(df: pd.DataFrame) -> Optional[str]:
    """Best-effort detection of a timestamp-like column name."""
    candidates = [
        c
        for c in df.columns
        if "time" in c.lower() or "timestamp" in c.lower() or "date" in c.lower()
    ]
    return candidates[0] if candidates else None


def _clean_dataframe(df: pd.DataFrame, target_col: str) -> pd.DataFrame:
    """Basic cleaning: duplicates, infs→NaN, target coercion and non-null filtering."""
    df = df.copy()
    if target_col not in df.columns:
        raise ValueError(f"Target column '{target_col}' not found in dataset.")
    df = df.replace([np.inf, -np.inf], np.nan)
    df = df.drop_duplicates()
    target = _coerce_binary_target(df[target_col])
    df = df.loc[target.index]
    df[target_col] = target
    df = df.dropna(subset=[target_col])
    return df


def _build_preprocessor(df: pd.DataFrame, target_col: str) -> Tuple[ColumnTransformer, List[str]]:
    """Create a ColumnTransformer for numeric/categorical pipelines and get names."""
    feature_df = df.drop(columns=[target_col])
    cat_cols = [c for c in feature_df.columns if feature_df[c].dtype == "object"]
    num_cols = [c for c in feature_df.columns if c not in cat_cols]

    numeric_transformer = [
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ]
    categorical_transformer = [
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encoder", OneHotEncoder(handle_unknown="ignore")),
    ]

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", Pipeline(numeric_transformer), num_cols),
            ("cat", Pipeline(categorical_transformer), cat_cols),
        ],
        remainder="drop",
    )

    dummy_fit = preprocessor.fit(feature_df, df[target_col])
    feature_names = list(dummy_fit.get_feature_names_out())
    return preprocessor, feature_names


# Lazy import to avoid circular dependency in type hints
from sklearn.pipeline import Pipeline  # noqa: E402  pylint: disable=C0411,C0413


def _time_aware_split(
    x_data: pd.DataFrame, y: pd.Series, time_column: Optional[str]
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """Sort by time if available, else do a stratified random split."""
    if time_column and time_column in x_data.columns:
        sortable = pd.to_datetime(x_data[time_column], errors="coerce")
        x_data = x_data.assign(_ts=sortable)
        sorted_idx = x_data.sort_values("_ts").index
        x_data = x_data.loc[sorted_idx].drop(columns=["_ts"])
        y = y.loc[sorted_idx]
        split_idx = int(len(x_data) * 0.8)
        return (
            x_data.iloc[:split_idx],
            x_data.iloc[split_idx:],
            y.iloc[:split_idx],
            y.iloc[split_idx:],
        )
    return train_test_split(
        x_data,
        y,
        test_size=0.2,
        stratify=y,
        random_state=RANDOM_STATE,
    )


def _add_inter_arrival(df: pd.DataFrame, time_column: Optional[str]) -> pd.DataFrame:
    """Append an `inter_arrival_time` feature derived from consecutive timestamps."""
    if time_column and time_column in df.columns:
        ts = pd.to_datetime(df[time_column], errors="coerce")
        inter = ts.diff().dt.total_seconds().fillna(0)
        df = df.copy()
        df["inter_arrival_time"] = inter
    return df


def load_and_preprocess_security_events(data_path: str | Path) -> PreprocessedData:
    """Load CSV and return cleaned, encoded, scaled splits with artifacts."""
    path = Path(data_path)
    if not path.exists():
        raise FileNotFoundError(f"Data file not found: {path}")

    df = pd.read_csv(path)
    df = _clean_dataframe(df, TARGET_COLUMN)
    time_column = _find_time_column(df)
    df = _add_inter_arrival(df, time_column)

    x_features = df.drop(columns=[TARGET_COLUMN])
    y = df[TARGET_COLUMN]

    preprocessor, feature_names = _build_preprocessor(df, TARGET_COLUMN)
    x_train, x_test, y_train, y_test = _time_aware_split(x_features, y, time_column)

    classes = np.unique(y_train)
    weights = compute_class_weight(class_weight="balanced", classes=classes, y=y_train)
    class_weights = {cls: wt for cls, wt in zip(classes, weights)}

    return PreprocessedData(
        x_train=x_train,
        x_test=x_test,
        y_train=y_train,
        y_test=y_test,
        preprocessor=preprocessor,
        class_weights=class_weights,
        feature_names=feature_names,
    )
