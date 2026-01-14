"""k-Nearest Neighbors model pipeline with GridSearchCV."""
from sklearn.model_selection import GridSearchCV
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline


def build_knn(preprocessor) -> GridSearchCV:
    """Create a KNN pipeline and grid search over common hyperparameters."""
    model = KNeighborsClassifier()

    param_grid = {
        "model__n_neighbors": [5, 11, 17],
        "model__weights": ["uniform", "distance"],
        "model__p": [1, 2],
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
