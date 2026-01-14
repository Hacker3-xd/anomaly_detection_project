"""Precision–Recall curve plotting helper."""
from pathlib import Path

import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.metrics import PrecisionRecallDisplay

sns.set_style("whitegrid")


def plot_precision_recall_curve(
    y_true,
    y_score,
    save_path: str | Path,
    title: str,
) -> None:
    """Plot and save the Precision–Recall curve for a set of predictions."""
    fig, ax = plt.subplots(figsize=(6, 5))
    PrecisionRecallDisplay.from_predictions(y_true, y_score, ax=ax, name="PR")
    ax.set_title(title)
    fig.tight_layout()
    Path(save_path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(save_path, dpi=300)
    plt.close(fig)
