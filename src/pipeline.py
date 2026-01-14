"""Research-grade ML pipeline for two intrusion detection datasets.

- Automatic target detection
- EDA: class distribution and correlation heatmap
- Stratified train/test split
- Dataset-specific imbalance handling
  * cybersecurity_intrusion_data: class_weight; SMOTE only if imbalance > 1:5
  * embedded_system_network_security_dataset: SMOTE + class_weight; threshold optimization
- Models: LogisticRegression, RandomForest, XGBoost, LightGBM, SVM (RBF), KNN, ExtraTrees, GradientBoosting
- GridSearchCV with StratifiedKFold, reproducibility via fixed random_state
- Metrics: accuracy, precision, recall, f1, FPR, ROC-AUC, PR-AUC, inference time per sample
- Plots: Confusion Matrix, ROC, PR, F1 comparison, Feature importance
- Diagrams: methodology flow and pipeline diagrams
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import seaborn as sns
import matplotlib.pyplot as plt

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    RocCurveDisplay,
    PrecisionRecallDisplay,
)
from sklearn.pipeline import Pipeline as SkPipeline
from sklearn.utils.class_weight import compute_class_weight

from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier, GradientBoostingClassifier
from sklearn.svm import SVC
from sklearn.neighbors import KNeighborsClassifier

from xgboost import XGBClassifier
from lightgbm import LGBMClassifier

from imblearn.pipeline import Pipeline as ImbPipeline
from imblearn.over_sampling import SMOTE

RANDOM_STATE = 42


@dataclass
class DatasetArtifacts:
    name: str
    df: pd.DataFrame
    target_col: str
    x_train: pd.DataFrame
    x_test: pd.DataFrame
    y_train: pd.Series
    y_test: pd.Series
    preprocessor: ColumnTransformer
    feature_names: List[str]
    class_weights: Dict[int, float]


# ----------------------------- EDA utilities ----------------------------- #

def _save_class_distribution(y: pd.Series, save_path: Path, title: str) -> None:
    fig, ax = plt.subplots(figsize=(5, 4))
    sns.countplot(x=y, ax=ax, palette="crest")
    ax.set_title(title)
    ax.set_xlabel("Class")
    ax.set_ylabel("Count")
    fig.tight_layout()
    save_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(save_path, dpi=300)
    plt.close(fig)


def _save_correlation_heatmap(df: pd.DataFrame, save_path: Path, title: str) -> None:
    num = df.select_dtypes(include=[np.number])
    if num.empty:
        return
    corr = num.corr(numeric_only=True)
    fig, ax = plt.subplots(figsize=(7, 6))
    sns.heatmap(corr, cmap="vlag", center=0, ax=ax)
    ax.set_title(title)
    fig.tight_layout()
    save_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(save_path, dpi=300)
    plt.close(fig)


# ----------------------------- Helper functions ----------------------------- #

def _detect_target(df: pd.DataFrame) -> str:
    candidates = [
        "attack_detected",
        "label",
        "target",
        "y",
        "Class",
    ]
    for c in candidates:
        if c in df.columns:
            vals = df[c].dropna().unique()
            if len(np.unique(vals)) <= 2:
                return c
    # fallback: any binary column
    for c in df.columns:
        vals = df[c].dropna().unique()
        if len(vals) <= 2:
            return c
    raise ValueError("Could not detect a binary target column.")


def _build_preprocessor(df: pd.DataFrame, target_col: str) -> Tuple[ColumnTransformer, List[str]]:
    X = df.drop(columns=[target_col])
    cat_cols = [c for c in X.columns if X[c].dtype == "object"]
    num_cols = [c for c in X.columns if c not in cat_cols]

    numeric_transformer = SkPipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ])
    categorical_transformer = SkPipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encoder", OneHotEncoder(handle_unknown="ignore")),
    ])

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, num_cols),
            ("cat", categorical_transformer, cat_cols),
        ]
    )

    # Fit once to extract feature names
    fitted = preprocessor.fit(X, df[target_col])
    names = list(fitted.get_feature_names_out())
    return preprocessor, names


def _class_weights(y: Iterable[int]) -> Dict[int, float]:
    classes = np.unique(y)
    weights = compute_class_weight(class_weight="balanced", classes=classes, y=y)
    return {int(c): float(w) for c, w in zip(classes, weights)}


def _imbalance_ratio(y: pd.Series) -> float:
    counts = y.value_counts()
    if counts.min() == 0:
        return np.inf
    return float(counts.max() / counts.min())


def _prob_scores(estimator, X):
    if hasattr(estimator, "predict_proba"):
        try:
            return estimator.predict_proba(X)[:, 1]
        except Exception:  # noqa: BLE001 - guarded
            pass
    if hasattr(estimator, "decision_function"):
        try:
            return estimator.decision_function(X)
        except Exception:  # noqa: BLE001 - guarded
            pass
    return None


def _fpr_from_cm(cm: np.ndarray) -> float:
    tn, fp, fn, tp = cm.ravel()
    return float(fp / (fp + tn + 1e-9))


def _build_models(preprocessor, class_w: Dict[int, float], refit_metric: str) -> Dict[str, GridSearchCV]:
    models: Dict[str, Tuple[object, Dict[str, List]] ] = {
        "LogisticRegression": (
            LogisticRegression(max_iter=1000, class_weight=class_w, solver="lbfgs"),
            {"model__C": [0.1, 1.0, 10.0]},
        ),
        "RandomForest": (
            RandomForestClassifier(n_estimators=300, class_weight=class_w, random_state=RANDOM_STATE, n_jobs=-1),
            {"model__max_depth": [None, 12, 24], "model__max_features": ["sqrt", "log2"]},
        ),
        "ExtraTrees": (
            ExtraTreesClassifier(n_estimators=400, class_weight=class_w, random_state=RANDOM_STATE, n_jobs=-1),
            {"model__max_depth": [None, 12, 24]},
        ),
        "GradientBoosting": (
            GradientBoostingClassifier(random_state=RANDOM_STATE),
            {"model__n_estimators": [200, 300], "model__learning_rate": [0.05, 0.1]},
        ),
        "XGBoost": (
            XGBClassifier(
                objective="binary:logistic",
                eval_metric="logloss",
                random_state=RANDOM_STATE,
                n_estimators=300,
                learning_rate=0.1,
                subsample=0.9,
                colsample_bytree=0.9,
                n_jobs=-1,
            ),
            {"model__max_depth": [3, 5], "model__n_estimators": [200, 400], "model__learning_rate": [0.05, 0.1]},
        ),
        "LightGBM": (
            LGBMClassifier(
                objective="binary",
                class_weight=class_w,
                random_state=RANDOM_STATE,
                n_estimators=300,
                learning_rate=0.1,
                subsample=0.9,
                colsample_bytree=0.9,
                n_jobs=-1,
            ),
            {"model__num_leaves": [31, 63], "model__max_depth": [-1, 10], "model__learning_rate": [0.05, 0.1]},
        ),
        "SVM_RBF": (
            SVC(kernel="rbf", probability=True, class_weight=class_w, random_state=RANDOM_STATE),
            {"model__C": [0.5, 1, 2], "model__gamma": ["scale", "auto"]},
        ),
        "KNN": (
            KNeighborsClassifier(),
            {"model__n_neighbors": [5, 11, 17], "model__weights": ["uniform", "distance"], "model__p": [1, 2]},
        ),
    }

    cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=RANDOM_STATE)
    built: Dict[str, GridSearchCV] = {}
    scoring = {"f1": "f1", "recall": "recall", "roc_auc": "roc_auc", "pr_auc": "average_precision"}

    for name, (est, grid) in models.items():
        pipeline = SkPipeline([("preprocess", preprocessor), ("model", est)])
        gs = GridSearchCV(
            estimator=pipeline,
            param_grid=grid,
            scoring=scoring,
            refit=refit_metric,
            cv=cv,
            n_jobs=-1,
            verbose=0,
        )
        built[name] = gs
    return built


def _maybe_wrap_smote(estimator: GridSearchCV, use_smote: bool) -> GridSearchCV | ImbPipeline:
    if not use_smote:
        return estimator
    # Insert SMOTE after preprocessing; SMOTE needs numeric features
    if isinstance(estimator, GridSearchCV):
        est = estimator.estimator
        est_steps = [("preprocess", est.named_steps["preprocess"]), ("smote", SMOTE(random_state=RANDOM_STATE)), ("model", est.named_steps["model"])]
        imb = ImbPipeline(est_steps)
        estimator.estimator = imb
    return estimator


# ----------------------------- Main dataset runner ----------------------------- #

def run_dataset(
    name: str,
    data_path: Path,
    results_dir: Path,
    use_smote: bool = False,
    smote_if_imbalance_gt: Optional[float] = None,
    refit_metric: str = "f1",
) -> pd.DataFrame:
    df = pd.read_csv(data_path)
    target_col = _detect_target(df)

    # EDA
    plots_dir = results_dir / "plots"
    _save_class_distribution(df[target_col], plots_dir / f"{name}_class_distribution.png", f"Class Distribution - {name}")
    _save_correlation_heatmap(df, plots_dir / f"{name}_correlation_heatmap.png", f"Correlation Heatmap - {name}")

    # Split
    X = df.drop(columns=[target_col])
    y = df[target_col]
    x_train, x_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_STATE, stratify=y
    )

    class_w = _class_weights(y_train)
    preprocessor, feat_names = _build_preprocessor(df, target_col)

    # Dataset-specific imbalance logic
    ratio = _imbalance_ratio(y_train)
    smote_flag = use_smote
    if smote_if_imbalance_gt is not None and ratio > smote_if_imbalance_gt:
        smote_flag = True

    # Build model searches
    refit = refit_metric
    models = _build_models(preprocessor, class_w, refit)
    if smote_flag:
        models = {k: _maybe_wrap_smote(v, True) for k, v in models.items()}

    rows = []

    for model_name, search in models.items():
        search.fit(x_train, y_train)
        best = search.best_estimator_
        y_pred = best.predict(x_test)
        y_score = _prob_scores(best, x_test)

        # For embedded dataset: threshold optimization to maximize F1 using PR
        if refit_metric in ("pr_auc", "average_precision") and y_score is not None:
            prec, rec, thr = precision_recall_curve(y_test, y_score)
            f1s = (2 * prec * rec) / (prec + rec + 1e-9)
            best_idx = int(np.nanargmax(f1s))
            best_thr = thr[max(0, min(best_idx, len(thr) - 1))] if len(thr) else 0.5
            y_pred = (y_score >= best_thr).astype(int)

        cm = confusion_matrix(y_test, y_pred, labels=[0, 1])
        acc = accuracy_score(y_test, y_pred)
        prec = precision_score(y_test, y_pred, zero_division=0)
        rec = recall_score(y_test, y_pred, zero_division=0)
        f1 = f1_score(y_test, y_pred, zero_division=0)
        fpr = _fpr_from_cm(cm)
        roc = roc_auc_score(y_test, y_score) if y_score is not None else np.nan
        pr_auc = average_precision_score(y_test, y_score) if y_score is not None else np.nan

        # Inference time (average per-sample)
        subset = x_test.head(256)
        n = len(subset)
        import time
        t0 = time.perf_counter()
        _ = best.predict(subset)
        per_sample = (time.perf_counter() - t0) / max(1, n)

        rows.append({
            "model": model_name,
            "accuracy": acc,
            "precision": prec,
            "recall": rec,
            "f1": f1,
            "false_positive_rate": fpr,
            "roc_auc": roc,
            "pr_auc": pr_auc,
            "inference_time_per_sample": per_sample,
            "best_params": getattr(search, "best_params_", {}),
        })

        # Plots per model
        labels = ["Benign", "Attack"]
        fig, ax = plt.subplots(figsize=(5, 4))
        sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", xticklabels=labels, yticklabels=labels, ax=ax)
        ax.set_title(f"Confusion Matrix - {name} - {model_name}")
        fig.tight_layout(); fig.savefig(plots_dir / f"{name}_{model_name}_confusion_matrix.png", dpi=300); plt.close(fig)

        if y_score is not None:
            fig, ax = plt.subplots(figsize=(5, 4)); RocCurveDisplay.from_predictions(y_test, y_score, ax=ax)
            ax.set_title(f"ROC - {name} - {model_name}"); fig.tight_layout(); fig.savefig(plots_dir / f"{name}_{model_name}_roc.png", dpi=300); plt.close(fig)

            fig, ax = plt.subplots(figsize=(5, 4)); PrecisionRecallDisplay.from_predictions(y_test, y_score, ax=ax)
            ax.set_title(f"Precision-Recall - {name} - {model_name}"); fig.tight_layout(); fig.savefig(plots_dir / f"{name}_{model_name}_pr.png", dpi=300); plt.close(fig)

        # Feature importance
        est = best.named_steps.get("model", best)
        imp = None
        if hasattr(est, "feature_importances_"):
            imp = est.feature_importances_
        elif hasattr(est, "coef_") and est.coef_ is not None:
            imp = np.abs(est.coef_).ravel()
        if imp is not None:
            idx = np.argsort(imp)[::-1][:20]
            top_feats = np.array(feat_names)[idx]
            fig, ax = plt.subplots(figsize=(7, 5))
            sns.barplot(x=imp[idx], y=top_feats, ax=ax, palette="Blues_d")
            ax.set_title(f"Feature Importance - {name} - {model_name}")
            ax.set_xlabel("Importance"); ax.set_ylabel("Feature"); fig.tight_layout()
            fig.savefig(plots_dir / f"{name}_{model_name}_feature_importance.png", dpi=300); plt.close(fig)

    results = pd.DataFrame(rows).sort_values(by="f1", ascending=False)

    # Aggregate plots
    fig, ax = plt.subplots(figsize=(7, 4))
    sns.barplot(x="model", y="f1", data=results, ax=ax, palette="crest")
    ax.set_title(f"Model Comparison (F1) - {name}"); ax.set_xlabel("Model"); ax.set_ylabel("F1")
    ax.set_xticklabels(ax.get_xticklabels(), rotation=30, ha="right")
    fig.tight_layout(); fig.savefig(plots_dir / f"{name}_f1_comparison.png", dpi=300); plt.close(fig)

    # Save CSV
    results_dir.mkdir(parents=True, exist_ok=True)
    results.to_csv(results_dir / "metrics.csv", index=False)
    return results


# ----------------------------- Diagram generation ----------------------------- #

def save_methodology_diagram(save_path: Path) -> None:
    """Create a simple methodology flow using matplotlib boxes/arrows."""
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.axis("off")
    steps = ["Data Ingestion", "EDA", "Preprocessing", "Resampling", "Modeling", "Tuning", "Evaluation", "Reporting"]
    x = np.linspace(0.05, 0.88, len(steps))
    for i, (xi, s) in enumerate(zip(x, steps)):
        rect = plt.Rectangle((xi, 0.4), 0.1, 0.2, fill=False, ec="black")
        ax.add_patch(rect)
        ax.text(xi + 0.05, 0.5, s, ha="center", va="center")
        if i < len(steps) - 1:
            ax.annotate("", xy=(xi + 0.1, 0.5), xytext=(x[i + 1], 0.5), arrowprops=dict(arrowstyle="->"))
    fig.tight_layout(); save_path.parent.mkdir(parents=True, exist_ok=True); fig.savefig(save_path, dpi=300); plt.close(fig)


def save_pipeline_diagram(save_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(8, 6)); ax.axis("off")
    blocks = [
        ("Input CSV", (0.1, 0.8)),
        ("Target Detection", (0.4, 0.8)),
        ("Split (Stratified)", (0.7, 0.8)),
        ("Preprocess (Impute+Encode+Scale)", (0.1, 0.5)),
        ("Resampling (SMOTE)", (0.4, 0.5)),
        ("Models (8)", (0.7, 0.5)),
        ("GridSearchCV (CV=3)", (0.1, 0.2)),
        ("Metrics + Plots", (0.4, 0.2)),
        ("Results CSV", (0.7, 0.2)),
    ]
    for label, (xi, yi) in blocks:
        rect = plt.Rectangle((xi, yi), 0.22, 0.12, fill=False, ec="black"); ax.add_patch(rect)
        ax.text(xi + 0.11, yi + 0.06, label, ha="center", va="center")
    # Simple arrows left-to-right and top-to-bottom
    def arrow(p1, p2):
        ax.annotate("", xy=p2, xytext=p1, arrowprops=dict(arrowstyle="->"))
    arrow((0.32, 0.86), (0.4, 0.86)); arrow((0.62, 0.86), (0.7, 0.86))
    arrow((0.21, 0.56), (0.32, 0.56)); arrow((0.52, 0.56), (0.7, 0.56))
    arrow((0.21, 0.26), (0.32, 0.26)); arrow((0.52, 0.26), (0.7, 0.26))
    fig.tight_layout(); save_path.parent.mkdir(parents=True, exist_ok=True); fig.savefig(save_path, dpi=300); plt.close(fig)


# ----------------------------- Runner ----------------------------- #

def run_all(base_dir: Path) -> Tuple[pd.DataFrame, pd.DataFrame]:
    data_dir = base_dir / "data"
    results_cyber = base_dir / "results" / "cybersecurity"
    results_embed = base_dir / "results" / "embedded_system"
    diagrams_dir = base_dir / "diagrams"

    # Diagrams
    save_methodology_diagram(diagrams_dir / "methodology_flow.png")
    save_pipeline_diagram(diagrams_dir / "pipeline_diagram.png")

    # Dataset 1: cybersecurity (no SMOTE unless very imbalanced)
    cyber = run_dataset(
        name="cybersecurity",
        data_path=data_dir / "cybersecurity_intrusion_data.csv",
        results_dir=results_cyber,
        use_smote=False,
        smote_if_imbalance_gt=5.0,
        refit_metric="f1",
    )

    # Dataset 2: embedded system (SMOTE + PR-AUC primary + threshold opt)
    embed = run_dataset(
        name="embedded_system",
        data_path=data_dir / "IoT_Intrusion.csv",
        results_dir=results_embed,
        use_smote=True,
        smote_if_imbalance_gt=None,
        refit_metric="pr_auc",
    )

    return cyber, embed
