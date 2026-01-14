"""ROC curve plotting helper."""
from pathlib import Path

import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.metrics import RocCurveDisplay

sns.set_style("whitegrid")


def plot_roc_curve(y_true, y_score, save_path: str | Path, title: str) -> None:
    """Plot and save the ROC curve for a set of predictions."""
    fig, ax = plt.subplots(figsize=(6, 5))
    RocCurveDisplay.from_predictions(y_true, y_score, ax=ax, name="ROC")
    ax.set_title(title)
    fig.tight_layout()
    Path(save_path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(save_path, dpi=300)
    plt.close(fig)
