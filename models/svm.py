"""Support Vector Machine (RBF) model with GridSearchCV wrapper."""
from typing import Dict

from sklearn.model_selection import GridSearchCV
from sklearn.pipeline import Pipeline
from sklearn.svm import SVC

RANDOM_STATE = 42


def build_svm(preprocessor, class_weights: Dict[int, float]) -> GridSearchCV:
    """Create an SVM (RBF) pipeline tuned via GridSearchCV."""
    model = SVC(
        kernel="rbf",
        probability=True,
        class_weight=class_weights,
        random_state=RANDOM_STATE,
    )

    param_grid = {
        "model__C": [0.5, 1, 2],
        "model__gamma": ["scale", "auto"],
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
