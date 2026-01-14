"""End-to-end training and evaluation entrypoint.

Runs preprocessing, model selection with GridSearchCV, evaluation,
result persistence, and visualization for both datasets.
"""
from pathlib import Path
from typing import Callable, Dict, Tuple

import pandas as pd

from evaluation.inference_time import measure_inference_time
from evaluation.metrics import classification_metrics
from models.knn import build_knn
from models.lightgbm_model import build_lightgbm
from models.logistic_regression import build_logistic_regression
from models.random_forest import build_random_forest
from models.svm import build_svm
from models.xgboost_model import build_xgboost
from preprocessing.preprocess_network_traffic import load_and_preprocess_network_traffic
from preprocessing.preprocess_security_events import load_and_preprocess_security_events
from visualization.confusion_matrix import plot_confusion_matrix
from visualization.feature_importance import plot_feature_importance
from visualization.model_comparison import plot_inference_time, plot_metric_comparison
from visualization.precision_recall_curve import plot_precision_recall_curve
from visualization.roc_curve import plot_roc_curve

RANDOM_STATE = 42
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RESULTS_DIR = BASE_DIR / "results"
VIZ_DIR = BASE_DIR / "visualization"


def _probability_scores(estimator, x_test):
    """Return continuous scores for ROC/PR plots from an estimator.

    Tries `predict_proba` first and falls back to `decision_function`.
    Returns None if neither is available.
    """
    if hasattr(estimator, "predict_proba"):
        try:
            return estimator.predict_proba(x_test)[:, 1]
        except (IndexError, ValueError, AttributeError):
            pass
    if hasattr(estimator, "decision_function"):
        try:
            return estimator.decision_function(x_test)
        except (IndexError, ValueError, AttributeError):
            pass
    return None


def _prepare_models(preprocessor, class_weights: Dict[int, float]) -> Dict[str, object]:
    """Build model search objects keyed by human-readable names."""
    return {
        "RandomForest": build_random_forest(preprocessor, class_weights),
        "XGBoost": build_xgboost(preprocessor, class_weights),
        "LightGBM": build_lightgbm(preprocessor, class_weights),
        "SVM_RBF": build_svm(preprocessor, class_weights),
        "LogisticRegression": build_logistic_regression(preprocessor, class_weights),
        "KNN": build_knn(preprocessor),
    }


def _evaluate_dataset(
    dataset_name: str,
    loader: Callable,
    data_path: Path,
    results_path: Path,
) -> pd.DataFrame:
    """Train, tune, evaluate, and visualize results for a dataset."""
    print(f"\n=== Processing {dataset_name} ===")
    data = loader(data_path)
    models = _prepare_models(data.preprocessor, data.class_weights)

    metrics_rows = []
    results_path.parent.mkdir(parents=True, exist_ok=True)
    VIZ_DIR.mkdir(parents=True, exist_ok=True)

    for model_name, search in models.items():
        print(f"Training {model_name}...")
        search.fit(data.x_train, data.y_train)
        best_model = search.best_estimator_

        y_pred = search.predict(data.x_test)
        y_score = _probability_scores(best_model, data.x_test)

        metrics = classification_metrics(data.y_test, y_pred, y_score)
        inference_time = measure_inference_time(best_model, data.x_test)

        row = {
            "model": model_name,
            **metrics,
            "inference_time_per_sample": inference_time,
            "best_params": search.best_params_,
        }
        metrics_rows.append(row)

        label_names = ["Benign", "Attack"]
        prefix = f"{dataset_name}_{model_name}"

        plot_confusion_matrix(
            data.y_test,
            y_pred,
            labels=label_names,
            save_path=VIZ_DIR / f"{prefix}_confusion_matrix.png",
            title=f"Confusion Matrix - {dataset_name} - {model_name}",
        )

        if y_score is not None:
            plot_roc_curve(
                data.y_test,
                y_score,
                save_path=VIZ_DIR / f"{prefix}_roc_curve.png",
                title=f"ROC Curve - {dataset_name} - {model_name}",
            )
            plot_precision_recall_curve(
                data.y_test,
                y_score,
                save_path=VIZ_DIR / f"{prefix}_pr_curve.png",
                title=f"Precision-Recall - {dataset_name} - {model_name}",
            )

        _ = plot_feature_importance(
            search,
            data.feature_names,
            save_path=VIZ_DIR / f"{prefix}_feature_importance.png",
            title=f"Feature Importance - {dataset_name} - {model_name}",
        )

    results_df = pd.DataFrame(metrics_rows)
    results_df.to_csv(results_path, index=False)
    print(f"Saved results to {results_path}")

    print(results_df[
        [
            "model",
            "accuracy",
            "precision",
            "recall",
            "f1",
            "false_positive_rate",
            "roc_auc",
            "inference_time_per_sample",
        ]
    ].to_string(index=False))

    plot_metric_comparison(
        results_df,
        metric="accuracy",
        save_path=VIZ_DIR / f"{dataset_name}_accuracy_comparison.png",
        title=f"Accuracy Comparison - {dataset_name}",
    )
    plot_metric_comparison(
        results_df,
        metric="f1",
        save_path=VIZ_DIR / f"{dataset_name}_f1_comparison.png",
        title=f"F1 Comparison - {dataset_name}",
    )
    plot_inference_time(
        results_df,
        save_path=VIZ_DIR / f"{dataset_name}_inference_time.png",
        title=f"Inference Time - {dataset_name}",
    )

    return results_df


def main() -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Run the full pipeline for both datasets and return result frames."""
    security_path = DATA_DIR / "cybersecurity_intrusion_data.csv"
    network_path = DATA_DIR / "IoT_Intrusion.csv"

    security_results = _evaluate_dataset(
        dataset_name="security_events",
        loader=load_and_preprocess_security_events,
        data_path=security_path,
        results_path=RESULTS_DIR / "security_events_results.csv",
    )

    network_results = _evaluate_dataset(
        dataset_name="network_traffic",
        loader=load_and_preprocess_network_traffic,
        data_path=network_path,
        results_path=RESULTS_DIR / "network_traffic_results.csv",
    )

    return security_results, network_results


if __name__ == "__main__":
    main()
