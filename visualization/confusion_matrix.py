"""Confusion matrix plotting utility for publication-quality heatmaps."""
from pathlib import Path
from typing import List

import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.metrics import confusion_matrix


sns.set_style("whitegrid")


def plot_confusion_matrix(
    y_true,
    y_pred,
    labels: List[str],
    save_path: str | Path,
    title: str,
) -> None:
    """Plot and save a labeled confusion matrix heatmap."""
    cm = confusion_matrix(y_true, y_pred)
    fig, ax = plt.subplots(figsize=(6, 5))
    sns.heatmap(
        cm,
        annot=True,
        fmt="d",
        cmap="Blues",
        xticklabels=labels,
        yticklabels=labels,
        ax=ax,
    )
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Actual")
    ax.set_title(title)
    fig.tight_layout()
    Path(save_path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(save_path, dpi=300)
    plt.close(fig)
