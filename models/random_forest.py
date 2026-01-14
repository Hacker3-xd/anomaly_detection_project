"""Random Forest model with GridSearchCV for binary classification."""
from typing import Dict

from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import GridSearchCV
from sklearn.pipeline import Pipeline


RANDOM_STATE = 42


def build_random_forest(preprocessor, class_weights: Dict[int, float]) -> GridSearchCV:
    """Create a tuned RandomForest pipeline wrapped in GridSearchCV."""
    model = RandomForestClassifier(
        n_estimators=200,
        class_weight=class_weights,
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )

    param_grid = {
        "model__n_estimators": [150, 300],
        "model__max_depth": [None, 12, 24],
        "model__max_features": ["sqrt", "log2"],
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
