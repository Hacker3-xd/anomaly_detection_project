"""Logistic Regression model pipeline for baseline classification."""
from typing import Dict

from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV
from sklearn.pipeline import Pipeline

RANDOM_STATE = 42


def build_logistic_regression(preprocessor, class_weights: Dict[int, float]) -> GridSearchCV:
    """Create a Logistic Regression pipeline tuned via GridSearchCV."""
    model = LogisticRegression(
        max_iter=1000,
        class_weight=class_weights,
        solver="lbfgs",
        n_jobs=-1,
    )

    param_grid = {
        "model__C": [0.1, 1.0, 10.0],
        "model__penalty": ["l2"],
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
