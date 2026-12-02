"""Step 5: compare heading classifiers for each section category and label every heading."""
import os
import pickle
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import StratifiedKFold
from sklearn.model_selection import cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import MultinomialNB
from sklearn.svm import LinearSVC
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import precision_score
from sklearn.metrics import recall_score
from sklearn.metrics import f1_score

work = os.path.expanduser("~/msr2027-work/data")
template_words = ["mandatory", "optional", "required"]
categories = ["edge_cases", "acceptance", "testing", "security"]

def load_labels():
    """Combine the two labeled heading sheets."""
    first = pd.read_csv("labels/polina_headings_300.csv", keep_default_na=False)
    second = pd.read_csv("labels/polina_headings_150.csv", keep_default_na=False)
    data = pd.concat([first[["id", "heading", "labels"]], second[["id", "heading", "labels"]]], ignore_index=True)
    data["labels"] = data["labels"].str.lower()
    print("labeled headings:", len(data))
    return data

def make_models():
    """The candidate classifiers, keyed by display name."""
    models = {}
    models["Logistic regression"] = LogisticRegression(C=1, max_iter=1000)
    models["Naive Bayes"] = MultinomialNB()
    models["SVM"] = LinearSVC(random_state=0)
    models["Decision tree"] = DecisionTreeClassifier(random_state=0)
    models["Random forest"] = RandomForestClassifier(random_state=0)
    return models

def compare_and_fit(data):
    """For each category, score every model with stratified 5-fold CV and refit the best one on all headings."""
    folds = StratifiedKFold(n_splits=5, shuffle=True, random_state=2027)
    rows = []
    final = {}
    for category in categories:
        y = data["labels"].str.contains(category).astype(int)
        print(category, "positives:", y.sum())
        models = make_models()
        best_name = ""
        best_f1 = -1
        for name in models:
            pipeline = Pipeline([("tfidf", TfidfVectorizer(stop_words=template_words)), ("model", models[name])])
            predicted = cross_val_predict(pipeline, data["heading"], y, cv=folds)
            precision = precision_score(y, predicted, zero_division=0)
            recall = recall_score(y, predicted, zero_division=0)
            f1 = f1_score(y, predicted, zero_division=0)
            rows.append([category, name, y.sum(), precision, recall, f1])
            if f1 > best_f1:
                best_f1 = f1
                best_name = name
        print(category, "best:", best_name, round(best_f1, 3))
        pipeline = Pipeline([("tfidf", TfidfVectorizer(stop_words=template_words)), ("model", make_models()[best_name])])
        pipeline.fit(data["heading"], y)
        final[category] = pipeline

    comparison = pd.DataFrame(rows, columns=["category", "model", "positives", "precision", "recall", "f1"])
    comparison.to_csv("results/headings_comparison.csv", index=False)
    print(comparison.round(3))

    with open(work + "/heading_models.pkl", "wb") as f:
        pickle.dump(final, f)
    return final

def label_all_headings(final):
    """Predict the categories of every non-structural heading and record which ones each spec has."""
    results = []
    for name in sorted(os.listdir(work + "/headings")):
        part = pd.read_parquet(work + "/headings/" + name)
        part = part[part["structural"] == False]
        for category in categories:
            part["has_" + category] = final[category].predict(part["heading"])
        per_spec = part.groupby("file_url_sha16")[["has_" + c for c in categories]].max()
        per_spec["n_headings"] = part.groupby("file_url_sha16").size()
        results.append(per_spec)
        print(name, len(part))

    features = pd.concat(results).reset_index()
    features.to_parquet(work + "/heading_features.parquet")
    print(features.mean(numeric_only=True))

def main():
    data = load_labels()
    final = compare_and_fit(data)
    label_all_headings(final)

if __name__ == "__main__":
    main()
