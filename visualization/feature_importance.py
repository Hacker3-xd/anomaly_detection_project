"""Feature importance plotting for models exposing importances or coefficients."""
from pathlib import Path
from typing import List

import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns

sns.set_style("whitegrid")


def plot_feature_importance(
    model,
    feature_names: List[str],
    save_path: str | Path,
    title: str,
    top_n: int = 20,
) -> bool:
    """Plot feature importance if available.

    Returns True when a plot was saved; False when the estimator doesn't
    expose importances or coefficients.
    """
    estimator = model
    if hasattr(model, "best_estimator_"):
        estimator = model.best_estimator_.named_steps.get("model", model.best_estimator_)
    elif hasattr(model, "named_steps"):
        estimator = model.named_steps.get("model", model)

    importance = None
    if hasattr(estimator, "feature_importances_"):
        importance = estimator.feature_importances_
    elif hasattr(estimator, "coef_"):
        coef = getattr(estimator, "coef_", None)
        if coef is not None:
            importance = np.abs(coef).ravel()

    if importance is None:
        return False

    importance = np.array(importance)
    n_features = len(feature_names)
    aligned = importance[:n_features]

    idx = np.argsort(aligned)[::-1][:top_n]
    selected_importance = aligned[idx]
    selected_features = np.array(feature_names)[idx]

    fig, ax = plt.subplots(figsize=(8, 6))
    sns.barplot(x=selected_importance, y=selected_features, ax=ax, palette="Blues_d")
    ax.set_title(title)
    ax.set_xlabel("Importance")
    ax.set_ylabel("Feature")
    fig.tight_layout()
    Path(save_path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(save_path, dpi=300)
    plt.close(fig)
    return True
