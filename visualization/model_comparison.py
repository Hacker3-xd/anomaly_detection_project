"""Barplot visualizations to compare model metrics and inference times."""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

sns.set_style("whitegrid")


def plot_metric_comparison(
    results: pd.DataFrame,
    metric: str,
    save_path: str | Path,
    title: str,
) -> None:
    """Plot and save a bar chart comparing a single metric across models."""
    fig, ax = plt.subplots(figsize=(8, 5))
    sns.barplot(x="model", y=metric, data=results, ax=ax, palette="crest")
    ax.set_title(title)
    ax.set_xlabel("Model")
    ax.set_ylabel(metric.title())
    ax.set_xticklabels(ax.get_xticklabels(), rotation=30, ha="right")
    fig.tight_layout()
    Path(save_path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(save_path, dpi=300)
    plt.close(fig)


def plot_inference_time(
    results: pd.DataFrame,
    save_path: str | Path,
    title: str,
) -> None:
    """Plot and save per-sample inference time comparisons across models."""
    fig, ax = plt.subplots(figsize=(8, 5))
    sns.barplot(x="model", y="inference_time_per_sample", data=results, ax=ax, palette="mako")
    ax.set_title(title)
    ax.set_xlabel("Model")
    ax.set_ylabel("Inference Time (s/sample)")
    ax.set_xticklabels(ax.get_xticklabels(), rotation=30, ha="right")
    fig.tight_layout()
    Path(save_path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(save_path, dpi=300)
    plt.close(fig)
