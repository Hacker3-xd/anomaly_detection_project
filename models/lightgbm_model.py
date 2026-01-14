"""LightGBM model pipeline configured for binary anomaly detection."""
from typing import Dict

from lightgbm import LGBMClassifier
from sklearn.model_selection import GridSearchCV
from sklearn.pipeline import Pipeline

RANDOM_STATE = 42


def build_lightgbm(preprocessor, class_weights: Dict[int, float]) -> GridSearchCV:
    """Create a LightGBM pipeline and grid search configured for F1/recall."""
    model = LGBMClassifier(
        objective="binary",
        class_weight=class_weights,
        random_state=RANDOM_STATE,
        n_estimators=300,
        learning_rate=0.1,
        subsample=0.9,
        colsample_bytree=0.9,
        n_jobs=-1,
    )

    param_grid = {
        "model__num_leaves": [31, 63],
        "model__max_depth": [-1, 10],
        "model__learning_rate": [0.05, 0.1],
        "model__n_estimators": [200, 400],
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
