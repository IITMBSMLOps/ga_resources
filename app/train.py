"""Train the IRIS classifier and save it as model.joblib (run once before building the image)."""

import joblib
from sklearn.datasets import load_iris
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

FEATURES = ["sepal_length", "sepal_width", "petal_length", "petal_width"]

iris = load_iris(as_frame=True)
X = iris.data.copy()
X.columns = FEATURES
y = iris.target.map(dict(enumerate(iris.target_names)))

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
model = RandomForestClassifier(n_estimators=100, random_state=42).fit(X_train, y_train)
print(f"test accuracy: {model.score(X_test, y_test):.3f}")
joblib.dump(model, "model.joblib")
print("saved model.joblib")
