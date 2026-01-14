"""XGBoost model pipeline configured for binary anomaly detection."""
from typing import Dict

from xgboost import XGBClassifier
from sklearn.model_selection import GridSearchCV
from sklearn.pipeline import Pipeline

RANDOM_STATE = 42


def _scale_pos_weight(class_weights: Dict[int, float]) -> float:
    if 0 in class_weights and 1 in class_weights:
        return float(class_weights[1] / class_weights[0])
    return 1.0


def build_xgboost(preprocessor, class_weights: Dict[int, float]) -> GridSearchCV:
    """Create an XGBoost pipeline and grid search configured for F1/recall."""
    model = XGBClassifier(
        objective="binary:logistic",
        eval_metric="logloss",
        random_state=RANDOM_STATE,
        n_estimators=300,
        learning_rate=0.1,
        subsample=0.9,
        colsample_bytree=0.9,
        n_jobs=-1,
        scale_pos_weight=_scale_pos_weight(class_weights),
    )

    param_grid = {
        "model__max_depth": [3, 5],
        "model__n_estimators": [200, 400],
        "model__learning_rate": [0.05, 0.1],
        "model__subsample": [0.8, 1.0],
    }

    pipeline = Pipeline(
        steps=[
            ("preprocess", preprocessor),
            ("model", model),
        ]
    )

    search = GridSearchCV(
        estimator=pipeline,
        param_grid=param_grid,
        scoring={"f1": "f1", "recall": "recall", "roc_auc": "roc_auc"},
        refit="f1",
        cv=3,
        n_jobs=-1,
        verbose=0,
    )
    return search
